# Paced Startup And Failed-Restore Retention

## Domain And Evidence

Home: `shell_auth_startup`; owner: dotfiles maintainer. Use its Engineering
Profile with Python, Security and Cloud modules; risk: elevated. Existing
OpenCodeSession, HerdrPane, centralized state root and recovery manifest remain
the domain. Conversation persistence belongs to OpenCode; the manifest records
reopening intent and is not a history database.

The source wrapper retries shlock 200 times with 0.1-second sleeps while the
holder can sleep six seconds for launch spacing. Concurrent restoration can
exhaust the roughly twenty-second acquisition budget even while other launches
succeed. Every lock failure currently emits the same message and discards shlock
stderr. This proves a contention defect, not the precise cause of a past failure.

The recovery helper replaces its manifest with only currently running explicit
OpenCode session arguments. The owner starts its watcher even after restore
failure. Thus failed entries can disappear on the next capture while conversation
history remains intact. Current health and database existence checks do not prove
all pre-restart work was persisted or reconstruct the original failure.

## Startup Contract

Preserve at least five-second spacing and exact argument forwarding. A burst of
30 healthy concurrent session resumes must complete without false unavailable-
storage failures; allow the approximately three-minute paced queue to drain.
Retain bounded admission: distinguish a progressing queue from a stalled lock,
and fail a continuously stalled holder after twenty seconds without progress.
Bound total admission to five minutes. Use monotonic elapsed time for deadlines;
clock rollback, stale locks and interruption must not weaken exclusion.

Reuse the existing shlock coordination identity during transition so older and
newer wrappers cannot admit starts independently. Do not delete a live owner's
lock. Preserve stale-owner handling, timestamp validation, external-volume
preflight, no internal fallback, and non-Herdr behavior. Give sanitized distinct
diagnostics for stalled/busy admission and unsafe/unavailable state. Do not claim
that Herdr Host doctor diagnoses lock contention.

## Recovery Persistence Contract

The helper owns a versioned manifest, atomically replaced under one shared
exclusive lock for restore, capture and watch. Accept legacy schema 1 as pending
recovery intent. Write schema 2 with exact top-level fields `schema_version` and
`sessions`; each entry has `pane_id`, `directory`, `session_id`, and
`recovery_state` (`pending` or `observed`). Validate types, exact keys, identifier
syntax and uniqueness before any write or launch. The records remain private;
never publish their identifiers, directories or transcript contents.

At restore start persist all existing entries as pending before invoking any
launch, making interruption retryable. Clear pending only after observing the
exact session running. Capture preserves pending entries that are absent from the
current process inventory. An observed entry absent from a successful subsequent
inventory is an intentional closure and can be removed. A failed or partial
inventory cannot remove entries. Resolve a manually reopened pending session to
its verified current pane/directory without retaining a duplicate old mapping.

An occupied or missing pane, different session, missing directory or unknown
OpenCode identity leaves recovery pending and reports bounded failure. Never send
commands to a replacement/occupied pane or move a session automatically. Check
identity and recorded directory before launching. Conflicting pending mappings
must remain recoverable with a diagnostic rather than being silently discarded;
if representing them requires changing this schema, reopen readiness first.

`--check` remains read-only with respect to recovery intent. Interrupted writes
leave either the prior complete manifest or the new complete manifest. Reject
symlinks and unsafe state targets; do not follow links or clobber unrelated files.
Older helpers reject schema 2; rollback must preserve a private backup and must
not feed schema 2 into an old writer or silently discard pending entries.

## Visual Evidence

State and interaction: required transition table below. Review question: when may
a recovery entry be forgotten? Canonical source: Recovery Persistence Contract;
owner: maintainer; change trigger: capture/restore semantics or schema changes.

| Prior state | Verified event | Next state/action |
|---|---|---|
| Legacy entry or either state | Restore begins | Persist pending before launch |
| pending | Exact session observed, including manual reopen | observed at verified current location |
| pending | Session absent or restore fails | Retain pending |
| observed | Complete successful inventory no longer contains session | Remove closed entry |
| either | Inventory invalid, partial or unavailable | Preserve prior manifest; report failure |
| either | Collision, unsafe target or mismatched identity | Refuse launch/destructive reconciliation |

**Text Equivalent:** A missing session is forgotten only after it was previously
observed and a complete successful later inventory confirms absence. A restore
first marks every entry pending; a failed launch or inventory cannot erase it.
Exact observation permits later intentional closure. Conflicts never authorize
overwriting a pane or discarding unresolved intent.

Boundary, data/trust and dependency/deployment: not_applicable; existing private
local state and signed-host boundaries remain unchanged. Schema: not_applicable;
the flat versioned field contract above is clearer than an ER diagram.
Quantitative: not_applicable; the burst size and deadlines are acceptance limits,
not benchmark measurements.

## Acceptance And Rollback

Focused pytest checks must first fail against the old behavior, then pass for:
30 concurrent resumes with spacing; genuine stalled lock; dead owner; cancellation;
bad timestamp and state targets; legacy read; failed-restore plus capture plus
helper restart; manual reopen; observed-session closure; conflicting/occupied
panes; capture/restore concurrency; atomic-write failure; and read-only check.
Use simulated time where appropriate plus a bounded real-process lock probe.
Tests never target live sessions, manifests or the running Herdr server.

Update current README/operation guidance and context changelog, preserving
historical evidence. No live restart or deployment is authorized by this slice.
Targeted rollout owns private backup, installed-byte verification, loaded-watcher
proof and operator-approved exact-session recovery qualification.

## Linux Cancellation Follow-Up

PACING-CANCEL-RACE-001 deferred cancellation across the macOS `shlock` child
only. The Linux path creates the lock file and records ownership several
statements later, so a cancel inside that window exits with the signal status
and leaves the lock it created. Post-merge run 49904075227 on `main` failed
`test_cancelled_pacing_releases_its_lock` this way once. A later start reclaims
the lock of a dead owner, so admission was not blocked.

**Follow-up of `PACING-CANCEL-RACE-001` · `session-recovery` ·
`PACING-CANCEL-RACE-002` · INT-021.** The Startup Contract above already
requires that interruption not weaken exclusion. This follow-up makes the
Linux path meet the same Pacing cancellation contract as macOS.

**Build acceptance, in addition to the cases above:**

1. Start red on Linux: a deterministic test delivers SIGINT and SIGTERM after
   the lock file exists and before the owner is recorded, and the file remains.
   Green: the helper exits with the signal status, releases its own lock and
   restores the signal mask. The real-process probe passes.
2. A cancel that arrives while another owner holds the lock leaves that lock
   intact.
3. Extend the Pacing cancellation contract in the startup README to the Linux
   path and record the repair in the context changelog. No live helper
   activation or session restart.

One Lifecycle writer owns the same Build paths, gates and verified-merge plan
as the source slices: tests first with a recorded red run, one draft PR to
`main`, Session B's exact-head review and the operator's merge approval.

## Admission And Hang-Up Follow-Up

The drain test asserted the instant at which each wrapper hands over to the
session. Pacing spaces admissions: a holder writes the timestamp under the lock
and the next holder sleeps from that write. Between the write and the handover
there is no lock, so a wrapper delayed there makes the next handover look early.
Post-merge run 49928416586 on `main` failed
`test_eighty_concurrent_resumes_drain_with_spacing` once this way: one handover
came about 3.5 seconds late. On the host, 80 real wrappers under 240 busy loops
and under 48 write-sync-delete loops kept admissions and handovers 5.0 to 6.0
seconds apart; the late handover was not reproduced. Session B's second review
of PR #492 also noted that SIGHUP and SIGQUIT keep their default action.

**Follow-up of `PACING-CANCEL-RACE-002-R1` · `session-recovery` ·
`PACING-ADMISSION-SIGNALS-001` · INT-022, INT-023.**

**Build acceptance, in addition to the cases above:**

1. Start red: with one handover held back 3.5 seconds among four resumed
   sessions, the current assertion on handover markers fails. Green: the test
   observes the write of the pacing timestamp and asserts admissions at least
   4.8 seconds apart, reporting the held handover; the 80-resume test asserts
   admissions the same way. No wrapper change.
2. Start red: a paced start cancelled with SIGHUP or SIGQUIT during acquisition
   exits by the signal and keeps its lock. Green: the signal stays pending until
   ownership is recorded, the helper exits with 128 plus the signal, releases
   its own lock and leaves another owner's intact, on Linux and on macOS; the
   real-process probe covers all four signals.
3. Extend the Pacing cancellation contract in the startup README to the four
   signals and record the repair in the context changelog. No live helper
   activation or session restart.

One Lifecycle writer owns the same Build paths, gates and verified-merge plan
as the follow-ups above: tests first with a recorded red run, one draft PR to
`main`, Session B's exact-head review and the operator's merge approval.


## Handover Spacing Follow-Up

PACING-ADMISSION-SIGNALS-001 moved the drain test's assertion to admissions.
The wrapper drops the lock three system calls before the handover and the
next start spaces from the timestamp write, so a wrapper delayed there makes
the next session start close behind it. Run 49928416586 on `main` recorded
the size of it: one handover came 3.0 seconds after its admission
(`minimum_exec_gap` 3.005), and the test as relaxed cannot promise any
spacing between the sessions themselves. The operator decided on 2026-12-17
that macOS is out of support entirely; only Omarchy and RHEL remain.

**Follow-up of `PACING-ADMISSION-SIGNALS-001` · `session-recovery` ·
`PACING-HANDOVER-001` · INT-024, INT-025, INT-026.**

**Build acceptance, in addition to the cases above:**

1. Start red: with one handover held back 3.5 seconds among four resumed
   sessions, handovers come less than 4.8 seconds apart. Green: the lock is
   one native `flock` that the kernel closes at `exec`, so the next start is
   admitted only after the held handover, and handovers keep their spacing.
   The 80-resume test asserts handover spacing again.
2. A start that finds a handover recorded within the last minute waits six
   seconds from its own admission; with an older or missing record it hands
   over at once. A cancelled start releases its own lock and leaves a lock
   held by another process intact; a start that finds the lock held for
   twenty seconds reports contention.
3. Remove the `shlock` path, the darwin-only test and the macOS wording of
   the Pacing cancellation contract; record the change in the startup README
   and changelog. A helper rollout on a host stays a separate operator
   decision.

One Lifecycle writer owns the same Build paths, gates and verified-merge plan
as the follow-ups above: tests first with a recorded red run, one draft PR to
`main`, Session B's exact-head review and the operator's merge approval.


## Future Handover Stamp And Test Pin Follow-Up

Session B's review of `PACING-HANDOVER-001` (verdict
`pacing-handover-001-r1` at `e874fc91`) found the handover-held lock sound
and left one requirement limit and one test gap. The limit: the wrapper
hands over at once for a pacing timestamp ahead of the clock, and the
contract's "older or missing record" says nothing about a future one, so
after a step back of the clock the next start hands over immediately; in the
probe the second handover came 33 milliseconds after the first. The test
gap: four mutations of the wrapper survive the pacing test selection today:
the lock path check removed, the six-second wait applied to every stamp, the
pid written into the lock file at acquisition, and the four cancellation
signals not deferred across the acquisition. A fifth mutation, the stall
deadline removed, is caught by a hang of up to ten minutes and not by a
failure. The informational limits stay stated limits: a mixed main and new
wrapper pair spaces about two seconds apart, and removing the lock file from
outside the wrappers during a hold is no wrapper's behaviour.

**Follow-up of `PACING-HANDOVER-001` · `session-recovery` ·
`PACING-CLOCK-PINS-001` · INT-027, INT-028, INT-029.**

**Build acceptance, in addition to the cases above:**

1. Start red: with the recorded timestamp one hour ahead of the clock, the
   next start hands over at once. Green: a stamp ahead of the clock waits
   six seconds from its own admission as a recent stamp does, and only an
   older or missing stamp hands over at once.
2. Start red, one mutation at a time: the four surviving mutations of the
   wrapper pass the pacing tests today. Green: each fails the named test, and
   a wrapper without the stall deadline fails the stalled-start test within
   bounded time instead of hanging.
3. State the future-stamp rule in the Pacing handover and cancellation
   contract of the startup README and record it in the context changelog.
   No helper activation or session restart.

One Lifecycle writer owns the same Build paths, gates and verified-merge plan
as the follow-ups above: tests first with a recorded red run, one draft PR to
`main`, Session B's exact-head review and the operator's merge approval.


## Recovery Helper Retirement

The operator decided on 2026-12-18 to retire the recovery helper. Its
original job went to HARNESS-HERDR-INDEPENDENCE on 2026-10-09, when ordinary
OpenCode launches stopped consulting Herdr Host or invoking recovery pacing;
what remained was the explicit restore of failed sessions, paced six seconds
apart. The RHEL target already ignores `herdr-server-owner` and
`herdr-opencode-restore` in `.chezmoiignore`, because stock Herdr resumes
agents. On the Omarchy host the installed `opencode` wrapper never calls the
helper, `herdr.service` starts `omarchy-herdr-server`, no unit, config or
wrapper starts `herdr-server-owner`, and the helper has left no state: there
is no `herdr` directory under the state root, no pacing lock or timestamp, no
process and no journal line during the inspection. This is evidence for that
host on 2026-12-18, not proof that every installed copy is idle.

**Retirement of `session-recovery` · `shell_auth_startup` ·
`recovery-helper-retirement` · INT-030, INT-031, INT-032.**

**Build acceptance:**

1. The helper `dot_local/bin/executable_herdr-opencode-restore`, its owner
   script `dot_local/bin/executable_herdr-server-owner.tmpl` and
   `tests/test_herdr_session_recovery.py` are removed from the tree.
   `tests/test_opencode_v2_session_recovery.py` imports the deleted fixture
   and exercises only the retired helper. Remove it and both suites' entries
   in `tests/ci_shard_allocation.json`. Remove direct owner/helper cases in
   launch and distribution tests. Retain coverage for independent OpenCode
   launch arguments, state routing, native resume and guarded maintenance.
2. The knowledge-store source profiles and `.chezmoiignore` no longer name
   the retired files; the startup README, `OPERATION.md` and the distribution
   feature docs state the retirement and point to stock Herdr's own resume;
   and the tickets and handoffs that record the helper's history stay.
3. Check the rendered managed inventories for Omarchy and RHEL: neither
   may include either command. Negative assertions, stale-install cleanup
   paths and historical records may name the files. No supported runtime
   may depend on them.
4. After merge, check the installed generation and active consumers again.
   Stop on any remaining use. Cleanup requires separate operator approval,
   retained preimages and a receipt. Preserve live sessions and any existing
   recovery data. Do not roll out a replacement helper.

**External dependency and sequencing (2026-12-19):**

At `main` `89842205`, `swarm-home` from PR #501 still loads the helper for
reattachment. `tests/test_swarm_home.py` exercises the real owner. Linux
worker rollout Discovery at `85b05f94` still promises reattachment. The
`opencode_control_plane` owner must clear the dependency and reconcile the
rollout contract. Preserving open and live reuse while holding on a missing
coordinator is a proposal pending that owner's scope decision, not an
approved behavior change here.

| Step | Exit evidence |
|---|---|
| Local removal | Affected tests and both target inventories pass; this alone does not qualify Swarm |
| Dependent change | Confirm the owning change on protected `main` and the matching rollout contract |
| Integration | Reconcile against that base; run the full Swarm file and affected suites; verify no supported consumer loads the helper |
| Publication and landing | Complete Review/Integrate and Maintain/Retire, obtain exact-head approvals and follow the coordinated protected route |
| Host cleanup | Separate post-merge approval and reversible cleanup on the inspected host |

One Lifecycle writer owns the Build paths, gates and verified-merge plan as
the follow-ups above: one draft PR to `main`, Session B's exact-head review
and the operator's merge approval. A removal has no red run; verify the
tracked deletions, absence from managed targets, removal of live dependencies
and passing remaining tests.
