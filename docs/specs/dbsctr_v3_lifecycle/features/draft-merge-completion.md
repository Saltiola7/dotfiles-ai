# Complete a published source cycle at verified merge

The interface below is implemented in source. It records neither installed
qualification nor activation. Owner: lifecycle maintainer. Critical risk;
Python and Security; [Engineering Profile](../PROFILE.md).
A cycle uses this contract only when its approved applicability plan binds it
at registration. Every other GitHub `draft_pr` cycle keeps completion at
publication. For a bound cycle, publication releases the checkout. Successful
completion means the cycle's work is proven to have landed. This applies both
to ordinary draft publication and to explicitly enrolled coordinated PRs.

## Which facts are known?

| Fact | Authority and binding | What it does not establish |
|---|---|---|
| Published | Final Push independently confirms the same-repository PR, feature ref and exact published tip. Freeze the cycle ID, original source and Gate Commits, evidence/exception and effective Initiative bindings, repository/account, PR number/URL, target and publication time. | Merge, completion or current CI |
| PR merged | Authenticated GitHub reports this closed, merged PR, its full head and merge IDs and native merge time. Verify the repository and both refs, the actual Git merge object, and its inclusion in the independently fetched protected target. | Which published changes survived, a gate pass or cleanup eligibility |
| Delivered | Existing qualified Git/GitHub proof accounts for the selected cycle's work at that merge; its effective required gates have valid dispositions. Use the applicable exact-tree, supported base refresh, verified rebase or reconciled-segment proof with its own guards. | Delivery of a different cycle on the same PR or a fresh check of CI, deployment or operation |

`--expected-head` selects the PR head at merge; the frozen **published** head
may differ. Keep both. A PR closed without merging, a wrong pin, absent
target inclusion or an unavailable provider cannot produce a merged fact.
Conversely, a verified merged fact is recordable even when source correspondence
is unavailable. Report the missing proof and the next verification action.

## State, custody and recovery

| From | Event | Durable result |
|---|---|---|
| Active/finalizing | Publish the verified draft or ready PR | Save its immutable publication snapshot and `awaiting_merge`; no `completed_at`. Only then release that cycle's matching active pointer. |
| Awaiting merge | Review requires changes | Keep the snapshot frozen. A linked, separately admitted follow-up owns corrections. A new active cycle may occupy the original checkout. |
| Awaiting merge | PR merge observed, but delivery or required evidence is unverified | Append the approved observation. Show `PR merged` and `delivery unverified` with reason; the cycle is still pending verification. |
| Awaiting merge (including a prior merged observation) | The exact merge, qualified delivery proof and required gate dispositions verify | Bind completion to the snapshot and proof; set `completed_at` once. Keep `published_at`, native `merged_at` and verification time distinct. |
| Legacy Final Push already completed | Observe its matching PR by cycle ID | Append separately from the historical record. Keep the original record bytes, open/draft publication snapshot, `completed_at`, evidence and any pointer unchanged. |
| Any state | Identical retry, stale pins, changed input, or interrupted write | Replay the exact stored outcome once, or refuse with the changed binding. Never republish, recreate a pointer, remove a foreign pointer or assign another cycle credit. |

Bind the prospective lifecycle contract/version at registration. The plan's
`completion` object is exactly `{"schema_version": 1, "contract": "verified_merge"}`
and is covered by the approved plan digest. It is valid only for GitHub
`draft_pr` delivery, is refused for every other intent and provider, and
`update-plan` cannot change it. An older active
cycle still uses its original delivery contract. Older writers must refuse new
state they cannot preserve. Preserve schemas 3/4/5 and existing external and
post-delivery receipt versions; Forgejo/local-only and branch delivery keep
their meanings. There is no bulk migration or reinterpretation of old completions.

Use existing private receipt custody. The new observation must distinguish the
native PR fact, cycle delivery disposition and source proof (nullable with
reason). Bind its cycle/publication digest, expected predecessor, repository,
target, PR/head/merge pins, ordered owned source and stable evidence identities.
Use a versioned entry; do not stamp a v1 verified receipt on an unverified
landing. Retain each deferred condition under its original meaning. Historical
records bind their original bytes; new records bind the immutable snapshot
rather than their changing current state. Preserve approved append semantics:
recheck pins, identity, digest and predecessor under the existing writer/evidence
and target locks. An exact retry after interruption between append and state
save finishes only that transition. A later observation appends; it cannot
rewrite an earlier one.

The snapshot freezes section digests, not copies. Every reader of a published
record recomputes them, so a changed commit, gate, evidence item, review or
Initiative binding makes the record unreadable instead of silently newer.
Publication also retains the published source under the private evidence ref;
deleting the feature branch cannot remove the inputs of a later proof.

An observation is one schema 2 `merge_observation` entry in the cycle's existing
private receipt sequence.

| Field | Content |
|---|---|
| `binding` | The publication digest and recorded source, or the exact bytes of a historical completed record |
| `native` | The merged pull request, its head, merge and first parent, and the independently fetched target that contains it |
| `delivery` | `verified` with proof `unchanged_head`, `base_refresh`, `base_refresh_chain`, `follow_up_extension` or `base_refresh_segments`; otherwise `unverified` with a reason, or `unavailable` when the retained source is gone |
| `gates`, `conditions` | Frozen evidence identities and the deferred review conditions, under their original meaning |
| `completion` | `ready`, `pending` with a reason, or `already_completed` with its route |

`follow_up_extension` holds only when every commit between the published tip
and the merged head is the recorded source of a linked follow-up cycle on the
same pull request. A closed-unmerged pull request, wrong pins, repository or
target, an unavailable provider, and a merge absent from the fetched target are
refused and leave no entry.

## Consecutive clean base updates

Given an original schema-5 GitHub publication bound to `verified_merge`,
when the target advances repeatedly before an ordinary merge, the operator
can preview `base_refresh_chain` through the existing `complete-external
--cycle-id` command. A **refresh** is a merge into the feature branch. The
**landing** is the separate merge into the protected target. Git supplies
the ordered history and trees; authenticated GitHub supplies the PR, pins
and protected target. No refresh is a Gate Commit or permission to update a PR.

| Verified history, oldest first | Required evidence |
|---|---|
| Published tip `P` | The retained first-parent sequence starts immediately after the cycle base and exactly matches the frozen source through `P`. |
| Refresh `R1` through `Rn` | Walk back from the pinned PR head to `P` through **2–32** first parents. Each commit has exactly two parents: the preceding head (`P` for `R1`) and a new protected base. Never accept a suffix of a longer walk. |
| Protected bases `B1` through `Bn` | Each advances along the pre-landing target's first-parent history. No base already belongs to the preceding head or contains `P`. A side branch reachable through a protected merge's second parent does not qualify. |
| Content | In disposable storage, recompute every clean merge in order with Git's own recursive base selection. Each tree must match. The direct clean merge of `P` and `Bn` must also yield the final tree. |
| Landing | Exact ordered parents `[Bn, Rn]` and the tree of `Rn`. Verify native identity, inclusion on the independently fetched protected line and fresh target readback. Later target commits are allowed. |

Given an extra edit (even one later reverted), conflict resolution, missing
link, wrong order, an unsupported landing (other parents, three or more
parents, or a tree other than the final refresh's) or a 33rd refresh, a
matching final tree cannot earn this proof. A proven merged fact alone leaves completion pending and is reported,
never raised as an error. Missing native evidence or changed pins prevent the
append. Keep the existing zero/one-update and linked follow-up proofs,
historical Final Push and v1 receipts, coordinator outcomes and active-cycle
routes separate.

Given a verified chain, `binding.recorded_commits` stays frozen.
`delivery.recorded_commits` appends exactly the distinct refresh IDs in
order, ending at the native head. Each ID binds its parents and tree.
External completion must match that observation, its digest, the original
publication digest and disposed gates. After an interrupted append, retry
the same digest and pins to finish once with the original observation time.
Every external completion of a frozen publication requires exactly one
stored ready v2 observation. Select it independently of the claimed route
and proof. A pending observation or v1 receipt cannot substitute for it.
The completion must equal its projection and carry only the commits its
proof allows. For a linked follow-up, count from the full published
source list. The verified list must end at the native head. Compare GitHub
repository names case-insensitively and retain the exact frozen
PR URL in the observation.

A coordinator outcome cannot replace a ready observation. Offline readback
requires the cycle's linked outcome to match its digest, frozen publication,
projected head, landed base, merge and merge time. Missing custody blocks
readback even when no external observation remains.

For unchanged heads, one refresh, chains, linked follow-ups and segment
lines, the observation and recording times sit outside
the approved digest, so the observation must fall between the publication
and its own recording; otherwise status and completion refuse. An append
stages its receipt outside the custody directory and publishes it with one
atomic no-replace rename, so an interrupted writer leaves no linked
temporary name, never replaces an existing receipt, and the exact retry
repeats the directory syncs. The legacy `--post-delivery` retry answers only
with version 1 receipts; its status reader shares the time check and
identifies a publication by its frozen digest. Keep earlier observations and
any other cycle's active pointer. Offline status reads stored evidence; protected
dependency release still requires its own verified ledger decision.

Before first live use, qualify the merged writer and all required readers.
Older writers reject the new completion proofs. On rollback, stop new writes
and retain a compatible reader, original objects, records and receipts. Never
relabel a chain or a segment line as one refresh to accommodate an older reader.

## Refresh and follow-up segments

A target update and a linked follow-up can both precede the landing: the
provider refreshes the feature branch, a follow-up cycle then records its
corrections on that refreshed head, and the provider may refresh again. No
earlier proof covers such a line. Given an original schema-5 publication bound
to `verified_merge`, `base_refresh_segments` proves it from the first-parent
line between the published tip `P` and the pinned PR head. The operator
previews it through the same `complete-external --cycle-id` command, and it is
selected only after the chain and linked follow-up proofs fail.

Every commit on that line belongs to exactly one segment, in order:

| Segment | Required evidence |
|---|---|
| Refresh | One or more merges, each with the preceding head as first parent and a new protected base as second parent. Each tree equals the merge Git recomputes in disposable storage, and each base advances along the pre-landing target's first-parent history beyond the previous one and lies on the protected line that the landing's first parent ends. No base already belongs to the preceding head or contains `P`. Each run of consecutive refreshes also equals the direct merge Git recomputes for the head it began at and its last base, so a change the target duplicated and then reverted cannot vanish. |
| Follow-up | One or more linked follow-up cycles on the same pull request, each published on it and bound to the preceding head, whose recorded commits equal that stretch of the line exactly, as for `follow_up_extension`. |

Segments alternate: a refresh run absorbs consecutive refreshes, and a
follow-up chain continues while the next cycle is bound to the preceding tip.
Within this proof, a head that a linked follow-up claims is never read as a
refresh, and a claimed head without exactly one qualifying follow-up proves
nothing. The walk stops at the pinned head; a later record cannot speak for
it. The chain and linked follow-up proofs are selected first and are
unchanged, so the claimed-head rule governs this proof alone. The linked
follow-up proof itself holds only when its walk ends exactly at the pinned
head within 1,024 commits; a walk cut by that budget is no extension, and an
unretained linked commit leaves it pending. A follow-up record is taken whole
or not at all: a last record that would cross the bound ends the walk without
the proof.

The line starts at `P` and ends exactly at the pinned head, with at least one
segment of each kind: refreshes alone are the chain proof and follow-ups
alone the extension. At most 32 refresh merges and 1,024 follow-up commits
are admitted, and offline readers count follow-up commits, not the records
that own them. The landing has exact ordered parents `[base, head]`, sits on
the independently fetched protected line and carries the head's tree. A
landing with another tree, or whose first parent the head does not contain,
is reported pending like any other unproven line.

Given an unrecorded edit, a hand-resolved merge outside a recorded follow-up,
a foreign or ambiguous claim, a missing link, a base that does not advance or
lies outside the protected line, a run that differs from its direct merge, an
out-of-bound run or an unsupported landing, a matching final tree cannot earn
this proof. The cycle stays pending and is reported, never raised as an error.
A change the target duplicates and reverts across two refresh runs separated
by a follow-up is not detected by these direct merges: each run is checked
against the head it began at.

A verified line appends its commits to `delivery.recorded_commits` after the
frozen source and records `delivery.segments`: each segment's kind and commits
with their parents and trees, each refresh's imported bases, and for each
follow-up its cycle ID, publication digest and commits. Offline readers
validate that shape without Git objects or provider access: alternating kinds,
each commit continuing the previous one from `P`, each base equal to its
refresh's second parent, followers accounting for their segment's commits, and
the whole line equal to the appended commits. Every append checks a verified
observation's commit count against its proof, on the historical route as well,
where no completion rechecks it. Completion binds the observation
digest, so a well-formed but altered segment list cannot complete a record.

## Operator and coordinator interfaces

- `final-push` reports the selected PR, published head and pending merge. Once
  frozen, ordinary gate, amendment and publication writers cannot change it.
  An identical retry after an interrupted release frees only that cycle's own
  pointer and publishes nothing. Resolve an uncertain publish by reading the
  exact remote ref and PR first.
- `complete-external --cycle-id ID --pr-number N --expected-head HEAD
  --expected-merge MERGE --preview` selects the exact publication without an
  active pointer, from any checkout of the repository. An append uses the same
  pins, `--expected-receipt-digest` and existing exact approval. Do not rerun
  work or infer the selected record from the current branch. A historical
  completed Final Push record is observed the same way and never changes.
  Explicit retries of existing `external_completion`
  receipts and the existing active-cycle route keep their original contracts.
- `status --cycle-id ID --json` reads the stored publication, observations,
  latest delivery disposition and dates **offline**, even with a different
  active cycle. Plain `status` retains its active-checkout meaning.
  Preserve [post-delivery v1](post-delivery-receipts.md) and its explicit
  `--post-delivery` read/append interface. Route compatible requests to the
  same custody owner; never create competing histories. Preview changes no
  record, receipts, pointers, refs, index or working files.
- The [integration coordinator](integration-runtime-adapters.md) accepts the
  frozen source before completion, using its existing enrollment, grant,
  source retention, native outcome verifier and private obligation. Its existing
  verified outcome can complete the exact cycle under that grant. Preserve
  old completed-record digest checks for old tickets; a new ticket binds the
  frozen snapshot. A ticket alone cannot prove delivery. Ordinary publication
  neither creates a ticket nor authorizes a merge. Both paths converge on one
  idempotent completion for the same proof.

## Build acceptance

Use disposable Git histories and the existing synthetic GitHub boundary:

1. Register a native Initiative, amend it, pass its actual fixture gates, publish
   through the CLI, and acquire the freed slot with a second cycle. From another
   checkout preview, record, inspect offline and retry the first merge by ID.
   Assert identical receipt/time on retry and byte-identical second pointer.
2. Cover an unchanged tip, an accepted base refresh, and a different substantive
   head on the same PR. In the last case persist the native fact only unless a
   qualified proof accounts for this cycle. A later successful proof completes
   exactly once. Closed-unmerged, wrong pins/repository/target, pending gates,
   unavailable native evidence and a deleted feature ref have distinct outcomes.
3. Repeat with a historical Final Push record, old external receipts, and an
   enrolled coordinator submit, verified outcome and duplicate callback. Exercise
   contention, binding drift, interrupted publication/append/completion and a
   replaced or absent pointer. Verify original evidence/approvals, source
   retention, checkout and existing retirement guards survive every path.
4. Exercise two and 32 updates, overflow, a side base, reordered and edited
   intermediates, a divergent direct projection, a landing with another tree
   or more parents, a relabelled route, a deleted observation, an edited
   observation time, an interrupted append or directory sync, a rival
   destination, stale native reads, digest substitution and interrupted
   replay. Check both sides of the v1 boundary.
5. Exercise a refresh, a linked follow-up and another refresh, and a linked
   follow-up followed by a refresh. Refuse an unrecorded edit on either side
   of a refresh, a hand-resolved or side-base refresh, and a 33rd refresh
   merge. Record, read back offline and refuse an edited stored segment list.

Start with `tests/test_draft_merge_completion.py`, which carries the acceptance
below, then `tests/test_dbsctr_external_completion.py`,
`tests/test_post_delivery_receipts.py`, `tests/test_completion_reconciliation.py`
and `tests/test_integration_lifecycle.py`. Include existing registration,
follow-up, status/inventory, preservation and negative local-only consumers
where they interpret cycle state. See the [source handoff](../../../initiatives/dbsctr-workflow-convergence/BUILD-HANDOFF.md#publication-and-evidence).

## Visual Evidence

- **Boundary and data/trust — required:** “Which facts are known?” identifies
  the lifecycle writer, GitHub, Git and their separate authorities.
- **Interaction, state and schema — required:** the transition and history
  tables show one frozen publication, ordered refreshes, successive observations
  and at most one successful completion.
- **Dependency/deployment — required:** the source handoff orders the slices;
  Build tests both coordinator and ordinary routes before separate activation.
- **Quantitative — not applicable:** the link limit is a protocol bound,
  not a measured comparison.

**Text Equivalent:** Publication freezes source and frees its slot. Native reads
may establish a merge before they establish delivery. The cycle completes only
on qualified delivery and disposed gates. For repeated updates, every step
and the direct projection must agree. When refreshes and linked follow-ups
alternate, every later commit is proven to be one or the other. A legacy
completion never changes.
Owner: lifecycle maintainer; update both tables when an authority, transition,
receipt binding or outcome changes.
