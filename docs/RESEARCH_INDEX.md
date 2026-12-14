# Research and evidence index

Historical paths remain stable within the byte-identical [archive](../archive/ace_v010_cq05/). For old external links use the pinned November 18 commit. Versioned reports retain their original as-of-date test and proof statuses. For the current audit see [ASSESSMENT.md](ASSESSMENT.md).

## ACE authorization stack (merged)

| Version | Research | Results | Handoff | Scope |
| --- | --- | --- | --- | --- |
| v0.4–0.5 | [Research](../archive/ace_v010_cq05/RESEARCH.md) | [Results](../archive/ace_v010_cq05/RESULTS.md) | [Handoff](../archive/ace_v010_cq05/HANDOFF.md) | Witnessed evidence, quorum omission resistance, anchor antirollback |
| v0.6 | [Research](../archive/ace_v010_cq05/RESEARCH_V06.md) | [Results](../archive/ace_v010_cq05/RESULTS_V06.md) | [Handoff](../archive/ace_v010_cq05/HANDOFF_V06.md) | Conditional e-process, dependent-source clusters, matched Bayes |
| v0.7 | [Research](../archive/ace_v010_cq05/RESEARCH_V07.md) | [Results](../archive/ace_v010_cq05/RESULTS_V07.md) | [Handoff](../archive/ace_v010_cq05/HANDOFF_V07.md) | Independently replayed v2 certificates and action pinning |
| v0.8 | [Research](../archive/ace_v010_cq05/RESEARCH_V08.md) | [Results](../archive/ace_v010_cq05/RESULTS_V08.md) | [Handoff](../archive/ace_v010_cq05/HANDOFF_V08.md) | Campaign-wide nonrefundable alpha ledger |
| v0.9 | [Research](../archive/ace_v010_cq05/RESEARCH_V09.md) | [Results](../archive/ace_v010_cq05/RESULTS_V09.md) | [Handoff](../archive/ace_v010_cq05/HANDOFF_V09.md) | Parent resource scope and child risk grants |
| v0.10 | [Research](../archive/ace_v010_cq05/RESEARCH_V10.md) | [Results](../archive/ace_v010_cq05/RESULTS_V10.md) | [Handoff](../archive/ace_v010_cq05/HANDOFF_V10.md) | Root enrollment, rollover and synthetic signed measurement starts |

Earlier v0.2 materials: [README](../archive/ace_v010_cq05/history/README_v0_2.md), [Research](../archive/ace_v010_cq05/history/RESEARCH_v0_2.md), [Results](../archive/ace_v010_cq05/history/RESULTS_v0_2.md). The [November 18 README snapshot](https://github.com/patrickdugan/beyond-bayes/blob/abc89f73d223f00305eb0416a34fe5aee602494d/README.md) records intermediate v0.3–v0.10 context, historical commands, and related work.

## Dynamic information and continuation sufficiency (merged)

| Study | Research / results | Committed evidence | Interpretation |
| --- | --- | --- | --- |
| Source identifiability | [Note](../archive/ace_v010_cq05/research/broken_verifier_identifiability.md) | [Receipt](../archive/ace_v010_cq05/results/identifiability_v1.json) | Limits of inference from a broken verifier |
| Dot Matrix | [Note](../archive/ace_v010_cq05/research/dot_matrix_continuation_sufficiency_v0_1.md) | Finite analysis in note | Continuation equivalence |
| BB-CQ-01 | [Note](../archive/ace_v010_cq05/research/continuation_quotient_bridge_v0_1.md) | [Receipt](../archive/ace_v010_cq05/results/continuation_quotient_v1.json) | Exact quotient, repair tags and distinguishing continuations |
| BB-CQ-02 | [Note](../archive/ace_v010_cq05/research/bb_cq02_revocable_bayes_eca04.md) | [Receipt](../archive/ace_v010_cq05/results/bb_cq02_exact_v1.json) | Revocable factors, finite state lower bound; native pilot diagnostic |
| BB-CQ-03 | [Note](../archive/ace_v010_cq05/research/bb_cq03_verified_amendment_memory.md) | [Receipt](../archive/ace_v010_cq05/results/bb_cq03_exact_v1.json) | Named corrections and archive-assisted delta |
| BB-CQ-04 | [Protocol](../archive/ace_v010_cq05/research/bb_cq04_protocol.md), [Results](../archive/ace_v010_cq05/research/bb_cq04_results_20261118.md) | [Exact](../archive/ace_v010_cq05/results/bb_cq04_exact_v1.json), [Native development](../archive/ace_v010_cq05/results/bb_cq04_native_dev_v1.json) | HEADROOM_BLOCKED; Brier gap motivates CQ05 |
| BB-CQ-05 | [Protocol](../archive/ace_v010_cq05/research/bb_cq05_protocol.md), [Math](../archive/ace_v010_cq05/research/bb_cq05_mathematics.md), [Results](../archive/ace_v010_cq05/research/bb_cq05_results_20261118.md) | [Receipt](../archive/ace_v010_cq05/results/bb_cq05_exact_v1.json) | Exact disclosure and timing characterization; no neural confirmation |

## Active research

[BB-CQ-06](../experiments/bb_cq06/PROTOCOL.md) studies the approximate information/risk frontier. Its [results](../experiments/bb_cq06/RESULTS.md) give exact small-domain optima and twelve-slot certified intervals. Code and receipts live with the protocol, independent of historical source hashes.

[BB-CQ-07 protocol](../experiments/bb_cq07/PROTOCOL.md), [results](../experiments/bb_cq07/RESULTS.md) and [exact receipt](../experiments/bb_cq07/results/frontier_v1.json) extend CQ06 with history-specific dual bounds and certified restricted encoder optimization.

[BB-CQ-08 protocol](../experiments/bb_cq08/PROTOCOL.md), [results](../experiments/bb_cq08/RESULTS.md), and [receipt](../experiments/bb_cq08/results/pilot_v1.json) test finite learned lookup partitions and decoder approximation on held-out schedule masks. The [native worker](../experiments/bb_cq08/NATIVE_BPD_HANDOFF.md) is an external-checkpoint follow-up.

## Separate open proposals at audit time

- [PR #15](https://github.com/patrickdugan/beyond-bayes/pull/15): sharp finite-population audit completeness interval under adversarial omissions.
- [PR #16](https://github.com/patrickdugan/beyond-bayes/pull/16): theorem-audit allocation simulator, hypothetical priors and audit likelihoods.
- [PR #19](https://github.com/patrickdugan/beyond-bayes/pull/19): native recurrent projection negative pilot with failed independent raw replay; stacked on the original CQ01 feature branch.

These proposals are outside the merged baseline. See the assessment for disposition.

## Related foundations

The system draws on standard [Merkle transparency logs (RFC 9162)](https://www.rfc-editor.org/rfc/rfc9162), [anytime-valid inference](https://doi.org/10.1214/23-STS894), source/Sybil resistance, and imprecise probability. The novel research question concerns composing these tools with explicit evidence and revision contracts.
