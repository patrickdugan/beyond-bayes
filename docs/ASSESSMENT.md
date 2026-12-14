# Beyond Bayes: repository and research assessment

14 December 2026. Inspected baseline [abc89f73d223f00305eb0416a34fe5aee602494d](https://github.com/patrickdugan/beyond-bayes/commit/abc89f73d223f00305eb0416a34fe5aee602494d), the recursive Git tree, latest merged research notes, release result summaries, Lean module declarations, open PR metadata and baseline CI job logs. This is a scoped source/documentation audit, not a complete independent security review or a new neural experiment.

## Evidence inventory

| Claim | Evidence grade | Assessment |
| --- | --- | --- |
| Matched ACE and robust Bayesian IID decisions | Synthetic benchmark plus shared candidate-set argument | Supported under the same null, decision thresholds and adversarial protection. Naive IID Bayes attack failures demonstrate misspecification. They cannot establish superiority over matched robust Bayes. |
| Conditional anytime false-authorization control | Mathematical argument plus deterministic Lean event-inclusion contracts | Conditional. The null model, predictable betting, bounded corruption and sampling assumptions remain external. In Conditional.lean the theorem consumes event-mass monotonicity and the Ville premise as hypotheses. |
| Witness omission and rollback resistance | Exact quorum arithmetic, local fault-injection and signed-vector checks | Supported inside the modeled fault and timing contract. A real distributed trust model, physical independence and executor atomicity remain open. |
| Campaign and root-scope budget control | Algebra, synthetic probabilities, Lean ledger lemmas | Supported conditional on valid post-reservation evidence. Reset and pre-peeking counterexamples should remain first-class. |
| Finite continuation memory | Exact finite witnesses and independently replayed enumeration | Strong mathematical development evidence. The proof is contract-specific; arbitrary approximate or continuous hidden-state capacity is outside its scope. |
| CQ05 disclosure law | Exact rational population calculation, independent small-domain oracle | Supported in its registered information contract. The Brier gap measures information loss. CQ05 is development motivated by CQ04, without independent empirical confirmation. |
| Source-aware neural memory | Public native frozen GRU diagnostics | Unconfirmed. CQ04 authorization headroom was below the registered minimum. PR #19's first raw pilot was not retained for independent replay. |

### Quantitative anchors

- v0.6 matched robust Bayes and ACE both authorize unsafely in 0.025% of the simulated attacked risky worlds, with 86.75% unnecessary denial in the safe worlds (4,000 trials per truth). Naive Bayes gives 79.475% unsafe authorization under the same scenario but lacks matched protection. These are descriptive Monte Carlo rates.
- v0.9 independent repeated testing: 64.1514% false-open probability for 20 fresh 5% chances; 4.8830% when 5% is split across 20. Seeing 20 candidates before reserving one 5% allowance restores 64.1514% under the stated model.
- CQ04 six replacements: exact authorization-cost advantage 0.006206757142 < 0.02 threshold, HEADROOM_BLOCKED; Brier gap 0.064462690844785. Full replay GRU cost 0.196706 versus full Bayes 0.196611 on the public development fixture.
- CQ05 six replacements: coarse Brier 0.170499060115450, full Brier 0.106036369270665; 72.288984% recovery after five individual old-value disclosures, 100% after six. A three-bit old-count message from an authenticated archive supports the exact endpoint. The archive and validation cannot be charged as zero.
- CQ05 delayed named correction: 12 bits for all 4,096 old histories, or up to ten additional tag bits if the 13-valued posterior label is stored separately. Early disclosure allows a compact valid-count state. This is a zero-error worst-case finite-state claim.

Sources: [v0.6 results](../archive/ace_v010_cq05/RESULTS_V06.md), [v0.9 results](../archive/ace_v010_cq05/RESULTS_V09.md), [CQ04 results](../archive/ace_v010_cq05/research/bb_cq04_results_20261118.md), [CQ05 results](../archive/ace_v010_cq05/research/bb_cq05_results_20261118.md).

## What is verified remotely

The baseline [main Actions run](https://github.com/patrickdugan/beyond-bayes/actions/runs/44317626684) completed successfully on 18 November. Its Python log records 300 tests in 29.017 seconds and OK. All five exact CQ receipt replay steps passed. The Python job also passed the synthetic signed-certificate demos and benchmark smoke steps. The Lean job compiled all ten files using the pinned toolchain and passed the placeholder scan. Warnings included unused variables and deprecated if_pos rewrites. Compilation covers the written statements; the full Bayesian/cardinality proofs in CQ05, cryptographic implementation semantics and probability-space construction remain outside the Lean proof set. No transitive axiom inventory is reported by this CI.

The local clone in this audit failed because github.com could not resolve in the execution container. Files, tree, branch and CI were accessed through the GitHub connector. No fresh local suite, native checkpoint replay, or external-archive recovery was performed. The documented CI evidence is from the pinned baseline.

## Repository maintenance

The previous README was 28,477 bytes with reverse-chronological additions, duplicated historical entry points, outdated draft status and outdated Lean verification text. The new landing page separates current claims from earlier reports; a version index retains all historical report paths and links to the unchanged previous README by commit. The Lean guide now lists all ten files and the verified baseline. The reproduction guide captures exact replay commands and dependency versions. Ignore rules exclude generated Lean files. Agent guidance protects source freezes, receipts and held-out data.

The flat Python layout and versioned root reports are intentional for this pass. Moving the files would affect imports, CLI commands, citation targets and potentially source-hashed receipt manifests. A package migration needs its own compatibility plan and end-to-end replay. No historical result, benchmark, source, test, workflow or receipt is deleted or rewritten.

## Open branch triage

Checked on 14 December relative to the audited main head.

| PR | Status | Disposition |
| --- | --- | --- |
| [#15](https://github.com/patrickdugan/beyond-bayes/pull/15) | 54 commits behind, 4 ahead; not mergeable | Rebase or port the standalone completeness module, six tests and note into a fresh branch. The interval is sharp conditional on an independently fixed expected universe. Reconcile README through the index. |
| [#16](https://github.com/patrickdugan/beyond-bayes/pull/16) | 54 behind, 7 ahead; not mergeable | Separate EvalMath-facing study. Reported historical CI failure and hypothetical probabilities need a clean replay and calibration plan. |
| [#19](https://github.com/patrickdugan/beyond-bayes/pull/19) | 42 behind main, 6 ahead; mergeable against the old stacked base | Preserve the negative pilot and its failed replay provenance. Retarget only after checking its two research notes against merged CQ02–05. Logged TV 0.07769 exceeded 0.05 and sham-minus-projection was negative. |

No open PR is closed, merged, retargeted or rewritten during cleanup.

## Scientific priority

The repository's strongest research direction is **dynamic sufficiency under revision**. An ordinary posterior over the current regime may discard information about hidden schedules, report identities and future interventions. CQ01–05 give a concrete model in which the future contract dictates the state complexity.

Proposed BB-CQ-06: characterize the approximate memory/risk frontier for the same delayed schedule law, before training more recurrent models. This is a proposal, not a measured result.

Let X be the old bit vector, S the independently selected hidden correction set, Y its replacement bits, K the regime, and T = f(X) a finite encoding produced before S is disclosed. For each encoding budget b, minimize the expected squared distance between the full posterior and the optimal posterior given (T,S,Y), over encoders with at most 2^b states. This is exactly the excess Brier risk for an optimal decoder under the stated information set. The optimal risk is nonincreasing in b, equals zero at b=n, and is strictly positive for b<n under the CQ05 delayed zero-error contract with 1<=|S|<n and full-support discrete observations. The strict positivity follows from the separating-continuation argument plus a finite set of deterministic encoders; no numerical frontier is asserted here. If the old-count label is supplied for free, count its bits separately and treat that as a second contract.

First compute exact small-n optima by partition enumeration or a certified optimization method. Include count-only, raw-history, random partition, block-count and archive-assisted baselines under explicit accounting. For n=12 report bounds unless an exact optimizer is certified. Measure full accepted-history Bayes, optimal reduced-information Bayes, and only then learned encoders with matched information and bit budgets. Use the same proper-score decomposition to separate information loss from decoder error. Freeze the new protocol before reading its frontier; preserve negative results. CQ04's authorization threshold remains in force for action claims.

A formalization of the delayed-subset separation lemma and its finite-state cardinality consequence is the highest-value next Lean target. The existing arithmetic module verifies only conditional count identities and one-step distinctness. For deployment-oriented ACE, the next proof/engineering obligations are physical pre-start information control and atomic rollover/action consumption, followed by distributed replica fault testing. They are independent of the CQ result.

The name Beyond Bayes can stay. Its defensible meaning is expanding the evidence and future-information contract around Bayesian inference. A claim that the system supersedes optimal Bayes would require a different theorem and comparator.

## Subsequent layout migration

The user requested a cleaner presentation after the initial audit. The complete audited baseline now lives at `archive/ace_v010_cq05/`, with its original Git tree SHA `45b100b2707593c4d77e01c640e502273b8ae740`. Current docs and new experiments are separate. Run historical commands inside the archive; root-level legacy CLI paths intentionally change. The prior assessment above describes the pre-migration tree.

BB-CQ-06 subsequently executed the registered development protocol, reporting exact small-domain optima and certified twelve-slot bounds. See [the result](../experiments/bb_cq06/RESULTS.md). The original proposal above is retained for chronology.
