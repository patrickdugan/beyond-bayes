# Reproduction guide

Run legacy commands from `archive/ace_v010_cq05/` (change into that directory first). The audited source baseline is [abc89f73d223f00305eb0416a34fe5aee602494d](https://github.com/patrickdugan/beyond-bayes/commit/abc89f73d223f00305eb0416a34fe5aee602494d). The [November 18 main CI run](https://github.com/patrickdugan/beyond-bayes/actions/runs/44317626684) is the reference execution, including 300 passing tests in 29.017 seconds and successful Lean compilation. The entire historical source tree is embedded as an unchanged Git subtree. Its internal relative paths and source hashes remain identical.

## Environment

Python 3.13 and the root [requirements.txt](../archive/ace_v010_cq05/requirements.txt) are sufficient for the regular suite. The reference Linux runner installed cryptography 47.0.0, cffi 2.1.1 and pycparser 3.12. The normal dependency range allows other compatible cryptography versions. For comparison with that run, use a dedicated virtual environment and the recorded versions.

~~~sh
cd archive/ace_v010_cq05
python -m venv .venv
# Activate the environment using your shell's normal command.
python -m pip install -r requirements.txt
python -m unittest discover -v
~~~

## Exact receipts

Each command checks a committed receipt. Preserve the recorded artifacts; use a separate output location when generating a new candidate.

~~~sh
python benchmark_continuation_quotient.py --check results/continuation_quotient_v1.json
python benchmark_revocable_bayes.py --check results/bb_cq02_exact_v1.json
python benchmark_amendment_memory.py --check results/bb_cq03_exact_v1.json
python bb_cq04_exact.py --check results/bb_cq04_exact_v1.json
python bb_cq05_exact.py --check results/bb_cq05_exact_v1.json
~~~

The [CI workflow](../.github/workflows/verify.yml) specifies the synthetic attacks, additional benchmark smoke tests, and complete certificate replay commands. Historical measured results and fixed seeds are indexed in [RESEARCH_INDEX.md](RESEARCH_INDEX.md).

## Synthetic authorization demo

~~~sh
python demo_measurement.py --output /tmp/ace-v10.json --pins /tmp/ace-v10-pins.json
python verify_measurement.py /tmp/ace-v10.json --pins /tmp/ace-v10-pins.json
~~~

The demo models acquisition ordering and demonstrates pin checking. It accepts caller-supplied sample values and uses deterministic credentials and local SQLite replicas; it establishes no real-world acquisition-time or independence guarantee.

## Lean

Install the toolchain in [lean-toolchain](../lean-toolchain) with elan, then run:

~~~sh
for file in lean/ACE/*.lean; do lean "$file" || exit 1; done
~~~

See [Lean proof guide](../docs/FORMAL.md) for the formal scope. Current CI also scans the proof sources for sorry, axiom and unsafe tokens. A transitive axiom inventory is a proposed improvement, distinct from compilation and placeholder scanning.

## Optional native GRU diagnostics

The source-only CQ04 and CQ05 checks require neither PyTorch nor a model checkpoint. The native CQ02/CQ04 scripts use the original ECA-04 checkpoint from the [registered Control-Harness artifact](https://github.com/MoralityLabAI/Control-Harness/actions/runs/44145067899/artifacts/14355808052). Follow the [CQ02 note](../archive/ace_v010_cq05/research/bb_cq02_revocable_bayes_eca04.md) and [CQ04 protocol](../archive/ace_v010_cq05/research/bb_cq04_protocol.md) for hash verification, checkpoint arguments and public development-root selection. This external artifact is not bundled or fetched by the regular CI. Preserve the original held-out roots and avoid reporting a development replay as independent confirmation.

## Active BB-CQ-06

From the repository root, enter `experiments/bb_cq06/`; follow its [protocol](../experiments/bb_cq06/PROTOCOL.md). This experiment uses Python's standard library and has its own runner, tests, and receipt.

~~~sh
cd experiments/bb_cq06
python -m unittest test_frontier -v
python frontier.py --check results/frontier_v1.json
~~~

## BB-CQ-07

From the repository root:

~~~sh
cd experiments/bb_cq07
python -m unittest test_rate_distortion -v
python rate_distortion.py --check results/frontier_v1.json
~~~

The [CQ07 result](../experiments/bb_cq07/RESULTS.md) documents the dual certificates, exact integer optimization and predecessor dependencies.

## BB-CQ-08

From the repository root, use Python 3.13 and pinned NumPy. Set OPENBLAS_NUM_THREADS=1, OMP_NUM_THREADS=1, and MKL_NUM_THREADS=1 before training.

~~~sh
cd experiments/bb_cq08
python -m pip install -r requirements.txt
python -m unittest test_gym test_native_contract -v
python gym.py --check results/pilot_v1.json --weights /tmp/cq08-weights.npz
~~~

See [results](../experiments/bb_cq08/RESULTS.md) for numeric replay criteria and the initial bundle, and [native handoff](../experiments/bb_cq08/NATIVE_BPD_HANDOFF.md) for optional checkpoint-supplied Qwen/Theta work. CI does not load those checkpoints.
