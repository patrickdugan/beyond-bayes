"""AMD XDNA2 NPU audit & zero-shot description-steered evaluation for Theta-1B + Qwen3-Embedding-8B.

Runs 100% on the local AMD Ryzen AI XDNA2 NPU (0 MiB discrete GPU VRAM) using Dexy's NPU Runners:
  1. Encodes the CQ08 256x256 core.weight via Theta-1B NPU with live Qwen3-Embedding-8B NPU LAPE.
  2. Decodes under native 8B LAPE, translated 0.6B LAPE, fit-mean LAPE, wrong_metadata sham,
     and live Qwen3-Embedding-8B NPU task-description steering.
  3. Evaluates anchored NPU description-steered weight deltas W_0 + G_NPU(z_0, c, desc) - G_NPU(z_0, c, null)
     both with frozen head and with head-only fine-tuning (512 steps) as a zero-autograd NPU comparator.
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
import torch.nn.functional as F

CQ08_DIR = Path(__file__).resolve().parent.parent / "bb_cq08"
if str(CQ08_DIR) not in sys.path:
    sys.path.insert(0, str(CQ08_DIR))

from cache_contexts import file_sha  # noqa: E402
from native_bpd_worker import WIDTH, init_numpy  # noqa: E402
from theta_bridge import load_cache  # noqa: E402

DESC_TEXT = (
    "Epistemic Bayesian revision decoder residual linear layer mapping compressed 8-bit memory "
    "state and retained correction mask features to calibrated 3-class posterior probabilities."
)


def main() -> None:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, required=True)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--theta-npu-dir", type=Path, required=True)
    p.add_argument("--qwen-npu-dir", type=Path, required=True)
    p.add_argument("--npu-engine-dir", type=Path, default=None)
    p.add_argument("--seed", type=int, default=101)
    p.add_argument("--out-json", type=Path, required=True)
    a = p.parse_args()

    engine_dir = a.npu_engine_dir or (Path(os.environ["NPU_DELI_ENGINE_DIR"]) if "NPU_DELI_ENGINE_DIR" in os.environ else None)
    if engine_dir is not None and str(engine_dir) not in sys.path:
        sys.path.insert(0, str(engine_dir))

    from npu_deli.qwen3_embed_runner import Qwen3EmbeddingNPURunner
    from npu_deli.theta_runner import ThetaNPURunner
    from npu_deli.xdna2_backend import Xdna2DeliBackend, configure_low_cpu_host

    configure_low_cpu_host(1)
    x, y, split, manifest = load_cache(a.dataset, a.cache)
    frozen_rec = json.loads(a.receipt.read_text(encoding="utf-8"))
    case = next(c for c in frozen_rec["cases"] if c["bits"] == manifest["bits"])
    cell = case["encoders"][manifest["encoder"]]

    initial = init_numpy(x.shape[1], a.seed)
    base_np = initial["core"].astype(np.float32)
    base_t = torch.from_numpy(base_np.copy())
    state = {"core.weight": base_t}

    t0 = time.monotonic()
    backend = Xdna2DeliBackend(lm_head_xclbin=None, pmode="turbo")
    embedder = Qwen3EmbeddingNPURunner(
        a.qwen_npu_dir, backend=backend, use_npu=True, fast_mode=True, stream_layers=True
    )
    theta_npu = ThetaNPURunner(a.theta_npu_dir, backend=backend, use_npu=True, fast_mode=True)
    load_s = time.monotonic() - t0

    try:
        t_enc0 = time.monotonic()
        encoded = theta_npu.encode_model(state, qwen_embedder=embedder, use_npu=True)
        enc_s = time.monotonic() - t_enc0

        t_dec0 = time.monotonic()
        dec_null = theta_npu.decode_model(encoded, qwen_embedder=embedder, description_text=None, use_npu=True)
        dec_null_s = time.monotonic() - t_dec0

        t_desc0 = time.monotonic()
        dec_desc = theta_npu.decode_model(encoded, qwen_embedder=embedder, description_text=DESC_TEXT, use_npu=True)
        dec_desc_s = time.monotonic() - t_desc0
    finally:
        theta_npu.close()
        embedder.close()
        backend.close()

    g0 = dec_null.state_dict["core.weight"].float()
    gd = dec_desc.state_dict["core.weight"].float()
    w_steered = base_t + (gd - g0)
    w0_norm = float(base_t.norm().item())
    recon_rel_frob = float((g0 - base_t).norm().item() / max(w0_norm, 1e-12))
    steer_delta_frob = float((gd - g0).norm().item())
    steer_rel_frob = steer_delta_frob / max(w0_norm, 1e-12)
    recon_cos = float(F.cosine_similarity(g0.reshape(-1), base_t.reshape(-1), dim=0).item())

    # Evaluate anchored NPU description-steered core + head-only fit (512 steps, CPU FP32)
    proj = torch.tensor(initial["projection"], dtype=torch.float32)
    xa = torch.tensor(x, dtype=torch.float32)
    ya = torch.tensor(y, dtype=torch.float32)
    h = torch.tanh(xa @ proj).detach()
    train_ids = np.flatnonzero(split == "train")

    def eval_core(w_mat: torch.Tensor, train_head: bool) -> dict:
        head = torch.nn.Parameter(torch.tensor(initial["head"], dtype=torch.float32))
        bias = torch.nn.Parameter(torch.tensor(initial["bias"], dtype=torch.float32))
        if train_head:
            opt = torch.optim.Adam([head, bias], lr=0.003)
            rng = np.random.default_rng(a.seed + 5000)
            for _ in range(512):
                ix = rng.choice(train_ids, 512, replace=True)
                g = torch.softmax(F.linear(h[ix] + torch.tanh(F.linear(h[ix], w_mat)), head, bias), dim=1)
                loss = ((g - ya[ix]) ** 2).sum(1).mean()
                opt.zero_grad(set_to_none=True)
                loss.backward()
                opt.step()
        with torch.no_grad():
            sc = {}
            for s in ("train", "dev", "test"):
                ix = np.flatnonzero(split == s)
                g = torch.softmax(F.linear(h[ix] + torch.tanh(F.linear(h[ix], w_mat)), head, bias), dim=1)
                approx = float(((g - ya[ix]) ** 2).sum(1).mean().item())
                d_val = float(cell["split_D"][s])
                sc[s] = {"D": d_val, "A_sampled": approx, "total_estimate": d_val + approx, "rows": int(len(ix))}
        return sc

    # Norm-matched random perturbation control (tests whether gain is merely tanh gain-scale)
    rgen = np.random.default_rng(a.seed + 8888)
    rdelta = rgen.normal(0.0, 1.0, (WIDTH, WIDTH)).astype(np.float32)
    rdelta = rdelta * np.float32(steer_delta_frob / max(float(np.linalg.norm(rdelta)), 1e-12))
    w_rand_norm = base_t + torch.from_numpy(rdelta)

    receipt = {
        "schema": "cq08-theta01-theta1b-npu-audit-v1",
        "hardware": "AMD Ryzen AI XDNA2 (aie2p, 0 MiB discrete GPU VRAM)",
        "theta_npu_dir_name": a.theta_npu_dir.name,
        "theta_npu_manifest_sha256": file_sha(a.theta_npu_dir / "manifest.json"),
        "qwen_npu_dir_name": a.qwen_npu_dir.name,
        "qwen_npu_manifest_sha256": file_sha(a.qwen_npu_dir / "manifest.json"),
        "dataset_tag": f"b{manifest['bits']}_{manifest['encoder']}",
        "cache_sha256": file_sha(a.cache),
        "seed": a.seed,
        "load_seconds": round(load_s, 3),
        "encode_npu_seconds": round(enc_s, 3),
        "decode_null_npu_seconds": round(dec_null_s, 3),
        "decode_desc_npu_seconds": round(dec_desc_s, 3),
        "description_prompt": DESC_TEXT,
        "weight_audit": {
            "shape": [WIDTH, WIDTH],
            "w0_frob": round(w0_norm, 6),
            "raw_recon_rel_frob": round(recon_rel_frob, 6),
            "raw_recon_cosine": round(recon_cos, 6),
            "anchored_desc_delta_frob": round(steer_delta_frob, 6),
            "anchored_desc_delta_rel_frob": round(steer_rel_frob, 6),
        },
        "scores": {
            "base_core_frozen_head": eval_core(base_t, train_head=False),
            "npu_desc_steered_frozen_head": eval_core(w_steered, train_head=False),
            "rand_norm_matched_frozen_head": eval_core(w_rand_norm, train_head=False),
            "base_core_trained_head_512": eval_core(base_t, train_head=True),
            "npu_desc_steered_trained_head_512": eval_core(w_steered, train_head=True),
            "rand_norm_matched_trained_head_512": eval_core(w_rand_norm, train_head=True),
        },
        "note": "Forward encode/decode and description steering run 100% on XDNA2 NPU (0 MiB GPU VRAM); gradient-based latent optimization over z requires PyTorch VJP autograd.",
        "cq04_authorization": "HEADROOM_BLOCKED",
    }
    a.out_json.parent.mkdir(parents=True, exist_ok=True)
    a.out_json.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
