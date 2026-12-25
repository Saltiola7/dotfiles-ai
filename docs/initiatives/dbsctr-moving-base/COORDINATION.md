# Coordinate work across an advancing target

**Ready contract · `dbsctr_v3_lifecycle` · `target-turn`; captured larger
run for `managed-run`.** `target-turn` is ready after delivered
`ordinary-launch`; `review-proof` is deferred with `review_unavailable` and is
not a prerequisite. Many sessions can prepare changes. Only one owner may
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
`review-proof`, which stays deferred with `review_unavailable`. The exact
Given/When/Then contracts for D1–D12 and their truthful current-source gaps are
in the [runtime adapter reconciliation
contracts](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts):
enrolled publication/repair ledger entry points and guard admission, owner
authority binding, claim release, tracked-turn reservation enforcement, the
real adapter's push-check observer and completion revisit, durable tested-tree
proof, 405/disabled merge-settings refusal, merge-only enrollment, grant-derived
repair ceiling, production-adapter tests and zero new `ty` diagnostics are
required there and are not all present in the current source. Shared exclusion
protects enrolled coordinator tasks (refresh and merge reservations and
repair-ref claims), enrolled publication through the enrolled ledger client, and
the freeze claim API. Ordinary local `final-push` of an unenrolled cycle is
exempt by the operator's decision: it keeps local-only custody, writes no shared
claim, needs no new credential and is explicitly not protected by shared
exclusion as a known threat-model gap; a claim-only publication credential is a
later GitHub pilot G2 qualification outside A3. No local-only marker is shared
exclusion.

At selection, read actual target and source. If already current, do nothing
to the branch. Otherwise require the reviewed refresh right, preserved
original source, expected head, clean projection and unchanged intent. Use
one reservation per revision and observed base. Verify the resulting object,
parents, projection and draft/ready state. A second advance invalidates the
generation; settle outstanding effects, then wait for a fresh turn. An
authorized refresh-only turn never acquires merge rights. Existing PRs need
explicit adoption. No cancellation of running CI or blind retry.

The `target-turn` source write set is
`dot_local/bin/executable_dbsctrctl`,
`dot_local/share/dotfiles-ai/dbsctrctl_core.py` (the #525
`183bc33c` split core), `private_dot_config/dotfiles-ai/integration_coordinator/{github.py,runtime.py,controller.py,operator.py,client.py,lifecycle.py,gitproof.py}`
(including the proof decoders for ordinary merge-commit verification and
completion accounting), `tests/test_dbsctrctl.py`,
`tests/benchmarks/fixtures/cli_workloads.json`, the coordinator/protected-delivery
tests and the linked lifecycle specs.
Treat the wrapper and split core as one shared-CLI boundary with their
benchmark/test fixtures. The ready `linux-rollout-source` slice excludes all
of those paths, including `executable_dbsctrctl` and `dbsctrctl_core.py`, so
both slices can begin in independent checkouts; after A3, `managed-run`
follows only this slice.

### Ordinary merge and completion accounting

`target-turn` uses `merge_method: "merge"` with the exact authorized head.
After #524 (`1ffc0a81`) the protected target keeps the single required
`test (3.14)` check from GitHub Actions app `15368`; the retired partition
contexts and `push: [main]` test workflow are not restored.

| Given | When | Then |
|---|---|---|
| A qualified ordinary merge candidate | Merge preflight runs | Read repository merge settings and fail closed before submission when merge-commit merging is disabled, absent or inconsistent; require the current default-branch ref head and observed PR base both equal `candidate.base`, `mergeStateStatus == "CLEAN"`, required `test (3.14)` app `15368` with current producer, run, job and attempt, and successful `observe_policy()`. Detect native merge queue or unsupported merge policy and fail closed before submission. |
| A native merge request is submitted | Response status is 401, 403, 404, 405, 409 or 422, or the merge method is disabled | Record `NativeRejection` with definite no-effect semantics; retain the proof, release any matching pre-effect claim, and do not retry. |
| A native merge request is submitted | Response or outcome is unknown | Record `Ambiguous`; reconcile read-only and never submit a second merge request. Reconcile returns `NoEffect` only for a recorded definite no-effect refusal or authoritative proof the mutation was not applied; silence, timeout or an open unmerged PR without that proof stays ambiguous. |
| Native merge reports `merged is true` | Proof is evaluated | Require response SHA equal to native merge OID, ordered parents exactly `(candidate.base, candidate.head)`, `tree(merge_oid) == candidate.tree` against durably recorded candidate tested OID/tree/parents, default-branch ancestry/inclusion and PR introduction attribution. Verify the landed merge commit from fetched source/projection objects; optionally cross-check the tested object only when locally present; never depend on the provider test-merge ref after merge. A base move, parent/tree mismatch, extra parent or rebase-shaped commit fails closed; historical rebase-shaped decoding remains for prior records only. |
| A verified native merge completes | Post-merge accounting runs | Order: reserve/CAS → native merge → verify parents, tree, base-race and inclusion → durable `record_delivery` CAS settling the reservation, releasing the slot and marking `DELIVERED` → archive terminal ticket → real adapter observes configured main push checks on the merge commit (Semgrep, CodeQL and dependency checks; no retired `push: main` test rerun) → immutable local outcome/completion receipt. Coordinator completion validation requires the observed push-check digest bound to delivery and merge commit. |
| A delivered ticket has pending push checks | A later tick runs | Revisit completion accounting instead of returning early at the terminal state; re-observe read-only and write the receipt once all required push checks succeed; never repeat delivery recording or merge. |
| A required main push check fails or is canceled | Post-merge accounting observes it | Record durable failure evidence bound to delivery/merge with no successful completion receipt, report failure and do not retry as success; original-task or operator reconciliation is required. |
| A new enrollment or delivery is created | Strategy or proof is evaluated | Merge-only: absent/rebase strategy refused, delivery planning emits merge, new delivery refuses rebase and single-parent rebase shape; historical rebase decoding remains for prior records only. |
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
| Tested tree and merge proof → completion accounting | Bind the tested commit and tree, merged commit and ordered parents `[base, head]`. Accept `tree(merge_commit) == tree(tested_pr)` with provider base-race refusal, the single required `test (3.14)` app `15368` result and configured main push checks; do not run a redundant post-merge full-suite rerun for that same tested tree. |

**Text Equivalent.** Reuse proven individual executions, not a previous
candidate's verdict. If all reusable inputs match, a fresh decision may need
no repeated executions for those checks. Changed or unknown inputs require
new evidence. Only the qualified provider can release a protected candidate.
Tested-tree equality plus provider base-race proof closes completion accounting
on the configured main checks.

Preserve [input-bound gates](../../specs/dbsctr_v3_lifecycle/features/workflow-evidence-bindings.md)
and the [Dagger handoff](../native-slice-builders/SESSION-COORDINATION.md#local-dagger-evidence-for-dotfiles-ai).
At the reviewed baseline the pinned frozen-batch and Dagger contracts still
match Git blobs `36e1f2a083f36e82d4386d2262ffe0f1bd473128` and
`b0f19a74b6173a80a1dba3be57bb7a864bf68bd4` respectively. Recheck the pins
against current owner decisions before promotion. Missing producer
qualification means use existing required checks, not inferred savings.

## Continue one approved run

**Captured · `managed-run` depends only on ready `target-turn`.** It does not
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

Boundary, interaction and state are **required: ownership and impact tables**.
Data/trust is **required: evidence transfer table**. Schema is
**not_applicable: existing activation, evidence and ticket contracts own their
records; new membership is defined in [launch](LAUNCH.md)**. Dependency/
deployment is **not_applicable: see [paired qualification](QUALIFICATION.md)**.
Quantitative is **not_applicable: no throughput claim**. Lifecycle maintains
the tables and Text Equivalents here when authority, inputs or recovery change.
