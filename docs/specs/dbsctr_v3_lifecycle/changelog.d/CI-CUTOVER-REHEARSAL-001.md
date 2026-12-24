## CI-CUTOVER-REHEARSAL-001 — Dagger CI thin-wrapper gate CLI and bidirectional cutover rehearsal

Add pure-stdlib thin-wrapper gate CLI and library `.github/ci/verify_cutover_gate.py`
and bidirectional rehearsal suite `tests/test_verify_cutover_gate.py` composing
`continuous_validation.ci_decision_records` (#530) and
`integration_coordinator.dagger_ci_verifier` (#532) ahead of Wave 4 live workflow
cutover:

- Emit closed, immutable, canonical JSON `CutoverExecutionPlan` records bound to
  `required_context="test (3.14)"` and `producer_app_id=15368` across
  `cold_hosted_full`, `verified_zero_execution`, `selective_hosted_uncovered`,
  `hosted_dagger_full`, and `refused`, with CLI exit code `0` for executable/verified
  plans and `1` for fail-closed refusals.
- Enforce instant `CI_DAGGER_CUTOVER_DISABLED` rollback precedence (including
  fail-closed rejection of invalid toggle values), held integration windows
  (`hold_integration=true`), fork/non-owner hosted routing and forged local-receipt
  refusals, anti-verdict-shopping refusals on failed executions, settled vs unsettled
  local ownership handling, and `#532` privilege-boundary validation.
- Cryptographically verify whole-wave `#453` `FreshDecision` bundles for
  `verified_zero_execution` (zero hosted shards) and selective-reuse `EquivalenceProof`
  bundles for `selective_hosted_uncovered` (exact uncovered obligations and hosted
  shards) while failing closed on tampered digests, closure/platform mismatches,
  untrusted producers, or unqualified base `full` executions.
- Rehearse the full bidirectional `C -> M -> X -> V` transition sequence without
  modifying `.github/workflows/test.yml`, branch protection, or `ci_status_publisher.py`.

Validated with `tests/test_verify_cutover_gate.py`, `tests/test_dagger_ci_verifier.py`,
`tests/test_ci_decision_records.py`, `tests/test_continuous_validation_dotfiles_adapter.py`,
`tests/test_dotfiles_validation_adapter.py`,
`test_public_tree_has_no_maintainer_identifiers`, `tests/test_opencode_control_plane.py`,
`tests/test_dbsctr_lifecycle.py`, `unittest discover -s .github/ci`, and `ty check`
under CPython 3.14. Delivery targets draft PR on branch
`dbsctr/dbsctr_v3_lifecycle/CI-CUTOVER-REHEARSAL-001` for coordinator-serialized
landing.

## Visual Evidence

Canonical State transition table and Text Equivalent live in
`docs/specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover-rehearsal.md`.

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `not_applicable` | Changelog fragment; composes existing `#530` and `#532` stdlib modules inside `.github/ci`. |
| Interaction | `not_applicable` | Single-shot deterministic CLI evaluation. |
| State | `not_applicable` | Canonical `C -> M -> X -> V` transition table lives in `docs/specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover-rehearsal.md`. |
| Data/trust | `not_applicable` | Inherits actor and OS-identity trust boundaries from `#532`. |
| Schema | `not_applicable` | Closed JSON execution-plan contract documented in the feature specification. |
| Dependency/deployment | `not_applicable` | Source-only rehearsal ahead of Wave 4 `test.yml` cutover. |
| Quantitative | `not_applicable` | No measured performance or threshold comparison claimed here. |
