# Dagger CI Privilege Hardening and Thin-Wrapper Verifier

Prepares the `dbsctr_v3_lifecycle` half of Dagger-only CI cutover in parallel
with Wave 1 Parity: specifies the privileged-execution hardening boundary
(`dagger-ci-cutover` `INT-009`), implements the pure-stdlib candidate/producer
verifier (`private_dot_config/dotfiles-ai/integration_coordinator/dagger_ci_verifier.py`),
and proves the instant cold-hosted rollback toggle
(`CI_DAGGER_CUTOVER_DISABLED=true`) and coordinator refusal cases (`A`, `T`).

## Context map

| Context | Repository | Responsibility |
|---|---|---|
| `dbsctr_v3_lifecycle` | `Saltiola7/dotfiles-ai` | Privilege-hardening policy, thin-wrapper `test (3.14)` verifier logic, rollback toggle, and coordinator refusal checks |

## Statements

| ID | Kind | Summary |
|---|---|---|
| INT-001 | requirement | Enforce the privileged-execution hardening boundary: local privileged Dagger evidence is valid only for configured owner actors with zero credential exposure inside test containers; forks and non-owner actors route to hosted execution. |
| INT-002 | requirement | Verify exact candidate, predecessor, ordered parents, producer identity, current attempt, and complete obligations for `test (3.14)`, with `CI_DAGGER_CUTOVER_DISABLED=true` selecting cold-hosted execution immediately. |
| INT-003 | decision | Keep file ownership disjoint (`dagger_ci_verifier.py`, `test_dagger_ci_verifier.py`, `changelog.d/CI-CUTOVER-VERIFIER-001.md`) for parallel Wave 1 delivery. |

## Delegation handoff

- **Single writer (`CI-CUTOVER-VERIFIER-001`):** owns `private_dot_config/dotfiles-ai/integration_coordinator/dagger_ci_verifier.py`, `tests/test_dagger_ci_verifier.py`, `docs/specs/dbsctr_v3_lifecycle/features/dagger-ci-privilege-and-verifier.md`, and `docs/specs/dbsctr_v3_lifecycle/changelog.d/CI-CUTOVER-VERIFIER-001.md`.
- **Disjointness:** modifies neither `test.yml` nor `continuous_validation` runtime files; requires no `ci-executor` slot.
- **Validation:** `pytest tests/test_dagger_ci_verifier.py -q`, `ty check`, and publication/lifecycle contract suites.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | Trust and actor-routing table in the feature specification. |
| Interaction | `not_applicable` | Deterministic pure verification call returning `verified`, `run_hosted_fallback`, or `refused`. |
| State | `not_applicable` | Stateless evaluation over immutable candidate inputs. |
| Data/trust | `required: table` | Credential and actor trust isolation table in the feature specification. |
| Schema | `not_applicable` | Consumes closed JSON decision envelopes without introducing a separate database. |
| Dependency/deployment | `not_applicable` | Source preparation; live `test.yml` switch remains in Wave 4. |
| Quantitative | `not_applicable` | Security and verification correctness specification. |
