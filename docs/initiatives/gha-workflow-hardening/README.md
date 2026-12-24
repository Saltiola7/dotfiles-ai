# GitHub Actions Companion Workflow Hardening

Hardens the repository's four companion GitHub Actions workflows
(`rhel-remote-user.yml`, `remote-opencode-service.yml`,
`dependency-lane-audit.yml`, and `semgrep.yml`) with explicit least-privilege
permissions, non-cancelling concurrency, bounded timeouts, credential-free
checkouts, and digest-pinned container execution while keeping `test.yml` and
`dagger-x86-nightly.yml` disjoint for parallel Dagger CI parity delivery.

## Context map

| Context | Repository | Responsibility |
|---|---|---|
| `dotfiles_ai_distribution` | `Saltiola7/dotfiles-ai` | Companion GitHub Actions workflow definitions and regression tests |

## Statements

| ID | Kind | Summary |
|---|---|---|
| INT-001 | requirement | Harden `rhel-remote-user.yml` with `permissions: contents: read`, `concurrency: cancel-in-progress: false`, `timeout-minutes: 20`, `persist-credentials: false`, and digest-pinned UBI 10 container image. |
| INT-002 | requirement | Add `concurrency: cancel-in-progress: false` to `remote-opencode-service.yml`, `dependency-lane-audit.yml`, and `semgrep.yml`, plus `timeout-minutes: 20` and `persist-credentials: false` on `semgrep.yml`. |
| INT-003 | decision | Keep `test.yml` and `dagger-x86-nightly.yml` disjoint so this slice runs and lands in parallel with active Dagger CI parity. |

## Delegation handoff

- **Single writer (`CI-WORKFLOW-HARDENING-001`):** owns `.github/workflows/{rhel-remote-user,remote-opencode-service,dependency-lane-audit,semgrep}.yml`, `tests/test_gha_workflow_hardening.py`, `docs/specs/dotfiles_ai_distribution/features/gha-workflow-hardening.md`, and `docs/specs/dotfiles_ai_distribution/changelog.d/CI-WORKFLOW-HARDENING-001.md`.
- **Disjointness:** touches none of `test.yml`, `dagger-x86-nightly.yml`, `.github/ci/dagger/**`, or `continuous_validation` files; requires no `ci-executor` slot.
- **Validation:** `pytest tests/test_gha_workflow_hardening.py tests/test_rhel_target.py tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers tests/test_dbsctr_lifecycle.py -q`.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `not_applicable` | Single-context workflow configuration table above covers ownership. |
| Interaction | `not_applicable` | Standard GitHub Actions event evaluation without cross-service handoff. |
| State | `not_applicable` | Non-cancelling queue semantics (`cancel-in-progress: false`) introduce no custom state machine. |
| Data/trust | `not_applicable` | Covered by the workflow security controls table in the feature specification. |
| Schema | `not_applicable` | Standard GitHub Actions YAML schema. |
| Dependency/deployment | `not_applicable` | Single-slice independent draft PR delivery. |
| Quantitative | `not_applicable` | Security and reliability hardening slice making no throughput claim. |
