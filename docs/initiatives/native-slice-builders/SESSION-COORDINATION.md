# Coordinate CI across OpenCode sessions

**Discovery · INT-024–027, INT-034, INT-037, INT-039, INT-066–078 and INT-080–081.** Two independent sessions can each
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
| [Protected CI](PROTECTED-CI.md) delivered source for guarded refresh, refresh-only turns and exact-candidate decisions in #504. | Prove the installed path with original source custody and current CI. A refresh-only turn must preserve draft state and have zero merge reservations, including after recovery. |
| The [#509 resolver](../../specs/opencode_control_plane/features/review-proof.md) ships without a qualified decision issuer; A2 is deferred with `review_unavailable`. | Hold the new reviewed-launch route and do not block A4 on A2. Preserve the existing explicit procedure. No handoff, form or saved permission proves operator provenance. |
| `.github/dbsctr-integration.json` is disabled in the reviewed source. The [personal GitHub pilot](../dbsctr-auto-forge-parity/README.md#personal-github-pilot) requires independent qualification. | Verify the actual repository, actor, target, control root, writer, policy, CI and native guards. Installing the relay or selecting Auto does not activate protected delivery. |

## Direct and managed messages

**INT-066 · Which exchange was verified?** On one running Linux service,
four individually selected existing sessions each consumed one queued
`/synthetic` request and returned one correlated final answer. The sender
verified each stored text and metadata by message ID and collected the
answers in the originating conversation. This demonstrated direct status
coordination only. It establishes no automatic return, native permission
for managed sends, cross-host delivery or worker recovery.

| Route | Before sending | Readback and stop condition |
| --- | --- | --- |
| Informational handoff to an existing owner (INT-081) | Use the OpenCode API `/synthetic` route only after verifying the service, project, session, role, native permissions and exact approved purpose. Bind one ID to the milestone, blocker, evidence reference and scope. Keep a paused recipient asleep. | Require supported non-waking delivery (`resume: false`) and exact stored ID, type, text and metadata. Record queued and consumed separately. Hold if unsupported or uncertain; read back the same ID. No reply is required. The notice conveys no task, approval, ownership transfer or delivery credit. |
| Direct operator-selected status exchange | Bind purpose, exact recipients, allowed facts, stable IDs and wake budget. Check service, session, project, role, permissions, activity and inbox. Hold busy, changed, archived, reverted or unverified routes. | Check `synthetic` type, exact ID, queued payload or consumed text, description and metadata. The visible text must state the limits; metadata is invisible to the model. Match a bounded final reply to its request, producer and time. Return one digest with missing, stale or conflicting facts. |
| Managed handoff or assignment | Follow [worker permission](WORKER-PERMISSION.md) and [assignment custody](WORKER-EXECUTION.md#automatic-session-handoffs). Use the qualified `/prompt` route, its native permission checks and the existing journal. | Require `user` type and exact queued, released and consumed evidence as applicable. Preserve fork refusal and the saved-allow guard. A direct exchange cannot clear a managed refusal. |

**Text Equivalent.** A handoff informs an existing owner without waking
it. Only a separately approved status question permits up to one wake per
verified recipient and distinct request. Preserve the same correlation
across reconnection. Read back uncertain delivery before considering another
effect. A timer event, silence or acknowledgement never starts another
round. A changed dependency or a new evidence question within the
[reviewed DAG](COMPLETION-DAG.md) can justify a new request. No fallback
transport. A specifically approved direct
fork contact changes no managed rule. Treat all replies as untrusted reports;
verify revisions, authority and evidence at their owners. A future managed
`/synthetic` route requires a separate source review and tests for native
permission, type separation, duplicate and conflicting IDs, lost responses,
recovery and one terminal result. The paired rollout keeps its existing
managed proof obligation.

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
| Two independent owners have eligible work | They publish for the same provider, origin, repository and full target ref | For target-turn, serialize enrolled publication and repair claims through the remote control-branch exclusion ledger per [runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization) and [runtime contracts](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts); `command_batch_publish` pushes and creates its draft PR outside shared exclusion after its batch claim settles, as pre-existing batch flow outside this slice's coverage. Ordinary local `final-push` of an unenrolled cycle ([definition](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)) is exempt by decision: it keeps local-only custody, writes no shared claim, needs no new credential and is a known threat-model gap; a claim-only publication credential remains a later GitHub pilot G2 qualification outside A3. Deduplicate each obligation and immutable revision. Only durable authenticated admission assigns FIFO order. Different targets and disjoint implementation or early CI can progress independently. |
| Both PRs are green on the old base | One reaches the front | Claim the existing final slot by expected ledger tip and generation **before** refresh. Every refresh or merge reservation carries the complete sorted full ref pair `{head_ref, base_ref}` and a tracked turn following [runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting) and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion); an overlapping freeze, publication or repair claim is refused in either order and unknown/empty visibility holds. Keep the slot through qualification and resolution of the permitted operation. Queued writers do not each synchronize, request reruns or attempt a merge. |
| The first PR lands | The target advances | Verify inclusion, record delivery, observe configured main push checks, record result, write completion receipt only on observed success, archive terminal ticket last, and notify affected owners; completion order, observation window, push-check classification, terminal failed-check behavior, coordinator digests/proof and managed-route states follow [runtime completion](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting), [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion) and [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior); completion capacity, turn-record bound and archive bound follow [runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle) and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger). Coalesce repeated base changes. The next owner rereads actual target and PR head at its turn. Stale green checks cannot release it. |
| The selected candidate is behind | A clean, scope-preserving refresh is authorized and its head is not frozen | Preserve original source, reserve one guarded refresh of the exact task head and verify the resulting projection and actual base. Recompute affected evidence, review requirements and native CI for the new candidate. A base-only refresh is not a failed-check repair. |
| A direct merge advances the target during refresh, CI or merge | A callback fires late, or an old green result arrives | Invalidate the old generation. Reconcile any in-flight effect first. Requalify on the newest base under current authority; ignore stale events. Require strict native current-base protection across the exact-head merge request. A last-second local read is insufficient. |
| A required check is red | The current producer and failure are verified | For target-turn, claim the repair ref in the remote exclusion ledger through an admitted transition kind before the repair reservation or effect, then route one finding to the original owner using the [existing repair rules](../dbsctr-auto-forge-parity/INITIATIVE-AUTO.md#reconcile-ci) and shared single-repair ceiling keyed to the delivery obligation across retries and clones, derived from the reviewed grant `repair_limit`. Explicit zero is refused for every repair reservation; pending, missing, stale, advisory checks and clean refresh/evidence readback cannot spend it; local per-fingerprint `ci-repair` consults the bound ceiling for an enrolled obligation and is not cross-clone authority. Never retry unchanged failures in a loop. |
| A conflict, new source, lost permission or disabled enrollment prevents the next effect | Progress would require a new decision | Report the precise blocker and next action. Preserve work and evidence. Release the slot only when outstanding mutations are resolved; unrelated eligible tickets can proceed. Never change strategy, reset a checkout or transfer ownership by timeout. |
| A response or host disappears | Two controllers wake or the user says “continue” | Recover the same ticket, generation and reservation from native and durable evidence. Verify the outcome and previous writer's custody before any successor. Uncertainty retains the fence. Deliver one result to each intended recipient, with no second submission. |

**Text Equivalent.** The forge-backed queue orders admitted revisions. Its
active owner refreshes and tests one exact candidate while other work continues.
A changed base invalidates that evidence. Native protections arbitrate a race
at merge. The original owner gets verified results or a blocker; neither a
relay nor elapsed time releases a reservation. The normative D1–D12 target-turn
contracts are in the [runtime adapter
reconciliation](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts).
The lifecycle owner maintains this table with the linked runtime contract when
admission, refresh, checks or merge guards change.

## Delivery choices and approval

**INT-067 · New work after qualification.** Default ordinary GitHub delivery
to **verified protected merge**. Open one ready PR per individual change
or cohesive local wave. Verify the repository's actual default ref unless
the operator chose an allowed alternative. Stop at the selected target.
Honor explicit local-only, ready-PR-only or draft limits. An explicit
draft stops at verified publication. Preserve existing grants, draft-only
batches and the Linux rollout's draft acceptance. No automatic conversion
or enrollment.

Discovery names the ordered members, dependency kinds, write sets, shared
resources and common rollback decision. Use one clone, exclusive Worktrunk
checkouts and one integration checkout per unpublished wave. Git owns frozen
claims and ordered composition. A validated local source can satisfy a
declared code-only edge. Only an independently verified `DELIVERED` entry
releases a delivery edge. Require a complete combined validation decision
on the exact final candidate before publishing a wave. Hold ambiguous source
custody or failed validation locally; preserve every branch and checkout.

**INT-072 · When can an ordinary PR advance?** Remove the blanket manual
PR review step. DBSCTR must neither ask the operator to review code nor
require a second session's verdict on each head. Keep the cycle's
Review/Integrate gate, native launch decision proof, risk-specific controls
and independent deployment qualification. Design of any future Swarm review
workflow is deferred.

| Given | When | Required result |
| --- | --- | --- |
| A ready PR with current checks and no native approval requirement | All gates, authorities and protections verify | The protected owner can merge the exact authorized head without a reviewer prompt, reviewer wake or synthetic approval. Verify native inclusion and post-merge checks. |
| An unmet native review requirement, changes requested, unknown review policy or a confirmed blocking defect | CI is green | Hold the affected candidate. Report the specific missing proof or return the defect to its owner. Never infer approval from silence. |
| A repair or clean refresh changes the head | The candidate returns to the queue | Recompute eligibility, source correspondence, required reviews and CI. Obtain fresh merge authority for that head without requesting a separate manual sign-off. |
| Publication is safe and authorized but protected merge lacks authority or qualification | The PR is published | Leave it ready and report the blocker. Keep merge-dependent work waiting. If publication itself is unsafe or unauthorized, hold locally. |

**Text Equivalent.** Lifecycle checks the actual candidate and repository
rules. Optional reviews never delay delivery. A confirmed defect blocks
landing until corrected. For a new qualified grant, the [single package
review](COMPLETION-DAG.md) may explicitly cover each operation within its
limits. Independently verify authority for every registration, receipt
write, push, publication, PR update and merge. A changed head requires
fresh exact merge authority even when its diff is unchanged. When the
existing route requires a separate decision, collect it before the effect.
Never enlarge a historical grant by changing preferences.

Delivery Lifecycle owns the selection and PR text. `deliver_draft_pr`
distinguishes protected merge from publication only; `wave-publication` carries
the selected outcome through creation and recovery. Test the generated body,
draft flag, status and stop point for each mode with controlled transports.
Preserve existing PRs. The GitHub adapter enforces native review requirements
and refuses ambiguous policy or a stale candidate.

**INT-070 · Protected delivery.** Tracked turn principal, first-confirmation
reuse without ledger append, `owner_changed` replacement, 90-minute hold with one
renewal, reservation and native rechecks, closure, first-CI-only `turn_ci`, and
the 4,128-record `invalid_population` bound follow
[runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting),
[coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion)
and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger).

The GitHub adapter submits one ordinary merge commit
(`merge_method: "merge"`) by the designated non-administrative actor, pinned to
the authorized head with ordered parents `[base, head]`. Qualify that strategy
and verify provider refusal of a concurrent base move at submission. Never
substitute rebase, squash or bypass; new enrollment and delivery are merge-only,
absent/rebase strategy is refused and historical rebase decoding remains for
prior records only (D6). Enabled enrollment missing `policy_digest` or
`enrollment_digest` refuses `integration_publication_enrollment_digest_missing`;
non-merge strategy refuses `integration_publication_strategy_not_merge`.
Preflight reads repository merge settings and fails closed when merge-commit
merging is disabled; required checks derive from observed native protection
matched to enrolled `pull_request` producers with no hard-coded name or app ID
and the repository's current required check and app producer come from that
observed policy; refuses `native_merge_queue_unsupported` only when active rulesets or
the branch rules endpoint expose a `merge_queue` rule (classic protection and
settings expose no merge-queue field, so a hidden requirement is caught only by
definite post-submission queue refusal); refuses `native_push_checks_unenrolled`
when enrolled plan has no push producer, and observation raises
`Unavailable("native_push_checks_unenrolled")` without a zero-check digest. HTTP
405, disabled-method and post-submission queue refusals are definite no-effect,
the controller report keeps the rejection reason, and reconcile has a `NoEffect`
path only for definite proof (D5). Before merge the controller durably records
candidate tested OID/tree/parents; post-merge proof uses landed merge commit and
source/projection objects, optionally cross-checks locally present tested object
and never depends on provider test-merge ref after merge (D4).

After delivery recording, completion follows
[runtime completion](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting),
[coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion)
and [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior):
order is delivery recording → observation of configured main push checks →
push-check result → completion receipt on observed success → archive terminal
ticket last; observation window, terminal failed-check behavior, coordinator
digests/proof (`observation_digest`, `outcome_digest`, `coordinated_outcome`) and
managed-route pending/blocked/lost-grant/ready-capacity states follow those
contracts; completion capacity, turn-record bound and archive bound follow
[runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)
and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger).
A tracked turn is enforced at refresh/merge reservations, supports deterministic
ledger replay and requires fresh confirmation and turn on base movement (D9). No
redundant post-merge full-suite rerun (D3).

Publication claims are acquired before the first effect, held until release or
settlement, not re-read from the ledger per effect, and cover push, creation and
ready-transition effects on `final-push`, managed `ready()` and gateway `submit`
routes; immediately before each effect the publication re-checks its applicable
initiative authority fence (managed or draft-batch: retained activation,
delivered writer release, current grant operation and worker lineage; ordinary
non-managed has no managed fence) and required tree proof; managed ready rechecks
current grant before marking effect issued. Claim/release retries are bounded
after control-tip movement, a failed release is surfaced, and a retained
publication whose effect is observed complete releases through the production
settle route. Publication claim reuse and approval-change limit follow
[runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)
and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion).
Repair claim owner, keep/release rules and no-read-only-reconciliation limit
follow [runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)
and [coordinator repairs](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#sourceseries-repairs-and-completion).
`command_batch_publish` pushes and creates its draft PR outside shared exclusion
after its batch claim settles, as pre-existing batch flow outside this slice. Local `ci-repair` refuses the PR whose outbox packet is
unreadable and refuses every repair when an unreadable packet's PR cannot be
determined (`integration_enrolled_obligation_unavailable`). A2 `review-proof`
stays deferred with `review_unavailable`; existing exact approval routes remain.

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
| Supervised or draft with a refresh right | Use the same target ordering for a refresh-only turn. Retain draft/ready state. Verify fresh CI, report the result and release the turn after reconciliation. A later merge needs its own eligible candidate and authority. |
| Protected Auto with refresh and merge rights | Retain the final slot through the protected handoff. Recheck all authorities, including applicable native reviews and current-base enforcement, before submission. Verify actual inclusion before satisfying dependencies. |

The refresh-only turn still needs **installed qualification**; the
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
requires fresh eligibility checks and supported correspondence to the original source.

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

Preserve that historical Discovery reference. On `36059ab4` (#542) the
same file is blob `b0d6cbbc8a28fb3a9f68bdfea6b2be185a02f25b`. Use its
ordinary merge, shared exclusion and verified completion contracts. The
freeze API still requires a qualified caller. Recheck the owner on movement.
The following rules apply to the **consumer**:

| Situation | Coordinator and relay response |
| --- | --- |
| A lands while ordinary PR B is green at the old base | Read the native tip. If B needs a new head for current-base ancestry, refresh only an authorized, unfrozen ref. Requalify the new object under INT-072. Never cancel existing CI. |
| B is claimed, its owner is uncertain or an outside advance invalidates the claim | Hold the conflicting write. Only the local owner can settle custody. After release, reread actual head, base and authority before selection. |
| An already published draft was refreshed | Do not transfer the old completed delivery to the new head. Keep the original receipt and report lost eligibility to its owner. |
| A local batch reports success | Display it as a local fact. Only separately eligible source may enter the protected FIFO. No hosted frozen batch or local no-ff proof of protected ordinary-merge delivery. |

**Text Equivalent.** The existing coordinator orders individual protected
PRs. Swarm reports the verified state of each owner and cannot release a
claim or authorize a write. Lifecycle maintains these consumer cases with
the pinned contract when either authority changes.

### Who excludes competing writers?

The remote control-branch exclusion ledger (`Target.exclusions`) persisted
over the existing expected-head compare-and-swap append path is the sole
cross-clone and cross-host authority for the target-turn contracts. Each claim
binds one owner digest, exact repository and sorted unique full
`refs/heads/...` refs. Owner identity binds enrollment and policy plus the
grant/authorization authority digest for authority-bound claims, while repair
claims bind the stable repair principal; a release requires the same owner
identity, and competing clones of one operator sharing credentials and
authority digest remain indistinguishable to the ledger and contend only
through the expected-head CAS (D7). Claim and release run under current
enrollment, policy, native-guard, expected-head and before-image validation;
same owner and refs is idempotent, a changed owner/ref set conflicts, only the
matching owner with the same owner identity may release, and releasing an
absent claim is idempotent. A definite pre-effect refusal releases only that
matching claim; an uncertain, ambiguous or unsettled effect retains it until
reconciled; unavailable or credential-loss outcomes fail closed without
fabricating or releasing a claim. No elapsed time releases a claim. Local
markers remain intra-clone only. No new queue, global lock or server-side
registry is added, and none belongs in Swarm.

Every turn refresh or merge reservation carries the complete sorted unique
full ref pair `{head_ref, base_ref}`; turn principal, reuse, `owner_changed`,
hold/renewal, native rechecks, closure, `turn_ci` and turn-record bound follow
[runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting)
and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion).
An empty, omitted or unknown ref set is unknown visibility and holds. Task
reservations and turn state are rechecked at the native call and final fence;
publication claims are acquired before the first effect and held until release
or settlement, not re-read from the ledger per effect, while before each effect
the publication re-checks its applicable initiative authority fence (managed or
draft-batch: retained activation, delivered writer release, current grant
operation and worker lineage; ordinary non-managed has no managed fence) and any
required tree proof; publication claim scope and managed-ready grant recheck
follow [runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization).
A claim and a reservation overlap in either order is refused, including while
either side is uncertain; only provably disjoint full refs may proceed in both
orders. The shared freeze claim API (this tree contains no production freeze
caller; separate slice) requires every frozen member full ref plus landing full
ref before exposing local markers or a checkpoint and releases only after the
closed generation and all effects settle. Target-turn enrolled publication claims
the feature ref through the real client and credentials before push, creation or
ready transition on `final-push`, managed `ready()` and gateway `submit`; repair
claims the repair ref through admitted transition kinds before its reservation
or effect (D1–D2). Repair claim owner, keep/release rules and
no-read-only-reconciliation limit follow
[runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)
and [coordinator repairs](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#sourceseries-repairs-and-completion).
`command_batch_publish` pushes and creates its draft PR outside shared exclusion
after its batch claim settles, as pre-existing batch flow outside this slice's
claim coverage. An uncertain effect retains its claim; a
definite pre-effect refusal releases it (D8).

Across two clones, all four duplicate freeze/turn claim orderings and both
orders of freeze against refresh, publication and repair must produce one
expected-head CAS winner or provably disjoint refs; duplicate/overlapping
claims are refused and the loser exposes no local marker, checkpoint or native
effect. Missing visibility holds, no successor starts until the owner settles,
and head, base and authority are rechecked after release. Local tests cannot
establish cross-host or provider proof.

The shared ledger also carries the single repair reservation keyed to the
delivery obligation and immutable authorization across retries, revisions,
clones, hosts and restarts, with the obligation ceiling derived from the
reviewed grant `repair_limit` (D10). Explicit zero is refused for every repair
reservation; clean refresh, evidence readback and observing an in-progress run
spend none; a competing owner or second repair over the ceiling is refused.
Local `ci-repair` consults the bound ceiling for an enrolled obligation and its
per-fingerprint ledger is not cross-clone authority and cannot reset or replace
that ceiling. `ci-repair` fails for the PR whose outbox packet is unreadable and,
when an unreadable packet's PR cannot be determined, refuses every repair
(`integration_enrolled_obligation_unavailable`).

The exact D1–D12 Given/When/Then contracts are normative in the [runtime adapter
reconciliation](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts).
Enrolled production `final-push`, managed `ready()` and gateway `submit`
publication claims and repair claims, claim hold/fence/release and managed-ready
grant recheck follow that contract and [runtime
serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization);
repair claim rules and no-read-only-reconciliation limit follow [coordinator
repairs](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#sourceseries-repairs-and-completion).
The guard allowlists admit the exact transition kinds; the real adapter observes
push checks and writes completion; local completion does not require the
test-merge object; HTTP 405 and disabled method map to definite no-effect with
rejection reason in controller report. Completion order, observation window,
terminal failed-check behavior, coordinator digests/proof and managed-route
states follow
[runtime completion](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting),
[coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion)
and [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior).
Completion capacity, turn-record bound and archive bound follow
[runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)
and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger).
Repair ceiling is grant-derived with unreadable-outbox refusal. Ordinary local
`final-push` of an unenrolled cycle
([definition](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization))
is exempt by decision: it keeps local-only custody, needs
no new credential and is a known threat-model gap, and a claim-only publication
credential remains a later GitHub pilot G2 qualification outside A3.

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
Serialize shared edits to `executable_dbsctrctl`,
`dot_local/share/dotfiles-ai/dbsctrctl_core.py` (#525 `183bc33c`),
its benchmark fingerprint, `tests/test_dbsctrctl.py`, lifecycle
README/CHANGELOG and coordinator contracts. Revalidate affected grants and
installed helpers after changes.
Live local batches still require a real local CI producer. Individual PRs
on demonstrably disjoint refs need no local batch engine; their own live
provider proof remains mandatory. The GitHub pilot and Forgejo guard own
those proofs separately. CI reuse (#453) and worker overlap (#454) remain
independent.

## Local Dagger evidence for dotfiles-ai

**Which result may a session report as current?** The original Dagger cutover plan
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

**INT-068 · Owner reconciliation required.** At #509 the frozen-batch
blob still matches the pin above. The merged Dagger plan still has the
original blob, while Parity Discovery `e22e758b` has README blob
`53ea046ceb567a116bf5a244a881b26ba1f130f3`. Its cutover would make the
hosted checks advisory. Reconcile Dagger INT-003, INT-011–014, INT-017
and INT-024 with the following decision before publication or consumption.
Keep the historical pins and recheck the authoritative versions at promotion.

On `36059ab4` the Dagger README is blob
`4766e51602ff37ffdef2fbe9b3f82fe7ebc7c930`. It preserves the required
Actions verifier and cold hosted rollback. #536 and #539 landed publisher
and consumer source. Neither merge enables a cutover or proves the proposed
[V3 → V4 first-launch pilot](COMPLETION-DAG.md#how-does-one-review-work).

1. Keep the repository's current required protected check from GitHub Actions
   required with the existing GitHub Actions producer. PR #524 (`1ffc0a81`)
   retired the four legacy partition contexts and `push: [main]` test workflow;
   do not restore them or run a redundant post-merge full suite. Keep current execution
   through parity, independent qualification, rollback rehearsal and explicit
   cutover approval.
2. After cutover, the registered Dagger executor produces immutable evidence.
   Each trusted Actions job independently verifies the exact obligations
   for its context and issues its own current result. Separate execution
   identity from native check identity. Candidate code cannot control the
   verifier or receive publication credentials. Run uncovered work on a
   qualified executor or block. Roll back to hosted execution under the
   same required names and producer.
3. Qualify whole-wave and selective per-check reuse together from first use.
   Recompute the complete decision for every candidate. Bind executions to
   the inputs below, including dependency and coverage evidence. Require
   authenticated immutable results and positive equivalence for every
   reused obligation. Exercise an unrelated base advance, one changed
   dependency and a missing or superseded attempt against a cold run.
   Execute changed or unproven work and its affected dependants. Cache hits,
   Git notes and stale green results confer no credit.
4. Retain independent security, audit, current-base full-suite, hosted AMD64
   and fallback obligations. Reuse is refused with
   `ci_decision_reuse_unqualified` until a versioned producer and consumer
   contract and negative tests qualify it. A failed
   or incomplete verification cannot become a successful skip.

**INT-069 · Capacity before expensive work.** The validation owner measures
allocated bytes in the executor's own storage namespace. Require a complete
successful walk, an accounting boundary that includes retained outputs and
scratch, and a conservative peak-growth estimate. Reject partial output,
apparent-size estimates and unknown peaks. Keep the local Dagger GC target
at 16 GiB and initially admit one expensive execution. With current managed
usage `U`, predicted additional peak `P` and free space `F` in GiB, require
`U + P <= 25` and `F - P >= 8`. Recheck at admission. Keep the bootstrap
reapply reserve `F >= (25 - U) + 8` with `U <= 25`. Extra disk space does
not raise the budget. Avoid scheduling identical shards again when `full`
already invokes the aggregate. Preserve existing replicas and evidence.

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

## Handoff to the other owners

**INT-071 · Which results unblock other work?** The original conversation
reconciles the selection against each owner's contracts and evidence.
These are dependencies across initiatives; the
Linux rollout does not acquire their code, deployment or credential scope.

| Owner | Required sequence and proof |
| --- | --- |
| [Moving base](../dbsctr-moving-base/README.md) | `ordinary-launch` delivered (#511) → `target-turn` delivered (#542) → `managed-run` (#454). A2 remains deferred (`review_unavailable`). Require supervised sequential operation, terminal consent for one exact wave, disjoint claims, recovery and missing-coordinator exit 3. A5 `swarm-view` follows A4 before L3. Resolve #533 delivery correspondence before L2. |
| Delivery Lifecycle (#452) | S1 owns W1–W7 and C1–C3. W1 is active as `LOCAL-WAVE-SOURCE-001-R1`. Verify source delivery, then serialize PR defaults → composition → evidence admission → publication under the owning manifest's INT-166. Require qualified wave rollout and G3 for protected landing. Reconcile INT-067 and INT-072 with the individual and wave delivery contracts before adoption. |
| Continuous Validation (#453) | S3 owns V1–V5. #524 (`1ffc0a81`) supersedes the legacy matrix and satisfies V1 for V5. Leave `SCHEDULED-MATRIX-001` and its checkout untouched. Verify the source chain: V2 parity (#534 at `c089cb2d`, S3 `d7b06718`) → V3 publication (#536) → V4 status consumption (#539). Require operational proof and rollback before V5. Keep existing enforcement during the pilot. |
| Consumer repositories | Keep platform, access, coverage and CI policy local. Independently qualify immutable per-test branch evidence and safe dispatch with isolated export and trusted bootstrap. Both precede workflow integration. Require a real execution and independent readback; a development plan or matching tree alone is insufficient. |
| [GitHub qualification](../dbsctr-auto-forge-parity/README.md#personal-github-pilot) and [tracker](../engineering-ticket-reconciliation/README.md) | S2 owns G1–G3 and T5–T8. G1 `GITHUB-QUALIFICATION-SOURCE-002` is completed; preserve completed `GITHUB-QUALIFICATION-SOURCE-001`. Correct #506's benchmark fingerprint and reject blocked, deferred or rejected waiting prerequisites under separate authority. Prove inert paired installation, credential separation, enrollment, a genuine dependent pair, restart recovery, ordinary merge and rollback. Tracker INT-019 must consume verified delivery before Wave 5; Waves 6–8 follow in order. Keep Wave 9 deferred. |

**Text Equivalent.** Source admission unlocks a new worker pin. CI reuse and
wave publication have their own qualification paths. The tracker waits for
installed delivery proof. Serialize the lifecycle CLI, benchmark, shared
fixtures, coordinator interfaces, imported documents and distribution
product edits. Reconcile each owner’s actual base before writing. No lane
can promote another owner's proposal or receipt.

**INT-073 · Source and delivery evidence.** `ordinary-launch` (#511) landed
at `9c0c08c4` from `18642b2d`. Preserve the [launch owner's](../dbsctr-moving-base/LAUNCH.md)
original source and the two regression obligations in successor validation:

1. Run an eligible member through preparation, execution preflight and
   registration while an unrelated member waits. Keep the selected
   member's own dependencies, deferred documents and conflicting claims
   enforced throughout.
2. Interrupt journal initialization before and after anchoring. Prove safe
   recovery for ordinary, draft and Auto claims. Refuse ambiguous custody.
   Inject SQLite failures before and after checkout movement and registration.
   After a possible effect return `uncertain` and reconcile without replay.

Both #511 and #513 passed their post-merge runs. Preserve the source,
original failures, private process findings and receipts. Do not merge
again or append replacement receipts. Independently verified source may
satisfy a source prerequisite. The [completion DAG](COMPLETION-DAG.md)
requires tracked turn principal, reuse, `owner_changed`, first-CI-only `turn_ci`,
closure and the 4,128-record `invalid_population` bound per
[runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting)
and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion).
It also requires separate protection-read and merge credentials, independent
accounting authority, completion order, observation window, push-check
classification, coordinator digests/proof and managed-route states per
[runtime completion](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting),
[coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion)
and [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior);
completion capacity, turn-record bound and archive bound follow
[runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)
and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger).
Required checks derive from observed protection matched to enrolled
`pull_request` producers; zero push producer, merge-queue, merge-only and
malformed-enrollment refusal rules follow
[runtime contracts](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts)
and [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior).
Test refusal of each missing guard before granting automatic delivery credit.

## Acceptance on Omarchy and RHEL

Test two separately started PR owners and a managed worker targeting one
branch, plus an unrelated target. Race admission and callbacks from distinct
clones. Advance the base before selection, during CI and across submission.
Prove one active final candidate per target, fresh producer-bound checks
and applicable native reviews for the tested object and parents. Prove one
verified inclusion per delivered revision. Race duplicate freeze/turn claims
and freeze against refresh, publication and repair across two clones through
the remote exclusion ledger; exercise owner-identity binding (authority digest
for authority-bound claims, stable repair principal for repair claims) and
same-owner release, definite pre-effect release, uncertain
retention, non-owner refusal and no elapsed-time release. Prove exact local
fence/transition-kind admission for the admitted action kinds, guard refusal
of unknown/mismatched kinds, target-turn enrolled publication (`final-push`) and
repair entry points through the enrolled ledger client with the production
freeze caller still absent, the ordinary unenrolled `final-push` exemption
([definition](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization))
keeping local-only custody with no shared claim or new credential and recorded
as a known gap, and exercise the shared single-repair ceiling derived
from the grant repair limit, explicit zero refusal, clean refresh/readback
non-spend and local `ci-repair` consultation without cross-clone authority.
Verify tracked turn, completion, push-check, claim-release and ledger-limit
rules through
[runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting),
[runtime completion](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting),
[coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion),
[runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization),
[runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)
and [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior).
Exercise merge-settings preflight, `native_merge_queue_unsupported` from active
rulesets or branch `merge_queue`, `native_push_checks_unenrolled` with no
zero-check digest, HTTP 405/disabled-method no-effect with rejection reason,
reconcile `NoEffect`, malformed-enrollment refusals, durable candidate-facts
proof and completion order. Completion capacity, turn-record bound and archive
bound, claim reuse and approval-change, repair claim rules and no-read-only
limit, and `ci-repair` unreadable-outbox refusal with merge-only new
enrollment/delivery and historical rebase decoding are covered by those linked
contracts. Exercise
stale heads, failed checks, conflicts, disabled enrollment, lost
acknowledgements and an offline owner. Check that the unaffected target
proceeds and that only the responsible sessions receive updates. Demonstrate a
clean advance without any operator message forwarding, manual refresh or CI
retry. With a refresh-only draft, prove that one new head receives fresh
checks and keeps draft status, with zero merge reservations even after
restart. Repeat with revoked and absent refresh permission and verify zero
writes. Qualify sequential supervised execution and terminal-consented
multi-worker `BEGIN`, `discovery-approval` and `draft-worker-batch` with
disjoint claims, recovery and missing-coordinator `exit 3`. Keep A2 deferred
and require no A2 issuer for A4. For L1–L4 run on Omarchy only and verify
fresh RHEL IAP SSH access before L5–L8. Source qualification
requires production `GitHub`/production-construction-site tests with exact
guard reasons and zero-effect assertions (D11), and identical base/HEAD `ty`
comparison over changed source/test files with zero new diagnostics and no
suppression (D12).

Controlled tests establish source behavior. For operation use the
[paired rollout](WORKER-EXECUTION.md#rollout-and-acceptance) and authorized
real work. Retain private evidence of ordering, invalidation, actions,
receipts and any operator intervention. A local exchange, simulated race
or installation alone cannot establish cross-host coordination.

## Delegation handoff and owner map

| Owner | Checkpoints | Current state and boundary |
| --- | --- | --- |
| Coordinator | A2–A5, L1–L8 | A2 deferred `review_unavailable`; A3 verified at `36059ab4`; A4 depends only on A3; A5 before L3/L8. #533 merged at `476e47e1`, with `head_changed_beyond_base_refresh` still pending before L2. L1–L4 Omarchy; require fresh RHEL IAP and drift checks for L5–L8. |
| S1 | W1–W7, C1–C3 | Owns wave/lifecycle and consumer dispatch; W1 active `LOCAL-WAVE-SOURCE-001-R1`; share `executable_dbsctrctl` and `dbsctrctl_core.py` only under sequential writer. |
| S2 | G1–G3, T5–T8 | Owns GitHub qualification and trackers. G1 `GITHUB-QUALIFICATION-SOURCE-002` completed at publication only; preserve completed G1-001. Hold G3, W7 and T5–T8 for the [revised pilot](COMPLETION-DAG.md#how-does-one-review-work) and its evidence. |
| S3 | V1–V5 | The existing Dagger CI session owns Continuous Validation through cutover. Keep its private recipient binding outside the repository. No replacement worker or repeat status inquiry. |

**Text Equivalent — S3 handoff.** Preserve #524 and the merged #534,
#536 and #539 sources. Reuse the verified 16 hosted artifacts within
their proven scope. S3 retains P1–P5: establish matched hosted AMD64 and
Dagger execution, cold versus affected selection, aggregate and full
coverage, executor handoff, resource and capacity accounting, telemetry,
RHEL, systemd and audit evidence. Verify reuse, fallback and rollback
before V5. Keep the x86 nightly advisory under Dagger INT-007 and retain
the current required check. Return verified milestones and shared-interface
blockers. S2 retains GitHub recovery qualification; V3 and V4 cannot
supply a fresh first launch.

1. Tasks carry outcome, target, prerequisite evidence, writable paths, shared
   resources, validation authority, intended output and owner. The next
   Lifecycle writer owns [A4 admission and recovery](../dbsctr-moving-base/COORDINATION.md#what-does-build-own).
   The merged
   `linux-rollout-source` (#533 at `476e47e1`; Distribution/OpenCode writer on
   `executable_swarm-home`, `executable_dotfiles-ai-update`,
   `private_dot_config/opencode/commands/swarm.md`, relay project-binding
   modules, helper/updater tests, `docs/RHEL_INSTALL.md`, `docs/UPDATES.md`
   and distribution/OpenCode specs) had no shared source path with
   `target-turn` and excluded `executable_dbsctrctl`,
   `dot_local/share/dotfiles-ai/dbsctrctl_core.py` and coordinator
   merge/accounting files.
2. Preserve one writer per shared path, generated output, fixture or
   resource. After A4 prefer G1 over W1 for the shared CLI and benchmark
   when both qualify. W1 can proceed if G1 is blocked. Keep A5 first on
   disjoint Swarm work. Preserve serial target turns.
3. For this selection keep all Discovery in the original Astra Max
   conversation. Follow the [implementation handoff](COMPLETION-DAG.md#delegation-handoff)
   for exact model variants, limits and independent review. Keep S1–S3 in
   their existing sessions. Do not infer live availability from this table.
4. Verify each Build session's checkout, write set, exclusions and test
   selection. A denied permission returns findings to the primary; never
   retry through another tool. Keep lifecycle commands and Gate Commits
   with the responsible primary.
5. Return changed revision/tree, tested inputs, command, environment,
   result, known omissions and evidence reference; reuse receipts only when
   policy proves them current. Local success cannot replace required CI.
6. Report delivered over reviewed count, each state/reason/next action; count
   V1 only through #524 (`1ffc0a81`). Keep G1 publication-only completion
   separate from verified inclusion. Route CI feedback through the
   owning writer under the single-repair ceiling.

## Visual Evidence

| Concern | Decision |
| --- | --- |
| Boundary | required: owner and capability table, delegation handoff and owner map |
| Interaction | required: direct and managed message table, competing PRs, tracked turn and notification sequence |
| State | required: admission, selection, freeze/turn/publication/repair exclusion, single repair reservation, invalidation and uncertain outcome transitions |
| Data/trust | required: private-to-shared handle mapping, remote exclusion ledger ownership and native proof in the participation and transition rules |
| Schema | required: refresh-only versus merge effects and the pinned landing evidence contract; physical records stay with their existing owners |
| Dependency/deployment | required: owner handoff and delegation tables plus paired Omarchy-first/RHEL-gated acceptance sequence |
| Quantitative | not_applicable: no throughput or CI savings estimate |
