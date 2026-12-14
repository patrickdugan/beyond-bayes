# BB-CQ-08: learned continuation memory and Theta decoder gym

14 December 2026. Development study on the frozen CQ05–07 finite law. [CQ07 reference](https://github.com/patrickdugan/beyond-bayes/blob/3943d186d0f07b90db30381b72153372da4f75d8/experiments/bb_cq07/RESULTS.md). Register before reading new results.

## Interface and estimands

The encoder sees the n old bits X before the independent hidden j-subset S is disclosed. It returns one integer T in [0,2^b). The decoder sees only T, the public retained-position mask (complement of S), and replacement match count q. The latter is sufficient under this probability law. A public static codebook may identify the histories mapped to each label; its size is reported separately and it is frozen before evaluation. The runtime may retain only T, not X, continuous encoder activations, or a sample identifier. No regime K, old bits, full accepted vector, posterior target, oracle histogram or future schedule may enter the encoder/decoder features. Public code-cell mean bits, cell size and label are allowed static descriptors; they are computed from the codebook, not from the realized old vector.

Report separately:

    D(T) = E ||p_full - p_T||^2
    A(g,T) = E ||g(T,S,q) - p_T||^2
    total excess Brier = D(T) + A(g,T).

Exact rational C(A) from CQ06 verifies D for the frozen partition. The decoder target p_T is computed by integer-likelihood aggregation, normalized in float64 for training. Scores are weighted by the true population masses; the full-history Brier and D identities are independently checked. Schedule masks are split by SHA-256 order (70/15/15 percent, floor boundaries, with at least one in each split for n=3), with complete groups kept together. Training/selection cannot use held-out schedules. This tests interpolation/transfer within the synthetic law; it is not independent scientific confirmation.

## Registered CPU pilot

n=12, j=6, b in {4,8}; exact small-domain tests at n=3,j=1. Use the CQ07 weight-adaptive prefix codebook at each budget. Compare it with a learned discrete lookup partition initialized from the same codebook: four Lloyd-style assignment updates, using only the first 96 training schedules by hash order. Pool exact regime masses by label/schedule/count, choose Bayes centroids, then reassign every x to the label minimizing its integrated training-context squared loss. Deterministic ties go to the smaller label; unused labels receive the unconditional-context centroid. Assert training risk is nonincreasing. Freeze the final mapping before dev/test evaluation; no label count exceeds the budget. This is a learned finite lookup encoder, not a recurrent network. Report its mapping size and exact full-population regret, including negative improvements relative to CQ07. Do not attribute generalization to a learned recurrent encoder.

Train small decoder adapters on both codebooks with seeds 101 and 202, 512 steps, batch size 512, sampled from the population restricted to training schedules. Use the same normalized public numeric features, frozen seeded 64-unit tanh feature projection and frozen random readout initialization for both arms. Head-only fits a 64x3 head and bias; rank-8 residual feature adapter plus head fits h + tanh(h A) B with zero-initialized B. Optimize mean squared posterior error with Adam (learning rate 0.003); evaluate full weighted train/dev/test and population losses in chunks. Include the frozen untrained head and exact posterior controls. Report parameters, seed, feature dimensions, population and schedule-split D/A/total, and maximum numerical decomposition residual. The adapter is a CPU surrogate, not Theta. Compare gains descriptively; no seed-level statistical confirmation claim.

## External embedding / Theta bridge

Export canonical typed contexts and exact normalized targets on sampled rows, with deterministic non-overlapping schedule splits and frozen codebook ID. The text input contains only contract, T, retained mask and q; labels and mass are separate. Cached embeddings must be aligned by exact row IDs and SHA-256 manifest, with no target-derived features. Train an embedding adapter/head on the same rows; report approximation error separately from D. A frozen embedding model may use public codebook summaries, declared as a separate arm. For Theta use its weight-space decoder to generate/adapt *decoder parameters*, not as a direct context-to-posterior API: anchor W(z,c)=W0+G_Theta(z,c)-G_Theta(z0,c), preserve tensor identity/shape and LAPE metadata; compare trainable head, matched direct low-rank adapter, random/shuffled conditioning and anchored Theta latent variants. External weights and LAPE store are caller-supplied, SHA-pinned, and never committed. CPU pilot uses no external checkpoints.

## Gates

Validate exact cell costs and mass against CQ06 for a named small partition and CQ07 adaptive codebooks at n=12; verify schedule disjointness, causal interface and label capacity, no target in embedding input, weighted Brier decomposition, deterministic encoder mapping, train-only assignment objective, and adapter gradients on a small fixture. Archive source freeze, exact rational risk commitments, trained mapping and parameter/metric receipt. Float training uses pinned NumPy, one BLAS thread and reported environment; require replay within declared numeric tolerance, not bitwise equality across BLAS/hardware. Preserve all previous archives. CQ04 remains HEADROOM_BLOCKED; no neural Theta result or action authority unless separately executed and verified.
