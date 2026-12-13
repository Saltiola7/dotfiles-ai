# CI Executor Bootstrap

## Authority and behavior

[Dagger CI cutover](../../../initiatives/dagger-ci-cutover/README.md)
INT-002, INT-015, INT-016, INT-026 and INT-027, slice `ci-executor-bootstrap`.
The [Distribution Profile](../PROFILE.md) and [Product Intent](../PRODUCT.md)
apply. Risk is elevated: the owner provisions a dedicated user and a privileged
engine container. Deliver through a draft PR. Confirm external and irreversible
steps with the owner at execution time; managed deployment follows affected
validation. This slice establishes no PR or merge authority.

Terms:

- **CI user**: a dedicated local operating-system user that owns the executor.
- **Executor**: the CI user's Dagger engine, cache, receipts and service units.
- **Root steps**: the three actions that need administrator rights.

**Managed installer.** On the Linux ARM64 workstation, chezmoi delivers
`dot_local/bin/executable_ci-executor` as `~/.local/bin/ci-executor` together
with `pyproject.toml` and `uv.lock` from the committed
[SDK runtime](../../../../private_dot_config/dotfiles-ai/continuous_validation/dagger_runtime/).
The installed command resolves both files under
`~/.config/dotfiles-ai/continuous_validation/dagger_runtime/` without a source
checkout. Select precisely these assets for this installer; keep unrelated
adapter files and project-level manifests outside this selection. Other
targets gain no executor.

- Given no flag, report root steps, disk headroom, Podman version, pin drift
  and planned changes. Do not prompt, escalate, download or change persistent
  state. Distinguish verified absence from inaccessible evidence (`unknown`).
  A matching last-success receipt describes a past apply, not live health.
- Given `--apply` with an outstanding root step, report the owner action
  and stop. Print commands only where the account and storage layout prove
  them applicable. Never execute a root step.
- Given every root step is done and `--apply`, when it runs, then as the CI user
  it installs or verifies each pinned component, starts the engine, and prints
  one typed result per component.
- Given a successful apply, when it runs again and nothing drifted, then it
  changes nothing and reports `already_current` for every component.
- Given `--stop`, stop and verify the executor even under disk pressure or
  with missing installer inputs. Permit the lingering user manager and
  OS-managed runtime state. Never terminate the entire account to claim success.

**Root steps, performed by the owner:**

1. Create the CI user with subordinate user and group ID ranges, so rootless
   Podman can create user namespaces.
2. Enable lingering for the CI user, so its units run without a login.
3. Grow the guest disk by at least 40 GiB and extend the backing partition
   and filesystem used by the CI home (INT-016).

**Pinned components.**

| Component | Pin | Where it lives |
|---|---|---|
| Dagger CLI | 0.21.10, release archive checked by SHA-256 | The CI user's private binary directory |
| Dagger SDK | `dagger-io` 0.21.10 from the committed runtime lockfile | The CI user's isolated environment |
| Engine | Dagger engine 0.21.10 image, by digest | Rootless Podman under the CI user |

Use the upstream release checksum for the CLI archive and the corresponding
verified binary digest for installed drift. Verify the SDK project and frozen
lock together, including the `dagger-io` pin. The registry index and selected
`linux/arm64` manifest have distinct digests. Verify their relationship and
the running container's image; a matching version string alone is insufficient.

**Isolation and storage.**

- Everything the executor owns lives under the CI user's home directory:
  binaries, the SDK environment, engine state, cache and receipts.
- The engine listens on a private Unix socket owned by the CI user inside
  its `0700` directory. Verify the actual socket type, ownership, private
  directory and SDK connection. Reject substituted paths. No host directory
  outside the CI home is bind-mounted and no TCP port is exposed.
- Only the managed installer code and frozen runtime inputs cross from the
  owner's installation. No owner credentials, environment or private files
  are shared with the executor. The installer holds no forge credential.
- The Dagger binary already on the owner's own path is not replaced.

**Fail closed.** A pin mismatch, missing subordinate ID ranges, insufficient
headroom, or an unexpected engine version or platform stops apply before
the next component. Preserve verified components. An interrupted or refused
apply must be distinguishable from a verified installation on retry.

**Not in this slice.** The Dagger module and its toolchain image, the publisher,
any forge credential, any workflow file, and any protection setting.

## Contracts

- Pins are recorded in the canonical installer inventory
  ([`docs/UPDATES.md`](../../../UPDATES.md)). A pin changes only through the
  requalification the continuous validation Profile requires (INT-019).
- Only `--apply` may download pinned CLI, locked SDK dependencies or engine
  content from their declared upstreams. A current installation needs no pull.
- Post-conditions of a successful apply: the CLI and the engine report 0.21.10,
  the engine's default platform is `linux/arm64`, the socket is reachable only
  by the CI user, and the disk headroom holds.
- The CI user owns its units and private state. The owner initiates `--stop`
  and separately authorizes retirement: verify stop, disable lingering and
  retire the dedicated account, ranges and owned data through their host
  owners. A stop preserves installed files, volume and last-success evidence.

## Interfaces

The Python standard-library entry point prints one JSON object with
`schema_version: 1` and `result`. Successful reports include `root_steps`,
`host`, `pins`, `pin_drift` and `planned_changes`. Apply returns per-component
results for CLI, SDK and engine, including verification observations. Exit `0`
for `reported`, `applied`, `already_current` or `stopped`, `2` for
`root_step_required`, `1` for `refused`. Identify the blocked step or refusal
reason and completed work; keep diagnostics bounded and free of credentials.

**CI-user phase.** Both homes are private. For apply or stop the owner
authorizes the account change in the same terminal (`sudo -v` if needed).
Use non-interactive `sudo -n -H -u ci-executor` with isolated system Python.
Pass the installer source directly for either phase. Supply the two SDK
inputs only on apply.
Validate the target identity, private home, phase and input shape. Use the
CI user's runtime directory and system tools. A missing or inconsistent phase
result cannot establish success. Resolve prior provisioning evidence in the
CI phase before choosing the initial or reapply capacity check. An unknown
owner-side report must not force an already qualified executor through the
initial 40 GiB free-space check.

**Layout relative to the CI home:**

| Path | Purpose |
|---|---|
| `.local/bin/dagger` | Verified CLI |
| `.local/share/dagger-ci/sdk/` | Frozen project, lock and isolated environment |
| `.local/share/dagger-ci/engine.json` | Engine garbage collection policy |
| `.local/share/dagger-ci/run/engine.sock` | Private engine endpoint |
| `.config/containers/systemd/dagger-engine.container` and `dagger-engine.volume` | Quadlet definitions; Podman owns image and named volume storage in this home |
| `.local/state/dagger-ci/last-success.json` | CI-owned installed-state evidence |

### Capacity and resize guidance

| Phase | Acceptance rule |
|---|---|
| Initial provisioning | Verify actual disk growth of at least 40 GiB against the pre-growth baseline (150 GiB to at least 190 GiB on this guest). Verify the extension reached the CI filesystem and at least 40 GiB are free there before installation. Free space alone cannot prove growth. |
| Planning | Resolve the CI home mount, filesystem, device and parent disk. Only suggest guest resize commands for a verified last partition on a single disk with supported Btrfs or ext4. Use the actual partition end and usable contiguous trailing space, accounting for sector units, other partitions and partition-table reservations. Target the resolved mount or device. |
| Reapply | Reuse verified provisioning facts only for the same backing storage. Measure actual CI usage, including images, volumes, runtime, caches and evidence. Charge existing bytes once against 25 GiB. Require usage within budget and free space for the unused budget **plus** the 8 GiB floor. Do not require another 40 GiB. |
| Pressure | Recheck admission before growth and verify usage and floor after apply. Unknown capacity or unsafe growth blocks further allocation. Report uncertain layouts without resize commands. Keep stop independent of all capacity checks. |

**Text Equivalent:** Verify initial growth and headroom once. A separate EFI
partition is occupied space. A previously enlarged disk with a smaller
partition or filesystem needs only the remaining owner step. For example,
with 16 GiB already used by CI, reapply needs at least 17 GiB free (9 GiB
remaining plus the 8 GiB floor). Budget the complete executor, not just the
engine. Set engine GC `maxUsedSpace` to 16 GiB, `reservedSpace` to 1 GiB and
`minFreeSpace` to 8 GiB. GC targets are not a hard allocation guarantee.

### Engine lifecycle

Install or verify CLI, frozen SDK using system Python and `uv`, then the
engine image, configuration and units. The rootless container uses
`--privileged`, a raised process limit and a five-minute stop timeout.
Quadlet applies `[Install] WantedBy=default.target` at generation. Reload
the user manager when definitions change; verify generation and the target
dependency. Never `enable` the generated service or require `is-enabled`
to report `enabled`. Start an inactive unit, restart only for effective
drift after work has drained, and leave a healthy current activation alone.
Verify the active image, policy, private endpoint and SDK-reported version
and default platform before success.

Stop the executor unit and positively verify inactivity and absence of
executor containers, running scopes, workload processes and live endpoint.
An unavailable probe, failed query or transitional state cannot prove stop.
The lingering manager, ordinary OS services and `/run/user/<uid>` may remain.
Reapply after stop must restore and verify service without reinstalling
current components.

### Last-success receipt

One private, versioned JSON record per installed executor. Only the CI
phase may atomically write it after successful verification (`0600` in a
`0700` directory). The owner receives the command result on stdout only.

| Required group | Meaning |
|---|---|
| Schema, successful outcome and UTC verification time | Last verified installation, distinct from a command attempt |
| Pins and verified components | CLI and binary digest, SDK project and lock identity, engine index and platform manifest, version, platform and GC policy |
| Provisioning evidence | Backing storage identity, original and expanded capacities and initial free space; retain the original proof across upgrades |

**Text Equivalent:** Only a verified apply establishes or replaces the
record. Report, outstanding root steps, refusal, stop and unchanged reapply
never rewrite it. No owner-side mirror or second timestamp. Inaccessible,
invalid or unsupported evidence is unknown and cannot authorize capacity
reuse. Re-establish facts before replacement. This receipt never qualifies
a CI check.

## Failure semantics

Report one typed reason on refusal. Outstanding owner actions use
`root_step_required` with their step, rather than a successful apply.

| Reason | Meaning |
|---|---|
| `unsupported_platform` | The machine is not the supported ARM64 workstation |
| `runtime_lockfile_unavailable` | A required SDK project or lock input is unreadable |
| `sdk_pin_mismatch` | The SDK project or lock disagrees with the reviewed pin |
| `ci_phase_timeout` | The CI-user phase did not finish within one hour |
| `sudo_credential_required` | No cached sudo credential; run `sudo -v` first |
| `ci_phase_failed` | The CI-user phase returned no trustworthy result |
| `wrong_user` | The CI-user phase ran under another account |
| `ci_home_missing` | The CI user's home directory does not exist |
| `payload_invalid` | The CI-user phase did not receive exactly its expected input |
| `user_manager_unavailable` | The CI user's runtime directory or manager is unavailable |
| `command_unavailable` | A required host command is missing or timed out |
| `command_failed` | A host command or required service-state check failed |
| `cli_download_failed` | The pinned CLI archive could not be downloaded |
| `cli_checksum_mismatch` | The downloaded archive is not the pinned release archive |
| `cli_binary_mismatch` | The verified archive does not hold the pinned binary |
| `cli_version_mismatch` | The installed CLI does not report 0.21.10 |
| `uv_unavailable` | No system `uv` is available to the CI user |
| `sdk_version_mismatch` | The SDK environment does not report `dagger-io` 0.21.10 |
| `engine_image_mismatch` | The selected or active image does not match the pinned image |
| `engine_socket_missing` | The engine did not create a usable socket in time |
| `engine_socket_exposed` | The endpoint, owner or enclosing directory fails the private socket check |
| `disk_headroom_lost` | Required budget or free-space guarantees cannot be established |
| `engine_version_mismatch` | The engine does not report 0.21.10 |
| `engine_platform_mismatch` | The engine's default platform is not `linux/arm64` |
| `executor_still_running` | Executor shutdown cannot be verified |
| `installer_failed` | An unexpected local error; report only its class in `detail` |

## Validation and maintenance

- Render into a clean isolated destination and exercise the installed command
  without checkout access. Verify target selection and both SDK inputs.
  Compile the rendered script under isolated Python and check every printed
  shell command with `bash -n`. Run publication and instruction checks on the
  complete staged set, affected distribution `pytest` and scoped `ty`.
- Exercise generated-unit semantics, not a fake enable operation. Cover
  stale or missing units, index versus platform digest, wrong image, wrong
  platform, missing or non-socket endpoint, failed probes and real no-op
  behavior including receipt bytes, downloads, service activation and writes.
- Cover report-only and unknown state, outstanding account/range and lingering
  steps, EFI and non-final partitions, wrong mounts, partial growth, budget
  boundaries, low-space stop and retained last-success evidence on failure.
- On the owner-confirmed workstation verify real dedicated-user apply,
  no-op reapply, stop and restart. Retain private evidence across reboots.
  A disposable container or generated unit alone cannot close deployment.
- When a pin changes, update the installer inventory and pin table together,
  then repeat the real apply evidence.

Keep the existing affected selection in the locked test environment:

```sh
python -m pytest tests/test_ci_executor_bootstrap.py \
  tests/test_portable_distribution.py tests/test_dbsctr_lifecycle.py \
  tests/test_linux_workstation.py tests/test_omarchy_try_distribution.py \
  tests/test_rhel_target.py tests/test_remote_user_environment.py \
  tests/test_headless_codex.py -q
```

The registered plan requires all development gates, Review/Integrate, Deploy,
Operate and Maintain/Retire. Release is not applicable: chezmoi delivers the
installer without a standalone release artifact. The Cycle Record owns gate
results and any exceptions.

## Visual Evidence

| Concern | Decision | Review question | Canonical source | Owner/change trigger |
|---|---|---|---|---|
| Boundary | required: responsibility table below | What may the installer change, and what stays with the owner? | Contracts | Distribution maintainers; a new root step or component |
| Interaction | required: sequence below | In which order do root steps, apply and verification happen? | Root steps and installer behavior | Distribution maintainers; ordering changes |
| State | required: result table below | Which installer results exist and which are terminal? | Installer behavior | Distribution maintainers; a new result |
| Data/trust | required: responsibility table below | Where does each asset live and who can reach it? | Isolation and storage | Distribution maintainers; a trust change |
| Schema | required: last-success table above | What can prove prior provisioning? | Last-success receipt | Distribution maintainers; evidence format changes |
| Dependency/deployment | required: deployment view below | What must exist on the host before the engine can start? | Pinned components | Distribution maintainers; a component or substrate change |
| Quantitative | required: capacity table and worked example above | Which headroom applies now? | INT-016 and capacity rules | Distribution maintainers; budget changes |

| Question | Owner | Installer | CI user |
|---|---|---|---|
| Runs root steps | yes | never | never |
| Holds forge or merge credentials for bootstrap | no | never | never |
| Supplies the reviewed managed inputs | via chezmoi | passes only script and frozen inputs | receives them without owner-home access |
| Owns engine, cache, receipts | - | - | yes |

**Text Equivalent:** The owner prepares the host and invokes the managed
script. The CI user alone owns executor state. No forge credentials cross
this boundary.

| Result | Meaning | Terminal |
|---|---|---|
| `reported` | Report-only run; nothing changed | yes |
| `root_step_required` | An owner root step is outstanding | yes, until the owner acts |
| `applied` | Every component verified and the engine started | yes |
| `already_current` | Second run with no drift | yes |
| `refused` | A pin, range, headroom or version check failed | yes; rerun after the cause is fixed |
| `stopped` | Executor quiescent; lingering and OS runtime state permitted | yes |

**Text Equivalent:** Report is read-only. Missing prerequisites or failed
verification stop progress. A verified apply establishes a working executor,
an unchanged reapply is a no-op, and a verified stop permits later restart.

```mermaid
sequenceDiagram
    accTitle: CI executor bootstrap order
    accDescr: The owner prepares the host. The CI user verifies capacity and pins, starts the generated unit and saves successful evidence. Reapply is a no-op. Stop verifies quiescence and reapply restores service.
    participant O as Owner
    participant I as Installer
    participant C as CI user
    O->>I: Report
    I-->>O: Root steps, headroom, drift
    O->>O: Create user, enable lingering, grow disk
    O->>I: Apply
    I->>C: Check initial capacity and install pinned inputs
    C->>C: Verify generated unit, engine, endpoint and budget
    C->>C: Preserve last successful apply
    C-->>I: Verified components
    I-->>O: Applied
    O->>I: Apply again
    I->>C: Check existing usage and activation
    I-->>O: Already current
    O->>I: Stop
    I->>C: Stop and verify executor quiescence
    I-->>O: Stopped
    O->>I: Reapply to restart and verify
```

**Text Equivalent:** The owner reports, prepares the host and applies.
The CI phase verifies capacity, components and activation before recording
success. Reapply checks the remaining budget and changes nothing if current.
Stop verifies quiescence; another apply restores and verifies service.

```mermaid
flowchart LR
    accTitle: CI executor deployment view
    accDescr: The CI user's private home holds the verified SDK, engine, socket, cache and last-success record. The host provides Podman, systemd, subordinate ranges, lingering, Python, uv and disk capacity.
    DEP[Host: rootless Podman, systemd, ranges, lingering, Python, uv, capacity] --> HOME[CI user home]
    INS[Managed installer and SDK inputs] -->|CI phase writes only here| HOME
    HOME --> SDK[SDK environment]
    HOME --> SOCK[Private Unix socket]
    HOME --> ENG[Engine 0.21.10]
    HOME --> CACHE[Budgeted cache]
    HOME --> REC[Last-success receipt]
```

**Text Equivalent:** The CI home holds the SDK, private socket, engine,
budgeted cache and last-success record. The host provides rootless Podman,
systemd, subordinate ranges, lingering, system Python, uv and disk capacity.

Canonical sources: this contract, the installer script, and the installer
inventory. Owner: the distribution maintainers. Change trigger: a root step, a
pinned component, the substrate, or the isolation rules.
