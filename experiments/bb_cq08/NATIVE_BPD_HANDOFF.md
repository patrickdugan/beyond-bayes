# Optional native BPD worker handoff

This is an implementation-ready external-checkpoint path, separate from the registered NumPy pilot. It has not been executed with native Theta weights in this repository. The pinned interface was inspected from BPD commit [d5e4f66](https://github.com/MoralityLabAI/BPD/tree/d5e4f666eda5a9f0ed7466fda692009ba0cf6f50/research/bpd_foundations/theta02_functional).

- [DifferentiableThetaAdapter](https://github.com/MoralityLabAI/BPD/blob/d5e4f666eda5a9f0ed7466fda692009ba0cf6f50/research/bpd_foundations/theta02_functional/theta_adapter.py): local manifest-verified loading, frozen native model, CPU encoder offload, encode_state_dict, EncodedBundle.z0_flat/unflatten_z, anchored decode_to_state_dict.
- [OfflineLAPEProvider](https://github.com/MoralityLabAI/BPD/blob/d5e4f666eda5a9f0ed7466fda692009ba0cf6f50/research/bpd_foundations/theta02_functional/lape_provider.py): exact published lookup or 512-dimensional translated metadata embedding, raw Qwen and wrong-metadata controls. Auto can fall back to the translated bridge; record actual hits. For a single target tensor, shuffled-key mode is vacuous. Use wrong_metadata as the sham.
- [Hardware guards](https://github.com/MoralityLabAI/BPD/blob/d5e4f666eda5a9f0ed7466fda692009ba0cf6f50/research/bpd_foundations/theta02_functional/hardware.py): active VRAMorama lease, deterministic math mode, allocator cap and thermal protection.

The new worker uses one 256x256 core.weight matrix rather than handing Theta a 3-column classifier or narrow LoRA factors. Its dimensions are multiples of the 16x16 token tile. It trains the head plus a direct rank-8/16 residual or a matched number (4096/8192) of Theta latent coordinates. Anchored zero initialization preserves the same FP32 base. The direct low-rank factorization and Theta's coordinate subspace are different hypothesis classes; equal parameter count does not mean equal compute. Record wall time and actual token padding, and add matched random/PCA weight-direction controls before making a structural-prior claim.

## Commands (local worker)

Start from the result commit, enter this folder, use the local Python environment from the pinned BPD stack. Export the four/eight bit case from the CPU receipt, then cache unique contexts in a separate process. All checkpoint and bridge paths are caller supplied.

```sh
python theta_bridge.py export --receipt results/pilot_v1.json --bits 8 --encoder adaptive_prefix --out work/cq08-data
python cache_contexts.py --dataset work/cq08-data --checkpoint /local/qwen06 --inventory /local/qwen06-manifest.json --model-revision <PINNED_REVISION> --out work/qwen-cache.npz
python theta_bridge.py fit-cache --dataset work/cq08-data --cache work/qwen-cache.npz --out work/cache-adapters
```

The checkpoint inventory uses {"files":[{"path":"relative/file","sha256":"..."}]}. The cache generator is offline and verifies the entire inventory; never send targets to the embedding model. For the separate native comparison, checkout the exact BPD commit (clean path). Run the head-only and direct arms first; do not launch without a lease for CUDA. CPU is the default. Example CPU smoke:

```sh
python native_bpd_worker.py --dataset work/cq08-data --cache work/qwen-cache.npz --receipt results/pilot_v1.json --bpd /local/BPD --arm head --steps 8 --out work/head-smoke
```

For the registered full development arm use --steps 512 --batch 512 --seed 101, repeat with 202. For direct, add --arm direct --rank 8 (or rank 16 as a distinct arm). For native Theta, set --arm theta --theta-checkpoint /local/theta --theta-manifest /local/theta-manifest.json --theta-upstream /local/theta-upstream --runtime-overlay /local/runtime --qwen-checkpoint /local/qwen06 --lape-bridge /local/bridge.npz --lape-mode translated. Also run auto and wrong_metadata. The optional --native-lape file is an NPZ with metadata string "name: core.weight, shape: (256, 256)" and vector shape (512,), accompanied by --native-lape-sha256. The worker verifies the digest and shape; it cannot establish genuine 8B provenance without a separate receipt. Use --device cuda --vramorama /path/to/vramorama only under the admitted lease.

Each arm writes decoder.npz and metrics.json; all scores are sampled estimates of A with exact split D from the frozen receipt. Native weights, LAPE vectors and external caches stay out of Git. The cached context adapter is separate from the LAPE metadata translator. The original BPD Phase A verified native anchoring and gradients on other tensors; CQ08 still requires its own preflight and native execution.
