# Dagger-only CI cutover

Status: Discovery materialized 2026-12-09. Slice `ci-executor-bootstrap` is
ready for its first Build cycle; the other five slices stay in Discovery until
their dependencies are delivered and their context contracts are complete.
Nothing here is implemented, provisioned, activated or measured. This document
does not publish live lifecycle gate state.

## Mandate

Dagger owns the complete CI test execution and the check definitions for this
repository. The workstation VM is the primary executor: native ARM64 Linux,
Podman, and a UBI 10 image pinned by digest. No job depends on macOS. GitHub
Actions keeps only the roles named in INT-003. Validation is local-first with
reuse: checks run when a commit is made, their receipts are stored, and the
results are published to the forge (INT-004, INT-005).

No required check is removed until coverage parity, exact-head and current-base
evidence, and the protected cutover with rollback have been proved and
separately authorized (INT-017, INT-024). Issue #453 is the receipt-reuse
dependency. The Initiative is personal to this repository; the team-repository
topology is a later adoption of the same contracts (INT-018, INT-023).

## Why now

GitHub-hosted x86 runners run the full suite on every pull request, so a pull
request waits for work that a commit on the workstation could already have done.
The Dagger lane exists and is tested, but two contracts keep it advisory and
default-off: the continuous validation README and the Integration Coordinator
amendment. The Lima engine that provisioned it retired with the macOS
workstation, and no Linux bootstrap replaced it.

## Context map

The operator approved this map on 2026-12-09.

| Existing home | Repository | Responsibility in this Initiative |
|---|---|---|
| `dotfiles_ai_distribution` | coordinator repository | Managed bootstrap of the CI executor on the workstation: CI operating-system user, Podman, engine, cache cap, pinned CLI and SDK |
| `continuous_validation` | coordinator repository | The Dagger module and its check definitions, the runner, receipts, the publisher, engine provisioning rules |
| `dbsctr_v3_lifecycle` | coordinator repository | Workflow files for the bridge and exceptions, the required-context cutover, the integration coordinator's acceptance of published statuses, the lifecycle half of issue #453 |

Related Initiatives, deliberately not duplicated:

- [linux-ci-cutover](../linux-ci-cutover/README.md) moved the suite to hosted
  Linux runners; its hosted-runner requirement is superseded here at the
  cutover slice.
- [continuous-validation-shadow](../continuous-validation-shadow/README.md)
  owns the existing Dagger executor; this Initiative is its follow-on.
- [shift-left-validation](../shift-left-validation/README.md) owns affected
  selection; this Initiative consumes it and does not redefine it.
- The [Integration Coordinator amendment](../dbsctr-delivery-lifecycle/INTEGRATION-COORDINATOR.md)
  is amended here for status consumption.

## Statements

| ID | Kind | Summary |
|---|---|---|
| INT-001 | requirement | Dagger owns complete CI test execution and the check definitions, as a Dagger module in this repository using native checks. No second implementation of the suite remains. |
| INT-002 | decision | The primary executor is the workstation VM: native ARM64 Linux, Podman, and UBI 10 pinned by digest through the Dagger lockfile. |
| INT-003 | decision | GitHub Actions keeps four roles only: a trigger or report bridge where needed, the Semgrep and CodeQL analyzers, hosted execution of the non-blocking x86 nightly and of the fork fallback, and the existing workflows running as a non-blocking reference until the owner retires them. |
| INT-004 | decision | Validation is local-first. Checks run when a commit is made on the executor, receipts are stored bound to that commit, and results are published as statuses on the exact commit. The executor polls the forge for pull requests not opened from it. |
| INT-005 | requirement | Validation reuse is a prerequisite (issue #453). A receipt binds the exact head, the tested tree and base, the check manifest, the executor identity and platform, and the tool and image pins. Stale, missing, changed, untrusted or unsupported evidence never counts as success. |
| INT-006 | decision | Pull requests are gated by a selective affected suite. The full suite runs nightly. A red nightly blocks merges, and a pull request needs a passing nightly on its current base to merge. |
| INT-007 | decision | The x86 lane runs nightly and non-blocking as the same module on a GitHub-hosted x86 runner. |
| INT-008 | decision | Full parity: every hosted test still runs in Dagger, with privileged execution where a test needs it. On the workstation only the owner's own pull requests run privileged; fork or other-actor pull requests use the hosted fallback. |
| INT-009 | risk acceptance | The owner deferred the privilege-hardening plan. The plan must exist before the cutover slice launches; expiry is that launch. |
| INT-010 | decision | The integration coordinator runs with the CI executor under its own operating-system identity, inside the same isolation boundary. Its merge credential exists only inside that boundary. It accepts statuses from the registered CI identity. |
| INT-011 | decision | One rule per forge: a status counts only if the registered CI identity created it on the exact commit. GitHub uses a GitHub App where the repository owner permits it, otherwise a credential the repository admin issues. Forgejo uses a dedicated machine account with a scoped token. |
| INT-012 | decision | The publisher is hand-written standard-library Python, timer-driven, running under the CI identity. No workflow orchestrator is introduced. |
| INT-013 | requirement | An in-progress run is never interrupted to make room for a new one. |
| INT-014 | decision | The existing hosted CI keeps running as a non-blocking reference and fallback until the owner retires it. A performance comparison against it is recorded before retirement. |
| INT-015 | decision | Provisioning is authorized for end-to-end delivery (owner, 2026-12-09). Each external or irreversible action is confirmed with the owner when it happens. |
| INT-016 | decision | The guest disk grows by at least 40 GiB. The executor reserves about 25 GiB and the engine cache is capped so it cannot push the disk under its floor. |
| INT-017 | decision | This Initiative supersedes, at the cutover slice, "GitHub Actions is authoritative; Dagger is an advisory default-off shadow" for test execution and the hosted-runner requirement of `linux-ci-cutover` INT-001. |
| INT-018 | non-goal | Pull request #458, the confinement observer fixture, the PR-Agent review, the team-repository topology, macOS, and removing a required check before parity. |
| INT-019 | constraint | Dagger native checks exist in the pinned 0.21.10 (`dagger check` since v0.19.7). The pin changes only through the requalification the continuous validation Profile requires. |
| INT-020 | risk | Nested-capability parity gaps: bubblewrap user namespaces, a systemd boot, or sockets may fail in Dagger even with privileges. Mitigation: a capability census and privileged execution in the foundation slice, and an explicit exception list before the cutover. |
| INT-021 | risk | A status-writing credential lives on the executor. Mitigation: a dedicated CI identity with the narrowest scope, a separate operating-system identity, and the fact that only identities with write access can create statuses. |
| INT-022 | risk | Development and CI contend for the same VM. Mitigation: an admission budget with interactive work first, and INT-013. |
| INT-023 | constraint | A team repository's CI identity needs its repository administrator. Deferred to that repository's adoption. |
| INT-024 | dependency | The owner confirms the current required contexts in repository settings before the cutover slice. The assumed set is the five Linux contexts recorded by `linux-ci-cutover`. |
| INT-025 | requirement | The shard runner takes its identity from the validated snapshot, not from a Git checkout inside the container. |
| INT-026 | decision | A dedicated CI operating-system user owns the engine, receipts and credentials. Rootless Podman is the default substrate; rootful Podman is the fallback if privileged parity fails. |

## Delivery slices and dependencies

| Slice | Context | State | Requirements | Depends on | Outcome |
|---|---|---|---|---|---|
| `ci-executor-bootstrap` | `dotfiles_ai_distribution` | ready | INT-002, INT-015, INT-016, INT-026 | none | A managed, repeatable bootstrap of the executor on the workstation |
| `dagger-ci-foundation` | `continuous_validation` | discovering | INT-001, INT-008, INT-019, INT-020, INT-022, INT-025 | `ci-executor-bootstrap` | The Dagger module, the toolchain image, and one partition end to end |
| `dagger-ci-parity` | `continuous_validation` | discovering | INT-004, INT-006, INT-007, INT-013, INT-014, INT-022 | `dagger-ci-foundation` | Every hosted check in the module, nightly and affected cadence, timings compared |
| `dagger-ci-publication` | `continuous_validation` | discovering | INT-005, INT-011, INT-012, INT-021 | `dagger-ci-parity` | Receipt binding, the registered CI identity, and the publisher |
| `dagger-ci-status-consumption` | `dbsctr_v3_lifecycle` | discovering | INT-005, INT-010, INT-011 | `dagger-ci-publication` | The coordinator accepts published statuses; the lifecycle half of issue #453 |
| `dagger-ci-cutover` | `dbsctr_v3_lifecycle` | discovering | INT-003, INT-009, INT-014, INT-017, INT-024 | `dagger-ci-status-consumption` | Required contexts replaced once; rollback rehearsed |

Delegation handoff:

- Runs now: `ci-executor-bootstrap`, one Build cycle, one writer.
- Waits: every other slice, each on the slice before it. `dagger-ci-publication`
  and `dagger-ci-status-consumption` also wait for the Discovery of issue #453.
  `dagger-ci-cutover` also waits for the INT-009 hardening plan and the owner's
  protection edit.
- The work stays with one primary: the slices share one manifest and one
  continuous validation contract, and their dependencies serialize them.
  Read-only helpers may do the capability census (INT-020).

## Fallback and rollback

- Stale, missing or unsupported evidence leaves a required status unsatisfied,
  so merges block until the evidence is replaced or the owner re-enables the
  hosted contexts.
- Fork and other-actor pull requests never run privileged on the workstation;
  a hosted runner executes the same module for them.
- If the executor is unreachable, statuses stay pending and merges block.
- Rollback is one owner protection edit that restores the hosted contexts as
  required. No source revert is needed. It is rehearsed once before the
  existing CI is retired.

## Validation strategy

1. `ci-executor-bootstrap`: on the workstation, the pinned CLI and engine
   report 0.21.10 on `linux/arm64`, the pinned image is present by digest, the
   cache cap holds, a second run changes nothing, and stopping the engine
   leaves nothing outside the CI user's home.
2. `dagger-ci-foundation`: one partition passes, fails on a deliberate defect,
   is cancelled with clean teardown, and repeats from cache; the capability
   census is recorded.
3. `dagger-ci-parity`: the Dagger lane and the hosted lane collect the same
   checks with the same results on the exact head; queue, engine start and
   cold and warm times are recorded separately.
4. `dagger-ci-publication` and `dagger-ci-status-consumption`: a receipt is
   reused only when its validated inputs are unchanged across a base move;
   every stale, changed, missing or unsupported case is refused.
5. `dagger-ci-cutover`: a protected merge on the current base with the Dagger
   contexts required, the rollback edit rehearsed, and the performance
   comparison recorded.

## Engineering Profile overrides

Risk is elevated for the first five slices: CI that gates every merge, a
privileged engine, and a credential boundary. Risk is critical for
`dagger-ci-cutover`: it changes protected-branch requirements. Delivery intent
is a draft pull request per slice; deployment steps on the workstation and the
protection edit are owner actions after the affected gates pass.

## Facts, assumptions and open items

Facts verified in Discovery:

- `dagger check` arrived in v0.19.7; the pinned version is 0.21.10.
- Dagger 0.21 has a lockfile for image tags, Git refs and downloads, and since
  v0.21.5 the engine prunes its cache under disk pressure.
- The Dagger SDK can execute a step with root capabilities, equivalent to
  `--privileged`; the engine itself must run privileged.
- The hosted toolchain also carries Node, Bun, chezmoi, Worktrunk, OpenCode,
  bubblewrap and libseccomp; the workflow pins chezmoi for x86_64 only.
- The Forgejo half of local status publication exists as modules; its feature
  document still marks automatic integration blocked.

Assumptions:

- The current required contexts are the five Linux contexts (INT-024).
- Rootless Podman runs the pinned engine with privileged steps (INT-026).

Open items by slice: the toolchain image contents and the census
(`dagger-ci-foundation`); cadence and admission numbers (`dagger-ci-parity`);
the receipt schema and the CI identity (`dagger-ci-publication`); the status
binding in the coordinator (`dagger-ci-status-consumption`); the context names
and the comparison record (`dagger-ci-cutover`). The continuous validation
Profile still describes the retired Lima topology; `dagger-ci-foundation`
updates it.

## Visual Evidence

| Concern | Decision | Review question | Canonical source | Owner/change trigger |
|---|---|---|---|---|
| Boundary | required: context table and flowchart below | Who owns bootstrap, checks, publication and merge authority? | Context map | Initiative coordinator; ownership changes |
| Interaction | required: sequence below | How does a commit become a merge without a second run? | INT-004, INT-005 | Initiative coordinator; flow changes |
| State | not_applicable: the slice table and each context contract carry states | - | - | - |
| Data/trust | required: flowchart below | Where does each credential live, and what code can reach it? | INT-010, INT-011, INT-021 | Initiative coordinator; trust changes |
| Schema | not_applicable: the receipt schema is deferred to `dagger-ci-publication` | - | - | - |
| Dependency/deployment | required: slice table above | Which slice may start before which? | Slice table | Initiative coordinator; dependency changes |
| Quantitative | not_applicable: no measured comparison supports a decision yet | - | - | Add with the parity comparison |

```mermaid
flowchart LR
    accTitle: Dagger-only CI authority and trust boundaries
    accDescr: The workstation VM hosts the CI user with the Dagger engine, receipts and publisher behind one isolation boundary, publishes statuses through the registered CI identity, and GitHub keeps analyzers, the coordinator merge credential option, nightly x86 and fork fallback while hosted contexts stay a non-blocking reference.
    DEV[Developer commits on the VM] --> CI[CI user: Dagger engine, runner, receipts]
    PR[Pull request on the forge] -->|polled| CI
    CI -->|registered CI identity| ST[Status on the exact commit]
    ST --> PROT[Branch protection]
    COORD[Integration coordinator, same boundary as CI] -->|merge authority| PROT
    FORK[Fork pull request] --> HOST[Hosted runner: same module, x86 nightly]
    HOST --> ST
    AN[Semgrep and CodeQL] --> PROT
    REF[Existing hosted CI, non-blocking reference] --> REFOUT[Performance comparison]
    PROT --> MERGE[Merge]
```

**Text Equivalent:** The workstation VM holds the CI user, the Dagger engine,
the runner, receipts and the publisher inside one isolation boundary. The CI
identity publishes statuses on the exact commit. The integration coordinator
runs inside the same boundary and holds the merge credential. GitHub hosts the
analyzers, the nightly x86 lane and the fork fallback, which run the same
module. The existing hosted CI keeps running as a non-blocking reference until
retired.

```mermaid
sequenceDiagram
    accTitle: Local-first validation with receipt reuse
    accDescr: A commit runs its affected checks immediately and stores receipts; when a pull request needs them the publisher posts statuses for valid receipts, reruns only what is stale or missing, and the coordinator merges on those statuses.
    participant D as Developer
    participant R as Runner on the VM
    participant S as Receipt store
    participant P as Publisher
    participant F as Forge
    participant C as Coordinator
    D->>R: Commit
    R->>S: Affected checks run, receipts stored
    F-->>P: Pull request polled
    P->>S: Valid receipts reused
    R->>S: Stale or missing checks rerun
    P->>F: Statuses on the exact commit
    C->>F: Observes required statuses
    C->>F: Merge when fresh nightly and selective suite pass
```

**Text Equivalent:** A commit runs its affected checks at once and stores
receipts. When a pull request needs them, valid receipts are reused, stale or
missing checks are rerun, and the publisher posts statuses on the exact commit.
The coordinator merges when the selective suite and a fresh nightly on the
current base have passed.

Canonical sources: this document, its manifest, and the three context contracts
linked in the context map. Owner: the Initiative coordinator. Change trigger:
any change to a statement, slice, dependency, trust boundary or cadence.
