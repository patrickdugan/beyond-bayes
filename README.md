# Beyond Bayes: Adversarial Constraint Epistemics (ACE)

Research prototypes for evidence-based decisions under adversarial reporting, uncertain source dependence, and later evidence correction.

ACE combines conditional e-processes, bounded-corruption inference, signed evidence provenance, witness quorums, and nonrefundable risk budgets. A second research track asks which information a compressed Bayesian or learned state must retain to support future amendments.

**Status (14 December 2026): research prototype.** The [audited baseline](https://github.com/patrickdugan/beyond-bayes/commit/abc89f73d223f00305eb0416a34fe5aee602494d) passed [Python and Lean CI](https://github.com/patrickdugan/beyond-bayes/actions/runs/44317626684): 300 Python tests, five exact continuation/revision receipt replays, synthetic certificate checks, and ten Lean modules. The formal results are conditional; physical sampling, independent key custody, deployed consensus, and protected action execution are outside the verified scope.

## Research findings

| Result | Evidence and boundary |
| --- | --- |
| Robust inference | ACE and policy-matched robust Bayes make identical decisions in the tested IID model with the same candidate set and corruption budget. [v0.6 results](archive/ace_v010_cq05/RESULTS_V06.md) |
| Correlated evidence | One shared latent bit represented by 24 signatures can cause 20% false authorization under a misspecified IID model with nominal alpha 5%. [v0.6 results](archive/ace_v010_cq05/RESULTS_V06.md) |
| Risk budgets | Across 20 independent attempts a fresh 5% allowance yields 64.1514% false-open probability; a total 5% cap split across attempts yields 4.8830%. Preallocation peeking defeats the conditional premise. [v0.9 results](archive/ace_v010_cq05/RESULTS_V09.md) |
| Continuation memory | Named amendments distinguish histories that have the same current posterior. With 12 old bits and a delayed schedule, exact self-contained correction requires 4,096 retained states; the initial posterior has 13 labels. [BB-CQ-05 mathematics](archive/ace_v010_cq05/research/bb_cq05_mathematics.md) |
| Calibration | In the six-replacement model, five individual old-value disclosures recover 72.288984% of the coarse-to-full Brier gap. A verified old corrected-slot total conveys sufficient numeric information in three bits; archive costs are separate. [BB-CQ-05 results](archive/ace_v010_cq05/research/bb_cq05_results_20261118.md) |
| Learned-state evidence | CQ04 authorization-cost headroom was 0.00620676 against the 0.02 registered minimum (HEADROOM_BLOCKED). Native GRU results are development diagnostics. [BB-CQ-04 results](archive/ace_v010_cq05/research/bb_cq04_results_20261118.md) |

The system-level contribution is auditable evidence and decision contracts. The continuation track studies dynamic sufficiency within a Bayesian probability model, including the information lost when an amendment schedule is revealed after compression.

## Quick start

Use Python 3.13. The exact historical stack is a standalone snapshot under `archive/ace_v010_cq05/`.


~~~sh
cd archive/ace_v010_cq05
python -m pip install -r requirements.txt
python -m unittest discover -q
python bb_cq05_exact.py --check results/bb_cq05_exact_v1.json
python demo_measurement.py --output /tmp/ace-v10.json --pins /tmp/ace-v10-pins.json
python verify_measurement.py /tmp/ace-v10.json --pins /tmp/ace-v10-pins.json
~~~

See [reproduction instructions](docs/REPRODUCE.md) for all five exact receipts, Lean and optional native checkpoint experiments. Demo keys and measurement values are synthetic; their pins illustrate verification mechanics and must never be used for real assets.

## Directory layout

| Directory | Purpose |
| --- | --- |
| [docs/](docs/) | Current research narrative, assessment, formal proof guide and reproducibility |
| [experiments/bb_cq06/](experiments/bb_cq06/) | Exact small-domain optima and first approximate frontier |
| [experiments/bb_cq07/](experiments/bb_cq07/) | Stronger continuation rate-distortion certificates and adaptive encoders |
| [experiments/bb_cq08/](experiments/bb_cq08/) | Finite learned codebooks, decoder-adapter experiment, optional Theta/Qwen gym |
| [archive/ace_v010_cq05/](archive/ace_v010_cq05/) | Complete, byte-identical November 18 research tree including source, results, vectors and old documentation |

The frozen archive retains its original internal paths so source-hashed receipts can replay unchanged. Historical commands now run from that directory. The [original tree](https://github.com/patrickdugan/beyond-bayes/tree/abc89f73d223f00305eb0416a34fe5aee602494d) remains addressable by commit.

## Repository guide

| Area | Entry points |
| --- | --- |
| Inference and adversarial sources | [ace.py](archive/ace_v010_cq05/ace.py), [conditional.py](archive/ace_v010_cq05/conditional.py), [robust.py](archive/ace_v010_cq05/robust.py), [clustered.py](archive/ace_v010_cq05/clustered.py), [provenance.py](archive/ace_v010_cq05/provenance.py) |
| Witness and certificate verification | [witnessed.py](archive/ace_v010_cq05/witnessed.py), [anchor.py](archive/ace_v010_cq05/anchor.py), [clustered_certificate.py](archive/ace_v010_cq05/clustered_certificate.py), [independent_cluster_verifier.py](archive/ace_v010_cq05/independent_cluster_verifier.py) |
| Risk scope and measurement | [campaign.py](archive/ace_v010_cq05/campaign.py), [scope.py](archive/ace_v010_cq05/scope.py), [root_registry.py](archive/ace_v010_cq05/root_registry.py), [measurement_start.py](archive/ace_v010_cq05/measurement_start.py), [verify_measurement.py](archive/ace_v010_cq05/verify_measurement.py) |
| Dynamic information and Bayesian revision | [continuation_quotient.py](archive/ace_v010_cq05/continuation_quotient.py), [revocable_bayes.py](archive/ace_v010_cq05/revocable_bayes.py), [amendment_memory.py](archive/ace_v010_cq05/amendment_memory.py), [posterior_recovery.py](archive/ace_v010_cq05/posterior_recovery.py) |
| Formal contracts | [Lean proof guide](docs/FORMAL.md) |
| Evidence and history | [Research index](docs/RESEARCH_INDEX.md), [results/](archive/ace_v010_cq05/results), [vectors/](archive/ace_v010_cq05/vectors), [history/](archive/ace_v010_cq05/history) |

Read the [December research assessment](docs/ASSESSMENT.md) for evidence grades, blockers, and proposed next experiments. The [previous README](https://github.com/patrickdugan/beyond-bayes/blob/abc89f73d223f00305eb0416a34fe5aee602494d/README.md) remains available verbatim at its original commit, including earlier version-specific commands and related-work links.

## Active research

[BB-CQ-06](experiments/bb_cq06/RESULTS.md) gives exact small-domain optima and the first twelve-slot finite-memory bounds. [BB-CQ-07](experiments/bb_cq07/RESULTS.md) improves all eleven nontrivial twelve-slot lower bounds and ten upper bounds. At eight bits the certified excess-Brier interval is [0.006089374949218, 0.028225241740972] (display rounding). Optimized encoders allocate memory by observed Hamming weight; global intermediate optima remain open. Both are finite development studies; CQ04 remains HEADROOM_BLOCKED.

[BB-CQ-08](experiments/bb_cq08/RESULTS.md) separates finite-state information loss from learned decoder approximation, improves the feasible 8-bit codebook bound to 0.027882283583635, and preserves a negative 4-bit lookup result. Its [Theta/Qwen gym](experiments/bb_cq08/NATIVE_BPD_HANDOFF.md) supports offline embedding caches and anchored native weight-space adaptation; external checkpoint execution remains unverified.

## License

[MIT](LICENSE).
