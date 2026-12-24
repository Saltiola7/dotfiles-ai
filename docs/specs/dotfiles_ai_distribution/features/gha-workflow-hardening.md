# GitHub Actions Companion Workflow Hardening

Status: Ready for Build on 2026-12-24 (`INT-001`..`INT-003`) for initiative
[`gha-workflow-hardening`](../../../initiatives/gha-workflow-hardening/README.md),
slice `gha-workflow-hardening` (context `dotfiles_ai_distribution`, risk
`elevated`, delivery `draft_pr`).

## Problem, Goals, and Non-Goals

A security and reliability audit across `.github/workflows/*.yml` found zero
external-contributor exploitation paths (all `uses:` actions are 40-SHA pinned
and no untrusted input reaches shell sinks), but identified missing defensive
controls on four companion workflows: `rhel-remote-user.yml` omits top-level
`permissions`, `concurrency`, `timeout-minutes`, `persist-credentials: false`,
and pins a mutable `registry.access.redhat.com/ubi10/ubi` tag; `semgrep.yml`
omits `concurrency`, `timeout-minutes`, and `persist-credentials: false`; and
`remote-opencode-service.yml` and `dependency-lane-audit.yml` omit
non-cancelling `concurrency` groups.

- **Goals:**
  1. Enforce explicit `permissions: contents: read`, `persist-credentials: false`,
     `timeout-minutes: 20`, `concurrency` (`cancel-in-progress: false`), and
     digest-pinned UBI 10 (`registry.access.redhat.com/ubi10/ubi:10.1-1779773234@sha256:15f0a6e2b448ac7aa24425c9ab541e6402dc32b782844a285ccaeffb1c938fe1`)
     in `.github/workflows/rhel-remote-user.yml`.
  2. Enforce `concurrency` with `cancel-in-progress: false` in
     `remote-opencode-service.yml`, `dependency-lane-audit.yml`, and
     `semgrep.yml`, plus `timeout-minutes: 20` and `persist-credentials: false`
     in `semgrep.yml`.
  3. Enforce these invariants continuously with dedicated regression tests in
     `tests/test_gha_workflow_hardening.py`.
- **Non-Goals:**
  - Modifying `.github/workflows/test.yml`, `.github/workflows/dagger-x86-nightly.yml`,
    or `.github/workflows/dbsctr-integration.yml` (owned by sibling slices).

## Domain and Contracts

| Workflow | Permissions | Checkout `persist-credentials` | Concurrency (`cancel-in-progress`) | Job Timeout | Container Image Pin |
|---|---|---|---|---|---|
| `rhel-remote-user.yml` | `contents: read` | `false` | `false` | `20` min | `ubi10/ubi:10.1-1779773234@sha256:15f0a6e2...` |
| `remote-opencode-service.yml` | `contents: read` | `false` | `false` | `20` min | Built from local `Containerfile` |
| `dependency-lane-audit.yml` | `contents: read` | `false` | `false` | `5` min | Host `ubuntu-24.04` |
| `semgrep.yml` | `contents: read` | `false` | `false` | `20` min | `semgrep/semgrep` |

## Behavior

1. **Given** any of the four companion workflows, **when** a pull request or
   `main` push triggers a run, **then** `GITHUB_TOKEN` receives only
   `contents: read` and `actions/checkout` writes no persisted Git credentials
   into `.git/config`.
2. **Given** an in-progress companion workflow run on a branch or pull request,
   **when** a newer event arrives in the same concurrency group, **then**
   GitHub queues the newer run without cancelling the running check
   (`cancel-in-progress: false`).
3. **Given** `rhel-remote-user.yml`, **when** the job container starts, **then**
   it pulls the exact SHA-256 digest of UBI 10 matching `.github/ci/dagger/.dagger/lock`
   and enforces a 20-minute ceiling.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `not_applicable` | Companion workflow table above captures the complete trust and scope boundary. |
| Interaction | `not_applicable` | Single-step GitHub runner lifecycle. |
| State | `not_applicable` | Standard GitHub Actions queued/in_progress/completed states. |
| Data/trust | `not_applicable` | Token permissions and checkout persistence columns above define trust controls. |
| Schema | `not_applicable` | No new persistent data schema. |
| Dependency/deployment | `not_applicable` | Source-only workflow definitions. |
| Quantitative | `not_applicable` | Defensive hardening specification without performance claims. |

## Risks and Validation

- **Risk (`elevated`):** Editing live CI workflows could break PR path checks if
  YAML syntax or container digests drift. Mitigated by parsing all four YAML
  files in `tests/test_gha_workflow_hardening.py` and asserting exact digest
  parity with `.github/ci/dagger/src/dotfiles_ci/toolchain.py`.
- **Validation:** `pytest tests/test_gha_workflow_hardening.py tests/test_rhel_target.py -q`
  plus publication and lifecycle contract suites.
