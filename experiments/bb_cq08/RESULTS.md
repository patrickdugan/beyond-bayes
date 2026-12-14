# BB-CQ-08: finite learned decoder gym, development result

2026-12-14. Registered [protocol](https://github.com/patrickdugan/beyond-bayes/blob/4921ca75be7cd5304d710e1ca4fcbfa238fc551a/experiments/bb_cq08/PROTOCOL.md); frozen [execution source](https://github.com/patrickdugan/beyond-bayes/tree/67bd74853786941c86211bddc8bdc13fa37e93ae/experiments/bb_cq08). Initial [CI execution](https://github.com/patrickdugan/beyond-bayes/actions/runs/49207331941), job [CQ08](https://github.com/patrickdugan/beyond-bayes/actions/runs/49207331941/job/151378680679). All five initial jobs completed successfully. The new job passed six tests and ran the registered NumPy CPU experiment with Python 3.13.18, NumPy 2.2.6, one BLAS thread and seeds 101/202.

## Findings

12 historical bits, 6 named replacements; 924 masks, split 646 train / 139 dev / 139 test. All 4096 historical vectors are integrated in the finite population, with frozen codebooks of 16 or 256 labels. The learned lookup uses four Lloyd-style updates on the first 96 training masks. All four updates reduced that training objective at both bit budgets. The adaptive-prefix initializer remains better at 4 bits in the full population. At 8 bits the learned lookup supplies a new feasible upper bound, 0.027882283583635, against the CQ07 bound 0.028225241740972. This is a finite lookup result: it does not show a recurrent encoder can implement the partition compactly. Each explicit lookup mapping takes 4096 bytes in the receipt; the runtime state is a label, and the static mapping/decoder parameters are separate costs.

| Bits | Codebook | Exact population D | Head-only mean population A | Rank-8 mean population A | Rank-8 mean population D+A | Rank-8 mean test A | Rank-8 mean test D+A |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | adaptive_prefix | 0.059408253 | 0.031315535 | 0.003867817 | 0.063276069 | 0.003908504 | 0.063247006 |
| 4 | learned_lookup | 0.063123309 | 0.031158784 | 0.005169641 | 0.068292950 | 0.005019842 | 0.068605330 |
| 8 | adaptive_prefix | 0.028225242 | 0.067169511 | 0.014357896 | 0.042583138 | 0.013844987 | 0.042041835 |
| 8 | learned_lookup | 0.027882284 | 0.067355142 | 0.014714626 | 0.042596909 | 0.014314012 | 0.042199086 |

The rank-8 feature adapter reduces approximation A on the full population and held-out schedules for all four codebook/budget combinations and both seeds relative to the corresponding head-only model. These are descriptive development results. They use a frozen 64-wide random tanh projection and public typed features, including static code-cell summaries; no pretrained embedding or Theta checkpoint was loaded. The rank-8 arm trains 1219 parameters; the head arm trains 195. These are not parameter-matched comparisons. The mean rank-8 total for the two 8-bit codebooks is nearly identical, so the new lookup's reduction in D does not establish better end-to-end decoding.

The exact identity is excess Brier = D(T) + A(g,T). Maximum numerical decomposition residual: 8.9373e-14. In particular, decoder adaptation cannot repair the information lost in the label. The CQ07 certified lower bounds remain valid; these are feasible constructions, not global optimum certificates.

## Reproduction

```sh
cd experiments/bb_cq08
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -m unittest test_gym test_native_contract -v
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python gym.py --check results/pilot_v1.json --weights /tmp/cq08-weights.npz
```

The committed [receipt](results/pilot_v1.json) is reconstructed from the structured job output. It contains each frozen mapping, exact rational regret commitment, split-level weighted scores, training trace, parameter digest and source hashes. The original CI [artifact](https://github.com/patrickdugan/beyond-bayes/actions/runs/49207331941/artifacts/16715730496) contains the initial run's JSON and NumPy parameter bundle; GitHub records artifact SHA-256 `ae28b2a54e03c18c7632157f10d25f5954649999fae618d266901933b7af274b`. We verified the artifact metadata and job output through the GitHub API; the original ZIP bytes were not downloaded. Replaying the committed receipt regenerates weights and checks mapping/source/rational commitments and numerical scores to absolute tolerance 2e-8, while allowing Python version and float parameter digest to differ across compatible environments.

## External decoder stage

[Theta gym](THETA_GYM.md), [native BPD worker handoff](NATIVE_BPD_HANDOFF.md) and [Neon goal](NEON_GOAL.md) provide the next stage. Export legal typed contexts and their pooled exact posterior targets; cache local Qwen3-Embedding-0.6B vectors; train the sampled adapter or run the pinned BPD native weight-space path against parameter-count-matched direct rank-8/16 updates. The native worker is separate from the registered CPU pilot. Its source-only tests check inventory, input-contract enforcement and deterministic shape initialization. Neither Qwen nor native Theta training was performed here. They need a separately recorded local execution and preflight, including anchor, VJP/finite difference, correct LAPE provenance, and device/lease checks. CQ04 remains HEADROOM_BLOCKED; no action authority or neural confirmation follows from this pilot.
