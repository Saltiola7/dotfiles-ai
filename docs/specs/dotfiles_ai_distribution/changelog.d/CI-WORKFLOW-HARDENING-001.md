## CI-WORKFLOW-HARDENING-001 — Harden companion GitHub Actions workflows

Harden the four companion workflows (`.github/workflows/rhel-remote-user.yml`,
`.github/workflows/remote-opencode-service.yml`,
`.github/workflows/dependency-lane-audit.yml`, and
`.github/workflows/semgrep.yml`) while leaving `test.yml`,
`dagger-x86-nightly.yml`, and `dbsctr-integration.yml` untouched.

- `.github/workflows/rhel-remote-user.yml`: add top-level `permissions: contents: read`,
  non-cancelling `concurrency` (`cancel-in-progress: false`), `timeout-minutes: 20` on
  `smoke`, `persist-credentials: false` on `actions/checkout`, and digest-pin the UBI 10
  container to `registry.access.redhat.com/ubi10/ubi:10.1-1779773234@sha256:15f0a6e2b448ac7aa24425c9ab541e6402dc32b782844a285ccaeffb1c938fe1`
  matching `.github/ci/dagger/src/dotfiles_ci/toolchain.py` and `.github/ci/dagger/.dagger/lock`.
- `.github/workflows/remote-opencode-service.yml` and
  `.github/workflows/dependency-lane-audit.yml`: add top-level non-cancelling
  `concurrency` (`cancel-in-progress: false`) while preserving read-only permissions,
  job timeouts, and `persist-credentials: false`.
- `.github/workflows/semgrep.yml`: add top-level non-cancelling `concurrency`,
  `timeout-minutes: 20`, and `persist-credentials: false` on `actions/checkout`.
- `tests/test_gha_workflow_hardening.py`: add stdlib YAML regression suite covering
  permissions, concurrency, timeouts, 40-SHA action pins, checkout credential
  persistence, and UBI 10 digest parity with `toolchain.py` and `.dagger/lock`.

Validation: targeted pytest regression, RHEL target, dependency maintenance,
remote OpenCode service, publication, control-plane, integration-workflow, and
DBSCTR lifecycle suites plus `ty check` on `tests/test_gha_workflow_hardening.py`
and `.github/ci` dependency-lane unit tests. Gate exceptions: none. Deployment:
none (repository CI workflow definitions only). Rollback: revert this cycle's
commit to restore prior companion workflow definitions. Intended delivery:
draft pull request from `dbsctr/dotfiles_ai_distribution/CI-WORKFLOW-HARDENING-001`
to `origin/main` (serialized by coordinator).

## Visual Evidence

Visual evidence is `not_applicable` for this changelog fragment (including
quantitative evidence); see `docs/specs/dotfiles_ai_distribution/features/gha-workflow-hardening.md`
for the slice's Visual Evidence plan.
