# BB-CQ-08-THETA-01: Native Theta-1B / Theta-200M and Qwen3-Embedding Revision Decoder Results

14 December 2026. Bounded local development execution of [NEON_GOAL.md](../bb_cq08/NEON_GOAL.md) on top of committed BB-CQ-08 (`8dfdd647b72ad86009aedda604c2a6efb669120c`, merged into `main` at `c75a32a`), following [PROTOCOL.md](PROTOCOL.md) (including the pre-Phase-C amendment scaling primary native runs to `weightspacelabs/theta-1B` and executing non-differentiable `Qwen/Qwen3-Embedding-8B` and `Theta-1B` inference on the AMD Ryzen AI XDNA2 NPU).

**Scope & authorization boundary:** Finite synthetic development gym (`n=12, j=6, b in {4, 8}`, 924 schedules split 646 train / 139 dev / 139 test). No protected ECA-04 roots were accessed. `cq04_authorization` remains **`HEADROOM_BLOCKED`**. No real-world action authority or neural confirmation claim follows from these results.

## Executive summary

1. **Direct low-rank adaptation strictly dominates anchored Theta latent optimization** across all three feature representations (`Qwen3-Embedding-0.6B`, `Qwen3-Embedding-8B` XDNA2 NPU, and `typed numeric`), both matched parameter budgets (`4,867` and `8,963`), and both seeds (`101` and `202`):
   - On `b=8 adaptive_prefix` (`Qwen3-0.6B`): `direct_r8` reaches mean test `A = 0.124731` (`10.4 s`, `151.2 MiB`) vs `theta1b_native_r8 = 0.288685` (`134.4 s`, `2,517.5 MiB`) and `theta200m_native_r8 = 0.342244` (`44.4 s`, `737.5 MiB`). At `8,963` trainable parameters: `direct_r16 = 0.122798` (`8.6 s`) vs `theta1b_native_r16 = 0.244387` (`160.6 s`).
   - On `b=8 adaptive_prefix` (`typed numeric`): `direct_r16` reaches `A = 0.001509` (total `D + A = 0.029706`, within `0.0015` of the exact `b=8` information floor `D_test = 0.028197`), vs `theta1b_native_r8 = 0.011724`.
2. **Scaling Theta 5× (`200M -> 1B`) and doubling latent coordinates (`4,096 -> 8,192`) both improve Theta over `head` and matched-parameter `randsub_r8`:**
   - At identical `4,867` trainable parameters (`Qwen3-0.6B`), `theta1b_native_r8` (`0.2887`) beats `theta200m_native_r8` (`0.3422`, `-0.0535`), matched random 4,096-D linear weight subspace `randsub_r8` (`0.3466`, `-0.0579`), and `head` (`0.4162`, `-0.1275`). The same ordering holds on `Qwen3-8B NPU` (`0.3225 < 0.3613 < 0.4139`) and `typed numeric` (`0.01172 < 0.02115 < 0.04145`).
3. **Negative control on LAPE metadata conditioning and zero-shot NPU description steering (preserved explicitly):**
   - Across all three suites, both Theta scales (`1B` and `200M`), and both seeds (`101` and `202`), **LAPE controls (`wrong_metadata`, `fit_mean`, and unbridged `raw_qwen06`) matched or slightly beat native 8B LAPE and translated 0.6B LAPE**. On synthetic randomly-initialized `core.weight (256, 256)`, Theta's gain over `randsub_r8` comes from decoder Jacobian expressivity/scale, not semantic LAPE conditioning.
   - Similarly, on the AMD XDNA2 NPU (`0 MiB` VRAM), zero-shot description steering (`W_0 + G_NPU(z_0, c, desc) - G_NPU(z_0, c, null)`) lowered head-only test `A` from `0.4146 -> 0.3973` (Qwen0.6B) and `0.4183 -> 0.4123` (Qwen8B-NPU), but a **norm-matched random weight perturbation** (`||delta||_F = 16.259`) beat it (`0.3846` and `0.3934`), confirming a `tanh` gain-scale artifact rather than semantic steering.
4. **Input representation dominates decoder scale:** Structured typed numeric features (`A_test = 0.0015–0.0019`) outperform frozen text embeddings of canonical hex-mask strings by `~80–105×`, whether embedded by `Qwen3-Embedding-0.6B` (`0.1228–0.1247`) or `Qwen3-Embedding-8B` XDNA2 NPU (`0.1591–0.1625`).

## Phase A: CPU pilot replay, exports, Qwen3-Embedding caches, and numeric control

- **CPU pilot replay & regression checks:**
  - `experiments/bb_cq08` unit tests (`test_gym`, `test_native_contract`): `9/9 OK` (`numpy==2.2.6`, single-threaded BLAS).
  - `gym.py --check results/pilot_v1.json`: **`PASS: CQ08 finite mappings, rational commitments and numeric score replay`**.
  - Predecessor/archive checks: immutable archive tree hash `45b100b2707593c4d77e01c640e502273b8ae740`, `archive/ace_v010_cq05` `300/300` tests + all 5 exact receipt replays `PASS`, `bb_cq06` `7/7` + replay `PASS`, `bb_cq07` `8/8` + replay `PASS`.
- **Offline context caches:** All four `(bits, encoder)` exports `(8192 train, 2048 dev, 2048 test)` were embedded offline in separate processes with SHA-256 inventory verification via `Qwen/Qwen3-Embedding-0.6B` (`97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3`, `dim=1024`, left-pad last-token L2-normalized FP32), and `b8_adaptive_prefix` (`11,881` unique contexts, `321,435` tokens) was additionally embedded on the **AMD Ryzen AI XDNA2 NPU (`0 MiB` GPU VRAM)** via `Qwen/Qwen3-Embedding-8B` (`qwen3-embedding-8b-npu`, `dim=1024` Matryoshka, `151.53 tok/s`, `94,176` NPU dispatches).

### Phase A 256-wide NumPy cached adapter summary (mean across seeds 101 & 202, test split)

Receipt: [phase_a_v1.json](results/phase_a_v1.json) and [phase_a_qwen8b_npu_v1.json](results/phase_a_qwen8b_npu_v1.json).

| Case | Unique contexts | Exact test `D` | Qwen0.6B `head` `A` | Qwen0.6B `rank8` `A` | Qwen8B-NPU `head` `A` | Qwen8B-NPU `rank8` `A` | Numeric L2 `head` `A` | Numeric L2 `rank8` `A` | Numeric raw `rank8` `A` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `b4_adaptive_prefix` | 10,189 | 0.059339 | 0.392243 | 0.086158 | — | — | 0.023344 | 0.000649 | 0.001252 |
| `b4_learned_lookup` | 10,383 | 0.063594 | 0.394022 | 0.092466 | — | — | 0.022820 | 0.001483 | 0.002083 |
| `b8_adaptive_prefix` | 11,881 | 0.028197 | 0.416952 | 0.127141 | 0.413220 | 0.164963 | 0.039171 | 0.001592 | 0.003197 |
| `b8_learned_lookup` | 11,886 | 0.027885 | 0.423462 | 0.136647 | — | — | 0.039545 | 0.001279 | 0.003409 |

## Phase B: Pinned BPD integration, LAPE provenance, preflight, and XDNA2 NPU audit

- **Pinned BPD checkout:** `MoralityLabAI/BPD` commit `d5e4f666eda5a9f0ed7466fda692009ba0cf6f50` (unmodified `research/bpd_foundations/theta02_functional`).
- **LAPE provenance ([lape_provenance_v1.json](results/lape_provenance_v1.json)):**
  - `"name: core.weight, shape: (256, 256)"` has `0` exact hits in the `1,589,944`-row published `lape_index.json`; `auto` falls back to the PR #326 ridge bridge (`bridge_sha256: 45553591...`, `auto_vs_translated_max_abs = 0.0`).
  - **Recorded local BF16 blocker:** Local BF16 `Qwen/Qwen3-Embedding-8B` snapshot shards 1 and 3 failed SHA-256 verification against `verified.json` (`model-00001-of-00004.safetensors` and `model-00003-of-00004.safetensors`) and were refused. Native 8B LAPE was generated instead from the verified local XDNA2 NPU checkpoint `qwen3-embedding-8b-npu` (`manifest_sha256: 649357d6...`, `0 MiB` GPU VRAM), calibrated on four exact published `lape.safetensors` rows at cosines **`0.9674`, `0.9635`, `0.9599`, and `0.9495`**.
  - Target vector cosines vs native 8B LAPE on `core.weight (256, 256)`: `translated_qwen06b = 0.8271`, `fit_mean = 0.7756`, `wrong_metadata (s101/s202) = 0.7121 / 0.5811`, `raw_qwen06b = -0.0045`.
- **Preflight audits (`preflight_pass = true` on both models):**

| Check | `weightspacelabs/theta-200M` ([receipt](results/phase_b_preflight_theta200m_v1.json)) | `weightspacelabs/theta-1B` ([receipt](results/phase_b_preflight_theta1b_v1.json)) |
| --- | ---: | ---: |
| Total / Encoder (CPU) / Decoder (CUDA) params | 216.2M / 104.8M / 111.4M | 942.5M / 461.5M / 480.9M |
| Target tensor tokens / padding / latents | 256 / `0.0` / 32,768 | 256 / `0.0` / 32,768 |
| Anchored init `max_abs` / `int32` bitwise equal | `0.0` / `true` | `0.0` / `true` |
| Upstream detokenizer `max_abs` | `0.0` | `0.0` |
| Deterministic encode & decode bitwise equal | `true` / `true` | `true` / `true` |
| Frozen Theta & base/proj gradient-free | `true` / `true` | `true` / `true` |
| 2-step FD vs VJP rel err (`eps=0.01/0.005`) | `0.003029` (half-step `0.007427`) | `0.000827` (half-step `0.001061`) |
| CPU vs CUDA FP32 `max_abs` / `rel_l2` | `2.05e-7` / `2.69e-5` (`PASS`) | `1.77e-6` / `3.55e-6` (`PASS`) |
| Peak CUDA allocated / reserved (`<= 3 GiB`) | `690.2` / `702.0 MiB` (`PASS`) | `2,468.6` / `2,494.0 MiB` (`PASS`) |
| Single fwd+bwd step latency (RTX 5080) | `47.0 ms` | `313.0 ms` (grad checkpoint) |

- **Verbatim `experiments/bb_cq08/native_bpd_worker.py` CPU smoke & parity ([smoke_verbatim_v1.json](results/smoke_verbatim_v1.json)):** Separately labeled CPU smoke (`steps=8` for `head` and `direct_r8`, `steps=2` for `theta` with native 8B LAPE) passed end-to-end (`anchor_max_abs = 0.0`, FD error `3.02e-6`) with **exact bitwise `decoder_sha256` parity** against `experiments/bb_cq08_theta01/worker.py`.
- **AMD XDNA2 NPU `Theta-1B` + `Qwen3-Embedding-8B` zero-shot description steering audit (`0 MiB` GPU VRAM, seed 101):**
  - On `Qwen3-0.6B` cache ([theta1b_npu_audit_v1.json](results/theta1b_npu_audit_v1.json)): base trained head `test A = 0.414649`, NPU description-steered `0.397310`, **norm-matched random perturbation (`||delta||_F = 16.259`) `0.384622`**.
  - On `Qwen3-8B NPU` cache ([theta1b_npu_audit_qwen8b_v1.json](results/theta1b_npu_audit_qwen8b_v1.json)): base trained head `test A = 0.418342`, NPU description-steered `0.412318`, **norm-matched random perturbation `0.393432`**.

## Phase C: Matched 512-step training matrices (seeds 101 & 202, batch 512, Adam lr=0.003)

All 68 runs below executed one arm per isolated process under admitted `vramorama` leases (`<= 3 GiB` per-process cap, `0` nonfinite gradients/losses, `0` thermal hard stops, frozen Theta/projection/base SHA-256 equality verified post-training). Exact test split information loss for `b=8 adaptive_prefix` is `D_test = 0.028197`.

### Suite 1: `b=8 adaptive_prefix`, `Qwen3-Embedding-0.6B` contexts (30 runs, [receipt](results/phase_c_primary_b8_adaptive_qwen06_v1.json))

| Arm | Trainable params | Mean Train A | Mean Dev A | Mean Test A | Seed 101 Test A | Seed 202 Test A | Mean Test D+A | Mean Train s | Peak Alloc MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `frozen` | 0 | 0.533014 | 0.531815 | 0.532587 | 0.531749 | 0.533425 | 0.560784 | 0.0 | 117.6 |
| `head` | 771 | 0.417342 | 0.411916 | 0.416154 | 0.414649 | 0.417660 | 0.444351 | 9.0 | 150.7 |
| `direct_r8` | 4,867 | 0.114130 | 0.119401 | **0.124731** | 0.118615 | 0.130847 | 0.152928 | 10.4 | 151.2 |
| `direct_r16` | 8,963 | 0.110396 | 0.116491 | **0.122798** | 0.118324 | 0.127272 | 0.150995 | 8.6 | 151.3 |
| `randsub_r8` | 4,867 | 0.347537 | 0.344990 | 0.346600 | 0.340524 | 0.352676 | 0.374797 | 11.3 | 1,175.2 |
| `theta1b_native_r8` | 4,867 | 0.289176 | 0.288128 | 0.288685 | 0.282383 | 0.294988 | 0.316882 | 134.4 | 2,517.5 |
| `theta1b_translated_r8` | 4,867 | 0.288717 | 0.287375 | 0.288898 | 0.282877 | 0.294918 | 0.317094 | 130.7 | 2,517.5 |
| `theta1b_raw_qwen06_r8` | 4,867 | 0.281969 | 0.282113 | 0.281996 | 0.277680 | 0.286312 | 0.310193 | 132.1 | 2,517.5 |
| `theta1b_mean_lape_r8` | 4,867 | 0.284661 | 0.283746 | 0.284361 | 0.277284 | 0.291438 | 0.312558 | 137.0 | 2,517.5 |
| `theta1b_wrong_metadata_r8` | 4,867 | 0.282954 | 0.282530 | 0.282691 | 0.276780 | 0.288603 | 0.310888 | 177.9 | 2,517.5 |
| `theta1b_native_r16` | 8,963 | 0.244426 | 0.245075 | 0.244387 | 0.238414 | 0.250359 | 0.272584 | 160.6 | 2,517.6 |
| `theta1b_translated_r16` | 8,963 | 0.244421 | 0.245879 | 0.244020 | 0.239307 | 0.248733 | 0.272217 | 148.2 | 2,517.6 |
| `theta200m_native_r8` | 4,867 | 0.343685 | 0.340356 | 0.342244 | 0.327103 | 0.357385 | 0.370441 | 44.4 | 737.5 |
| `theta200m_translated_r8` | 4,867 | 0.342869 | 0.341152 | 0.340816 | 0.324203 | 0.357429 | 0.369013 | 48.1 | 737.5 |
| `theta200m_wrong_metadata_r8` | 4,867 | 0.332411 | 0.331476 | 0.331696 | 0.332126 | 0.331265 | 0.359892 | 52.5 | 737.5 |

### Suite 2: `b=8 adaptive_prefix`, `Qwen3-Embedding-8B` XDNA2 NPU contexts (20 runs, [receipt](results/phase_c_primary_b8_adaptive_qwen8b_npu_v1.json))

| Arm | Trainable params | Mean Train A | Mean Dev A | Mean Test A | Seed 101 Test A | Seed 202 Test A | Mean Test D+A | Mean Train s | Peak Alloc MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `frozen` | 0 | 0.535195 | 0.533980 | 0.534871 | 0.540433 | 0.529310 | 0.563068 | 0.0 | 117.6 |
| `head` | 771 | 0.409066 | 0.406429 | 0.413938 | 0.418342 | 0.409534 | 0.442135 | 6.9 | 150.7 |
| `direct_r8` | 4,867 | 0.137429 | 0.151615 | **0.162458** | 0.155387 | 0.169530 | 0.190655 | 7.9 | 151.2 |
| `direct_r16` | 8,963 | 0.131345 | 0.143086 | **0.159063** | 0.155230 | 0.162896 | 0.187260 | 8.5 | 151.3 |
| `randsub_r8` | 4,867 | 0.351956 | 0.352220 | 0.361316 | 0.368795 | 0.353836 | 0.389512 | 13.1 | 1,175.2 |
| `theta1b_native_r8` | 4,867 | 0.311585 | 0.315352 | 0.322497 | 0.325669 | 0.319325 | 0.350694 | 121.0 | 2,517.5 |
| `theta1b_translated_r8` | 4,867 | 0.309390 | 0.313290 | 0.320563 | 0.324567 | 0.316559 | 0.348760 | 153.1 | 2,517.5 |
| `theta1b_mean_lape_r8` | 4,867 | 0.304088 | 0.308611 | 0.316030 | 0.318384 | 0.313675 | 0.344226 | 177.2 | 2,517.5 |
| `theta1b_wrong_metadata_r8` | 4,867 | 0.306117 | 0.310684 | 0.318327 | 0.324038 | 0.312616 | 0.346524 | 132.3 | 2,517.5 |
| `theta1b_native_r16` | 8,963 | 0.275957 | 0.280072 | 0.287927 | 0.287970 | 0.287884 | 0.316124 | 136.7 | 2,517.6 |

### Suite 3: `b=8 adaptive_prefix`, typed numeric L2 features (18 runs, [receipt](results/phase_c_expanded_b8_adaptive_numeric_v1.json))

| Arm | Trainable params | Mean Train A | Mean Dev A | Mean Test A | Seed 101 Test A | Seed 202 Test A | Mean Test D+A | Mean Train s | Peak Alloc MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `frozen` | 0 | 0.575556 | 0.575799 | 0.573673 | 0.597763 | 0.549584 | 0.601870 | 0.0 | 71.2 |
| `head` | 771 | 0.040701 | 0.039581 | 0.041445 | 0.043573 | 0.039316 | 0.069641 | 25.6 | 104.2 |
| `direct_r8` | 4,867 | 0.001431 | 0.001676 | **0.001856** | 0.001827 | 0.001885 | 0.030053 | 8.2 | 104.8 |
| `direct_r16` | 8,963 | 0.001168 | 0.001335 | **0.001509** | 0.001499 | 0.001520 | 0.029706 | 9.2 | 104.8 |
| `randsub_r8` | 4,867 | 0.020287 | 0.019788 | 0.021150 | 0.022248 | 0.020053 | 0.049347 | 11.6 | 1,128.8 |
| `theta1b_native_r8` | 4,867 | 0.010809 | 0.010810 | 0.011724 | 0.012055 | 0.011392 | 0.039921 | 118.9 | 2,471.0 |
| `theta1b_translated_r8` | 4,867 | 0.010102 | 0.010138 | 0.011035 | 0.011660 | 0.010411 | 0.039232 | 110.6 | 2,471.0 |
| `theta1b_mean_lape_r8` | 4,867 | 0.010174 | 0.010197 | 0.011109 | 0.011620 | 0.010597 | 0.039306 | 106.3 | 2,471.0 |
| `theta1b_wrong_metadata_r8` | 4,867 | 0.009960 | 0.009935 | 0.010838 | 0.011916 | 0.009760 | 0.039035 | 106.5 | 2,471.0 |

## Parameter, compute, and memory matching

Equal trainable parameter count (`4,867` or `8,963`) is **not** equal compute:
- `direct_r8` (`4,867` params) computes one `(256, 8) @ (8, 256)` product per step (`~8–10 s` for 512 steps, `105–151 MiB` peak allocated VRAM).
- `theta200m` (`4,867` params) backpropagates through 8 frozen decoder transformer blocks (`111.4M` params, `~44–52 s`, `737.5 MiB` peak allocated VRAM, ~5× wall time).
- `theta1b` (`4,867` params) backpropagates through 16 frozen decoder transformer blocks with gradient checkpointing (`480.9M` params, `~106–178 s`, `2,471–2,518 MiB` peak allocated VRAM, ~13–17× wall time).
- NPU-only paths (`Qwen3-Embedding-8B` context/LAPE embedding and `Theta-1B` forward/description steering) run with **`0 MiB` discrete GPU VRAM** on the AMD Ryzen AI XDNA2 NPU; PyTorch CUDA is used strictly where VJP autograd through `G_Theta` is required.

## Provenance digests (external checkpoints excluded from Git)

- Pinned BPD commit: `d5e4f666eda5a9f0ed7466fda692009ba0cf6f50`
- `weightspacelabs/theta-1B` (`93e53379c0107bf235c4e0d9e543004cc3cc3694`) manifest SHA-256: `eca08023e79ac0c1a592e7799945e39c7b0120af44ae1ec34101fafbbe28586c` (`model/model.safetensors`: `2ca23496ba17618cb3cc18fe59cbd0c42d2026b8f41133be8bcf09f6f1f17180`)
- `weightspacelabs/theta-200M` (`0c0c5ffcf657ee1239c92edbdcfc9d912e87f8b5`) manifest SHA-256: `9f638a8a3b106569af12330c0d5ae71d2b91a404b00355d7138804b4f40a5ae4` (`model/model.safetensors`: `b0cf54a408762e83673edb3308c3c2f752a840911eecf8090d5d78cdd1c12bbc`)
- `Qwen/Qwen3-Embedding-0.6B` (`97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3`) inventory SHA-256: `144c408e4705029cc15ee0487ce7648ed737de1eaa3125f8ed6c41e8fd7f38d8`
- `qwen3-embedding-8b-npu` manifest SHA-256: `649357d61ef81364adab79cb431dfbcafb08422b0d3c8eb60616adc49e49e115`
- `theta-1b-npu` manifest SHA-256: `d9cc8d793b22cebaa6d66feff03fce8a0c129e1b7c48f2fc28459cf5e467d1c2`
- PR #326 0.6B-to-8B LAPE ridge bridge SHA-256: `455535911cadef6f62bda3e8eba0ddd27b9bb7ffa26e7812c8534d8ddf466a67`
- Native 8B LAPE NPZ SHA-256: `f607c3562ed0bfe6bc65db8c3201a788cfcd05b34171a4fd5794d3d537bd2606`
- Fit-mean LAPE NPZ SHA-256: `877d38e464a9a64bceab34296b7690fac56a5d49cf16370a83e4bf0ffb470392`
- Frozen CQ08 pilot receipt (`experiments/bb_cq08/results/pilot_v1.json`) SHA-256: `97cf9625b0b377557673e7f2273247f26fdeaca4c336ac0e5f2f2df5c4c74890`

## Verification & reproduction

Source-only tests and receipt integrity audit (no external checkpoints required):

```sh
cd experiments/bb_cq08_theta01
python -m unittest test_theta01 -v
python summarize.py
```

All 10 committed JSON receipts under `results/` pass `summarize.py` with `0` local path leaks and `cq04_authorization == "HEADROOM_BLOCKED"`.
