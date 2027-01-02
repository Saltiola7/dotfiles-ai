# Changelog — DBSCTR V3 Lifecycle

## TICKET-JIRA-WRITER-001-CI1 — Quantify Jira transition recovery

The publication check on PR #562 flagged missing quantitative evidence in
the [writer report](changelog.d/TICKET-JIRA-WRITER-001.md#visual-evidence).
The report now specifies at most one POST across two competing workers,
zero additional POSTs during recovery and replay, and no changes to the
title or description. This documentation correction leaves the writer
and its authorization unchanged.

## TICKET-GITHUB-ISSUES-001-CI1 — Record the GitHub qualification write counts

The publication check on PR #558 flagged missing quantitative evidence in
the [qualification report](changelog.d/TICKET-GITHUB-ISSUES-001.md#visual-evidence).
The report now records one comment, two description updates including
restoration, and zero writes on replay. This correction changes only
documentation and requires no further issue edits.

## WORKER-VARIANT-001-R1 — Document worker variant decisions

The publication check on PR #546 found that the original changelog lacked
visual evidence. The [decision table and text equivalent](changelog.d/WORKER-VARIANT-001.md#visual-evidence)
now describe when a worker can proceed, must wait or needs fresh approval.
This follow-up updates only the two changelog files. Verify the publication
requirements and exact worker selection before updating PR #546. Local
deployment follows merge once active grants are clear.

## MANAGED-RUN-001-R1 — Worker gate hook caller identity

Restore native hook forwarding for a nested Git whose executable is a separate byte-identical file. The Ubuntu `git` package ships `/usr/bin/git` and `/usr/lib/git-core/git` as two equal binaries, so a configured post-commit `git notes` hook resolved to the second inode, the managed worker wave interposer refused it as `worker gate hook caller is not Git` and aborted the notes transaction on hosted CI (attempt 52353445141/1, job 161926715977). The issuing Git PID remains the only approval authority. A different-inode caller now forwards native hooks only when both `/proc` executables are readable, non-deleted regular files of equal size and SHA-256 digest whose identity is unchanged after comparison; every other caller is refused as before. Validate with a protected red/green interposer regression, the end-to-end configured-hook cases, the unchanged 525 protected population plus the three new cases, downstream suites, typing parity (202 known diagnostics), the CLI benchmark pin and hosted CI as the authority. One supervised repair was reserved for this delivery; the original publication and failed attempt are preserved. Intended Final Push target: update draft PR #544.

## TARGET-TURN-001 — Ordinary merge commits, shared exclusions and post-merge accounting

Deliver protected work through ordinary merge commits (`merge_method: "merge"`) with ordered `[base, head]` parents under the shared remote control-branch exclusion ledger as sole cross-clone authority for freeze, refresh/merge turn, publication and repair claims; bind sorted full refs and owner identity (authority digest for authority-bound claims, stable repair principal for repair claims), refuse overlap in both orders, release only on definite pre-effect refusal or reconciliation, and harden the batch-claim API as the only freeze claim path. Claims cover push, PR creation and ready-transition effects on `final-push`, managed `ready()` and gateway `submit`; ordinary local `final-push` of an unenrolled cycle ([definition](features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)) remains exempt with local-only custody, and `command_batch_publish` pushes and creates its draft PR outside shared exclusion after its batch claim settles as pre-existing batch flow outside this slice. The API-only batch freeze rollback swallows a failed release; that path has no production caller in this slice. Publication claims are acquired before the first effect, held until release or settlement, re-check the applicable initiative authority fence and tree proof before each effect, reuse the frozen-approval receipt owner on the next invocation, and stop an approval-changed retry before any ledger call at the retained `prepared` step, leaving the old claim to an invocation holding the old record ([runtime serialization](features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)). Repair claims use a stable principal over role, repair identity, enrollment digest and policy digest with no per-run receipt, reuse a kept row without append on the same repair, bind the claimed ref in the claim row, release when the repair is already persisted, on authoritative provider answer or validated binding and on any `Conflict` or `Invalid` whose reason is not one of the named undecodable codes (so `native_pr_target_unbound` raised for an undecodable fact releases), keep on lost answer, failed read or named undecodable answer (`native_repository_changed` is final for enrollment but kept as a failed read), surface the same refusal, and have no read-only reconciliation so a kept claim ends only on a later dispatch of the same repair ([runtime serialization](features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization), [coordinator repairs](features/integration-coordinator.md#sourceseries-repairs-and-completion)). Both claim owners embed the enrollment digest, which covers the policy digest and the native guard digest, and the policy digest covers the check plan, workflow blob, shared source pin and requester ids; if enrollment, coordinator workflow, a pin, check plan or protection settings change between a kept claim and a later dispatch or retry, the later invocation is a different owner and cannot release the kept claim, every reservation on that pull request's ref pair is refused, and an active ticket's refusal ends the tick before queue work; no reconciled-custody mechanism exists in this slice. The hosted bridge prints `blocked` with detail `hosted_authority_or_state_unavailable` for every refusal class, including a stranded claim. New enrollment and delivery are merge-only while historical rebase decoding stays readable; the workflow-policy coordinator consent schema parses an omitted or `rebase` strategy while every consumer fails closed (`local_coordinator_not_enrolled` at `LocalClient`, `integration_publication_strategy_not_merge` at publication resolution), and malformed enabled enrollment lacking digests refuses `integration_publication_enrollment_digest_missing`. The single shared repair ceiling derives from the grant repair limit; local `ci-repair` refuses the PR whose outbox packet is unreadable and every repair when an unreadable packet's PR cannot be determined (`integration_enrolled_obligation_unavailable`). The ledger admits exactly 28 action kinds, including `turn_confirm`, `turn_ci`, `turn_renew` and `turn_close`. Completion capacity and turn-record bound follow [runtime durable state](features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle) and [coordinator ledger](features/integration-coordinator.md#durable-repository-local-ledger); each cold adapter reads one API blob per historical turn. A loaded view carries at most 32 archive records (`MAX_ARCHIVE_CONTEXT`); production reads load archive records only for requested handles and obligations whose current ticket is not live, so the bound is not reached through the lifecycle ([archive bound](features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)). Observation window and turn reuse follow [runtime tracked turn](features/integration-runtime-adapters.md#tracked-turn-and-524-accounting) and [coordinator completion](features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion); push-check classification and the dated repository policy statement are in [protected-ci behavior](features/protected-ci.md#behavior).

Verify ordinary merge proof from durably recorded pre-merge candidate facts (tested OID, tree and ordered parents) and the landed merge commit without depending on the provider test-merge ref or a redundant post-merge full-suite rerun; map HTTP 405, a disabled merge method and other definite refusals to no-effect `NativeRejection`/`NoEffect`, keeping the rejection reason in the controller report. Required checks derive from observed native protection matched to enrolled `pull_request` producers with no hard-coded check name or app ID; merge-queue refusal, zero-push-producer refusal and push-check classification follow [protected-ci behavior](features/protected-ci.md#behavior). After delivery recording, completion follows [runtime tracked turn](features/integration-runtime-adapters.md#tracked-turn-and-524-accounting), [coordinator completion](features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion) and [protected-ci behavior](features/protected-ci.md#behavior): order is delivery recording → observation → push-check result → completion receipt on observed success → archive terminal ticket last; observation covers only configured main push checks from enrolled plan producers whose event is `push` (default-setup code-scanning results are not observed); a failed check hashes its reason into `failure_digest` and reports the constant `native_push_checks_failed` once; held deliveries with no completion row use an observation slot every tick and sixteen keep older deliveries out of observation; coordinator completion records carry 64-hex `observation_digest` and `outcome_digest` and proof `coordinated_outcome`; `turn_ci` records only a turn's first CI observation while normal refresh/merge flow shows `refreshing` then `landed` or `hold released`; terminal failed-check and managed-route states are in those sections. Completion capacity and next-admission refusal follow [runtime durable state](features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle) and [coordinator ledger](features/integration-coordinator.md#durable-repository-local-ledger). No redundant post-merge full-suite rerun is required.

Validate with affected pytest suites, `py_compile`, `ty` (zero new diagnostics against base for changed files) and independent critical review. Sandbox receipts cover the 73 affected pytest suites that pass under its confinement; the other 20 affected suites do not pass under it, at base as well. All 93 pass in the direct run, and hosted CI remains the authority. No gate exceptions or live deployment. Intended Final Push target: draft PR to `main`.

## HISTORY-V2-READER-PARITY-001 — Sidecar V2 detail, partial Incident summary, pre-commit reuse

Route interactive `dbsctrctl review-history` detail pagination through an
admitted ready V2 `history-source-index.sqlite3` generation first (falling back
to bounded live V2 reading only when no ready sidecar exists), eliminating the
25-second interactive timeout on multi-GiB V2 databases without reading native
message or part payload bodies.

Update `dbsctrctl incident-scan --summary-only` to report verified signal
groups from clean sessions alongside explicit `coverage` (`complete`/`partial`),
`verified_session_count`, and `opaque_session_count` fields rather than
hard-failing (`rc=75`) when any session in scope contains opaque V2 tool rows.

Retain read-only pre-commit gate evidence (`domain`, `behavior`, `spec`,
`contract`) across unrelated `gate-commit` and disjoint `reconcile-target`
advances when explicit `--path` input blobs are unchanged and no post-evidence
amendment intervened; gates without declared paths or with any mutated input
blob continue to fail closed.

Qualify with SQLite-authorizer zero-body-read pagination tests, mixed
clean/opaque Incident summary tests, pre-commit retention and drift-refusal
tests, benchmark fixture verification, and hosted 15-worker CI. Scoped host
installation of `dbsctrctl_core.py` follows separately.

## DBSCTRCTL-FAST-IMPORT-001 — Bytecode-cached CLI core and fast CI fixtures

Split `dot_local/bin/executable_dbsctrctl` into a thin CLI launcher and a
bytecode-cached Python module at `dot_local/share/dotfiles-ai/dbsctrctl_core.py`
so CPython reuses `__pycache__/dbsctrctl_core.cpython-314.pyc` across CLI
subprocesses and `SourceFileLoader`/`runpy` fixtures while preserving identical
`__file__` resolution, CLI help output, exit codes, and fail-closed refusal of
missing or symlinked core files.

Bind both `dot_local/bin/executable_dbsctrctl` and
`dot_local/share/dotfiles-ai/dbsctrctl_core.py` in `cli_workloads.json`
(`helper_sha256` and `core_sha256`), `tests/benchmarks/python_performance.py`,
`running_identities`, inventory scope digests, `.github/validation-ownership.json`,
and `.github/workflows/rhel-remote-user.yml`. Replace repeated six-command Git
initialization in `DbsctrctlTest.setUp` with a per-process template copy and
cache verified CI runner archives, global `opencode-ai@1.19.4`, and `.deb`
packages in `.github/workflows/test.yml` alongside precompiled core bytecode.

Qualify with cold/warm spawn measurements, dual-file benchmark drift checks,
affected lifecycle/distribution/benchmark pytest suites, `ty` under CPython
`3.14`, and hosted 15-worker PR CI. Atomic host rollout installs both
`~/.local/bin/dbsctrctl` and `~/.local/share/dotfiles-ai/dbsctrctl_core.py`
together after separate approval.

## HISTORY-V2-OPAQUE-FALLBACK-001 — Keep V2 History rebuilds available

Treat unsupported and over-budget V2 payloads as opaque after structural
admission. Hash admitted bytes in order, keep verified evidence, and report
affected counts as unavailable. Ambiguous calls contribute no tool evidence.
Live History uses the same payload decisions as full rebuilds.

Qualify with disposable SQLite snapshots and History, Incident, scheduler, and
publication checks. Deliver via a draft PR to `main`; scoped installation and
live rebuild qualification follow separately.

## HISTORY-V2-REFRESH-001 — Rebuild V2 History from a pinned snapshot

Accept current V2 part and tool states, pruned lineage, and opaque oversized
bodies without retaining raw payloads. Keep the last qualified generation on a
failed rebuild, accept concurrent WAL appends, and expose typed scheduler
failures. Defer incremental continuation until durable change detection is
qualified.

Validate with disposable SQLite snapshots, History and Incident reader
contracts, scheduler fixtures, and committed-source privacy checks. Deliver
via a draft PR to `main`; installation and live refresh require separate
approval.

## TREE-PROOF-ENROLLMENT-001 — Admit signed tree-proof policies

Add an opt-in Linux route for a consumer to install an independently signed
policy without local sudo. Bind each launch and proof to the literal profile
bytes and the current policy serial; execute approved verifier bytes from a
sealed file descriptor. The root-owned route and offline receipt readers remain
compatible. Trust provisioning and consumer activation are separate.

## REMOTE-VALIDATE-ONCE-001 — Reuse settled remote validation

Document exact-input reuse in `dbsctr` and `qa`: keep focused local gates,
accept only a complete authenticated result for the settled tree, and
leave runs with their producer. Failures retain evidence and use the
existing supervised repair procedure with one exact approval per attempt
and a durable cap of three. Source guidance does not enroll consumers or
activate a repair route.

## MERGE-QUEUE-RECEIPTS-REPAIR-001 — Refresh the CLI benchmark pin

Refresh the pinned helper digest for PR #517 so the benchmark can verify
the queue-squash helper on committed source. The existing CLI help oracles
and benchmark admission checks remain in place.

## MERGE-QUEUE-RECEIPTS-001 — Verify GitHub queue squash delivery

An exact published PR can use `complete-external --proof merge_queue_squash`
to preview its delivery. The proof binds the tested native queue candidate
and its single landed contribution, and requires isolated Git replay to
reproduce the landed tree. An approved receipt feeds existing merge-latency
readback. Ambiguous or unsupported queue observations are unavailable;
the receipt does not qualify source for retirement.

## CYCLE-TELEMETRY-001 — Report cycle timing and OpenCode V2 History

Added explicit cycle activity and pause boundaries, reconciliation against
private operation evidence, and aggregate gate-reason reporting. Schema 1
remains the default. Opt in to schema 2 to select public comparison cohorts
by pull request and exact publication head. Incomplete evidence earns no
new timing credit, and existing samples are not backfilled.

V2 History supports bounded live detail, while aggregate History and Incident
read the existing asynchronous projection without reading native message or
part payload columns. Independent review found gaps in retained History
privacy, source drift handling and timing reconciliation. Regression fixtures
cover late forks of forgotten sessions, rollback on lineage drift, malformed
off-page parts, lock contention, exact evidence matching and optional timing
failures. Live qualification remains separate from this source change.

To roll back, stop new capture, retain a compatible reader, and revert the
helper, instruction changes and benchmark fingerprint together. Preserve the
private ledger, tombstones, failed evidence and existing receipts. Older
readers continue to read their original relations; unsupported V2 projections
remain unavailable. Do not replay completed accounting.

## CYCLE-SPEED-001 — Keep imports clean and finish evidence once

`bc59e8de` imported the evidence contract. `ffd996a1` documents interpreter
selection, exact Gate Commit outputs and one pass over remaining gates at
the final HEAD. A report-only timeout alone earns no credit for unfinished
checks and triggers no rerun. `88939f63` defaults `PYTHONDONTWRITEBYTECODE`
to `1` for source validators only when unset and undeclared. Explicit
values, declared absence, runtime capture and freshness checks are unchanged.

Linux fixtures verified isolation, drift detection, reuse and recovery.
Two adjacent gates shared one execution, and repeated reads after the
final check caused no executions or reopenings. Python 3.12–3.15 compiled
the changes and matched CLI fingerprints. Typing matched the base. Local
Git lacked native Forgejo support, so offline completion used the broker
fixture. An unrelated provenance test lacked `patch`; a separate Git
round trip verified the original blobs. Keep native CI required.

Revert the helper and benchmark pin together. No gate exceptions, routing
changes, installation or deployment. Target: draft PR to `main`, with
separate protected merge approval and verified landing for completion.

## SWARM-VALIDATION-003 — Check the plan error and registration state

CI on `fcc65c45` reached a stale assertion after the earlier repairs passed.
`f3c2fd75` expects the optional `tree_proof` field in the error and checks
that an unknown key leaves no cycle record. The CLI is unchanged.

The focused rejection and proof checks passed locally. The first review
run included fixtures that need nested sandboxes. The sandbox blocks nesting;
all six tests passed on the host. Keep the failed attempt and use isolated
plan and repair checks for gate evidence. Python 3.12–3.15 compiled the test
and typing diagnostics matched the base. No exceptions or deployment. Update
draft #513, require fresh CI and verify all three publications at merge.

## SWARM-VALIDATION-002 — Preserve changelog credit after a fast-forward

CI on `c2fb73f3` exposed two failures. `56d5545a` checks ownership on the
final PR source and verifies that the accepted checkout retains the same
entry and mode. The amendment fixture reviews its pending entry before
committing and checks the precise refusal for a missing or stale checkpoint.

Local tests covered preview, completion, retry, replacement, incoming-only
changes and multi-PR delivery. The offline broker covered the three amendment
cases; native Forgejo verification remains with CI. Python 3.12–3.15 compilation
and CLI fingerprints passed. No gate exceptions or deployment. Update the
existing draft to `main` and verify both cycles at merge. On failure, retain
the checkout and evidence for retry. No receipt migration is needed.

## SWARM-VALIDATION-001 — Verify the final tree and isolate worker files

`bf838929` imported Discovery, `af735c5a` defined the contracts and `69a6c3cc`
implemented them. Workers can review their own `changelog.d/<cycle_id>.md`
entry and supply one committed `claims/<slice_id>.json` per slice. Gate Commit
and completion check that the selected changelog change belongs to the cycle.
The shared changelog, single claims map and stdin remain supported.

For enrolled GitHub drafts, `record-tree-proof --json` verifies an existing
producer result. Final Push rechecks the exact tree, policy, tests, coverage,
typing and additional required checks before each write. Preserve the frozen
receipt for offline accounting. During rollback, stop new enrollment, keep
compatible readers and resolve outstanding effects before retiring access.
Local gate obligations and protected merge checks remain in force.

Disposable Git and verifier fixtures covered 50 disjoint claims and fragments,
collisions, invalidation, recovery after lost replies and one producer run
across repeated reads. Python 3.12–3.15 compilation and CLI fingerprints
passed. Affected typing diagnostics matched the base. Local Forgejo checks
used the broker fixture because host Git lacks the required native capability.
No gate exceptions, deployment, live enrollment or cluster operations.
Intended delivery: draft PR to `main`; verified merge required for completion.
Distribution and consumer owners must qualify the installed verifier and
real GKE Dagger producer before enabling a profile.

## ORDINARY-LAUNCH-002 — Recover interrupted claims and check selected prerequisites

`ca90b258` defines the recovery rules, `30f385a9` implements them and `1a01c50a`
documents retries. A reviewed member can launch while unrelated work waits.
Every direct and transitive prerequisite must be delivered and included at
the target. Section selections, deferrals and conflicting imports retain
their checks.

New claim journals publish the database, identity file and schema together.
Only a verified claimant can finish an interrupted setup. If identity or
history is uncertain, preserve the journal and reconcile before retrying.
Keep the existing readers and registration proofs when retiring the route.
No migration, new dependency or live activation is required.

The first isolated run retained a failure: the benchmark refused an unmapped
output-directory owner. The full benchmark suite passed on the host. The
isolated retry verified the CLI fingerprint and ran the other 119 tests.
Neither directory ownership nor checkout isolation was relaxed.

## ORDINARY-LAUNCH-001 — Keep reviewed launches valid across base advances

`ff4e81d1` imported Discovery, `bf4f6c39` defined the private Begin contract
and `d4e5c9e2` implemented it. One verified decision covers a fixed set of
members without a time limit. Each member can advance a clean, unregistered
checkout once per turn, then must pass fresh exact checks. A second move
waits. Uncertain writes require readback before retry. Keep prior approval
readers and registration evidence when retiring the route.

`167085d1` reconciled `main` at `9fe72df8` without conflicts. Validation
included disposable Git and Forgejo fixtures, five peer-review fixes and
67 paired checks with the controlled resolver. The Final Push fixture ran
separately because it creates its own evidence sandbox. No exceptions or
deployment. Intended delivery: draft PR to `main`, with verified merge
required for completion. Live admission stays disabled pending native
operator provenance and paired installation qualification.

## PROTECTED-CI-001 — Shared exclusion, guarded refresh and refresh-only completion

The `protected-ci` slice extends the integration coordinator with shared
exclusion at the existing `runtime.reserve_native` boundary for every eligible
caller (hosted merge and refresh, local Initiative and refresh-only turns): a
reservation carries its full-ref domain, a freeze claim excludes overlapping or
unknown-visibility effects in both orders, provably disjoint refs are allowed,
and the exclusion is revalidated before the native call and on the final fence.
The refresh operation right is bound to policy/local authority: optional
`HostedConfig.refresh_right` (default off, omitted when false to preserve legacy
policy digests), `OperatorAuthority.refresh_right` forwarded from the policy by
the operator, and the `LocalClient.submit` check; hosted refresh-only requires
the policy right, and local guarded refresh or refresh-only requires both policy
and authority rights. Every refresh-only ticket carries explicit source-bound
`RefreshAdoption` binding PR identity, reviewed draft/ready state, original
source, expected head, observed base, policy and one reservation generation;
the adopted draft/ready state is rechecked at admission, claim, active steps,
before the refresh reservation, at the native refresh call and before freshness.
The local Initiative route admits guarded refresh and the refresh-only turn;
maintenance reads keep open drafts readable while the merge route keeps its
draft refusal, and maintenance-specific projection/qualification methods are
required without fallback. The refresh-only turn completes in terminal `fresh`
with a `FreshnessResult` or terminal `failed` with a failure digest (releasing
custody so repair states cannot deadlock), never a merge reservation, delivery
or inclusion; native rejection recovery uses the maintenance read. The typed
`ExactCandidateDecision` consumer boundary refuses stale bases and candidates,
late results, unreadable evidence, preemption of a supplied existing run, other
or reference executor runs, reused inputs, changed producers and unknown
versions; durable execution-owner storage and a production producer call path
remain outside this slice.

Session B's first review of `0c7f2833` found one P1 (missing authority binding
for refresh-only and local guarded refresh) and four P2 defects (adoption
bypass through unloaded archives, repair-state deadlock for failed refresh-only
tickets, merge-route read in native rejection recovery, reviewed state not
rechecked after claim). All are fixed in the follow-up gate commit with
regression tests; review also confirmed the shared-exclusion boundary and
maintenance draft read.

Session B's second review of `31a88205` confirmed the authority, adoption and
maintenance closures and found two remaining P2 defects: direct refresh-only
native rejection after a reservation raised `mutation_unresolved` instead of
terminating failed, and the final freshness read ignored a moved head, base or
tested merge oid. The next gate commit adds `record_maintenance_rejection` to
resolve a definite rejection and its refresh reservation into terminal failed
with the proof retained, archives terminal refresh-only failures in the same
controller pass with idempotent archived-terminal handling, rechecks observed
head/base/candidate and the adopted reviewed state, observed base, policy and
pre-refresh head/generation in the final maintenance read before freshness,
and refuses stale adoption on the no-refresh path too; feature spec, README and
this entry match.

Session B's third review of `c431aedf` confirmed both r2 state defects closed
but found that the second same-pass archive append failed the real GitHub
adapter's before-image validation because the controller reused the local
pre-failure snapshot. The next gate commit re-reads the ledger after the
failure commit before archiving, with a before-image-checking fixture covering
failed checks and native rejection; feature spec and this entry match.

Discovery import `132ca082` on `9f17dcef`; implementation and new coverage in
the coordinator modules and the five named test modules. No exceptions or
deployment; no shared CLI or policy-schema edit; no enrollment, producer
adapter, Dagger execution or activation. Intended delivery: supervised draft PR
to `main`, complete at verified merge.

## CI-SUMMARY-RERUN-001 — Accept receipts from earlier attempts of the same run

For the `linux-ci-cutover` follow-up, the required summary job could never
pass after "re-run failed jobs": GitHub keeps the artifacts of the jobs that
did not re-run, so the summary read one partition from the new attempt and
three from the old, and the same-attempt verifier refused them. Runs
49904075227 and 49928416586 on `main` stayed red this way on 2026-12-16,
each after its re-run partition had passed. The operator decided to relax
the rule: a receipt is accepted when its attempt is positive and not greater
than the verifying attempt and every other identity field is equal. INT-019
replaces both halves of INT-002, its same-attempt rule and its rerun clause;
every other refusal is unchanged.

Discovery import `f3a6007f` on `60ea2ec4`; one Build Gate Commit for the
verifier, its tests, the Linux verification contract and this entry.
Validation covers mixed attempts accepted, an attempt beyond the verifying
one refused, the earlier refusals, and the native shard tests. No
exceptions or deployment; the workflow file is unchanged. Intended
delivery: supervised draft PR to `main`, complete at verified merge.

The follow-up `CI-SUMMARY-RERUN-001-R1` came out of Session B's review of
the published head. INT-019 had named only the rerun clause of INT-002 and
now names both halves. The Initiative README's example is corrected: one
shard was re-run and three kept. The contract states what still fails a
re-run partition that did not succeed, and that the hosted-validation shadow
keeps the exact-attempt rule. One two-digit attempt case shows that attempts
compare as numbers. Discovery import `430d1ab0` on the published head
`3527161a`.

Its review `ci-summary-rerun-001-r3` found the Initiative README's summary
row for INT-019 still naming only the rerun clause. `CI-SUMMARY-RERUN-001-R2`
corrects that row. Discovery import `bda8a3c3` on the published head
`06579385`.

## SHARED-LANDING-006 — Decide the origin-outage position within the attempt

For #452, Session B's exact-head review of PR #491 left two notes on the
origin-outage answer. `land` answered an unreadable origin after releasing
the batch lock, reading the position again, so a landing by another poller
in between made the answer name the next member. The answer is now decided
while the lock is held, from the batch record the attempt loaded. The
retention contract says what a closed claim's outage position is: the
cursor past the last member, as the closed state answer gives.

Discovery import `96a80e2e` on `16046854`; one Build Gate Commit for the
helper, its test, the fingerprint and this entry. Validation covers a
landing by another poller right after a failed attempt, the earlier outage
answers, compatibility of the earlier helpers, compilation, scoped typing
against baseline, performance and publication contracts. No exceptions or
deployment. Intended delivery: supervised draft PR to `main`, complete at
verified merge.

## WORKER-PERMISSION-001 — Relay send and the launch decision

For the control-plane `worker-permission` slice, the helper gains
`session-relay send` and two launch-decision hooks. A supervised dispatch
refuses while a saved allow matches `draft-worker-batch build`,
`initiative-auto start` or `initiative-auto resume`, and the end of a grant
removes every matching saved allow, reporting each outcome. The
service-local transport admits exactly two more routes: list saved
permissions, and remove one by ID. The benchmark fingerprint carries the new
helper digest. Test fixtures without a native service read no remembered
allow by default. The OpenCode control plane owns the cycle and its
evidence. Intended delivery: the slice's draft PR to `main`, complete at
verified merge.

## DBSCTR-STACKED-001 — Stacked cycle registration (`--stacked-on`) for GitHub `REBASE` Merge Queue and Forgejo `gitea-mq`

- Added `dbsctrctl begin --stacked-on <parent_cycle>` (`resolve_stacked_parent`, `validate_stacked_on`, `stack_delivery_plan`) so a dependent slice starts immediately on its completed/published parent cycle's validated tip commit without idling `10–25 m` waiting for parent PR merge.
- Records explicit `delivery["stacked_on"]` lineage (`parent_cycle_id`, `parent_slice_id`, `parent_branch`, `parent_head`, `protected_base_branch`, `parent_pull_number`), admits `depends_on` when satisfied by the verified parent cycle, targets `--base <parent_branch>` on GitHub while the parent PR is open (auto-retargeted to the protected base when GitHub Merge Queue lands via `REBASE`), and provides Forgejo + `gitea-mq` stack delivery metadata (`BATCH_MAX=1`, `REBASE`, cumulative protected-base target + `Depends-on: #<pr>` issue dependency, `delete_branch_after_merge: False`).
- Updated `tests/benchmarks/fixtures/cli_workloads.json` `helper_sha256` and added `tests/test_stacked_cycles.py`. Intended delivery: draft PR to `main`.

## SHARED-LANDING-005 — Follow Git's ref file modes and fail closed on unreadable stores

For #452, a second exact-head review of #489 left three corrections.
Git creates a retention ref, and `packed-refs`, as 0666 less the
caller's umask, so under a login shell's 002 the ref is group-writable
for the owner's own group and every later poll held it as unsafe.
World write, a foreign owner or group, an extra link, a symlink and a
directory are still refused. The readiness view and the freeze now
fail when the markers or the batch records cannot be listed, instead
of reading them as empty. An origin outage names the member position
in every land answer and in status. A v1 sealed recovery without an
origin is an accepted boundary and still exits with an error.

Discovery import `375f8be6` on `aaa67ed5`; one Build Gate Commit for
the helper, tests, fingerprint and this entry. Validation covers
disposable Git under umask 002 for a loose and a packed ref, the
remaining refusals, execute-only stores, the outage answers,
compatibility with the earlier v2 helper, compilation, scoped typing
against baseline, performance and publication contracts. No exceptions
or deployment. Intended delivery: supervised draft PR to `main`,
complete at verified merge.

## HANDOFF-RELAY-001 — Route session questions to the relay

For the control-plane `handoff-relay` slice, the DBSCTR delegation handoff
names `/handoff-relay` as the read-only route for session questions. No
lifecycle source, CLI, Cycle Record or authority changes. The OpenCode
control plane owns the cycle and its evidence. Intended delivery: the
slice's draft PR to `main`, complete at verified merge.

## SHARED-LANDING-004 — Keep the tested merge across polls and restarts

For #452, new offline claims use checkpoint v2. Before the first check,
the local Git owner records the current member's exact merge and pins it
with a private ref. Each call observes that commit at most once. Pending
or unreadable evidence leaves it available for a later poll. A different
commit with the same tree and parents cannot qualify it.

Recovery verifies the authorized position even after the batch record
advanced. Incomplete retention holds custody. Keep these records and refs
through fixture retirement, including on rollback: v1 readers reject v2,
and historical v1 claims still recover without pins.

Discovery import `4f83eaef` on `c07d5935`; one Build Gate Commit for
the helper, tests, fingerprint and this entry. Validation covers disposable
Git pruning, interrupted and concurrent polls, sealed recovery, compatibility,
compilation, scoped typing against baseline, performance and publication
contracts. No exceptions or deployment. Intended delivery: supervised
draft PR to `main`, complete at verified merge. Live producer, cross-clone
exclusion and native merge-boundary qualification remain separate.

Reconciled once onto the protected base before publication.
The fingerprint is regenerated from the reconciled CLI, and all
eight gates were re-recorded over the merged helper, fingerprint and
this entry.

An exact-head review before the merge found seven gaps in that
retention. A linked follow-up closes them: one raw Git view for trial,
checks, writer and recovery; a content-hash identity check; refusal of
unsafe loose ref storage; a selection witness against a consistent swap;
fail-closed record stores; an intent that is created, never replaced;
checks over every retained position; and the outage response when the
origin remote cannot be read. Its corrected head was reconciled
once more with main, which had moved, before it was pushed.

## TICKET-JIRA-TERMINAL-001 — Select a Jira terminal outcome by resolution

`b6cef618` imports the approved contract. `4e3350e4` lets Done and Won't Do
share one native Jira status when the consumer approves a resolution ID for
each; the resolution then selects the outcome. Any other resolution or none
on a closed Story refuses the read. Separate terminal statuses keep the
resolution as a consistency check only, and existing readers are unchanged
when no binding is supplied.

An exact-head review of the published draft found that duplicate open status
IDs passed beside a shared terminal status, that one malformed resolution
leaked a `KeyError`, and that the binding order was not enforced. `c1655b1a`
corrects the contract text and `d0011f67` validates the whole map before any
read, keeps the base refusal for a shared status without a binding, and
enforces the ordered binding.

All 660 affected tests passed locally, including 53 new cases. Isolated
capture covered 657; the three tests that start their own sandbox passed
on the host. Compilation and scoped typing passed for the changed files.
No exceptions or deployment. Rollback restores the earlier refusal without
changing pending work. Intended delivery: draft PR into `main`, completed at
verified merge.

## SHARED-LANDING-003 — Hold an unreadable remote and require owner-only claimed records

Follow-up to the merged offline frozen batch claim, on `main` (`9b860275`).
Two hardening corrections, each confirmed failing before the change:

- A failed fetch no longer reads as a changed member. Only `git ls-remote`
  confirming a deleted or moved source invalidates the claim. An unreadable
  remote, a failed `main` fetch or a local fetch fault returns `unavailable`
  with reason `fetch_failed` and holds the same member: nothing is closed,
  stored, moved or released, before or after the evidence call.
- A schema-3 batch record must pass the claim store's strict owner-only
  reader. A record with group or other permission bits, or one linked
  elsewhere, is refused as `batch metadata is unsafe` without touching
  custody. Unclaimed schema-1 and schema-2 records keep their previous reader.

Validation: 10 batch tests, 62 performance tests with the refreshed benchmark
fingerprint, 103 publication and instruction checks (one existing skip),
compilation and scoped typing with no new diagnostics, all on the committed
tree. No gate exceptions,
installation, provider call, live landing or publication. The hold persists
nothing new; rollback restores the previous commit and no record is migrated.
Intended delivery is a draft PR into `main`, with completion at verified merge.
## BASE-REFRESH-CHAIN-001 — Verify consecutive clean target updates

`2243a6f4` defines the [history proof](features/draft-merge-completion.md#consecutive-clean-base-updates).
`b853de03` checks each of 2–32 refreshes and the direct union before crediting
the frozen publication. Disposable Git tests cover changed intermediate trees,
reverted edits, wrong parents, stale approvals and interrupted completion.
Competing identical requests recorded one receipt. Older readers refused
the new proof; qualify consumers before use and retain a compatible reader
on rollback. Source only, no gate exceptions. Intended delivery: draft PR
to `main` with completion at verified merge.

Independent review of the first candidate found five defects. `fc803a04`
binds completion to the stored observation whatever route is claimed, keeps
a landing with another tree pending, stages observations outside receipt
custody, limits the legacy `--post-delivery` retry to version 1 receipts and
refuses an observation time outside its publication and recording. Version 1
receipts keep their earlier writer.

A second review found five more defects. `b287b174` checks a cited
observation when present and validates the proof's commit count.
It publishes observations by one atomic no-replace rename, repeats
the directory sync on the exact retry, reports a landing with more parents as
pending, and aligns the legacy status reader with the time check and frozen
publication digest.

Third review: `a0902fef` requires one ready v2 observation for every external
publication completion. Both status views and recovery reject missing or
conflicting evidence, a substituted v1 digest and out-of-order timestamps.
All 18 existing external completions read back unchanged.

Fourth review: `b69ab56c` exercises the enrolled policy through a durable
append. `05ad5115` checks linked coordinator outcomes, rejects extra
follow-up commits beyond the native head and preserves the frozen PR URL
when GitHub returns different repository capitalization.

Scope amendment, approved after the relay source landed. `7875df4f` adds
`base_refresh_segments` for a line that mixes clean target refreshes with
linked follow-up source, as when the provider refreshes a draft, a follow-up
cycle records its correction on that refreshed head and the provider
refreshes again. Git alone proves each refresh, and a head that a linked
follow-up claims must be that follow-up's recorded source. The stored
observation carries the
[segment list](features/draft-merge-completion.md#refresh-and-follow-up-segments)
and is validated offline. The four earlier proofs are unchanged.

Reconciled with `main` (`0ef38004`) after #481, #482, #483, #484 and #485: both
sides' entries are kept, and the benchmark helper fingerprint is regenerated
from the merged CLI.

Independent review of the published candidate found six defects in the
segment proof and the follow-up walk. `7cfdc867` ties every imported base to
the protected line the landing's first parent ends, requires each run of
consecutive refreshes to equal its direct merge, keeps an unsupported landing
and an unretained linked commit pending instead of erroring, ends the
follow-up walk exactly at the pinned head within its budget and stops there,
and counts follow-up commits offline. The claimed-head rule governs the
segment proof alone.

A second review found one remaining defect: the walk took a whole follow-up
record after checking its bound only before, so a last record could cross
1,024 commits and still end at the pinned head. `f2f3f747` takes a record only
when it fits the remaining budget, and every append now checks a verified
observation's commit count against its proof, on the historical route as well.
## GITHUB-PROTECTION-READER-001 — Separate the pilot's verifier from its PR/merge writer

Critical-risk Python and Security source for the personal GitHub pilot, from
the approved Discovery contract (INT-033–035). A local coordinator can hold two
credentials: a non-administrative PR/merge writer and a GET-only verifier
([feature](features/github-protection-reader.md)). Repository identity, effective
rules, classic protection, collaborator permissions and CodeQL default setup are
read only through the verifier. Each policy observation resolves both identities
independently, requires the enrolled human, proves the writer refused on a route
the verifier just read, and compares the unchanged guard digest with enrollment;
any other outcome holds. The pilot is selected only by runtime recipe schema 7,
whose controller runs in a transient user service holding both role credentials
and never falls back to the ambient account login. Without a verifier every
request and digest is unchanged; hosted Actions and Forgejo paths are untouched.

Validation: 153 adapter and custody tests under evidence isolation, 79
consumer-service tests on the host including a real transient user unit with inert
credentials, the full suite in four shards (9,621 passed, 93 skipped, 11 failed:
ten Bun and uv environment failures that fail identically on `9b860275`, and one
parallel-load failure that passes alone), compilation and scoped typing with no
new diagnostics. No Gate Exceptions. Source only: no credential, deployment,
enrollment, publication or merge happens here; paired host qualification, real
credential provisioning and the pilot Start remain separate decisions. Intended
delivery is a draft PR into `main`, after one reconciliation at its landing turn.

Independent review of the published candidate found four defects. `361cddaa`
lets an ordinary GitHub Begin preflight reach its first account lookup without
loading the coordinator package, reads repository identity through the
verifier, and lets only a missing recipe, a valid recipe without credentials,
or a readable earlier-schema recipe with an unrelated validation error select
the ambient account login; any schema 7 document is a retained selection. `ceae4efb` states rollback as an explicit
replacement with the prior valid recipe.

A second review found one defect left: a retained schema 7 recipe without its
credentials key still selected the ambient account login in the coordinator's
selector, while the recipe reader and the managed runtime refuse that document.
`9d44cac3` counts any schema 7 document as a retained selection.

## Service qualification after restart

A completed Deploy or Operate record identifies one service activation.
After a restart, keep that record and use the
[consumer plan](../../initiatives/lifecycle-tooling-reconciliation/CONSUMER-OPERATE.plan.json)
in a new approved online cycle. Record both gates against the new activation.
Completion must recheck it within five minutes; if a binding expires, capture
fresh evidence before completing. Keep the host observations private.

On RHEL, the installed controller matched the reviewed checksum and mode
(`0755`) after scoped managed rollout, and the sandboxed validator received
`EPERM` on Unix socket creation. Both completion observations matched the same
live service activation (superseding `#443` after host restart and controller
update).

## SESSION-RELAY-001 — Recover handoffs without waking a peer twice

`0c42323b` imports the approved scope. `7d2c644d` defines the
[handoff proofs](features/session-relay.md); `38ef8139` adds the private
journal and read-only `session-relay` commands. `6c1e4a63` reconciles
#445. `65b9d92c` checks the Begin receipt, keeps search gaps across pages
and verifies replies oldest first so a later result cannot replace the first.

`467c495e` records recovery checks and `f14af697` clarifies the integrated
contract. After independent review, `b32db977` keeps open questions visible,
rejects older results and rechecks the journal before sending a summary.
`d33c2494` reconciles #478. `faab4432` prevents a competing scan from
stranding the summary. Status now rejects a cursor if the answers change.
Restart without `--offset` to see the current decisions.
`5cbcfd7e` checkpoints long histories, holds malformed replies for recheck
and uses the launcher's writer identity to find assigned sessions.
`6131ae63` waits for unfinished replies and checks for newer answers after
an interruption. Restart a paged assignment search if its writer changes.
`ce1aa211` prevents an older read from clearing or restoring a newer hold.
`3d0c60fc` reconciles #479. `5735b5c5` checks every recipient for a hold
before reserving or sending the return, including peers still in the queue.
`8ebd61b4` keeps a late busy check from blocking a newer send and requires
proof that each request reached its queue or session before the return.
`693cc471` rechecks the service and session after reading delivery evidence
so a restart or checkout move cannot confirm the wrong handoff.
`8eca75ed` verifies both ends after checking availability. A change
detected before reservation leaves the wake available for recovery.

Controlled tests covered lost replies, competing resumes, changed roles,
unavailable workers and disconnected callers. A return grants no authority.
On rollback, stop sends and retain claims and evidence for readback. Native
permission and live two-host qualification belong to the later slices.

Reconciled with `main` (`c07d5935`) after #480, #481 and #484 in
`SESSION-RELAY-001-R1`: one merge, one conflict resolved by hand in the
benchmark helper fingerprint, regenerated from the merged CLI.

## Recover runtime gates after an interrupted feature publication

`final-push --recover-published-runtime HEAD` can close an already-published
follow-up after fresh, isolated Deploy/Operate checks at its exact recorded tip.
Keep the original evidence and PR state. A newer default still needs its own CI.
The [recovery procedure](features/published-feature-followup.md#recover-an-already-published-runtime-qualification)
describes how to preserve the installed checksum. Source-only change.

## SHARED-LANDING-002 — Guard recovery, failed-gate drift and schema-3 metadata

Reconciled cleanly with `#476` on `main` (`e87b4564`) in `SHARED-LANDING-002-R2`.

Follow-up after independent review of the merged offline frozen-batch-claim
implementation on `main` (`53be5bba`). Fixes four contract violations and two
hardening gaps, each covered by red-first regression tests:

- Verify exclusive marker ownership before settling pending intents or
  unresolved authorizations.
- Recheck ownership and drift after a failed evidence decision so stale
  surroundings invalidate instead of blaming the member, and lost markers hold.
- Invalidate cleanly as `member_changed` when a frozen source branch is deleted
  from `origin` instead of crashing on `git fetch`.
- Enforce closed schema-3 fields, duplicate-key rejection and the 1 MiB record
  bound in `load_batch`.
- Report orphaned `.drained` seals and unresolved authorizations as `unsettled`
  in `batch_claim_status` and `batch_claim_require_settled`, and fail closed on
  unreadable cycle records in `batch_claim_view`.

No gate exceptions, installation, provider call, live landing or publication.
Rollback restores the previous commit; no record is migrated. Intended delivery
is a draft PR into `main`, with completion at verified merge.
## WORKER-CONTINUATION-001 — Resume the original worker after a lost reply

`97b8dae5` imports the reviewed scope; `22f8b71a` defines the recovery
proofs. `4d016df9` binds disjoint assignments to one approved recipe and
checks the exact native message, feature ref and PR before recording an
outcome. Expired or revoked grants can still reconcile issued effects.
Only verified protected delivery releases dependent work. Older recipes
stay serial. Live multi-session launch still requires native permission.

`01d9610f` reconciles #473. `628d7469` verifies consumed messages on
the exact session route. `71c9e694` checks the authenticated GitHub actor
and selects the enabled route by native ID. `32c26f26` keeps separate
grants serial across target branches and rechecks expiry after Git resolves
the push URL. Auto verifies the frozen PR through Cycle Record completion.
A promoted or merged draft can release its slot after checkout retirement
only when the retained registration, publication and native PR agree.
`1ab43761` restores direct external completion retries without a publication
snapshot. Published cycles still require the snapshot and matching merge proof.

Validation covered 650 reconciliation cases, 440 integration cases, eight
host-run publication and launch cases, and 124 instruction and publication
checks. The final reader change passed 260 isolated and 59 host-run tests,
including interrupted retries and conflicting receipts. Fresh processes
recovered both fixture workers without duplicate effects. The benchmark
fingerprint matched. Scoped typing found no new diagnostics.
No gate exceptions or deployment. On rollback, stop new effects and
retain journals, claims and receipts for a compatible reader.
Intended delivery: draft PR into `main`, completed at verified merge.

## SHARED-LANDING-001-R1 — Recheck custody before each landing

Follow-up on draft #473 after #471, #472, #474 and #470 landed; the
reconciliation merge `fa24e637` is the first commit. Three corrections keep
the implementation inside its approved contract, each confirmed failing before
the change. Records of one exact source head count as one delivery only while
they agree on what admission reads; a disagreeing pair is refused and left out
of the next-claim view. Exclusive ownership of the worktree and every marker is
rechecked before an effect, so a lost, corrupt or foreign marker holds the next
member without evidence or a ref move. Base, tip, frozen heads and eligibility
are checked again after the evidence call, so a change during that wait
invalidates the claim before anything is authorized.

Validation: batch group, publication and instruction checks, the benchmark
fingerprint and scoped typing on the committed tree; the full helper suite
(260 tests, 122 subtests) on a tree identical in every file but this entry.
No gate exceptions or deployment; no installation, provider call, live landing
or publication. No record is migrated; rollback restores the previous Gate
Commit. Intended delivery is the same draft PR into `main`, with completion at
verified merge.

## TICKET-JIRA-READBACK-001 — Compare one mapped Jira Story offline

`7af9ec64` imports the approved contract. `13bb985f` lets the planner detect
title, body and status drift from synthetic Jira v3 responses. Ambiguous
workflow IDs and inconsistent closure refuse the read. One observation
cannot prove coverage or delivery.

All 607 affected tests passed locally, including 59 new cases. Isolated
capture covered 604; the three tests that start their own sandbox passed
on the host. Compilation and scoped typing passed for the changed files.
No exceptions or deployment. Rollback removes the reader without changing
pending work. Intended delivery: draft PR into `main`, completed at verified
merge.

## TICKET-JIRA-CONTENT-001 — Preserve Story progress in Jira

`ba84f1f6` imports the approved contract. `4f069967` preserves literal checklist
rows under Progress through offline Jira encoding and readback. Edited or
missing rows cannot confirm a pending write. Verified delivery still comes
from saved evidence.

All 548 affected tests passed, including generated round trips and lost-reply
recovery. Compilation and scoped typing passed. No exceptions or deployment.
Rollback restores the earlier refusal and retains pending work. Intended
delivery: draft PR into `main`, completed at verified merge.

## TICKET-GUARDED-UPKEEP-001 — Resume Story updates without duplicates

Gate Commit `5c372f37` journals each approved Story change before dispatch and
verifies its native result before advancing. `75c208aa` rechecks the completion
comment and delivery proof after a lost close reply. All 510 affected tests
and scoped typing passed with synthetic adapters, real Git and SQLite.
No gate exceptions or deployment. The writer defaults off. On rollback, keep
it disabled and retain unresolved claims for a compatible reader. Intended
delivery is a draft PR into `main`, with completion at verified merge.

## SHARED-LANDING-001 — Land a frozen local batch once, in order

The existing local batch owner can freeze 1–32 completed sources and land one
tested merge at a time on its own ref. An injected offline gate must echo the
exact candidate; stale evidence waits and a confirmed failure closes the claim
with the proven prefix retained. Recovery reconciles each sealed intent once
from its matching authorization and never replays the writer. Ordinary
integration, finalization and publication refuse claimed custody until the
claim is closed. Batch schema 3 keeps schemas 1 and 2, unclaimed preview,
recovery and composition unchanged.

One Gate Commit carries the protocol, its interruption fixture and the
repinned CLI benchmark. Validation: 260 helper tests with 122 subtests,
102 publication and instruction checks, 62 performance regressions, and
scoped typing with no new findings. No gate exceptions, installation,
provider call, live landing or publication. Rollback removes the protocol;
no record is migrated. Intended delivery is a draft PR into `main`; completion
requires verified merge.

## TICKET-ENROLLMENT-001-R1 — Restore the CLI benchmark smoke test

The event hook changed the helper digest, so the smoke test on #471 stopped
before running its workloads. Gate Commit `d4ce9ac3` pins the reviewed helper
while preserving the workloads and expected output. All 62 performance tests
passed on Python 3.14. No gate exceptions or deployment. Update draft #471
for verified merge into `main`; revert the pin with the hook on rollback.

## TICKET-ENROLLMENT-001 — Preview enrolled lifecycle events

Gate Commit `d2587037` checks enrolled issue bindings and pinned source before
passing saved lifecycle facts to the offline planner. The source harness
exercises the successful post-lock Gate Commit boundary without changing
continuous validation. Validation covers 22 synthetic preview cases and scoped
typing. No gate exceptions, live tracker access, or deployment. Removing the
preview and its call site requires no migration. Intended delivery is a draft
PR into `main`, with completion at verified merge.

## TICKET-RECONCILE-001 — Preview Story reconciliation offline

Plan deterministic Story proposals from projected lifecycle, issue coverage,
and sprint facts. Preserve closed Stories and hold ambiguous coverage or an
uncertain prior effect. Gate Commit `4e021d72` adds the planner and 25 synthetic
cases; 357 affected tests and scoped typing passed. No gate exceptions or
deployment. Rollback removes unused source without migrating any records.
Intended delivery is a draft PR into `main`; completion requires verified merge.

## GitHub Discovery link/read — Verify exact public issue identity

Add a separate typed Discovery receipt and an offline-qualified, default-off
public issue read. Require exact receipt and native identity before accepting
an issue link. The 383-case focused suite covers synthetic authority, the
two-GET public transport, and malformed or mismatched responses. No issue
writes, production routing, installation, or live receipt issuance.

## GitHub issue inventory — Separate PRs from the issue budget

Keep the GitHub all-state scan bounded while counting only issues against the
issue budget. Incomplete or ambiguous listings still hold before create.
Forgejo limits are unchanged. The offline create coordinator prevents replay
within one journal, not across independent owners. This source-only change
does not adopt existing issues or enable live routing or writes.

## LOCAL-COMPOSITION-001 — Recover exact local batches without replay

- Pin local apply to its ordered preview and preserve the batch lock until the
  exact Git ref writer has exited. Recovery records only the sealed result.
- Validation covers disposable CLI interruptions, refusal controls, lifecycle
  tests, and the checksum-pinned benchmark. Intended target is a source-only
  draft PR into `main`. No release, activation, or deployment.

- CI follow-up: detect detached trial conflicts from the unmerged Git index,
  independent of the output stream. Preserve bounded diagnostics and ref
  writer custody. Validate stdout-only conflict and unrelated-error refusal.

## offline-issue-create — Qualify issue creation offline

Exercise GitHub and Forgejo issue creation and bounded marker reconciliation
through loopback. Do not retry an uncertain POST or enable description writes
or live routing. The two-file feature Gate Commit is `9e42ea7c`.
Local validation passed 317 focused tests and scoped typing. Intended delivery
is a draft PR into `main`. No release or deployment.

## ORDINARY-BEGIN-RESTART-001

- Compose ordinary Begin with a pinned private restart selection, with status-only
  reporting and no fallback when retained Discovery authority is unavailable.
- Validate against disposable native registration and reuse tests. Source only.
  Startup and managed rollout are not enabled. Target: a standalone draft PR.

## WIRE-OVERLAP-BASE-001 — Refresh offline evidence onto current main

- Preserve the tracker changelog and both wire-overlap records. The Initiative
  manifest and INT-014 stay byte-identical to the prior draft.
- Revalidate affected offline checks on the reconciled tree. No deployment,
  gate exceptions, or native OpenCode qualification.
- Intended delivery is a fast-forward update to existing draft PR #446.

## WIRE-OVERLAP-FORMAT-001 — Preserve Initiative manifest formatting

- Restore compact entries without changing INT-014, its slice, or its release
  group. The parsed manifest is unchanged from the published PR head.
- Verify the corrected manifest and affected offline checks. Discovery import
  `d1d8d930`. No deployment or gate exceptions.
- Intended delivery is an update to draft PR #446. Native OpenCode
  qualification is unchanged.

## WIRE-OVERLAP-OFFLINE-001 — Offline worker overlap evidence

- Exercise the DBSCTR batch and writer through a local protocol double. Prove
  disjoint fixture overlap and recover the original activation after a lost reply.
- Scoped regression, disclosure, and lifecycle checks pass. Discovery import
  `bde43e94` and test commit `1c5450ea`. No gate exceptions or deployment.
- Intended delivery is a draft pull request targeting `main`. Native OpenCode
  execution and concurrency remain unqualified.

## offline-tracker-readback — Qualify issue readback

Add source-only Jira, GitHub and Forgejo readback and a default-off Forgejo
GET-only proof. The eleven-file feature Gate Commit is `af87f968`.
Local validation passed 293 focused tests, including the public-tree check,
and scoped typing passed. The historical one-shot proof does not enable
writes, boards or production routing. Intended delivery is a draft PR into
`main`; no release or deployment.

## DISCOVERY-APPROVAL-REUSE-FOLLOWUP-001

Include Discovery approval reuse in the parity manifest's expected ready slices.

## DISCOVERY-APPROVAL-REUSE-001 — Reuse approved Discovery scope

- Accept a retained operator approval during a fresh ordinary local or Draft PR
  launch when the user opts in and the exact committed scope still matches.
- Keep the current comparison-base proof, normal validation and separate
  delivery authorities. Preserve derived provenance in the Cycle Record.

## First-consumer service qualification

The [consumer plan](../../initiatives/lifecycle-tooling-reconciliation/CONSUMER-OPERATE.plan.json)
checks the installed helper against the Git checksum at Deploy. At Operate,
the validator must be denied Unix sockets while the controller observes the
same service activation. Completion rechecks that activation within five
minutes. The target bindings and rollback receipt stay with the owner.

The same-PR requalification includes the incoming PR-review guidance and
its tests. A replacement head requires fresh hosted CI and merge approval.

## offline-tracker-review-current-base — Reconcile the tracker draft

Reconcile draft PR #434 with `main` at `2976fe30` in Gate Commit
`b3d37af3`. The 12-file fake-tracker feature diff is unchanged. Local
validation passed 374 tests, including the public-tree check, and scoped
typing passed. Delivery targets the existing draft. No release or deployment
is part of this cycle.

## offline-tracker-review — Qualify offline tracker upkeep

Bind approved tracker descriptions to committed source and exercise guarded
updates, replay, and issue and board capability selection with fake adapters.
Local validation passed 374 tests, including the public-tree check. Scoped
typing passed. The feature Gate Commit is `f9e2f778`. Delivery is a draft PR
targeting `main`. This cycle has no release or deployment.

## Offline engineering ticket upkeep

- Defined Discovery-approved description ownership and added a source-only
  coordinator with synthetic reconciliation, fallback, and capacity evidence.

## EVIDENCE-HOST-OBSERVATION-001 — Verify systemd service activation

An approved evidence gate can name one local systemd user service. The
controller checks its activation around validation and again for runtime
reuse; the validator's socket isolation is unchanged.

## EVIDENCE-HOST-OWNER-BASE-004 — Refresh after helper inspection update

Reconcile PR #418 with `main` after #420. The evidence backend and host
ownership check are unchanged.

## EVIDENCE-HOST-OWNER-BASE-003 — Refresh after Forgejo CI confinement

Reconcile PR #418 with `main` after #419 and preserve both changelog
histories. The host ownership check is unchanged.

## EVIDENCE-HOST-OWNER-BASE-002 — Refresh after GitHub recipe tooling

Reconcile PR #418 with `main` after #421. Keep both changelog histories
and the existing host ownership check.

## EVIDENCE-HOST-OWNER-BASE-001 — Refresh sandbox ownership PR

Reconcile PR #418 with the updated validation runner on `main`. The
host ownership check and its documentation are unchanged.

## EVIDENCE-HOST-OWNER-001 — Document sandbox ownership checks

The lifecycle profile distinguishes the host launcher’s root-ownership
check from the overflow UID visible inside the evidence namespace.

## FORGEJO-CI-ONE-CORE-REFRESH-001 — Reconcile the recipe tooling landing

Keep both source changes and validate the combined initiative assertions and
worker and recipe tests before updating the existing pull request.

## FORGEJO-CI-ONE-CORE-001 — Confine the workstation CI worker

The managed Forgejo producer verifies a singleton CPU mask and an inherited
affinity-change denial before executing the committed validation command.
Worker tests exercise the serial unittest command and its child. Missing
confinement leaves validation unavailable. Source delivery targets a draft PR;
installed producer identity and consumer enrollment require separate evidence.

## GITHUB-RECIPE-TOOLING-001 — Author and preview a private pilot recipe

`initiative-auto recipe-author` validates the local checkout and its committed
policy, manifest and plans before installing an owner-only recipe.
`recipe-preview` reports its Start digest and eligible actors offline. A
conflicting existing recipe is preserved. Offline Git and CLI tests cover
success and refusal. Draft delivery targets `main`; no pilot enrollment or
grant is created.

## RECORDED-EVIDENCE-INVOCATION-001 — Retain approved pytest arguments

New evidence for exact approved invocations uses the plan's privacy-filtered
projection against the captured commit. Unmatched commands retain generic
sanitization, and existing evidence is unchanged.

## EVIDENCE-PLATFORM-DIAGNOSTIC-001 — Diagnose unsupported evidence capture

`record-evidence` reports its Linux checkout isolation requirement before
looking up a cycle or starting capture on non-Linux hosts. Manifest
validation through `initiative-check` remains available on macOS.

## EVIDENCE-AUTHORITY-LABELS-001 — Admit structured authority labels

Evidence plans and `record-evidence --authority` accept long labels built
from bounded words separated by hyphens or underscores. Known secret
patterns still fail, diagnostics name the rejecting rule without quoting
the input, and capture still requires the exact approved label.

## DRAFT-MERGE-GUIDANCE-BASE-002 — Retain advanced-base follow-up support

Reconcile draft PR #413 after #410. Preserve the advanced-base template
checks and route-specific merge guidance, and pin the combined helper for
CLI benchmark validation.

## DRAFT-MERGE-GUIDANCE-BASE-001 — Refresh the tested base

Reconcile draft PR #413 with `main` after #412. The merge guidance is
unchanged. Validate the combined publication and continuous-validation
paths before rerunning required GitHub CI on the refreshed base.

## DRAFT-MERGE-GUIDANCE-001 — Show the next merge-observation command

Final Push prints a read-only preview command on stderr after successful
draft publication. Ordinary drafts use `--post-delivery`; cycles awaiting
verified merge use the explicit cycle ID without it. Both ask for the
actual GitHub head and merge commit. With no active cycle, Final Push points
to `status --cycle-id ID --json`. Source-only draft PR.

## FOLLOWUP-ADVANCED-BASE-001-R3 — Reconcile with the continuous-validation VM runner

Merged `main` at `32a586fc` (#412) into draft PR #410 without conflicts; the
helper and its benchmark pin are unchanged. Recorded evidence is the template
subset with the pin check. Directly, the incoming continuous-validation suites
passed except `test_continuous_validation_generation.py`, which fails the same
way on clean `main` on this host because its Python 3.14 `venv --copies` step
fails there; native CI runs it. Source-only update to draft PR #410.

## FOLLOWUP-ADVANCED-BASE-001-R2 — Reconcile with #404 and #409

Merged `main` at `28651c3c` (#404) without conflicts, then at `fbf47e04` (#409)
after Final Push found another advance, keeping both changelog entries and
repinning the CLI benchmark to the combined helper. Recorded evidence is the
template subset with the pin check. The continuous-validation suites (156) and
the follow-up, reconciliation, Initiative approval, plain follow-up, Worktrunk
registration and performance suites (254) passed directly. Inside the evidence
sandbox root-owned parents appear as an unmapped user, so the
continuous-validation private-directory check fails there (failed record kept).
Source-only update to draft PR #410.

## FOLLOWUP-ADVANCED-BASE-001-R1 — Reconcile with the follow-up landing fix

Merged `main` at `99b47f09` (#406) into draft PR #410, keeping both changelog
entries. The CLI benchmark pins the combined helper. The follow-up,
reconciliation, post-delivery receipt and performance suites passed directly;
recorded evidence is the sandbox-safe template subset with the pin check.
Source-only update to draft PR #410.

## FOLLOWUP-ADVANCED-BASE-001 — Verify the template after the default advances

PR #407 accepted a staged follow-up merge only when it equalled the default
observed at registration, but `reconcile-target --mode prepare` merges the
current default. Once the default advanced, the template stayed
`merge_in_progress` and no evidence could be recorded. The template is now also
accepted when MERGE_HEAD is this cycle's completed, live-state-matching
prepared reconciliation target (`parents == [HEAD, MERGE_HEAD]`) that descends
from the observed default. Mismatched, manual, foreign and non-follow-up merges
keep `merge_in_progress`; template byte checks are unchanged. Known #407 limit
(`recorded_target_not_descended`) remains. Source-only draft PR into `main`;
managed installation is a separate action.

## LIFECYCLE-CLI-DIAGNOSTICS-BASE-001 — Refresh the tested base

Reconcile draft PR #409 with `main` after #404. No conflicts or changes to
the CLI fix. Validate the combined Begin and continuous-validation paths;
required GitHub CI reruns against the refreshed base.

## LIFECYCLE-CLI-DIAGNOSTICS-COMPAT-001 — Exercise stale plan preflight

Run the stale-plan test through preflight so it reaches the plan digest
comparison without requiring a launch digest. Preserve current `main` receipt
behavior and pin the combined helper for CLI benchmark validation. Source-only
follow-up to draft PR #409.

## LIFECYCLE-CLI-DIAGNOSTICS-001 — Clarify Begin and timeout errors

`record-evidence --timeout` shows the inclusive 1–600 second range.
Begin identifies missing and malformed registration pins by option name.
`begin --json` explicitly selects the existing single-object stdout result;
approval notices stay on stderr and preflight digests keep their existing
shape. Regression checks cover parsing and registration routes. Source-only
draft PR; managed rollout is separate.

## FOLLOWUP-LANDING-003 — Reconcile receipt and amendment evidence

Retain the receipt ancestry fix alongside #408's amendment evidence checks.
The benchmark fixture pins the combined helper bytes. Source-only update to
draft PR #406.

## FOLLOWUP-LANDING-002 — Reconcile the receipt fix with `main`

Preserve the declared-evidence preview and the follow-up template checks in
the receipt fix. The CLI benchmark now pins the combined helper. Validation
covers receipt ancestry, template provenance, declared invocations and the
benchmark pin. Source-only update to draft PR #406.

## FOLLOWUP-LANDING-001 — Verify follow-up receipts against the protected base

A completed follow-up can record an exact-tree landing even when its published
feature prefix was never on the protected branch. Preview and append use the
registered PR and its observed protected base to check landing ancestry. The
original cycle still owns only its recorded commits. Real-Git receipt tests
cover a final follow-up, an earlier substantive delivery on the same PR, and
an unrelated landing base. Source-only draft PR to `main`; no record migration
or installed helper change.

## AMENDMENT-EVIDENCE-COMPAT-001 — Update evidence reuse fixture

The evidence-reuse regression now calls the shared amendment test helper
with its current signature. Validated the originally failing test and
the reconciled benchmark helper pin. Source-only follow-up to PR #408.

## AMENDMENT-EVIDENCE-001 — Qualify selective amendment reuse

Approved amendments to committed Discovery documents now have regression
coverage for editorial, semantic, and validation-input changes. Equivalent
bindings retain their original evidence IDs; a changed requirement or input
requires revalidation of its dependency closure without discarding unrelated
evidence. The reuse rules are unchanged. Stale-profile diagnostics name
`dbsctrctl update-plan --plan <plan>`. Source-only draft PR.

## FOLLOWUP-BASE-EVIDENCE-001-R1 — Repin the CLI benchmark helper digest

CI repair 1 for PR #407: the CLI benchmark oracle pins the helper's SHA-256, so the
smoke cohort reported `helper_oracle_unavailable` after the template provenance
fix. `tests/benchmarks/fixtures/cli_workloads.json` now pins the merged helper;
`tests/test_python_performance.py` passes directly (62 passed). The evidence
sandbox cannot run the smoke cohort, so recorded evidence is a pin-equality check;
native CI runs the suite. Follow-up draft PR update; installation is separate.

## FOLLOWUP-BASE-EVIDENCE-001 — Verify the root template during a follow-up base merge

A follow-up cycle's prepared default merge left `.env.template` provenance as
`merge_in_progress`, so every evidence capture failed and the base update could
not pass a gate. When the cycle is a follow-up and the pending parent equals its
recorded observed default, the template is now accepted if index and working
bytes equal the template blob of that default or the recorded upstream. Other
parents, symlinks, changed bytes and non-follow-up merges keep their causes.
Regressions cover unchanged, base-changed, unrelated-parent and non-follow-up
cases. Known limit: a follow-up registered with a Discovery import commit
still reports `recorded_target_not_descended`. Source-only draft PR into
`main`; managed installation is a separate action.

## EVIDENCE-INVOCATION-001 — Preview declared test commands

`evidence-plan` shows a bounded, privacy-filtered argv for declared gates.
Known Python/pytest arguments and committed input selectors stay visible;
ambiguous arguments and private values are withheld. Exact execution still
requires the approved declaration. A synthetic nested pytest project passed
both directly and through evidence capture with the same configuration and
`--confcutdir`. Source-only draft PR; managed rollout is separate.

## RECONCILIATION-COMPAT-001 — Keep explicit-path merge commits

Ordinary merges still use the full staged-path check at Gate Commit.
Only a merge prepared by `reconcile-target` can omit inherited paths,
and it requires fresh Review/Integrate evidence. External-completion
regressions cover both routes and reject a recorded secondary parent
outside the actual squash base. Plain and Initiative follow-up fixtures
also verify recovery after the default branch advances. Source-only
follow-up on draft PR #403.

## RECONCILIATION-OWNERSHIP-001 — Attribute inherited merge paths

`reconcile-target` recognizes its prepared merge, reports the exact parents
and conflict paths, and summarizes large staged inventories (`--details`
shows the bounded list). Review/Integrate evidence binds the resolved tree
and both parents. Gate Commit and draft delivery use the same Git proof:
inherited paths need no explicit arguments; resolutions and other edits do.
Delivery skips inherited DVC pointers and rechecks approved, declared file
objects on the selected remote without requiring an upload. Directory closure
remains unverified. Regression coverage includes native Git reconciliation,
external completion, and the pinned DVC runtime with a disposable local remote.
Source-only draft PR into `main`; managed installation is a separate action.

## EVIDENCE-SANDBOX-DIAGNOSTICS-001 — Name why evidence output is withheld

The first Linux consumer could not tell why an environment manager failed as
an evidence authority: every withheld output carried the reason
`unclassified`, and a program the sandbox could not find left no explanation.
`record-evidence` records the first matching rule (`secret_pattern`,
`high_entropy`, `url`, `absolute_path`, `control_character`, `line_format`;
`non_utf8` stays) and names a missing program with the reason
`program_unavailable` and a bounded notice, with its exit status unchanged.
The isolation contract and the `dbsctr` skill state the sandbox rules: a
read-only host view, no network, writable scratch only under `TMPDIR`, no
ignored files, an absolute program path and no-cache options. Which output is
withheld or retained, admission, isolation and earlier records do not change.
Validation covers every reason and its order in-process, red then green
against the base helper, an end-to-end missing-program fixture, publication
and instruction checks, and a compatibility program over 77 corpus decisions.
Source-only draft PR into `main`; rollout stays with the foundation pin route.

## FORGEJO-OWNER-PROVIDER-001 — Add the managed Forgejo owner provider

The consumer controller can use a byte-pinned provider to read Forgejo Git
objects, publish the claimed branch and pull request, and request a protected
merge. The provider rechecks branch protection, uses pinned SSH trust to
request an exact receive-guard grant, and retains the guard's HTTP 409 refusal
in private custody. Existing consumers using another provider keep their
recipe and enrollment digest. Validation covers the bridge, local Git
transport, credential handoff, grant and refusal paths. Source-only draft PR
into `main`; managed installation and qualification belong to later slices.

## EVIDENCE-PRIVATE-PATH-004 — Keep path safety unconditional in capture

The previous follow-up dropped a safety check while removing the content
heuristics: an index entry with an empty, `.`, `..` or `.git` path component
was no longer refused before capture. Automated code-scanning review caught it
before merge. Plain Git refuses to store such entries, so reaching the loop
required a hand-crafted index, but the check exists on `main` and the
completion contract says path safety is unchanged. This follow-up restores it
as an unconditional guard ahead of the private-path logic, so the
tracked-removal exemption can never reach an unsafe component, and documents
it in the isolation contract. No gate exception. Evidence: eight crafted
index-entry fixtures fail on the regressed published helper and pass on the
candidate; the recorded compatibility check now feeds the same entries to the
capture in every run; unrelated refusals keep their exact text and the helper
diff stays in eight regions. The end-to-end sandbox fixtures run in required
CI. Source-only draft PR update: no installation follows. Intended Final
Push: update draft pull request #397 into `main`.

## EVIDENCE-PRIVATE-PATH-003 — Keep present key-suffix files refused

A second automated code-scanning review showed that the content rule of the
previous slice still admitted real keys, for example a WireGuard-style file
whose `PrivateKey = <base64>` line has several words and whose key the
entropy pattern splits at `+`, `/` and `=`. Rather than add a third layer of
heuristics to a privacy control, this follow-up removes content judgment
altogether. A present private-looking path keeps the name-based or
suffix-based refusal it always had, whatever its content; only a tracked
removal is admitted, as before. Statement INT-003 of the
linux-lifecycle-consumers Initiative now records this decision and INT-011
lists content-based admission of present key-suffixed files as a non-goal
that needs its own slice with a positive proof. The urgent outcome is
unchanged: a repository can commit the removal of tracked private-looking
files, and an unverified `.env.template` names its provenance category. No
gate exception. Evidence: nine in-process fixtures pass on the candidate and
five of them fail on the previous helper; present paths are refused by exact
message for secret names, `.env` names and key suffixes in plain, marker,
config-form and binary shapes; removals are admitted by name alone; unrelated
refusals keep their exact text; the helper diff stays in eight regions and
holds no content heuristic. The end-to-end sandbox fixtures run in required
CI. Source-only draft PR update: no installation follows. Intended Final
Push: update draft pull request #397 into `main`.

## EVIDENCE-PRIVATE-PATH-002 — Refuse key-shaped key-suffix files

Automated code-scanning review of the first slice found that marker detection
alone admitted raw private keys that carry no PEM, PGP, SSH, OpenSSH or PuTTY
header: WireGuard keys, a Rails master key, age and minisign secret keys, and
hex or base64 DER material. The content rule for `.key` and `.pem` files now
also refuses the age secret-key prefix, a match for the helper's existing
secret patterns, and a key shape: a bare token of 32 or more characters on a
line, or no line with several words. Certificate and public-key PEM bodies are
refused for the same shape. Statement INT-003 of the linux-lifecycle-consumers
Initiative is amended to match. Tracked removals stay admitted regardless of
content, and every other refusal is unchanged. Measured with the committed
rule on a corpus of 494 research answer files with the suffix: 489 admitted
and 5 refused as key-shaped; six raw-key shapes refused. No gate exception.
Evidence: 35 in-process fixtures pass on the candidate and 28 of them fail on
the previous helper; unrelated refusals keep their exact text; the helper
diff stays in eight regions. The end-to-end sandbox fixtures run in required
CI. Source-only draft PR update: no installation follows. Intended Final
Push: update draft pull request #397 into `main`.

## EVIDENCE-PRIVATE-PATH-001 — Admit tracked removals of private-looking paths

A Linux consumer could not commit the removal of tracked files whose names
look private: `safe_paths` refused by name before the tracked-absence branch,
and the evidence snapshot refused an index entry whose file was gone. A path
is now admitted for evidence and Gate Commit only when HEAD tracks a blob
there and the working tree has no entry, staged or not. It keeps the existing
tracked-absence binding, brings no bytes into the candidate, and an entry that
appears during capture is refused. `.key` and `.pem` files are judged by
content: UTF-8 text without a NUL byte or private-key marker is admitted, and
binary data or PEM, PGP, SSH, OpenSSH, PuTTY or JSON Web Key private material
stays refused. Secret names and `.env` names keep their name-based refusal.
An unverified `.env.template` keeps its refusal and now names a bounded
provenance category, also for ordinary evidence in a checkout that holds the
template. The isolation contract lists bubblewrap as a Linux host
prerequisite. The helper digest pin is updated. No gate exception. Evidence:
27 in-process fixtures pass on the candidate and 20 of them fail on the
previous helper, unrelated refusals keep their exact text, and the helper diff
stays in eight regions. The full local suites pass on the final tree
(`test_completion_reconciliation`: 43 passed) and on the unchanged helper
(`test_dbsctrctl`: 253 passed with 112 subtests; the wider lifecycle
selection: 3382 passed); the end-to-end sandbox fixtures run in required CI
because a nested sandbox is unavailable inside recorded evidence.
Source-only draft PR: no installation follows. Intended Final Push: draft pull
request into `main`.

## FORGEJO-CONTROLLER-CONSUMER-002 — Host-independent consumer tests

Continuous integration failed both new consumer modules for reasons in the
tests. The ownership test replaced `getuid` on the shared module with a
lambda that called the patched function, which recursed on a host without a
foreign 0600 file. The transient unit test probed the tools and the user
manager but not user-scoped encryption, which the runner cannot perform, so
it failed instead of skipping. The running uid is now captured before the
patch, and the encryption step skips with a reason when it cannot run. The
recursion was reproduced locally with the runner path forced; the fix passes
it. Both modules pass (271). Source, grants and the service start are
unchanged; the helper is unchanged and its benchmark pin stands. No gate
exception. Intended Final Push: update draft PR #396 into `main`.

## FORGEJO-CI-PRODUCER-001 — Publish exact local Forgejo CI

The consumer controller runs the committed `.forgejo/ci.json` definition
from the exact completed Build tree. Schema 1 names `cwd`, `argv`, and
`timeout_seconds`; the plan binds the file bytes as `definition_digest` and
the producer module bytes as `producer_digest`. Validation runs in an
offline Linux bubblewrap worker with the checkout and system tools, without
host credentials or custody. The CI account posts and reads back one status
per attempt. Private receipts retain the first attempt across the one approved
infrastructure retry; an uncertain post is held for reconciliation. Source-only
draft PR into `main`; installation, tool availability, and the live consumer
route are qualified separately.

Follow-up `FORGEJO-CI-PRODUCER-BASE-001` reconciles the draft with the landed
owner provider and reruns the shared controller, producer, and provider
contracts. The update remains source-only and requires fresh native CI.

Follow-up `FORGEJO-CI-PRODUCER-CI-001` reconciles the draft with the evidence
diagnostics change and pins the benchmark fixture to the combined helper.
The earlier required benchmark smoke refused the stale checksum.

## FORGEJO-CONTROLLER-CONSUMER-001 — Consumer recipe and service start for a real Forgejo repository

Recipe schema 5 adapts the maintained Forgejo controller to one real Forgejo
repository. It is schema 4 plus a consumer block inside `forgejo`: an exact
`kind`, a `provider_program` that must be a regular module of the coordinator
package and stays pinned by `bridge_digest`, an optional `pull_request_title`
of 1 to 120 printable characters (the fixed candidate title remains the
default) and the paths of two owner-only 0600 credential files, which the
recipe validates and never reads. Under it the bridge copies and runs the
managed package program with a Linux search path and no other variable, the
standard HTTPS port is accepted in either spelling and bound in its canonical
form with the version pin kept, the merge grant carries schema version 1 and
the controller's activation identity in place of the fixture marker, and
review follows the observed protection. Schemas 2 to 4 keep their exact field
sets and behavior, and the fixture block digest is unchanged.

`initiative-auto start` and `initiative-auto resume` now run the controller of
a consumer recipe as one transient systemd user service instead of composing
it in the operator's process. That process reads the recipe and the grant,
asks the user service manager a read-only question first, and starts one unit
with `systemd-run --user --quiet --collect --wait --pipe`, a `RuntimeMaxSec`
equal to the whole seconds until the grant expires, and
`LoadCredentialEncrypted=forgejo-operator:<path>` and `forgejo-ci:<path>` from
the validated recipe paths. The same action then runs inside the unit on the
operator's terminal, so its output is unchanged and its exit status becomes
the command's. Nothing is decrypted by the controller. Inside the unit it
binds `$CREDENTIALS_DIRECTORY`, which must hold exactly the two names, and
reads a token only when one is needed, keeping it in process memory. The
provider program receives that directory's path in
`DBSCTR_CREDENTIALS_DIRECTORY`, as the fourth variable of its consumer
environment, and never a token; fixture recipes keep their three-variable
environment and their in-process launch. The managed entrypoint removes both
locators from the process environment and from every child environment the
controller builds, so Build and writer processes receive neither the
directory nor a token. A user manager that cannot run the unit, a grant that
has expired and an expiry that is not in the future are refused with one
bounded reason before anything happens. The helper changed, so its benchmark
pin follows; `--help` fingerprints are unchanged. Installation is separate.
Validation: red-first `tests/test_forgejo_controller_consumer.py` (125 failed
and 33 errors before the recipe change, 190 passed after) and, for the service
start, red-first `tests/test_forgejo_consumer_service.py` (37 failed and 40
errors on the unchanged implementation, 79 passed after, with 192 passed in
the consumer module). Two real transient user units on this Linux host hold
exactly the two decrypted names, and a child started with a scrubbed
environment sees neither; then the affected Forgejo, Initiative, controller,
draft-batch, managed CLI, benchmark and document modules pass, and the
consumer Initiative document test records both delivered slices and both
ready slices.

## DRAFT-FOLLOWUP-ROUTE-001 — Plain draft follow-up on a published PR

`begin --follow-up-pr NUMBER` now also serves a plain cycle: with
`--delivery-intent draft_pr`, the applicability plan, its
`--expected-plan-digest` and explicit account, repository and base branch,
and no Initiative argument. Preflight reports the selected PR, its published
head, feature branch, target, observed default and plan digest without
registering; registration writes a new plain cycle bound by the existing
version-1 `delivery.follow_up`, after which reconciliation and Final Push
update the same PR, keep its draft state and leave prior records untouched.
The Initiative-only refusal is retained for every other mix, and the
non-draft, Forgejo, `start`, drift and occupancy refusals and selector-less
registration are unchanged. The benchmark helper pin follows the changed
bytes; `--help` fingerprints are unchanged. Validation: red-first
`tests/test_plain_draft_followup.py` (16 failed before the change, 39 passed
after), then the affected follow-up, completion, integration, Forgejo and
benchmark modules pass. The project defines no typing command for this helper;
the changed file parses and its affected modules run. This change also carries
the amended parity Initiative manifest: `auto-qualification` is delivered,
`github-auto-qualification` is ready, and INT-025 records the operator identity
decision. Installation of the helper remains separate.

## WRITER-QUAL-REFRESH-001 — Refresh the writer draft

Reconcile draft #393 with the protected base that merged the Worktrunk
workstation slice. No behavior change; the writer proofs are revalidated on
the combined tree.

## WRITER-QUAL-001 — Worker dispatch on the installed OpenCode

Remove the OpenCode version pin from the managed writer. Parked, released
and delivered prompts are proven from the session inbox and its first
message instead of the session event log, whose format changed in 2.4.2.
A grant no longer binds the OpenCode release, so an upgraded or restarted
service resumes the same batch. The credential owner connects to whichever
release is installed and admits a state alias owned by root or the user
when its resolved target is protected the same way. Fixture coverage
scripts inbox and message resources; the opt-in live check passed on the
Omarchy candidate with OpenCode 2.4.2 and an aliased state directory,
without a service restart.

## EVIDENCE-SYMLINKS-CI-REPAIR-001 — Refresh the benchmark helper pin

- Match the benchmark fixture checksum to the committed helper without
  changing benchmark behavior or CI protections. The exact benchmark smoke
  test passed on Python 3.14; the isolated check verified that only the pin
  changed.
- Repair commit: `d2029cd4`. No installation, release, or gate exceptions.
  Intended Final Push: update existing draft PR #389 into `main`.

## EVIDENCE-SYMLINKS-001 — Preserve local links in evidence checkouts

- Reproduce tracked relative symlinks to captured regular files without
  following source links, flattening their targets or changing isolation.
  Unsupported links fail before validation with a bounded reason.
- Local capture receipts and native Linux CLI tests cover staged and working
  link state, mutation rejection and unchanged descendant write isolation.
  Required hosted checks remain part of protected merge review.
- Gate commits: `7347dc3b` and `513dddf0`. No release, installation or gate
  exceptions. Intended Final Push: feature branch and draft PR into `main`.
  Managed installation and first-consumer retry remain separate.
## DRAFT-ENROLL-001 — Draft-only batch enrollment

Derive a draft-only batch recipe from committed Discovery material and
prepared checkouts without an owner recipe, a qualification file or Auto
enrollment. Qualify the native service live on each use, bind the writer
version and installed code, and refuse approval or launch when the service
cannot serve a worker route. Claims carry each slice's prepared cycle and
risk; the CLI reads them from stdin, defaults the grant to seven days and
reports refusals without a traceback. Fixture coverage includes real
registration, resume across a service restart and unqualified refusals.
Add an opt-in live check for the managed writer against an installed service.
OpenCode 2.4.2 is not admitted: on the Omarchy candidate it passed session
creation and model/variant readback, but the session log reported only
`log.synced`, so the parked dispatch could not be proved. Its OpenCode state
directory was also an alias, which the credential owner refuses. Installed
Linux acceptance remains open.

## FORGEJO-FIRST-AUTO-QUALIFICATION — Connect verified Forgejo CI retries

Connect the shared Initiative allowance to the enrolled Forgejo producer's
same-source retry route. Bind the failed required check, correction, and
successor attempt through the existing private bridge. Preserve the zero-repair
restart control and read-only progress. Prioritize installed qualification on
protected Forgejo and track GitHub qualification separately.

## INITIATIVE-CI-RECOVERY-TALLY — Bound CI recovery across an Initiative

Persist read outcomes, native progress, and the next recheck for an admitted
candidate. Show the selected slice tally, blocked dependencies, and shared
repair allowance through read-only text and JSON status.

Reserve one repair across the selected slices before a qualified effect.
Reconcile uncertain submissions from retained evidence. Repair-enabled grants
require explicitly qualified native routes. Existing zero-repair recipes retain
their approval and protected delivery behavior.

## 2026-11-26 — Reconcile draft recovery with batch launch

- Preserve both contracts and verify the benchmark against the combined CLI.

## 2026-11-26 — Reconcile draft recovery with the Forgejo deadline fix

- Preserve both contracts without changing the recovery CLI.

## 2026-11-26 — Refresh draft recovery with native delegation

- Preserve draft recovery while validating the incoming delegation guidance
  and model-routing tests.

## 2026-11-26 — Reconcile draft recovery with deferred Discovery

- Preserve both contracts and pin the benchmark fixture to the combined CLI.

## 2026-11-25 — Recover already-published draft finalization

- Close an interrupted draft follow-up after a default advance only when
  native draft identity and retained reconciliation evidence match. Do not
  push again, mutate the PR, or grant merge credit.

- Refresh the draft on the OpenCode routing test update; recovery behavior
  and CLI bytes remain unchanged.

## DRAFT-WORKER-BATCH-CI-001 — Refresh CLI help expectations

Update the benchmark's expected help output for the draft-worker-batch command.

## DRAFT-WORKER-BATCH-001 — One approval for draft workers

Add batch preview, chat acceptance, registration and recovery for disjoint
workers. Verify route readback and publish drafts under a shared target lock.
Fixture coverage includes three sessions and projected documents. Installed
operator-host acceptance is pending.

## 2026-11-26 — Bound guarded Forgejo preconditions by approval expiry

- Allow the private fixture owner time to verify guarded merge preconditions
  within the original approval. Keep ordinary provider timeouts and protected
  merge authorization intact. No managed activation.
- Reconcile this fix with the advanced protected base and verify the
  deadline against the combined source tree.

## NATIVE-SLICE-PLAN-REFRESH-001 — Plan and Build handoff

Describe one review of the selected plan, explicit checkout verification
and recovery of top-level workers. Build checks batch authorization before
dispatch. Verify the instructions through both installed skill entry points
in a disposable home.

## Repair the delegation handoff fixture (NATIVE-SLICE-PLAN-001-CI-01)

The platform-specialist bundle test now includes the handoff referenced by
DBSCTR. The closed-bundle test and a disposable install of both managed
roles pass. The repair updates the existing draft; writer permissions and
merge authority are unchanged.

## 2026-11-24 — Plan native delegation at the Discovery handoff

- Discovery proposes runnable groups, exclusive write ownership, and when a
  separate session is useful. Build consumes the same installed reference.
- Distinguish test receipts, CI, and the evidence needed to release a
  dependent. Existing permissions and protected delivery still apply.
  Validate the managed handoff on a disposable home. Target: draft PR.

## 2026-11-26 — Refresh deferred Discovery against protected main

- Reconcile PR #380 with upstream OpenCode instruction coverage. Preserve
  the deferred-document contract. No managed activation.

## 2026-11-26 — Bind deferred Discovery documents

- Let explicit same-repository launches bind a later owner's Markdown path,
  mode, and blob without importing the document or crediting it to current
  gates. Check the full committed source against the existing publication
  identifier policy. No managed activation.

## 2026-11-25 — Refresh gate reuse against protected main

- Reconcile PR #374 with the continuous-validation identity regression.
  Preserve the existing gate-reuse contract. No managed activation.

## 2026-11-25 — Reconcile evidence reuse with Linux credential support

- Refresh PR #374 against protected `main`, retaining both lifecycle changes
  and refreshing the combined CLI benchmark pin. No managed activation.

## 2026-11-25 — Reconcile evidence reuse with hosted shadow validation

- Refresh PR #374 on the protected base. Preserve evidence reuse and the
  upstream historical shadow-source checks. No managed activation.

## 2026-11-25 — Reuse proven evidence after reconciliation

- Preview affected gates in enrolled draft cycles. Retain equivalent bound
  executions at Final Push without changing their original timestamps.
- Keep fresh review of the actual merge, runtime acceptance, and legacy
  freshness requirements. Apply the same rules to published follow-ups.

## 2026-11-25 — Refresh Linux credential CI base

- Reconcile PR #372 with protected main at `120b3b73` and retain the
  approved credential source and hosted validation reporting.

## 2026-11-25 — Reconcile Linux credentials with section authority

- Reconcile PR #372 with protected main at `f0c671dd`. Preserve both
  lifecycle changes and refresh the CLI benchmark pin for the combined helper.

## 2026-11-25 — Reconcile section authority with Forgejo Auto

- Preserve both source changes and refresh the combined helper benchmark pin.
  No managed activation.

## 2026-11-25 — Bind named Initiative document sections

- Add optional exact section selection to same-repository GitHub Initiative
  receipts. Preserve whole-file selection, exact Discovery import and
  digest-bound amendment custody.
- Verify the selected bytes and mode at Gate Commit and completion. Permit
  unchanged sections in an exact incoming protected-base blob without
  admitting unrelated edits by the cycle. No managed activation.

## 2026-11-25 — Linux Forgejo comparison credentials

- Bind the systemd credential source to an explicit managed recipe and exact
  read-only Forgejo fetch. Preserve historical GitHub and Keychain identities.
- Validate the scoped service credential and expiry before releasing it to Git.
  Keep live enrollment and Build isolation in the native qualification test.

## 2026-11-25 — Reconcile Forgejo Auto with evidence isolation

- Reconcile PR #364 with protected main at `b910f609`. Preserve both
  lifecycle changes and refresh the CLI benchmark pin for the combined helper.

## 2026-11-25 — Reconcile hosted shadow result retention

- Refresh PR #365 against the protected base while retaining the runner
  isolation prerequisite and upstream partial-result handling. No managed
  activation.

## 2026-11-25 — Provision the evidence sandbox in hosted shadow CI

- Give the advisory affected job the same sandbox setup as the required
  partitions before it runs lifecycle tests. Keep checks and runner policy
  unchanged; no managed activation.

## 2026-11-25 — Refresh evidence isolation on the protected base

- Reconcile PR #365 with the hosted shadow render-tool fix. Keep the evidence
  sandbox and full-suite checks unchanged. No managed activation.

## 2026-11-25 — Reconcile evidence isolation with hosted validation shadow

- Refresh PR #365 against the protected base. Preserve both the sandbox
  prerequisite and the independent shadow workflow. No managed activation.

## 2026-11-25 — Qualify Ubuntu runner namespace policy

- If the hosted runner denies sandbox setup, load Ubuntu's packaged confined
  Bubblewrap profile and require the same probe to pass. Do not replace
  an existing profile or change the global namespace restriction.

## 2026-11-25 — Qualify hosted evidence isolation

- Provision the Ubuntu sandbox dependencies in the existing test shards.
  Require namespace setup and the real descendant and formatter regressions
  before the full partitions. No host policy changes or fallback.

## 2026-11-25 — Isolate evidence checkout writes

- Run `record-evidence` in a private candidate with separately captured index
  and working overlay. Keep the real checkout and Git state read-only to the
  validator and its descendants; refuse when capture or isolation is unavailable.
- Fail successful commands that modified candidate inputs, and refuse passing
  evidence when the original inputs drift. Keep runtime output and evidence
  custody separate. No managed activation.

## 2026-11-25 — Reconcile Forgejo Auto with validation budget

- Reconcile PR #364 with protected main at `16020b6`, preserving the
  approved Forgejo source and the hosted shadow budget.

## 2026-11-25 — Reconcile Forgejo Auto on Linux

- Preserve the managed Forgejo source while reconciling PR #364 with
  protected main at `5bd592f`. Refresh the gate evidence in the Linux checkout.

## 2026-11-25 — Verify Forgejo delivery at the protected tip

- Ask the native owner to verify ancestry when the protected tip is the merge
  itself or the enrolled root. Keep object-format validation and reject negative
  native proof. Test regular and lost-response merge readback through the bridge.

## 2026-11-25 — Reconcile managed Forgejo delivery with evidence reuse

- Preserve both lifecycle changes and refresh the CLI benchmark byte pin for
  the source on the new protected base.

## 2026-11-25 — Compose managed Forgejo fixture delivery

- Use the managed Initiative grant and journal with Forgejo schema-6 Begin and
  local completion. Recheck the exact completed head, tree, gate commits and
  activation before the controller hands off the owned feature branch.
- Use the existing ready pull request, required CI and guarded ordinary merge
  adapters. Retain private submission claims so lost responses resolve through
  native readback. Enforce the original grant deadline at each write.
- Add a byte-pinned private fixture interface for native roles, Git, CI receipts,
  and the existing repository guard. The two-slice installed restart test
  remains separate from this source delivery.

## 2026-11-25 — Reconcile evidence reuse with verified merge

- Retain both lifecycle changes on PR #363 and refresh the helper byte pin.
  Verified that the reconciled CLI help pins are unchanged. No required CI
  changes or managed activation.

## 2026-11-24 — Requalify evidence reuse CLI benchmarks

- Reconcile PR #363 with protected `main` and refresh the benchmark's exact
  helper and CLI help pins. Keep workloads, assertions, and required CI unchanged.

## 2026-11-24 — Reuse validation executions across gates

- Preview affected checks with `dbsctrctl evidence-plan` and run missing or
  stale checks with `dbsctrctl validate`. The managed owner pins the selection
  and source snapshot; execution receipts do not change gate state.
- Give each gate a separate `reference-evidence` decision. Refuse stale,
  superseded, out-of-scope, or unbound executions without changing gate state.
  Export matching receipts for a clean committed head to a new private file.
- Add a focused lifecycle check to the repository ownership table. Source
  delivery targets a draft PR to `main`; no managed installation, activation,
  hosted reuse, or change to required CI is included.

## 2026-11-25 — Reconcile PR #358 with managed Initiative Auto source

- Keep the managed Initiative publication deadline and pass the existing cycle
  record to the shared outbox verifier. Refresh the helper benchmark pin.
  No managed activation.

## 2026-11-25 — Reconcile verified-merge publication with the protected base

- Preserve the verified-merge and Initiative continuation contracts while
  reconciling PR #358 with `main`. Refresh the helper benchmark pin for the
  combined source. No managed activation.

## 2026-11-24 — Completion at verified merge (PR-MERGE-001)

- Add the plan-bound `verified_merge` contract for GitHub draft PR cycles. Final
  Push freezes a publication snapshot, retains the published source and releases
  only its own checkout pointer; the cycle waits in `awaiting_merge` instead of
  completing at publication. A cycle uses it only when its approved plan selects
  it. Other deliveries, historical records and v1 receipts keep their contracts.
- Record native PR merges by exact cycle ID from any checkout as versioned merge
  observations in the existing receipt sequence. Complete only on an exact-tree,
  base-refresh or linked-follow-up proof, and read the stored state offline with
  `status --cycle-id`. The integration coordinator binds its ticket to the frozen
  publication and completes the cycle once from its verified outcome.
- Validate with real Git and the synthetic GitHub boundary: 16 tests in
  `tests/test_draft_merge_completion.py`, the affected lifecycle suites and the
  full Python suite on the first tree reconciled with `main`. Later
  documentation-only advances were validated with the document, publication and
  lifecycle suites. Refresh the helper benchmark pin. Installed qualification
  and live consumer recovery remain separate.

## 2026-11-24 — Verify separate Initiative source and control histories

- Verify the local-only GitHub coordinator against its native control ledger
  before managed launch. Bind the task checkout independently to protected
  `main` through exact Begin preflight.
- Cover ordinary registration with an orphan control root and reject ledger
  repository, branch, root and policy mismatches. Deliver on PR #362.

## 2026-11-24 — Compose managed Initiative Auto

- Add managed Start and Resume over the exact private approval and retained
  journal. Park the native Build request until the controller registers Begin.
- Use the existing GitHub coordinator's local-only enrollment to recheck the
  same Initiative grant at protected admission and merge. Keep uncertain
  effects eligible for native readback.
- Validate the controlled composition and existing adapter contracts before
  protected source delivery. Installed two-slice qualification remains separate.

## 2026-11-24 — Refresh Initiative continuation on the protected base

- Reconcile PR #357 with the shift-left validation changes on `main`.
- Revalidate Initiative registration, continuation, and affected-check selection
  on the reconciled branch before requesting fresh native CI.

## 2026-11-24 — Initiative continuation (INITIATIVE-CONTINUATION)

- Bind an operator-approved material snapshot, selected dependency closure,
  enrolled repository, and qualified writer to one expiring private grant.
  Recheck affected scope and native prerequisite delivery before each launch.
- Reserve each target in a private execution journal. Bind the first Build
  request to an exact native session and message, and reconcile uncertain
  requests by native readback. Supersede an unclaimed launch if its base moves.
- Validate controlled two-slice continuation, lost replies, drift, revocation,
  existing approval compatibility and the protected source PR. Installed writer
  activation and the live restart demonstration remain separately qualified.
## 2026-11-24 — CI Worktrunk axis at 0.83.0 (`workstation-upgrade`, INT-019)

- Move the full-suite matrix's single Worktrunk axis from 0.81.0 to 0.83.0 in
  the worker and aggregate jobs, with the checksums upstream published for
  the x86_64 and aarch64 Linux musl assets. Python selection, partitions,
  timeouts, cancellation and failure behavior are unchanged; there is still
  one Worktrunk axis.
- The portable artifact verifier accepts 0.83.0 as a lane version; 0.80.0
  and 0.81.0 stay accepted for hosts that still run them. The matrix
  reconciliation test follows the new lane.
- Source delivery targets a GitHub draft PR to `main`. Hosted results on the
  exact head remain the execution evidence; this entry records the matrix
  only and qualifies no runtime.

## 2026-11-24 — Record two delivered slices

- Mark `host-independent-tests` (pull request #348) and
  `post-delivery-receipts` (pull request #346) `delivered` in their Initiative
  manifests, each with its release group. `host-independent-validation` is
  `complete`; INT-009 stays deferred to the OpenCode V2 migration.
- Documentation only; no behavior changes. Draft PR to `main`.

## 2026-11-24 — Forgejo protected merge adapter (FORGEJO-MERGE-PARITY)

- Require a reserved candidate, qualified guard, native review and fresh CI
  before submitting one expected-head merge. Verify the landed raw Git object
  and reconcile uncertain requests through native reads.
- Validate the source with protected-merge fixtures and provider compatibility
  tests. Separate qualification governs the live guard and test repository.
  Source delivery targets a GitHub draft PR to `main`.

## 2026-11-24 — Forgejo CI assessment (FORGEJO-CI-PARITY)

- Assess complete Forgejo v15 commit statuses and require a matching execution
  receipt for every required check on the exact lifecycle candidate. Return
  provider-tagged outcomes that distinguish wait, failure, staleness and
  unavailable evidence.
- Use synthetic fixtures for the status reader and execution receipt boundary.
  Source delivery targets a GitHub draft PR to `main`. Live producer
  qualification, receipt custody and protected integration remain separate.

## 2026-11-24 — Forgejo PR adapter (FORGEJO-PR-PARITY)

- Add source interfaces for exact Forgejo v15 PR lookup, bounded pagination,
  native draft or ready creation, and identity and readiness readback. Use
  read-only recovery when a create outcome is uncertain. PR creation is the
  adapter's write interface.
- Use synthetic provider fixtures and the existing GitHub and Forgejo local-only
  compatibility suites for validation. Source delivery targets a GitHub draft
  PR to `main`. Live credentials, feature push, CI, merge guards and deployment
  require separate qualification.

## 2026-11-24 — Host-independent tests (`host-independent-validation` INT-001–008, 010–014)

- Four tests no longer depend on the developer machine. The draft-PR reuse test
  supplies an empty configuration root. The rendering test supplies the existing
  target state in a disposable home and checks that an unrelated local key is
  preserved.
- The installed-OpenCode capability tests run only when
  `DBSCTR_OPENCODE_NATIVE_TEST_EXECUTABLE` names a qualified 1.19.4 executable.
  Unset skips with a named reason; another version or a missing path fails. The
  full-suite partition step always opts in to the OpenCode it installed, and a
  test with a synthetic executable holds each row of that contract.
- The writing test reads `debug config` output from a file, because the 1.19.4
  arm64 builds delivered only its first 16 KiB through a pipe.
- Record the R&D worker's V1-only session discovery as a gap owned by the
  OpenCode V2 migration. The worker, the CI pin and the lifecycle helper are
  unchanged. Source-only draft PR to `main`.

## 2026-11-23 — Post-delivery receipts for completed draft deliveries (INT-111–116)

- Add `complete-external --post-delivery` and `status --post-delivery`. A
  completed Final Push delivery can be linked, by exact ID and from any
  checkout, to its verified later merge and to one disposition per deferred
  review condition. The original Cycle Record stays byte-identical.
- Accept an unchanged delivered head or one clean base-only refresh. Any other
  change is reported unverified with a bounded reason and has no write
  authority. The existing exact-tree proof runs against a disposable object
  store, so a preview changes no ref.
- Record each approved observation once as a private, chained receipt; an
  identical retry returns that receipt. Machine evidence verifies only a
  declared predicate. Legacy prose needs the named owner's explicit acceptance
  and is never `verified`.
- Cover ordinary and Initiative deliveries through the public CLI, with the
  GitHub transport synthetic. Refresh the benchmark helper digest without
  changing its workloads. Source-only draft PR to `main`; installed
  qualification and operator guidance are separate.

## 2026-11-23 — Require independent process coverage (INT-109)

- A recognized incomplete `lsof` result can clear only the process
  predicate, and only with a bounded Linux `/proc` census covering same-user
  threads, checkout handles, working directories, and mappings. Positive
  holders still block; unavailable visibility or unsupported mounts still
  retain the checkout. No process or filesystem changes.
- Cover checkout references held from elsewhere, including deleted and
  mapped files. Requalify the CLI benchmark digest without changing workloads.
  Source-only draft PR to `main`; installed qualification remains separate.

## 2026-11-23 — Verify orphan custody before removal (INT-108)

- Keep removal checks read-only. Require disjoint ownership and a retained
  native registration before skipping a missing checkout's active record.
  Block when a native prune dry run reports a candidate or cannot be verified.
- Cover locked, prunable, duplicate, and ambiguous orphan custody. Strict
  automatic-removal blockers remain unchanged. Refresh the CLI benchmark's
  source digest; source-only draft PR to `main`, no cleanup or deployment.

## 2026-11-23 — Explain published PR reconciliation (INT-107)

- When `reconcile-target` has no active cycle, point to the existing approved
  Initiative follow-up for an operator-verified open PR. Do not infer a PR,
  fetch, or reopen a Cycle Record on this refusal.
- Cover an advanced default and immutable prior records in the follow-up
  tests. Refresh the CLI benchmark digest without changing its workloads.
  Source-only draft PR to `main`; rollout remains separate.

## 2026-11-23 — Diagnose checkout setup before approval (INT-106)

- Explain dirty checkouts and missing or wrong upstreams before offering a
  launch digest. Distinguish comparison-base tracking from published-feature
  tracking without changing user files, staging, or branch configuration.
- Cover refusal before fetch, tracking drift during confirmation and the
  existing supported registration routes. Refresh the CLI benchmark source
  digest without changing its workloads. Source-only draft PR to `main`.
- Update the managed DVC registration test to assert read-only status
  inspection. This CI follow-up changes no production code.

## 2026-11-23 — Explain Initiative amendment refusals (INT-105)

- Keep the result shape, broad reason and exit codes. Add fixed refusal
  codes and next actions for inactive selections, changed applicability,
  stale approvals and durable custody needing reconciliation. Unknown
  failures keep the generic response; private exception text stays local.
- Cover classified refusals, replay and custody using the public CLI.
  Refresh the benchmark helper digest without changing its workloads.
  Source delivery targets a draft PR against `main`; rollout is separate.

## 2026-11-23 — Stage exact tracked files under ignored parents (INT-104)

- Use literal, update-only staging for explicitly requested paths already
  tracked beneath ignore rules. Keep ignored untracked files out, even if
  previously staged, and preserve exact path/blob and unrelated-index checks.
- Add public CLI regressions for unstaged edits, mixed staging and refusal
  cases. Retain tracked deletion and published template coverage, and refresh
  the unchanged CLI benchmark workloads' source digest.
- Source delivery targets a draft PR against `main`; no release or deployment
  in this cycle. Managed Linux qualification follows the source series.

## 2026-11-19 — Dedicated Forgejo Keychain reader

- Add an opt-in native macOS reader so the operator can authorize a dedicated
  executable for the exact Forgejo Keychain item. The lookup remains read-only
  and prompt-free. A failure from an installed reader stops the operation.
- Document local installation and Keychain approval. Linux behavior and hosted
  validation stay unchanged.

## 2026-11-19 — Move the full-suite matrix to Linux runners

- Rewrite the hosted validation plane to ubuntu-24.04: workers and the
  aggregate verifier both run on Linux, four partitions keep the complete
  collection, and the retired second Worktrunk axis stays retired with one
  qualified tool lane (0.81.0). The same-attempt receipt verifier, lane
  coverage reconciliation and fail-closed aggregate contract are unchanged.
- The uv setup gains explicit caching plus a retrying Python tool install so a
  fetch cannot fail a partition before tests run; chezmoi and Worktrunk install
  from sha256-pinned Linux release archives. The native Swift compilation step
  retires with the macOS runners; its test is now darwin-gated alongside the
  Herdr Host app and Graphify macOS-sandbox installer qualifications.
- Fold the durable qualification fixes from superseded PR #315 (codex wrapper
  fixture pin, capture-latest timing bound, smoke-benchmark runaway guard) and
  the Linux platform truths for workflow-contract, distribution-inventory,
  worktrunk-policy, DVC-setup and codex-projector tests. The completion-binding
  input_capture_unavailable macOS failure is dispositioned as bounded-read
  starvation in evidence capture, not reproducible unloaded; the class retires
  with the macOS fleet. Branch-protection contexts are replaced by the owner
  once at cutover.
- Two Linux product repairs surfaced by the first hosted flight: paced OpenCode
  starts now claim their startup lock with native flock (live-foreign-pid
  aware, shlock-compatible pid file) instead of the macOS-only /usr/bin/shlock;
  and the worktree-removal process inventory runs lsof from the filesystem
  root because Linux lsof lists itself and its helper with the inherited
  working directory (helper pin bumped same-push).

## 2026-11-14 — Retain historical amendment profile identity

- Read cross-repository amendment profiles at their immutable checkout snapshot,
  preserving valid completed history across later profile changes. Keep new
  amendment admission current-profile checks and fail-closed custody validation.
- Add public-CLI completed-history/registration and policy-revision regressions,
  plus exact-commit and admission-boundary checks. Qualification and publication
  outcomes remain private evidence; no historical record or receipt is migrated.
- One explicitly approved source-maintenance exception addresses blocked
  registration, without fabricated native cycle/gate credit. Native CI, ordinary
  merge consent and merged installed-route qualification remain separate. No
  activation, consumer operation, retirement or cleanup.

## 2026-11-13 — Compose completion with default-off integration adapters

- Retain both completion and accepted integration contracts and histories in
  PR #309. Preserve legacy unenrolled delivery and disabled repository enrollment;
  source reconciliation does not activate managed tooling or automation.
- Bind qualification to the exact combined helper and four runtime help oracles.
  Actual affected tests, typing comparisons, profile-history transition, Gate
  Commits and push outcomes remain in the Cycle Record. Fresh current-base CI
  and resulting-head consent remain required for ordinary merge.

## 2026-11-13 — Retain accepted runtime qualification in completion PR

- Import the accepted runtime/CI qualification history into existing PR #309.
  Preserve the modern credential-fixture loader assertion and every incoming
  security regression; leave completion and follow-up implementations unchanged.
- Retain the combined helper pin and incoming Python 3.15 oracle. Actual affected
  qualification, prior green CI, renewed Gate Commit and push outcomes remain in
  the Cycle Record. Fresh current-base native CI and exact-head merge consent
  remain required; no failed-check waiver or inherited new-cycle gate credit.
- Source-only: no runtime upgrade, helper activation, consumer/cloud mutation,
  replacement PR or branch/worktree/data cleanup.

## 2026-11-13 — Reconcile completion source with accepted follow-up

- Preserve both completion and accepted-default source histories in PR #309,
  including all Initiative requirements and both lifecycle reader validations.
  Compose source-only and Initiative external-completion fixture coverage.
- Bind benchmark qualification to the resulting combined helper, without changing
  workloads, assertions, timeouts or native CI/protections. Actual union validation,
  retained failures and Gate Commit/delivery outcomes belong to the Cycle Record.
- Source-only follow-up updates the same ready PR. No Gate Exception, replacement
  PR, host activation, consumer recovery or branch/worktree/data removal.

## 2026-11-12 — Plan diagnostic expectation (COMPLETION-CI-PLAN-MESSAGE)

- Align the unknown-plan-field regression's expected diagnostic with the approved
  optional `evidence_policy` field. Preserve unknown-field rejection and all
  validation checks; no runtime or workflow changes.
- Source-only correction targets existing PR #309. Actual validation, retained
  failures and push outcome remain in the Cycle Record; native CI is required.
  No Gate Exception, installation, consumer mutation or checkout/data removal.

## 2026-11-12 — Final target-pin Git context (COMPLETION-CI-CONTEXT)

- Keep the final native target observation inside the protected local Git context
  for both ordinary and reconciled completion. Restore caller context on success
  or failure; preserve exact target-pin refusal and immutable receipt meanings.
- Expand the existing environment-redirection security regression to both routes
  and verify context restoration. Source-only repair updates PR #309; actual
  qualification and CI results remain in the Cycle Record. No Gate Exception,
  installation, consumer mutation, history rewrite or checkout/data removal.

## 2026-11-11 — Classified completion previews (COMPLETION-PREVIEW-REPORT)

- Return independently versioned stage reports and original evidence reuse for
  successful, blocked and unavailable reconciliation previews. Nest delivery
  receipts without changing their immutable schemas or normal completion output.
- Label completed-preview verification as historical; do not repeat credentials,
  native delivery observations or runtime probes. Keep later failure messages
  bounded and exclude raw credential/provider errors from reports.
- Qualify public CLI preview, retained retry, privacy and compatibility through
  disposable fixtures. Actual results and review remain in the Cycle Record.
  Source-only correction targets existing PR #309; no installation, consumer
  mutation, Gate Exception, history rewrite or checkout/data removal.

## 2026-11-11 — Completion reconciliation source (COMPLETION-RECONCILIATION-CORE)

- Added approved-plan evidence bindings, semantic requirement/dependency coverage,
  private environment comparisons and helper-owned runtime identity capture with
  bounded read-only completion probes. Policy enrollment/revision preserves the
  original plan, approvals, executions and failures; unknown scope needs supported
  revalidation rather than inferred success.
- Added one/multiple-PR reconciliation, exact-tree and independently retained
  rebased segments, accepted-checkout context, delivered-target equivalence,
  structural refusal reports and immutable interruption/retry custody. Standalone
  exact-tree/rebased receipts retain their original meanings. Tracked deletions
  bind stable predecessor identity across validation and commit.
- Source qualification covers synthetic native transport with real Git/files,
  selective reuse/reopening, runtime-output custody, denied probes, target drift,
  retention and historical offline reading. Actual results, review dispositions,
  Gate Commits and draft-push outcome remain in the Cycle Record. No Gate Exception
  is granted by this entry; intended Final Push is the feature draft PR into `main`.
- Source-only: no managed installation, consumer recovery, external merge, cloud
  apply or checkout removal. Journey and distribution slices retain those owners;
  successful completion never grants cleanup authority.
- Reconciled accepted upstream source and renewed its exact documentary authority;
  original approvals and failed executions remain retained. Updated the isolated
  credential fixture loader for Python 3.15 without dropping its assertions.

## 2026-11-13 — Guarded integration runtime source

- Add one default-off protocol-2 lifecycle and native Actions implementation:
  durable candidate custody, exact native CI qualification, guarded task rebase,
  review-exception delivery and same-task operator recovery. Version-1 offline
  records and unenrolled delivery retain their behavior.
- Preserve original phase evidence through adoption, repair revisions and landed
  IDs. Completed records stay immutable; qualified outcomes extend the existing
  retirement history predicate without granting cleanup authority. Enrolled merge
  modes publish linear ready source and defer final-base freshness to the worker.
- Reconcile assessed infrastructure corrections without manufacturing source
  commits. Requeue the same retained source at the tail with fresh native checks;
  preserve exact request retries, cumulative counters and private repair custody.
- Return a conservative native conflict to the original task before issuing a
  rebase request, releasing the slot while retaining unknown mutation custody.
  Missing initial correspondence remains an explicit intent/reconciliation blocker.
- Pass 509 affected integration/policy, performance and instruction cases after
  repair fixes. Earlier 425/186-case checkpoints, 60 publication/instruction and
  62 benchmark checks remain retained in the Cycle Record.
  Twenty-four selected typing units pass for
  Python 3.12/3.14; the helper retains exactly 91 existing diagnostics, none added.
- Bind inherited repair to the retained Initiative scope, retain approved
  follow-up imports and refuse damaged revocation custody. Qualify Method 3.30
  with profile checkpoint `29e6a725` and implementation/correction Gate Commits
  `546f5589` and `69da5f27`. Final Push targets the source draft PR into `main`;
  the Cycle Record retains final commits and actual publication. No Gate Exception,
  installation, credential delegation or activation. Release, Deploy and Operate
  remain not applicable to this source slice; native target rollout follows.

## 2026-11-12 — Runtime adapter Discovery

- Consolidate remaining lifecycle, Actions and policy source behind the delivered
  offline core. Specify ordered source/refresh attribution, immutable delivery
  obligations, honest inherited repair grants, supersession and terminal archive.
- Record guarded enrolled task-head refresh permission, protected source retention,
  authenticated admission and exact native CI/security/base guards. Current CI
  triggers, review-exception boundaries and separately owned Dagger work remain.
- Prepare source-only critical Build authority and subsequent exact-target rollout.
  No implementation, registration, credential delegation or activation is claimed.

## 2026-11-12 — Explicit published-feature Initiative follow-up

- Add `begin --follow-up-pr NUMBER` for exact approved GitHub Initiative
  follow-ups on existing published feature heads. Keep published history,
  approved documentation imports and observed default ancestry distinct.
- Reuse accepted-default reconciliation and existing-PR delivery, including
  already-contained defaults and interrupted-push retries. Preserve prior
  records, failures, native guards and the selected PR's draft/ready state.
- Thirty-six focused cases pass; supported help oracles are unchanged and the
  benchmark fixture binds the new helper bytes. The Cycle Record retains broader
  source qualification, exact Gate Commits and actual draft-PR delivery outcome.
- No Gate Exception, host activation or consumer recovery. Delivery targets a
  separate prerequisite draft PR into `main`; native CI, exact-head merge approval
  and separately qualified managed activation remain required before live use.

## 2026-11-12 — Preserve retry qualification across accepted skills

- Import the accepted Python/data specialist history into the existing retry
  draft. Preserve the complete retry handler, twelve regression functions,
  external-completion contract, profile, workflows and native protections.
- Eighty-seven combined instruction/publication checks pass. Reuse exact helper,
  oracle and runtime inputs for the qualified 70 CI/performance cases with 11
  subtests, 72 smoke records, 48 profiles and isolated apply/repeat/rollback.
  Compatibility retains its reviewed dependency closure and mixed-runtime
  evidence; no fresh 81/201, whole-repository QA or host-removal claim.
- Preserve every prior cycle, Gate Commit and failed/unavailable observation.
  No Gate Exception. Source delivery targets the same draft PR into `main`;
  actual commits and delivery results remain in the Cycle Record. Fresh exact
  head/current-base CI and verified merged-helper installation remain required.
  Both completed business cycles and other sessions' CI remain untouched.

## 2026-11-11 — Preserve retry guards across accepted transport cleanup

- Mechanically integrate accepted Forgejo cleanup and ASVS source into the
  existing retry draft. Preserve the full reviewed completion handler and exact
  accepted transport cleanup; introduce no new retry behavior.
- Qualify 81 selected source cases through 79 native Python 3.14.10 passes and
  two exact positive replacements on trusted native Python 3.14.9. Preserve the
  original failed run and executable-alias metadata correction. Retain the
  qualified historical 201-case semantic closure; do not claim fresh 201 or
  203 green. Native host-inventory limitations and failed evidence remain visible.
- Seventy CI/performance tests with 11 subtests pass; fresh smoke qualification
  yields 72 records and 48 profiles, with isolated helper apply/repeat/rollback.
  Current affected Python compiles on 3.12, 3.13 and 3.14. No Gate Exception.
- Source-only delivery targets the existing draft PR into `main`; the Cycle
  Record retains exact commits and actual validation. Fresh current-base CI,
  resulting-head approval, ordinary merge and helper activation remain separate.
  No business cycle, runtime, credential, branch or checkout is retired here.

## 2026-11-11 — Reconcile Initiative retry guards with accepted rebased delivery

- Preserve accepted rebased correspondence, receipt validation, original-source
  retention and retirement checks while reconciling the retained retry draft.
  Keep all prior source cycles, Gate Commits and failed/passed evidence.
- Reuse existing native Initiative dispatch, its shared writer lease, lineage
  protection and continuation privacy/adoption-backup checks. Specify only the
  remaining filename/ID, locked binding and explicit completed-retry guards;
  ordinary mutation admission and both external proof routes retain their owners.
- Add eight handler lines for exact cycle identity and locked binding admission.
  Source qualification covers 201 completion/retirement cases (197 unchanged
  passing cases and four passing observer corrections), nine adjacent safety
  cases, and 70 CI/performance tests with 11 subtests. Preserve the original
  203-case run: 197 passed, five failed and one skipped. Two unchanged host
  process-visibility checks reproduce on accepted main and remain unavailable
  outside this source slice; removal remains refused. No Gate Exception.
- Fresh Python 3.12/3.13/3.14 smokes produce 72 records and 48 profiles; isolated
  helper apply, repeat and rollback pass. Delivery targets the existing draft
  PR into `main`; exact commits and actual results remain in the Cycle Record.
  Fresh current-base CI, revised-head approval and verified managed installation
  remain separate. No consumer closure or runtime deployment is performed.

## 2026-11-11 — Offline integration coordinator core

- Add immutable closed records, FIFO admission and a single fenced candidate,
  retained native-operation identities, original phase correspondence and guarded
  expected-head append construction. The offline CLI validates structure/status;
  live operations return unavailable before input or credentials are read.
- Replay one legal transition and derive its complete write set; reject default
  branch aliases, arbitrary paths, stale callbacks and reused operation IDs.
  Qualify byte/count headroom for every native outcome before reservation without
  truncating mapping or reconciliation history. Independent review findings have
  focused red regressions and passing replacements; no blocker remains in scope.
- Validation: 38 focused cases including generated serialization and outcome
  headroom properties; 130 scoped/publication cases pass with one existing skip.
  All five new Python artifacts are checked by the selected ty in both 3.12 and
  3.14 target environments, with no suppressions or diagnostics. Actual Python
  3.12/3.14 compilation and offline CLI smokes pass. No dependency or CI change.
- Source gates: contracts `572ed544`, implementation `b55dcf03`, documentation
  Refactor `2d92bd7d`; final review/maintenance identity and actual Final Push are
  retained in the private Cycle Record. No Gate Exception. Release, Deploy and
  Operate are not applicable to this draft source slice; installation, hosted
  adapters, lifecycle hooks, credentials and activation remain separate.
- README and existing follow-up ownership are reviewed. Preserve records/source
  custody and existing Dagger guidance; no cleanup or schema migration is granted.
  Intended delivery is the recorded feature branch and draft PR into `main`.

## 2026-11-11 — Durable coordinator Discovery

- Specify one portable per-target coordinator, durable admission, native guards, rebase attribution and same-slot operator fallback. Keep source-only core, later hooks and live enrollment distinct; existing CI triggers and Dagger shadow authority are preserved.
## 2026-11-11 — Forgejo transport cleanup race

- Reap an exited child before group signaling and retry the exit race once;
  retain descendant cleanup even after leader exit. Persistent cleanup denial
  remains sanitized and unavailable, with bounded reaping and owned-pipe closure.
- Add deterministic cleanup failure regressions and preserve native overflow,
  timeout and descendant checks. Keep disposable nested Git fixture commits
  independent of personal commit-signing settings. Affected typing, source and benchmark checks
  qualify the source repair; native current-head CI remains required for merge.
- No Gate Exception or managed activation. Cycle `ASVS-CI-REPAIR-001` retains
  original failures and targets the existing PR #305 feature branch; actual
  commit, push and merge outcomes remain in private lifecycle evidence.

## 2026-11-10 — Verified rebased completion (REBASE-COMPLETE-001)

- Added explicit version-2 original-to-landed commit proof, native introducing-PR
  identity and conflict-free per-commit replay. Original evidence and gate IDs
  remain unchanged; private Git refs retain their objects after feature deletion.
- Revalidate mapped default history and source custody for cleanup-history
  eligibility while preserving all other guards and unavailable runtime controls.
  Keep completed/finalizing native-cycle reconciliation under existing locks and
  lineage protection. Version-1 exact-tree behavior remains compatible.
- Real-Git tests cover attribution, refusals, GC retention, interrupted completion
  and custody races on supported runtimes. Independent review findings are fixed.
  Source commit `e67ff906ca20`; later gate/delivery identities remain in the Cycle
  Record. No Gate Exception. Intended Final Push: draft feature PR into `main`.
- Source-only: no managed activation, queue or CI feedback transport. A live
  process-inventory smoke remains unavailable on this host and reproduces on the
  unchanged base; removal remains refused. This is outside source qualification.

## 2026-11-10 — Rebased delivery Discovery

- Specified original-to-landed phase attribution, private source retention and
  guarded retirement after a verified rebase, preserving original gate evidence.
- Scoped the first source slice to existing completion/preservation interfaces;
  recorded the CI-to-owning-agent repair loop and independently available queue
  as adoption work for the existing validation owner.
- Implementation, managed activation and launch feasibility remain unverified.
  This is a documentation checkpoint, not a completed DBSCTR cycle or gate pass.

## 2026-11-10 — Requalify external completion on current main

- Import the separately accepted Herdr changes into the existing external-retry
  draft after its protected base advanced. Preserve the exact helper correction,
  tests, contracts, benchmark oracle and published history; no completion behavior
  or runtime deployment changes.
- Retain source-bound local qualification for unchanged inputs. Check this
  editorial update with current publication contracts and require fresh complete
  native CI on the reconciled head and current base before ordinary merge and
  guarded helper activation. Actual results remain in the private Cycle Record.

## 2026-11-10 — Refresh external-completion recovery integration

- Reconcile the retained retry correction with accepted current lifecycle source,
  including exact-tree two-parent delivery, retained coordinator amendments,
  managed-account CI repair and source-only workflow activation. Preserve their
  implementations and all published source history; update the existing draft.
- Completion retains dedicated admission, its shared writer lease, exact record
  binding and pending-lineage custody checks before native verification. No new
  command, schema, gate exception or consumer runtime operation is introduced.
- Qualification and actual delivery identities remain in the private Cycle Record.
  Managed activation follows verified merged source and exact-head approval.

## 2026-11-05 — Retained coordinator amendments (CROSS-REPO-AMEND-001)

- Added version-2 Initiative amendments for an existing Build cycle whose
  committed Discovery authority lives in a retained coordinator checkout. Bind
  its native identity, repository, exact HEAD and document closure; require that
  custody on subsequent reads and completion. No network, source fallback or
  foreign-document import is granted.
- Keep the Build Engineering Profile/checkpoint local. Preserve original
  registration, approvals, evidence and commit history; exact fresh approval
  reopens required gates. Version-1 same-repository behavior is unchanged.
- Source-only qualification covers independent Git authority, apply/replay,
  checkpoints and fail-closed drift/loss. Managed activation and real consumer
  amendment remain separately approved; no consumer readiness is claimed here.

## 2026-11-05 — Managed-account CI repair selection (CI-REPAIR-EMU-001)

- Accepted underscores in `ci-repair --github-account` so Enterprise Managed
  Users can select their existing native credentials. The 39-character bound,
  leading alphanumeric rule and other input rejection remain unchanged.
- Reproduced the original underscore rejection, then covered accepted account
  propagation, invalid input before native reads, reservation and replay refusal.
  Authentication transport, plan binding, durable budgets and merge prohibitions
  are unchanged. Managed helper activation remains separate from source delivery.

## 2026-11-04 — Operator-controlled skill activation

- Moved portable lifecycle, scope, compaction and privacy obligations out of
  global prompts and into their existing Discovery/DBSCTR owners. Removed the
  mandatory session-move handoff protocol and obsolete global routing assertions.
- Explicit DBSCTR activation lasts for the conversation, loads canonical Caveman
  and Ponytail once, and enables its existing specialist router. Stable artifacts
  and guidance are reused; applicable gates and evidence remain required.
- Final Push requires publication authority from the operator's goal or approved
  delivery plan. Caveman Commit formats Gate Commits without granting mutation
  authority. Review skills and Review/Integrate policy remain unchanged; PR-Agent
  integration is deferred to separate work.
- Source checks and independent activation review pass; private Cycle Record
  retains original red evidence and exact gates. No Gate Exception. Source
  delivery targets a draft feature PR into `main`; live adoption follows merge.

## 2026-11-04 — Exact-tree two-parent external completion (EXT-MERGE-001)

- `complete-external` now also admits an ordinary two-parent native merge object
  under the same `exact_tree` proof, when the retained head is the literal second
  parent, the pre-merge base tip was already contained in it, and the merge tree
  equals the retained head tree. Such a merge contributed no content and rewrote
  no history, so exact-tree delivery is provable without a squash.
- Imported secondary parents are anchored to the delivered history: the
  single-parent shape keeps the historical first-parent anchor; the two-parent
  shape anchors them to the merge object, where the retained head already carries
  them into the protected base. Recorded commits, gates, evidence and the receipt
  schema are unchanged; any other two-parent shape, including reconciliation
  merges whose tree differs, remains refused.
- Motivated by a completed-gates cycle whose ordinary protected merge could not be
  recorded: `final-push` miscounts imported merge ancestry when the base has not
  advanced. No fabricated completion was made; the record stayed active until
  this reviewed fix. Managed helper activation follows the update runbook.

## 2026-11-03 — CI repair benchmark requalification (CI-REPAIR-002)

- Preserved CI-REPAIR-001's signed source as merge ancestry. Its new `ci-repair`
  command changed the pinned helper SHA-256 and help output, which that cycle
  omitted from its validation closure; the hosted `helper_oracle_unavailable`
  failure is retained.
- Reconciled accepted external-merge completion, then lineage recovery and
  partitioned CI. Only this changelog and the benchmark pin fixture conflicted;
  the helper merged automatically and every validation command is preserved.
- Requalified the combined helper SHA-256 and exact help-output hashes from actual
  output on isolated Python 3.12.15, 3.13.1 and 3.14.10; 3.14.9 output is
  identical. Help changes beyond accepted main are limited to `ci-repair`.
  Workloads, profile assertions and timeouts are unchanged; no oracle is bypassed.
- Local full-union runs exceeded their unchanged evidence deadline and remain
  unavailable; 14 completed synthetic cohorts were partial evidence only. Native
  hosted CI on the reconciled head and current base, including every full-suite
  partition, benchmark/profile smoke and security analysis, is the integration
  qualification.
- Source-only delivery: no managed installation, consumer qualification, failure
  waiver or automatic repair. The superseded draft, its branch and private failed
  evidence remain retained; actual delivery identities belong to this cycle's
  private record and final report.

## 2026-11-03 — Supervised CI repair reservations (CI-REPAIR-001)

- Added explicit native-failure preflight and digest-approved attempt reservation
  through `ci-repair`, reusing the bounded authenticated GitHub reader and managed
  Git-common private state/locks. No patch execution, gate pass, cycle reopening,
  waiver, push, merge, authentication setup or automatic integration is granted.
- The three-attempt budget survives head changes, linked worktrees, process
  restarts and replacement PRs. Negative tests cover stale jobs/bases/approvals,
  denied APIs, unsafe scope/accounting, lost state, interrupted initialization,
  replay and concurrent reservation. Original automatic-repair rejection remains.
- Affected Python/CLI/publication/instruction tests pass; compatibility checks
  pass on Python 3.12 and 3.13. The original skill validator passes using the
  existing pre-commit Python environment. Full-helper typing retains 89 verified
  baseline diagnostics without new messages; this is not a clean full-helper
  typing claim. Independent helper review was unavailable due native read denial;
  primary review and validation remain the source evidence.
- Source-only delivery targets an isolated feature branch/draft PR into `main`.
  No Gate Exception or managed activation; exact-head merge approval and reviewed
  post-merge installation/consumer qualification remain separate. Actual Gate
  Commit and Final Push outcomes belong to the private Cycle Record.

## 2026-11-03 — Preserve recovery custody during external completion

- Reconcile the external-completion correction with accepted Lineage Recovery,
  validation compatibility and CI partitioning. Preserve accepted helper code
  outside the two completion admission functions; retain both source histories.
- Check pending recovery custody under the completion handler's shared writer
  lease before credentials or native GitHub reads. Approved but unapplied and
  unknown custody block completion and preview; plan-only preflights remain
  nonblocking. Rejection preserves the record, pointer and custody and releases
  owned locks. No new command, schema or recovery authority is introduced.
- Authentic interrupted-recovery fixtures reproduced four failures while two
  plan-only controls passed. All six cases pass after repair; the full completion
  suite passes 83 tests. Local compatibility passes 30 cases; publication, CI and
  measurement contracts pass 303 with one existing optional skip. Fresh Python
  3.12.15, 3.13.1 and 3.14.10 correctness cohorts retain 72 complete records and
  48 profiles without a performance comparison. Isolated exact-helper apply,
  repeat and scoped preimage rollback pass. Full recovery and independent review
  evidence remain separately owned by the private Cycle Record.
- Source delivery updates the existing draft PR. Fresh native CI and exact-head
  approval remain required before ordinary merge and guarded helper installation.
  Preserve original Gate Commits, failed evidence and accepted runtime history;
  source integration does not repeat deployment or change consumer gate results.

## 2026-11-03 — Native Initiative external-completion recovery

- Route initial completion and explicit completed retries through the dedicated
  `complete-external` admission path. Hold the shared local-mutation lease, cycle
  evidence lock and delivery-target lock, in that order. Revalidate the cycle,
  delivery, checkout and execution identity under the owned locks before native
  account selection. Keep generic completed-cycle writers blocked.
- Bind an explicit retry to its canonical filename and recorded cycle ID.
  Preserve immutable completion receipts and completion time, reject foreign
  pointers and competing writers, and recover interrupted removal of the cycle's
  own pointer. Preview and failures preserve canonical state; acquired locks are
  released when verification or later lock acquisition fails.
- Reproduce the previously missed top-level path using real schema-5 native
  Initiative registration. Validation results and exact source identities remain
  in the private Cycle Record. Source delivery is a draft PR; installation and
  consumer retry require separately approved, verified merged source. No runtime
  redeployment, gate exception or canonical-record repair is introduced.

## 2026-11-03 — Preserve native subtest reporting

Receipt schema 2 separates actual pytest subtest occurrences from unique ordinary
parent phases. Repeated and nested contexts retain distinct parent/ordinal
identities without serializing arbitrary context values. Failed children block
acceptance even when the parent passes. Native JUnit counters and per-parent
skip multiplicities reconcile child outcomes, collection skips and ordinary
teardown skips; parent coverage totals remain separate. Old flattened artifacts
remain invalid. Complete collection, required contexts, pinned dependencies,
90-minute worker bounds and native protections are unchanged.

Fresh integrated validation: 3,133 passed and one existing native-V2 binary-selection
skip, including full history-recovery and accepted external-completion tests.
The 102-case CI regression suite passes on actual Python 3.12.15, 3.13.1 and
3.14.10; scoped three-file typing and five-file compilation on those runtimes
pass. An expanded check retains one pre-existing Optional ModuleSpec diagnostic
in the unchanged accepted-main external-completion fixture; no suppression or
Gate Exception was added. Independent reviews cover subtest failure semantics
and the 679-definition helper union.

Accepted-main integration preserves history custody, offline recovery, external
completion and every validation feature. Actual three-runtime help identities
and correctness smokes completed 72 records/48 profiles without a performance
claim. The retained component passed 16 isolated commands, 48-file generation
verification and actual owner signature binding. A new exact-target rollout
preview preserves its other 47 files and disabled flags after identifying a
separate accepted-main helper installation; no live apply occurred here.

Original red subtest proof, teardown-skip review failure, native commit-path
refusal, parser merge conflict and capture refusal remain retained. Gate Commits
include `b36f9e0a`, `f80507c5`, `8acb9a16` and accepted-main integration
`72f3f062`. README and retired backlog authority were reviewed. Source-only
Final Push targets the existing feature branch and draft PR into main; fresh
complete hosted CI remains mandatory before the authorized guarded merge.
No controller/policy activation or consumer recovery occurs in this cycle.
Maintainers requalify the collector/JUnit contract with pytest changes. Rollback
must preserve complete coverage, required checks and compatible custody guards.
Actual publication, merge and separate deployment belong to private records.

## 2026-11-03 — Completion after an external merge

- Add `complete-external` for an explicitly pinned, already merged GitHub PR.
  Native account/repository/PR identity, physical Git history, protected-base
  inclusion and exact source-tree equality qualify single-parent delivery,
  including a squash. Existing profile, import/amendment, Graphify, gate,
  artifact, source and paired DVC obligations remain required. A merged PR never
  passes outstanding operational gates or manufactures a Gate Exception.
- Persist an additive, immutable `delivered_external` receipt before removing
  only its own active pointer. Preview preserves canonical state; completed
  retries preserve original completion time and recover interrupted removal.
  Preserve original Gate Commits and draft publication history. No push, PR
  creation, merge request, checkout synchronization, feedback export or cleanup.
- Exercise real disposable Git graphs and native-boundary fixtures for source
  equivalence, reconciliation, later target advances, retained deleted-branch
  heads, replacement objects, enterprise managed usernames, DVC obligations,
  exceptions, contention, concurrent edits and crash recovery. Preserve existing
  advisory-validation registration/checkpoint interfaces and qualify their
  managed-owner routing without importing unrelated lineage-recovery behavior.
- Requalify only the frozen helper/help identities on Python 3.12.15, 3.13.1 and
  3.14.9. All three smoke cohorts produce 24 complete records and 16 retained
  profiles each with unchanged synthetic source. Workloads, runtime versions and
  histories are unchanged; no performance improvement is claimed.
- Publication/instruction checks, source compilation, isolated managed rendering
  and second-apply equality retain their own evidence. The built-in skill
  validator still rejects the pre-existing project-required `trigger` metadata;
  this change preserves that metadata and does not claim a built-in validator pass.
  Source delivery is a feature-branch draft PR; managed activation follows verified
  merge. Consumer completion remains separately gated. Actual QA, Gate Commits,
  native CI and publication identity belong to the private Cycle Record.

## 2026-11-03 — Preserve managed validation compatibility

Preserved managed checkpoint/opt-out commands, registration feedback input,
new-task enrollment and post-lock checkpoint routing alongside audited history
recovery. Missing, disabled and explicit-only policy remains inert. Managed
delegation selects one real package owner, checks regular package entry files
before import, rejects foreign cached modules and never switches owners after
selection. Optional failures preserve formal results; legacy checkpoint routing,
offline recovery and gate invalidation remain intact.

Fresh affected validation: 2,909 passed and one existing native-V2 binary-selection
skip; the new compatibility test passes typing, and the helper/test compile on
Python 3.12.15, 3.13.1 and 3.14.10. Actual native registration, resume, evidence
and Gate Commit fixtures prove post-lock events and durable-record agreement.
Independent source review found no blocker; 661 existing definitions are unchanged.
The retained external component passed 16 actual isolated fixture commands and
48-file generation verification, with native identity-drift negatives and actual
API signature binding. This does not qualify enabled execution or feedback.

Three actual-runtime correctness smokes completed 72 records and 48 profiles in
total; only measured helper/help identities changed, without a performance claim.
Original missing-feature, malformed-owner and fixture-expectation failures remain
retained. Gate Commits include `42c861f0`, `0aa9fe41` and `673af415`. No Gate
Exception applies; README and retired backlog authority were reviewed. This
source-only Final Push updates the existing feature branch and draft PR into
main; fresh complete hosted CI remains mandatory before acceptance.

No live installation, validation-policy activation, controller/task execution or
consumer recovery occurred. The separate accepted-source rollout preserves the
retained component and uses its existing generation renderer/template; a bounded
read-only preview changes only helper identity and derived generation. The owner
maintains external-component compatibility and drift refusal. Rollback after any
consumer recovery must preserve compatible readers and custody guards. Actual
delivery and subsequent deployment belong to their private Cycle Records.

## 2026-11-03 — Bounded full-suite CI partitions

Replaced serial full-suite jobs with four independent partitions per selected
Python/Worktrunk lane, retaining the existing 90-minute worker limit, pinned
tools, early checks, Swift authority and native required-check names. An
always-run aggregate rejects incomplete, failed, filtered, stale or inconsistent
evidence and reconciles exact collection, execution, JUnit and skip outcomes.
Tracked module inventory prevents pre-collection omissions. Existing large test
IDs and module-level skips remain represented without truncation or exclusions.

Fresh current-main integration validation: 352 passed and one existing native-V2
binary-selection skip; affected three-file typing passed, and those files compile
on Python 3.12.15, 3.13.1 and 3.14.10. Real disposable CLI fixtures cover four
successful partitions, setup/call/collection skips and xfail, failed collection,
assertion failure, filtering, ignored modules and exit-zero partial execution.
Independent review found no remaining source blocker. Original failed boundary
checks, typing findings and eight temporary-repository signing failures remain
retained; the successful replacement isolates unsigned synthetic Git fixtures
without changing native lifecycle signing or global Git configuration.

This follow-on preserves the completed lineage-recovery cycle and its cancelled
hosted CI history. Native Gate Commits include `7125325c`, `fb48814e`, `03dbcf64`
and accepted-main integration `63b8f934`. No Gate Exception applies. README and
retired backlog authority were reviewed. Source-only Final Push updates the
existing feature branch and draft PR into main; fresh complete hosted workers and
aggregates remain required before acceptance. No helper installation, validation
feature retirement, policy activation or consumer recovery occurs. The owner
maintains partition allocation and pinned action updates; rollback must preserve
full coverage and native protections. Actual delivery belongs to the Cycle Record.

## 2026-11-03 — Audited historical lineage recovery

Added a closed, one-time recovery transaction for active native registered
schema-5 GitHub Initiative cycles whose recorded history omitted reviewed
Markdown documentation commits or one exact accepted-base merge. Exact-plan
approval, offline bounded Git proofs, disposable merge objects, immutable private
preimages/outcomes and shared locks preserve audit continuity across interruptions.
Recovered entries receive no gate credit; Review/Integrate reopens and ordinary
CI, Graphify, Final Push and protected delivery guards remain unchanged.

Validation before the final accepted-base integration: 60 source-bound behavior
cases and 363 existing cases had successful observations; original fixture failures
remain retained. Those results are historical, not reruns at the integrated source.
Fresh integration validation passes 2,817 cases, including the 2,688-case transition
matrix, real gate-admission/completion checks, two composed recovery/remediation
cases, downstream performance contracts and publication/instruction contracts.
Both composed cases fail against the actual historical result handler and pass
with the accepted transition policy. Independent critical-risk review accepted the
combined implementation and evidence boundary.

Frozen helper/help identities were requalified from actual output on Python
3.12.15, 3.13.1 and 3.14.10. Each correctness smoke retained 24 complete records
and 16 profiles; no performance comparison is claimed. Five affected Python files
compile on all three runtimes. The earlier 60-case aggregate identifies its
qualifier's Python 3.13.16, not independently captured child runtimes; no complete
Python 3.13 test-population claim is made. Fresh full native CI remains required
before acceptance or deployment.

Domain and implementation Gate Commits: `e41fedab`, `6ffb4244`; accepted-main
integration: `5ad5782b`. No Gate Exception is selected. README and retired backlog
authority were reviewed; retained private evidence stays with the cycle. The owner
maintains compatibility and vulnerability response. Rollback must preserve readers
and guards for any recovered record; old helpers must not mutate those records.

Release, Deploy and Operate are not applicable to this source-only draft delivery.
No helper installation, validation-policy activation or consumer recovery occurred.
Existing installed capabilities require preservation or an explicit retirement
before the separate targeted managed rollout. Final Push targets the feature
branch and draft PR into main; actual push, CI and later deployment outcomes
belong to the private Cycle Record. No branch, worktree or recovery data is removed.

## 2026-10-31 — Evidence rerun invalidation (PY-02)

- Evidence recording and manual gate replacement share a pure transition policy.
  Losing disposition reopens exactly later required passed gates, including an
  exception-backed failure rerun without a result-string change. Same-HEAD
  recovery cannot restore stale downstream success. History, sidecars, exception
  policy, CLI admission, schemas and failure/remediation counter meanings remain.
- Three new regression cases demonstrated the prior failure; all six new
  CLI/completion cases passed after repair. The finite policy suite passes 2,688
  cases across supported schema modes, exceptions, gate positions, evidence
  references and counter defaults, with repeated transitions and owned I/O
  boundaries checked. Full controller, completion, amendment and policy QA passes
  3,031 tests and 101 subtests, with one filesystem-dependent non-UTF-8-name skip.
  Publication/instruction contracts pass 93 tests with one optional skip; four
  affected Python files compile. Local disposable-repository checks isolate Git
  signing; original environment failures and replacement evidence remain private.
- No Gate Exception, dependency or runtime migration, managed installation or
  automatic live-record repair. Recovery retains reopened gate state and private
  evidence; fresh downstream evidence remains required. Intended Final Push is
  the isolated feature branch and a draft PR into `main`; actual delivery and
  Gate Commits belong to the Cycle Record. Full PR CI remains required for merge.
- Current-base CI exposed the newer benchmark fixture's frozen pre-PY-02 helper
  identity. Deliberate requalification retained every workload and runtime-help
  oracle on Python 3.12.15, 3.13.1 and 3.14.9: each produced 24 complete smoke
  records and 16 private profiles, with unchanged synthetic sources. Only the
  helper identity pin was refreshed; mismatch refusal remains. Original CI
  failures and baseline records remain private, and no performance gain is
  claimed. Fresh full native CI remains required.

## 2026-11-01 — PY-09 hosted Git configuration qualification

The first hosted CI run failed in both Worktrunk lanes because the macOS image
installs system Git LFS definitions. Qualified the exact complete standard LFS
definition set only when effective native attribute checks prove every cached
and untracked nonignored path has no filter. Unknown or duplicate definitions,
active filters and gitlinks remain unavailable. Qualification precedes the first
fixture add and every source status, preserving the clean-source oracle without
executing filters, wrapping Git, changing host configuration or skipping smokes.

Added 25 regressions covering dormant/explicitly unset filters, active working-tree,
repository-info and XDG attributes, changed/incomplete/duplicate definitions,
local LFS definitions, pre-add refusal and submodules. All 62 focused tests pass;
publication/instruction regression and configured hosted CI retain their own
authorities. The original failed CI evidence and completed source cycle remain
intact. No new runtime, dependency, workflow, production helper or installed
configuration is changed; no performance improvement or new baseline is claimed.

The follow-up uses Python/Security and the existing source-only gate plan.
Specification commit: `0e3edb6`; later Gate Commits and actual push/CI outcomes
belong to the private Cycle Record. Final Push updates the existing feature branch
and PR #275. Release, Deploy and Operate remain not applicable; no exception,
restart, private-evidence migration or branch/worktree removal is selected.

## 2026-11-01 — PY-09 opt-in CLI measurement foundation

Added repository-owned stdlib CLI benchmarks, frozen synthetic workload oracles,
strict version-1 evidence records and an offline report reader. Separate timing,
Git-count and optional profile cohorts retain failures, unavailable metrics and
attempt denominators. Private output, bounded process ownership, cancellation and
source/tool/fixture identity checks preserve the measurement boundary. Production
helpers, dependencies, workflows and installed configuration are unchanged.

Validation: 37 focused tests pass, including finite generated statistics,
unsafe-file/configuration refusal, cancellation and committed-source profile
smokes. Existing publication/instruction checks passed (93 tests, one optional
skip); the new modules also compile with existing Python 3.12, 3.13 and 3.14.
No root static checker or linter is configured, so no static coverage is claimed.
A full private baseline at `af3c7b3` completed 16 cells, 160 recorded attempts
and 16 warmups on Python 3.14; its offline report validated all records without
pooling or authenticating input provenance. This establishes measurement coverage,
not an optimization, cross-host comparison or whole-cycle performance gain.

Kernel Gate Commits: `356972d`, `d7bbc8a`, `085a48b`, `af3c7b3`; original Discovery
import is retained as `7b28894`. No Gate Exception is selected. CI and snapshot
measurement consumers remain separate, unlaunched slices; all DKS work is deferred.
Release, Deploy and Operate are not applicable to this source-only change.
Final Push targets the feature branch and draft PR into protected main; actual
publication and CI outcomes belong to the Cycle Record. Retain private evidence,
branch and worktree; rollback requires no installed-state or evidence migration.
## 2026-10-31 — Advanced Python boundary methods

- Added five locally authored discoverable methods: `python-process-parallelism`,
  `python-data-contracts`, `python-arrow-interchange`, `python-mutation-testing`
  and `python-durable-jobs`. Python owns conditional selection; Data shares actual
  dataframe/Arrow boundaries. Audit navigation includes these methods while full
  audit retains fourteen core lenses and architecture focus remains structural.
- Guidance distinguishes cancellation from termination, schema from value checks,
  Arrow representation/lifetime from zero-copy claims, raw mutant outcomes from
  assertion evidence, and durable handoff from replay-safe effects. Existing
  runtimes, libraries, queues, gates and Databricks platform ownership remain.
- Affected QA: 211 passed, one optional smoke skipped; five creator validators
  passed. Complete isolated projection verifies bytes/modes/resource closure,
  unrelated-state preservation and repeat diff. Three independent static cases
  cover workers, columnar/mutation boundaries and a plain library; they establish
  useful bounded advice, not native selection or engine/runtime qualification.
- Deployment uses ten exact targets, retained prior-live preimages/drift guards,
  twelve unrelated guards and repeat verification. No package installation,
  worker/database operation, mutation campaign or package publication is included.
- Implementation Gate Commit: `f6d3bdd`. Failed early/intentional checks and final
  deployment/delivery receipts remain in the private Cycle Record. No Gate
  Exception. Intended Final Push: feature branch and draft PR into `main`, retaining
  pending predecessor PRs/branches/worktrees until verified final delivery.

## 2026-10-31 — Conditional Python stack and runtime methods

- Added seven discoverable skills through existing conditional Python routing:
  Pydantic, Polars, Typer, FastAPI, Atheris, secure package-release pipelines and
  free-threaded Python assessment. Data delegates actual Polars work to the same
  method. Full Python audit keeps fourteen generic lenses; architecture focus
  adds only relevant structural methods. Known live notebook/Rust selectors and
  separately deployed guidance remain preserved; their source batch stays separate.
- Preserved complete pinned roots and required shared resources, exact licenses,
  original paths/hashes/Git blobs/modes and reversible adaptations. Corrected
  concrete framework/CLI/dataframe/fuzz/artifact/GIL examples and kept runtime,
  dependency, QA and external-action authority project-owned. The two
  release/free-threading bundles retain Experimental maturity.
- Affected implementation QA passed: 208 tests, one optional smoke skipped; eight
  original creator validations passed. Isolated projection checks complete bytes,
  modes, resource closure, unrelated state and repeat apply. Failed missing-source,
  navigation, fixture-closure and reference-registry evidence remains retained.
- Four independent static assessments cover API/CLI, data/fuzzing, release/runtime
  and a plain library. Actual methods were selected, source/contracts were traced,
  versions/tools retained and simple design preserved. These bounded synthetic
  cases and offline example probes establish no universal native selection,
  engine equivalence, fuzz effectiveness or free-threaded/runtime qualification.
- Managed deployment selects thirteen exact targets, retains prior-live preimages,
  checks drift and complete file sets/bytes/modes, and verifies repeat application.
  Nine unrelated targets remain guarded. Native client selector refresh is
  unverified; no framework/compiler installation, service/data operation, fuzz
  campaign, package build or publication is part of skill deployment.
- Implementation Gate Commit: `230b1f9`. Remaining final qualification, recovery
  and actual delivery results stay in the private Cycle Record. Intended Final
  Push: combined feature branch and draft PR into `main`, carrying pending
  Python/data and architecture mapping. Prior source PRs/branches/worktrees remain
  retained; no Gate Exception or consumer-repository remediation.

## 2026-10-31 — Python architecture assessment

- Added `architecture-patterns`, `python-project-structure` and local
  `python-architecture-fitness` through existing conditional Python routing.
  The same `python-audit` offers architecture focus, starting with those three
  lenses and component design. Full assessment now considers fourteen lenses;
  database delegation preserves the requested structural scope. Project rules,
  supported imports, simple designs and selected tools retain authority.
- Preserved two complete MIT bundles with immutable source identities, notices,
  file modes and reversible adaptations. Corrected quantity/rounding and event
  payload examples. Four creator validations, four offline example regressions
  and affected QA passed: 205 tests, one optional smoke skipped. Complete isolated
  projection verifies file sets, bytes, modes, resource closure and repeat apply.
- Independent static audits identified a declared boundary violation in a modular
  monolith and retained a small flat library. Dirty/untracked consumer evidence,
  missing guidance and unrun checks remained explicit. These bounded samples do
  not prove comparative gains, universal routing or live application behavior.
- Managed deployment uses ten exact targets with prior-live snapshots, drift
  guards, complete verification and a repeated empty diff. Existing routing is
  reconciled with the reviewed current-base source; unrelated live skills remain
  preserved. Native client selector refresh remains unverified. Recovery uses
  retained preimages and matching reviewed source through the existing owner.
- Implementation Gate Commit: `6f198da`. Remaining closure and actual deployment
  evidence stay in the private Cycle Record. Intended Final Push: combined feature
  branch and draft PR into `main`, including the pending Python/data mapping.
  No Gate Exception, consumer remediation or new checker installation.

## 2026-10-31 — Python and database specialist mapping

- Added 21 discoverable skills: five Python techniques, six DuckDB/ClickHouse
  bundles, eight stable Databricks bundles, Python database boundaries and
  `database-audit`. Extended existing Python/Data routing; `python-audit` now
  considers eleven language lenses plus applicable database concerns. No new
  PostgreSQL or dbt skills. Ordinary work selects the smallest relevant set;
  explicit audits produce findings and ordered refactor batches by default.
- Retained 19 complete pinned upstream bundles, licenses/notices, original
  hashes/blobs/modes and reversible adaptations. Databricks material remains
  service-scoped. Corrected concrete example issues in retry/ownership/typing,
  aggregate windows, checkpoint recovery, lineage and asynchronous results.
  Per-file modification notices and existing exact-upstream whitespace policy
  preserve redistribution and reconstruction requirements.
- Affected QA passed: 165 tests, one optional skip; all 22 selected creator
  validators passed. Complete isolated projection verified bytes, modes, local
  resource closure, unrelated-state preservation and repeat-apply idempotency.
  Two independent synthetic audits and six routing scenarios preserved target
  source and selected tools; 16 offline snippet cases checked statement states.
  These are bounded samples, not live engine qualification or effectiveness gains.
- Managed installation uses 29 exact targets with a prior-live drift guard and
  complete verification. Existing local Django routing and independent skill edits
  are preserved. Native client catalog refresh remains unverified; no database,
  warehouse, notebook, credential or remote job operation is part of deployment.
  Prior-live snapshots and reviewed source support recovery through the same owner.
- Implementation Gate Commit: `132a435`. Other Gate Commits and actual deployment
  results remain in the private Cycle Record. Intended Final Push: feature branch
  and draft PR into `main`; actual push/PR identity is recorded there. No Gate
  Exception or consumer-repository remediation.

## 2026-10-31 — Notebook, host configuration and Rust/Python guidance

Added official marimo notebook, Jupyter conversion and WASM guidance plus original
Chezmoi, PyInfra and Python/Rust methods. Prefect is excluded by user choice.
Python and platform tables own the six conditional routes; existing live-kernel,
project-version, validation and deployment authorities remain intact. Three
complete official bundles retain 22 original files, exact Apache-2.0 notices and
20 reversible adaptations. Review corrected reactive examples, configuration and
version-dependent browser claims; no community tree was copied into local methods.

Validation: 116 affected tests passed and one skipped; all six creator validators
passed, 47 fenced Python examples parsed, and controlled example checks retained
original failures and corrections. An unchanged subprocess helper produced an OS
process-group permission failure during the initial broader run; unchanged
requalification passed, without establishing its underlying cause or a fix.
Formatting and missing-final-newline patch reconstruction failures were corrected
before the passing source checks. No failed evidence or assertion was removed.

Six predeclared positive native tasks selected the intended skills and passed
independent decision review, with 21 full returned-content read proofs. Actual
native totals: 688,900 input tokens, including 563,456 cached input tokens; 5,899
output and 477 reasoning tokens. This single-arm smoke has no baseline or
negative controls and establishes neither comparative savings nor universal
trigger reliability. Target frameworks, hosts, browser runtimes and Rust builds
were not executed.

Managed deployment verified 59 files: 57 canonical files and two reviewed routing
projections preserving unrelated live Python guidance. Complete file sets, bytes
and modes matched after two applies, with empty diffs; scripts were excluded and
configured hooks absent. Existing core and marimo-pair files were preserved.
Native CLI catalog observation found all six entrypoints; Desktop refresh is not
claimed. Recovery preimages and qualification evidence remain private.

Kernel Gate Commits: `aad25d4`, `7757b20`, `c38a70f`, `c21e1a5`, `752849a`.
Final Push targets the feature branch and draft PR into protected main; actual
publication, CI and ordinary merge outcomes belong to the Cycle Record. Release
and Operate are not applicable to guidance installation. Retain branch/worktree.

## 2026-10-31 — Infrastructure and framework specialist follow-up

- Added three official Pulumi bundles and the reviewed Django/DRF bundle, plus
  original Hetzner Cloud and Dagger guidance from official sources. Existing
  Python/Cloud routes select them conditionally. Preserved complete selected
  resources, exact licenses, immutable original identities and reversible patches;
  Terraform remains excluded. Corrected reviewed Pulumi identity/EKS and Django
  query, permission, transaction and serializer examples.
- Current-base union regression: 211 passed, one optional native smoke skipped;
  six original-creator validations and independent source reviews passed. Six
  declared native cases selected required guidance and respected read-only scope.
  Independent decision quality was three passes and three partials: omitted URN
  constituents, omitted Django object/create/list detail and unsupported
  selected-version Dagger API compatibility. Core diagnoses were sound; no
  application, SDK/provider, database or engine execution was claimed or observed.
- Retained all six calls and twelve full method-read proofs. Native usage was
  420,695 input, 345,472 cached input and 3,869 output tokens, separate from the
  earlier 46-call comparison and four repair checks. This single-arm smoke
  establishes no comparative effectiveness, universal trigger or savings claim.
- Deployed 75 canonical files and one reference projection through exact targets,
  verifying first-apply empty diff, repeated application, complete files/bytes/
  modes and preserved audit guidance/core. Operational dependencies and accounts
  were not installed or changed. Recovery preimages and reviews remain private.
- Main acquired Python-audit during the router PR's CI. Reconciled both approved
  scopes and amended delivery to one current-base PR requiring every gate and
  Gate Commit from both cycles. Original router CI passed all eight checks on its
  prior base and remains historical evidence. Fresh current-base CI is required
  before the requested ordinary merge. No check was waived; no Gate Exception used.
  Cycles `SKILL-ROUTER-001` and `INFRASTRUCTURE-SPECIALISTS-001` retain final
  closure and actual delivery. All branches/worktrees remain preserved.

## 2026-10-31 — Native specialist-router qualification

- Added opt-in native automatic-selection evaluation with private raw evidence,
  real usage fields, observed method reads and independent decision review.
  Retained 46 initial calls plus four separately frozen repair checks. Held-out
  routing tied at 16/16 per arm; five initial answers were partial. Held-out input
  increased 6.1%, so no end-to-end saving or universal reliability is claimed.
- Shortened two descriptions, removed duplicate Python routing and unconditional
  reference hops, and retained complete resources/licenses/reversible provenance.
  Both original omission controls failed; a bounded physical-sibling resolver
  fixed symlink registration lookup. Two recovery and two negative repair checks
  passed. Explicit disablement and project/lifecycle authority remain unchanged.
- Scoped offline regression passed; original creator validated both changed
  vendor entrypoints. Deployed 42 canonical files and two reconciled instruction
  overlays with exact targets, repeated application, empty diff and complete
  bytes/file sets/modes. Unrelated live core and Python-audit text was preserved.
  Native CLI catalog observed all three changed discovery entries; Desktop
  refresh and operational SDK/cloud/device execution are not claimed.
- Cycle `SKILL-ROUTER-001` retains original failures, source identities, independent
  reviews and recovery preimages. No Gate Exception. Kernel commits include
  `10be04f`, `9e0aa0a`, `76b94fb`, `14f0c68` and `2f7d4b9`. Intended delivery:
  feature branch/draft PR to `main`, followed by requested ordinary merge after
  fresh native CI and protections; final closure records actual outcome.

## 2026-10-31 — Repository-wide Python audit

- Added `python-audit`, a report-only entrypoint composing all six current Python
  specialists and existing QA. It records snapshot/environment and actual lens
  coverage, separates defects from opinions/options/hypotheses, and returns ordered
  refactor batches with compatibility, tradeoffs and validation. Remediation stays
  separately scoped; vendored bundles and provenance are unchanged.
- Packaging regression failed for the absent wrapper before implementation.
  Affected QA and all seven skill-creator entrypoint validations passed. Isolated
  delivery verified complete dependencies, resource closure, unrelated-state
  preservation and repeated-apply idempotency.
- Independent synthetic exercises covered a full six-lens review of eleven Python
  artifacts and a sampled review with a missing performance skill. Both exposed
  concrete contract defects, preserved policy and target bytes, and distinguished
  review coverage from unrun checks and unmeasured performance. They establish no
  broad effectiveness gain; reports and actual results remain private evidence.
- Installed three wrapper files plus the existing specialist-guide update through
  two exact targets. All 46 composition files matched source and repeated apply
  produced an empty diff. Native client selector refresh remains unverified.
- Implementation Gate Commit: `48ab56d`. Intended Final Push: feature branch and
  draft PR into `main`; actual delivery is recorded in the Cycle Record. No Gate
  Exception or target-repository remediation. Recovery restores the prior guide
  and reviewed wrapper generation through the same distribution owner.


## 2026-10-31 — Conditional platform and language specialists

- Added 17 independently discoverable skills for shell reliability/testing,
  Linux/macOS diagnosis, Podman/Quadlet, async Python, modernization review,
  Kubernetes/Helm, GCP/GKE and the four selected official Modular Mojo bundles.
  Added thin Shell/Mojo modules and shared progressive selection guidance;
  preserved existing project tools, lifecycle ownership and authorization.
- Retained complete selected resources, immutable original blobs, exact licenses
  and reversible adaptations for 13 vendor bundles. Corrected reviewed helper,
  cancellation, credential, chart, storage and GPU arithmetic examples. Scoped
  regression/publication/distribution checks: 159 passed, one optional native
  smoke skipped; all 17 original-creator entrypoint validations passed.
- Independent ten-case baseline and candidate planning checks selected the same
  specialist sets in nine cases; the candidate used fewer GKE entrypoints in one.
  Both recovered a named sibling from a cached catalog and identified Helm library
  defects. The common full catalog and limited sample prevent a demonstrated
  reliability or token-saving claim. Vendor entrypoints total 45,730 characters
  versus 152,821 originally; complete resources remain available on demand.
- Deployed 115 canonical files and one reconciled core entrypoint through exact
  chezmoi targets, with scripts excluded. Repeated application/diff, complete
  bytes/file sets and declared projected modes passed. Preserved unrelated live
  core instructions using a privately retained disjoint three-way overlay.
  Native catalog refresh and actual Helm/Mojo/GPU/cloud/cluster execution were
  not observed; filesystem deployment does not claim those capabilities.
- Terraform excluded. Pulumi, Hetzner, Dagger and Django remain researched
  candidates; no bundles or operational tools for them were installed.
  No Gate Exception. Kernel commits include `b2a44e8`, `f53ffb1`, `ca653b9`,
  `a98cf27` and `bd69f2c`; final closure/evidence and recovery preimages remain
  in cycle `PLATFORM-SPECIALISTS-001`. Intended Final Push: feature branch and
  draft PR against `main`, followed by the explicitly requested ordinary merge
  only after fresh native CI and current-base protections pass.

## 2026-10-31 — Python specialist typing reconciliation

- Integrated the current core typing policy while preserving conditional specialist
  selection and project-owned tools. Replaced an inherited blanket ty-rule ignore
  recipe with independent inventory, a conflict census, retained diagnostics and
  actual exit status, plus separate setup and remediation acceptance.
- A focused regression failed before repair. The union affected suite passed with
  148 tests and one optional native-runtime smoke skipped; all four original skill
  validators passed. Independent review found no remaining substantive conflict.
  Complete bundle and reversible-patch inventories were regenerated and verified.
- Updated the four affected deployed recipe/provenance files through the same
  seven-target workflow. All 62 files matched source after repeated application,
  with an empty diff. The current client catalog lists all four specialist skills;
  the earlier six-case evaluation remains a limited planning smoke test.
- Preserved the original completed cycle and its successful CI. Follow-up cycle
  `PYTHON-SPECIALISTS-002` owns reconciliation, profile adoption, fresh evidence and
  delivery to the existing feature PR against `main`. No Gate Exception. Native CI
  must cover the reconciled head and current base before the requested merge.

## 2026-10-31 — Core Python typing coverage

- Added concise project-selected, ty-first typing obligations to existing DBSCTR,
  Discovery and QA across relevant phases; retained one temporary legacy-checker
  note with separate retirement. No new skill, module, checker or shared wrapper.
- Included tests/notebooks and environment bindings; separated inventory,
  completed analysis, diagnostic failures and precision limitations. Setup cannot
  waive required typing failures; bounded repairs preserve runtime contracts.
- Validation: four regression tests red before implementation; affected suite
  96 passed and one optional native-runtime smoke skipped. Three independent
  scenarios passed; reversed exclusion/empty-scope/blanket-ignore policies rejected.
  Publication checks passed. Creator validation retains the pre-existing
  `trigger` metadata incompatibility in DBSCTR/Discovery; QA validated.
- Gate Commits: `f6c1071` (domain), `be5af55` (implementation); final closure is
  recorded in the private Cycle Record. No Gate Exception or managed installation.
  Intended delivery: feature branch and draft PR against `main`; actual delivery
  is recorded by the lifecycle and final response. Activation follows merged source.

## 2026-10-30 — Python typing coverage Discovery

- Defined full-scope Python typing across existing lifecycle phases, including
  tests, notebooks, environment bindings and truthful diagnostic outcomes.
- Selected ty-first migration guidance with a brief temporary legacy-checker note;
  detailed comparison and remediation remain consumer-owned. No new skill.
- Recorded source-only delivery and later exact managed installation/qualification.
  No shared instructions, checker implementation or installed behavior changed.

## 2026-10-30 — Conditional Python specialists

- Added independently discoverable modern Python setup, design, property-testing
  and performance bundles. The Python module selects guidance from task evidence;
  the project retains tooling policy, QA retains validation, and DBSCTR retains
  lifecycle ownership. Loading guidance adds no coordinator or approval gate.
- Preserved complete licensed upstream resources at reviewed immutable pins, with
  reversible adaptations and full-file inventories. Recipes respect existing
  runtimes, tools, layouts, dependencies and scheduled CI. Updates remain reviewed
  maintainer actions; automatic release/debt scanning is outside this change.
- Validation: 100 affected tests and four original skill validators passed.
  Independent review corrected an upstream claim about unsatisfiable property-test
  assumptions. Six paired planning cases agreed on selection and preserved policy
  and required evidence; both serializer probes detected the supplied defect.
  Different probe corpora and the small sample establish no effectiveness gain.
- Applied only the four bundles and three routing/provenance targets through the
  existing distribution owner. All 62 installed files matched source; repeated
  application and an empty diff verified idempotency. Live client discovery is
  unverified and may require refresh. No provider settings or project tools changed.
- Implementation Gate Commit: `f569e43`. Recovery uses retained prior source and
  matching inventories through the same exact-target workflow. No gate exception.
  Intended Final Push: feature branch and draft PR into `main`; actual delivery,
  native CI/merge checks and private evaluation receipts remain in the Cycle Record.

## 2026-10-24 — Explicit checkout use from Codex clients

- Reconciled managed instructions, DBSCTR, Discovery and skill-authoring guidance
  with the existing explicit-checkout implementation. Codex CLI and Desktop can
  retain their conversation while commands use the selected task working directory
  and edits use absolute paths; Desktop attachment is not a lifecycle prerequisite.
- Retained Worktrunk ownership, protected-primary refusal, clean state, committed
  profile/base validation, exact launch approval, native permissions and unavailable
  actor attribution. No helper execution or gate semantics changed.
- Isolated disposable Git fixtures from host commit-signing requirements through
  local fixture configuration; test assertions and actual signing policy are intact.
- Updated only the three selected shared skill entrypoints and two managed
  instruction files through the existing distribution owner. Byte/target checks
  passed; live client catalog refresh and fleet rollout are not claimed.

## 2026-10-23 — Digest-bound Initiative authority amendment

- Added offline `initiative-amend` preflight/apply, exact terminal or chat-asserted
  approval, immutable original registration/import and an ordered effective chain.
  Durable preimages, envelopes and deterministic outcomes support exact retry;
  ordinary progress remains readable without permitting stale approval replay.
- Reopened required gates with fresh evidence, preserved failures/exceptions in
  history, and required recorded exact-closure checkpoints plus HEAD validation.
  Shared native-writer locks, source/destination/index checks, no-fetch reads and
  sanitized results retain the operational old-client exclusion prerequisite.
- Validation: 70 amendment cases, 152 registration/native/Forgejo compatibility
  cases and 45 affected lifecycle evidence cases passed serially against unchanged
  source, plus configured publication/instruction checks and Python 3.12 compilation.
  Independent critical review findings were remediated and regression-covered.
- A one-time approved source-only bootstrap retained original authority and failed
  evidence while reconciling the prerequisite specification; the mechanism was
  not used on itself. No required-gate failure waiver or dependency was added.
- Python/Security source delivery only; no installation, live amendment, retirement
  or cleanup. Implementation Gate Commit: `5480183`; authority Gate Commit:
  `bcf38ab`. Final checks, artifact reviews and actual push remain in the private
  Cycle Record. Intended Final Push: feature branch and draft PR into `main`.

## 2026-10-23 — Operator-approved native PR merge policy

- Added the explicit single-PR native GitHub route to shared review/lifecycle
  guidance and managed OpenCode instructions. Consent binds repository, PR head,
  target and ordinary merge consequence; strict native protections enforce the
  current tested base. No human GUI action or new merge engine is required.
- Retained actual cycle-gate evidence or documented scope exemptions, authenticated
  successful CI, native permissions, branch retention and verified remote outcome.
  Unavailable automation diagnostics remain non-authorizing; no admin bypass,
  automatic merge, branch/worktree deletion or CLI behavior change is included.
- Failing-first instruction regression retained; affected publication/instruction
  checks passed 89 tests with one existing optional skip. The PR-review skill passes
  its original creator validator. The unchanged DBSCTR `trigger` frontmatter fails
  that validator on both the installed baseline and candidate; it is not changed
  by this bounded policy revision. Independent review and final gate evidence are
  retained in the private Cycle Record.
- Modules: Security and ML/AI. Source-only delivery; no live instruction activation
  or merge is performed by this cycle. Intended Final Push: feature branch and
  draft PR into `main`; activation remains separately authorized after merge.

## 2026-10-21 — Native credential child home

- Kept the controlled Git transport's home isolated while binding only its
  get-only credential child to the current operating-system UID's home before
  native Keychain discovery. Invalid account-home metadata refuses safely;
  store/erase still perform no lookup or mutation.
- Retained failing-first evidence and a real isolated-child regression, denied
  metadata cases and existing Git/configuration boundaries. Native successful
  credential retrieval and controlled read-only comparison fetch passed for the
  source candidate; no credential bytes or private endpoint entered source.
- No new dependency, Gate Exception, helper installation or service change.
  The Cycle Record owns final checks/review and actual delivery. Managed rollout
  and first local consumer remain separate required qualifications. Intended
  Final Push: existing feature branch and draft PR to `Saltiola7/dotfiles-ai:main`.

## 2026-10-21 — Native Keychain query compatibility

- Split exact metadata/reference enumeration from reference-bound single-item
  password retrieval; reject ambiguity and changed attributes before releasing
  a credential. Both reads deny UI and preserve get-only storage behavior.
- Retained the failing-first unsupported data/all-matches regression; validation
  covers native CF ownership, synthetic reference/data outcomes and a real
  metadata-only nonexistent selection that cannot request password data.
  The private Cycle Record retains scoped checks, deadlines and final outcomes.
- No new dependency, Gate Exception, credential enrollment or installed change.
  Native successful password retrieval and controlled private fetch remain
  rollout qualifications. Intended Final Push: existing feature branch and
  draft PR to `Saltiola7/dotfiles-ai:main`.

## 2026-10-21 — Forgejo local-only source

- Added typed Initiative schema 2 and native Cycle Record schema 6 for explicit
  Forgejo local-only launch, exact approval, controlled comparison-base fetch and
  strict record persistence. Existing GitHub schema 1/5 behavior is retained.
- Added zero-network `complete-local` with immutable exact-source evidence and
  pending manual delivery. Final Push refuses this mode; unpublished work stays
  protected from removal. No remote Forgejo mutation is enabled.
- Validation covers synthetic identity/transport/Keychain selection, registration,
  completion, configured Git helper refusal, interruption and compatibility,
  plus configured publication/instruction, native Swift and pytest authorities.
  The private Cycle Record retains actual outcomes, initial failures and commits.
- No Gate Exception or new dependency. No installed helper, cloud session or
  service is changed. Verified integration, managed rollout and real-consumer
  qualification remain required. Intended Final Push: feature branch and draft
  PR to `Saltiola7/dotfiles-ai:main`.

## 2026-10-16 — WORKFLOW-REGRESSION-TELEMETRY source

- Added typed non-authorizing feature snapshots and classified public diagnostics
  within existing lifecycle evidence. Bounded atomic queue retains failures,
  expires/coalesces before overflow, and exposes unavailable storage distinctly.
- Added internal opted-in Final Push feedback flush with exact generated policy,
  native account/host, finite deadline/attempts, reclassification and destination
  marker dedup. Pending/published destination bindings survive approved changes;
  ambiguous create never blindly retries. No new CLI flags or Incident mutation.
- Added automatic CLI-owned intervals under the existing phase ledger, strict
  additive metadata validation and versioned phase-report coverage. Crashes stay
  incomplete; preflight/unassociated startup cannot fabricate cycle attribution.
  No full-primary, causal speed, token/cache/cost or live qualification claim.
- Validation uses synthetic queue/crash/lock/consent/transport/telemetry fixtures,
  native disposable cycle recovery and instruction/publication/compatibility
  suites. Critical review corrections and original failed checks remain in the
  Cycle Record, which owns final gates and actual delivery, not this entry.
- No Gate Exception, new dependency/parallel data store, external diagnostic
  publication, host activation, rollback migration, cleanup or restart. Intended
  Final Push: feature branch and draft PR to `Saltiola7/dotfiles-ai:main`.

## 2026-10-16 — WORKFLOW-MERGE-CLEANUP source guards

- Extended the existing foreground supervisor with the narrow `--remove` mode,
  canonical target/refusal checks, the same inherited reservation descriptor,
  durable existing-owner attempt evidence and native Worktrunk branch retention.
  Unknown outcomes require observation before any new explicit attempt.
- Added strict schema-2 non-authorizing checker selection, descriptor/target/open-
  description validation, original cycle/birth/gate/backup checks and conservative
  DVC/artifact/process guards. Unrelated legacy manual inspection stays unchanged.
  Synthetic default/PR/ancestry predicates are not fresh runtime evidence.
- Native disposable descriptor propagation passed for Worktrunk 0.80.0. Full
  coordination remains unqualified: macOS rejected the proposed same-file POSIX
  lease; post-confirmation rechecks are not atomic fencing. No lock sidecar,
  fabricated actor proof or silent launch-override removal was introduced.
- Actual strict retirement remains blocked for ownership, handoff, fresh-default
  producer and coordination capability. No automatic removal or branch deletion
  is enabled by source delivery. Primary retains final gate/review results and
  earlier failures; live visibility skips remain explicitly unqualified.
- No Gate Exception, new dependency/registry, host activation, production removal,
  primary/session change, data upload/migration, cache GC or restart. Intended
  Final Push: source feature branch/draft PR to `Saltiola7/dotfiles-ai:main`.

## 2026-10-17 — WORKFLOW-CI-CONTRACTS source

- Added strict schema-1 CI mapping/evidence inspection to existing `check pr-review`:
  committed trusted-base definitions, segment globs, cyclic reverse dependencies,
  native changed paths/tested merge parents and visible missing/non-success checks.
  Unknown configuration/toolchain classification conservatively requires all
  declared checks; branch self-exemption, ambiguous producers and stale evidence
  reject. No consumer map/workflow or dependency change.
- Kept native producer/base/default/permission qualification, live watch execution,
  durable repair accounting and waiver admission unavailable. Supplied green JSON
  remains blocked; no mutation, automatic unrelated-pending exemption or restored
  repair budget is inferred. Existing bounded watch/repair guidance stays intact.
- Validation: retained failing-first evidence; focused schema/closure/producer and
  native disposable Git fixtures, instruction/publication checks and compilation.
  Cycle Record owns final affected gate results, review and Gate Commit identities.
- No Gate Exceptions, host apply, production publication/removal, guest update or
  restart. Intended Final Push: source feature branch/draft PR into
  `Saltiola7/dotfiles-ai:main`; activation remains separately gated.

## 2026-10-16 — WORKFLOW-INTEGRATION-REVIEW source

- Added intent-driven `dbsctr-pr-review` and references from DBSCTR/integrate/QA;
  kept existing improvement-batch admission separate and consumer CI untouched.
- Added read-only Recommendation/policy preflight through the existing `check`
  command: strict bounds/identities, exact-repository defaults/admin restrictions,
  unchanged birth snapshot and validated generated bytes. Host activation is not
  required for source registration; absent/unqualified authority cannot escalate.
- Added native local merge-parent/gate-ancestry and ordered-prefix rebind checks.
  Unknown remote/default/base/producer/permission evidence stays blocked. Repair
  entry blocks across changed heads/restarts until durable accounting qualifies;
  completed records remain retained as `completed_unmerged`, without retirement.
- Validation includes red/green instruction and decision fixtures, actual
  disposable policy-validator activation/replacement/linked-checkout cases and
  native temporary Git ancestry. Review remediation preserves earlier failures;
  the Cycle Record owns final gate results and critical review, not this entry.
- No Gate Exceptions, new workflow engine/dependency, consumer CI refactor, legacy
  import/detection claim, live automatic merge policy, host apply, cleanup or restart.
  Intended Final Push: source feature branch/draft PR to `Saltiola7/dotfiles-ai:main`.

## 2026-10-16 — WORKFLOW-DVC-PRESERVATION source

- Added birth-bound generated-policy consent, exact committed output declarations,
  targeted native uploads and private version-1 attempt/preservation evidence.
  Legacy push assertions stay readable but are not remote preservation proof.
- Qualified native file-presence fixtures for DVC 3.67.1/dvc-data 3.18.3 and owned
  local-directory remotes. Directory closure remains unavailable, including present
  `.dir` objects with missing members and warm/cold caches. No payload-integrity
  claim, private DVC API or guessed remote-object verifier.
- Hardened explicit cache bootstrap: repository namespace, aliases/ownership,
  independent protected mutable state, same-filesystem reflink qualification,
  dirty/uncached-output retention and post-write effective configuration checks.
- Critical source review fixes preserve interrupted upload state with strict fsync,
  bind validation to consumed policy bytes, protect metadata parents and nested
  state, sanitize private filesystem failures and reject unknown observation fields.
- Validation retains initial reds, review failures and the broad fixture failure.
  The approved `tests/test_dbsctrctl.py` amendment canonicalizes only its synthetic
  cache path; runtime alias refusal is unchanged. Current default-branch source is
  reconciled without rewriting delivery facts, requirements or dependency edges.
  Final gate results and Gate Commit remain owned by the Cycle Record.
- No Gate Exceptions or production uploads, hydration, cache migration, GC,
  deletion, host activation or service restart. Disposable native fixtures use
  synthetic local remotes. Intended Final Push: feature branch and draft PR into
  `Saltiola7/dotfiles-ai:main`.

## Unreleased — WORKFLOW-SAFETY-INVENTORY source

- Added bounded, paginated native/legacy metadata inventory with explicit
  repository seeds, private reports and path-free agent output. Size/data scans
  and deletion eligibility are excluded; incomplete evidence stays retained.
- Kept cleanup, DVC upload, merge and installed host behavior unchanged. Validation
  uses the frozen broad lifecycle suite, final inventory/compatibility fixtures,
  publication/instruction tests and Python compilation. The earlier live-edit
  validation failure is retained and superseded by frozen-tree evidence; reviewed
  symlink, bounded-correlation and timeout-cursor gaps have regression coverage.
- No gate exceptions or deployment/restart. Discovery import: `9a83c84`; source
  Gate Commit and actual push outcome belong to the Cycle Record. Intended one
  Final Push: normal feature branch plus draft PR to `Saltiola7/dotfiles-ai:main`,
  never a direct default-branch push. Runtime activation and other slices remain
  pending independently.

## Unreleased — workflow-convergence Discovery

- Specified bounded native inventory, immediate preservation-verified retirement,
  PR/affected-CI integration and sanitized regression feedback. Conservative DVC
  directory verification and cooperative-removal limits remain explicit.
- Reconciled new-cycle precedence without rewriting old cycles or enabling runtime
  automation. Implementation, activation and remediation remain pending; no gate
  pass, data upload, merge or deletion is claimed by this Discovery entry.

## 2026-10-08 — EARLY-DELIVERY-CHECKS

- Reuse repository publication validation before Discovery handoff and run cheap
  publication/instruction contracts before the full CI suite. Include downstream
  instruction consumers when selecting affected tests.
- Distinguish nonsemantic editorial remediation from material Discovery changes;
  retain explicit writable-scope amendments, exact changed-plan approval, import
  provenance, failed evidence and passing replacement evidence.
- Validation: 58 affected publication/instruction tests passed after the intended
  red check; full supported-Python CI remains required. No Gate Exceptions.
- Source-only delivery; no live activation or release. Intended target: feature
  branch and draft PR into `main`. Gate Commit and actual Final Push identity
  remain in the Cycle Record. Import narrowing remains deferred.

## 2026-10-07 — CHAT-APPROVED-BEGIN

- Added `begin --approval agent-confirmed` for explicit chat-approved Initiative
  plans; default interactive confirmation and all digest/checkout/target checks
  remain. Approval provenance distinguishes caller assertion from terminal input;
  native actor attribution remains unavailable and transcripts are not stored.
- Updated OpenCode/Codex routing and shared lifecycle guidance. Older approval
  records remain readable; deploy the compatible reader before instructions and
  retain it when rolling back after new-method records exist.
- Regression covers both confirmation routes, stale/changed state, missing
  digest, non-Initiative rejection and unchanged approval on resume. Earlier red
  and instruction-contract failure evidence remains in the cycle. Deployment,
  final validation and actual delivery results are recorded in the Cycle Record.
- Intended delivery: feature branch and draft PR into `main`; package release
  not applicable. Existing native-update and Host-recovery cycles remain intact.

## 2026-10-07 — SDK-PR-HISTORY

- Restricted current draft-PR selection to open same-owner PRs, preserving merged
  and closed history when a feature branch is reused. Multiple open matches and
  non-draft or mismatched targets still fail validation; no record schema changed.
- Both batch publication and cycle Final Push use the corrected shared function.
  Regression covers historical matches, fork-owner exclusion, creation when only
  history exists, and rejection of ambiguous/non-draft current matches.
- Focused regression passed on Python 3.12 and 3.14; affected delivery/batch tests
  passed after correcting the test fixture. Earlier failed/timeout evidence stays
  retained. Helper and test syntax checks passed.
- Deployed only the two reviewed changes to the installed helper and configured
  chezmoi source, retaining preimages and all unrelated recovery changes. Function
  equality and the deployed regression passed. SDK shell cycle Final Push then
  verified its existing draft PR successfully without changing historical PRs.
- Gate Commits: `310174a` (contract), `cc91fb6` (implementation). No exceptions;
  package release not applicable. Intended delivery: feature branch and draft PR
  into main; actual Final Push result remains in the Cycle Record.

## 2026-10-03 — WORKTRUNK-NATIVE-WORKSPACES-R3

- Implemented INT-022–INT-031: Worktrunk owns task checkout management; native
  sessions own cwd; the shared CLI registers explicit linked checkouts and retains
  lifecycle evidence, protected-base delivery and schema-3/4/5 history.
- Replaced wrapper-only Initiative approval with exact interactive CLI confirmation,
  fresh authority rechecks and atomic confirmation provenance. Arguments, environment
  claims and historical runtime metadata never authenticate a current native actor.
- Added in-place adoption with immutable preimages, state-bound confirmation and
  unchanged cycle IDs, failed gates and uncertain legacy operations. Added a bounded
  foreground launch guard with explicit limitations and operator-only override.
- Added explicit external-cache/reflink-only DVC bootstrap and a read-only Worktrunk
  pre-remove eligibility check. Missing process evidence, dirty/private data,
  unverified Git delivery and retention failures refuse removal. No cache GC occurs.
- Retired custom task allocation, transparent routing, typed task controls and
  Codex receipt/requalification transport. Native role permissions and private CLI
  projections are checked separately; unqualified Incident, worker and federated
  capture operations fail closed rather than accepting forged identity or digests.
- Validation: affected pytest scopes, full lifecycle-core regression, Python 3.12
  compilation, rendered chezmoi/guest configuration, native Worktrunk/DVC removal,
  Codex 0.155.1 sandbox boundaries and 24 stock OpenCode 2.0.21 permission cases.
  One core filesystem case is unavailable on filesystems rejecting non-UTF-8 names.
  Failed-before tests covered confirmation, stale state, private output, process
  inventory, output overflow, worker/capture authority and permission flag ordering.
- Gate Commit: `b14db1e`. Evidence and remediation history remain in the private
  Cycle Record. Primary review completed; independent review was unavailable through
  permitted tools. Dependabot input is unavailable because repository alerts are
  disabled. Gate Exceptions: none.
- Source-only delivery. Existing worktrees, conversations, archives, caches and live
  services were not migrated. Native UI/config loading, guest/large-history rehearsal
  and live cutover remain separately qualified and approved. Intended Final Push:
  feature branch `dbsctr/dbsctr_v3_lifecycle/WORKTRUNK-NATIVE-WORKSPACES-R3` and a draft
  PR into protected main; actual publication belongs to the Cycle Record.

## 2026-10-01 — OPENCODE-V2-NATIVE-AUTHORITY

- Added read-only V2 session/message actor selection and message-qualified tool
  completion proof. Mixed databases reject incomplete migration and stale V1
  fallback. Null session-level agent uses exact assistant evidence; canonical
  V2 Vertex identity is retained without rewriting prior activations.
- Updated continuation actor, handover and operation checks through shared native
  selection. V2 finish requires persisted terminal evidence and refuses running
  or background shell completion. Codex keeps its separate native authority.
- Red evidence: 16 failures reproduced missing V2 support, stale legacy fallback
  and unchecked completion. Passing evidence: 211 affected V2/lifecycle/legacy/
  checkout-continuation/Codex tests; 9 activation/runtime tests with 21 subtests;
  73 V2/lifecycle checks on Python 3.12.14. The generated native V2.0.21 fixture
  passed actor and successful write/shell terminal-proof checks. No live database
  or installed runtime was modified by these checks.
- Source-only compatibility, not adapter or deployment qualification. Reporting,
  native consent, background recovery, Desktop and fleet cutover remain downstream
  obligations. No dependency changes; Dependabot input unavailable because alerts
  are disabled. Review is primary-owned; no independent reviewer was available
  through the permitted tools. Gate Exceptions: none.
- Intended Final Push: feature branch and draft PR into main. Exact Gate Commits
  and publication outcome are retained in the Cycle Record. Existing V1 recovery
  archives, cycle records and Codex semantics remain supported.

## 2026-09-29 - Scheduler First-Open Race

- Serialize the initial schema-version read and seed inserts with a SQLite write
  reservation, preventing concurrent first callers from duplicating metadata.
- Preserve existing migration, corruption refusal, worker-cap and cadence rules.
- Add a deterministic competing-connection regression for the hosted CI failure
  in PR #188. No scheduler deployment or continuation-pair change is included.

## 2026-09-24 - Checkout-Independent Continuation Core

- Separated schema-5 record structure from historical source availability; added
  explicit repository-local registration bindings and version-2 continuation
  controls without rewriting Cycle Records or changing version-1 response shapes.
- Added generation-fenced release, replay-safe route versions, and the explicitly
  approved INT-049 route-only quiescence recovery for invalid legacy targets.
  Recovery grants no target-write authority; native identity, exact consent,
  retained operation evidence and live attachment validation remain required.
- Kernel Gate Commit: `ce4dfd3`. Final recorded continuation/Codex scope passed
  119 tests. The affected legacy helper suite passed 200 tests with one skip and
  42 subtests; existing OpenCode adapter regression scope passed 25 tests. Python
  compilation and diff checks passed. A discovered physical-journal recovery
  regression was repaired and its interrupted-storage test passed.
- Operator explicitly deferred independent review until before adapter rollout
  or any live v2 activation, with the operator as review owner, and authorized
  core merge after all remaining automated gates and GitHub checks pass. This is
  the only approved review exception; tests, CI and later live-recovery gates
  remain mandatory. It does not claim an independent review occurred.
- Source-only delivery: no installed helper/adapter change, automatic restart,
  original-conversation recovery, relocation, or incident feature completion.
  Preserve legacy state and rollback evidence; never resume incompatible writers.
  Dependent adapter and host-rollout slices must qualify loaded controls and the
  exact original conversation after an operator-controlled process restart.
- Intended Final Push: feature branch and draft PR into protected main, followed
  by the separately requested verified merge. The Cycle Record records actual
  publication and gates; merging source is not evidence of deployment.

## 2026-09-22 - Selected Desktop Codex Continuation

- Added an opt-in native Codex adapter over the shared continuation engine:
  corroborated primary identity, exact selected repository, single-use receipts,
  writer generations, matched completion and manual exact-state recovery.
  Existing OpenCode JSON and recorded provenance remain unchanged.
- Added bounded operator approval, coupled producer/core pins, foreground-only
  execution, interruption cleanup and terminal selection release. No new runtime
  dependency; Python >=3.12. Other hosts and guests remain deferred.
- Qualified 525 affected tests with one existing filesystem-dependent skip and
  42 subtests; 17 incoming passive-probe tests passed during reconciliation.
  Independent source review accepted the selected desktop scope. Actual native
  enrollment, child/tool denial, completion, recovery and terminal release passed;
  terminal record completion was explicitly simulated, not an actual Final Push.
- Actual Plan-mode denial failed. The operator accepted only this limitation:
  Plan prohibition remains instruction/operator enforced. Review before another
  host/guest deployment or supported native collaboration-mode metadata arrives.
  This exception does not waive identity, writer, approval or other failed gates.
- Default-sandbox fixture dispatch refused; scoped execution succeeded. The
  original underlying exception was not captured. Do not claim unrestricted
  sandbox portability. Installation must provide authorized access to the
  selected worktree and private journals; uncertainty requires explicit recovery.
- Gate Commits: `d870433` and `ebb7c05`. Native qualification used immutable staged
  copies; the installed helper and production cycles were unchanged at that
  checkpoint. Main delivery and subsequent coupled deployment are recorded in
  the Cycle Record, not inferred from fixture results.
- Intended Final Push: feature-branch draft PR into protected main. Preserve
  retained journals and unrelated hook configuration on rollback; never undo an
  enrolled cycle by deleting its state. No SEO ledger item or paid win claimed.

## 2026-09-20 - Local Discovery Launch And Legacy Resumption

- Under explicit operator-authorized lighter repair workflow, reproduced the
  unpublished-Discovery launch failure with real Git. Separate committed authority
  from the protected baseline; preflight feasibility before native approval and
  bind the exact launch digest. No preliminary Discovery publication is required.
- Import only declared regular documentation as a separately identified cycle
  input with no passed gates. Preserve original dirty files and retain strict
  unknown-commit, conflict, identity, stale-approval and Final Push checks.
- Existing cycle eligibility no longer depends on today's allocation directory.
  Registered Git/common-directory and Cycle Record checks remain; child readers
  cannot cross into registered legacy sibling worktrees.
- Test coverage includes actual begin/import/gate/Final Push against a disposable
  remote, exact retry, stale base and unknown input rejection, plus continuation
  and adapter regressions. Live original-session resumption remains separately
  operator-confirmed; no project cycle ownership or DKS deletion is implied.

## 2026-09-17 - Continuation Completion Repair

- Final Push can remove its active pointer before the native completion hook.
  Resolve completed records through exact stored operation/session authority,
  preserving successful delivery output and releasing the completed selection.
- A lost completion hook requires explicit bound quiescence recovery, closing
  ownership without reviving the completed cycle. Existing finalizing cycles
  retain fenced retry; missing active pointers never authorize recovery or
  enrollment. Invalid-target guidance no longer defaults to enrollment.
- Four red regressions reproduced the lifecycle and guidance failures. Core and
  Bun adapter checks passed (67 tests), as did 41 affected legacy helper checks.
  The real native probe now verifies completion/pointer removal/output retention
  in addition to same-conversation restart, model change and reader denial.
- Implementation Gate Commit: `a448bdf`. No new dependency or state migration;
  no incident records, ownership, feature commits or external project delivery
  were changed. Host helper/probe deployment and installed native qualification
  remain explicit required gates, recorded in the Cycle Record before delivery.
- Independent reviewer unavailable under primary-only permissions; primary
  review and denial tests are not independent review. Dependabot advisory input
  unavailable because repository alerts are disabled. No Gate Exception.
- Intended delivery: feature-branch draft PR into protected main. Actual Final
  Push, deployment and remaining gate results are retained in the Cycle Record.

## 2026-09-15 - Canonical Continuation Core

- Added opt-in repository-private continuation state, bounded preflight, exact
  approval bindings, activation events, single-writer generations, operation
  admission, draining handover and explicit uncertain-operation recovery.
- Same-repository linked checkouts and existing schema-3/4/5 cycles retain their
  original records byte-for-byte. Model changes append evidence; mixed history
  withholds singleton activation rather than attributing the cycle to one model.
- Current helper mutation is fenced for enrolled cycles, including aggregate
  cleanup/batch refusal while coordinated work remains active. Standalone old
  runtimes still require explicit quiescence before enrollment; this is managed
  coordination, not a same-user shell sandbox.
- Red-first missing-command regression and 33 continuation cases cover ownership,
  legacy routing, provider approval, malformed state, replay, stale calls, bounded
  contention and completion recovery. Combined helper scope: 233 passed, one
  skipped, 42 subtests passed. Source and tests compile; no dependency added.
- Implementation Gate Commit: `657f683`. No live enrollment, installation,
  provider invocation, restart or incident feature work. Release, Deploy and
  Operate are not applicable to this isolated core slice; adapter qualification
  and host-then-guest rollout remain separate required work. No Gate Exception.
  Independent reviewer unavailable in the permitted primary-only runtime; primary
  source review and runnable denial tests are not represented as independent review.
- Intended Final Push is the recorded feature branch and draft PR into protected
  main. Actual delivery and remaining gate evidence are in the Cycle Record.

## 2026-09-13 - Vertex Runtime Identity Compatibility

- Added one shared activation model-ID grammar supporting opaque `@` qualifiers
  for live admission and stored-record validation. New `build-claude` admission
  now matches the committed Vertex Anthropic route; historical Bedrock record
  readability and strict OpenAI/provider mismatch checks are retained.
- Regression evidence reproduced the qualifier and obsolete-provider failures.
  The affected helper/lifecycle/control-plane suite passed (283 collected cases),
  as did both tests deriving exact routes from committed agent and command files.
  Python compilation passed. An independent reviewer found no blocking defect
  and passed six additional CLI identity/refusal probes using disposable data.
- Scope is Begin, attach and cycle reload, not analytics/federation/inference-cost
  model-ID qualification. No provider invocation, permission change, record
  migration or runtime identity backfill. Native Codex used the supported CLI
  cycle route without claiming an OpenCode runtime attachment.
- Managed deployment target is the lifecycle helper alone. Rollback retains the
  exact old helper; it cannot read newly stored qualified IDs, so recovery must
  reinstall the compatible helper without modifying those records. Release is
  not applicable; no gate exception. Intended Final Push: feature-branch draft
  PR into protected main; actual deployment and push results remain in the
  Cycle Record.

## 2026-09-05 - Historical Reporting Repair

- Separated explicit historical schema-5 validation from live source resolution
  for completed-cycle enumeration and History correlation only. Retired records
  retain structural validation; all other callers keep live authority checks.
- Legacy enumeration skips absent checkout directories without recreating them
  or rewriting retained records. Reporting filters, denominators, reductions,
  and malformed-record failure semantics remain unchanged.
- Red-first tests reproduced removed legacy checkout failure, missing historical
  read support, and the retired-record validation bypass. Affected helper and
  lifecycle tests passed: 229 passed, one skipped, 21 subtests. The source helper
  restored live cycle-performance reporting; sparse timing is not a speed claim.
- Deployment target: managed lifecycle helper, with no record or snapshot
  migration. Rollback restores the prior helper, not private data. Gate exceptions:
  none. Release: not applicable. Intended Final Push: feature-branch draft PR into
  protected main; final evidence and actual delivery remain in the Cycle Record.

## 2026-09-01 - History Snapshot Refresh Delivery

- Replaced phased micro-maintenance with one single-flight schema-version-3
  refresh over an immutable SQLite read transaction. The prior snapshot remains
  available until bounded activation validation and atomic replacement.
- Streamed neutral interior rows into complete session aggregates while retaining
  only first/last boundary and tool rows. The representative refresh completed in
  7m00s, indexed 5,530 sessions and 796,085 material rows, and produced a 292.1
  MiB sidecar.
- Five warm runs measured aggregate p95 at 8.85s and Incident summary p95 at
  3.24s. Full helper and affected union tests passed. Gate Exceptions: none.
  Release: not applicable. Deployment: managed lifecycle helper. Intended Final
  Push: feature branch and draft pull request into protected `main`.

## 2026-09-01 - Exact Linked Source Runtime

- Bound new schema-5 source records to the initiating checkout's stable worktree
  identity while retaining canonical `primary_worktree` locators and legacy
  no-identity readability. Begin and attach accept only the cycle or that exact
  source checkout; unrelated linked worktrees fail closed.
- Full repository validation passed with 669 tests, one expected skip, and 21
  subtests. The exact helper delta was deployed over concurrent managed helper
  changes and passed a live linked-source Begin/attach smoke. No process restart
  or Herdr operation was required. Gate Commit: `cd69c8c`. Gate Exceptions: none.

## 2026-09-01 - History Snapshot Refresh Readiness

- Reopened `history-incident-query-core` after live R4 evidence showed that a
  mutable source restarted phased verification, maintenance p95 exceeded five
  seconds, and a correct all-row sidecar approached the 1 GiB cap.
- Replaced repeated micro-maintenance with one asynchronous full refresh over a
  single SQLite read transaction. Schema version 3 streams complete session
  aggregates and retains only boundary and tool rows while the prior immutable
  snapshot remains available until atomic activation.
- Split daily 04:30 launchd scheduling into the distribution-owned
  `history-projection-refresh-schedule` slice. Implementation, deployment, live
  refresh, size, freshness, and rollback remain separately approval-gated.

## 2026-09-01 - Generic History Source Pages

- Added one stateless `history-source-validate` stdin envelope with closed schema,
  immutable membership and continuation checks, canonical Python/JavaScript
  digests, bounded text/tool/metric validation, lexical secret/path rejection,
  fixed failure output, and no lifecycle or private-state mutation.
- Reconciled the delivered History/Incident projection v2 and its body-free
  message-authority correction without changing existing output contracts.
- Deployed the exact helper to the host and every managed guest through a
  helper-only Chezmoi target with reverse-order rollback coverage. All three
  boundaries passed positive and privacy-negative live smokes; no process
  restart or private-history read occurred.
- Affected QA passed 267 tests with one expected skip and 21 subtests before
  reconciliation; the reconciled lifecycle/control-plane/distribution union and
  focused deployment/rollback suites passed. One unrelated Herdr timing baseline
  remains outside affected scope. Gate Exceptions: none. Release: not applicable.
  Gate Commits: `f509417`, `f210b19`, `95f4668`, `c00c0e7`, `b89ecec`,
  `7bebd40`, and `d519ae1`. Intended Final Push: feature branch and draft pull
  request into protected `main`.

## 2026-08-31 - History And Incident Projection V2

- Delivered body-free full and immutable append-delta projection generations for
  History membership, source-heavy metrics, safe model/tool categories, and
  Incident failure/recovery classification. Detailed modes and public aggregate
  and summary schemas remain unchanged.
- Added bounded phased maintenance, capture-bound ancestor retention, depth-15
  compaction, privacy invalidation, source verification, schema-v1 rebuild,
  partial tool/failure indexes, and process-local unchanged-ledger integrity
  receipts. The deployed representative sidecar is 120 MiB.
- Affected QA passed 186 helper tests, one expected skip, 21 subtests, and 80
  lifecycle/control-plane tests. Five post-warmup runs measured aggregate p95 at
  6.40 seconds and Incident summary p95 at 2.64 seconds. Gate Exceptions: none.
  Release: not applicable. Deployment: managed helper and OpenCode adapters.
  Intended Final Push: feature branch and draft pull request into protected
  `main`.

## 2026-08-31 - Projection V2 Post-Delivery Reopening

- Reopened `history-incident-query-core` after projection-v2 delivery merged
  because the implementation omitted body-free message authority and resumable
  message verification required for exact model/provider reduction and
  mutation-safe activation.
- Bound the correction to new Initiative requirement `INT-043`. Exact owner-private
  `index_messages` rows and `verified_message_rowid` retain only message
  row/session/timestamp identity, one-way body digest, safe model, provider-error
  bit, and marker flags; bodies remain source-local and ready reads remain
  body-free.
- Required bounded message and part verification before activation so
  mutation-between-chunks forces rebuild. Dependencies, public outputs, and slice
  identity are unchanged; implementation, deployment, operation, and completion
  require a fresh digest-bound approval.

## 2026-08-31 - History Projection Storage Readiness

- Reopened projection readiness after the full representative sidecar reached
  1,214.5 MiB and exceeded the 1 GiB acceptance cap.
- Required partial recovery and Incident indexes: only 710,292 tool rows enter the
  recovery index and only 24,611 failed rows enter the Incident index, instead of
  indexing 2.46 million mostly-null rows twice.
- This Discovery repair changes private schema authority only; implementation and
  live size evidence remain separately gated. Gate Exceptions: none. Intended
  Final Push: feature branch and draft pull request into protected `main`.

## 2026-08-31 - History Materialized Projection Readiness

- Reopened History/Incident core after the ordering-only boundary index activated
  successfully on a representative 72 GiB source but aggregate and Incident
  summary operations still exceeded 180 seconds.
- Replaced schema version 1 readiness with a body-free schema-version-2
  materialized projection for immutable full/delta generations, session
  eligibility, source-heavy metrics, safe categories, and failure/recovery
  classification. Ready paths prohibit source payload scans and preserve exact
  output, privacy, continuation, invalidation, rollback, and detailed modes.
- This Discovery repair changes normative authority only; implementation,
  deployment, operation, and completion remain separately gated. Gate Exceptions:
  none. Intended Final Push: feature branch and draft pull request into protected
  `main`.

## 2026-08-31 - Generic History Source Readiness

- Reopened the empty Codex history cycle before implementation because no
  lifecycle-owned source-page or private-text contract connected native history
  to shared consumers.
- Added a separate generic predecessor with closed stdin request-and-page
  envelopes, full snapshot membership, non-circular canonical digests, bounded
  redacted text, tool signals, metrics and availability, stale handling, lexical
  privacy, and stateless no-mutation validation.
- Kept native parsing and review, incident, telemetry, benchmark, and federation
  mappings in later owning slices. Initiative validation, 248 affected tests, one
  expected skip, 21 subtests, JSON parsing, Git whitespace, and independent
  elevated-risk review passed. Gate Exceptions: none. Release, Deploy, Operate,
  and Maintain/Retire are not applicable to this Discovery-only correction.
  Intended Final Push: feature branch and draft pull request into protected
  `main`.
- Build review reopened portability before its first Gate Commit. The schema now
  caps every integer at `2^53 - 1`, uses canonical decimal-string cost, and names
  POSIX, Windows drive-qualified, and UNC path rejection so Python and JavaScript
  implementations share digest and privacy semantics.

## 2026-08-31 - History Boundary Index Readiness

- Reopened History/Incident core readiness after exact time-ordered population
  discovery exceeded the bounded live smoke on a large OpenCode source.
- Specified an owner-private, payload-free derived boundary index with incremental
  generations, atomic activation, explicit unavailability, source replacement
  recovery, privacy invalidation, rollback, and warm-query acceptance evidence.
- This Discovery repair changes normative authority only; implementation,
  deployment, operation, and completion remain separately gated. Gate
  Exceptions: none. Intended Final Push: feature branch and draft pull request
  into protected `main`.

## 2026-08-31 - Knowledge Privacy Lock Isolation Discovery

- Separated DKS privacy guarding from unrelated review-ledger integrity work while
  preserving exclusive forget and expiry serialization through cited result
  completion.
- Required one canonical dual-lock order, bounded shared acquisition, sanitized
  timing evidence, and unchanged tombstone, rollback, and non-resurrection rules.
- This change establishes durable authority only; implementation, deployment, and
  live contention evidence remain separately gated.

## 2026-08-30 - History/Incident Core Readiness Repair

- Bound aggregate History and Incident summary modes to exact version-1 JSON
  schemas, metric authorities, cohort semantics, deterministic ordering, bounded
  tool and failure-class allowlists, and truthful 100-row overflow.
- Required hidden page identity before bulk metric work and bound immutable
  continuation and optional cache reuse to exact source and method identity.
- This Discovery repair changes normative authority only; implementation,
  deployment, operation, and completion remain separately gated. Gate
  Exceptions: none. Intended Final Push: feature branch and draft pull request
  into protected `main`.

## 2026-08-30 - Cycle-Speed Contract Reconciliation

- Reconciled the delivered performance-audit workflow, specified deterministic
  audit evidence and ranking, and captured a separate non-blocking audit-v2 slice.
- Defined page-first aggregate History telemetry and bounded Incident summaries
  with immutable continuation, explicit availability, privacy, and overflow truth.
- Reconciled concurrent Initiative occupancy and schema-5 delivery by accepting
  both supported schema-4 and schema-5 Cycle Records without weakening identity
  validation.
- Initiative validation, affected tests, protected delivery, and Gate Commit are
  recorded by the completing cycle. Release is not applicable; targeted helper
  deployment and an Initiative occupancy smoke are required. Gate Exceptions:
  none.

## 2026-08-30 - Multi-Harness Cycle Records

- Made Method Revision `3.29` create schema-5 records with empty pre-attach
  adapter maps, strict status-object availability, bounded opaque identity,
  portable locators, and centralized duplicate-safe validation across every
  Cycle Record consumer.
- Added exact OpenCode generic/legacy dual-write while preserving schema-3/4
  reads and reversible schema-3 to schema-4 portabilization. Synthetic Codex
  fixtures validate the generic contract; production records reject Codex until
  native integration is delivered by later slices.
- Affected QA passed 180 helper tests with one expected skip and 21 subtests, plus
  152 lifecycle, OpenCode, PM, and Lima tests. Python compilation, Git whitespace,
  independent review, source-identical helper/skill deployment, active schema-4
  parsing, and deployed schema-5/legacy smokes passed. Gate Exceptions: none.
  Release: not applicable. Implementation Gate Commit: `d3bdd5e`. Intended Final
  Push: feature branch and draft pull request into protected `main`.


## 2026-08-29 - V3.43 Reproducible Performance Audit

- Added the report-only `dbsctr-performance-audit` skill and thin OpenCode command
  with ordered cycle/session/incident evidence, one-shot DKS and telemetry fallback,
  fixed-commit Explore, public Scout, complete surface mapping, RCA, quality
  guardrails, and delivery-slice output.
- Focused red/green contracts and 99 affected lifecycle, control-plane, and portable
  distribution tests passed with Git whitespace validation. No generic independent
  reviewer was invoked because the elevated slice was neither explicit review nor
  critical work.
- Targeted Chezmoi deployment was source-identical and idempotent for the new skill
  and command. The installed OpenCode `debug skill` command currently renders help
  rather than a skill inventory, so managed-file identity and loader contracts are
  the truthful deployment evidence; a literal installed command-to-skill assertion
  also passed. Gate Exceptions: none. Intended Final Push:
  feature branch and draft pull request into protected `main`.

## 2026-08-29 - Resolved Schema-5 Readiness

- Resolved all-new-cycle schema-5 creation, empty pre-attach adapter maps,
  status-object availability, exact OpenCode dual-write mapping, immutable adapter
  revisions, Method Revision `3.29`, unchanged legacy portabilization, and
  synthetic-only Codex conformance scope.
- Native Codex installation, identity, hooks, app-server, resume, fork, and
  history remain deferred to their dependent slices.
- Thirty-one lifecycle tests, manifest validation, Git whitespace, and
  independent elevated-risk review passed. Gate Exceptions: none. Release,
  Deploy, and Operate: not applicable. Gate Commit: the commit containing this
  entry.

## 2026-08-29 - Ticket-Free Multi-Harness Readiness

- Promoted only the ticket-free `multi-harness-lifecycle` slice after the
  ticket-blind Initiative schema, complete contracts, execution ownership, and
  dependency closure validated; every later Codex slice remains captured or
  blocked.
- Manifest validation, focused Initiative and lifecycle tests, Python
  compilation, Git whitespace, and independent review passed. Gate Exceptions:
  none. Release, Deploy, and Operate: not applicable. Gate Commit: the commit
  containing this entry.

## 2026-08-29 - Captured Multi-Harness Contract

- Captured one shared lifecycle with explicit OpenCode and Codex harness adapter
  ownership, compatibility, availability, evidence, and conformance semantics.
- Kept Method Revision `3.28` and record schema 4 authoritative. Schema 5 is only
  proposed until a separate implementation cycle passes compatibility gates.
- Initiative validation, focused helper/lifecycle/distribution tests, Python
  compilation, Git whitespace, and independent elevated-risk review passed.
  Gate Exceptions: none. Release, Deploy, and Operate: not applicable. Gate
  Commit: the commit containing this entry.

## 2026-08-29 - V3.40 Source-Local Cycle Performance

- Added read-only source-local autonomous and calendar runtime mean, nearest-rank
  p50, and p90 with explicit operator/external pauses, coverage, quality counters,
  validated filters, and fail-closed incomplete timing.
- Preserved canonical and retained legacy records across linked worktrees without
  migration or private span disclosure. Affected QA passed 249 tests with one
  expected skip; the helper-only remediation rerun passed 174 tests with the same
  expected skip. Python compilation, Git whitespace, and independent review passed.
- Targeted deployment was source-identical and idempotent. The first live summary
  reported 11 completed cycles, 3 complete timing samples, 27.27% coverage,
  autonomous p50 1,175,094 ms, and calendar p50 2,691,968 ms. Gate Exceptions:
  none. Gate Commits: `4946d5a`, `84fdd25`. Intended Final Push: feature branch
  and draft pull request into protected `main`.
## 2026-08-29 - Phase Span Lock Timeout

- Made malformed Phase Span markers fail before private-lock acquisition and
  bounded typed marker execution to 30 seconds with process-group cleanup and an
  explicit timeout error, preventing silent indefinite waits behind concurrent
  private-ledger readers.
- Affected QA passed 249 tests with one expected skip, Python compilation, and
  Git whitespace validation. Gate Exceptions: none. Intended Final Push: feature
  branch and draft pull request into protected `main`.
## 2026-08-29 - V3.41 Deterministic Draft Delivery

- Normalized protected-base `merge` begins to `draft_pr`, derived canonical
  repository identity from GitHub remotes, and rejected account, repository,
  credential-bearing URL, or URL-rewrite mismatches before isolated worktree
  creation.
- Bound draft begin and Final Push Git/CLI operations to the recorded GitHub
  account through canonical HTTPS and command-scoped credentials while preserving
  low-level `start`, global account state, and V3.42 default-branch authority.
- Affected QA passed 249 tests with one expected skip; advanced-target union QA
  passed 412 tests with one expected skip. Python compilation, Bun bundling, Git
  whitespace, source-identical Chezmoi rendering, and independent security review
  passed. Gate Exceptions: none. Gate Commit: `9e48d87`. Intended Final Push:
  feature branch and draft pull request into protected `main`.

## 2026-08-29 - V3.40-T1 Evidence Timeout Budget

- Raised the default evidence authority timeout from two to ten minutes while
  retaining explicit shorter budgets and the existing ten-minute hard limit.
- The controller contract passed 174 tests with one expected skip in 5:49;
  focused timeout and process-group termination regressions also passed.

## 2026-08-29 - V3.40 Ticket-Blind Lifecycle Authority

- Removed PM tickets from Discovery, DBSCTR, Initiative readiness and receipts,
  fixed-commit audits, DKS, and autonomous R&D.
- Kept historical manifest `tickets` arrays readable but ignored, and moved
  checkout-local applicability plans under Git-ignored `.dbsctr/plans/`.

## 2026-08-29 - V3.39 Operational Incident Capture

- Added explicit child-fork Incident registration, bounded persisted failure
  signals, source-local redacted evidence, typed lifecycle tools, private forget,
  review-first presentation, and canonical fix-cycle activation proof.
- Affected QA passed 247 tests with one expected skip; advanced-target union QA
  passed another 112 tests. Python compilation, Bun bundling, Git whitespace,
  targeted source-identical Chezmoi deployment, idempotence, live parser/config
  smokes, and independent remediation review passed. Gate Exceptions: none. Gate
  Commits: `369eab1`, `4b8a447`, `6b621fb`, `bef4f5f`. Intended Final Push:
  feature branch and draft pull request into protected `main`.

## 2026-08-28 - V3.38 Initiative Discovery

- Added validated durable Initiative manifests, dependency-safe readiness,
  committed content-free receipts, exact approval/begin identity binding, and
  legacy-profile compatibility for active cycles.
- Affected QA passed 286 tests with one expected skip; compilation, rendering,
  local deployment, live helper/plugin smokes, and independent review passed.
  Gate Exceptions: none. Gate Commits: `67f3dc2`, `dc40327`. Intended Final Push:
  feature branch and draft pull request into protected `main`.

## 2026-08-28 - V3.37-F2 Platform Bash Compatibility

- Rewrote report-validation heredoc control flow for the macOS platform Bash 3.2
  used by GitHub Actions and added explicit platform parsing and successful
  execution regressions. Independent review found no high or medium issues; the
  corrected managed helper was deployed with exact source identity and passes
  the platform Bash parser health check. Gate Exceptions: none. Gate Commits:
  `c654f1a`, `fbb210d`, `b605f90`, `1d5b6d9`, `37c28ef`, `ce8d758`,
  `9b1576f`, `289c892`, `a65e05b`. Intended Final Push: replacement feature
  branch and draft pull request into protected `main`. PR 58 merged as
  `32e325e`; the remediation reconciled cleanly onto that target.

## 2026-08-27 - V3.37-F1 Central Graphify Adapter

- Replaced repository-owned Graphify adapters with one managed, digest-bound
  adapter selected by version-only applicability plans. Private content-addressed
  snapshots keep active cycles and batches executable across managed upgrades.
- Added exact runtime and environment isolation, owner-controlled no-follow graph
  and cache boundaries, offline DVC plus pointer-matched primary canonical fallback,
  atomic check publication, bounded receipts, and transactional graph/index rollback.
- Scoped QA passed 280 tests with one existing skip, Bash/Python syntax and Git
  whitespace checks. A detached external exact-HEAD smoke produced 24,161 nodes,
  42,369 links, and 2,004 manifest files without remote DVC access or canonical
  project changes. Targeted deployment was source-identical and idempotent; final
  independent review found no high or medium issues. Gate Exceptions: none. Gate
  Commits: `c4e3777`, `a456697`, `330c23d`, `df0bf16`, `792c4f4`, `892b67a`.
  Intended Final Push: feature branch and draft pull request into protected `main`.

## 2026-08-25 - V3.37 Graphify Orchestration

- Added strict optional Graphify adapter/version selection, disposable feature
  checks with private HEAD-bound receipts, and Final Push freshness enforcement.
- Added serialized schema-2 batch finalization, graph-only canonical promotion,
  merge/commit recovery, strict fixed-commit receipt audit, and separately bound
  DVC push evidence while retaining schema-1 reads.
- Affected QA passed 163 helper tests with one existing skip, 68 lifecycle and
  control-plane tests, Python compilation, Git diff checks, targeted chezmoi
  apply/idempotence, deployed source identity, and final independent review with
  no blockers. Gate Exceptions: none. Gate Commits: `16425b3`, `efa71ec`,
  `2c31369`. Deployment: managed helper and lifecycle skills applied locally.
  Intended Final Push: feature branch and draft pull request into protected
  `main`.

## 2026-08-20 - DKS-003 Knowledge Export Discovery

- Defined a lifecycle-owned, read-only canonical JSON Lines export for governed
  cycles/evidence, reviews/history/captures/telemetry, benchmarks/execution,
  provider evaluations, and improvement claims.
- Bound each family to its own immutable snapshot/page identities and explicit
  availability instead of claiming one cross-database transaction.
- Added subtype-owned retention, monotonic privacy sequences, tombstone precedence,
  bounded deterministic replay, and strict reuse of existing sanitization.
- Kept raw OpenCode data, direct SQLite/WAL access, private arguments/content,
  projection writes, and inferred unavailable evidence outside the interface.

## 2026-08-18 - PMK-001 Ticket Authority Migration

- Replaced `BACKLOG.md` authority with independently validated PM Kernel tickets,
  updated Discovery and fixed-commit audit, and retained the legacy Cycle Record
  artifact-review key only for state compatibility.
- Migrated all rows with committed source provenance and deployed the new helper.
  Typed audit reports seven contexts, 144 tickets, and zero findings. Full QA
  passed 339 tests with one expected skip before review remediation; independent
  review ended clean. Gate Exceptions: none. Gate Commits: `31d6c0c`, `7a43c51`,
  `b872a08`. Intended Final Push: feature branch and draft pull request into
  protected `main`.

- `update-plan` and `raise-risk` now recover first-parent lineage only for
  commits changing exactly the committed Engineering Profile; other unrecorded
  commits remain reconciliation blockers.
- Draft delivery now accepts reviewed Gate Commits after a recorded reconciliation
  merge only when every required evidence point also descends from that merge.

Historical `Intended Final Push` values record the policy at the time. Current
delivery requires a feature branch and verified draft pull request into protected
`main`.

## 2026-08-10 - V3.36 Cross-Checkout Cycle Resume

- Added an explicit registry-bounded cycle target to typed runtime attachment and
  routed subsequent cycle status, phase, execution, audit, inspection, and
  reconciliation tools through the session-scoped target. The helper accepts a
  validated primary launched from another repository without persisting that
  unrelated path; Plan, subagents, inactive cycles, and outside-registry targets
  remain blocked.
- Provider-specific Build primaries now inherit generated centralized-state
  permissions instead of replacing them with native-only paths. Affected QA
  passed 153 helper tests with one existing skip, 34 control-plane tests, Python
  compilation, a Bun runtime bundle, empty managed diff, fresh OpenCode config
  resolution, and live canonicalization of `PODCAST-001`. Gate Exceptions: none.
  Implementation Gate Commits: `fae3b76`, `22d548b`. Intended Final Push:
  feature branch and draft pull request into protected `main`.

## 2026-08-08 - V3.35-F3 Portable Cycle State

- Added schema-4 root-relative worktree, source, and runtime locators with stable
  repository identity, derived Git administration paths, schema-1 through
  schema-3 reads, and explicit crash-safe schema-3 conversion and rollback.
- Converted five active cycles before relocating the registry to configured
  centralized state. Fifteen live linked worktrees were repaired; one dead
  temporary test fixture was excluded without weakening active-cycle checks, and
  the complete native registry remains available for rollback.
- Affected validation passed 315 tests with one existing skip, Python compilation,
  plist lint, Git whitespace checks, live schema-4 resolution, and centralized
  runtime verification. Gate Exceptions: none. Implementation Gate Commits:
  `4fe1680..62f1010`. Intended Final Push: feature branch and draft pull request
  into protected `main`.

## 2026-07-31 - V3.35-F2 Sanitized Context Intervals

- Added optional bounded context plus millisecond start/end values to sanitized
  correlated-cycle summaries. Completed cycles close their half-open interval;
  active and blocked cycles remain open, while abandoned/unknown cycles do not
  gain an inferred allocation end.
- Multiple exact runtime matches now remain visible with `ambiguous` quality so
  timestamp consumers can separate non-overlapping contexts. Persisted legacy
  evidence remains valid without migration; TypeScript and sandbox validators
  accept only complete, ordered interval triples.
- Reconciled union QA passed 271 tests with one optional Lima skip. Independent
  review was unavailable because its sandbox could not read the isolated
  worktree; primary review found no unresolved issue. Gate Commit: `0315f15`.
  Intended Final Push: feature branch and draft pull request into protected
  `main`; deployment not run.

## 2026-07-30 - V3.35-F1 Discovery Handoff Activation

- Replaced the final current `V3.2 applicability plan` label with version-neutral
  DBSCTR V3 language and added a focused regression assertion. The deployed stale
  target failed before correction; 30 focused tests passed afterward.
- Applied only the Discovery skill, verified source identity and an empty second
  dry-run, restarted OpenCode, loaded the corrected skill, and restored healthy
  Herdr session attribution. Gate Commit: `9914f12`. Gate Exceptions: none.
  Intended Final Push: feature branch and draft pull request into protected `main`.

## 2026-07-30 - V3.35 Documentation Reconciliation

- Rewrote the root operator/maintainer guide, aligned Hermes and P2/P3 promotion
  guidance, indexed all five bounded contexts, corrected exact status, gate, and
  commit evidence, and added the missing shell-auth profile and final ledger.
- Moved unchanged V2 source and completed start plans beneath `_archive`, updated
  every current reference, and retained one focused archive regression contract.
  The old path failed as intended; 74 affected tests and 33-file Markdown-link
  validation passed. Full QA passed 280 tests with one optional Lima skip.
  Independent review found one stale native-scheduling phrase, which was corrected
  and regression-guarded. Gate Commit: `b2d9909`. Gate Exceptions: none.
  Deployment: not run. Intended Final Push: feature branch and draft pull request
  into protected `main`.

## 2026-07-30 - V3.34 Normative Visual Evidence

- Added one canonical Visual Evidence Plan for normative READMEs, Product Intent,
  feature/decision specifications, and templates. Every concern now receives a
  required named view or reasoned `not_applicable`; diagrams require accessible
  metadata, a Text Equivalent, source ownership, and same-change freshness, while
  quantitative charts require decision-grade source tables.
- Added twelve accessible Mermaid architecture, sequence, state, trust, journey,
  retirement, delivery, and archive views across all current normative contexts.
  Focused red/green contracts now discover normative Markdown and enforce the
  policy plus Mermaid accessibility metadata. Affected QA passed 73 tests.
  Optimized Builder and reviewer routes could not access the isolated worktree;
  the OpenAI primary implemented and reviewed directly. Gate Commit: `dc7aace`.
  Intended Final Push: feature branch and draft pull request into `main` after
  managed-skill deployment, runtime smoke, and GitHub render review.

## 2026-07-30 - V3.32 Proactive Target Reconciliation Follow-up

- Added a primary-only typed preview/prepare operation for cycles whose recorded
  upstream advanced. It proves exact first-parent Gate Commit lineage, preserves
  conflicts for explicit resolution, prepares only a no-commit merge, and never
  mutates the source checkout or chooses validation.
- The preserved implementation passed 158 focused tests with one optional skip,
  then prepared a conflict-free merge of current `main`. Implementation commits:
  `eabcd06`, `8e20a16`. Final Push validation accepts that exact merge only as
  the recorded Review/Integrate Gate Commit with evidence bound to it; the
  stricter legacy fresh-evidence path remains unchanged. Intended Final Push:
  feature branch and draft pull request into `main` after full affected QA.

## 2026-07-30 - V3.33 Shared Worktree Follow-up

- Added exact-confirmation retirement for one physical worktree reused by
  multiple completed cycles. Every associated record must be completed and every
  Gate Commit plus current HEAD must be contained in the fetched delivery target.
  Records and branch refs remain intact; dirty or active shared work fails closed.
- Full QA passed 272 tests with one optional Lima skip. Implementation commit:
  `2ecae53`. Intended Final Push: feature branch and draft pull request into
  `main`; DAI-017 worktree retirement follows verified merge.

## 2026-07-30 - V3.33 Stale Cycle Retirement

- Added exact-confirmation retirement for clean DBSCTR-created active worktrees.
  Empty and integrated dispositions prove their Git state; superseded retirement
  records an explicit reason. Every retirement preserves its Cycle Record, commit
  identities, and local branch ref, rejects dirty or identity-changed worktrees,
  and retries safely after interrupted removal.
- Full QA passed 271 tests with one optional Lima skip before the final retry
  regression; focused retry evidence passed afterward. Independent review was
  unavailable because its sandbox could not read the isolated worktree; primary
  safety review found no remaining issue. Implementation commit: `98abffe`.
  Intended Final Push: feature branch and draft pull request into `main`; local
  deployment and four exact legacy retirements follow verified merge.

## 2026-07-28 - V3.32 Protected Draft-PR Delivery

- Added configurable protected-base validation, fail-closed direct-main setup and
  Final Push checks, published teammate feature baselines, and same-repository PR
  head identity independent from credential selection.
- Explicit base reconciliation admits only one verified first-parent merge and
  requires every current gate evidence point to descend from it. Legacy records
  retain their recorded rules. Affected QA passed 189 tests with one existing
  skip; fixed-commit audit and independent review found no remaining issues.
  Commits: `706711d..b7dedfe`. Intended Final Push: feature branch and draft pull
  request into `main`.

## 2026-07-28 - V3.31 Global Worktree Maintenance

- Added read-only multi-repository inventory and guarded completed-cycle cleanup
  under the fixed DBSCTR registry. Cleanup preserves retention, dirty work,
  identity, branch, delivery, and outside-registry boundaries while isolating
  repository failures.
- Hermes schedules maintenance without adding a disk admission gate. Controlled
  cleanup and DVC relinking reclaimed about 75 GiB; affected QA passed 193 tests
  with one existing skip. Commits: `269125b..dc6d284`. Intended Final Push:
  `origin/main`.

## 2026-07-26 - Provider-Native Lifecycle Delivery

- Added a thinner provider-neutral core with conditional GPT-5.6 and Opus 5
  references, exact activated cycle identity, deterministic five-member
  qualification, family-level provider attribution, and report-only authority.
- Privacy-safe receipts now bind terminal federation manifests, source epochs,
  pages, and member digests. Atomic persistence covers no-reuse, idempotence,
  stale-source quarantine, capture-independent replay, backup/restore, changed-
  epoch purge, and explicit forget. Validation: 219 passed, one skipped; targeted
  deployment and fresh GPT activation passed. Opus SSO remains a bounded
  provider-local follow-up. Iterative independent review ended with no material
  findings. Intended Final Push: `origin/main`.

## 2026-07-26 - Provider-Native Lifecycle Discovery

- Defined a thin provider-neutral core, conditional GPT-5.6 and Opus 5 overlays,
  integration-evidence semantics, exact cycle qualification, and immutable
  report-only groups of five completed cycles.
- Assigned lifecycle, control-plane, and distribution ownership; preserved every
  DAI-011 capture/continuation boundary. Validation: 215 passed, one skipped;
  independent review found no material issues. Intended Final Push: `origin/main`.

## 2026-07-24 - V3.28 Federated Review Handoff

- Added bounded source-local history export, source-namespaced host federation,
  filter-bound continuation identity, independently verified manifests, and an
  approval-gated configured-workspace launch handoff that instructs the guest agent to
  start a separate lifecycle cycle.
- Source deployment, live three-source federation, and VM handoff evidence remain
  active under DAI-007.
- The federated adapter now invokes the generic `sandbox-vm` lifecycle surface;
  client-specific guest tool wrappers were removed before delivery.
- Live federation passed across host and two configured workspace databases with immutable
  continuation state and restoration of stopped workspace state. Build handoff now
  creates a Herdr workspace and launches OpenCode in its validated root pane;
  cycle and draft-PR progress remain asynchronous and guest-authoritative.

## 2026-07-23 - V3.27 Abandoned-Worker Retirement

- Added exact-confirmation `improvement-forget` for abandoned workers only,
  preserving active, blocked, merged, and closed records and all existing
  improvement coordination, recovery, scheduling, and draft-PR behavior.
- Moved shared improvement-ledger integrity validation before commit so every
  failed post-mutation check rolls back, and asked before every wrapped shell
  form of permanent retirement.
- Validation: 166 affected tests passed and 1 skipped; compilation, diff checks,
  targeted deployment/identity/idempotence, fixed-commit audit, and iterative
  independent review passed with no final findings. Four abandoned records were
  retired after a verified backup; merged history and DAI-004-F1 remain. The
  dedicated terminal workspace was closed and the temporary backup removed after
  integrity verification. Gate Commits: `dd16008`, `ec9cbc4`, `732ae79`. Gate
  Exceptions: none. Deployment: managed helper, DBSCTR skill, and OpenCode
  permission applied locally. Intended Final Push: `origin/main`.

## 2026-07-22 - V3.26 Worktree Maintenance

- Added read-only allocated-byte and cleanup-blocker inventory plus explicit
  batch cleanup that preserves every per-cycle retention, identity, cleanliness,
  commit, remote, and target-containment check while isolating candidate failures.
- Hardened removal with deterministic branch identity and retryable markers for
  interrupted worktree, branch, evidence-rename, and evidence-purge operations.
  Malformed, active, dirty, drifted, foreign, and missing worktrees fail closed.
- Anchored nested-cycle DVC caches to Git's primary worktree and configured local
  `reflink,copy` output links. Existing worktrees and generated virtualenvs are not
  rewritten or shared implicitly.
- Validation: 164 affected tests passed and 1 skipped; compilation, diff checks,
  targeted chezmoi deployment/identity/idempotence, live inventories, guarded
  partial-failure cleanup, and iterative independent review passed. Fifty
  completed worktrees were removed; the DBSCTR root fell from about 71.1 GiB to
  18.2 GiB despite concurrent active-worktree growth. About 4.0 GiB of old MLC and
  enterprise worktrees remains because their recorded remotes return repository
  not found, and one small drifted dotfiles worktree remains guarded. Gate
  Commits: `ea3682d`, `d1dd55f`, `bcf57b4`, `61dab54`. Gate Exceptions: none.
  Deployment: managed helper and DBSCTR skill applied locally. Intended Final
  Push: `origin/main` under the configured GitHub account.

## 2026-07-19 - V3.25 Backlog Integrity

- Normalized all four lifecycle backlogs, preserved historical outcome dates
  with reachable import evidence, corrected bounded draft-PR roadmap language,
  and retained one distribution-owned 30-day observation not due before
  2026-08-18.
- Added deterministic report-only fixed-commit findings for schema, Active
  status, duplicate IDs, completion dates, and reachable commit evidence. Audit
  reads disable Git replacements and exclude the worktree overlay.
- Validation: 164 affected tests passed and 1 skipped; Python compilation, diff
  checks, deployed source identity/idempotence, zero-finding four-context audit,
  V3.17 snapshot-stable typed continuation, and independent review passed.
  Gate Commits: `72a85b5`, `048e52b`. Gate Exceptions: none. Deployment:
  managed helper and DBSCTR skill applied locally. Intended Final Push:
  `origin/main`.

## 2026-07-19 - V3.25 Backlog Integrity Discovery

- Approved one elevated combined cycle to normalize all four current lifecycle
  backlogs and add deterministic fixed-commit backlog findings to the existing
  report-only audit. Canonical checks cover table shape, Active status, ID
  uniqueness, completion date, and reachable commit evidence without reading the
  worktree overlay or scanning arbitrary prose.
- Scoped correction of the stale draft-PR roadmap statement, evidence-based
  DAI-001 closure, and V3.17 normal-session verification. A failed live
  verification stops for renewed Discovery rather than expanding runtime scope.
- Assigned the first real complete 30-day effect to one distribution-owned
  follow-up that cannot run before 2026-08-18. Correlation reason codes,
  automatic repair, gate blocking, and waiting for that observation are excluded.
- Discovery readiness: complete. Validation and deployment remain pending in
  V3.25-1. Intended Final Push: `origin/main`.

## 2026-07-19 - V3.24 Critical-Path Profiling And Safe Concurrency

- Added helper-timestamped private Phase Spans, path-free complete/partial/
  unavailable profiles, causal critical paths, wait/overlap/repeated-work
  summaries, correlated review aggregates, 90-day live/backup pruning, and
  backup/restore integrity without retaining prompts, payloads, or absolute paths.
- Added Build-primary-only Execution DAG validation for read and read-only-QA
  workers, dependency-closed completion, exact ownership conflict checks, one
  required reconciliation node, critical/uncertain serial fallback, and no helper
  dispatch or silent retry.
- Added helper-owned execution of a commit/blob-bound fixture with one warmup and
  five paired runs. Current activation measured 737 ms serial and 214 ms concurrent
  medians, 70.96 percent faster, with equivalent required-gate digests and no
  remediation rounds.
- Validation: 157 affected tests passed and 1 skipped; Python compilation, diff
  checks, typed argv/config contracts, targeted chezmoi dry-run/apply/idempotence,
  deployed identity/config/profile/DAG smokes, and iterative independent review
  passed with no final findings. Gate Commits: `526515b`, `06312c4`, `876b171`,
  `ef78f0d`, `609ca49`. Gate Exceptions: none. Deployment: managed helper, skill,
  agents, runtime, tools, and config applied locally. Intended Final Push:
  `origin/main`.

## 2026-07-19 - V3.24 Profiler And Concurrency Discovery

- Approved a local critical-path profiler for interactive DBSCTR cycles using
  explicit lifecycle markers and supported automatic operation spans. Detailed
  metadata, including repository-relative ownership paths, is retained privately
  for 90 days; review input is path-free and no payloads or absolute paths persist.
- Approved benchmark-first concurrency for independent reads and profile-declared
  read-only QA in routine and elevated cycles. Critical cycles and uncertain or
  overlapping work remain serial; the primary reconciles outputs and revalidates
  before dependent gates pass.
- Activation requires at least five paired fixture runs, 10 percent lower median
  wall time, unchanged required gates, and no increase in failures or remediation.
  The profiler still ships if concurrency does not qualify. Prefect, OTLP, tracing
  backends, hosted services, and optimization of review/improvement workers remain
  out of scope.

## 2026-07-19 - V3.22 Longitudinal Effects

- Added immutable versioned benchmark definitions and capture-bound effect
  reports with 30-day activation windows, association-only improved, neutral,
  regressed, and insufficient classifications, deterministic replay, explicit
  confounders, unavailable metrics, and population drift.
- Merge time and first verified activation are immutable across evaluations.
  Referenced captures reject ordinary deletion; privacy forget removes dependent
  benchmarks, and backup/restore plus semantic integrity preserve benchmark state.
- Validation: 109 passed, 1 skipped on Python 3.12, 3.13, and 3.14; compilation,
  diff checks, replay, malformed-state, version/activation immutability, future-
  time, incomplete-window, missing/ambiguous activation, confounder, neutral,
  regression, deletion, and backup/restore checks passed. Independent review was
  unavailable because the reviewer could not access the isolated worktree;
  direct primary review found and fixed cross-report event immutability. Gate
  Commit: `b4c5993`. Gate Exceptions: none. Deployment: targeted helper apply
  and non-mutating command smoke passed. The first real complete 30-day
  observation remains the scheduled follow-up. Intended Final Push: `origin/main`.

## 2026-07-19 - V3.21 Structured Telemetry

- Added schema-detected model families, delegation counts, stable provider/tool
  error classes, token and cost reporting, explicit availability, and correlation
  attribution to live and retained private history evidence. Approval and retry
  counts remain explicitly unavailable because no authoritative source exists.
- Message content contributes only to snapshot hashes and bounded structural
  classification; raw errors, transcript prose, paths, URLs, and credentials are
  never retained or returned. Legacy evidence without telemetry remains valid.
- Validation: 108 passed, 1 skipped on Python 3.12, 3.13, and 3.14; optional-
  schema, unavailable-semantics, privacy, attribution, fixed-snapshot, compilation,
  and diff checks passed. Independent review was unavailable because the reviewer
  could not access the isolated worktree; direct primary review found and fixed
  optional-column handling. Gate Commits: `ae537d2`, `26589ce`. Gate Exceptions: none.
  Deployment: targeted local helper apply and smoke verification. Intended Final
  Push: `origin/main`.

## 2026-07-19 - V3.20 Atomic History Captures

- Added a versioned private-ledger capture schema and helper-owned complete
  fixed-snapshot collection. Compact summaries, bounded member replay, atomic
  deletion, backup/restore, and forget cascading preserve existing history
  interfaces and reviewed markers.
- Capture integrity validates page coverage, ordered relational columns,
  member-derived aggregates, immutable identity, and malformed state. The
  201-session save and replay fixtures enforce a 30-second regression ceiling.
- Validation: 106 passed, 1 skipped on Python 3.12, 3.13, and 3.14; compilation, diff checks,
  red/green capture regressions, and independent review with no findings. Gate
  Commits: `f3f84b2`, `8ce2317`, `cdc91fc`, `2a4d27c`. Gate Exceptions: none.
  Deployment: targeted local helper apply, idempotence, source identity, and a
  324-member live save/summary/drill-down/delete smoke passed. Intended Final
  Push: `origin/main`.

## 2026-07-19 - Analytics Backlog Discovery

- Froze atomic multi-page capture, explicit structured telemetry, and
  activation-bound 30-day association contracts for V3.20-V3.22. Capture pages
  must be contiguous and complete; missing authority remains unavailable.
- Validation: 52 affected tests, diff checks, and two independent review rounds
  passed after tightening concurrency, activation, outcome-event, and future-
  interface semantics. Contract Gate Commits: `dcea012`, `bacdaaa`, `7c336b0`,
  `a02bfce`. Gate Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-18 - V3.16-3 Exact Continuation Cohort Save

- Added optional page identity to history save and bound its opaque query digest
  to page coordinates, ordered cohort evidence, and selected source identities.
  Unrelated history writes no longer block an unchanged full-page cohort;
  selected changes and missing unarchived evidence still fail closed. Reports
  without page identity retain strict whole-snapshot validation.
- Validation: 145 passed, 1 skipped on Python 3.12, 3.13, and 3.14; Bun bundle,
  compilation, diff checks, focused mutation/adapter tests, and independent
  review passed. Dependabot alerts were unavailable because the repository has
  them disabled. Gate Exceptions: none. Intended Final Push: feature branch and
  draft pull request against `origin/main` only.

## 2026-07-18 - V3.16-2 Live Cohort Refresh

- History save now revalidates and refreshes every cohort member still present in
  the bound live snapshot, while retaining validated archive evidence for members
  no longer present in OpenCode. Missing unarchived members still fail closed.
- Validation: included in DAI-003G's 130 passed, 1 skipped suite, mixed
  live/archive-only regression, independent review, and targeted helper deploy.
  Gate Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-18 - V3.12-5 Concurrent Review Completion

- Kept global database identity strict for pagination while binding completion
  to a private digest of the selected sessions' source fields and message parts.
  Unrelated concurrent writes no longer block an unchanged page; selected source,
  membership, order, metadata, and cycle changes still fail closed.
- Replaced caller-supplied completion identity with fresh page recomputation,
  overwrote stale global identity on persistence, and archived unavailable rather
  than unbound hidden telemetry.
- Validation: 120 passed, 1 skipped; compilation, diff checks, selected/unrelated
  mutation fixtures, pagination guards, and independent security review passed.
- Deployment: managed helper applied. Live worker persisted eight sessions while
  the global OpenCode database remained active, then continued proposal research.
  Gate Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-18 - Capability-First Autonomous Improvement

- Added additive transactional improvement coordination to the private SQLite
  ledger, including exact worker/session identity, deterministic opportunity
  claims, overlapping path rejection, Discovery/implementation transitions,
  bounded recovery, and human PR outcomes.
- Added `draft_pr` delivery that preserves normal gate/evidence checks, pushes
  only the feature branch, acquires the configured GitHub token in memory,
  verifies an open draft, links it to the initiating worker, and never updates
  the base branch or source checkout.
- Validation: 157 passed, 1 skipped; independent review reported no findings.
  Gate Exceptions: none. Deployment: managed helper and OpenCode adapters.
  Intended Final Push: `origin/main`.

## 2026-07-16 — V3.19 Private SQLite Improvement Ledger

- Replaced per-file private review writes with one authoritative normalized
  SQLite ledger after an explicit locked, backed-up, digest-verified legacy JSON
  migration. Operational and historical command JSON contracts remain stable;
  read-only scans never create or migrate state.
- Added transactional completion, history save, pruning, and forget; semantic
  payload/member/entry integrity; restrictive owner/mode/symlink checks; durable
  crash-recovery markers; and explicit backup/restore that preserves forget
  suppressions. Method Revision advanced to `3.19`, and direct maintenance writes
  require confirmation while builders remain denied.
- Validation: 136 affected tests passed and 1 skipped; Python compilation, diff
  integrity, targeted chezmoi rendering/deployment, resolved OpenCode config,
  live migration and idempotence, live read probes, deployed identity, independent
  privacy/data-loss review, and disposable backup/restore passed. Gate Exceptions:
  none. Gate Commits: `7bae6a4`, `5cd1fd5`, `8bacd60`, `37db7d0`, `ee01bc5`,
  `8468feb`. Intended Final Push: `origin/main`.

## 2026-07-16 — V3.18 Exact Runtime Correlation

- Replaced broad path fan-out with explicit exact-session, unambiguous-family,
  exact-worktree, unique-source, and ambiguous correlation quality. Recursive
  session families now correlate nested builders and reviewers without assigning
  multiple lower-confidence cycles.
- Added authorized, idempotent `dbsctr_attach` for validated Build primaries,
  retained Plan/subagent denial, and advanced Method Revision to `3.18`.
  Structured message identity plus a transient one-way exclusion digest keeps
  review continuation and completion bound to the original private family across
  separate tool invocations without persisting excluded IDs.
- Validation: 128 affected tests passed and 1 skipped; Python/Bun checks,
  controlled continuation/completion, legacy history, permission, deployment,
  live quality-scan, and independent review passed. The live 27-session review
  page remained unmarked because another included active family mutated; the
  helper correctly failed closed. Gate Exceptions: none. Gate Commits:
  `feee8ae`, `4729796`, `b0a8583`, `3f5b20c`, `8b580d0`, `9275466`,
  `67b8651`, `d506ab7`. Intended Final Push: `origin/main`.

## 2026-07-16 — V3.17 Self-Safe Historical Review

- Excluded the invoking OpenCode session and its bounded live descendants from
  operational/history snapshot identity, pagination, completion, archive, and
  report-save revalidation. Included candidate and Cycle Record mutations still
  fail closed; immutable replay survives source-session retention.
- Reused the locked revalidated completion page for sanitized history archival,
  preserved orphan-part digest compatibility, propagated caller identity through
  all four typed adapters, and advanced the current Method Revision to `3.17`.
- Validation: 124 affected tests passed and 1 skipped; Python/Bun checks,
  adversarial archive/replay/orphan fixtures, merged OCP-16 integration,
  independent privacy review, targeted deployment/idempotence, and deployed
  identity passed. A nested child probe correctly failed closed while an
  unrelated parent session remained mutable; normal-session verification remains
  required after the user-requested OpenCode restart. Gate Exceptions: none.
  Gate Commits: `caa1fd7`, `5b66415`, `c669a24`, `eb3c9fc`, `03a1958`.
  Intended Final Push: `origin/main`.

## 2026-07-16 — V3.16 Historical Review And Backtesting

- Added a separate read-only historical review surface with latest-100 defaults,
  composable filters, reviewed-session inclusion, immutable continuation, and
  report-ID/cursor replay of fixed cohorts under versioned rubrics.
- Added durable sanitized evidence and atomic report-contained cohort storage,
  explicit forget cleanup, standing typed local save authority, read-only-agent
  denial, and no retention of prose, command arguments, paths, URLs, credentials,
  or raw events. The operational unreviewed inbox and tombstones remain unchanged.
- Validation: 118 affected tests passed and 1 skipped; Python/Bun checks, rendered
  config, targeted deployment and idempotence, fresh resolved permissions, live
  privacy smoke, and independent OpenAI review passed. A representative indexed
  database with 1,648 sessions and 984,514 parts scanned in 4.92 seconds.
  Gate Commits: `25fb2b1`, `e61a150`. Gate Exceptions: none. Intended Final Push:
  `origin/main`.

## 2026-07-15 — V3.15 Linear Final Push Reconciliation

- Allowed an advanced delivery target only when the recorded baseline is its
  ancestor, it is an ancestor of cycle HEAD, and its ordered ahead commits are
  exactly the recorded Gate Commits; divergence, reordered history, and
  unrecorded ahead commits still fail closed.
- Preserved retry safety by updating the baseline only after synchronized push,
  retained original-baseline changelog/DVC scope, and limited DVC status to
  cycle-changed DVC targets.
- Validation: 112 affected tests passed and 1 skipped; Python compilation, diff
  check, targeted deployment, and independent review passed. Live recovery
  pushed Akamai commits `a7d7cc1a` and `86cc4722` without modifying the dirty
  primary checkout. Prefect deployment `a31119bb-2bb5-46c5-9f29-ca8bcce0fb3f`
  registered revision `86cc4722`; smoke run
  `84693f20-3be4-424e-b272-a5d4064441a6` completed successfully and persisted
  benchmark evidence. Gate Commit: `bdf7fe8`. Gate Exceptions: none. Intended
  Final Push: `origin/main`.

## 2026-07-15 — V3.14 Structured Runtime Correlation

- Bound authorized cycle begin to stable OpenCode session, directory, and
  worktree context; review correlation now uses structured session adjacency and
  repository identity without transcript-derived cycle IDs.
- Changed optional Herdr launch to no-focus and returned validated v8 terminal
  and OpenCode session IDs as advisory handoff metadata without another Cycle
  Record mutation or any cleanup authority.
- Validation: 108 affected tests passed and 1 skipped; Python compilation, Bun
  build, diff check, targeted deployment, idempotence, resolved OpenCode config,
  structured Herdr fixture, and independent security review passed. Gate Commit:
  `537c3a2`. Gate Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-15 — V3.13 Review Queue And Retention

- Added 90-day detailed-report retention with durable reviewed-session
  tombstones, explicit forget precedence, strict private marker validation, and
  serialized migration/pruning.
- Made review pages cutoff-stable with session/part row ceilings and database
  identity, removed reviewed candidates before pagination, added page-local
  urgency and seven-day inactivity attention, and exposed every matched Cycle
  Record state without aggregation.
- Validation: 106 affected tests passed and 1 skipped; Python compilation, Bun
  build, diff check, real OpenCode SQLite scan, targeted chezmoi deployment and
  idempotence, deployed identity, resolved permissions, and independent privacy
  review passed. Gate Commit: `6e072b2`. Gate Exceptions: none. Intended Final
  Push: `origin/main`.

## 2026-07-15 — V3.12 Review Correctness

- Added one immutable millisecond cutoff across review pages and excluded later
  sessions, child relations, and message parts from that snapshot.
- Bound complete sanitized candidate metadata into each digest, moved fresh
  completion validation under the private writer lock, and made concurrent
  duplicate completion fail safely.
- Removed prose-based lifecycle guesses, reporting `unknown` without Cycle Record
  authority, and validated required failed-gate exceptions and UTC approval time.
- Validation: 102 affected tests passed and 1 skipped; Python compilation, Bun
  build, diff check, authoritative SQLite smoke, targeted chezmoi deployment and
  idempotence, resolved OpenCode config, and source/deployed identity passed.
  Independent review reported no remaining findings.
- Gate Commit: `e04aa78`. Deployment: targeted local chezmoi apply. Gate
  Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-15 — V3.11 Observability Review And Delivery Hygiene

- Added `/dbsctr-review`, bounded read-only OpenCode SQLite scanning, recursive
  adjacent-session and Cycle Record correlation, private per-page sanitized
  reports, exact scan revalidation, and permission-gated atomic review markers.
- Recorded original checkout identity and added safe best-effort post-push
  fast-forward with dirty, missing, changed, and diverged outcomes left untouched.
- Shared each isolated DVC worktree with the source checkout's effective cache
  and limited DVC status/push evidence to cycle-owned metadata or output changes.
- Made Graphify updates explicit Project Policy, retained Bash permissions as
  guardrails rather than an OS sandbox, and denied common raw completion paths
  for bounded Builder agents.
- Validation: 95 affected tests passed and 1 skipped; Python compile, Bun build,
  diff check, authoritative SQLite smoke, targeted chezmoi apply/idempotence,
  deployed identity/config/scan, and fresh skill loading passed. Independent
  privacy and delivery review reported no remaining findings.
- Gate Commit: `f2eb3f1`. Deployment: targeted local chezmoi apply. Gate
  Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-12 — V3.10 Product Intent And Web/UI

- Added conditional Product Intent discovery that reuses an authoritative product
  artifact and creates `PRODUCT.md` only when needed; non-product contexts receive
  no synthetic artifact.
- Added a generic Web/UI module with WCAG 2.2 AA defaults, browser trust-boundary
  outcomes, lifecycle obligations, and explicit semantic, keyboard, focus,
  contrast, zoom/reflow, target-size, error-state, and reduced-motion evidence.
- Added non-normative Playwright and Flowbite Pro references plus a strict
  project-local MCP boundary. Existing frameworks and project authorities remain
  authoritative; automated and visual evidence alone cannot prove conformance.
- Validation: 258 tests passed and 1 skipped; Python compile and `git diff --check`
  passed. Independent accessibility review findings were remediated and final
  review reported no findings.
- Gate Commit: `d0bc5bd`. Deployment: targeted local chezmoi apply completed;
  source/deployed identity, idempotent dry-run, and deployed fixed-commit helper
  smoke passed. Gate Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-12 — V3.9 Semantic Reconciliation

- Added a report-only semantic audit protocol after deterministic fixed-commit
  inventory, using bounded `dbsctr_inspect` claim traces and V3.8 metadata without
  reading withheld content.
- Defined exclusive precedence for consistent, confirmed drift, stale evidence,
  missing artifact, authority conflict, historical-but-unlabelled content,
  unverified claim, and out-of-scope classifications.
- Added explicit authority ordering, confidence/severity separation, deterministic
  inventory separation, complete report fields, and separately approved
  remediation-cycle proposals.
- Constrained private local references to explicitly authorized, commit-pinned,
  Git-object-only inspection; reports omit machine paths and mark references
  non-public and non-authoritative.
- Validation: 257 tests passed and 1 skipped; Python compile and `git diff --check`
  passed. Independent review findings were remediated and final review reported
  no findings.
- Gate Commit: `82dd3da`. Deployment: targeted local chezmoi apply completed;
  source/deployed identity, idempotent dry-run, deployed fixed-commit helper smoke,
  and fresh Plan skill/protocol probe passed. Gate Exceptions: none. Intended
  Final Push: `origin/main`.

## 2026-07-12 — V3.8 Evidence Envelopes

- Added schema-3 Cycle Records and permission-gated `record-evidence` execution
  with no shell, closed stdin, bounded process-group timeout/output, conservative
  argv metadata, and no environment serialization.
- Added explicit sidecar/withheld/no-content dispositions. Only strict allowlisted
  summaries reach private hash-addressed sidecars; arbitrary text, URLs, binary,
  suspected secrets, and unclassified output are withheld without raw digests.
- Bound envelopes to pre-commit HEAD and explicit path/blob identities; rechecked
  worktree, staged index, and committed tree before Gate Commit binding; rechecked
  envelope and sidecar integrity before Final Push.
- Coupled schema-3 evidence and record deletion through retryable permission-gated
  cleanup while preserving historical schema behavior.
- Added conditional Python guidance for project-owned `op://`/`op run` wrappers,
  lazy grouped Pydantic Settings, `SecretStr`, fake-value tests, and constrained
  credential files. Private local references remain non-public and non-authoritative.
- Validation: 256 tests passed and 1 skipped; Python compile and `git diff --check`
  passed. Builder output received primary integration review; independent security
  review findings were remediated and final review reported no findings.
- Gate Commit: `9fd353d`. Deployment: targeted local chezmoi apply completed;
  source/deployed identity, idempotent dry-run, fresh config resolution, and a
  deployed schema-3 sidecar smoke passed. Gate Exceptions: none. Intended Final
  Push: `origin/main`.

## 2026-07-12 — V3.7 Fixed-Commit Inspection

- Added dependency-free `dbsctrctl inspect` actions for bounded committed-file
  reads, tree pages, literal searches, and object metadata after resolving one
  immutable commit identity.
- Excluded dirty overlay from content while reporting bounded path metadata;
  rejected traversal and action mismatches; disabled Git replacement objects;
  bounded blobs, pages, excerpts, responses, and overlay reporting; and preserved
  UTF-8 boundaries.
- Added the read-only typed `dbsctr_inspect` OpenCode adapter and global allow
  permission, updated DBSCTR audit routing, and advanced new Cycle Records to
  Method Revision `3.7` without rewriting historical records.
- Validation: 243 tests passed and 1 skipped; Python compile, Bun tool build,
  `git diff --check`, real fixed-commit action smoke, and independent security
  review passed. Builder patch was reviewed and its initial bounds gaps were
  corrected before integration.
- Gate Commit: `4af8365`. Deployment: targeted local chezmoi apply completed;
  source/deployed identity, idempotent dry-run, fresh config resolution, deployed
  helper actions, and typed-tool execution passed. Gate Exceptions: none.
  Intended Final Push: `origin/main`.

## 2026-07-12 — V3.7–V3.10 Roadmap Approval

- Approved separate milestones for fixed-commit inspection, sanitized retained
  evidence, report-only semantic reconciliation, and conditional Product Intent
  plus Web/UI guidance.
- Selected Git-object-only reads with bounded output and traversal/overlay
  rejection; hash-addressed local evidence sidecars with conservative withholding;
  and permission-gated record/evidence cleanup.
- Kept DBSCTR out of secret retrieval. Approved conditional Python reference
  guidance for project-owned 1Password wrappers feeding lazy grouped Pydantic
  Settings with `SecretStr` and fake-value tests.
- Kept approved private local repositories non-public and non-authoritative.
  Selected WCAG 2.2 AA by default, non-normative Playwright/Flowbite Pro guidance,
  and project-local MCP only.
- Separated Graphify duplicate-registration cleanup and Herdr LaunchAgent
  reconciliation from the V3.7–V3.10 milestone sequence.
- Validation: 18 lifecycle tests passed; `git diff --check` passed; private
  reference identity was absent from durable artifacts; independent review
  findings were resolved, including conservative withholding of unsafe raw
  digests, summaries, and URLs.
- Gate Commit: `08cd102`. Deployment and operation: not applicable because this
  cycle changes repository documentation only. Gate Exceptions: none. Intended
  Final Push: `origin/main`.

## 2026-07-12 — V3.6.2 Permission And Revision Correctness

- Routed typed `dbsctr_begin` through OpenCode permission evaluation before any
  helper execution; Plan, reviewer, and Builder subagents deny it, selected Build
  agents allow it, and the global fallback asks.
- Prompt-gated DBSCTR cleanup and destructive Herdr commands while preserving
  normal Herdr agent launch behavior.
- New Cycle Records now report Method Revision `3.6` from one helper constant;
  historical records remain readable and are not rewritten.
- Validation: 235 tests passed and 1 skipped; Python compile, Bun tool build,
  `git diff --check`, focused chezmoi dry-run/apply/idempotence, deployed-file
  identity, and fresh `opencode debug config` passed.
- Independent review completed. Its Build-allow concern was rejected because the
  approved permission policy intentionally grants selected Build agents standing
  authorization while requiring every custom-tool call to evaluate policy.
- Gate Commit: `95ef8ba`. Deployment: targeted local chezmoi apply. Gate
  Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-12 — V3.6.1 Integrated Review Corrections

- Added target refresh and explicit stale-base rejection under the delivery lock
  before Final Push changes state.
- Made cycle worktree roots stable when `begin` is invoked from another linked
  worktree.
- Corrected Cycle Record schema/command documentation and narrowed roadmap claims
  to implemented deterministic inventory, explicit reconciliation, optional
  Herdr launch, and agent-driven semantic tracing.
- Validation: 37 helper tests and 233 full tests passed with one expected macOS
  filesystem skip; compilation, diff check, targeted chezmoi deployment, and a
  fresh exact-path independent review passed.
- Exceptions: none. Release: not applicable. Deployment: corrected helper applied
  locally. Final Push target: `origin/main`.
- Gate Commits: `02bcf34`, `1b75001`.

## 2026-07-12 — V3.6 Lifecycle Reconciliation Audit

- Began report-only lifecycle audits at a fixed Git commit, excluding dirty
  overlay from claims while keeping it visible to the operator.
- Separated deterministic lifecycle artifact/graph inventory from semantic
  source reconciliation and from `/qa` quality-tool execution.
- Kept all remediation explicit: structural or semantic updates start scoped
  DBSCTR cycles rather than mutating artifacts during audit.
- Implemented fixed-commit lifecycle triplet inventory, exact object-format-aware
  graph freshness, unverifiable metadata findings, byte-safe dirty-overlay
  reporting, and optional-lock-free Git reads.
- Added typed `dbsctr_audit`, routing and skill semantics, and explicit separation
  from `/qa full` and write-capable reconciliation cycles.
- Validation: 36 helper tests and 232 full tests passed with one expected macOS
  filesystem skip; Python/Bun build, diff check, config resolution, chezmoi
  dry-run/apply, real helper audit, typed-tool audit, and independent review
  passed. Live audit: 10 contexts, zero findings, zero dirty overlay at HEAD.
- Exceptions: none. Release: not applicable. Deployment: helper, skill, routing,
  config, runtime, and typed tool applied locally. Final Push target: `origin/main`.
- Gate Commits: `696971c`, `178bf26`.

## 2026-07-12 — V3.5 OpenCode And Herdr Integration

- Began typed OpenCode status/begin wrappers over authoritative `dbsctrctl` JSON
  and optional Herdr launch of the newly isolated OpenCode workspace.
- Kept DBSCTR authoritative for cycle state, gates, commits, and delivery; Herdr
  owns panes/session visibility only, and launch failure does not falsify cycle
  creation.
- Selected chezmoi management for stable Herdr preferences only, disabled pane
  history to avoid prompt/secret retention, and left generated integration and
  runtime state Herdr-owned.
- Implemented typed `dbsctr_status` and explicit-launch `dbsctr_begin` tools over
  a dependency-free argument-vector runtime; lifecycle state remains in
  `dbsctrctl`.
- Managed stable Herdr preferences, disabled pane history, refreshed the generated
  OpenCode integration from v4 to v8, and reloaded running Herdr configuration.
- Validation: 11 OpenCode control tests and 229 full tests passed; Bun build,
  config resolution, chezmoi dry-run/apply, real typed-status invocation,
  fresh-process skill smoke, and independent review passed.
- Exceptions: none. Release: not applicable. Deployment: OpenCode tools/config,
  Herdr preferences/integration, and DBSCTR skill applied locally. Final Push
  target: `origin/main`.
- Gate Commits: `d9a7363`, `9916235`.

## 2026-07-12 — V3.4 Isolation Automation

- Began automatic creation of upstream-based cycle branches and linked worktrees
  so dirty integration worktrees no longer block independent DBSCTR work.
- Kept unknown ahead commits blocked, retained low-level `start`, and limited
  cleanup to clean completed DBSCTR-owned worktrees whose commits reached target.
- Implemented `begin` with upstream refresh, configured remote/branch handling,
  deterministic branch/worktree creation, rollback on failed start, and JSON
  OpenCode handoff without touching dirty source files.
- Implemented 24-hour default retention and cleanup checks for DBSCTR ownership,
  completion, current/dirty/branch/HEAD state, recorded destination, refreshed
  target containment, and safe branch deletion.
- Validation: 33 helper tests and 226 full tests passed; compilation, diff check,
  chezmoi dry-run/apply, fresh-process smoke, and independent review passed.
- Exceptions: none. Release: not applicable. Deployment: helper and skill applied
  locally. Final Push target: `origin/main`.
- Gate Commits: `da4ddf8`, `2b4191a`.

## 2026-07-12 — V3.3 Worktree Registry

- Began the approved always-isolated cycle architecture with common Git state,
  one active cycle per worktree, globally unique cycle IDs, retained completed
  records, and serialized delivery targets.
- Kept worktree creation, handoff, reconciliation, retention, and cleanup in
  V3.4; V3.3 changes state ownership only.
- Implemented schema version `2` common Cycle Records, per-worktree active
  pointers, globally atomic cycle-ID reservation, worktree/delivery identity,
  canonical target locks, retained completion records, and resumable pointer
  cleanup.
- Validation: 28 helper tests and 220 full tests passed; compilation, diff check,
  chezmoi dry-run/apply, fresh-process skill smoke, and independent review passed.
- Exceptions: none. Release: not applicable. Deployment: helper and DBSCTR skill
  applied locally. Final Push target: `origin/main`.
- Gate Commits: `d444950`, `7d80d21`.

## 2026-07-12 — V3.2 Discovery And Roadmap

- Approved V3.2 protocol correctness: schema-versioned new records, explicit
  applicability plans, ordered gate passing, monotonic risk, and legacy V3.1
  completion without implicit migration.
- Approved always-isolated DBSCTR write cycles as the V3.3 direction, followed by
  worktree automation, OpenCode/Herdr integration, and report-only lifecycle
  reconciliation audit in separate milestones.
- Retained direct-upstream delivery and deferred PR delivery, automatic semantic
  rewriting, permanent worktree retention, and unproven plugin enforcement.

## 2026-07-12 — V3.2 Implementation

- Added schema version `1` Cycle Records with explicit JSON applicability plans,
  committed Engineering Profile identity, mandatory/delivery gate validation,
  and duplicate-key rejection.
- Enforced predecessor disposal before passing later gates while preserving
  immediate failure/unavailable evidence and legacy schema-less V3.1 transitions.
- Added monotonic `raise-risk` and equal-or-stricter `update-plan` transitions;
  stale profile identity blocks Gate Commit and Final Push.
- Added the approved V3.2–V3.6 roadmap and aligned DBSCTR, Discovery, templates,
  lifecycle contracts, and compatibility tests.
- Validation: 214 tests passed; Python compilation, `git diff --check`, OpenCode
  config resolution, chezmoi dry-run/apply, helper smoke, two fresh-process skill
  probes, and independent review passed.
- Exceptions: none. Release: not applicable. Deployment: managed helper and
  skills applied locally. Final Push target: `origin/main`.
- Gate Commits: `da65d0b`, `66df166`, `00c2950`.

## 2026-07-11 — Discovery

- Reached 97% confidence after reviewing DBSCTR V1/V2, Discovery2, QA, domain
  modules, OpenCode routing, tests, CI, Graphify, and current Python lifecycle
  standards.
- Selected a language-neutral core with first-class Python and Security modules
  and future language/framework extension points.
- Selected unversioned `/discovery`, `/dbsctr`, and `/qa` public commands.
- Authorized replacement of V1, source-only archival of V2, and removal of V2
  runtime skills and commands.
- Selected bounded-context Engineering Profile defaults with per-cycle overrides.
- Selected `routine`, `elevated`, and `critical` risk levels.
- Replaced mandatory phase commits with evidence checkpoints and repository-owned
  commit policy.
- Selected short normative modules with optional provider/tool references.
- Deferred public branding; DBSCTR V3 remains the working name with MethodWeave
  and RigorWeave recorded as candidates.
- Added behavior scenarios for unversioned routing, Engineering Profiles,
  risk-scaled gates, full lifecycle completion, capability-aware QA, progressive
  modules, V1/V2 migration, OpenCode handoff, and evidence checkpoints.
- Defined the OpenCode architecture, Engineering Profile and Gate Ledger shapes,
  module/reference layout, public interfaces, and dependency-aware backlog.
- Defined risk, gate, development, completion, QA capability, module, Python,
  Security, migration, and OpenCode adapter contracts plus configured validation
  authorities and smoke scenarios.

## 2026-07-11 — Implementation

- Replaced unversioned V1 Discovery and DBSCTR skills with V3 and retained `/qa`.
- Added Engineering Profile, Gate Ledger, risk classification, six-phase
  Development Kernel, and Review/Integrate, Release, Deploy, Operate, and
  Maintain/Retire gates.
- Added Python and Security modules and normalized Data, Cloud, ML/AI, and
  Analytics into provider-neutral modules with optional references.
- Archived complete V2 source, now retained beneath `docs/_archive/opencode/skills/v2/`, and
  removed V2 runtime skills and commands.
- Added unversioned `/discovery` and `/dbsctr` commands, retargeted global routing,
  and extended QA with optional capability coverage.
- Added deterministic lifecycle contracts and CI path coverage for skills,
  OpenCode routing, lifecycle specs, and chezmoi migration manifests.
- Extended the declared Python `>=3.12` CI matrix through current stable Python
  3.14 so runtime support claims have oldest/newest evidence.
- Corrected thin commands after initial runtime probes answered from memory; the
  commands now require skill-tool loading before execution.
- Updated active QA, control-plane, prompting, graph-routing, analytics, and V2
  historical specifications.
- Reviewed all delegated module patches and remediated an independent final audit
  covering stale active constraints and CI migration paths.

### Validation

- Initial focused lifecycle run failed all 8 tests for the intended missing V3
  surfaces.
- Focused lifecycle and control-plane tests passed: 15 tests.
- Full configured pytest suite passed: 185 tests.
- `git diff --check`, `opencode debug config`, and chezmoi dry-run passed.
- Chezmoi applied V3 and removed deployed V2; `chezmoi status` returned clean.
- Live `/discovery`, `/dbsctr`, and `/qa` probes loaded the exact skills and
  returned the required artifacts, phases/gates, and capability statuses.
- `graphify update .` rebuilt the code graph with 1,366 nodes and 1,557 edges.
- No release, remote deployment, push, stage, or commit was performed.

## 2026-07-11 — Automatic Git Lifecycle Follow-Up

- Approved coherent Gate Commits during DBSCTR cycles and one normal Final Push
  after all required gates pass.
- Required cycle-start branch/upstream/ahead-state capture, intended-file staging,
  passing affected evidence, a clean worktree, and post-push verification.
- Prohibited automatic force-push and unsafe pushes that include unrelated
  pre-cycle commits, lack an upstream, change destination, or follow failed DVC
  synchronization.
- Added and passed a deterministic Git-lifecycle contract; the full configured
  suite passed 186 tests.
- Deployed the updated skill/routing and verified a live `/dbsctr` probe reports
  Gate Commit, Final Push, and stop conditions from the loaded skill.

## 2026-07-12 — V3.1 Discovery

- Approved a compatible V3.1 evolution under existing public commands and paths.
- Separated Gate Applicability, Gate Result, and user-approved Gate Exception.
- Selected `.git/dbsctr/` for active, non-portable Cycle Records; specifications,
  tests, commits, and CI remain durable authority.
- Required every cycle to review README, maintain a live BACKLOG item, and append
  one compact CHANGELOG entry at completion without forcing meaningless README edits.
- Selected a dependency-free `dbsctrctl` for deterministic state, artifact,
  Gate Commit, and Final Push checks. Raw Git writes remain permission-gated.
- Deferred an OpenCode plugin until measured helper bypass or compaction loss
  justifies ambient enforcement.
- Approved a read-only OpenAI reviewer route and fresh-process runtime validation.

## 2026-07-12 — V3.1 Implementation

- Separated Gate Applicability, Gate Result, and user-approved Gate Exception in
  lifecycle artifacts, skills, templates, QA output, and deterministic state.
- Added `dbsctrctl` with clean-cycle start, artifact identity checks, gate
  evaluation, permission-gated exceptions, safe Gate Commits, destination-bound
  Final Push, idempotent finalization, and separately approved DVC evidence.
- Replaced percentage readiness with a material-question criterion and allowed
  risk-scaled artifact compression without silently skipping kernel concerns.
- Added a read-only OpenAI reviewer and narrow OpenCode permission rules that deny
  force-push and hook bypass while allowing validated helper Git actions.
- Validation: 206 configured tests passed before artifact closure; JSON rendering,
  `git diff --check`, chezmoi dry-run/apply/status, fresh skill probes, helper
  smoke, and reviewer delegation passed.
- Exceptions: none. Deployment: local chezmoi targets applied. Final Push target:
  recorded `origin/main`; actual result is reported after push.
- Gate Commit: `c9827e0`.

## Reconciliation path repair

Prepared merge inventories now retain more than 512 paths, with conservative
8192-path/4096-byte-per-path validation before merge mutation. Evidence admission
permits only an unchanged regular root `.env.template` from the recorded remote
upstream; all other secret-name guards remain. A real 514-path regression failed
on the original report bound, then on the template guard, before passing.
Lifecycle and native compatibility tests: 382 passed, 47 subtests passed, one
platform-dependent filename test skipped. Production deployment and hosted
qualification are pending; no FnB delivery credit or native qualification claimed.

The operator additionally approved a reconciliation-only compatibility refresh.
It verifies unchanged native boundary code, fixed function headers, the retained
native qualification and exact merged repair bytes. Disposable transaction tests
exercise real file exchanges and exact rollback; they are not new native evidence.
Production refresh requires an idle operator invocation and subsequent native
control check. No production selection or journal has been changed in this cycle.

The operator additionally approved a reconciliation-only compatibility refresh.
It verifies unchanged native boundary code, fixed function headers, the retained
native qualification and exact merged repair bytes. Disposable transaction tests
exercise real file exchanges and exact rollback; they are not new native evidence.
Production refresh requires an idle operator invocation and subsequent native
control check. No production selection or journal has been changed in this cycle.
