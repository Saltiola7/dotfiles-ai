# DBSCTR End-to-End Cycle & Swarm Telemetry

**Discovery contract · `CYCLE-TELEMETRY-001` · `cycle-swarm-telemetry`.**
The lifecycle maintainer owns one source slice in [DBSCTR Cycle Speed](../../../initiatives/dbsctr-cycle-speed/README.md).
Use the [Engineering Profile](../PROFILE.md), Method Revision 3.30 and
[applicability plan](../../../initiatives/dbsctr-cycle-speed/TELEMETRY.plan.json).
Python, Security, Data, Analytics and ML/AI apply. **Critical risk:** private
history and execution evidence share a writer with gate and publication checks.
Delivery is one draft PR to protected `main`, with `verified_merge` completion.
These are proposed interfaces. No installation or live capture is implied.

The Build primary needs to locate time spent implementing, validating,
waiting for proof and delivering each slice. An analyst needs a bounded
report that can be matched to public CI without receiving the private ledger.
The operator approves work and receipts in chat. The primary does all timing
and accounting. **Never modify `agent`, `model` or provider routing defaults
anywhere in `Saltiola7/dotfiles-ai`**, including examples and fixtures.
Keep company-, provider- and model-neutral defaults.

## What failed

At the merge of PR #514, `workflow_operation_start` and
`workflow_operation_finish` pair an operation with a `task` span whose
attribution is `unavailable`. Even a successful finish retains that value.
`autonomous_runtime` rejects the entire sample on the first such span.
On 2026-12-22 the installed schema-1 report counted 35 completed, 35 partial,
zero complete and zero unavailable cycles. All 35 first failed the attribution
test. The lifecycle subset had 20 partial out of 20. These are overlapping
populations. The observation identifies the first rejection only.

The helper cannot observe the primary's work between invocations. Changing
the attribution constant, dropping these spans or using calendar time would
hide the gap. Extend [cycle performance](cycle-performance.md) with explicit
primary coverage. Preserve [helper operation semantics](workflow-regression-feedback.md),
the [gate policy](gate-evidence-invalidation.md) and the separate
[History and Incident repair](history-v2-projection.md). History availability
has no bearing on cycle timing.

## One timeline per completed cycle

**Which actor can account for each interval?** The helper supplies timestamps.
The primary declares what it was doing, including every pause. This is explicit
cycle attribution; native session, actor, usage and cost can remain unavailable.
Use the existing activated workflow policy and private phase ledger. Keep
local-only quiet paths, policy-off behavior and the original `phase-span`
start/finish interface intact.

```text
dbsctrctl phase-span --cycle-id ID --sequence N --from STATE --to STATE --json
dbsctrctl cycle-performance --json [--schema-version 1|2] [--public-selection -]
```

The first form is exclusive of all legacy span options. It takes no clock,
duration, actor assertion, path, state-root override or free text. Its closed
response is `{schema_version:1, sequence:N, state:STATE, status:recorded|replayed}`.
Use the original registered native task checkout and branch. Require the
same cycle, repository, checkout, admission and writer authority throughout.
An ID by itself proves none of these. Recheck under the existing per-cycle
exclusion before each write. Respect grant, claim, lineage and recovery holds.
Require the matching pointer while active. A local-only or policy-off cycle
cannot start this protocol. An unsupported helper must leave coverage
unavailable and allow the primary to continue the underlying workflow.

`STATE` is `implementation`, `remote_proof`, `delivery`, `operator_wait`,
`external_wait`, `unknown` or `completed`. The first three are work states.
While active, switch among them or enter a pause. Resume a pause into work.
Enter `remote_proof` only with enrollment. Any open state can transition
to `unknown` and then resume work. Reject other transitions except the
handoff and completion below. Send each marker before the next activity.
The primary owns this step even when the operator approves in chat.

| Given | When | Then |
|---|---|---|
| Approved actual registration succeeds | The helper binds the finished `begin` or `start` interval to the new record | Open a provisional `implementation` segment at that finish. Preflight, resume and failed or unassociated registration cannot start a timeline. |
| The primary takes control immediately | It confirms the handoff with sequence 1, `implementation` to `implementation` | Confirm uninterrupted work since registration returned. If that cannot be confirmed, use `unknown`; never reconstruct earlier work from later evidence. |
| A different activity or a pause starts | The primary declares `--from` equal to the current state and `--to` the next state | Close and open at one helper timestamp. Confirm only observed continuous work. Mark a lost boundary with `--to unknown`; the affected interval and cycle stay partial even after resuming. |
| A decision is needed | Before asking, enter `operator_wait` or `external_wait`; on resumption return to the actual work state | Exclude the recorded pause. External wait means a required external decision. Ordinary tool, provider, QA, CI and dependency waits remain work. No timer, polling or approval expiry. |
| Final Push releases the pointer and the cycle is `awaiting_merge` | Continue delivery and pause markers in the original checkout | Validate the frozen publication and absence of a foreign active pointer. Only the new ledger observations may change. Never restore the pointer or re-enter publication. |
| Normal completion or separately approved merge accounting succeeds | The primary closes `delivery` with `--to completed` | Seal once at the validated helper `completed_at`. Require the confirmed completion and matching delivery, last transition no later than completion and completion no later than this call. Exclude time spent reporting afterward. |
| A response is lost | Repeat the identical sequence, source and destination | Return `replayed` without changing time. Reject conflicting reuse, skipped sequence, wrong state, foreign checkout, late writes or a second seal. Never retry a delivery or receipt to obtain timing. |

**Text Equivalent.** The first marker confirms the handoff. Each next marker
closes the prior activity and starts the next. Work and pauses may alternate.
Only a successful delivery can close the timeline. Missing confirmation,
uncertain continuity, changed owner or interruption prevents complete credit.
After publication the sole new permission is to append timing for the
already-bound timeline. In `awaiting_merge` allow only delivery, pause and
unknown transitions; in `completed` allow only the seal and identical replay.
Check the original worktree binding even if accounting ran elsewhere.
Preserve every existing mutation guard on legacy span and lifecycle commands.
Validate a monotone positive integer sequence. A rejected marker writes
nothing, returns nonzero with empty stdout and a fixed diagnostic, and cannot
authorize another action. Replay checks the stored transition under current
authority. Only the last accepted transition can be replayed.

### Six wall-clock durations

**What owns a millisecond when a command runs inside another activity?**
Take half-open intervals in integer milliseconds. Use helper UTC boundaries,
floor sub-millisecond precision once per boundary, and check elapsed time
against a monotonic clock within an invocation. Clock reversal, conflicting
times or a discontinuity the primary cannot explain makes coverage partial.
The window begins at actual registration entry and ends at completion. Clip
only the returning tail of a successful terminal operation that itself
recorded completion. Calendar time still begins at `created_at`.

| Field | Owner and bounds |
|---|---|
| `begin_ms` | Successful registration entry through its return boundary. Exclude Discovery, preflight and prior approval. |
| `implementation_ms` | Confirmed `implementation` segments, including planning, edits, coordination, review and local work outside the more specific operations. |
| `gate_evidence_ms` | Actual `record-evidence` and `reference-evidence` entry through outcome, including isolation, validation and persistence. A reference measures only the reference operation. |
| `gate_commit_ms` | `gate-commit` entry through outcome, once per invocation even for multiple gates. |
| `remote_proof_ms` | For an enrolled plan, the primary marks `remote_proof` from requesting or joining validation through disposition. Include actual `record-tree-proof` and publication verifier intervals. Charge only observed wait and verification on reuse. |
| `delivery_ms` | The primary marks `delivery` before reconciliation or publication and through completion, including required CI, review and accounting work. Include actual `reconcile-target` and `final-push` intervals. Return to implementation for further edits. |

**Text Equivalent.** Count registration once. For the rest of the window
split at every boundary. Specific operations override the primary activity:
remote verifier, Gate Commit, gate evidence, then reconciliation or Final Push
in that order. Otherwise use the declared activity. Nested verification
therefore counts once as proof. Union repeated or concurrent intervals in
each class. Include failed attempts that consumed time. Preserve each attempt
and its actual outcome. Sum the six disjoint active durations to obtain the
same value as the union of all active intervals. Per-cycle sums do not imply
that marginal percentiles add or that concurrent workers ran serially.

Record automatic start before the action and finish on the actual success or
failure path. Use the existing operation pair where available. Add bounded
command observations for missing boundaries without extending external
feedback or invoking the producer. A zero process exit with failed evidence
remains a failed observation. For proof require the primary's confirmed
interval around the enrolled acquisition, including reuse, and the matching
[tree proof](../../../initiatives/dbsctr-swarm-validation/TREE-PROOF.md).
Hosted CI alone is delivery. A proven unenrolled cycle has no proof phase.

### Evidence and availability

**What evidence permits complete coverage?** Keep the private Cycle Record,
workflow events, span schema and frozen sections readable as written.
Use one versioned companion relation in the existing private ledger, outside
the reserved `phase_` table namespace. No second database, new service,
migration on read or new Cycle Record field. Require a closed schema,
validated storage and a prepared reader before enabling writes.

| Relation to the original record | Contract |
|---|---|
| One private binding per measured cycle | Bind repository, cycle and initial checkout using the existing private identities and a domain-separated digest of immutable registration facts. Reject cross-repository ID collisions. Keep private join keys in custody only. |
| Ordered markers | Consecutive integer sequence starting at 1, source and target from the table above, helper time and terminal binding when sealed. Unique per binding and sequence. No reopening a seal. |
| Observed operations | One opaque event key, operation class, helper start, optional finish and outcome. Match legacy automatic rows by the exact cycle, event/span key, operation mapping, times and result. Reference existing evidence by private key only. |
| Counter observations | One typed reason per persisted metric increment, keyed by binding, metric and the resulting positive counter ordinal. Retain trigger and affected gate from the fixed gate list. |

**Text Equivalent.** A private binding joins three kinds of observation to
one cycle. Exact identity makes retries idempotent. Use bounded transactions
under the phase owner's lock, with no lock held across work, approval or
network I/O. Preserve the one-second lock budget. Cap new observations at
4,096 per cycle, each at most 1 KiB encoded; reserve space to mark loss.
Keep the existing retention, privacy invalidation and deletion ownership.
Never prune or edit prior evidence to fit. Validate the relation on read and
integrity check. Preserve old ledger metadata; demonstrate older readers
still read their original data. Unknown versions or malformed storage must
fail closed without repair or private error text.

- Reconcile the sequence against actual recorded executions, references,
  commits, proof attempts, delivery and completion. Every observed operation
  needs one valid pair and a covering active segment. A new complete timeline
  supplies independent explicit attribution for matching automatic children;
  retain their original unavailable native attribution. No unpaired,
  unfinished, unknown-result or otherwise unattributed span may be discarded.
  Existing explicit or adapter work must also fit the timeline. A positive
  intersection of any active work with a pause invalidates it; touching is safe.
- Missing expected events, no active work, an unsealed timeline, a gap,
  loss, overflow, ownership uncertainty or conflicting bindings preclude
  complete timing. Mark partial when evidence exists and unavailable when
  absent. A capture failure must leave an incomplete start or detectable
  coverage gap. The primary records uncertainty on the next boundary if a
  write failed. Never infer uninterrupted work from silence after a crash.
  Optional errors yield a bounded diagnostic and no credit. Preserve the
  underlying operation's exit status, obligations and evidence.
- Apply the phase owner's 90-day retention to new observations, including
  private backups and restores. Prune only through authorized maintenance.
  Expired observations supply no credit even before pruning. Never piece
  together a new complete sample from a surviving suffix or reconstruct
  expired work from workflow events. Preserve calendar and counter evidence
  under its existing authority. Timing retention never expires an approval.
- Without the new timeline retain the exact legacy reducer, including prior
  complete explicit samples, unavailable attribution and no-row semantics.
  Never backfill old cycles. Keep old `phase-report` behavior and quiet
  `complete-local` and `complete-external` paths. A missing marker must never
  block required accounting. A caller unable to mark work reports the gap.

## Why a gate changed

**Which transitions count?** Derive reasons from the admitted transition and
typed outcome only. Keep `apply_gate_result` and `invalidate_later` free of
I/O. Publish observations only for deltas confirmed by the successful
record save, including the eventual authoritative save during recovery.
Keep `metrics` unchanged. The first matching cause below wins.

| Metric and increment | Closed reason mapping |
|---|---|
| `gate_failures`: entering failed or unavailable from outside that pair | For recorded execution, classify a cutoff as `timeout` or `output_limit`, missing executable as `program_unavailable`, a nonzero validator as `validator_failed`, candidate mutation causing failure as `candidate_modified`, verified input drift causing unavailability as `input_drift`, remaining unavailable execution as `evidence_unavailable`. For admitted `set-gate` replacement use `recorded_failure` or `recorded_unavailable`. |
| `gate_reopenings`: each later required passed gate actually changed to pending | Direct applicability tightening → `applicability_tightened`; stricter plan including risk escalation → `plan_tightened`; loss of an exception on a repeated failed/unavailable disposition → `exception_removed`; otherwise the triggering result gives `upstream_failed`, `upstream_unavailable` or `upstream_pending`. |
| `remediation_rounds`: passed directly replaces failed or unavailable | Prior result selects `passed_after_failure` or `passed_after_unavailable`, including an admissible reference. |

**Text Equivalent.** Count a failure once on entry, a reopening per affected
success, and a recovery only on a direct pass. Changing failed to unavailable
adds no failure. Removing an exception can still reopen later successes.
A rejected stale HEAD, denied write, advisory timeout or repeated read alone
adds nothing. Never classify from argv, output, reason prose or exception
strings. Map the capture cutoff `overflow` to `output_limit`. Count an
input or candidate change only when it determined the saved gate result.
For every metric use `unavailable` for missing reason ordinals,
including legacy totals. Reject impossible ordinals, duplicates with different
causes and unknown enums. Every histogram sums exactly to its `quality` total
across all selected cycles, including those with incomplete timing.

## Read-only report and public comparison

Default `cycle-performance --json` and explicit `--schema-version 1` keep the
exact [version-1 shape](cycle-performance.md#interface). Both versions use
the same runtime decisions, historical validation, deduplication, filters,
quality totals and completed denominator. The performance audit selects
`--schema-version 2` on a supporting helper; retain legacy reporting on older
installations and disclose missing capabilities. No read creates a ledger,
contacts a forge, scans native history or changes a gate.

The [closed version-2 schema](cycle-performance-v2.schema.json) is normative.
Return one deterministic JSON object, sorted keys and filter **names** only,
at most 16 KiB. Reject duplicate keys, booleans as counts, non-integral or
non-finite numbers and overflow. No identifiers, raw inputs, labels supplied
by users or arbitrary maps. Emit every reason bin, including zero counts.

- `counts.completed = complete + partial + unavailable`. Coverage is
  `complete * 10000 // completed`, or zero for no completions. Only complete
  samples enter autonomous statistics. Calendar uses every valid creation
  and completion pair. Means use integer floor; p50 and p90 use nearest rank
  `ceil(p * n) - 1` over sorted available values. Empty statistics are
  `"unavailable"`. A measured zero is valid.
- Each distribution partitions the same completed population. For phases,
  use one total per fully reconciled cycle. A proven inapplicable phase is
  `not_applicable` (unenrolled proof or a route with no such obligation or
  attempt). Otherwise incomplete new timing is `partial`; absence of new
  phase evidence is `unavailable`. Never infer a zero from missing events.
- `proof` partitions the population by validated frozen tree receipt
  (`verified`), proven absence of enrollment (`not_enrolled`) or insufficient
  authority (`unavailable`). Never infer CI success from time or proof.
  `merge_latency_ms` measures calendar time from verified publication to the
  corresponding authoritative `merged_at`, including human waits. Keep it
  separate from the six phases. Unrelated delivery routes are inapplicable;
  missing dates are unavailable; incomplete correspondence or reversed dates
  are partial. Never substitute `completed_at` for the merge.

Use the existing offline `validate_tree_proof_record`, `validate_publication`
and `validate_merge_completion` checks where their contracts apply. The
latency endpoints are `publication.published_at` and
`merge_completion.merged_at`. Accept a different landed head only when
the retained completion proof verifies correspondence to this publication.
Malformed required custody still fails record admission. Optional missing
metrics cannot turn an invalid record into an eligible member.

**How can a consumer match public CI without a ledger?**

| Step | Input → output |
|---|---|
| Analyst selects public evidence | Keep the public repository, PR, publication head, tested revision, run and attempt in the analyst's own comparison. The local operator confirms public visibility. No discovery of public identities from private data. |
| Local owner selects the cohort | Only with schema 2, `--public-selection -` reads one UTF-8 JSON object on stdin: `{"schema_version":1,"publications":[{"pull_request":42,"head":"<full publication commit>"}]}`. Use 1–64 distinct pairs, positive integer PR numbers below 2^53 and full lowercase hex Git OIDs of the repository's object format. Maximum 16 KiB. No extra keys. |
| Helper resolves every pair offline | Bind the current repository and require exactly one completed matching draft delivery per pair after normal validation and filters. Use frozen publication or an equivalently verified ordinary Final Push PR and exact outgoing commit. An initial branch tip, equal tree, branch name, nearest date or unproven refreshed head cannot substitute. Reject duplicate, missing, ambiguous or filtered-out members together, with empty stdout and a fixed `public_selection_unavailable` diagnostic. |
| Consumer receives one aggregate | `selection` is `public_cohort` for the whole request, `retained` otherwise. Never echo pairs or return rows. A singleton gives one public slice's statistics. The consumer matches the result to its own request and checks the CI subject, attempt, proof and landing independently. For a swarm, select several disjoint publications or compare separately requested aggregates. |

**Text Equivalent.** Public facts flow inward to a local selector. Only a
bounded statistical result flows out. A singleton can be linked by design;
do not describe it as anonymous or publish it automatically. A multi-member
report describes a distribution across slices. It cannot establish total
swarm elapsed time, concurrency, causation, billing or quality equivalence.
Keep repairs and proof production with their original orchestration owner.

Exclude raw argv, paths of any kind, prompts, transcripts, reasoning,
responses, commands, environment, URLs, credentials, account or runtime
identities and error text from new telemetry, including diagnostics. Existing
private provenance stays in its original custody. No private identity hash,
public selector, span, exact timestamp, ledger access, feedback upload or
export token accompanies the report. Apply the existing output guard and
the closed schema before emitting any version-2 bytes.

## Acceptance and Build handoff

**Which checks allow the next step?** All examples below are synthetic.

| Given | When | Then |
|---|---|---|
| Registration `[0,10)`, implementation `[10,80)`, evidence `[20,40)` containing a nested read, commit `[50,60)`, operator wait `[80,110)`, proof `[110,140)`, delivery `[140,200)` with external wait `[160,180)` | A primary marks each boundary and seals verified completion | In field order the six durations are `10,40,20,10,30,40`. Autonomous time is `150` ms. With creation at 5, calendar is `195` ms. Publication at 150 and verified merge at 190 give `40` ms of merge latency. |
| The same work lacks proof enrollment | There is no proof request and the other phases are complete | Report proof as inapplicable, keep the cycle eligible and count only actual work. A missing required proof still blocks publication. |
| Two complete cycles, one unsealed and one without timing | Available implementation values are `40,100` | Coverage is `5000`; implementation p50 is `40`, p90 `100`. Verify exact version-1 compatibility and empty, singleton, zero-duration, mixed legacy, filtered and duplicate cases. |
| A validator fails with two later successes, fails again, then passes | Re-read and replay after interruption | One `validator_failed`, two `upstream_failed`, one `passed_after_failure`. Cover every enum, lost reasons, rejected saves, repeated exception loss, stricter plans, stale bindings and advisory-only failure. |
| A qualifying primary and up to 50 synthetic workers share a repository | Interleave observations across linked checkouts, reorder selection, repeat a public request or inject a bad pair | Isolate all members, report one sample per completed slice and stable bytes. Reject conflicts and cross-binding. No worker launch, fetch, merge, proof execution, rerun or extra receipt. |
| Capture is interrupted, permission is denied, clock moves, a pause overlaps work or the ledger is locked, corrupt, expired, restored or absent | Repeat reads from primary and linked checkouts | Preserve evidence, counts and pointer ownership. Prove bounded failure, no invented credit and no private bytes. Exercise the [V2 matrix](history-v2-projection.md#acceptance) independently. |

**Text Equivalent.** The examples test interval arithmetic, optional proof,
coverage, counter reconciliation, worktree isolation and safe degradation.
The synthetic population is a correctness fixture. It grants no concurrency
or performance claim.

1. Discovery validates all staged documents and their import closure, commits
   locally, checks the manifest and obtains a fresh receipt and exact
   `begin --preflight`. Wait for explicit chat approval of that `launch_digest`.
   The decision has no elapsed deadline. Changed material requires fresh
   review. Use the installed writer; uninstalled source cannot attest itself.
2. After registration one Build primary owns the overlapping helper,
   reporting, History and fixtures. Reproduce failures first. Implement both
   contracts serially in `dot_local/bin/executable_dbsctrctl`. Update only the
   relevant guidance in `dot_agents/skills/dbsctr/SKILL.md` and
   `dot_agents/skills/dbsctr-performance-audit/SKILL.md`, the helper fingerprint
   in `tests/benchmarks/fixtures/cli_workloads.json` and the tests below.
3. Writable tests under `tests/`: `test_cycle_telemetry.py`,
   `test_history_v2_projection.py`, `test_dbsctrctl.py`,
   `test_dbsctr_gate_transitions.py`, `test_native_cli_projection.py`,
   `test_draft_merge_completion.py` and `test_dbsctr_lifecycle.py`.
   Review the lifecycle README. Record actual outcome and rollback in
   `docs/specs/dbsctr_v3_lifecycle/CHANGELOG.md`. Imported normative documents
   stay under Discovery ownership. Reopen readiness for a material change.
4. Run focused then affected `pytest -p no:cacheprovider` using the frozen
   project test group. Include evidence reuse, post-delivery receipts,
   OpenCode V2 authority, projection refresh, Python performance and
   [publication and instruction checks](early-delivery-checks.md). Verify
   schema and arithmetic independently, output bounds, private sentinel
   absence, permissions, legacy reader compatibility and rollback. Compile
   changed Python across 3.12–3.15. Compare `ty` 0.0.95 on the helper and
   affected Python against the same base. No new diagnostics, dependencies,
   exclusions or suppressions. Verify the fingerprint and routing freeze.
5. The primary owns combined review and QA. Obtain qualified independent
   security review within existing permissions. Keep the [serial order](../../../initiatives/dbsctr-cycle-speed/SERIAL-DELIVERY.md)
   and one target owner. Recheck adjacent PRs #457, #506 and #510 and the
   moving-base owner before registration and integration. Hold affected
   work on a failed test, material overlap, uncertain ownership or production
   risk. Retain every checkout, approval, failure and receipt. No worker,
   monitor, timer, CI dispatch, producer enrollment or live refresh.
6. Require normal hosted partitions, aggregate, security and protection
   checks. Protected merge and exact post-merge accounting have separate
   approvals. Distribution separately qualifies installation and activation.
   For rollback stop new capture, retain a compatible reader, revert source,
   instructions and fingerprint together and verify legacy reads. Preserve
   records and outstanding work. Never rewrite evidence or replay accounting.

**Gate ledger.** Domain, Behavior, Spec, Contract, Test-driven implementation,
Refactor, Review/Integrate and Maintain/Retire: required, pending. Release,
Deploy and Operate: not applicable, not run for the source-only reasons in
the plan. No exceptions. The lifecycle maintainer owns all eight decisions.

## Visual Evidence

Boundary, interaction and state — required: timeline and phase ownership
tables. Schema and data/trust — required: evidence relationship and public
comparison tables plus the linked JSON Schema. Dependency/deployment —
required: ordered Build handoff. **Text Equivalent.** Discovery precedes
registration. A single writer then implements and tests both contracts;
protected delivery and installed qualification have separate owners and
approvals. Quantitative — not_applicable: the worked cases are test oracles;
the incomplete baseline supports no performance comparison. The lifecycle
maintainer updates the tables and adjacent Text Equivalents whenever the
corresponding command, trust, schema, measurement or delivery rule changes.
