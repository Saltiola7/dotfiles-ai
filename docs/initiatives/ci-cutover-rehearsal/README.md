# Dagger CI Thin-Wrapper Gate CLI and Cutover Rehearsal

Delivers `.github/ci/verify_cutover_gate.py` and `tests/test_verify_cutover_gate.py`
in parallel with Wave 2 (`dagger-ci-publication`), composing the delivered
`ci_decision_records.py` (#530) and `dagger_ci_verifier.py` (#532) contracts to
qualify workstream `T` (bidirectional execution switch, whole-wave and selective
reuse vs cold-hosted execution, settled fallback, held integration windows, and
instant `CI_DAGGER_CUTOVER_DISABLED=true` rollback) ahead of Wave 4 cutover.

## Context map

| Context | Repository | Responsibility |
|---|---|---|
| `dbsctr_v3_lifecycle` | `Saltiola7/dotfiles-ai` | Thin-wrapper `test (3.14)` verifier CLI and bidirectional cutover/rollback rehearsal (`T`) |

## Statements

| ID | Kind | Summary |
|---|---|---|
| INT-001 | requirement | Compose `ci_decision_records.py` (#530) and `dagger_ci_verifier.py` (#532) in `.github/ci/verify_cutover_gate.py` for the `test (3.14)` (`app_id: 15368`) thin-wrapper verifier. |
| INT-002 | requirement | Rehearse bidirectional `CI_DAGGER_CUTOVER_DISABLED` transitions, whole-wave reuse, selective reuse returning exact uncovered obligations, settled fallback, anti-shopping failure refusals, and held integration windows. |
| INT-003 | decision | Keep `.github/workflows/test.yml` untouched until Wave 4 live cutover approval so `W2-1` and `W2-2` execute concurrently with zero file overlap. |

## Delegation handoff

- **Single writer (`CI-CUTOVER-REHEARSAL-001`):** owns `.github/ci/verify_cutover_gate.py`, `tests/test_verify_cutover_gate.py`, `docs/specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover-rehearsal.md`, and `docs/specs/dbsctr_v3_lifecycle/changelog.d/CI-CUTOVER-REHEARSAL-001.md`.
- **Disjointness:** modifies neither `ci_status_publisher.py` nor `.github/workflows/test.yml`; requires no `ci-executor` slot.
- **Validation:** `pytest tests/test_verify_cutover_gate.py -q`, `.github/ci` unittest discovery, `ty check`, and publication/lifecycle contract suites.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `not_applicable` | Composes already-delivered `continuous_validation` and `integration_coordinator` verifiers inside `.github/ci`. |
| Interaction | `not_applicable` | Synchronous single-shot CLI evaluation. |
| State | `required: table` | Bidirectional transition & rehearsal table in the feature specification. |
| Data/trust | `not_applicable` | Inherits actor/credential trust rules from `dagger-ci-privilege-and-verifier.md` (#532). |
| Schema | `not_applicable` | Consumes `#530` v1 JSON records and emits a closed JSON execution plan. |
| Dependency/deployment | `not_applicable` | Source preparation ahead of Wave 4 `test.yml` switch. |
| Quantitative | `not_applicable` | Correctness and rollback rehearsal specification. |
