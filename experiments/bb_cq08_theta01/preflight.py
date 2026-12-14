"""Phase B preflight audit for CQ08-THETA-01 using pinned BPD Theta-200M integration.

Verifies before any optimization:
  1. Clean pinned BPD commit d5e4f666eda5a9f0ed7466fda692009ba0cf6f50
  2. SHA-256 verified Theta-200M checkpoint & upstream Theta import
  3. 256x256 core.weight tokenization (256 tokens, 0.0 padding fraction, 32,768 latents)
  4. Deterministic CPU-offloaded encode and decode bitwise parity
  5. Upstream theta.windowing.to_state_dict detokenizer parity (max_abs == 0.0)
  6. Exact anchored zero-init parity (max_abs == 0.0, int32 bitwise equal)
  7. LAPE conditioning sensitivity across native 8B, translated 0.6B, raw 0.6B, fit-mean, wrong_metadata
  8. Two-step central FD vs autograd VJP parity (4 orthonormal directions + ones direction)
  9. Frozen-layer immutability (requires_grad == False, grad is None)
 10. CPU vs CUDA FP32 decode parity
 11. Active VRAMorama lease, thermal guard, and <= 3 GiB per-process VRAM cap
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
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
from native_bpd_worker import BPD_COMMIT, WIDTH, init_numpy, verify_bpd  # noqa: E402
from theta_bridge import load_cache  # noqa: E402


def process_gpu_vram_mib() -> int | None:
    try:
        pid_str = str(os.getpid())
        out = subprocess.check_output(
            ["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
            text=True,
            timeout=5,
        ).strip()
        for line in out.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 2 and parts[0] == pid_str:
                return int(parts[1])
        return 0
    except Exception:
        return None


def load_lape_npz(path: Path, expected_sha: str) -> torch.Tensor:
    if file_sha(path) != expected_sha:
        raise ValueError(f"LAPE artifact SHA mismatch: {path}")
    with np.load(path, allow_pickle=False) as z:
        meta = str(z["metadata"].item())
        if meta != "name: core.weight, shape: (256, 256)" or z["vector"].shape != (512,):
            raise ValueError(f"Unexpected LAPE metadata/shape in {path}: {meta} {z['vector'].shape}")
        c = np.asarray(z["vector"], dtype=np.float32)
    if not np.isfinite(c).all() or float(np.linalg.norm(c)) <= 0.0:
        raise ValueError("Invalid LAPE vector")
    return torch.from_numpy((c / np.linalg.norm(c)).astype(np.float32))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, required=True)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--bpd", type=Path, required=True)
    p.add_argument("--theta-checkpoint", type=Path, required=True)
    p.add_argument("--theta-manifest", type=Path, required=True)
    p.add_argument("--theta-upstream", type=Path, required=True)
    p.add_argument("--runtime-overlay", type=Path, required=True)
    p.add_argument("--qwen-checkpoint", type=Path, required=True)
    p.add_argument("--lape-bridge", type=Path, required=True)
    p.add_argument("--native-lape", type=Path, required=True)
    p.add_argument("--native-lape-sha256", required=True)
    p.add_argument("--mean-lape", type=Path, required=True)
    p.add_argument("--mean-lape-sha256", required=True)
    p.add_argument("--vramorama", type=Path)
    p.add_argument("--min-lease-mib", type=int, default=2560)
    p.add_argument("--grad-checkpoint", action="store_true")
    p.add_argument("--out-name", default="phase_b_preflight_receipt.json")
    p.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    p.add_argument("--seed", type=int, default=101)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()

    commit = verify_bpd(a.bpd)
    from research.bpd_foundations.theta02_functional.hardware import (
        ThermalGuard,
        configure_determinism,
        enforce_vram_budget,
        verify_vramorama_lease,
    )
    from research.bpd_foundations.theta02_functional.lape_provider import OfflineLAPEProvider
    from research.bpd_foundations.theta02_functional.theta_adapter import DifferentiableThetaAdapter

    configure_determinism(cpu_threads=2)
    a.out.mkdir(parents=True, exist_ok=True)
    device = torch.device(a.device)

    lease_info = None
    vram_budget = None
    card_vram_cap = 3072.0
    if a.device == "cuda":
        if a.vramorama is None:
            raise RuntimeError("--vramorama required for CUDA")
        lease_info = verify_vramorama_lease(a.vramorama, min_mib=a.min_lease_mib, require_env_lease=True)
        vram_budget = enforce_vram_budget(max_vram_gib=3.0)
        total_mib = vram_budget["total_bytes"] / (1024**2)
        card_vram_cap = min(total_mib - 256.0, 15744.0) if total_mib > 6000.0 else 3072.0

    guard = ThermalGuard(
        soft_temp_c=76.0,
        cool_target_c=71.0,
        hard_temp_c=84.5,
        max_vram_mib=card_vram_cap,
        log_path=a.out / "preflight_telemetry.jsonl",
    )
    if a.device == "cuda":
        guard.check("preflight_start")

    x, y, split, manifest = load_cache(a.dataset, a.cache)
    initial = init_numpy(x.shape[1], a.seed)
    t_dev = lambda v: torch.tensor(v, dtype=torch.float32, device=device)
    projection = t_dev(initial["projection"])
    base = t_dev(initial["core"])
    head = torch.nn.Parameter(t_dev(initial["head"]))
    bias = torch.nn.Parameter(t_dev(initial["bias"]))
    h = torch.tanh(t_dev(x) @ projection).detach()
    ya = t_dev(y)
    train_ix = np.flatnonzero(split == "train")[:64]

    state = {"core.weight": base.detach().cpu().contiguous()}

    # Resolve all LAPE conditions
    c_native = {"core.weight": load_lape_npz(a.native_lape, a.native_lape_sha256)}
    c_mean = {"core.weight": load_lape_npz(a.mean_lape, a.mean_lape_sha256)}
    provider = OfflineLAPEProvider(
        theta_dir=a.theta_checkpoint,
        qwen_dir=a.qwen_checkpoint,
        bridge_path=a.lape_bridge,
        cache_dir=None,
    )
    c_auto, audit_auto = provider.resolve_state_dict(state, mode="auto", seed=a.seed)
    c_trans, audit_trans = provider.resolve_state_dict(state, mode="translated", seed=a.seed)
    c_raw06, audit_raw06 = provider.resolve_state_dict(state, mode="raw_qwen06", seed=a.seed)
    c_wrong, audit_wrong = provider.resolve_state_dict(state, mode="wrong_metadata", seed=a.seed)
    provider.unload_qwen()

    theta = DifferentiableThetaAdapter(
        checkpoint_dir=a.theta_checkpoint,
        manifest_path=a.theta_manifest,
        runtime_overlay=a.runtime_overlay,
        theta_upstream=a.theta_upstream,
        device=a.device,
        offload_encoder_to_cpu=True,
        verify_hashes=True,
    )
    if a.device == "cuda":
        guard.check("after_theta_load")

    # 1. Deterministic CPU encode & decode parity + shape/padding audit
    t_enc0 = time.monotonic()
    b1 = theta.encode_state_dict(state, c_native, lape_audit={"mode": "native_qwen8b"}, pad_windows=False, encode_on_gpu=False)
    enc_s = time.monotonic() - t_enc0
    b2 = theta.encode_state_dict(state, c_native, lape_audit={"mode": "native_qwen8b"}, pad_windows=False, encode_on_gpu=False)
    det_encode_exact = all(torch.equal(u, v) for u, v in zip(b1.z0_windows, b2.z0_windows))

    with torch.no_grad():
        dec1 = theta.decode_to_state_dict(b1, anchored=False)["core.weight"]
        dec2 = theta.decode_to_state_dict(b1, anchored=False)["core.weight"]
        anc = theta.decode_to_state_dict(b1, anchored=True)["core.weight"]
    det_decode_exact = bool(torch.equal(dec1, dec2))
    anc_max_abs = float((anc - base).abs().max().item())
    anc_bit_identical = bool(
        torch.equal(anc.cpu().contiguous().view(torch.int32), base.cpu().contiguous().view(torch.int32))
    )

    # 2. Upstream detokenizer parity
    from theta.windowing import Window, to_state_dict

    with torch.no_grad():
        conds = theta._ensure_cached_decoder_conditions(b1)
        raw_toks = [
            theta.ae.decoder(z[None].to(device), pos[None].to(device), c)[0].cpu()
            for z, pos, c in zip(b1.z0_windows, b1.window_pos, conds)
        ]
        upstream_sd = to_state_dict(
            [Window(t, m, p) for t, m, p in zip(raw_toks, b1.window_masks, b1.window_pos)],
            b1.w0_state,
            theta.tokenizer,
        )
    detok_max_abs = float((dec1.cpu() - upstream_sd["core.weight"].cpu()).abs().max().item())

    # 3. LAPE sensitivity audit on core.weight
    w0_norm = float(base.cpu().norm().item())
    lape_sens = {}
    d_native = dec1.cpu()
    for name, cond in (
        ("native_qwen8b", c_native),
        ("translated_qwen06b", c_trans),
        ("raw_qwen06b", c_raw06),
        ("fit_mean", c_mean),
        ("wrong_metadata", c_wrong),
    ):
        bi = theta.encode_state_dict(state, cond, pad_windows=False, encode_on_gpu=False)
        with torch.no_grad():
            di = theta.decode_to_state_dict(bi, anchored=False)["core.weight"].cpu()
        lape_sens[name] = {
            "raw_recon_rel_frob": round(float((di - base.cpu()).norm().item() / w0_norm), 6),
            "rel_diff_vs_native_8b": round(float((di - d_native).norm().item() / max(float(d_native.norm().item()), 1e-12)), 6),
        }
        theta.clear_cache(bi)

    # 4. 2-step central FD vs VJP audit (4 orthonormal directions + ones direction on 4096-coord subspace)
    z0 = b1.z0_flat().to(device).detach()
    budget = 2 * WIDTH * 8
    idx = np.sort(np.random.default_rng(a.seed + 6000).choice(z0.numel(), budget, replace=False))
    indices = torch.tensor(idx, device=device, dtype=torch.long)
    alpha = torch.nn.Parameter(torch.zeros(budget, device=device))

    def loss_fn() -> torch.Tensor:
        z = z0.index_add(0, indices, alpha)
        w = theta.decode_to_state_dict(
            b1, b1.unflatten_z(z), anchored=True, chunk_grad_checkpoint=a.grad_checkpoint
        )["core.weight"]
        g = torch.softmax(F.linear(h[train_ix] + torch.tanh(F.linear(h[train_ix], w)), head, bias), dim=1)
        return ((g.double() - ya[train_ix].double()) ** 2).sum(1).mean()

    (grad_a,) = torch.autograd.grad(loss_fn(), alpha)
    grad_finite = bool(torch.isfinite(grad_a).all().item())
    frozen_theta_ok = all(p.grad is None and (not p.requires_grad) for p in theta.pipeline.model.parameters())
    frozen_proj_ok = projection.grad is None and base.grad is None

    gen = torch.Generator().manual_seed(2026121401)
    raw_dirs = torch.randn((budget, 4), generator=gen, dtype=torch.float32)
    dirs = torch.linalg.qr(raw_dirs, mode="reduced").Q.T.to(device)
    grad_dir = (grad_a.detach() / grad_a.detach().norm().clamp_min(1e-12)).unsqueeze(0)
    ones_dir = (torch.ones(budget, device=device) / np.sqrt(budget)).unsqueeze(0)
    probe_dirs = torch.cat([grad_dir, ones_dir, dirs], dim=0)  # (6, budget)
    analytic = (probe_dirs @ grad_a.detach()).cpu()

    eps_coarse, eps_fine = 0.01, 0.005
    fd_c, fd_f = [], []
    with torch.no_grad():
        for u in probe_dirs:
            alpha.copy_(eps_coarse * u)
            lp_c = float(loss_fn().item())
            alpha.copy_(-eps_coarse * u)
            lm_c = float(loss_fn().item())
            fd_c.append((lp_c - lm_c) / (2.0 * eps_coarse))

            alpha.copy_(eps_fine * u)
            lp_f = float(loss_fn().item())
            alpha.copy_(-eps_fine * u)
            lm_f = float(loss_fn().item())
            fd_f.append((lp_f - lm_f) / (2.0 * eps_fine))
        alpha.zero_()
    fd_c_t = torch.tensor(fd_c, dtype=torch.float64)
    fd_f_t = torch.tensor(fd_f, dtype=torch.float64)
    analytic_64 = analytic.double()
    fd_vjp_rel_err = float((analytic_64 - fd_f_t).norm().item() / max(float(analytic_64.norm().item()), 1e-8))
    fd_half_step_rel_err = float((fd_c_t - fd_f_t).norm().item() / max(float(fd_f_t.norm().item()), 1e-8))

    # 5. CPU vs CUDA FP32 parity & single-step timing benchmark
    parity = {}
    bench = {}
    if a.device == "cuda":
        torch.cuda.synchronize()
        t_step0 = time.monotonic()
        z_t = z0.index_add(0, indices, alpha)
        w_t = theta.decode_to_state_dict(
            b1, b1.unflatten_z(z_t), anchored=True, chunk_grad_checkpoint=a.grad_checkpoint
        )["core.weight"]
        g_t = torch.softmax(F.linear(h[train_ix] + torch.tanh(F.linear(h[train_ix], w_t)), head, bias), dim=1)
        ((g_t - ya[train_ix]) ** 2).sum(1).mean().backward()
        torch.cuda.synchronize()
        step_ms = (time.monotonic() - t_step0) * 1000.0
        alpha.grad = None
        head.grad = None
        bias.grad = None

        peak_alloc_mib = torch.cuda.max_memory_allocated() / (1024**2)
        peak_res_mib = torch.cuda.max_memory_reserved() / (1024**2)
        proc_vram_mib = process_gpu_vram_mib()
        bench = {
            "single_fwd_bwd_ms": round(step_ms, 2),
            "peak_cuda_allocated_mib": round(peak_alloc_mib, 2),
            "peak_cuda_reserved_mib": round(peak_res_mib, 2),
            "process_nvidia_smi_vram_mib": proc_vram_mib,
            "within_3gib_process_cap": bool(peak_res_mib <= 3072.0 and (proc_vram_mib is None or proc_vram_mib <= 3072)),
        }

        gpu_dec = dec1.cpu()
        theta.set_device("cpu")
        theta.clear_cache(b1)
        with torch.no_grad():
            cpu_dec = theta.decode_to_state_dict(b1, anchored=False)["core.weight"].cpu()
        theta.set_device("cuda", offload_encoder_to_cpu=True)
        theta.clear_cache(b1)
        parity = {
            "cpu_cuda_fp32_max_abs": float((cpu_dec - gpu_dec).abs().max().item()),
            "cpu_cuda_fp32_rel_l2": float((cpu_dec - gpu_dec).norm().item() / max(float(cpu_dec.norm().item()), 1e-12)),
            "cpu_cuda_fp32_passed": bool(torch.allclose(cpu_dec, gpu_dec, atol=2e-4, rtol=2e-4)),
        }
        guard.check("preflight_end")

    padding_fraction = 1.0 - float(b1.total_params) / float(b1.total_valid_tokens * 256)
    passed = bool(
        commit == BPD_COMMIT
        and b1.total_params == 65536
        and b1.total_valid_tokens == 256
        and padding_fraction == 0.0
        and b1.latent_numel == 32768
        and det_encode_exact
        and det_decode_exact
        and detok_max_abs == 0.0
        and anc_max_abs == 0.0
        and anc_bit_identical
        and grad_finite
        and frozen_theta_ok
        and frozen_proj_ok
        and fd_vjp_rel_err <= 0.05
        and fd_half_step_rel_err <= 0.05
        and (a.device != "cuda" or (parity.get("cpu_cuda_fp32_passed", False) and bench.get("within_3gib_process_cap", False)))
    )

    receipt = {
        "schema": "cq08-theta01-phase-b-preflight-v1",
        "bpd_commit": commit,
        "device": a.device,
        "torch_version": torch.__version__,
        "cuda_device_name": torch.cuda.get_device_name(0) if a.device == "cuda" else None,
        "vramorama_lease_id": lease_info["lease_id"] if lease_info else None,
        "vram_budget": vram_budget,
        "theta_checkpoint_manifest_sha256": file_sha(a.theta_manifest),
        "theta_total_parameters": theta.total_parameters,
        "theta_encoder_parameters": theta.encoder_parameters,
        "theta_decoder_parameters": theta.decoder_parameters,
        "offload_encoder_to_cpu": True,
        "target_tensor_audit": {
            "name": "core.weight",
            "shape": [WIDTH, WIDTH],
            "total_params": b1.total_params,
            "n_theta_tokens": b1.total_valid_tokens,
            "padding_fraction": padding_fraction,
            "latent_numel": b1.latent_numel,
            "encode_cpu_seconds": round(enc_s, 4),
            "deterministic_encode_exact": det_encode_exact,
            "deterministic_decode_exact": det_decode_exact,
            "detokenizer_vs_upstream_max_abs": detok_max_abs,
            "anchor_max_abs": anc_max_abs,
            "anchor_bit_identical_int32": anc_bit_identical,
            "frozen_theta_ok": frozen_theta_ok,
            "frozen_proj_and_base_ok": frozen_proj_ok,
        },
        "lape_provider_audits": {
            "auto": audit_auto,
            "translated": audit_trans,
            "raw_qwen06": audit_raw06,
            "wrong_metadata": audit_wrong,
        },
        "lape_sensitivity_on_core_weight": lape_sens,
        "gradient_audit": {
            "budget_coords": budget,
            "grad_finite": grad_finite,
            "eps_coarse": eps_coarse,
            "eps_fine": eps_fine,
            "analytic_projections": [round(float(v), 8) for v in analytic],
            "fd_coarse_projections": [round(float(v), 8) for v in fd_c_t],
            "fd_fine_projections": [round(float(v), 8) for v in fd_f_t],
            "fd_vs_vjp_relative_error": round(fd_vjp_rel_err, 6),
            "half_step_relative_error": round(fd_half_step_rel_err, 6),
            "gate_threshold": 0.05,
        },
        "precision_parity": parity,
        "cuda_benchmark": bench,
        "telemetry_summary": guard.summary() if a.device == "cuda" else None,
        "preflight_pass": passed,
        "cq04_authorization": "HEADROOM_BLOCKED",
    }
    out_file = a.out / a.out_name
    out_file.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    if not passed:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
