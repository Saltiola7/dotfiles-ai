# Dagger CI: module, parity and publication

The [delivery DAG](../../../initiatives/dagger-ci-cutover/README.md#delivery-dag)
assigns three sequential draft PRs to continuous validation. **Foundation**
is ready after #485. **Parity** and **Publication** are Discovery contracts;
each needs its own readiness review against the delivered predecessor.
All three are elevated risk under the [Engineering Profile](../PROFILE.md).
Hosted requirements govern throughout. The runner owns execution, the
publisher owns CI statuses and Lifecycle owns independent verification.

## Foundation

`dagger-ci-foundation` (INT-001, 008, 019, 020, 022, 025, 032, 033).
The first demonstration is the existing Python 3.14 partition **0** on
native ARM64. Use the [managed executor](../../dotfiles_ai_distribution/features/ci-executor-bootstrap.md)
and one expensive admission. F1–F3 can be investigated independently.
Start the census early: its results determine what F1 needs to run F3.
Join them in the existing runner and repository adapter. Prepare the R and
I contracts below without issuing credentials or publishing statuses.

### F1 — native checks and toolchain

- Put the Python module and its workspace inputs under `.github/ci/dagger/`,
  alongside the repository CI helpers and outside the managed home. Include
  `dagger.json`, Python sources, dependency lock and the Dagger workspace
  `.dagger/lock`. Stage this workspace with the verified source from F3.
  Keep test commands in the module. The adapter selects stable IDs and
  the existing runner controls admission, evaluation and evidence capture.
- Require managed CLI, Python SDK and engine `0.21.10`, verified platform
  and private socket before loading the module. Refuse a different ambient
  CLI. Use `dagger --lock=frozen check --list` to verify discovery and
  `dagger --lock=frozen check shard-0` for the first partition in the
  prepared workspace. Require an exact match, native `@check`, terminal
  evaluation and a verified result. An empty match, a built graph or a
  connection proves nothing. Preserve failures at the caller.
- Build from `registry.access.redhat.com/ubi10/ubi` resolved by digest for
  the selected platform. Freeze Dagger lookups and verify downloaded tool
  artifacts by platform-specific digest. Pin inputs outside Dagger lookup
  coverage separately, including package versions and dependency locks.
  Record the resolved inventory. Missing pins, unexpected architectures or
  lock misses fail before workload execution. Refresh pins only by review.
- Match [`test.yml`](../../../../.github/workflows/test.yml): standard stable
  CPython 3.14 for both parent and `python3`, uv and the frozen root test
  group, Node 26.12.1, Bun 1.4.4, chezmoi 2.74.1, Worktrunk 0.83.0,
  OpenCode 1.19.4 with its native test opt-in, Git, shell, archive and
  process tools, bubblewrap and libseccomp. Verify actual binaries. The
  hosted chezmoi checksum is amd64-only; verify the ARM64 release separately.
  The SDK interpreter is independent of the selected test Python. Preserve
  the hosted empty pytest option/plugin environment and isolation probe.

### F2 — capability and privilege census

Use the same tracked test-module inventory and actual collection as F3.
Include shared fixtures, subprocesses, opt-in installed tools and all
non-pytest steps in the [workflow inventory](../../../initiatives/dagger-ci-cutover/README.md#workflow-coverage-and-telemetry).
Map each trigger and matrix obligation to a native check or named hosted
role. Record every module, including ordinary ones, once with all its
requirements. Reconcile added, deleted, skipped and uncollected modules.

| Capability | Proof required on the target |
|---|---|
| Ordinary process or installed tool | Real binary, environment, invocation and outcome; no silent capability skip |
| Filesystem or process isolation | Real evidence-isolation tests, bubblewrap namespaces and seccomp behavior |
| Local sockets and services | Required Unix or loopback exchange and bounded shutdown |
| Container or nested runtime | Actual operation in the disposable workload; no borrowed host control socket |
| Service manager and cgroups | Real boot, lingering, restart and verification for the systemd smoke |
| Unknown or unsupported | Named gap, affected checks and owner; never classify as ordinary or passing |

Inspect the test and fixture paths, then exercise representative operations
unprivileged first. Record the failure, minimum extra capability, approved
execution class and observed result for each escalation. Use only trusted
owner material for local privileged qualification. A fork, other actor or
unverified origin cannot enter that lane. Keep rootless Podman; a demonstrated
gap and separate owner decision are prerequisites to rootful execution.
Preserve all obligations even when the gap affects only a later shard.

Store detailed results privately and report sanitized counts by class,
gaps and the proposed exception inventory. Feed H with concrete privilege
needs, isolation boundaries and unresolved exposures. An unresolved need
in partition 0 blocks Foundation; any unexplained loss blocks Parity.

### F3 — committed snapshot and shard contract

1. Resolve the requested commit and base to exact objects outside the
   container. Derive tree, ordered parents and the complete tracked inventory
   from the tested object. Capture bytes by object, independent of local
   edits, ignored files, working-tree filters and shadow snapshots. No `.git`,
   developer configuration, credentials or host paths enter the source.
2. Carry one versioned, bounded manifest alongside the source. Bind repository,
   commit, tree, base, parents, ordered relative paths, Git modes, byte
   lengths and content digests. Use deterministic encoding and SHA-256 for
   the manifest. The trusted caller supplies its expected digest separately.
   Reject duplicates, ambiguous paths, unsupported modes, absent or extra
   inputs, changed bytes and mismatched authority. Keep generated output
   outside the source inventory. Recheck identity after execution.
3. Give [`tests/ci_shard.py`](../../../../tests/ci_shard.py) an explicit
   snapshot mode for `run` and `verify`. Use the same verified inventory
   for tracked test discovery and the public-tree publication check in
   `tests/test_portable_distribution.py`. Preserve ordinary checkout
   validation by default; missing Git or malformed snapshot data cannot
   select a weaker path. Fixture-created Git repositories remain legitimate.
4. Preserve the existing partition map, `identity` fields, schema-2 manifest,
   JUnit and aggregate verifier. Match repository, commit, tree, run, attempt,
   Python, Worktrunk and all authority hashes to independent expectations.
   Bind module, lock and snapshot digests in outer evidence. Reconcile
   collection, selected node IDs, skips, subtests, worker exits and attempts;
   refuse duplicates, omissions and cross-run evidence. A partition result
   can never claim a full union.

### Foundation acceptance and rollback

| Given | When | Required observation |
|---|---|---|
| Clean committed source, pinned executor | Run the publication, instruction and isolation contracts and real partition 0 | Verified nonempty selection, expected collection and outcomes, JUnit and manifest; actual native success |
| Isolated fixture commit with a deliberate defect in one selected test | Run the same check | Nonzero check and caller exit, correct failing node and diagnostic; no success |
| A live fixture run | Explicitly stop that run | Cancellation recorded, owned processes and transient resources settled before admission release, persistent engine and unrelated work intact |
| Identical source and toolchain | Repeat with a fresh attempt | Observe actual cached steps and verify the new result; never replay a previous attempt as new evidence |
| Tampered inventory, stale attempt, wrong pins or changed inputs | Qualify the result | Refusal or fresh execution as appropriate, never a cache-derived pass |
| Unknown completion or insufficient headroom | Request another run | Preserve the reservation or queue, reconcile before retry; interactive work has priority |

Use the [gate plan](../../../initiatives/dagger-ci-cutover/FOUNDATION.plan.json)
and [context ledger](../README.md#gate-ledger-and-delivery). Exercise both
checkout and snapshot paths, the shard verifier, adapter, runner, deployment
boundary and failure cases with affected tests. During Deploy and Operate
qualify the actual dedicated-user run, recovery and warm repeat. Record
wall times, cache observations, peak memory, storage and contention before
recommending concurrency or RAM changes. Disable the pilot by stopping new
admissions and settling owned work. Preserve private evidence and hosted CI;
engine stop, upgrade and disposal belong to the bootstrap owner.

## Parity

`dagger-ci-parity` (INT-004, 006–008, 013, 014, 022, 028, 029, 031–033).
Reconcile F2 gaps and choose measured admission limits and a nightly window
before launch. The check names below are module obligations, independent
of the eventual protected context names.

| Workstream | Deliverable and proof |
|---|---|
| P1 — complete coverage | Run `shard-0` through `shard-3`, `aggregate`, `contracts` and the full group. Preserve 3.14 PR/main and weekly/manual 3.12–3.15, RHEL install/render, real systemd boot/restart and advisory dependency audit. Reconcile exact trigger, test identity, outcomes and skips with hosted evidence on the same tested tree. |
| P2 — affected selection | Extend [existing ownership](../../../../.github/validation-ownership.json) and [selector](shift-left-affected-validation.md) with demonstrated dependencies. A local commit immediately requests its affected set. Compare selections to P1; any unknown input, incomplete dependency coverage or miss broadens validation until corrected. |
| P3 — scheduling | Equivalent commit, PR and session demand joins one owner per candidate/check/input/lane. Queue different work. Never cancel a running check on newer demand. Remove supersession cancellation from adapted `test` and `validation-shadow` workflows. Keep late results attached to the original attempt. |
| P4 — hosted execution | Forks and other actors run the same Dagger checks hosted. Retry invalid owner evidence locally first. If local execution is unavailable, settle its ownership before hosted takeover. Real failures remain failures. Run the same module nightly on hosted x86 as a separate advisory lane. |
| P5 — matched measurements | Compare P1 and P2 on identical inputs. Include P3 waits, P4 fallback and the [telemetry contract](../../../initiatives/dagger-ci-cutover/README.md#workflow-coverage-and-telemetry). Preserve Unix OTLP handling. Keep raw measurements private; report counts, denominators, unavailable data and platform differences. |

Run a blocking full nightly on the current base. For waiting PRs missing
qualification, join or enqueue one full run per exact base and plan. A red
nightly blocks until a subsequent qualifying full success on the current
base. Test concurrent demands, base movement, restart, late results,
incomplete comparisons and hosted takeover. An advisory x86 result cannot
clear a blocking failure. Qualify this policy in shadow before enforcement.

## Publication

`dagger-ci-publication` (INT-005, 011–013, 021, 029–031, 033). Prepare R and
I in Foundation. Freeze the versioned wire schema, producer registration
and proof fixtures against the delivered Parity results before this Build.

**R — issue #453.** Keep these three records distinct:

| Record | Required binding |
|---|---|
| Immutable execution | Source, base, tested object/tree, check ID, validated input closure, selection and dependency rules, definition and plan digests, tool/image pins, executor trust, platform, producer, run/job/attempt, result and evidence digest |
| Equivalence proof | Original execution digest, current check and input digests, comparison policy and positive evidence for every required input, including relevant base content. Unknown equivalence requires execution. |
| Fresh decision | Repository, target ref, actual predecessor, head, tested object/tree, ordered parents, protected ticket and generation or claim digest/generation/position/landing ref, current policy and plan, current-base full success and exactly one verified success per obligation with its execution and any reuse proof |

Recompute selection and issue a new decision on each candidate change, even
at a fixed head. Test unrelated base movement with proven reuse and relevant
base movement with selective reruns. Refuse stale attempts, changed plans,
untrusted producers, missing inputs, incompatible platforms and partial
coverage. Never transfer an old decision, a Git note, a shadow observation
or a cache hit. Keep the decision digest so Lifecycle can verify it
independently. A PR decision cannot authorize a different local merge.

**I — CI identity.** Configure repository, owner actors, permitted execution
lanes and producer bindings. Prefer a GitHub App; an administrator-issued
credential must also prove enforceable producer binding. Forgejo's equivalent
is a dedicated scoped machine account. This Initiative enrolls Dotfiles AI
only. The CI user's timer-driven standard-library Python publisher alone
uses the status credential. The coordinator keeps its own merge credential.

Poll open PRs, resolve the actual candidate and current plan, join or run
only outstanding obligations and recheck freshness before publication.
If all qualify, publish without new check execution. Supersede stale green
even at a fixed head. Reconcile uncertain writes before retrying; suppress
only identical decisions already verified at the forge. Test duplicate
polls, publication failure and restart. Missing trusted publication blocks
qualification. Report zero-execution PRs and separate base work explicitly.

## Visual Evidence

| Concern | Decision | Question and source |
|---|---|---|
| Boundary | required: Initiative authority diagram | Which actor owns each credential? INT-010, 011, 021, 026 |
| Interaction | required: Initiative sequence | How does a commit satisfy PR demand? INT-004, 005 |
| State | required: transition table below | Which events release admission? F3, P3, P4 |
| Data/trust | required: Initiative authority diagram | What reaches tests and publication? F1–F3, I |
| Schema | required: R binding table | What changes on reuse? INT-005, 030 |
| Dependency/deployment | required: delivery DAG | Which inputs join at each PR? INT-033 |
| Quantitative | not_applicable: Foundation claims no speedup | P5 adds measured comparisons to the Initiative baseline |

| Current execution | Event | Next state |
|---|---|---|
| Queued | Budget and exclusive owner acquired | Running |
| Running | Equivalent request / different demand | Same run with another observer / separate queued work |
| Running | Exit, explicit stop or timeout | Settling |
| Settling | Completion uncertain | Held, still charged |
| Settling or held | Termination and cleanup verified | Terminal result for original attempt; release reservation |

**Text Equivalent:** One owner admits queued work. New demand joins or
waits. Exit alone does not release the slot; uncertain cleanup holds it
until reconciled. Only verified terminal evidence can enter R. One decision
can reference many immutable executions; reuse adds a proof per reused
check and never rewrites an execution.

The validation owner updates these tables on protocol or admission changes.
The Initiative owner maintains the [shared diagrams and text equivalents](../../../initiatives/dagger-ci-cutover/README.md#visual-evidence)
when authority, placement or dependencies change.
