# BB-CQ-08-THETA-01: Native Qwen3-Embedding and Theta-200M Revision Decoder Study

14 December 2026. Bounded local development study implementing [NEON_GOAL.md](../bb_cq08/NEON_GOAL.md) from the committed [BB-CQ-08 result](../bb_cq08/RESULTS.md) (`8dfdd647b72ad86009aedda604c2a6efb669120c`, merged into `main` at `c75a32a`). Registered before executing native Qwen embedding generation or Theta-200M training.

## Scope, boundaries, and immutability

- Synthetic finite development gym on the frozen CQ05–CQ08 law (`n=12`, `j=6`, `b in {4, 8}`, 924 schedules split 646 train / 139 dev / 139 test by SHA-256 order).
- No protected ECA-04 roots are accessed. `cq04_authorization` remains `HEADROOM_BLOCKED`. No neural confirmation or real-world action authority claim follows from this study.
- All historical archives (`archive/ace_v010_cq05/`), predecessor studies (`experiments/bb_cq06/`, `experiments/bb_cq07/`), and frozen source-hashed CQ08 pilot files (`experiments/bb_cq08/PROTOCOL.md`, `gym.py`, `test_gym.py`, `requirements.txt`, `theta_bridge.py`, `THETA_GYM.md`, `NEON_GOAL.md`, `results/pilot_v1.json`) remain unmodified.
- External model weights, raw embedding caches, and large `.npz` parameter dumps remain outside Git; only reproducible code, unit tests, compact JSON receipts, SHA-256 provenance digests, and markdown analysis are committed.

## Information contract

The revision decoder receives only legal public contract inputs `(T, retained_mask, q)` (plus static public `(n, j, b)` and frozen public codebook descriptors in the typed numeric feature control). No realized old bit vector `X`, hidden regime `K`, target posterior `p_T`, or sample ID enters any context text or feature vector. Training uses training-schedule rows exclusively; `dev` is reserved for registered diagnostics/model selection (none performed here; fixed 512-step budget); `test` is evaluated once at frozen final checkpoints.

Exact full-population and split information loss `D(T)` comes from the frozen CQ08 receipt (`results/pilot_v1.json`). All learned decoder arms report sampled approximation error `A_sampled` on the exported `(8192, 2048, 2048)` split rows alongside exact split `D` and `D + A_sampled`.

## Phase A: CPU replay, exports, offline Qwen3-Embedding-0.6B caches, and numeric control

1. Run `experiments/bb_cq08` unit tests (`test_gym`, `test_native_contract`) and replay `gym.py --check results/pilot_v1.json` with pinned `numpy==2.2.6` and single-threaded BLAS (`OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`).
2. Export all four `(bits, encoder)` cases (`b in {4, 8}`, `encoder in {adaptive_prefix, learned_lookup}`) via `theta_bridge.py export`.
3. In separate offline processes (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`), verify the full SHA-256 inventory of local `Qwen/Qwen3-Embedding-0.6B` (revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3`) and generate unique-context embedding caches (`dim=1024`, left padding, last-token pooling, L2-normalized FP32) via `experiments/bb_cq08/cache_contexts.py` for all four exports.
4. Verify every cache against its export manifest (`contexts_sha256`, unique row alignment, finiteness).
5. Fit cached 256-wide NumPy adapters (`frozen`, `head`, `rank8`) via `theta_bridge.fit_cache` across fixed seeds `101` and `202` for all four cases.
6. Run a matched **typed numeric feature control** on the exact same exported `(train, dev, test)` sampled rows (using legal `Population.features` derived strictly from `(T, retained_mask, q)` and the frozen public codebook) with identical 256-wide `Adapter` (`frozen`, `head`, `rank8`) and seeds `101, 202`.

## Phase B: Pinned BPD Theta-200M integration, LAPE provenance, and preflight

1. Checkout pinned `MoralityLabAI/BPD` commit `d5e4f666eda5a9f0ed7466fda692009ba0cf6f50` cleanly and verify `research/bpd_foundations/theta02_functional` has no local modifications.
2. Verify SHA-256 inventories of:
   - `weightspacelabs/theta-200M` (revision `0c0c5ffcf657ee1239c92edbdcfc9d912e87f8b5`, `model.safetensors` + `preprocessing/lape.safetensors` + `lape_index.json` + `lape_config.json`),
   - `Qwen/Qwen3-Embedding-0.6B` (revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3`),
   - `Qwen/Qwen3-Embedding-8B` (revision `1d8ad4ca9b3dd8059ad90a75d4983776a23d44af`),
   - Frozen PR #326 0.6B-to-8B LAPE ridge bridge (`bridge.npz`, SHA-256 `455535911cadef6f62bda3e8eba0ddd27b9bb7ffa26e7812c8534d8ddf466a67`).
3. Audit `"name: core.weight, shape: (256, 256)"` in `lape_index.json` (confirming exact published-store hit count), then generate and receipt:
   - Genuine native `Qwen/Qwen3-Embedding-8B` LAPE vector (512-D Matryoshka unit-norm with upstream `layer_prompt`), calibrated on four exact published `lape.safetensors` reference keys (plus AMD XDNA2 NPU parity audit),
   - Translated `Qwen/Qwen3-Embedding-0.6B` ridge-bridge LAPE vector,
   - Raw unbridged `Qwen/Qwen3-Embedding-0.6B` 512-D prefix vector,
   - Fit-mean LAPE control vector (unit-normalized `bridge.npz["mean"]`),
   - Seeded `wrong_metadata` published-store sham vectors (single-tensor control since `shuffled_key` is vacuous for one tensor).
4. Execute preflight verification on `core.weight` `(256, 256)` (`256` Theta `16x16` tokens, `0.0` padding fraction, `32,768` latent coordinates) with CPU encoder offload:
   - Bit-identical anchored initialization (`max_abs == 0.0`, exact `int32` equality),
   - Upstream `theta.windowing.to_state_dict` detokenizer parity (`max_abs == 0.0`),
   - Deterministic encode and decode bitwise parity,
   - Two-step central finite-difference vs autograd VJP parity (`rel_err <= 0.05`),
   - Exact frozen-layer equality (zero gradient and bitwise equality on Theta model parameters and frozen decoder projection/base weight),
   - CPU vs CUDA FP32 decode parity,
   - Active `vramorama` lease verification, thermal guard, and `<= 3 GiB` per-process VRAM budget (plus verbatim CPU smoke test on `experiments/bb_cq08/native_bpd_worker.py`).

## Phase C: Matched decoder adaptation matrix

Target architecture: frozen `d -> 256` tanh projection, frozen FP32 `256x256` `core.weight` base `W0`, adapted core `W`, residual `h + tanh(h W^T)`, trainable `256 -> 3` softmax head (`771` parameters). Adam (`lr=0.003`), `512` steps, batch size `512`, fixed seeds `101` and `202`, one arm per process.

Primary matrix (`b=8 adaptive_prefix`, Qwen3-Embedding-0.6B context cache, `dim=1024`, seeds `101, 202`):
- `frozen`: 0 steps, `0` trainable params.
- `head`: `771` trainable params (head + bias only).
- `direct_r8`: `4,867` trainable params (`771` head + `4,096` rank-8 `B @ A`).
- `direct_r16`: `8,963` trainable params (`771` head + `8,192` rank-16 `B @ A`).
- `randsub_r8`: `4,867` trainable params (`771` head + `4,096` coordinates in a frozen random unit-Frobenius weight-space basis, matched parameter-count linear subspace control).
- `theta_native_r8`: `4,867` trainable params (`771` head + `4,096` anchored Theta-200M latent coords, genuine Qwen3-8B native LAPE).
- `theta_translated_r8`: `4,867` trainable params (Theta-200M, translated Qwen3-0.6B ridge LAPE; `auto` fallback also audited).
- `theta_raw_qwen06_r8`: `4,867` trainable params (Theta-200M, raw unbridged Qwen3-0.6B LAPE control).
- `theta_mean_lape_r8`: `4,867` trainable params (Theta-200M, fit-mean LAPE control).
- `theta_wrong_metadata_r8`: `4,867` trainable params (Theta-200M, wrong-metadata sham LAPE control).
- `theta_native_r16`: `8,963` trainable params (`771` head + `8,192` Theta latent coords, genuine 8B LAPE, matched to `direct_r16`).
- `theta_translated_r16`: `8,963` trainable params (`771` head + `8,192` Theta latent coords, translated 0.6B LAPE, matched to `direct_r16`).

Expanded RTX 5080 matrices (same 512 steps, batch 512, seeds `101, 202`):
1. `b=8 learned_lookup` with Qwen3-Embedding-0.6B context cache (`head`, `direct_r8`, `direct_r16`, `theta_native_r8`, `theta_translated_r8`, `theta_mean_lape_r8`, `theta_wrong_metadata_r8`).
2. `b=8 adaptive_prefix` with **typed numeric features** on the exact same exported rows (`frozen`, `head`, `direct_r8`, `direct_r16`, `randsub_r8`, `theta_native_r8`, `theta_translated_r8`, `theta_mean_lape_r8`, `theta_wrong_metadata_r8`), separating context-embedding representation loss from Theta's weight-space prior.

## Reporting and gates

Every arm records exact trainable parameter count, wall-clock runtime, peak allocated/reserved/process CUDA memory, nonfinite loss/gradient check, frozen-parameter check, anchor residual, FD/VJP residual, train/dev/test `A_sampled`, exact split `D`, `D + A_sampled`, and full SHA-256 provenance digests. Negative results and compute-matching asymmetries (equal parameter count != equal FLOPs/wall time for Theta decoder backprop) are preserved explicitly.

## Pre-Phase-C Amendment (14 December 2026, prior to Phase C execution)

Per explicit user instruction received after Phase B preflight and before launching Phase C optimization:
1. **Scale primary weight-space generator to `weightspacelabs/theta-1B`** (`942,475,904` params: `461.5M` CPU-offloaded encoder + `480.9M` CUDA decoder with gradient checkpointing, verified `peak_cuda_allocated = 2,468.6 MiB <= 3 GiB`, `fd_vs_vjp_rel_err = 0.000827`), while retaining `weightspacelabs/theta-200M` (`216.2M` params) as a scale comparator on `b=8 adaptive_prefix`.
2. **Use AMD Ryzen AI XDNA2 NPU (`0 MiB` discrete GPU VRAM)** for all non-differentiable forward inference:
   - `Qwen/Qwen3-Embedding-8B` (`qwen3-embedding-8b-npu`, calibrated `0.9495–0.9674` cos vs published `lape.safetensors`) for both native LAPE conditioning and an additional `b=8 adaptive_prefix` **Qwen3-Embedding-8B NPU** context-embedding suite (`primary_b8_adaptive_qwen8b_npu`),
   - `weightspacelabs/theta-1B` (`theta-1b-npu`) for forward encode/decode and zero-shot description-steered anchored weight generation (`theta1b_npu_audit_v1.json`).
3. **Restrict PyTorch CUDA (`vramorama`, `<= 3 GiB` per process)** strictly to Phase C gradient-based latent optimization over $z$, which requires autograd VJP backpropagation through the frozen Theta decoder blocks.

