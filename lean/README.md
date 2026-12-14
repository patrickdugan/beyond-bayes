# ACE Lean 4 proof guide

Pinned toolchain: see [lean-toolchain](../lean-toolchain) (Lean v4.35.0).

At [abc89f73d223f00305eb0416a34fe5aee602494d](https://github.com/patrickdugan/beyond-bayes/commit/abc89f73d223f00305eb0416a34fe5aee602494d), all ten modules compiled in the [November 18 CI run](https://github.com/patrickdugan/beyond-bayes/actions/runs/44317626684). The explicit placeholder scan also passed. CI does not yet emit a transitive axiom inventory. This statement updates the historical pending-compilation status for that baseline only.

~~~sh
for file in lean/ACE/*.lean; do lean "$file" || exit 1; done
~~~

| Module | Formal contract |
| --- | --- |
| [Foundations](ACE/Foundations.lean) | Clone invariance, constraint survival, cuts, lower-envelope crossing |
| [Admission](ACE/Admission.lean) | Abstract signed-slot rejection, lower-envelope soundness, event inclusion |
| [WitnessQuorum](ACE/WitnessQuorum.lean) | Honest receipt/checkpoint quorum intersection |
| [AnchorQuorum](ACE/AnchorQuorum.lean) | Anchor intersection, fork rejection and recovery sequence |
| [Conditional](ACE/Conditional.lean) | Compatibility, budget monotonicity and conditional crossing-event bound |
| [CertificateV2](ACE/CertificateV2.lean) | Structural consequences of pinned policy and replay acceptance |
| [Campaign](ACE/Campaign.lean) | Budget reservation, monotonicity and consumption |
| [Scope](ACE/Scope.lean) | Child grants, cap preservation, abandonment |
| [RootOrdering](ACE/RootOrdering.lean) | Rollover arithmetic, nonoverlapping counter windows and single start |
| [AmendmentMemory](ACE/AmendmentMemory.lean) | Conditional count identities and one-step history distinctness |

The probability space and Ville inequality are external premises of the deterministic event-inclusion proofs. Ed25519 security, independent source/signer behavior, Python semantics, durable state and executor atomicity also require separate validation. CQ05's Bayesian risk and full finite cardinality arguments appear in [the mathematical note](../research/bb_cq05_mathematics.md); they have no corresponding complete Lean theorem here. The source scan is a useful gate but does not replace examining theorem statements and axiom dependencies.
