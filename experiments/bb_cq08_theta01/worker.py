"""CQ08-THETA-01 matched training worker built on pinned BPD commit d5e4f66.

One arm per process. Mathematically aligned with experiments/bb_cq08/native_bpd_worker.py
while supporting:
  - frozen (0 steps), head, direct (rank 8/16), randsub (matched random weight subspace),
    and native Theta-200M (rank 8/16; native 8B LAPE, translated 0.6B LAPE, raw 0.6B LAPE,
    fit-mean LAPE, wrong_metadata sham)
  - strict <= 3 GiB per-process VRAM budget on both 4 GiB RTX 3050 and shared 16 GiB RTX 5080
  - pre- and post-training frozen-layer equality hashes & full provenance receipts
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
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
from native_bpd_worker import BPD_COMMIT, WIDTH, init_numpy, verify_bpd  # noqa: E402
from theta_bridge import load_cache  # noqa: E402


def tensor_sha(t: torch.Tensor) -> str:
    return sha256(t.detach().cpu().contiguous().numpy().tobytes(order="C")).hexdigest()


def model_params_sha(module: torch.nn.Module) -> str:
    h = sha256()
    for name, p in sorted(module.named_parameters()):
        h.update(name.encode("utf-8"))
        h.update(p.detach().cpu().contiguous().numpy().tobytes(order="C"))
    return h.hexdigest()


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


def run(a: argparse.Namespace) -> dict:
    verify_bpd(a.bpd)
    from research.bpd_foundations.theta02_functional.hardware import (
        ThermalGuard,
        configure_determinism,
        enforce_vram_budget,
        verify_vramorama_lease,
    )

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
        log_path=a.out / "telemetry.jsonl",
    )
    if a.device == "cuda":
        guard.check("start")

    x, y, split, manifest = load_cache(a.dataset, a.cache)
    frozen_receipt = json.loads(a.receipt.read_text(encoding="utf-8"))
    case = next(c for c in frozen_receipt["cases"] if c["bits"] == manifest["bits"])
    cell = case["encoders"][manifest["encoder"]]
    if manifest["codebook_sha256"] != cell["codebook_sha256"]:
        raise ValueError("cache receipt/codebook mismatch")

    initial = init_numpy(x.shape[1], a.seed)
    t_dev = lambda v: torch.tensor(v, dtype=torch.float32, device=device)
    projection = t_dev(initial["projection"])
    base = t_dev(initial["core"])
    proj_sha_before = tensor_sha(projection)
    base_sha_before = tensor_sha(base)

    head = torch.nn.Parameter(t_dev(initial["head"]))
    bias = torch.nn.Parameter(t_dev(initial["bias"]))
    trainable: list[torch.nn.Parameter] = [] if a.arm == "frozen" else [head, bias]

    xa = t_dev(x)
    ya = t_dev(y)
    h = torch.tanh(xa @ projection).detach()
    train_ids = np.flatnonzero(split == "train")
    if len(train_ids) == 0:
        raise ValueError("empty training split")
    rng = np.random.default_rng(a.seed + 5000)

    theta = None
    bundle = None
    alpha = None
    indices = None
    A_mat = None
    B_mat = None
    rand_basis = None
    checkpoint_digest = None
    condition_audit = None
    anchor_error = 0.0
    anchor_bit_identical = True
    fd = None
    theta_sha_before = None

    effective_steps = 0 if a.arm == "frozen" else a.steps

    if a.arm == "direct":
        rr = np.random.default_rng(a.seed + 6000)
        A_mat = torch.nn.Parameter(t_dev(rr.normal(0.0, 0.1, (a.rank, WIDTH)).astype(np.float32)))
        B_mat = torch.nn.Parameter(t_dev(np.zeros((WIDTH, a.rank), dtype=np.float32)))
        trainable += [A_mat, B_mat]

        def core() -> torch.Tensor:
            return base + B_mat @ A_mat

    elif a.arm == "randsub":
        budget = 2 * WIDTH * a.rank
        rr = np.random.default_rng(a.seed + 6000)
        # Frozen random unit-Frobenius directions scaled by 0.1 (matching direct A scale)
        raw_u = rr.normal(0.0, 1.0, (budget, WIDTH * WIDTH)).astype(np.float32)
        norms = np.linalg.norm(raw_u, axis=1, keepdims=True)
        raw_u = (raw_u / np.maximum(norms, 1e-12)) * np.float32(0.1)
        rand_basis = torch.tensor(raw_u, dtype=torch.float32, device=device)
        del raw_u
        alpha = torch.nn.Parameter(torch.zeros(budget, dtype=torch.float32, device=device))
        trainable += [alpha]

        def core() -> torch.Tensor:
            return base + (alpha @ rand_basis).reshape(WIDTH, WIDTH)

    elif a.arm == "theta":
        from research.bpd_foundations.theta02_functional.lape_provider import OfflineLAPEProvider
        from research.bpd_foundations.theta02_functional.theta_adapter import DifferentiableThetaAdapter

        required = [a.theta_checkpoint, a.theta_manifest, a.theta_upstream, a.runtime_overlay]
        if any(v is None for v in required):
            raise ValueError("native Theta local checkpoint, manifest, upstream and runtime overlay required")
        state = {"core.weight": base.detach().cpu().contiguous()}
        if a.native_lape is not None:
            if a.native_lape_sha256 is None or file_sha(a.native_lape) != a.native_lape_sha256:
                raise ValueError("native LAPE artifact SHA mismatch")
            with np.load(a.native_lape, allow_pickle=False) as z:
                expected = "name: core.weight, shape: (256, 256)"
                if str(z["metadata"].item()) != expected or z["vector"].shape != (512,):
                    raise ValueError("native LAPE metadata or dimension mismatch")
                c = np.asarray(z["vector"], dtype=np.float32)
            if not np.isfinite(c).all() or float(np.linalg.norm(c)) <= 0.0:
                raise ValueError("invalid condition")
            condition = {"core.weight": torch.from_numpy((c / np.linalg.norm(c)).astype(np.float32))}
            condition_audit = {
                "mode": a.native_lape_label or "caller_pinned_native_lape",
                "sha256": a.native_lape_sha256,
                "metadata": expected,
                "provenance": a.native_lape_provenance or "caller_pinned_external_receipt",
            }
        else:
            if a.qwen_checkpoint is None or a.lape_bridge is None:
                raise ValueError("offline Qwen and LAPE bridge required for provider modes")
            provider = OfflineLAPEProvider(
                theta_dir=a.theta_checkpoint,
                qwen_dir=a.qwen_checkpoint,
                bridge_path=a.lape_bridge,
                cache_dir=None,
            )
            condition, audit = provider.resolve_state_dict(state, mode=a.lape_mode, seed=a.seed)
            provider.unload_qwen()
            condition_audit = {
                k: audit[k] for k in ("mode", "n_keys", "published_exact_hits", "translated_hits") if k in audit
            }
            if "wrong_store_indices" in audit:
                condition_audit["wrong_store_indices"] = audit["wrong_store_indices"]
            condition_audit["bridge_sha256"] = file_sha(a.lape_bridge)
            condition_audit["provider_mode"] = a.lape_mode

        theta = DifferentiableThetaAdapter(
            checkpoint_dir=a.theta_checkpoint,
            manifest_path=a.theta_manifest,
            runtime_overlay=a.runtime_overlay,
            theta_upstream=a.theta_upstream,
            device=a.device,
            offload_encoder_to_cpu=True,
            verify_hashes=True,
        )
        checkpoint_digest = file_sha(a.theta_manifest)
        theta_sha_before = model_params_sha(theta.pipeline.model)
        bundle = theta.encode_state_dict(
            state, condition, lape_audit=condition_audit, pad_windows=False, encode_on_gpu=False
        )
        z0 = bundle.z0_flat().to(device).detach()
        budget = 2 * WIDTH * a.rank
        if budget > z0.numel():
            raise ValueError("latent coordinate budget exceeds actual latent width")
        idx = np.sort(np.random.default_rng(a.seed + 6000).choice(z0.numel(), budget, replace=False))
        indices = torch.tensor(idx, device=device, dtype=torch.long)
        alpha = torch.nn.Parameter(torch.zeros(budget, device=device))
        trainable += [alpha]

        def core() -> torch.Tensor:
            z = z0.index_add(0, indices, alpha)
            return theta.decode_to_state_dict(
                bundle, bundle.unflatten_z(z), anchored=True, chunk_grad_checkpoint=a.grad_checkpoint
            )["core.weight"]

        with torch.no_grad():
            initial_core = core()
            anchor_error = float((initial_core - base).abs().max().item())
            anchor_bit_identical = bool(
                torch.equal(
                    initial_core.cpu().contiguous().view(torch.int32),
                    base.cpu().contiguous().view(torch.int32),
                )
            )
            if not anchor_bit_identical:
                raise RuntimeError("native anchor not bit-identical")

        # Finite-difference and VJP parity in deterministic training direction before optimization
        ix = train_ids[: min(64, len(train_ids))]
        direction = torch.ones_like(alpha) / np.sqrt(alpha.numel())

        def check_loss() -> torch.Tensor:
            g = torch.softmax(F.linear(h[ix] + torch.tanh(F.linear(h[ix], core())), head, bias), dim=1)
            return ((g - ya[ix]) ** 2).sum(1).mean()

        (grad,) = torch.autograd.grad(check_loss(), alpha)
        if not torch.isfinite(grad).all():
            raise RuntimeError("nonfinite native gradient")
        analytic = float((grad * direction).sum().item())
        eps = 0.01
        with torch.no_grad():
            alpha.copy_(eps * direction)
            plus = float(check_loss().item())
            alpha.copy_(-eps * direction)
            minus = float(check_loss().item())
            alpha.zero_()
        numeric = (plus - minus) / (2.0 * eps)
        fd = {
            "analytic": analytic,
            "finite_difference": numeric,
            "epsilon": eps,
            "absolute_error": abs(analytic - numeric),
        }
        if abs(analytic - numeric) > 0.0005 + 0.05 * abs(analytic):
            raise RuntimeError("native FD/VJP preflight failed")
    else:
        def core() -> torch.Tensor:
            return base

    def forward(ix: np.ndarray, w: torch.Tensor) -> torch.Tensor:
        return torch.softmax(F.linear(h[ix] + torch.tanh(F.linear(h[ix], w)), head, bias), dim=1)

    t0 = time.monotonic()
    step_losses: list[float] = []
    if effective_steps > 0:
        opt = torch.optim.Adam(trainable, lr=0.003)
        for step in range(effective_steps):
            ix = rng.choice(train_ids, a.batch, replace=True)
            w = core()
            g = forward(ix, w)
            loss = ((g - ya[ix]) ** 2).sum(1).mean()
            if not torch.isfinite(loss):
                raise RuntimeError("nonfinite loss")
            opt.zero_grad(set_to_none=True)
            loss.backward()
            if any(v.grad is None or not torch.isfinite(v.grad).all() for v in trainable):
                raise RuntimeError("missing or nonfinite gradient")
            if theta is not None and any(p.grad is not None for p in theta.pipeline.model.parameters()):
                raise RuntimeError("frozen Theta acquired gradients")
            opt.step()
            if step in (0, 63, 127, 255, effective_steps - 1):
                step_losses.append(round(float(loss.item()), 6))
            if a.device == "cuda" and step % 32 == 0:
                guard.check(f"train_{step}")
                res_mib = torch.cuda.max_memory_reserved() / (1024**2)
                if res_mib > 3072.0:
                    raise RuntimeError(f"Per-process CUDA reserved VRAM exceeded 3 GiB: {res_mib:.1f} MiB")

    elapsed = time.monotonic() - t0

    # Frozen-layer immutability audit after training
    proj_unchanged = tensor_sha(projection) == proj_sha_before
    base_unchanged = tensor_sha(base) == base_sha_before
    theta_unchanged = True if theta is None else (model_params_sha(theta.pipeline.model) == theta_sha_before)
    if not (proj_unchanged and base_unchanged and theta_unchanged):
        raise RuntimeError("Frozen parameters mutated during training")

    with torch.no_grad():
        final_core = core()
        delta_core = final_core - base
        delta_frob = float(delta_core.norm().item())
        base_frob = float(base.norm().item())
        scores = {}
        for name in ("train", "dev", "test"):
            ix = np.flatnonzero(split == name)
            approximation = float(((forward(ix, final_core) - ya[ix]) ** 2).sum(1).mean().item())
            d_val = float(cell["split_D"][name])
            scores[name] = {
                "D": d_val,
                "A_sampled": approximation,
                "total_estimate": d_val + approximation,
                "rows": int(len(ix)),
            }
        arrays = {
            "projection": projection.cpu().numpy(),
            "head": head.detach().cpu().numpy(),
            "bias": bias.detach().cpu().numpy(),
            "core": final_core.cpu().numpy(),
        }
        if alpha is not None:
            arrays["latent_delta"] = alpha.detach().cpu().numpy()
        if indices is not None:
            arrays["latent_indices"] = indices.cpu().numpy()
        if A_mat is not None and B_mat is not None:
            arrays["A"] = A_mat.detach().cpu().numpy()
            arrays["B"] = B_mat.detach().cpu().numpy()
        np.savez_compressed(a.out / "decoder.npz", **arrays)

    proc_vram_mib = process_gpu_vram_mib() if a.device == "cuda" else None
    max_alloc_bytes = int(torch.cuda.max_memory_allocated()) if a.device == "cuda" else None
    max_res_bytes = int(torch.cuda.max_memory_reserved()) if a.device == "cuda" else None
    if a.device == "cuda":
        guard.check("end")

    padding_fraction = None
    if bundle is not None:
        padding_fraction = 1.0 - float(bundle.total_params) / float(bundle.total_valid_tokens * 256)

    report = {
        "schema": "cq08-theta01-worker-v1",
        "bpd_commit": BPD_COMMIT,
        "run_label": a.run_label,
        "dataset_tag": f"b{manifest['bits']}_{manifest['encoder']}",
        "feature_kind": a.feature_kind,
        "arm": a.arm,
        "theta_executed": theta is not None,
        "theta_model_label": a.theta_label if theta is not None else None,
        "theta_total_parameters": None if theta is None else int(theta.total_parameters),
        "grad_checkpoint": bool(a.grad_checkpoint) if theta is not None else None,
        "condition": condition_audit,
        "theta_manifest_sha256": checkpoint_digest,
        "anchor_max_abs": anchor_error,
        "anchor_bit_identical_int32": anchor_bit_identical,
        "finite_difference": fd,
        "frozen_layers_unchanged": {
            "projection": proj_unchanged,
            "base_core": base_unchanged,
            "theta_model": theta_unchanged,
        },
        "core_delta_frob": round(delta_frob, 6),
        "core_delta_rel_frob": round(delta_frob / max(base_frob, 1e-12), 6),
        "codebook_sha256": manifest["codebook_sha256"],
        "contexts_sha256": manifest["contexts_sha256"],
        "cache_sha256": file_sha(a.cache),
        "receipt_sha256": file_sha(a.receipt),
        "embedding_dim": int(x.shape[1]),
        "seed": a.seed,
        "rank": a.rank if a.arm in ("direct", "randsub", "theta") else 0,
        "steps": effective_steps,
        "batch": a.batch,
        "scope": "registered step/batch budget" if (effective_steps, a.batch) == (512, 512) or a.arm == "frozen" else "smoke/development budget",
        "trainable_parameters": int(sum(v.numel() for v in trainable)),
        "adaptation_parameters": int(sum(v.numel() for v in trainable if v is not head and v is not bias)),
        "head_parameters": 0 if a.arm == "frozen" else int(head.numel() + bias.numel()),
        "weight_target_shape": [WIDTH, WIDTH],
        "latent_numel": None if bundle is None else int(bundle.latent_numel),
        "valid_tokens": None if bundle is None else int(bundle.total_valid_tokens),
        "token_padding_fraction": padding_fraction,
        "train_batch_loss_milestones": step_losses,
        "scores": scores,
        "device": a.device,
        "cuda_device_name": torch.cuda.get_device_name(0) if a.device == "cuda" else None,
        "vramorama_lease_id": lease_info["lease_id"] if lease_info else None,
        "torch": torch.__version__,
        "elapsed_seconds": round(elapsed, 4),
        "max_cuda_allocated_bytes": max_alloc_bytes,
        "max_cuda_reserved_bytes": max_res_bytes,
        "process_nvidia_smi_vram_mib": proc_vram_mib,
        "telemetry_summary": guard.summary() if a.device == "cuda" else None,
        "decoder_sha256": file_sha(a.out / "decoder.npz"),
        "cq04_authorization": "HEADROOM_BLOCKED",
    }
    (a.out / "metrics.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("dataset", "cache", "receipt", "bpd", "out"):
        p.add_argument("--" + flag, type=Path, required=True)
    for flag in (
        "vramorama",
        "theta-checkpoint",
        "theta-manifest",
        "theta-upstream",
        "runtime-overlay",
        "qwen-checkpoint",
        "lape-bridge",
        "native-lape",
    ):
        p.add_argument("--" + flag, type=Path)
    p.add_argument("--native-lape-sha256")
    p.add_argument("--native-lape-label")
    p.add_argument("--native-lape-provenance")
    p.add_argument("--run-label", default="")
    p.add_argument("--feature-kind", default="qwen3_embedding_0.6b")
    p.add_argument("--arm", choices=("frozen", "head", "direct", "randsub", "theta"), required=True)
    p.add_argument("--lape-mode", choices=("auto", "translated", "raw_qwen06", "wrong_metadata"), default="auto")
    p.add_argument("--seed", type=int, default=101)
    p.add_argument("--rank", type=int, choices=(8, 16), default=8)
    p.add_argument("--steps", type=int, default=512)
    p.add_argument("--batch", type=int, default=512)
    p.add_argument("--min-lease-mib", type=int, default=2560)
    p.add_argument("--grad-checkpoint", action="store_true")
    p.add_argument("--theta-label", default="theta-200M")
    p.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    a = p.parse_args()
    if a.steps < 0 or a.batch < 1:
        p.error("invalid training budget")
    print(json.dumps(run(a), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
