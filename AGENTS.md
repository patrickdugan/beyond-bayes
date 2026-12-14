# Repository guidance for research agents

Read [README.md](README.md), [docs/RESEARCH_INDEX.md](docs/RESEARCH_INDEX.md) and [docs/ASSESSMENT.md](docs/ASSESSMENT.md) before choosing an experiment or modifying the authorization stack.

- Work on a named research branch, retain historical reports and reproducible negative results, and use a draft PR for review. The archived November 18 snapshot is immutable. Run its existing CLI and imports from `archive/ace_v010_cq05/`. Place new experiments in their own `experiments/<study>/` directories with protocol, tests, runner and results.
- Preserve preregistered protocols, source hashes, exact receipts, and frozen implementation revisions. Write new experiments and receipts to new paths. A new source version must declare its own freeze and provenance; do not silently regenerate a historical artifact.
- Separate exact mathematics, synthetic population results, simulation, learned-state development pilots and protected confirmation. Record the information contract, matched comparators, metrics, gates and failed controls. Never upgrade a development result to a confirmed result by rewriting a report.
- Treat signed keys, independent sampling, the conditional null, archive truth, quorum durability, acquisition ordering and protected effects as distinct assumptions. Demos use deterministic fixture credentials only. Do not use this repository to authorize real assets or safety-critical actions.
- Run the archived Python suite and five receipt checks in [docs/REPRODUCE.md](docs/REPRODUCE.md) and the pinned Lean modules for changes affecting inference or verification. Report exact test status, commit, commands, environment and blockers. For documentation-only changes, check links and verify that source and evidence blobs are unchanged; CI still runs on PRs.
- Keep private keys, credentials, protected roots, external checkpoints and personal data out of Git. Native ECA-04 experiments require a caller-provided SHA-verified checkpoint and an explicitly permitted root set. Preserve the untouched confirmation cohort.

Do not merge or close unrelated research PRs without explicit scope and review.
