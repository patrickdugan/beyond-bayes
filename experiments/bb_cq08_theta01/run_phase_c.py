"""Phase C orchestrator: runs each matched CQ08-THETA-01 arm in an isolated child process.

Supports big Theta-1B (default) plus optional Theta-200M scale comparator arms across
Qwen3-Embedding-0.6B, AMD XDNA2 NPU Qwen3-Embedding-8B, and typed numeric feature suites.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
WORKER_PY = THIS_DIR / "worker.py"


def build_arm_specs(
    suite: str,
    seeds: list[int],
    native_lape_sha: str,
    mean_lape_sha: str,
    include_theta200m: bool = False,
) -> list[dict]:
    """Return ordered list of arm specs for a given dataset suite."""
    if suite == "primary_b8_adaptive_qwen06":
        arms = [
            {"label": "frozen", "arm": "frozen", "rank": 8, "steps": 0},
            {"label": "head", "arm": "head", "rank": 8, "steps": 512},
            {"label": "direct_r8", "arm": "direct", "rank": 8, "steps": 512},
            {"label": "direct_r16", "arm": "direct", "rank": 16, "steps": 512},
            {"label": "randsub_r8", "arm": "randsub", "rank": 8, "steps": 512},
            {"label": "theta1b_native_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_kind": "native_8b", "lape_sha": native_lape_sha},
            {"label": "theta1b_translated_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_mode": "translated"},
            {"label": "theta1b_raw_qwen06_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_mode": "raw_qwen06"},
            {"label": "theta1b_mean_lape_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_kind": "mean_lape", "lape_sha": mean_lape_sha},
            {"label": "theta1b_wrong_metadata_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_mode": "wrong_metadata"},
            {"label": "theta1b_native_r16", "arm": "theta", "model": "1b", "rank": 16, "steps": 512, "lape_kind": "native_8b", "lape_sha": native_lape_sha},
            {"label": "theta1b_translated_r16", "arm": "theta", "model": "1b", "rank": 16, "steps": 512, "lape_mode": "translated"},
        ]
        if include_theta200m:
            arms += [
                {"label": "theta200m_native_r8", "arm": "theta", "model": "200m", "rank": 8, "steps": 512, "lape_kind": "native_8b", "lape_sha": native_lape_sha},
                {"label": "theta200m_translated_r8", "arm": "theta", "model": "200m", "rank": 8, "steps": 512, "lape_mode": "translated"},
                {"label": "theta200m_wrong_metadata_r8", "arm": "theta", "model": "200m", "rank": 8, "steps": 512, "lape_mode": "wrong_metadata"},
            ]
    elif suite == "primary_b8_adaptive_qwen8b_npu":
        arms = [
            {"label": "frozen", "arm": "frozen", "rank": 8, "steps": 0},
            {"label": "head", "arm": "head", "rank": 8, "steps": 512},
            {"label": "direct_r8", "arm": "direct", "rank": 8, "steps": 512},
            {"label": "direct_r16", "arm": "direct", "rank": 16, "steps": 512},
            {"label": "randsub_r8", "arm": "randsub", "rank": 8, "steps": 512},
            {"label": "theta1b_native_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_kind": "native_8b", "lape_sha": native_lape_sha},
            {"label": "theta1b_translated_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_mode": "translated"},
            {"label": "theta1b_mean_lape_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_kind": "mean_lape", "lape_sha": mean_lape_sha},
            {"label": "theta1b_wrong_metadata_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_mode": "wrong_metadata"},
            {"label": "theta1b_native_r16", "arm": "theta", "model": "1b", "rank": 16, "steps": 512, "lape_kind": "native_8b", "lape_sha": native_lape_sha},
        ]
    elif suite == "expanded_b8_learned_qwen06":
        arms = [
            {"label": "frozen", "arm": "frozen", "rank": 8, "steps": 0},
            {"label": "head", "arm": "head", "rank": 8, "steps": 512},
            {"label": "direct_r8", "arm": "direct", "rank": 8, "steps": 512},
            {"label": "direct_r16", "arm": "direct", "rank": 16, "steps": 512},
            {"label": "theta1b_native_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_kind": "native_8b", "lape_sha": native_lape_sha},
            {"label": "theta1b_translated_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_mode": "translated"},
            {"label": "theta1b_wrong_metadata_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_mode": "wrong_metadata"},
        ]
    elif suite == "expanded_b8_adaptive_numeric":
        arms = [
            {"label": "frozen", "arm": "frozen", "rank": 8, "steps": 0},
            {"label": "head", "arm": "head", "rank": 8, "steps": 512},
            {"label": "direct_r8", "arm": "direct", "rank": 8, "steps": 512},
            {"label": "direct_r16", "arm": "direct", "rank": 16, "steps": 512},
            {"label": "randsub_r8", "arm": "randsub", "rank": 8, "steps": 512},
            {"label": "theta1b_native_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_kind": "native_8b", "lape_sha": native_lape_sha},
            {"label": "theta1b_translated_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_mode": "translated"},
            {"label": "theta1b_mean_lape_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_kind": "mean_lape", "lape_sha": mean_lape_sha},
            {"label": "theta1b_wrong_metadata_r8", "arm": "theta", "model": "1b", "rank": 8, "steps": 512, "lape_mode": "wrong_metadata"},
        ]
    else:
        raise ValueError(f"Unknown suite: {suite}")

    specs = []
    for seed in seeds:
        for arm in arms:
            specs.append({**arm, "seed": seed, "suite": suite})
    return specs


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--suite",
        required=True,
        choices=(
            "primary_b8_adaptive_qwen06",
            "primary_b8_adaptive_qwen8b_npu",
            "expanded_b8_learned_qwen06",
            "expanded_b8_adaptive_numeric",
        ),
    )
    p.add_argument("--dataset", type=Path, required=True)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--feature-kind", required=True)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--bpd", type=Path, required=True)
    p.add_argument("--theta1b-checkpoint", type=Path, required=True)
    p.add_argument("--theta1b-manifest", type=Path, required=True)
    p.add_argument("--theta200m-checkpoint", type=Path)
    p.add_argument("--theta200m-manifest", type=Path)
    p.add_argument("--include-theta200m", action="store_true")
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
    p.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    p.add_argument("--seeds", type=int, nargs="+", default=[101, 202])
    p.add_argument("--work-out", type=Path, required=True)
    p.add_argument("--summary-out", type=Path, required=True)
    a = p.parse_args()

    specs = build_arm_specs(a.suite, a.seeds, a.native_lape_sha256, a.mean_lape_sha256, a.include_theta200m)
    results = []
    t_suite0 = time.monotonic()

    for idx, spec in enumerate(specs, 1):
        run_id = f"{spec['label']}_s{spec['seed']}"
        arm_out = a.work_out / a.suite / run_id
        metrics_file = arm_out / "metrics.json"
        if metrics_file.is_file():
            rep = json.loads(metrics_file.read_text(encoding="utf-8"))
            print(f"[{idx}/{len(specs)}] CACHED {a.suite}/{run_id}: test_A={rep['scores']['test']['A_sampled']:.6f}", flush=True)
            results.append(rep)
            continue

        cmd = [
            sys.executable,
            str(WORKER_PY),
            "--dataset", str(a.dataset),
            "--cache", str(a.cache),
            "--receipt", str(a.receipt),
            "--bpd", str(a.bpd),
            "--out", str(arm_out),
            "--arm", spec["arm"],
            "--rank", str(spec["rank"]),
            "--steps", str(spec["steps"]),
            "--batch", "512",
            "--seed", str(spec["seed"]),
            "--device", a.device,
            "--min-lease-mib", str(a.min_lease_mib),
            "--run-label", run_id,
            "--feature-kind", a.feature_kind,
        ]
        if a.vramorama is not None:
            cmd += ["--vramorama", str(a.vramorama)]
        if spec["arm"] == "theta":
            if spec.get("model") == "200m":
                cmd += [
                    "--theta-checkpoint", str(a.theta200m_checkpoint),
                    "--theta-manifest", str(a.theta200m_manifest),
                    "--theta-label", "theta-200M",
                ]
            else:
                cmd += [
                    "--theta-checkpoint", str(a.theta1b_checkpoint),
                    "--theta-manifest", str(a.theta1b_manifest),
                    "--theta-label", "theta-1B",
                    "--grad-checkpoint",
                ]
            cmd += [
                "--theta-upstream", str(a.theta_upstream),
                "--runtime-overlay", str(a.runtime_overlay),
            ]
            if spec.get("lape_kind") == "native_8b":
                cmd += [
                    "--native-lape", str(a.native_lape),
                    "--native-lape-sha256", a.native_lape_sha256,
                    "--native-lape-label", "native_qwen3_embedding_8b_npu",
                    "--native-lape-provenance", "lape_provenance_v1.json (Qwen/Qwen3-Embedding-8B XDNA2 NPU Q4_1, cal cos 0.9495-0.9674)",
                ]
            elif spec.get("lape_kind") == "mean_lape":
                cmd += [
                    "--native-lape", str(a.mean_lape),
                    "--native-lape-sha256", a.mean_lape_sha256,
                    "--native-lape-label", "fit_mean_lape_control",
                    "--native-lape-provenance", "PR #326 bridge.npz unit-normalized fit mean",
                ]
            else:
                cmd += [
                    "--qwen-checkpoint", str(a.qwen_checkpoint),
                    "--lape-bridge", str(a.lape_bridge),
                    "--lape-mode", spec["lape_mode"],
                ]

        t0 = time.monotonic()
        print(f"[{idx}/{len(specs)}] RUN {a.suite}/{run_id} ...", flush=True)
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            print(f"FAILED {run_id} (rc={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}", flush=True)
            raise SystemExit(proc.returncode)
        rep = json.loads(metrics_file.read_text(encoding="utf-8"))
        dt = time.monotonic() - t0
        print(
            f"  DONE {run_id} in {dt:.1f}s (train={rep['elapsed_seconds']:.1f}s) | "
            f"params={rep['trainable_parameters']} | "
            f"train_A={rep['scores']['train']['A_sampled']:.6f} dev_A={rep['scores']['dev']['A_sampled']:.6f} "
            f"test_A={rep['scores']['test']['A_sampled']:.6f} | "
            f"peak_alloc={(rep['max_cuda_allocated_bytes'] or 0)/(1024**2):.1f}MiB",
            flush=True,
        )
        results.append(rep)

    bundle = {
        "schema": "cq08-theta01-phase-c-suite-v1",
        "suite": a.suite,
        "feature_kind": a.feature_kind,
        "seeds": a.seeds,
        "device": a.device,
        "suite_wall_seconds": round(time.monotonic() - t_suite0, 2),
        "n_runs": len(results),
        "runs": results,
        "cq04_authorization": "HEADROOM_BLOCKED",
    }
    a.summary_out.parent.mkdir(parents=True, exist_ok=True)
    a.summary_out.write_text(json.dumps(bundle, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote suite summary ({len(results)} runs) -> {a.summary_out}", flush=True)


if __name__ == "__main__":
    main()
