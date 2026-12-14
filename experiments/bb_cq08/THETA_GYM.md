# Theta / embedding decoder gym

The exact CQ08 target is a **revision decoder**: p(K | T, retained_mask, q), with T a finite message created before the correction schedule is known. A separate public codebook is part of the decoder contract. The Theta model is a weight-space generator; use it to produce or adapt the weights of a revision decoder. Never present it as a text-to-posterior model unless such a model is separately trained.

## Executable bootstrap

Use the committed CQ08 CPU receipt and frozen mapping. From this folder, use a dedicated Python environment with NumPy pinned in requirements.txt.

~~~sh
python theta_bridge.py export --receipt results/pilot_v1.json --bits 8 --encoder adaptive_prefix --out /tmp/cq08-dataset
~~~

The export separates contexts.jsonl (only row_id and legal input text) from targets.npz (sampled targets and split IDs). The rows are sampled with replacement according to exact conditional population masses. Cache unique context embeddings in an NPZ with fields:

- row_ids: one-dimensional Unicode array, unique, matching contexts.jsonl exactly.
- embeddings: finite matrix [rows, embedding_dim], float32 or float64.
- contexts_sha256: scalar Unicode string from manifest.json.

Encoder model revision, tokenizer/template, pooling, normalization, embedding dimension and file SHA belong in a separate cache provenance note. Do not feed target arrays, posterior values, raw histories, regime, or target-derived IDs to the embedding model. The input text includes only public contract fields. The public codebook is frozen; a separate arm may enrich the text with static cell descriptors, never with realized X. Export weights are sampled; the cache fitter reports sampled approximation A, not an independent full-population score.

~~~sh
python theta_bridge.py fit-cache --dataset /tmp/cq08-dataset --cache /path/to/cache.npz --out /tmp/cq08-adapter
~~~

This trains 256-wide frozen-feature head-only and rank-8 residual adapters. The fitted weights and parameter names are saved. Export both four- and eight-bit cases and both codebooks for matched comparisons. Retain schedule split IDs, codebook digest, cache digest and metric receipt. Exact full-population D comes from the CPU receipt, so D+A estimates total excess for the matching split. A full-population decoder evaluation requires embedding every legal context or a separately declared weighted estimator.

## Native Theta stage (external checkpoint required)

1. Freeze a 256-wide small revision decoder with a calibrated head. Train direct rank-8/16 updates as comparators, and retain their target tensor layouts. Use row-conditioned embedding features or typed numeric features. The actual decoder runs on the input context; Theta generates decoder weights offline or during latent optimization.
2. Start with weightspacelabs/theta-200M and the existing BPD weight-space adapter stack. For each targeted tensor W0, use the actual tensor name/shape, layer and architecture metadata and caller-supplied LAPE condition c. Save z0 = E_Theta(W0,c). Parameterize W(z)=W0+G_Theta(z,c)-G_Theta(z0,c). Check exact anchor parity, shape/order, finite gradient and finite-difference/VJP parity before training. Keep frozen decoder layers unchanged. Treat the 256-wide target as a convenient shape choice; measure actual per-tensor padding.
3. For an embedding translator, start with Qwen/Qwen3-Embedding-0.6B. Fit a ridge or small rank adapter from lightweight metadata embeddings to genuine Qwen3-Embedding-8B LAPE targets from the pinned Theta embedding store. Preserve the architecture-disjoint split and real metadata prompt. Evaluate on held-out tensor metadata; target vector normalization and native slicing must match the upstream Theta implementation. This is a metadata-conditioning translator, separate from the revision-context embedding adapter. Cache FP32 condition vectors and record projected/native parity.
4. Run matched arms: frozen, trained head, direct rank-8/16 residual, anchored Theta with native LAPE, anchored Theta with translated LAPE, and shuffled/mean LAPE controls. Keep finite codebook, train schedules, sampling seeds, loss, trainable parameter budget and optimizer steps matched where possible; document exceptions. Train only on legal decoder inputs. Optimize soft-target squared posterior error, optionally distill a direct adapter's weight update as initialization, then optimize behavioral loss. Use no held-out schedule labels for selection. If output tensor shape is unsupported or memory fails, record that as a blocked arm.
5. Report D, A, D+A and schedule-split loss; compare parameter count, resident VRAM, time, nonfinite gradients, anchoring residual, per-tensor reconstruction and functional error. Evaluate a shuffled conditioning arm before claiming native Theta contributes useful structure. Native Theta training and a recurrent learned encoder are separate follow-ups.

The adapter contracts in this repository are executable with cached embeddings and a generic anchored decoder callback. The native Weight Space Labs API and weights must be supplied by the worker from the pinned BPD implementation; no external checkpoint is downloaded by CI. No real-world authorization or model-safety claim follows from this synthetic gym.
