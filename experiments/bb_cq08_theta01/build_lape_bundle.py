"""Generate & verify genuine Qwen3-Embedding-8B native LAPE and all Phase B/C LAPE controls.

Runs offline against SHA-verified local Qwen/Qwen3-Embedding-8B, Qwen/Qwen3-Embedding-0.6B,
frozen PR #326 ridge bridge, and Theta-200M's published LAPE store. Also optionally compares
against the local AMD XDNA2 NPU Qwen3-Embedding-8B runner (0 MiB GPU VRAM).
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
import time
from hashlib import sha256
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

CQ08_DIR = Path(__file__).resolve().parent.parent / "bb_cq08"
if str(CQ08_DIR) not in sys.path:
    sys.path.insert(0, str(CQ08_DIR))

from cache_contexts import file_sha  # noqa: E402

TARGET_METADATA = "name: core.weight, shape: (256, 256)"
CALIBRATION_KEYS = [
    "name: bert.encoder.layer.0.attention.self.query.weight, shape: (256, 256)",
    "name: bert.encoder.layer.0.attention.output.dense.weight, shape: (256, 256)",
    "name: model.layers.0.self_attn.k_proj.weight, shape: (1024, 3072)",
    "name: model.layers.0.mlp.gate_proj.weight, shape: (10752, 3072)",
]


def verify_verified_json(model_dir: Path) -> dict:
    ver = json.loads((model_dir / "verified.json").read_text(encoding="utf-8"))
    checked = {}
    for rel, meta in sorted(ver["files"].items()):
        p = model_dir / rel
        if not p.is_file():
            raise FileNotFoundError(f"Missing verified file: {p}")
        if p.stat().st_size != meta["bytes"]:
            raise ValueError(f"Byte size mismatch on {rel}")
        got = file_sha(p)
        if got != meta["sha256"].lower():
            raise ValueError(f"SHA-256 mismatch on {rel}: {got} != {meta['sha256']}")
        checked[rel] = got
    return {
        "repository": ver["repository"],
        "revision": ver["revision"],
        "verified_json_sha256": file_sha(model_dir / "verified.json"),
        "files_checked": len(checked),
    }


def read_published_lape_rows(theta_dir: Path, keys: list[str]) -> tuple[dict[str, int | None], dict[str, np.ndarray], dict]:
    prep = theta_dir / "preprocessing"
    lape_cfg = json.loads((prep / "lape_config.json").read_text(encoding="utf-8"))
    index = json.loads((prep / "lape_index.json").read_text(encoding="utf-8"))
    lookup = {text: i for i, text in enumerate(index)}
    row_map = {k: lookup.get(k) for k in keys}

    st_path = prep / "lape.safetensors"
    vectors: dict[str, np.ndarray] = {}
    with st_path.open("rb") as f:
        (hdr_len,) = struct.unpack("<Q", f.read(8))
        hdr = json.loads(f.read(hdr_len))["embeddings"]
        dtype = {"F16": torch.float16, "BF16": torch.bfloat16, "F32": torch.float32}[hdr["dtype"]]
        stride = torch.empty((), dtype=dtype).element_size() * 512
        start = 8 + hdr_len + hdr["data_offsets"][0]
        for k, row_id in row_map.items():
            if row_id is None:
                continue
            f.seek(start + stride * row_id)
            raw = bytearray(f.read(stride))
            v = torch.frombuffer(raw, dtype=dtype).float().numpy().copy()
            v /= max(float(np.linalg.norm(v)), 1e-12)
            vectors[k] = v
    return row_map, vectors, lape_cfg


def encode_qwen8b_streaming_cpu(qwen8_dir: Path, prompt_prefix: str, keys: list[str]) -> tuple[np.ndarray, float]:
    """Exact BF16/FP32 Qwen3-Embedding-8B forward on CPU streaming weights layer-by-layer (<2 GiB RAM)."""
    from safetensors import safe_open
    from transformers import AutoConfig, AutoModel, AutoTokenizer

    t0 = time.monotonic()
    tok = AutoTokenizer.from_pretrained(
        str(qwen8_dir), local_files_only=True, trust_remote_code=False, padding_side="left"
    )
    prompts = [prompt_prefix + k for k in keys]
    batch = tok(prompts, padding=True, truncation=False, return_tensors="pt")
    input_ids = batch["input_ids"]
    attention_mask = batch["attention_mask"]

    cfg = AutoConfig.from_pretrained(str(qwen8_dir), local_files_only=True, trust_remote_code=False)
    assert (cfg.model_type, cfg.hidden_size, cfg.num_hidden_layers) == ("qwen3", 4096, 36)
    index = json.loads((qwen8_dir / "model.safetensors.index.json").read_text(encoding="utf-8"))["weight_map"]
    prefix = "model." if "model.embed_tokens.weight" in index else ""

    # Open all 4 shards read-only via memory-mapped safe_open (minimal RAM footprint)
    handles = {
        shard: safe_open(str(qwen8_dir / shard), framework="pt", device="cpu")
        for shard in sorted(set(index.values()))
    }

    def get_t(name: str) -> torch.Tensor:
        full = prefix + name
        return handles[index[full]].get_tensor(full)

    # Build lightweight model skeleton on meta device to reuse exact transformers Qwen3 modules
    with torch.device("meta"):
        model = AutoModel.from_config(cfg, trust_remote_code=False, dtype=torch.bfloat16, attn_implementation="eager")
    model.eval().requires_grad_(False)
    rotary_emb = type(model.rotary_emb)(cfg, device="cpu")

    torch.set_num_threads(min(8, os.cpu_count() or 4))
    with torch.inference_mode():
        emb_w = get_t("embed_tokens.weight").to(torch.float32)
        hidden = F.embedding(input_ids, emb_w)
        del emb_w

        bsz, seqlen = input_ids.shape
        pos_ids = attention_mask.long().cumsum(-1) - 1
        pos_ids.masked_fill_(attention_mask == 0, 1)
        pos_emb = rotary_emb(hidden.to(torch.bfloat16), pos_ids)
        pos_emb = (pos_emb[0].float(), pos_emb[1].float())

        # Standard causal + left-padding 4D attention mask (0 for attend, -inf for masked)
        causal = torch.triu(torch.full((seqlen, seqlen), float("-inf"), dtype=torch.float32), diagonal=1)
        pad_mask = torch.where(attention_mask.bool(), torch.zeros_like(attention_mask, dtype=torch.float32), torch.full_like(attention_mask, float("-inf"), dtype=torch.float32))
        attn_4d = causal[None, None, :, :] + pad_mask[:, None, None, :]

        from transformers.models.qwen3.modeling_qwen3 import Qwen3DecoderLayer, Qwen3RMSNorm

        layer_mod = Qwen3DecoderLayer(cfg, layer_idx=0).eval().requires_grad_(False).float()
        for li in range(cfg.num_hidden_layers):
            lp = f"layers.{li}."
            sd = {
                name: get_t(lp + name).to(torch.float32)
                for name, _ in layer_mod.named_parameters()
            }
            layer_mod.load_state_dict(sd, strict=True, assign=True)
            out = layer_mod(
                hidden,
                attention_mask=attn_4d,
                position_ids=pos_ids,
                position_embeddings=pos_emb,
                use_cache=False,
            )
            hidden = out[0] if isinstance(out, tuple) else out
            del sd

        norm_mod = Qwen3RMSNorm(cfg.hidden_size, eps=cfg.rms_norm_eps).eval().requires_grad_(False).float()
        norm_mod.load_state_dict({"weight": get_t("norm.weight").to(torch.float32)}, strict=True, assign=True)
        hidden = norm_mod(hidden)
        last_tok = hidden[:, -1, :512].float()
        vecs = F.normalize(last_tok, dim=1).cpu().numpy().astype(np.float32)

    elapsed = time.monotonic() - t0
    return vecs, elapsed


def encode_qwen8b_npu(npu_model_dir: Path | None, prompt_prefix: str, keys: list[str]) -> tuple[np.ndarray, float] | None:
    """Optional AMD XDNA2 NPU parity check using Dexy's NPU Runners (0 MiB GPU VRAM)."""
    engine_env = os.environ.get("NPU_DELI_ENGINE_DIR")
    if npu_model_dir is None or not engine_env:
        return None
    engine_dir = Path(engine_env)
    if not engine_dir.is_dir() or not npu_model_dir.is_dir():
        return None
    if str(engine_dir) not in sys.path:
        sys.path.insert(0, str(engine_dir))
    from npu_deli.qwen3_embed_runner import Qwen3EmbeddingNPURunner
    from npu_deli.xdna2_backend import Xdna2DeliBackend

    t0 = time.monotonic()
    backend = Xdna2DeliBackend(lm_head_xclbin=None, pmode="turbo")
    runner = Qwen3EmbeddingNPURunner(npu_model_dir, backend=backend, use_npu=True, fast_mode=True, stream_layers=True)
    try:
        prompts = [prompt_prefix + k for k in keys]
        embs, _ = runner.embed(prompts, dimensions=512, normalize=True, use_npu=True)
        vecs = embs.float().cpu().numpy().astype(np.float32)
    finally:
        runner.close()
        backend.close()
    return vecs, time.monotonic() - t0


def cos(a: np.ndarray, b: np.ndarray) -> float:
    na = max(float(np.linalg.norm(a)), 1e-12)
    nb = max(float(np.linalg.norm(b)), 1e-12)
    return float(np.dot(a, b) / (na * nb))


def main() -> None:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--theta-dir", type=Path, required=True)
    p.add_argument("--qwen8-dir", type=Path, required=True)
    p.add_argument("--qwen06-dir", type=Path, required=True)
    p.add_argument("--bridge-npz", type=Path, required=True)
    p.add_argument("--bpd-root", type=Path, required=True)
    p.add_argument("--npu-qwen8-dir", type=Path, default=None)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--receipt-out", type=Path, required=True)
    args = p.parse_args()

    sys.path.insert(0, str(args.bpd_root.resolve()))
    from research.bpd_foundations.theta02_functional.lape_provider import OfflineLAPEProvider

    qwen8_bf16_error = None
    qwen8_audit = None
    try:
        qwen8_audit = verify_verified_json(args.qwen8_dir)
    except Exception as exc:
        qwen8_bf16_error = str(exc)

    all_keys = [TARGET_METADATA] + CALIBRATION_KEYS
    row_map, pub_vecs, lape_cfg = read_published_lape_rows(args.theta_dir, all_keys)
    prompt_prefix = lape_cfg["layer_prompt"]

    # 1. Exact streaming FP32/BF16 Qwen3-Embedding-8B on CPU (only if SHA-verified!)
    vecs_8b = None
    t_8b = None
    if qwen8_bf16_error is None:
        vecs_8b, t_8b = encode_qwen8b_streaming_cpu(args.qwen8_dir, prompt_prefix, all_keys)

    # 2. Local AMD XDNA2 NPU Qwen3-Embedding-8B (0 MiB GPU VRAM, Q4_1/Q8_0)
    npu_res = None
    vecs_npu = None
    t_npu = None
    npu_manifest_sha = None
    try:
        npu_manifest = (args.npu_qwen8_dir / "manifest.json") if args.npu_qwen8_dir is not None else None
        if npu_manifest is not None and npu_manifest.is_file():
            npu_manifest_sha = file_sha(npu_manifest)
        npu_out = encode_qwen8b_npu(args.npu_qwen8_dir, prompt_prefix, all_keys)
        if npu_out is not None:
            vecs_npu, t_npu = npu_out
            npu_res = {
                "model_dir_name": args.npu_qwen8_dir.name,
                "manifest_sha256": npu_manifest_sha,
                "elapsed_seconds": round(t_npu, 3),
                "target_cos_vs_exact_8b": round(cos(vecs_npu[0], vecs_8b[0]), 6) if vecs_8b is not None else None,
                "calibration_cos_vs_exact_8b": (
                    {k: round(cos(vecs_npu[i + 1], vecs_8b[i + 1]), 6) for i, k in enumerate(CALIBRATION_KEYS)}
                    if vecs_8b is not None
                    else None
                ),
                "calibration_cos_vs_published_store": {
                    k: round(cos(vecs_npu[i + 1], pub_vecs[k]), 6) for i, k in enumerate(CALIBRATION_KEYS) if k in pub_vecs
                },
            }
    except Exception as exc:
        npu_res = {"error": str(exc)}

    if vecs_8b is not None:
        primary_8b_vecs = vecs_8b
        native_source = "exact_local_bf16_qwen3_embedding_8b_cpu_streaming"
    elif vecs_npu is not None:
        primary_8b_vecs = vecs_npu
        native_source = "local_xdna2_npu_qwen3_embedding_8b_q4_1"
    else:
        raise RuntimeError(f"No verified local Qwen3-Embedding-8B available (bf16_error={qwen8_bf16_error}, npu={npu_res})")

    # 3. Translated & raw Qwen3-0.6B + bridge fit-mean + wrong_metadata via pinned OfflineLAPEProvider
    provider = OfflineLAPEProvider(
        theta_dir=args.theta_dir,
        qwen_dir=args.qwen06_dir,
        bridge_path=args.bridge_npz,
        cache_dir=None,
    )
    dummy_state = {"core.weight": torch.zeros((256, 256), dtype=torch.float32)}
    lape_auto, audit_auto = provider.resolve_state_dict(dummy_state, mode="auto", seed=101)
    lape_trans, audit_trans = provider.resolve_state_dict(dummy_state, mode="translated", seed=101)
    lape_raw06, audit_raw06 = provider.resolve_state_dict(dummy_state, mode="raw_qwen06", seed=101)
    lape_wrong101, audit_wrong101 = provider.resolve_state_dict(dummy_state, mode="wrong_metadata", seed=101)
    lape_wrong202, audit_wrong202 = provider.resolve_state_dict(dummy_state, mode="wrong_metadata", seed=202)
    provider.unload_qwen()

    with np.load(args.bridge_npz, allow_pickle=False) as b:
        fit_mean = b["mean"].astype(np.float32).copy()
    fit_mean /= max(float(np.linalg.norm(fit_mean)), 1e-12)

    # Save native_8b_lape.npz and mean_lape.npz in exact native_bpd_worker.py schema
    args.out_dir.mkdir(parents=True, exist_ok=True)
    native_npz = args.out_dir / "core_weight_256x256_native_qwen8b.npz"
    np.savez_compressed(native_npz, metadata=np.array(TARGET_METADATA), vector=primary_8b_vecs[0].astype(np.float32))
    mean_npz = args.out_dir / "core_weight_256x256_mean_lape.npz"
    np.savez_compressed(mean_npz, metadata=np.array(TARGET_METADATA), vector=fit_mean.astype(np.float32))

    v_8b = primary_8b_vecs[0]
    v_trans = lape_trans["core.weight"].numpy()
    v_raw06 = lape_raw06["core.weight"].numpy()
    v_wrong101 = lape_wrong101["core.weight"].numpy()
    v_wrong202 = lape_wrong202["core.weight"].numpy()

    cal_cos = {
        k: {
            "published_row_index": row_map[k],
            "native_8b_vs_published_store_cos": round(cos(primary_8b_vecs[i + 1], pub_vecs[k]), 6),
        }
        for i, k in enumerate(CALIBRATION_KEYS)
        if k in pub_vecs
    }

    receipt = {
        "schema": "cq08-theta01-lape-provenance-v1",
        "target_metadata": TARGET_METADATA,
        "target_in_published_lape_store": row_map[TARGET_METADATA] is not None,
        "published_lape_store_rows": len(json.loads((args.theta_dir / "preprocessing" / "lape_index.json").read_text(encoding="utf-8"))),
        "lape_config": lape_cfg,
        "native_8b_source": native_source,
        "qwen8b_bf16_checkpoint": qwen8_audit,
        "qwen8b_bf16_verification_blocker": qwen8_bf16_error,
        "qwen8b_cpu_elapsed_seconds": round(t_8b, 3) if t_8b is not None else None,
        "qwen8b_calibration_vs_published_store": cal_cos,
        "qwen8b_xdna2_npu_parity": npu_res,
        "bridge_sha256": file_sha(args.bridge_npz),
        "artifacts": {
            "native_qwen8b_npz": str(native_npz.name),
            "native_qwen8b_sha256": file_sha(native_npz),
            "mean_lape_npz": str(mean_npz.name),
            "mean_lape_sha256": file_sha(mean_npz),
        },
        "provider_audits": {
            "auto": audit_auto,
            "translated": audit_trans,
            "raw_qwen06": audit_raw06,
            "wrong_metadata_seed101": audit_wrong101,
            "wrong_metadata_seed202": audit_wrong202,
        },
        "target_vector_cosines_vs_native_qwen8b": {
            "auto_vs_translated_max_abs": float(np.max(np.abs(lape_auto["core.weight"].numpy() - v_trans))),
            "translated_qwen06b": round(cos(v_trans, v_8b), 6),
            "raw_qwen06b": round(cos(v_raw06, v_8b), 6),
            "fit_mean": round(cos(fit_mean, v_8b), 6),
            "wrong_metadata_seed101": round(cos(v_wrong101, v_8b), 6),
            "wrong_metadata_seed202": round(cos(v_wrong202, v_8b), 6),
        },
    }
    args.receipt_out.parent.mkdir(parents=True, exist_ok=True)
    args.receipt_out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
