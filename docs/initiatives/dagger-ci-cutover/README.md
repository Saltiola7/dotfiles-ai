# Dagger-only CI cutover

Status-Consumption Discovery refreshed 2026-12-24 against `main` at `798f1094` (#530–#537).
**4 of 6 delivered.** [Executor bootstrap](../../specs/dotfiles_ai_distribution/features/ci-executor-bootstrap.md)
landed in #485, [Foundation](../../specs/continuous_validation/features/dagger-ci-cutover.md#foundation)
landed in #500 (`145dc5fc`), [Parity](../../specs/continuous_validation/features/dagger-ci-cutover.md#parity)
landed in #534 (`c089cb2d`), and [Publication](../../specs/continuous_validation/features/dagger-ci-cutover.md#publication)
landed in #536 (`035c41bf`, alongside thin-wrapper cutover rehearsal #535).
[Status consumption](../../specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover.md#status-consumption)
is now ready for Build (`DAGGER-CI-CUTOVER-005R`). `DAGGER-CI-CUTOVER-005`
closed unmerged in #538 and is superseded: the re-cycle must refuse an omitted
lane receipt or actor.
Hosted CI continues to decide whether a PR may merge.

## Mandate

Dagger owns the complete CI test execution and the check definitions for this
repository. The workstation VM is the primary executor: native ARM64 Linux,
Podman, and a UBI 10 image pinned by digest. No job depends on macOS. GitHub
Actions keeps only the roles named in INT-003. Validation is local-first with
reuse: checks run when a commit is made, their receipts are stored, and the
results are published to the forge (INT-004, INT-005).

Pilot Dagger as advisory; hosted shadow comparison (`validation-shadow.yml`)
and shadow telemetry are retired. Keep the single required Actions check
`test (3.14)` and its producer required throughout (#524). After parity,
qualification of issue #453, rollback rehearsal and owner approval, that
thin-wrapper gate independently verifies the current decision and runs missing
work or fails closed, with an instant cold-hosted rollback toggle. No further
protection edits are required (INT-014, INT-017, INT-024). This Initiative covers
Dotfiles AI; keep repository-specific selection, actors and producer bindings
in configuration for later adoption elsewhere (INT-018, INT-023).

## Why now

GitHub-hosted x86 runners run the full suite on every pull request, so a pull
request waits for work that a commit on the workstation could already have done.
The Dagger lane exists and is tested, but two contracts keep it advisory and
default-off: the continuous validation README and the Integration Coordinator
amendment. The managed Linux executor in #485 replaces the retired Lima
engine. It has yet to run this repository's full hosted workload.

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
| INT-002 | decision | The primary executor is the native ARM64 Linux workstation (VM or bare-metal, including verified `disk -> part -> crypt` LUKS volumes and 512-byte `lsblk` `START` sectors), rootless Podman, and UBI 10 pinned by digest through the Dagger lockfile. |
| INT-003 | decision | Actions owns the required `test (3.14)` verifier, trigger/report bridges, Semgrep and CodeQL, Dagger x86 nightly, fallback and cold comparison. |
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
| INT-014 | decision | Preserve the required `test (3.14)` check and its producer. Qualify whole-wave and selective reuse together against cold execution, with an instant cold-hosted rollback toggle. |
| INT-015 | decision | Provisioning is authorized for end-to-end delivery (owner, 2026-12-09). Each external or irreversible action is confirmed with the owner when it happens. |
| INT-016 | decision | Prove at least 40 GiB growth and initial free space once. Account for existing use within a 25 GiB CI budget, protect an 8 GiB free-space floor and allow stop under pressure. |
| INT-017 | decision | Cutover changes eligible execution placement under `linux-ci-cutover` INT-001. Hosted enforcement and independently required hosted work remain. |
| INT-018 | non-goal | Pull request #458, the confinement observer fixture, the PR-Agent review, the team-repository topology, macOS, and removing a required check before parity. |
| INT-019 | constraint | Dagger native checks exist in the pinned 0.21.10 (`dagger check` since v0.19.7). The pin changes only through the requalification the continuous validation Profile requires. |
| INT-020 | risk | Nested-capability parity gaps: bubblewrap user namespaces, a systemd boot, or sockets may fail in Dagger even with privileges. Mitigation: a capability census and privileged execution in the foundation slice, and an explicit exception list before the cutover. |
| INT-021 | risk | A status-writing credential lives on the executor. Mitigation: a dedicated CI identity with the narrowest scope, a separate operating-system identity, and the fact that only identities with write access can create statuses. |
| INT-022 | risk | Give interactive work priority and apply `user-<ci-uid>.slice` cgroup fairness (`CPUWeight`, `IOWeight`, `MemoryHigh`, `MemoryMax`). Require allocated bytes, bounded peaks, 16 GiB engine GC, 25 GiB total and 8 GiB free on persistent storage (`TMPDIR=/var/tmp` and CI home), a separate 512 MiB floor on `XDG_RUNTIME_DIR` tmpfs and RAM-backed `/tmp` tmpfs, and one expensive execution. |
| INT-023 | constraint | A team repository's CI identity needs its repository administrator. Deferred to that repository's adoption. |
| INT-024 | constraint | The owner reconfirms live requirements, producer bindings and native protections before the cutover slice. |
| INT-025 | requirement | Supply validated snapshot identity and tracked inventory to shards and publication checks; reconcile partition, collection, execution and attempt coverage. |
| INT-026 | decision | A dedicated CI user owns the engine and receipts. Isolate the publisher credential from test code. Rootful fallback requires a demonstrated rootless parity gap and separate approval. |
| INT-027 | requirement | Qualify managed SDK delivery, generated Quadlets, pinned engine, private socket, CI-only last-success evidence, no-op reapply, verified stop and restart with lingering. |
| INT-028 | decision | Expand affected ownership across docs governance, portable skills, Dagger/CI tooling, OpenCode, Codex, integration coordinator and workstation distribution so docs-only and focused commits run in seconds; `ALWAYS_BROAD` and unowned paths fall back to broad validation. |
| INT-029 | requirement | Retire shadow-workflow telemetry; measure Dagger check/reuse/resource receipts and cycle-performance baselines with sanitized aggregates. |
| INT-030 | requirement | Qualify the exact candidate on its actual predecessor with current claim or ticket, check plan, producer and attempt evidence. |
| INT-031 | decision | Use hosted Dagger for forks, other actors and owner PRs without usable local execution. Require settled ownership and trusted publication. |
| INT-032 | requirement | Mirror the post-#524/#525 hosted CI inventory in Dagger on CPython 3.14: 8 method-split LPT concurrent partitions (`shard-0..7`, precompiled bytecode, `PYTHONPYCACHEPREFIX` unset), `contracts`, `dependency-audit`, `rhel-smoke`, evidenced systemd PID-1 boundary retaining `remote-opencode-service.yml` on hosted Actions, and hardened workflow hygiene. |
| INT-033 | decision | Deliver one slice at a time. Prepare independent inputs early, reconcile each join in one checkout and verify inclusion on `main` before the next Build. |
| INT-034 | decision | A staged source carries no Git metadata; the manifest records what is committed. Tests read that record through one shared inventory or skip as a named gap when they need repository history. |
| INT-035 | decision | Keep Parity and initial Cutover on the local ARM64 workstation executor plus hosted x86 Actions workflows; defer scale-to-zero remote GKE Dagger engine offload (`remote-gke`) to a separate post-cutover follow-on. |

## Delivery slices and dependencies

| Slice | Context | State | Requirements | Depends on | Outcome |
|---|---|---|---|---|---|
| `ci-executor-bootstrap` | `dotfiles_ai_distribution` | delivered | INT-002, INT-015, INT-016, INT-026, INT-027 | none | Repeatable managed installation and recovery |
| `dagger-ci-foundation` | `continuous_validation` | delivered | INT-001, INT-008, INT-019, INT-020, INT-022, INT-025, INT-032, INT-033, INT-034 | `ci-executor-bootstrap` | Inventory, module, toolchain and one partition end to end |
| `dagger-ci-parity` | `continuous_validation` | delivered | INT-004, INT-006, INT-007, INT-013, INT-014, INT-022, INT-028, INT-029, INT-031, INT-032, INT-033 | `dagger-ci-foundation` | All checks, 8-shard LPT concurrency, full repo ownership, fallback and measured comparison |
| `dagger-ci-publication` | `continuous_validation` | delivered | INT-005, INT-011, INT-012, INT-013, INT-021, INT-029, INT-030, INT-031, INT-033 | `dagger-ci-parity` | Qualified receipts, CI identity and publisher |
| `dagger-ci-status-consumption` | `dbsctr_v3_lifecycle` | ready | INT-005, INT-006, INT-010, INT-011, INT-030, INT-031, INT-033 | `dagger-ci-publication` | Coordinator verification and the lifecycle half of #453 |
| `dagger-ci-cutover` | `dbsctr_v3_lifecycle` | discovering | INT-003, INT-009, INT-014, INT-017, INT-024, INT-031, INT-032, INT-033 | `dagger-ci-status-consumption` | Execution transition and rollback under unchanged protection |

### Delivery DAG

Which work can start early, and what evidence must meet before delivery?
The [manifest](MANIFEST.json) controls slice dependencies. Each PR below
is one Build, including its workstreams. A PR node used as a prerequisite
means its result is verified on `main`. Dotted edges prepare downstream
contracts; they grant no execution, publication or merge authority.

```mermaid
flowchart TD
    accTitle: Dagger CI delivery after executor bootstrap
    accDescr: Three workstreams qualify Foundation and five qualify Parity. Receipt and identity design join at Publication. Independent verification and hardening precede owner review, cutover, a protected merge, rollback and reapplication.
    B["Bootstrap delivered: #485"] --> D["Reconcile Discovery with main"]
    D --> F1["F1: module and UBI tools"]
    D --> F2["F2: capability census"]
    D --> F3["F3: snapshot and shard identity"]
    F1 --> F["PR 2: Foundation"]
    F2 --> F
    F3 --> F
    F --> P1["P1: full and privileged parity"]
    F --> P2["P2: affected coverage"]
    F --> P3["P3: cadence and shared execution"]
    F --> P4["P4: hosted fallback and x86"]
    F --> P5["P5: matched telemetry"]
    P1 --> P["PR 3: Parity"]
    P2 --> P
    P3 --> P
    P4 --> P
    P5 --> P
    D -.-> R["R: #453 receipt design"]
    D -.-> I["I: CI identity design"]
    F2 -.-> H["H: privilege-hardening plan"]
    R --> U["PR 4: Publication"]
    I --> U
    P --> U
    F -.-> A["A: coordinator acceptance and refusal cases"]
    R -.-> A
    I -.-> A
    U --> S["PR 5: Status consumption"]
    A --> S
    U -.-> T["T: rehearse execution switch and hosted rollback"]
    T --> G["G: owner protection review"]
    S --> G
    H --> G
    G --> C["PR 6: Cutover and owner switch"]
    C --> M["M: protected merge on current base"]
    M --> X["X: restore cold hosted execution"]
    X --> V["V: reapply and verify evidence consumption"]
```

**Text Equivalent:** After #485, reconcile the drafts. F1, F2 and F3 must
jointly demonstrate one real partition before Foundation lands. Only then
can P1–P5 prove the same suite, selection, scheduling, fallback and costs on
matched inputs. Start R and I during Foundation; both must agree with the
delivered Parity evidence before Publication. Start H from F2 and prepare
coordinator cases A during Parity and Publication. Publication must land
before the coordinator qualifies its decisions. Prepare T during status
consumption. H, T and the coordinator qualification are required for G
before Cutover launches. After validation
and the owner switch, prove M, rehearse X, then verify V. Only V completes
the cutover. Retiring the hosted reference is a later owner decision.

### Delegation handoff

- **Now:** the lifecycle owner executes `dagger-ci-status-consumption`
  (`DAGGER-CI-CUTOVER-005R`) against the
  [Status-Consumption gate plan](STATUS-CONSUMPTION.plan.json) and
  [consumer contract](../../specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover.md#status-consumption),
  wiring independent coordinator verification (`dagger_status_consumer.py`)
  across `ci_status_publisher.py` (#536), `ci_decision_records.py` (#530),
  `dagger_ci_verifier.py` (#532), offline `#452` frozen batch claims, and
  single-writer fencing/relocation.
- **During Parity:** compare P2 selections with P1 full results, exercise P3 and P4
  together for takeover, and use all four as P5 inputs. Prepare coordinator
  refusal cases (A) during Parity and Publication, and hosted rollback (T)
  during status consumption. Start collecting timings in Foundation.
- **One writer:** the primary owns the manifest, shared contracts, gate
  evidence and each PR. Independent analysis can overlap. Serialize
  writes to the runner, shared fixtures, workflows and coordinator with their
  owners. Use one integration window per landing; recheck head, base, bound
  documents and evidence after any reconciliation. Respect the executor's
  admission budget even for disjoint work.
- **At each join:** return tested revision/tree, plan, toolchain, command,
  results, gaps and the private evidence reference. Refresh Discovery,
  readiness, receipt and exact launch approval against the delivered base.
  Carry only the current import. On each refresh declare any still-pending
  changed documents for deferral again. Status consumption owns the first
  import of the Lifecycle feature and coordinator amendment. Cutover consumes
  that contract through INT-003 and owns the two predecessor Initiative
  pointers. Each later import needs its own approval.
- **Interfaces:** reconcile the [#452 frozen claim](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#frozen-batch-claim)
  and Swarm INT-039 against the delivered contracts before use. Only the Git
  owner may pin or advance a local candidate. Swarm projects verified status,
  scope, age and blockers only.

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
   remove supersession cancellation from `test.yml` when adapting that
   workflow (`validation-shadow.yml` retired in #521). Explicit stops and
   bounded failures remain observable. A late result belongs only to its
   original run.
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

Inventory refreshed at `320b89f5` (#521, #524–#527). Foundation mapped the core
4-partition module and `contracts`. Parity upgrades Dagger to 8 method-split
LPT concurrent partitions (`shard-0..7`), mirrors every active hosted CI
obligation on CPython `3.14`, hardens hosted workflow security hygiene, and
compares actual collection, execution and outcomes, including skips, on the
same tested tree.

| Existing source | Required coverage or role |
|---|---|
| `test.yml` | Single CPython `3.14` PR, weekly and manual suite (#524/#525). Hosted runs `shard 0` early publication/instructions and `shards 1..15` method-split LPT workers into the single required `test (3.14)` check (median 7m 17s across 4 post-#525 PR runs; 3,948.9 s summed JUnit time across 10,508 testcases). Dagger mirrors the identical collected test union across `contracts`, `shard-0..7` (8 method-split LPT partitions balanced at ~493.6 s hosted-equivalent each, running concurrently on disjoint scratch cache volumes with precompiled bytecode), `aggregate` and `full`, keeping the SDK interpreter separate from workload `3.14`. Harden `persist-credentials: false` and dual-arch `chezmoi` checksum verification. |
| `validation-shadow.yml` | Retired and removed in #521. Shadow-workflow comparison and shadow telemetry are out of scope; affected selection runs directly through Dagger and the runner. |
| `rhel-remote-user.yml` | Path-triggered and manual UBI 10 user/install smoke on `uv`-managed Python `3.14` (`test_codex_runtime_state.py`, `rhel_target_smoke.sh`, `test_rhel_target.py`, `test_remote_user_environment.py`, `test_remote_agent_hold.py`, `test_remote_agent_watchdog.py`). Mirrored as native Dagger check `rhel-smoke` (`linux/amd64`), with hosted workflow hardened (`permissions: contents: read`, `concurrency`, `timeout-minutes`, `persist-credentials: false`, digest-pinned UBI 10 container). |
| `remote-opencode-service.yml` | Path-triggered and manual real systemd `/sbin/init` boot, lingering user manager and container restart across `remote` and `desktop` profiles (`tests/remote_opencode_systemd/boot-smoke.sh`). Evidenced rootless-vs-privileged boundary: rootless Podman BuildKit `with_exec` provides neither a rebootable `/sbin/init` PID-1 cgroup hierarchy nor `systemd-creds` user-scoped credential encryption (which also skips the two `test_forgejo_consumer_service.py` transient-service tests on hosted `test.yml`). Dagger runs all unit/drop-in/linger/hold/watchdog Python suites while `remote-opencode-service.yml` remains on hosted x86 Actions (with `concurrency: cancel-in-progress: false`). |
| `dependency-lane-audit.yml` | Advisory duplicate-pin reporting (`unittest discover -s .github/ci` and `.github/ci/audit-dependency-lanes.py` on `main` pushes and manual dispatch). Mirrored as native Dagger check `dependency-audit` (included in `full`), with `concurrency: cancel-in-progress: false` added to the hosted workflow. |
| Semgrep, CodeQL default setup | Retain hosted analyzers and independent verification. Preserve Semgrep `push: [main]`, daily and manual triggers (#521, hardened with `concurrency`, `timeout-minutes` and `persist-credentials: false`) and dynamic CodeQL PR/`main` analysis. |
| `dbsctr-integration.yml` | Preserve manual `workflow_dispatch` while `DBSCTR_COORDINATOR_ENABLED` is disabled (#524). Enroll and qualify the single coordinator before transferring any writer role. |

Retire shadow-workflow telemetry. Reuse [runner telemetry](../../specs/continuous_validation/README.md#telemetry-and-validation),
Dagger execution/reuse receipts and `dbsctrctl cycle-performance` baselines.
Preserve the #466 Unix OTLP endpoint translation.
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

### Hosted baseline, refreshed through 2026-12-23 UTC

| GitHub Actions PR workflow | Sample / revision | Outcomes | Observed elapsed time |
|---|---|---|---|
| `test.yml` (pre-#521 4-shard baseline) | 20 completed PR runs (Dec 7–12) | 17 successful, 2 failed, 1 startup failure | Successful median 1,270 s (21m 10s); p95 1,449 s |
| `test.yml` (post-#521 12-worker LPT baseline) | PR #523 run `51398030687` | Complete `0..12` reconciliation | Critical-path wall 749 s (12m 29s); max worker JUnit sum 603.6 s (`10,498` tests) |
| `validation-shadow.yml` (retired in #521) | 20 completed PR runs (Dec 7–12) | 20 failed (`budget_exhausted`) | Median 730 s; retired in favor of direct Dagger checks |

**Text Equivalent:** The initial 20-run sample took a median 21m 10s on 4 hosted
shards while the advisory shadow workflow timed out at 12m 10s and was retired
in #521. Rebalanced hosted workers measured 12m 29s on #523 (`10,498` tests)
and were further consolidated to 15 LPT workers under the single `test (3.14)`
required check in #524. These figures establish the hosted reference baseline,
not a Dagger speedup claim.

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
- Before cutover rehearse disabling reuse, settling running jobs and
  restoring hosted execution with unchanged required contexts. After approval
  prove a protected merge, verify the reverse path and reapply the qualified
  configuration. Preserve audit evidence, prior failures and cold comparison.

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
5. `dagger-ci-cutover`: prove a protected current-base merge under the single
   required `test (3.14)` thin-wrapper verifier, rehearse the instant
   cold-hosted rollback toggle (`CI_DAGGER_CUTOVER_DISABLED=true`) restoring
   full hosted execution under the same `test (3.14)` context, then reapply and
   verify Dagger evidence consumption and matched cycle-performance records.

## Engineering Profile overrides

Risk is elevated for the first five slices: CI that gates every merge, a
privileged engine, and a credential boundary. Risk is critical for
`dagger-ci-cutover`: required checks begin consuming remote evidence. Preserve
existing draft grants until explicit adoption. For new qualified deliveries
use one ready PR per slice through verified protected merge unless explicitly
limited. Require scoped owner authority for deployment and cutover.

## Facts, assumptions and open items

Facts verified in Discovery:

- `dagger check` arrived in v0.19.7; the pinned version is 0.21.10.
- Dagger 0.21 has a lockfile for image tags, Git refs and downloads, and since
  v0.21.5 the engine prunes its cache under disk pressure.
- The managed rootless Podman executor reports `0.21.10 linux/arm64` and
  started automatically after two reboots. This qualifies bootstrap only;
  nested test capabilities and VM concurrency remain unverified.
- The hosted toolchain also carries Node, Bun, chezmoi, Worktrunk, OpenCode,
  bubblewrap and libseccomp; the workflow pins chezmoi for x86_64 only.
- The Forgejo half of local status publication exists as modules; its feature
  document still marks automatic integration blocked.
- At #485 GitHub reported `test (3.14)` and `Full suite (3.14, partition N)`
  for N = 0–3 on protected `main`; #524 consolidated `main` to CPython `3.14`
  only and the single required status check `test (3.14)` bound to GitHub
  Actions app `15368`, while #521 retired `validation-shadow.yml`. Reconfirm
  all live settings, bypass policy, producers and analyzers at G. Repository
  coordinator configuration is disabled at the review base.

Separate accounts prevent accidental credential sharing. Isolation from
privileged test code needs independent proof under INT-009 before cutover.

- Run on a staged tree on 2026-12-15, four tests asked the repository root for Git.
  The owner kept the design (INT-034): three tests were adapted and one, which needs
  repository history, skips in the staged lane as a named census gap. The hosted lane
  still runs it; the cutover review decides whether the staged lane must cover it.

Foundation qualified the ARM64 toolchain and individual checks. Parity starts
with one expensive execution and measures capacity before raising admission.
Resolve the receipt schema and registered identity at Publication, producer binding
and coordinator placement at status consumption, and exact context names,
hardening and the comparison record before the owner transition.

## Visual Evidence

| Concern | Decision | Review question | Canonical source | Owner/change trigger |
|---|---|---|---|---|
| Boundary | required: context table and flowchart below | Who owns bootstrap, checks, publication and merge authority? | Context map | Initiative coordinator; ownership changes |
| Interaction | required: sequence below | How does a commit become a merge without a second run? | INT-004, INT-005 | Initiative coordinator; flow changes |
| State | not_applicable: the slice table and each context contract carry states | - | - | - |
| Data/trust | required: flowchart below | Where does each credential live, and what code can reach it? | INT-010, INT-011, INT-021 | Initiative coordinator; trust changes |
| Schema | not_applicable: the receipt schema is deferred to `dagger-ci-publication` | - | - | - |
| Dependency/deployment | required: delivery DAG and slice table above | Which tasks may overlap and what must join? | Manifest and INT-033 | Initiative coordinator; dependency, readiness or handoff changes |
| Quantitative | required: hosted baseline table above; matched comparison at parity | What work might selection avoid? | GitHub Actions PR run metadata and sampled artifacts | Validation owner; refresh when workflow or sampling changes |

```mermaid
flowchart LR
    accTitle: Dagger-only CI authority and trust boundaries
    accDescr: The registered publisher supplies local or fallback evidence. The required test 3.14 Actions check verifies it independently with instant cold-hosted rollback. Only the separate coordinator holds the merge credential.
    DEV[Developer commits on the VM] --> CI[CI user: Dagger engine, runner, receipts]
    PR[Pull request on the forge] -->|polled| PUB[CI publisher]
    CI -->|receipts| PUB
    PUB -->|registered CI identity| ST[Status and proof on the exact commit]
    ST --> VERIFY["Required Actions verifier: test (3.14)"]
    VERIFY --> PROT[Branch protection]
    ST --> COORD[Integration coordinator, separate OS identity]
    COORD -->|verified merge reservation| PROT
    FALL[Other actors, forks or settled local fallback] --> HOST[Hosted Dagger]
    HOST -->|evidence for verification| PUB
    X86[Hosted Dagger x86 nightly] --> REFOUT[Performance comparison]
    AN[Semgrep and CodeQL] --> PROT
    REF[Cold hosted execution toggle] --> VERIFY
    PROT --> MERGE[Merge]
```

**Text Equivalent:** The workstation VM holds the CI user, the Dagger engine,
the runner, receipts and the publisher inside one isolation boundary. The CI
publisher polls PRs and verifies local or hosted fallback evidence before
publishing on the exact commit. Test code has neither credential. The separate
coordinator inside the same boundary checks the decision and native guards and
alone holds the merge credential. GitHub retains the single required
`test (3.14)` independent verifier (with instant cold-hosted fallback/rollback),
analyzers and advisory x86 nightly after cutover.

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
    F->>F: Verify each obligation and run uncovered work or block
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
