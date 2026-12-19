# Coordinate CI across OpenCode sessions

**Discovery amendment · INT-024–INT-027, INT-034, INT-037 and INT-039.** Two independent sessions can each
see green CI against the same `main`. Once one change lands, the other
result no longer proves the next merge. The operator should be able to
leave both tasks running and get the next result or a decision to make,
without moving messages between windows or chasing each new base.

Use the [session handoff](WORKER-EXECUTION.md#automatic-session-handoffs)
for communication and the [integration coordinator](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md)
for ordering. One conversation is **not** the lock. The protected target
has one queue even when sessions were opened independently, belong to
different Initiatives, use separate clones, or run on different Linux hosts.
Keep separate branches, PRs, Cycle Records, approvals and repair budgets.

## What exists and what needs qualification

| Evidence | Consequence for Build |
| --- | --- |
| A native queued prompt to an existing top-level session was read back by ID and its reply retrieved on the running service. | This demonstrates a direct exchange. Automatic attribution, return delivery, disconnect recovery and both-host operation still need proof. |
| The [runtime adapters](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md) define durable FIFO admission, generation checks, source retention, guarded refresh and native outcome proof. | Reuse this ledger and its existing trigger and retry owners. A lock in a chat, one host's private journal or CI runner concurrency cannot arbitrate across clones. |
| In `integration_coordinator`, `operator.initiative_tick` advances its own obligation. `controller.admit_initiative`, `_advance` and `github.py` restrict the local Initiative route to ordinary delivery without guarded refresh. | A stale queued PR can stop at `task_refresh_not_authorized`. Prove an authorized refresh path end to end, including original source custody and current CI. Forwarding a message cannot close this gap. |
| `github.observe_pr` rejects open drafts on the merge route. `controller._advance` normally moves from passing qualification to merge. | Use an operation-specific read and finish for authorized maintenance. Keep the merge route's draft refusal. Merely allowing draft observations or setting `guarded_refresh` would be insufficient. |
| `.github/dbsctr-integration.json` is disabled in the reviewed source. The [personal GitHub pilot](../dbsctr-auto-forge-parity/README.md#personal-github-pilot) requires independent qualification. | Verify the actual repository, actor, target, control root, writer, policy, CI and native guards. Installing the relay or selecting Auto does not activate protected delivery. |

## Participation and privacy

Every authorized OpenCode session working on the same verified repository
can see the same CI queue, including sessions started without DBSCTR. Group
the view by exact target. Show current PR, generation, head/base, check
state, freshness, blocker, decision owner and next action when known.
Project the latest verified snapshot on demand and at existing safe work
boundaries. Routine progress changes this view without waking a model.

Automatically subscribe a top-level session to its own PR when the service,
operator, checkout, repository, target, branch and native PR match. No join
command is needed. Before a unique match, allow repository status but do
not assign a writer. A second session inspecting the same PR observes the
same obligation; it does not displace its owner. Plan and reviewers retain
read-only roles. Opening a session does not authorize a launch, a push, a
rerun or a merge.

Ask once in the originating conversation, or in its primary for a managed
worker. Keep the outstanding decision visible in the shared view available
to any authorized session, with a reference back to the owner. On resolution
update that one decision everywhere. A reply elsewhere is a proposal until
the existing decision owner verifies and records it. Use the
[relay limits](HANDOFF-RELAY.md#context-and-attention-budget) for delivery.

Keep session, host, path, cycle and grant identities and message bodies in
the appropriate private store. Map the coordinator's opaque obligation and
revision handles back to that local owner. A host reads the shared target's
verified state and delivers relevant changes to its own participants.
Never forward a conversation to the forge or require a remote OpenCode
endpoint to reach another host. Do not broadcast to the session list.
Wrong checkout, archived session, ambiguous ownership or changed destination
holds the notice for recovery. A fresh conversation may inspect permitted
status without taking over the original writer.

## One target, one final candidate

**Review question: when two PRs race an advancing target, who may act?**

| Given | When | Then |
| --- | --- | --- |
| Two independent owners have eligible work | They publish for the same provider, origin, repository and full target ref | Serialize publication under the existing owner. Deduplicate each obligation and immutable revision. Only durable authenticated admission assigns FIFO order. Different targets and disjoint implementation or early CI can progress independently. |
| Both PRs are green on the old base | One reaches the front | Claim the existing final slot by expected ledger tip and generation **before** refresh. Keep it through qualification and resolution of the permitted operation. Queued writers do not each synchronize, request reruns or attempt a merge. |
| The first PR lands | The target advances | Verify inclusion, record its receipt and notify affected owners. Coalesce repeated base changes. The next owner rereads the actual target and PR head at its turn. Stale green checks cannot release it. |
| The selected candidate is behind | A clean, scope-preserving refresh is authorized and its head is not frozen | Preserve original source, reserve one guarded refresh of the exact task head and verify the resulting projection and actual base. Recompute affected evidence, review requirements and native CI for the new candidate. A base-only refresh is not a failed-check repair. |
| A direct merge advances the target during refresh, CI or merge | A callback fires late, or an old green result arrives | Invalidate the old generation. Reconcile any in-flight effect first. Requalify on the newest base under current authority; ignore stale events. Require strict native current-base protection across the exact-head merge request. A last-second local read is insufficient. |
| A required check is red | The current producer and failure are verified | Route one finding to the original owner. Use the [existing repair rules](../dbsctr-auto-forge-parity/INITIATIVE-AUTO.md#reconcile-ci) and cumulative budget. Pending, missing, stale or advisory checks cannot spend it. Never retry unchanged failures in a loop. |
| A conflict, new source, lost permission or disabled enrollment prevents the next effect | Progress would require a new decision | Report the precise blocker and next action. Preserve work and evidence. Release the slot only when outstanding mutations are resolved; unrelated eligible tickets can proceed. Never change strategy, reset a checkout or transfer ownership by timeout. |
| A response or host disappears | Two controllers wake or the user says “continue” | Recover the same ticket, generation and reservation from native and durable evidence. Verify the outcome and previous writer's custody before any successor. Uncertainty retains the fence. Deliver one result to each intended recipient, with no second submission. |

**Text Equivalent.** The forge-backed queue orders admitted revisions. Its
active owner refreshes and tests one exact candidate while other work continues.
A changed base invalidates that evidence. Native protections arbitrate a race
at merge. The original owner gets verified results or a blocker; neither a
relay nor elapsed time releases a reservation. The lifecycle owner maintains
this table with the linked runtime contract when admission, refresh, checks
or merge guards change.

## Automatic base-only refresh

The operator selected **all authorized PRs**, independent of how the
session started. Show the exact permitted ref, strategy, source custody,
effects, expiry and stop conditions in the relevant plan. A new supervised
or draft plan can explicitly cover clean refresh and freshly triggered
checks without granting merge. Existing PRs require explicit source-bound
adoption. An Auto preference, ordinary draft grant, Discovery approval,
or subscription alone cannot supply that authority.

| Existing task | Maximum action under the selected authority |
| --- | --- |
| No verified owner, no enrollment or no refresh right | Report freshness and the missing capability. Do not dispatch a write or silently switch delivery mode. |
| Supervised or draft with a refresh right | Use the same target ordering for a refresh-only turn. Retain draft/ready state. Verify fresh CI, report the result and release the turn after reconciliation. Do not wait in the slot for a human merge. A later merge needs its own current review, authority and candidate. |
| Protected Auto with refresh and merge rights | Retain the final slot through the protected handoff. Recheck all authorities, including independent review and current-base enforcement, before submission. Verify actual inclusion before satisfying dependencies. |

The refresh-only turn is a **new contract to qualify**; the
[protected-ci contract](PROTECTED-CI.md) defines it, its explicit refresh
operation right and its exclusion at the reservation boundary. The current
merge-capable ticket cannot stand in for it. Bind the allowed operation
through admission, retries and the final effect check; a refresh-only
ticket must never reach a merge reservation. Bind the operation, PR identity,
reviewed draft/ready state, original source, expected head, observed base,
policy and generation to one reservation. Deduplicate repeated notices for
that same revision and base. If the base moves during a native update, first
reconcile its actual result, then make a fresh eligibility decision. Observe
the existing CI run for the new candidate before requesting any authorized
retry. A maintenance result reports freshness or failure, never inclusion.
Unknown operation versions and mixed writers cannot advance the turn.

Publication-only draft delivery ends at verified publication. Retain later
CI maintenance separately under its explicit authority and stop conditions.
Do not reopen a completed cycle or rewrite its published head in the record.
A `verified_merge` cycle still needs its own inclusion proof. A changed head
requires fresh review and supported correspondence to the original source.

Use the [existing reconciliation owner](../../specs/dbsctr_v3_lifecycle/features/reconciliation-ownership.md)
for a cycle with an unpublished candidate and the enrolled adapter for a
published head. Never issue both updates. Respect the selected merge
strategy and original evidence. A changed head, dirty checkout needing a
rewrite, ambiguous projection, conflict, changed intent or expired grant
stops the affected mutation. Revisit Discovery for a material change.

## Shared landing interlock

**Can automatic refresh change a member of a frozen batch? No.**
[Delivery Lifecycle](../dbsctr-delivery-lifecycle/INTEGRATION-COORDINATOR.md)
owns #452 in place. Its `shared-landing-offline` slice uses local batch
custody. The sole authority for membership, source eligibility, evidence,
invalidation and recovery is **Frozen batch claim**, INT-117–INT-125:

- Discovery commit `96a80e2e000e2fcd65894c0cddd682618520e841`
- `docs/specs/dbsctr_v3_lifecycle/features/integration-coordinator.md`
  at Git blob `36e1f2a083f36e82d4386d2262ffe0f1bd473128`

Re-pinned on 12-18 for the [protected-ci contract](PROTECTED-CI.md): since the
previous pin `ff0e9579` (12-12) the reviewed source gained "Candidate
retention across polls", the selection witness and version-2 checkpoint
records (+101/−12), and leaves the consumer cases below as written.

Read that object, not an older copy in a parallel checkout. This is a
local Discovery reference. It proves neither merged inclusion nor a
running interlock. The following rules apply to the **consumer**:

| Situation | Coordinator and relay response |
| --- | --- |
| A lands while ordinary PR B is green at the old base | Read the native tip. If B needs a new head for current-base ancestry, refresh only an authorized, unfrozen ref. Requalify the new object and review. Never cancel existing CI. |
| B is claimed, its owner is uncertain or an outside advance invalidates the claim | Hold the conflicting write. Only the local owner can settle custody. After release, reread actual head, base and authority before selection. |
| An already published draft was refreshed | Do not transfer the old completed delivery to the new head. Keep the original receipt and report lost eligibility to its owner. |
| A local batch reports success | Display it as a local fact. Only separately eligible source may enter the protected FIFO. No hosted frozen batch or local no-ff proof of protected rebase delivery. |

**Text Equivalent.** The existing coordinator orders individual protected
PRs. Swarm reports the verified state of each owner and cannot release a
claim or authorize a write. Lifecycle maintains these consumer cases with
the pinned contract when either authority changes.

### Who excludes competing writers?

The existing integration owner checks exclusion at the shared refresh
reservation (`runtime.reserve_native`) and revalidates before the native
call. Apply it to every eligible caller, including hosted refresh, not
only the new maintenance turn. The publication and repair owners likewise
guard pushes to the same ref. In the other direction, freeze must exclude
already reserved effects. A read followed by two independent writes is
insufficient. Require one atomic winner or provably disjoint ref domains.
Across clones or hosts, a local marker cannot supply that guarantee. Keep
the fixture isolated and the overlapping combination disabled until all
mutators share enforceable exclusion. No new registry belongs in Swarm.

Race freeze against refresh, follow-up publication and repair in both
orders, including a second clone, a stale generation and an uncertain
outcome. Require one owner at most, no mutation on missing visibility,
and no successor until that owner settles. Recheck head, base and authority
after release. Local tests cannot establish cross-host or provider proof.

### Promotion checkpoint

The design dependency is resolved by the pin above. After `session-relay`,
verify that exact path and blob against the landing owner's reviewed source
and the actual integration base. If unavailable or materially changed, hold
promotion and reconcile the reference before a fresh receipt. Reuse any
delivered guard. Demonstrate mutual exclusion or disjoint refs before
enabling overlapping operations. A peer verdict is design feedback, never
gate evidence. Before `protected-ci` Build and again before its merge, recheck
the pinned blob above and the
[Dagger plan pin](#local-dagger-evidence-for-dotfiles-ai) against the owner's
latest approved source; if either changed, hold and reconcile before a fresh
receipt.

The local fixture, worker recovery and relay can be designed independently.
Serialize shared edits to `executable_dbsctrctl`, its benchmark fingerprint,
`tests/test_dbsctrctl.py`, lifecycle README/CHANGELOG and coordinator
contracts. Revalidate affected grants and installed helpers after changes.
Live local batches still require a real local CI producer. Individual PRs
on demonstrably disjoint refs need no local batch engine; their own live
provider proof remains mandatory. The GitHub pilot and Forgejo guard own
those proofs separately. CI reuse (#453) and worker overlap (#454) remain
independent.

## Local Dagger evidence for dotfiles-ai

**Which result may a session report as current?** The Dagger cutover plan
for this repository is `docs/initiatives/dagger-ci-cutover/README.md`
at `57ce89d164dec6bf11de1653f66cd19982e149b5`, blob
`b0f19a74b6173a80a1dba3be57bb7a864bf68bd4` (INT-004–006, INT-010–013, INT-017,
INT-024); re-pinned on 12-18 from `d51c12b9` for the
[protected-ci contract](PROTECTED-CI.md) and rechecked again before its Build
and before its merge. Reconcile that reference with the owner's latest
approved contract before consuming statuses. The plan describes a future
producer. Existing required checks and native protections govern until
parity, producer qualification, explicit cutover and rollback rehearsal.
Neither the offline landing fixture nor ordinary relay waits on cutover.

| Owner | Interface to the other sessions |
| --- | --- |
| Local Git (#452) | Supplies the exact local candidate from the [pinned claim](#shared-landing-interlock). The checkpoint digest resolves the repository, batch ID and full landing ref. Generation and position identify the member. Only this owner may advance that ref. |
| Dagger / Continuous Validation | Owns check definitions, affected selection, execution, telemetry, receipts and status publication. Its `dagger-ci-status-consumption` slice owns the producer-specific adapter with Lifecycle. Serialize edits to shared coordinator code, tests and contracts with `protected-ci`. |
| Integration coordinator | Consumes the qualified decision for an individual protected candidate. Owns the FIFO, reservations, native checks, review, refresh and merge across hosts. A CI publisher has no merge authority. |
| Swarm | Shows the verified decision, scope, age and blocker. Routes one result to the responsible sessions. No CI scheduler, receipt store, status writer or fallback merger. |

**Text Equivalent.** The Git owner selects an object, Dagger tests it,
Lifecycle verifies the applicable evidence, and Swarm reports the result.
The owners update this interface together if the check plan, evidence
binding, executor placement or protected target changes.

Test these cases at the consumer boundary with controlled inputs:

1. **Same head, new base.** Verify repository, ref, actual predecessor or
   target base, head, tested commit and its tree, ordered parents, current
   check plan and definitions, trusted executor/platform and tool/image
   pins, producer, run/job/attempt and success. Match the local claim
   identity above or the protected ticket and generation, as applicable.
   An old green status cannot qualify the next object. Only the #453 owner
   may reuse proven unchanged inputs under its qualified rules. Require a
   fresh complete decision for the current candidate, including current-base
   nightly evidence when that policy applies. Unreadable evidence is unknown.
2. **Two sessions, one check.** A commit, PR poll and repeated request for
   the same candidate and obligation converge on one execution owner.
   Observe an existing run; never preempt it. A late result stays attached
   to its original candidate. Reconcile uncertainty before retrying.
3. **Executor loss, relocation or fallback.** A different runner does not
   acquire integration rights. Retain the same ledger, generation, pending
   operations and one authorized writer. Prove prior custody settled before
   takeover. If ownership is uncertain, hold the effect and report the
   blocker. A reference run cannot silently replace a required producer.

## Acceptance on Omarchy and RHEL

Test two separately started PR owners and a managed worker targeting one
branch, plus an unrelated target. Race admission and callbacks from distinct
clones. Advance the base before selection, during CI and across submission.
Prove one active final candidate per target, fresh producer-bound checks
and review for the actual tested object and parents, and one verified
inclusion per delivered revision. Exercise stale heads, failed checks,
conflicts, disabled enrollment, lost acknowledgements and an offline owner.
Check that the unaffected target proceeds and that only the responsible
sessions receive updates. Demonstrate a clean advance without any operator
message forwarding, manual refresh or CI retry. With a refresh-only draft,
prove that one new head receives fresh checks and keeps draft status,
with zero merge reservations even after restart. Repeat with revoked and
absent refresh permission and verify zero writes.

Controlled tests establish source behavior. For operation use the
[paired rollout](WORKER-EXECUTION.md#rollout-and-acceptance) and authorized
real work. Retain private evidence of ordering, invalidation, actions,
receipts and any operator intervention. A local exchange, simulated race
or installation alone cannot establish cross-host coordination.

## Visual Evidence

| Concern | Decision |
| --- | --- |
| Boundary | required: owner and capability table, participation rules |
| Interaction | required: competing PRs and notification sequence in the transition table |
| State | required: admission, selection, invalidation and uncertain outcome transitions |
| Data/trust | required: private-to-shared handle mapping and native proof in the participation and transition rules |
| Schema | required: refresh-only versus merge effects and the pinned landing evidence contract; physical records stay with their existing owners |
| Dependency/deployment | required: linked delivery ownership table and paired acceptance sequence |
| Quantitative | not_applicable: no throughput or CI savings estimate |
