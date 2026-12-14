# BB-CQ-08-THETA-01

Local native execution of [NEON_GOAL.md](../bb_cq08/NEON_GOAL.md) using `weightspacelabs/theta-1B` (`942.5M` params) and `weightspacelabs/theta-200M` (`216.2M` params) integrated via pinned `MoralityLabAI/BPD` commit `d5e4f666eda5a9f0ed7466fda692009ba0cf6f50`, alongside `Qwen/Qwen3-Embedding-0.6B` and AMD Ryzen AI XDNA2 NPU `Qwen/Qwen3-Embedding-8B` / `Theta-1B` runners.

## Contents

- [PROTOCOL.md](PROTOCOL.md) — Registered protocol and pre-Phase-C Theta-1B/NPU amendment
- [RESULTS.md](RESULTS.md) — Full Phase A, Phase B, XDNA2 NPU, and Phase C (68-run) results
- [phase_a_eval.py](phase_a_eval.py) — Phase A cache verification, 256-wide adapter fits, and typed numeric feature control
- [build_lape_bundle.py](build_lape_bundle.py) — Offline LAPE provenance & 8B/0.6B/mean/sham vector audit
- [cache_contexts_qwen8b_npu.py](cache_contexts_qwen8b_npu.py) — AMD XDNA2 NPU `Qwen3-Embedding-8B` context cache generator (`0 MiB` GPU VRAM)
- [theta1b_npu_audit.py](theta1b_npu_audit.py) — AMD XDNA2 NPU `Theta-1B` forward/description steering + norm-matched random control
- [preflight.py](preflight.py) — Phase B anchor, detokenizer, 2-step FD/VJP, frozen-layer, CPU/CUDA parity, and VRAM audit
- [worker.py](worker.py) — Single-arm isolated training worker (bitwise verified against `experiments/bb_cq08/native_bpd_worker.py`)
- [run_phase_c.py](run_phase_c.py) — Phase C multi-suite isolated-process orchestrator
- [summarize.py](summarize.py) — Receipt integrity, local-path leak check, and markdown table renderer
- [test_theta01.py](test_theta01.py) — Source-only contract tests (no external checkpoints required)
- [results/](results/) — Compact JSON receipts (external weights and `.npz` caches stay out of Git)

## Source-only verification

```sh
cd experiments/bb_cq08_theta01
python -m unittest test_theta01 -v
python summarize.py
```

`cq04_authorization` remains `HEADROOM_BLOCKED`.
