# Privilege-Hardening Plan for the Dagger CI Executor

Workstream **H** of [Dagger-only CI cutover](../dagger-ci-cutover/README.md),
required before the cutover slice launches. Scope: the workstation executor that
runs the repository's Dagger module. The control that verifies this plan is the
`lane-isolation` check, specified
[here](../../specs/continuous_validation/features/dagger-ci-lane-isolation.md).
Each section names its evidence. An item marked *pending* is completed by the
`ci-lane-isolation` slice and must not be read as verified until it is.

## 1. Privilege each step needs

| Step | Runs as | Privilege | Why | Evidence |
|---|---|---|---|---|
| Stage the commit and hand it over | The owner, through `ci_executor_run.py` | The owner's own account, plus the installer's rule for one command | A clean checkout is proven to be the requested commit | [Bootstrap contract](../../specs/dotfiles_ai_distribution/features/ci-executor-bootstrap.md) |
| Admit one run and start the engine | `ci-executor` | An unprivileged account; rootless Podman | No step of the executor runs as root | Same |
| Build the toolchain image | The engine, as `ci-executor` | None beyond the account | The image is pinned by digest in the lockfile | [Parity contract](../../specs/continuous_validation/features/dagger-ci-cutover.md) |
| Prepare, sweep and run a privileged check's exec | Container root | The full capability set inside the container's user namespace | The evidence sandbox needs a user namespace | Escalation records in the Parity contract |
| Run the tests | `runner` | None: no capability in any set, no sudo, a locked account | The tests run as an ordinary user | Module, proof-script and empty-bounding-set sandbox tests verified (`tests/test_dagger_ci_module.py`); *pending:* live `lane-isolation` run on the managed executor |
| Hosted fallback and the advisory nightly | GitHub-hosted runners | The runner's own account | Forks, other actors and an unavailable workstation | `test.yml`, `dagger-x86-nightly.yml` |

## 2. Who may run each

- **Workstation executor:** the owner's commits and the owner's pull requests.
  A fork or another actor is refused local privileged evidence and runs hosted
  only.
- **Publisher:** a dedicated identity with status-writing authority only. Not
  provisioned yet.
- **Coordinator:** a dedicated identity, the only one that holds the merge
  credential. Not enabled yet.

## 3. How isolation from the publisher and coordinator is verified

The verifier refuses any policy whose executor, publisher and coordinator share
an identity. None of those identities, and no credential, exists inside a check's
container. What the container's root and its lane user can reach is recorded fact
by fact:

- *Pending:* the first `workstation`-profile record from the managed executor.
- Until the record exists, the boundary is established only by the module's
  tests and by the lane gate lines in earlier qualification logs.

## 4. Resource limits

| Control | Value | Evidence |
|---|---|---|
| Slice fairness | `CPUWeight=50`, `IOWeight=50` | Observed on the executor, 2026-12-25 |
| Slice memory | `MemoryHigh` 7 GiB, `MemoryMax` 9 GiB | Same |
| Persistent storage | 16 GiB engine GC target, 25 GiB managed budget, 8 GiB free floor | [Parity contract](../../specs/continuous_validation/features/dagger-ci-cutover.md) |
| Temporary storage | 512 MiB free floor on the runtime and on RAM-backed `/tmp` | Same |
| Admission | One expensive execution at a time; interactive work first at admission; a running check is never cancelled | Same |

Qualification measured 4.94 GiB of peak slice memory and 6.11 GiB of managed CI
storage for a full run.

## 5. Recovery

- The executor starts after reboot and stops under pressure without losing its
  evidence (bootstrap contract).
- Storage floors stop admission before the disk is exhausted.
- The coordinator's writer relocates by draining, fencing and exclusive
  recovery; uncertain ownership holds the queue
  ([status consumption](../../specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover.md#one-protected-writer)).

## 6. Residual risks and owners

| Risk | Mitigation | Owner |
|---|---|---|
| Test code shares the host kernel | Owner-only admission, locked dependencies, an image pinned by digest. A guest-kernel boundary is a later decision | Validation owner |
| The lane may open outbound network | Needed to resolve dependencies, as on hosted | Validation owner |
| Publisher and coordinator identities and the publisher's credential are not provisioned | Nothing can publish a Dagger decision until they are, under separate enrollment | Owner |
| A lane proof reaches the publisher and the verifiers as a supplied value | Binding the attested record is a separate slice, decided at the protection review | Validation owner |
| The staged lane skips one history-dependent test | The hosted lane still runs it | Owner decision pending |
| An unsettled owner-side handoff refusal charges the admission slot as `unknown` | Blocks later runs until operator-authorized reconciliation and release; `executor_busy` now surfaces `admission_completion_unknown` in its non-secret detail, and non-interactive `sudo` refusals that start no CI-side child are classified as settled (`ci_credential_required` / `ci_sudo_refused`) so admission releases normally | Validation owner |

### Live-run observations

- **2026-12-25 (runs `2026122501` and `2026122502`, head `2e950fa7`):** the first live managed-executor run of `lane-isolation` failed closed on `mounts_are_the_staged_set` because the Dagger/BuildKit engine bind-mounts its own init binary read-only at `/.init` in every exec (`total=21 staged=4 unexpected=1 targets=/.init`); `full` failed fast in 22 s with sibling cancellation as designed. `/.init` (read-only) is now admitted as its own named engine-init mount class, and every `lane-isolation` run prints one bounded line per fact to stdout for single-run diagnosis. The first full passing `workstation`-profile record remains *pending* the next live run.

## 7. Explicit exceptions

For confirmation at the owner protection review.

| Exception | Why it remains | Owner |
|---|---|---|
| Partitions 0 to 7, `contracts` and `lane-isolation` run with root capabilities on the exec, and the engine's syscall filter is lifted for them | The evidence sandbox needs a user namespace. The capabilities hold inside the container's user namespace only | Validation owner |
| The systemd boot and `systemd-creds` suites stay on hosted x86 Actions | Dagger has no PID-1 systemd | Distribution owner |
| The staged lane skips the one history-dependent test | A staged tree has no Git metadata | Validation owner |
