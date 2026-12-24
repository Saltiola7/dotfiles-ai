# CI Decision Records (Issue #453 Wire Foundation)

Delivers the pure standard-library versioned three-record validation reuse
contract (`ImmutableExecution`, `EquivalenceProof`, and `FreshDecision`) in
`private_dot_config/dotfiles-ai/continuous_validation/ci_decision_records.py`
so Wave 2 (`dagger-ci-publication`) and Wave 3 (`dagger-ci-status-consumption`)
consume one deterministic, fail-closed record verifier.

## Context map

| Context | Repository | Responsibility |
|---|---|---|
| `continuous_validation` | `Saltiola7/dotfiles-ai` | Three-record `#453` wire schema, canonical digesting, equivalence proof and fresh decision validation |

## Statements

| ID | Kind | Summary |
|---|---|---|
| INT-001 | requirement | Keep `ImmutableExecution`, `EquivalenceProof`, and `FreshDecision` distinct, closed-schema, and canonically SHA-256 digested. |
| INT-002 | requirement | Permit reuse across unrelated base movement only with positive equivalence proof of every required input; fail closed on any missing, drifted, untrusted, or stale binding. |
| INT-003 | decision | Keep file ownership strictly disjoint (`ci_decision_records.py`, `test_ci_decision_records.py`, `changelog.d/CI-DECISION-RECORDS-001.md`) for parallel Wave 1 execution. |

## Delegation handoff

- **Single writer (`CI-DECISION-RECORDS-001`):** owns `private_dot_config/dotfiles-ai/continuous_validation/ci_decision_records.py`, `tests/test_ci_decision_records.py`, `docs/specs/continuous_validation/features/ci-decision-records.md`, and `docs/specs/continuous_validation/changelog.d/CI-DECISION-RECORDS-001.md`.
- **Disjointness:** touches none of `runner.py`, `ci_executor_run.py`, `.github/**`, or shared `CHANGELOG.md`; requires no `ci-executor` slot.
- **Validation:** `pytest tests/test_ci_decision_records.py -q`, `ty check`, and publication/lifecycle contract suites.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `not_applicable` | Single-module pure-stdlib boundary within `continuous_validation`. |
| Interaction | `not_applicable` | Synchronous pure verification functions. |
| State | `not_applicable` | Records are immutable values; no mutable lifecycle state. |
| Data/trust | `not_applicable` | Covered by the three-record binding table in the feature specification. |
| Schema | `required: table` | Three-record field and digest bindings in the feature specification. |
| Dependency/deployment | `not_applicable` | Library preparation with zero service deployment. |
| Quantitative | `not_applicable` | Correctness and cryptographic-binding specification. |
