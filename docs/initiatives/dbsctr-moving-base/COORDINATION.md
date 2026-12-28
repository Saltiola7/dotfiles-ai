# Coordinate work across an advancing target

**Lifecycle · `target-turn` merged in #542 at `36059ab4`.** Verify its
delivery before starting `managed-run`. `review-proof` stays deferred with
`review_unavailable`. Many sessions can prepare changes. Only one owner may
change a given source, and one final candidate per protected target may be
qualified for landing. No need to keep every checkout at the latest tip.

## Who may move a ref?

| Work state | Owner and permitted action on a new base |
|---|---|
| Approved, not registered | The [launch owner](LAUNCH.md) may advance only the clean reserved checkout at admission. No PR write, CI trigger or protected slot. |
| Registered, unpublished | The existing [reconciliation owner](../../specs/dbsctr_v3_lifecycle/features/reconciliation-ownership.md) retains the work. Continue isolated implementation. Reconcile at the required boundary, not on every incoming event. Never run the fresh-launch fast-forward on it. |
| Published, waiting | The existing publication owner retains the original source. Deduplicate by provider, origin, repository, full target ref, obligation and immutable revision. Record the latest observed base. No per-session branch update, speculative push or requested rerun on notification. |
| Frozen local batch member | The [local Git owner](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#frozen-batch-claim) alone orders the frozen sources on the landing ref. Retain the exact candidate across polls. No member rewrite or substitution of an equal tree. Outside movement invalidates the claim under its own rules. |
| Selected protected candidate | The [integration coordinator](../native-slice-builders/SESSION-COORDINATION.md#one-target-one-final-candidate) reserves the current generation at the front of its existing queue. Only that owner can request a qualified refresh and current decision. A forge-owned merge queue retains its native ordering; do not run a competing local refresh or merge. |
| Request sent, result unknown | The original owner retains exclusion. Inspect the native outcome, source and retained evidence. No retry, handoff or slot release based on elapsed time, a missing response or a message. |
| Verified inclusion | Record the actual result and correspondence to approved source once. Release eligible dependencies. Coalesce waiting observations; only the next selected member evaluates the new target. |

**Text Equivalent.** Only unstarted tasks can use launch recovery. Registered
work keeps one reconciliation owner. Waiting PRs observe. Frozen members
cannot move. At its turn the protected owner verifies one exact candidate and
records the result before another can act. Uncertainty retains the claim.

`target-turn` extends the existing [protected CI contract](../native-slice-builders/PROTECTED-CI.md)
where coverage is missing. Use its shared reservation and final effect check
for refresh, merge and competing freeze; include publication and repair in the
same exclusion domain before allowing overlap. Require atomic exclusion in
both orders or provably disjoint refs. Local locks cover one common Git
directory only. Without shared visibility across clones or hosts, block the
overlapping writes. No additional queue, global chat lock or per-host merger.
The turn owns `integration_coordinator/github.py`'s ordinary merge adapter:
submit `merge_method: "merge"` with ordered `[base, head]` parents and verify
provider base-race refusal at submission. Reserve at most one attributable
post-publication repair per delivery across retries. Do not depend on A2
`review-proof`, which stays deferred with `review_unavailable`. The exact Given/When/Then contracts for D1–D12 are in the [runtime adapter reconciliation
contracts](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts).
Archive bound, completion capacity and turn-record bound are owned by
[runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)
and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger);
observation window and turn reuse by
[runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting)
and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion);
repair-ref claim rules and limit by
[runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)
and [coordinator repairs](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#sourceseries-repairs-and-completion);
push-check classification and the dated repository policy statement by
[protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior).
Shared exclusion protects enrolled coordinator tasks (refresh
and merge reservations and repair-ref claims), enrolled publication through the
enrolled ledger client, and the freeze claim API. Ordinary local `final-push` of an unenrolled cycle
([definition](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization))
is exempt by the operator's decision: it keeps local-only
custody, writes no shared claim, needs no new credential and is explicitly not
protected by shared exclusion as a known threat-model gap; a claim-only
publication credential is a later GitHub pilot G2 qualification outside A3. No
local-only marker is shared exclusion.

At selection, read actual target and source. If already current, do nothing
to the branch. Otherwise require the reviewed refresh right, preserved
original source, expected head, clean projection and unchanged intent. Use
one reservation per revision and observed base. Turn principal, first-confirmation
reuse, `owner_changed` replacement, hold and renewal, native rechecks, closure,
first-CI-only `turn_ci` and the 4,128-record `invalid_population` bound follow the
[runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting)
and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion).
Verify the resulting object, parents, projection and draft/ready state. A
second advance invalidates the generation; settle outstanding effects, then
wait for a fresh turn. An authorized refresh-only turn never acquires merge
rights. Existing PRs need explicit adoption. No cancellation of running CI or
blind retry.

The `target-turn` source write set is
`dot_local/bin/executable_dbsctrctl`,
`dot_local/share/dotfiles-ai/dbsctrctl_core.py` (the #525
`183bc33c` split core), `private_dot_config/dotfiles-ai/integration_coordinator/{github.py,runtime.py,controller.py,operator.py,client.py,lifecycle.py,gitproof.py}`
(including the proof decoders for ordinary merge-commit verification and
completion accounting), `tests/test_dbsctrctl.py`,
`tests/benchmarks/fixtures/cli_workloads.json`, the coordinator/protected-delivery
tests and the linked lifecycle specs.
Treat the wrapper and split core as one shared-CLI boundary with their
benchmark/test fixtures. The separate `linux-rollout-source` change (#533)
excluded both CLI files. Its pending correspondence holds L2 independently.

### Ordinary merge and completion accounting

`target-turn` uses `merge_method: "merge"` with the exact authorized head.
The repository's current required check and producer come from observed native
protection matched to enrolled `pull_request` producers; no check name or app ID
is hard-coded and retired legacy partition contexts and the main push test
workflow are not restored.

| Given | When | Then |
|---|---|---|
| A qualified ordinary merge candidate | Merge preflight runs | Read repository merge settings and fail closed before submission when merge-commit merging is disabled, absent or inconsistent; refuse with `native_merge_queue_unsupported` only when active rulesets or branch rules endpoint expose a `merge_queue` rule (classic protection and repository settings expose no merge-queue field, so hidden requirement is caught only by post-submission queue refusal) and with `native_push_checks_unenrolled` when enrolled plan has no push producer; require the current default-branch ref head and observed PR base both equal `candidate.base`, `mergeStateStatus == "CLEAN"`, the observed required check (derived from native protection matched to enrolled `pull_request` producers, no hard-coded name/app; repository current check/app come from that observed policy) with current producer, run, job and attempt, and successful `observe_policy()`. |
| A native merge request is submitted | Response status is 401, 403, 404, 405, 409 or 422, the merge method is disabled, or a queue refusal returns after submission | Record `NativeRejection` with definite no-effect semantics; keep the rejection reason in the controller report; retain proof, release any matching pre-effect claim, and do not retry. |
| A native merge request is submitted | Response or outcome is unknown | Record `Ambiguous`; reconcile read-only and never submit a second merge request. Reconcile returns `NoEffect` only for a recorded definite no-effect refusal or authoritative proof the mutation was not applied; silence, timeout or an open unmerged PR without that proof stays ambiguous. |
| Native merge reports `merged is true` | Proof is evaluated | Require response SHA equal to native merge OID, ordered parents exactly `(candidate.base, candidate.head)`, `tree(merge_oid) == candidate.tree` against durably recorded candidate tested OID/tree/parents, default-branch ancestry/inclusion and PR introduction attribution. Verify the landed merge commit from fetched source/projection objects; optionally cross-check the tested object only when locally present; never depend on the provider test-merge ref after merge. A base move, parent/tree mismatch, extra parent or rebase-shaped commit fails closed; historical rebase-shaped decoding remains for prior records only. |
| A verified native merge completes | Post-merge accounting runs | Order: reserve/CAS → native merge → verify parents, tree, base-race and inclusion → durable `record_delivery` CAS settling reservation, releasing slot and marking `DELIVERED` → observe only configured main push checks from enrolled plan producers with event `push` through real adapter on merge commit (default-setup code-scanning results are not observed; no retired push test rerun) → record push-check result → write immutable local outcome/completion receipt on observed success → archive terminal ticket last. Coordinator completion record requires 64-hex `observation_digest` and `outcome_digest` and proof `coordinated_outcome` bound to delivery and merge commit, otherwise refused on read. |
| A delivered ticket has pending push checks or is held | A later tick or hosted scan runs | Observation window, pending reporting and terminal failed-check behavior follow [runtime completion](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting) and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion); push-check classification follows [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior); never repeat delivery recording or merge. |
| A required main push check fails or is canceled | Post-merge accounting observes it | Treat the ticket as terminal: hash the reason into `failure_digest` bound to delivery and merge, record durable failure evidence once, write no successful completion receipt, report the constant `native_push_checks_failed` once on archiving scan (not every idle tick), never select that ticket again for progression, do not retry as success or issue a second merge, never block other tickets, and reconcile through existing archive route with failure record retained. |
| The enrolled check plan has no push producer | Merge preflight or push-check observation runs | Preflight refuses before submission with `native_push_checks_unenrolled`; observation raises `Unavailable("native_push_checks_unenrolled")`; never produce a digest over no checks. |
| Target record reaches completion capacity | Recording push checks or completion runs, or next admission runs | Completion capacity follows [runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle) and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger): at capacity recording push checks or completion refuses `completion_capacity`, holds and reports that ticket, writes no receipt or archive, submits no second merge, continues every other ticket, and keeps rows never pruned and failure records durable; with no remaining target-record space the next admission refuses `record_size_limit` without a capacity hold in this slice. |
| A verified native merge is recorded and checks are pending | Managed local route resumes or gateway `reconcile` runs | Managed local route and gateway pending/blocked/lost-grant/ready-capacity states follow [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion): no second merge for `DELIVERED`, and failures never block other tickets. |
| Publication and repair claim limits | Control tip moves during release, release fails, or a retained publication effect is observed complete | Publication claim acquisition, hold/fence/release, next-invocation reuse and approval-change limit follow [runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization) and [coordinator repairs](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#sourceseries-repairs-and-completion); repair claim owner, keep/release rules and no-read-only-reconciliation limit follow the same sections; `command_batch_publish` pushes/creates draft outside shared exclusion after batch claim settled, pre-existing batch flow outside this slice. |
| A new enrollment or delivery is created | Strategy or proof is evaluated | Workflow-policy coordinator consent schema parses omitted or `rebase` strategy; every consumer fails closed (`local_coordinator_not_enrolled` / `integration_publication_strategy_not_merge`). Delivery planning emits merge, new delivery refuses rebase and single-parent rebase shape, enabled enrollment missing `policy_digest` or `enrollment_digest` refuses `integration_publication_enrollment_digest_missing`, and historical rebase decoding remains for prior records only. |
| A delivery-record append acknowledgement is lost | Recovery runs | Reconcile the same native merge read-only, record delivery once, and never issue a second merge. |
| A completion write acknowledgement is lost | Recovery runs | Retry completion only; never replay delivery recording or the merge. |

A passing PR tree and base-race proof require no redundant post-merge full-suite
rerun for the same tested tree.

## Reuse work, issue a fresh decision

**Review question: what evidence survives a change from base A to B?**

| Evidence → consumer | Rule |
|---|---|
| Discovery material → launch | Match the reviewed closure, recheck the target and issue a fresh exact launch. No PR validation at Begin. |
| Trusted execution → affected check | The qualified producer may retain the original run ID/time only with equivalent complete inputs: relevant base content, dependency/data closure, command, selection and check definition, toolchain, environment, actor, policy and freshness. Record why the result applies to B. Same file list, previous green status or unchanged PR head is insufficient. |
| Missing, changed, untrusted or incomplete input → validation owner | Rerun the affected check and dependants under the repository policy. Fall back to required full validation when impact is unknown. Preserve failures. A fresh reconciliation review, runtime observation or base-specific suite remains required where specified. |
| Current obligations → CI decision | Coalesce identical demand behind one execution owner. Bind a fresh complete decision to the exact repository, ref, actual base, source, tested commit/tree, ordered parents, plan, producer and attempt, plus the active claim or ticket generation. A late result remains on its original candidate. |
| Decision → protected owner | Verify current native checks, review, strategy, actor and protections at the effect boundary. Require native current-base enforcement, then read back inclusion. Never transfer a green verdict to a different candidate or use a local receipt as an independent required hosted status. |
| Tested tree and merge proof → completion accounting | Bind the tested commit and tree, merged commit and ordered parents `[base, head]`. Accept `tree(merge_commit) == tree(tested_pr)` with provider base-race refusal, the required checks derived from observed native protection matched to enrolled `pull_request` producers (current required check and app producer come from that observed policy) and configured main push checks; do not run a redundant post-merge full-suite rerun for that same tested tree. |

**Text Equivalent.** Reuse proven individual executions, not a previous
candidate's verdict. If all reusable inputs match, a fresh decision may need
no repeated executions for those checks. Changed or unknown inputs require
new evidence. Only the qualified provider can release a protected candidate.
Tested-tree equality plus provider base-race proof closes completion accounting
on the configured main checks. Completion order, observation window, terminal
failed-check and managed-route behavior follow
[runtime completion](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting)
and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion);
push-check classification follows
[protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior);
completion capacity, turn-record bound and archive bound follow
[runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)
and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger).

Preserve [input-bound gates](../../specs/dbsctr_v3_lifecycle/features/workflow-evidence-bindings.md)
and the [Dagger handoff](../native-slice-builders/SESSION-COORDINATION.md#local-dagger-evidence-for-dotfiles-ai).
Keep the historical frozen-batch and Dagger pins in the handoff. At
`36059ab4` the coordinator contract is blob `b0d6cbbc8a28fb3a9f68bdfea6b2be185a02f25b`
and the Dagger README is `4766e51602ff37ffdef2fbe9b3f82fe7ebc7c930`.
Use the shared exclusion and completion rules above. Dagger execution
still requires independent qualification; retain the required hosted
verifier. Recheck both contracts on movement.

## Continue one approved run

**`managed-run` (#454) depends only on verified `target-turn`.** It does not
wait for deferred `review-proof`; `swarm-view` follows it before L3 and
`linux-qualification`. It composes the verified turn, existing
[Initiative Auto](../dbsctr-auto-forge-parity/INITIATIVE-AUTO.md) and
[worker controller](../../specs/dbsctr_v3_lifecycle/features/worker-continuation.md).
Qualify sequential supervised execution and terminal-consented multi-worker
`BEGIN`, `discovery-approval` and `draft-worker-batch` modes. A native
multi-session prompt is not assumed while A2 is deferred. Preserve
missing-coordinator `exit 3` and the draft acceptance route.
Select a new version explicitly. Bind the reviewed graph, actor, native
service, capabilities, controller, worker routes, delivery policy and target.
No expiry on the **operator's decision**. Keep technical expiry, revocation,
permission, enrollment and freshness checks on every effect. Obtain current
technical proof only if authorized; old expiring grants never gain new rights.
Unqualified targets stop with a reason. A preference cannot upgrade a draft.

1. For each ready slice, verify prerequisite delivery and release conditions.
   Atomically claim its checkout, cycle, branch, imports, write paths (including
   aliases and ancestor overlaps), generated files and shared resources before
   any mutation. Revalidate the claim at each write. Reject uncovered outputs.
2. Use the existing execution store and wave admission. Respect the least of
   reviewed concurrency, demonstrated native capacity and available resources.
   If overlap is unqualified, retain the serial route where permitted. No
   parallelism by splitting a grant into competing singletons. Disjoint
   implementation and early validation need no protected slot.
3. Persist the activation and stable request ID before native effects.
   Reconcile partial allocation, parked assignment, launch, consumption,
   publication and admission across disconnect or restart. Before first native
   claim a stale preparation may be superseded with its history retained.
   After a claim, recover the exact session and state or hold. Do not create a
   replacement on silence. Bind one terminal result to each assignment.
4. Build runs the project gates and independent review. Publish only under
   the selected plan. Keep the existing shared repair ceiling (one approved
   repair by default, explicit zero honored) and permitted classes. Require
   current attributable failure and a proven in-scope correction. Reserve the
   attempt before acting; neither base drift nor observing an in-progress run
   spends it. A new generation cannot reset the budget.
5. For qualified protected delivery, stop only at verified inclusion or a
   recorded hold. Never claim completion from a PR, queued operation or
   green check alone. Explicit local and publication-only selections keep
   their own ceilings. Report which further authority would be needed.

### Which decision permits a second writer?

Default to supervised sequential execution. Keep the existing single-worker
and ordinary local paths available. For the new version, show one closed
wave, every waiting member, the exact launch mode, capacity and stop points
before accepting any overlap. Only the named wave can use that decision.
It survives reconnection; additional members or another wave require fresh
consent. Continuation preferences cannot expand it.

| Route | Exact decision and limits |
|---|---|
| `BEGIN` | Preserve `BEGIN <cycle> <digest>` for one exact registration. Bind each approved launch to its own member. A collection of registrations cannot authorize parallel dispatch. |
| `discovery-approval` | Preserve `APPROVE DISCOVERY <digest>` and a fresh launch preflight per eligible ordinary member. Reuse covers unchanged scope only. It cannot authorize protected delivery or an additional worker. |
| Managed admission for either origin | Require a separate exact wave decision before overlapping launches. Use the existing interactive `START <initiative> <digest>` boundary for enrolled Auto. Verify the applicable member authority independently; keep ordinary and managed registration distinct. If the selected route lacks a compatible grant, hold before any checkout change. |
| `draft-worker-batch` | Include the wave in the existing interactive `ACCEPT <digest>` review. `build` consumes that retained grant. Require publication-only member plans. Never pass this Initiative's `verified_merge` plan as a draft batch member. |

**Text Equivalent.** A registration decision covers its own launch. An
operator using the existing trusted local terminal must separately approve
overlap for the displayed set. Terminal input follows the existing local
operator trust model; it offers no independent proof of human identity and
cannot satisfy A2. Never automate the prompt. Reject a missing or changed
binding, cancellation, redirected input, `agent-confirmed` alone, a saved
allow or a message as authority for overlap. Keep native command permission
and project checks in force. If the local terminal or service cannot be
trusted, offer the supervised route before claiming anything.

### What does Build own?

One Lifecycle primary owns the split CLI, its benchmark fingerprint and the
`private_dot_config/dotfiles-ai/integration_coordinator/` grant and journal
paths: `initiative_authority.py`, `initiative_service.py`,
`initiative_controller.py`, `initiative_opencode.py`, `draft_worker_batch.py`
and their existing status, custody and registration interfaces. Serialize
shared files with the wave and GitHub owners. Keep registration serial in
the controller process; overlap occurs in separate native sessions. Preserve
the queued request and consumption protocol, permission owner, policy
defaults, target-turn adapter and protected slot. Use the [source
matrix](QUALIFICATION.md#controlled-acceptance-before-rollout), lifecycle
specs, tests, benchmark and publication checks. Source delivery uses a
critical-risk draft PR with verified merge. Live enrollment, credentials,
host updates and the real overlap demonstration require separate authority.

## Impact and recovery

Before every launch, publication, repair, refresh and merge, compare the
current dependency closure, context contracts, required tests, infrastructure
and side effects against the approved scope. Use repository-declared inputs,
ownership and trusted observations; an agent's assessment alone is not proof.

| Observation | Decision |
|---|---|
| Only execution progress, verified dependency inclusion or unrelated base movement | Continue in scope. Keep original approval and produce fresh candidate evidence. |
| Red prerequisite or adjacent suite, changed shared infrastructure, incompatible schema or unknown impact | Hold the affected members, transitive dependants and any shared or uncertain target before the next effect. Continue only demonstrably independent work. Do not repair another owner's context. |
| Reliable evidence restores the original approved contract | Clear the temporary hold once, recheck dependencies and resume without a new scope decision. |
| Requirements, risk, rights, behavior, release conditions or trust change materially | Reopen Discovery for that portion. Present one grouped difference and require a verified replacement decision. Do not invalidate proven independent members. |
| A push, merge or other action could deploy, change production data, provision infrastructure or alter protections | Stop **before** the triggering action unless separate live authority covers that exact effect. Unknown automation is a hold. No implicit administrator bypass, release or deployment. |
| Operator stops work or an outcome is uncertain | Block new effects immediately, retain the evidence and reconcile existing operations. Never infer cancellation of an in-flight write. |

**Text Equivalent.** Temporary failures pause the affected chain. Recovery
of the original facts can resume it. Changed intent requires a decision.
Production effects always need their own authority. The controller exposes
one generation-consistent, read-only snapshot to [Swarm](OPENCODE.md), with
state, evidence freshness, reason, owner and next action for every member.

## Visual Evidence

Boundary, interaction and state are **required: ownership, decision and impact tables**.
Data/trust is **required: decision and evidence transfer tables**. Schema is
**not_applicable: existing activation, evidence and ticket contracts own their
records; new membership is defined in [launch](LAUNCH.md)**. Dependency/
deployment is **not_applicable: see [paired qualification](QUALIFICATION.md)**.
Quantitative is **not_applicable: no throughput claim**. Lifecycle maintains
the tables and Text Equivalents here when authority, inputs or recovery change.
