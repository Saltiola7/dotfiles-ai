# Dagger-only CI cutover

Discovery revision 2026-12-12, reviewed against `main` at `55864921`.
Only [ci-executor-bootstrap](../../specs/dotfiles_ai_distribution/features/ci-executor-bootstrap.md)
is ready for Build. A source implementation and disposable engine probe exist;
the managed executor still needs qualification. The registered cycle needs
explicit amendment approval to adopt this revision. The other five slices
remain in Discovery until their dependencies are delivered and their own
contracts incorporate these decisions.

## Mandate

Dagger owns the complete CI test execution and the check definitions for this
repository. The workstation VM is the primary executor: native ARM64 Linux,
Podman, and a UBI 10 image pinned by digest. No job depends on macOS. GitHub
Actions keeps only the roles named in INT-003. Validation is local-first with
reuse: checks run when a commit is made, their receipts are stored, and the
results are published to the forge (INT-004, INT-005).

Pilot Dagger as advisory. Keep today's required checks through parity,
qualification of issue #453 and owner review of cutover and rollback settings.
Only the owner changes protection (INT-017, INT-024). This Initiative covers
Dotfiles AI; keep repository-specific selection, actors and producer bindings
in configuration for later adoption elsewhere (INT-018, INT-023).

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
| `continuous_validation` | coordinator repository | Dagger module and check definitions, repository selection, runner, receipts, telemetry, publisher and engine provisioning rules |
| `dbsctr_v3_lifecycle` | coordinator repository | Bridge and exception workflows, required contexts, verification of Dagger evidence with the producer owner, and the existing integration coordinator's protected queue and merge authority |

Related Initiatives, deliberately not duplicated:

- [linux-ci-cutover](../linux-ci-cutover/README.md) moved the suite to hosted
  Linux runners; its hosted-runner requirement is superseded here at the
  cutover slice.
- [continuous-validation-shadow](../continuous-validation-shadow/README.md)
  owns the existing Dagger executor; this Initiative is its follow-on.
- [shift-left-validation](../shift-left-validation/README.md) owns the selection
  protocol. Extend the repository's existing ownership map through that protocol.
- The [Integration Coordinator amendment](../dbsctr-delivery-lifecycle/INTEGRATION-COORDINATOR.md)
  is amended here for status consumption.

## Statements

| ID | Kind | Summary |
|---|---|---|
| INT-001 | requirement | One repository-native Dagger module owns CI test execution and check definitions. The existing suite remains only as specified in INT-014. |
| INT-002 | decision | The primary executor is the workstation VM: native ARM64 Linux, Podman, and UBI 10 pinned by digest through the Dagger lockfile. |
| INT-003 | decision | After cutover, Actions hosts trigger/report bridges, Semgrep and CodeQL, Dagger x86 nightly and fallback execution, and the advisory reference workflows. |
| INT-004 | decision | Admit affected checks immediately on local commit. Poll for PRs, reuse valid results, execute outstanding obligations and publish on the exact candidate. |
| INT-005 | requirement | Issue #453: prove unchanged per-check inputs, including relevant base, dependencies, definitions, platform and pins. Recompute the complete decision for each candidate. |
| INT-006 | decision | Require the affected suite and a green full suite on the exact current base. Run nightly and share one on-demand full run for waiting PRs on an unqualified base. A red nightly blocks merging. |
| INT-007 | decision | The x86 lane runs nightly and non-blocking as the same module on a GitHub-hosted x86 runner. |
| INT-008 | decision | Full parity: every hosted test still runs in Dagger, with privileged execution where a test needs it. On the workstation only the owner's own pull requests run privileged; fork or other-actor pull requests use the hosted fallback. |
| INT-009 | risk acceptance | The owner deferred the privilege-hardening plan. The plan must exist before the cutover slice launches; expiry is that launch. |
| INT-010 | decision | The existing integration coordinator keeps one protected queue, ledger and writer, including during relocation. It holds the merge credential under its own OS identity inside the executor's isolation boundary. |
| INT-011 | decision | One rule per forge: a status counts only if the registered CI identity created it on the exact commit. GitHub uses a GitHub App where the repository owner permits it, otherwise a credential the repository admin issues. Forgejo uses a dedicated machine account with a scoped token. |
| INT-012 | decision | The publisher is hand-written standard-library Python, timer-driven, running under the CI identity. No workflow orchestrator is introduced. |
| INT-013 | requirement | Coalesce equivalent requests under one execution owner. New work never interrupts an in-progress run. Settle uncertainty before retrying. |
| INT-014 | decision | Hosted requirements govern the pilot. After cutover keep them running as a non-blocking comparison and rollback path until measured comparison and explicit owner retirement. |
| INT-015 | decision | Provisioning is authorized for end-to-end delivery (owner, 2026-12-09). Each external or irreversible action is confirmed with the owner when it happens. |
| INT-016 | decision | Prove at least 40 GiB growth and initial free space once. Account for existing use within a 25 GiB CI budget, protect an 8 GiB free-space floor and allow stop under pressure. |
| INT-017 | decision | This Initiative supersedes, at the cutover slice, "GitHub Actions is authoritative; Dagger is an advisory default-off shadow" for test execution and the hosted-runner requirement of `linux-ci-cutover` INT-001. |
| INT-018 | non-goal | Pull request #458, the confinement observer fixture, the PR-Agent review, the team-repository topology, macOS, and removing a required check before parity. |
| INT-019 | constraint | Dagger native checks exist in the pinned 0.21.10 (`dagger check` since v0.19.7). The pin changes only through the requalification the continuous validation Profile requires. |
| INT-020 | risk | Nested-capability parity gaps: bubblewrap user namespaces, a systemd boot, or sockets may fail in Dagger even with privileges. Mitigation: a capability census and privileged execution in the foundation slice, and an explicit exception list before the cutover. |
| INT-021 | risk | A status-writing credential lives on the executor. Mitigation: a dedicated CI identity with the narrowest scope, a separate operating-system identity, and the fact that only identities with write access can create statuses. |
| INT-022 | risk | Development and CI contend for the same VM. Mitigation: an admission budget with interactive work first, and INT-013. |
| INT-023 | constraint | A team repository's CI identity needs its repository administrator. Deferred to that repository's adoption. |
| INT-024 | constraint | The owner reconfirms live requirements, producer bindings and native protections before the cutover slice. |
| INT-025 | requirement | Supply validated snapshot identity and tracked inventory to shards and publication checks; reconcile partition, collection, execution and attempt coverage. |
| INT-026 | decision | A dedicated CI user owns the engine and receipts. Isolate the publisher credential from test code. Rootful fallback requires a demonstrated rootless parity gap and separate approval. |
| INT-027 | requirement | Qualify managed SDK delivery, generated Quadlets, pinned engine, private socket, CI-only last-success evidence, no-op reapply, verified stop and restart with lingering. |
| INT-028 | decision | Expand proven affected coverage in the existing map. Use broad validation for uncertain coverage or selection misses. |
| INT-029 | requirement | Measure progress toward publication-only PRs with private per-check telemetry and sanitized aggregates. |
| INT-030 | requirement | Qualify the exact candidate on its actual predecessor with current claim or ticket, check plan, producer and attempt evidence. |
| INT-031 | decision | Use hosted Dagger for forks, other actors and owner PRs without usable local execution. Require settled ownership and trusted publication. |
| INT-032 | requirement | Preserve or explicitly supersede every hosted trigger, coverage obligation and authority in the workflow inventory. |

## Delivery slices and dependencies

| Slice | Context | State | Requirements | Depends on | Outcome |
|---|---|---|---|---|---|
| `ci-executor-bootstrap` | `dotfiles_ai_distribution` | ready | INT-002, INT-015, INT-016, INT-026, INT-027 | none | Repeatable managed installation and recovery |
| `dagger-ci-foundation` | `continuous_validation` | discovering | INT-001, INT-008, INT-019, INT-020, INT-022, INT-025, INT-032 | `ci-executor-bootstrap` | Inventory, module, toolchain and one partition end to end |
| `dagger-ci-parity` | `continuous_validation` | discovering | INT-004, INT-006, INT-007, INT-013, INT-014, INT-022, INT-028, INT-029, INT-031, INT-032 | `dagger-ci-foundation` | All checks, selection, cadence, fallback and measured comparison |
| `dagger-ci-publication` | `continuous_validation` | discovering | INT-005, INT-011, INT-012, INT-013, INT-021, INT-029, INT-030, INT-031 | `dagger-ci-parity` | Qualified receipts, CI identity and publisher |
| `dagger-ci-status-consumption` | `dbsctr_v3_lifecycle` | discovering | INT-005, INT-006, INT-010, INT-011, INT-030, INT-031 | `dagger-ci-publication` | Coordinator verification and the lifecycle half of #453 |
| `dagger-ci-cutover` | `dbsctr_v3_lifecycle` | discovering | INT-003, INT-009, INT-014, INT-017, INT-024, INT-031, INT-032 | `dagger-ci-status-consumption` | Owner protection transition and rollback rehearsal |

Delegation handoff:

- First: amend the existing `ci-executor-bootstrap` cycle after exact consent.
  Its selected documents are this README, the manifest and the distribution
  feature, with the existing distribution Profile. Keep downstream drafts
  separate and reconcile each against the delivered predecessor before launch.
- Waits: every other slice, each on the slice before it. `dagger-ci-publication`
  and `dagger-ci-status-consumption` must agree on the #453 receipt and
  verification contracts. `dagger-ci-cutover` requires the INT-009 hardening
  plan and INT-024 owner review before launch. The protection edit follows
  validation within that slice.
- The work stays with one primary: the slices share one manifest and one
  continuous validation contract, and their dependencies serialize them.
  Serialize edits to coordinator code, tests and contracts with the protected
  CI owner. Swarm projects verified status, scope, age and blockers only.
  Reconcile the #452 frozen claim (`45ad97b8`) and the Swarm consumer's
  INT-039 (`878afa11`) against their latest approved contracts before use.

## What qualifies a candidate?

1. **Select once.** Run the repository selector on an immutable commit and
   pinned base. Store per-check results. Recompute the required set for the
   PR's actual tested revision, which can differ from its head. Expand
   [ownership](../../../.github/validation-ownership.json) using dependency
   evidence and same-snapshot full-suite comparisons. Unknown coverage or a
   miss returns the affected scope to broad validation until corrected.
2. **Share execution.** A commit, PR poll and another session requesting the
   same candidate, check, inputs and lane observe one owner. Queue different
   work. Separate committed CI from edit supersession in the runner and
   remove supersession cancellation from `test.yml` and `validation-shadow.yml`
   when adapting those workflows. Explicit stops and bounded failures remain
   observable. A late result belongs only to its original run.
3. **Qualify the base.** Keep the blocking full nightly. If PRs need a base
   without a qualifying result, join or enqueue one full run for that exact
   base and plan. A red nightly blocks until a subsequent qualifying full
   success on the current base. Never use an older green or the advisory x86
   nightly. Recheck on base movement and before merge.
4. **Prove reuse (#453).** Keep original executions immutable. Compare the
   complete validated input set for each required check, including relevant
   base content, tests, dependencies, selection rules, definition, runtime,
   executor trust, platform and tool/image pins. An unrelated base change
   permits reuse only with positive proof of equivalence. Rerun unproven
   obligations. Reject stale, superseded, untrusted or unsupported receipts.
   A cache hit, advisory observation or Git note grants no credit.
5. **Issue a fresh decision.** Bind repository, target ref, actual base or
   predecessor, head, tested commit, tree, ordered parents, policy and plan
   digest. Include the protected ticket and generation or, for the offline
   #452 interface, claim checkpoint digest, generation, position and full
   landing ref with parents `[predecessor, head]`. Require exactly the current
   check set with ID, definition digest, trusted producer, run, job, current
   attempt, success and verifiable receipt for each check. Preserve the decision
   digest. A PR status cannot qualify a different local merge. The Git owner
   alone advances the local ref; this interface grants no live batch authority.
6. **Publish and verify.** Publish through the registered identity. Suppress
   duplicate publication only for an identical decision. Invalidate stale
   success even if the head stayed fixed. The coordinator independently
   verifies the current decision, native checks, producer bindings, review
   and base freshness before using its own merge reservation. Prove that
   the configured native required contexts enforce the expected producer;
   matching a status name alone is insufficient.

## Workflow coverage and telemetry

Inventory at `55864921`; refresh against the delivery base. Foundation maps
each obligation to a native check or named hosted role. Parity compares actual
collection, execution and outcomes, including skips, on the same tested tree.

| Existing source | Required coverage or role |
|---|---|
| `test.yml` | Python 3.14 PR/main baseline; retain weekly/manual 3.12–3.15 compatibility. Four shards, aggregate, publication, instruction, isolation and installed-tool checks. Keep the SDK interpreter separate from workload interpreters. |
| `validation-shadow.yml` | Affected selection, bounded partial results and comparison. Incomplete work never counts as success. |
| `rhel-remote-user.yml`, `remote-opencode-service.yml` | Path-triggered and manual UBI user/install coverage and real systemd boot, lingering and restart. Rendering alone cannot qualify boot. |
| `dependency-lane-audit.yml` | Preserve advisory duplicate-pin reporting. |
| Semgrep, CodeQL default setup | Retain hosted analyzer responsibilities and their independent verification. |
| `dbsctr-integration.yml` | Coordinate with Lifecycle on triggers and reports. Enroll and qualify the single coordinator before transferring any writer role. |

Reuse [runner telemetry](../../specs/continuous_validation/README.md#telemetry-and-validation)
and hosted comparison inputs. Preserve the #466 Unix OTLP endpoint translation.
Measure commit-to-feedback, PR-to-qualified and PR-to-merge time; split queue,
snapshot, selection, setup, engine start, execution, verification and publication.
Record selected, executed, reused and invalidated checks with reasons; distinguish
receipt reuse from cold/warm engine cache. Track hosted fallback frequency and
runner time, selection misses, contention, CPU, memory and disk pressure.

Report the share of eligible PR decisions needing zero new check executions,
with base qualification work shown separately. Compare matched inputs, scope,
platform and concurrency; label differences. Give period, counts, outcomes,
median, p95 and missing measurements. Use bounded private records and sanitized
aggregates. Telemetry neither qualifies a check nor authorizes skipping it.

### Hosted baseline, 2026-12-07 through 2026-12-12 UTC

| GitHub Actions PR workflow | Completed runs sampled | Outcomes | Creation to last update, seconds |
|---|---:|---|---|
| `test.yml` | 20 | 17 successful, 2 failed, 1 startup failure | Successful only: median 1,270; p95 1,449 |
| `validation-shadow.yml` | 20 | 20 failed | All: median 730; p95 733 |

**Text Equivalent:** The latest 20 completed PR runs per workflow at review
are separate samples, not paired timings. Successful hosted tests took a
median 21m 10s; affected runs failed after a median 12m 10s. GitHub run
timestamps approximate elapsed time; nearest-rank p95 is sensitive to small
samples. Three inspected affected artifacts selected broad coverage and
exhausted the full-check budget. The map covered only two components. This
motivates measuring selection; it establishes no Dagger speedup.

## Fallback and rollback

- For owner PRs, rerun missing or invalid work locally when possible. If
  local execution cannot supply valid evidence, use the same module hosted.
  Route forks and other actors directly to hosted Dagger. A genuine check
  failure remains a failure; fallback cannot shop for a passing outcome.
- Prove the previous execution settled before takeover. Preserve the
  coordinator's ledger, generation, pending operations and sole writer.
  Unknown ownership, unsupported platform equivalence, unavailable trusted
  publication or unverifiable evidence blocks merging. A reference run
  cannot substitute for the required producer.
- After parity and owner authorization, require the verified Dagger contexts
  and make the previous hosted contexts advisory. Prove a protected merge,
  rehearse the reverse owner edit restoring the hosted requirements, then
  reapply and verify the Dagger requirements. Keep the reference lane until
  the owner explicitly retires it after reviewing the comparison.

## Validation strategy

1. `ci-executor-bootstrap`: prove a clean managed install, dedicated-user
   apply, pinned image and runtime, storage controls, private evidence,
   no-op reapply, verified stop under pressure and restart.
2. `dagger-ci-foundation`: one partition passes, fails on a deliberate defect,
   handles an explicit cancellation with clean teardown, and repeats from
   cache. Verify snapshot and tracked inventory without a checkout, including
   publication checks. Record the capability census.
3. `dagger-ci-parity`: exercise the inventory, selection misses, concurrent
   commit/PR requests, nightly and shared base demand, fallback and metrics.
4. `dagger-ci-publication` and `dagger-ci-status-consumption`: test unrelated
   and relevant base moves, wrong candidate/parents, stale attempt, incomplete
   checks, duplicate demand, failed publication and unsettled takeover. Verify
   one fresh complete decision and no duplicate execution or writer.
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
- A disposable rootless Podman engine with `--privileged` ran a nested
  container and reported `0.21.10 linux/arm64` through the frozen SDK.
  Full nested-capability parity remains unverified.
- The hosted toolchain also carries Node, Bun, chezmoi, Worktrunk, OpenCode,
  bubblewrap and libseccomp; the workflow pins chezmoi for x86_64 only.
- The Forgejo half of local status publication exists as modules; its feature
  document still marks automatic integration blocked.
- GitHub reported `test (3.14)` and `Full suite (3.14, partition N)` for
  N = 0–3 on protected `main`, all bound to GitHub Actions app `15368`.
  The full protection read was unavailable. Reconfirm strict base, admin
  enforcement, bypass policy, producer and analyzer settings with the owner.
  The repository coordinator configuration is disabled at the review base.

Separate accounts prevent accidental credential sharing. Isolation from
privileged test code needs independent proof under INT-009 before cutover.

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
| Quantitative | required: hosted baseline table above; matched comparison at parity | What work might selection avoid? | GitHub Actions PR run metadata and sampled artifacts | Validation owner; refresh when workflow or sampling changes |

**Text Equivalent (dependencies):** One Build owner proceeds from bootstrap
through foundation, parity, publication and status consumption to cutover.
Each successor waits for delivery of its predecessor and its own readiness.

```mermaid
flowchart LR
    accTitle: Dagger-only CI authority and trust boundaries
    accDescr: Local and fallback results reach the registered publisher. The separate coordinator verifies current evidence and native guards. Only it holds the merge credential. The x86 nightly and hosted reference are advisory.
    DEV[Developer commits on the VM] --> CI[CI user: Dagger engine, runner, receipts]
    PR[Pull request on the forge] -->|polled| PUB[CI publisher]
    CI -->|receipts| PUB
    PUB -->|registered CI identity| ST[Status on the exact commit]
    ST --> PROT[Branch protection]
    ST --> COORD[Integration coordinator, separate OS identity]
    COORD -->|verified merge reservation| PROT
    FALL[Other actors, forks or settled local fallback] --> HOST[Hosted Dagger]
    HOST -->|evidence for verification| PUB
    X86[Hosted Dagger x86 nightly] --> REFOUT[Performance comparison]
    AN[Semgrep and CodeQL] --> PROT
    REF[Existing hosted CI after cutover] --> REFOUT
    PROT --> MERGE[Merge]
```

**Text Equivalent:** The workstation VM holds the CI user, the Dagger engine,
the runner, receipts and the publisher inside one isolation boundary. The CI
publisher polls PRs and verifies local or hosted fallback evidence before
publishing on the exact commit. Test code has neither credential. The separate
coordinator inside the same boundary checks the decision and native guards and
alone holds the merge credential. GitHub retains analyzers, advisory x86
nightly and the reference comparison after cutover.

```mermaid
sequenceDiagram
    accTitle: Local-first validation with receipt reuse
    accDescr: Commit and PR requests share execution. Reuse requires unchanged inputs. The publisher binds a fresh decision to the current candidate and base. The coordinator verifies it and native guards before merge.
    participant D as Developer
    participant R as Runner on the VM
    participant S as Receipt store
    participant P as Publisher
    participant F as Forge
    participant C as Coordinator
    D->>R: Commit
    R->>S: Affected checks run, receipts stored
    F-->>P: Pull request polled
    P->>S: Check input equivalence and exact base qualification
    opt Work outstanding
        P->>R: Join or queue missing checks and base work
        R->>S: Record qualified local or hosted results
    end
    P->>S: Verify complete current decision
    P->>F: Publish on the exact candidate
    C->>F: Check producer, candidate, current base and native guards
    C->>F: Merge only on verified success
```

**Text Equivalent:** Commit validation stores per-check receipts. PR polling
reuses proven inputs and joins or queues only outstanding work, including
shared current-base qualification. The publisher verifies a complete decision.
The coordinator rechecks producer, candidate, base and native guards before merge.

Canonical sources: this document, its manifest and the applicable context
contracts as each slice becomes ready. Owner: the Initiative coordinator. Change trigger:
any change to a statement, slice, dependency, trust boundary or cadence.
