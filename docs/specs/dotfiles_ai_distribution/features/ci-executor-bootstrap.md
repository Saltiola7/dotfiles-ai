# CI Executor Bootstrap

## Authority and behavior

`dagger-ci-cutover` INT-002, INT-015, INT-016 and INT-026, slice
`ci-executor-bootstrap`. Risk is elevated: the slice creates an operating-system
user, runs a privileged container engine, and owns the boundary that keeps CI
credentials away from the developer account. Delivery intent is a draft pull
request; applying the result on the workstation is an owner step after the
affected gates pass. The existing advisory validator is unchanged.

Terms:

- **CI user**: a dedicated local operating-system user that owns the executor.
- **Executor**: the CI user's Dagger engine, cache, receipts and service units.
- **Root steps**: the three actions that need administrator rights.

**Managed installer.** One installer script under `dot_local/bin/`, rendered
executable for the owner.

- Given the owner runs it without a flag, when it starts, then it only reports:
  outstanding root steps, disk headroom, the Podman version, pin drift, and the
  planned changes. It changes nothing.
- Given `--apply`, when a root step is outstanding, then it prints the exact
  root commands and stops without performing them. It never escalates by itself.
- Given every root step is done and `--apply`, when it runs, then as the CI user
  it installs or verifies each pinned component, starts the engine, and prints
  one typed result per component.
- Given a successful apply, when it runs again and nothing drifted, then it
  changes nothing and reports `already_current` for every component.
- Given `--stop`, when it runs, then the executor's units stop and no process of
  the CI user remains.

**Root steps, performed by the owner:**

1. Create the CI user with subordinate user and group ID ranges, so rootless
   Podman can create user namespaces.
2. Enable lingering for the CI user, so its units run without a login.
3. Grow the guest disk by at least 40 GiB (INT-016).

**Pinned components.**

| Component | Pin | Where it lives |
|---|---|---|
| Dagger CLI | 0.21.10, release archive checked by SHA-256 | The CI user's private binary directory |
| Dagger SDK | `dagger-io` 0.21.10 from the committed runtime lockfile | The CI user's isolated environment |
| Engine | Dagger engine 0.21.10 image, by digest | Rootless Podman under the CI user |

**Isolation and storage.**

- Everything the executor owns lives under the CI user's home directory:
  binaries, the SDK environment, engine state, cache and receipts.
- The engine listens on a private Unix socket owned by the CI user. No host
  directory outside the CI user's home is mounted into it.
- The engine cache has a configured cap, so its garbage collection cannot push
  the disk under the reserved floor.
- No credential or file of the owner's account is copied to the CI user, and
  the installer itself holds no credential.
- The Dagger binary already on the owner's own path is not replaced.

**Fail closed.** A pin mismatch, missing subordinate ID ranges, insufficient
disk headroom, or an engine that reports another version or platform stops the
apply before the next component, with a typed reason. Components already
verified stay in place; nothing is half-installed.

**Not in this slice.** The Dagger module and its toolchain image, the publisher,
any forge credential, any workflow file, and any protection setting.

## Contracts

- Pins are recorded in the canonical installer inventory
  ([`docs/UPDATES.md`](../../../UPDATES.md)). A pin changes only through the
  requalification the continuous validation Profile requires (INT-019).
- Network use is limited to the upstream release and registry downloads of a
  pinned component during `--apply`. Nothing is downloaded at report time.
- Post-conditions of a successful apply: the CLI and the engine report 0.21.10,
  the engine's default platform is `linux/arm64`, the socket is reachable only
  by the CI user, and the disk headroom holds.
- Ownership and operations: the CI user owns the units and their journal; the
  owner stops the executor with `--stop`. Capacity is bounded by the cache cap.
- Retirement: stop the executor, then the owner removes the CI user. No other
  host state exists.

## Validation and maintenance

- Unit tests drive the installer's report and plan logic with fake commands, so
  the suite never mutates a host. They cover: report-only mode, the refusal on
  an outstanding root step, a pin mismatch, insufficient headroom, the
  idempotent second apply, and stop.
- The rendered script passes the context's shell syntax authority.
- The owner runs one real apply on the workstation and records the
  post-conditions privately: a second apply is a no-op and `--stop` leaves no
  process and nothing outside the CI user's home.
- When a pin changes, update the installer inventory and this table together,
  then repeat the real apply evidence.

## Visual Evidence

| Concern | Decision | Review question | Canonical source | Owner/change trigger |
|---|---|---|---|---|
| Boundary | required: responsibility table below | What may the installer change, and what stays with the owner? | Contracts | Distribution maintainers; a new root step or component |
| Interaction | required: sequence below | In which order do root steps, apply and verification happen? | Root steps and installer behavior | Distribution maintainers; ordering changes |
| State | required: result table below | Which installer results exist and which are terminal? | Installer behavior | Distribution maintainers; a new result |
| Data/trust | required: responsibility table below | Where does each asset live and who can reach it? | Isolation and storage | Distribution maintainers; a trust change |
| Schema | not_applicable: no persistent record is introduced beyond unit state | - | - | - |
| Dependency/deployment | required: deployment view below | What must exist on the host before the engine can start? | Pinned components | Distribution maintainers; a component or substrate change |
| Quantitative | not_applicable: no measured comparison supports a decision | - | - | - |

| Question | Owner | Installer | CI user |
|---|---|---|---|
| Runs root steps | yes | never | never |
| Holds forge or merge credentials | own only | never | only the CI identity's |
| Can read the developer account | yes | no | no |
| May change the host outside the CI user's home | yes, root steps only | no | no |
| Owns engine, cache, receipts | - | - | yes |

| Result | Meaning | Terminal |
|---|---|---|
| `reported` | Report-only run; nothing changed | yes |
| `root_step_required` | An owner root step is outstanding | yes, until the owner acts |
| `applied` | Every component verified and the engine started | yes |
| `already_current` | Second run with no drift | yes |
| `refused` | A pin, range, headroom or version check failed | yes; rerun after the cause is fixed |
| `stopped` | Units stopped and no process remains | yes |

```mermaid
sequenceDiagram
    accTitle: CI executor bootstrap order
    accDescr: The owner reports first, performs the three root steps, then applies as the CI user; the installer verifies each pin, starts the engine, checks its version and platform, and a second apply changes nothing.
    participant O as Owner
    participant I as Installer
    participant C as CI user
    O->>I: Report
    I-->>O: Root steps, headroom, drift
    O->>O: Create user, enable lingering, grow disk
    O->>I: Apply
    I->>C: Install CLI and SDK, verify pins
    I->>C: Start engine, cap cache
    I-->>O: Applied, version and platform verified
    O->>I: Apply again
    I-->>O: Already current
```

**Text Equivalent:** The owner reports first, then performs the three root
steps, then applies. The installer acts as the CI user: it installs the CLI and
SDK, verifies every pin, starts the engine with a capped cache, and checks the
engine's version and platform. A second apply changes nothing.

```mermaid
flowchart LR
    accTitle: CI executor deployment view
    accDescr: The installer writes only inside the CI user's home, which holds the SDK environment, the socket, the engine and the capped cache, and depends on rootless Podman, subordinate ID ranges, lingering and disk headroom on the host.
    DEP[Host: rootless Podman, subordinate ID ranges, lingering, 40 GiB headroom] --> HOME[CI user home]
    INS[Installer] -->|writes only here| HOME
    HOME --> SDK[SDK environment]
    HOME --> SOCK[Private Unix socket]
    HOME --> ENG[Engine 0.21.10]
    HOME --> CACHE[Capped cache]
```

**Text Equivalent:** The installer writes only inside the CI user's home, which
holds the SDK environment, the private socket, the engine and the capped cache.
The host must provide rootless Podman, subordinate ID ranges, lingering for the
CI user, and at least 40 GiB of added disk.

Canonical sources: this contract, the installer script, and the installer
inventory. Owner: the distribution maintainers. Change trigger: a root step, a
pinned component, the substrate, or the isolation rules.
