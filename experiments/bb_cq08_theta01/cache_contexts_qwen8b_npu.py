"""Offline Qwen3-Embedding-8B context cache generator on AMD Ryzen AI XDNA2 NPU (0 MiB GPU VRAM).

Uses Dexy's NPU Runners (`Qwen3EmbeddingNPURunner`, packed varlen M=512 batches on aie2p)
with strict CQ08 input-contract enforcement (only legal canonical text, no targets/X/K).
Outputs exact NPZ schema compatible with `theta_bridge.load_cache` and `worker.py`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch

CQ08_DIR = Path(__file__).resolve().parent.parent / "bb_cq08"
if str(CQ08_DIR) not in sys.path:
    sys.path.insert(0, str(CQ08_DIR))

from cache_contexts import contexts, file_sha  # noqa: E402


def main() -> None:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, required=True)
    p.add_argument("--model-dir", type=Path, required=True)
    p.add_argument("--npu-engine-dir", type=Path, default=None)
    p.add_argument("--dim", type=int, default=1024)
    p.add_argument("--pack-max-tokens", type=int, default=512)
    p.add_argument("--chunk-texts", type=int, default=256)
    p.add_argument("--stream-layers", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()

    engine_dir = a.npu_engine_dir or (Path(os.environ["NPU_DELI_ENGINE_DIR"]) if "NPU_DELI_ENGINE_DIR" in os.environ else None)
    if engine_dir is not None and str(engine_dir) not in sys.path:
        sys.path.insert(0, str(engine_dir))

    manifest, ids, texts = contexts(a.dataset)
    if a.out.suffix != ".npz":
        raise ValueError("output must be .npz")
    manifest_path = a.model_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing NPU manifest: {manifest_path}")
    npu_manifest_sha = file_sha(manifest_path)

    from npu_deli.qwen3_embed_runner import Qwen3EmbeddingNPURunner
    from npu_deli.xdna2_backend import Xdna2DeliBackend, configure_low_cpu_host

    configure_low_cpu_host(1)
    t0 = time.monotonic()
    backend = Xdna2DeliBackend(lm_head_xclbin=None, pmode="turbo")
    runner = Qwen3EmbeddingNPURunner(
        a.model_dir,
        backend=backend,
        use_npu=True,
        fast_mode=True,
        stream_layers=a.stream_layers,
    )
    load_s = time.monotonic() - t0
    print(
        f"Loaded Qwen3-Embedding-8B NPU ({a.model_dir.name}, stream_layers={runner.stream_layers}) "
        f"in {load_s:.2f}s | rows={len(texts)} dim={a.dim}",
        flush=True,
    )

    chunks = []
    total_tokens = 0
    total_dispatches = 0
    t_emb0 = time.monotonic()
    try:
        for start in range(0, len(texts), a.chunk_texts):
            batch_texts = texts[start : start + a.chunk_texts]
            embs, st = runner.embed(
                batch_texts,
                dimensions=a.dim,
                normalize=True,
                pack_max_tokens=a.pack_max_tokens,
                use_npu=True,
            )
            arr = embs.float().cpu().numpy().astype(np.float32)
            if not np.isfinite(arr).all():
                raise ValueError("Nonfinite NPU embedding")
            chunks.append(arr)
            total_tokens += st.total_tokens
            total_dispatches += st.npu_dispatches
            done = start + len(batch_texts)
            if done == len(texts) or (start // a.chunk_texts) % 4 == 0:
                dt = max(time.monotonic() - t_emb0, 1e-6)
                print(
                    f"  NPU progress: {done}/{len(texts)} ({100.0*done/len(texts):.1f}%) | "
                    f"{total_tokens/dt:.1f} tok/s | elapsed={dt:.1f}s",
                    flush=True,
                )
    finally:
        runner.close()
        backend.close()

    emb_all = np.concatenate(chunks, axis=0)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        a.out,
        row_ids=np.array(ids),
        embeddings=emb_all,
        contexts_sha256=np.array(manifest["contexts_sha256"]),
    )
    elapsed_emb = time.monotonic() - t_emb0
    provenance = {
        "schema": "cq08-offline-context-cache-npu-v1",
        "model_id": "Qwen/Qwen3-Embedding-8B",
        "model_format": "xdna2_deli_q4_1_v1",
        "npu_model_dir_name": a.model_dir.name,
        "npu_manifest_sha256": npu_manifest_sha,
        "hardware": "AMD Ryzen AI XDNA2 (aie2p, 0 MiB discrete GPU VRAM)",
        "contexts_sha256": manifest["contexts_sha256"],
        "cache_sha256": file_sha(a.out),
        "rows": len(ids),
        "dim": int(emb_all.shape[1]),
        "dtype": str(emb_all.dtype),
        "device": "xdna2_npu",
        "stream_layers": bool(a.stream_layers),
        "pack_max_tokens": int(a.pack_max_tokens),
        "total_tokens": int(total_tokens),
        "npu_dispatches": int(total_dispatches),
        "load_seconds": round(load_s, 3),
        "embed_seconds": round(elapsed_emb, 3),
        "tok_per_sec": round(total_tokens / max(elapsed_emb, 1e-6), 2),
        "pooling": "last-token EOS (<|endoftext|>); Matryoshka prefix slice; L2-normalized",
        "prompt": "canonical legal context only",
        "torch": torch.__version__,
    }
    a.out.with_suffix(".provenance.json").write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(provenance, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
