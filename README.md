# Beyond Bayes: Adversarial Constraint Epistemics (ACE)

Research prototypes for evidence-based decisions under adversarial reporting, uncertain source dependence, and later evidence correction.

ACE combines conditional e-processes, bounded-corruption inference, signed evidence provenance, witness quorums, and nonrefundable risk budgets. A second research track asks which information a compressed Bayesian or learned state must retain to support future amendments.

**Status (14 December 2026): research prototype.** The [audited baseline](https://github.com/patrickdugan/beyond-bayes/commit/abc89f73d223f00305eb0416a34fe5aee602494d) passed [Python and Lean CI](https://github.com/patrickdugan/beyond-bayes/actions/runs/44317626684): 300 Python tests, five exact continuation/revision receipt replays, synthetic certificate checks, and ten Lean modules. The formal results are conditional; physical sampling, independent key custody, deployed consensus, and protected action execution are outside the verified scope.

## Research findings

| Result | Evidence and boundary |
| --- | --- |
| Robust inference | ACE and policy-matched robust Bayes make identical decisions in the tested IID model with the same candidate set and corruption budget. [v0.6 results](RESULTS_V06.md) |
| Correlated evidence | One shared latent bit represented by 24 signatures can cause 20% false authorization under a misspecified IID model with nominal alpha 5%. [v0.6 results](RESULTS_V06.md) |
| Risk budgets | Across 20 independent attempts a fresh 5% allowance yields 64.1514% false-open probability; a total 5% cap split across attempts yields 4.8830%. Preallocation peeking defeats the conditional premise. [v0.9 results](RESULTS_V09.md) |
| Continuation memory | Named amendments distinguish histories that have the same current posterior. With 12 old bits and a delayed schedule, exact self-contained correction requires 4,096 retained states; the initial posterior has 13 labels. [BB-CQ-05 mathematics](research/bb_cq05_mathematics.md) |
| Calibration | In the six-replacement model, five individual old-value disclosures recover 72.288984% of the coarse-to-full Brier gap. A verified old corrected-slot total conveys sufficient numeric information in three bits; archive costs are separate. [BB-CQ-05 results](research/bb_cq05_results_20261118.md) |
| Learned-state evidence | CQ04 authorization-cost headroom was 0.00620676 against the 0.02 registered minimum (HEADROOM_BLOCKED). Native GRU results are development diagnostics. [BB-CQ-04 results](research/bb_cq04_results_20261118.md) |

The system-level contribution is auditable evidence and decision contracts. The continuation track studies dynamic sufficiency within a Bayesian probability model, including the information lost when an amendment schedule is revealed after compression.

## Quick start

Use Python 3.13 from the repository root.

~~~sh
python -m pip install -r requirements.txt
python -m unittest discover -q
python bb_cq05_exact.py --check results/bb_cq05_exact_v1.json
python demo_measurement.py --output /tmp/ace-v10.json --pins /tmp/ace-v10-pins.json
python verify_measurement.py /tmp/ace-v10.json --pins /tmp/ace-v10-pins.json
~~~

See [reproduction instructions](docs/REPRODUCE.md) for all five exact receipts, Lean and optional native checkpoint experiments. Demo keys and measurement values are synthetic; their pins illustrate verification mechanics and must never be used for real assets.

## Repository guide

| Area | Entry points |
| --- | --- |
| Inference and adversarial sources | [ace.py](ace.py), [conditional.py](conditional.py), [robust.py](robust.py), [clustered.py](clustered.py), [provenance.py](provenance.py) |
| Witness and certificate verification | [witnessed.py](witnessed.py), [anchor.py](anchor.py), [clustered_certificate.py](clustered_certificate.py), [independent_cluster_verifier.py](independent_cluster_verifier.py) |
| Risk scope and measurement | [campaign.py](campaign.py), [scope.py](scope.py), [root_registry.py](root_registry.py), [measurement_start.py](measurement_start.py), [verify_measurement.py](verify_measurement.py) |
| Dynamic information and Bayesian revision | [continuation_quotient.py](continuation_quotient.py), [revocable_bayes.py](revocable_bayes.py), [amendment_memory.py](amendment_memory.py), [posterior_recovery.py](posterior_recovery.py) |
| Formal contracts | [Lean proof guide](lean/README.md) |
| Evidence and history | [Research index](docs/RESEARCH_INDEX.md), [results/](results/), [vectors/](vectors/), [history/](history/) |

Read the [December research assessment](docs/ASSESSMENT.md) for evidence grades, blockers, and proposed next experiments. The [previous README](https://github.com/patrickdugan/beyond-bayes/blob/abc89f73d223f00305eb0416a34fe5aee602494d/README.md) remains available verbatim at its original commit, including earlier version-specific commands and related-work links.

## License

[MIT](LICENSE).
