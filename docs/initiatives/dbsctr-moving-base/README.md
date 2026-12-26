# Keep approved work moving when the base advances

**Discovery · agreed context map and behavior, not an activation.** An operator
reviews a closed set of work once in chat. A clean advance of the target should
cost a new launch check, not another decision by the operator or a new CI run
for every open branch. The [manifest](MANIFEST.json) owns readiness.

For example, three independent checkouts start at A. During review, the target
advances to B and then C. Each unstarted checkout can go straight from A to C
when it gets its turn. A fourth, already published branch stays put until the
integration owner selects it. If C changes a shared contract, only work proven
independent of that change may proceed.

## What was already there?

Source baseline: `387cf171` for the original proposal; Round 2 revalidated
`183bc33c` (PR #525 split of the shared CLI core) on protected `main` after
`1ffc0a81` (PR #524). Recheck the actual source and the installed generation
separately at promotion. This inventory is not a receipt.
Round 2 status: `ordinary-launch` was delivered in #511 (`9c0c08c4`) and its
missing controls are assigned to `target-turn`; `review-proof` is deferred
with `review_unavailable` and is not a prerequisite for `managed-run`;
`target-turn` is ready after `ordinary-launch`, and `managed-run` depends only
on `target-turn`. `linux-rollout-source` is the separate distribution source
prerequisite for the later Linux rollout.

| Existing owner | Reuse and gap |
|---|---|
| [Ordinary Begin](../../specs/dbsctr_v3_lifecycle/features/worktrunk-native-workspaces.md) and [Discovery reuse](../dbsctr-auto-forge-parity/DISCOVERY-APPROVAL-REUSE.md) (#438, #447) | Exact chat confirmation pins checkout HEAD and base. A retained terminal approval survives a fresh preflight; the test advances the checkout **outside** Begin. [Restart](../dbsctr-auto-forge-parity/ORDINARY-BEGIN-RESTART.md) needs a protected checkpoint and does not issue approval. |
| [Initiative Auto](../dbsctr-auto-forge-parity/INITIATIVE-AUTO.md) (#362, #387, #488) | Reuse material comparison, private custody, journal, prepared-checkout refresh and recovery. Existing grants expire. A protected Forgejo fixture is not GitHub qualification. Reconcile the GitHub pilot work (#506) before changing managed launch or waiting. |
| [Preferences](../../specs/dotfiles_ai_distribution/features/workflow-storage-policy.md#initiative-preferences) and [worker permission](../../specs/opencode_control_plane/features/worker-permission.md) (#470, #496) | `reuse_discovery_approval` enables matching, `yolo` allows continuation under native permission, `delivery_preference` chooses a requested mode. None grants an operation or enrolls a target. |
| [Native workers](../native-slice-builders/WORKER-EXECUTION.md), [relay](../../specs/dbsctr_v3_lifecycle/features/session-relay.md) and [Swarm](../../specs/opencode_control_plane/features/swarm-primary.md) (#475, #482, #490, #501, #505) | Reuse the execution store, assignment protocol and quiet view. The native selection guard still rejects multiple managed workers. Resolve overlap and restart with #454. A selectable primary is not a running controller. |
| [Local Git](../dbsctr-delivery-lifecycle/INTEGRATION-COORDINATOR.md#offline-shared-landing) and [protected turns](../native-slice-builders/PROTECTED-CI.md) (#455, #486, #497, #504) | Local composition, frozen membership, refresh chains and shared exclusion address later stages. Reuse them; none authorizes a stale launch. A source merge does not prove installed interlock or native protection. |
| [Continuous Validation](../dagger-ci-cutover/README.md) and [gate reuse](../../specs/dbsctr_v3_lifecycle/features/reconciled-gate-reuse.md) | Existing producers own check identity, affected selection and reuse (#453). This Initiative consumes decisions. Repository CI changes, including merge queues and promotion proofs, stay with the repository. |

## Ownership and delivery order

All three homes are in `Saltiola7/dotfiles-ai`. These are amendments for a
new, explicitly selected route. Preserve previous manifests, running grants,
receipts, exact Begin, follow-ups, stacked work and existing installation
contracts. Do not infer new rights for older records.

| Order / owner | Build handoff and evidence to advance |
|---|---|
| 1a · `review-proof` · `opencode_control_plane` | **Deferred (`review_unavailable`).** Establish whether an operator-only native issuer is available. The supported runtime cannot distinguish an operator from a programmatic reply, so preserve the delivered resolver, keep the new route disabled, and use existing exact approval routes. This slice does not block `target-turn`, `managed-run` or `swarm-view`. |
| 1b · `ordinary-launch` · `dbsctr_v3_lifecycle` | [Launch recovery](LAUNCH.md). **Delivered in #511 (`9c0c08c4`).** Keep its source and regression evidence; assign the missing merge, exclusion, repair and accounting controls to `target-turn`. |
| 2 · `target-turn` · `dbsctr_v3_lifecycle` | **Ready after 1b.** [Prove one refresh owner](COORDINATION.md) across local Git, publication and protected turns. Deliver ordinary merge commits (`merge_method: "merge"`) with exact authorized head, repository merge-settings preflight, ordered `[base, head]` parents, provider base-race refusal, no-effect mapping and tested-tree proof; merge-only enrollment with historical rebase decode; shared exclusion entry points and guard admission; completion, observation, push-check classification, turn and ledger bounds in the [runtime contracts](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts); production-adapter tests and zero new `ty` diagnostics. Archive bound, completion capacity and turn-record bound follow [runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle) and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger); observation window and turn reuse follow [runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting) and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion); repair claim rules and limit follow [runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization) and [coordinator repairs](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#sourceseries-repairs-and-completion); push-check classification and the dated repository policy statement follow [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior). Normative D1–D12 Given/When/Then contracts are in the [runtime adapter reconciliation](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts). |
| 3 · `managed-run` · `dbsctr_v3_lifecycle` | **Captured; depends only on 2.** Connect the verified turn to the existing Initiative controller, disjoint worker admission, recovery, affected holds and safe merge. Qualify sequential supervised execution and terminal-consented multi-worker `BEGIN`, `discovery-approval` and `draft-worker-batch`, including missing-coordinator exit 3. |
| 4 · `swarm-view` · `opencode_control_plane` | **Captured after 3.** Expose [one read-only projection and grouped decisions](OPENCODE.md) through existing session and relay interfaces before `linux-qualification`. Qualify permissions and message readback; no write, dispatch or approval rights. |
| 5 · `linux-qualification` · `dotfiles_ai_distribution` | **Captured after 4.** [Qualify both hosts](QUALIFICATION.md) through the existing Linux rollout owner and its delivered `linux-rollout-source` prerequisite. Run L1–L4 on Omarchy only; hold L5–L8 until RHEL IAP authentication is restored. Each live operation needs its own applicable authority. |

**Text Equivalent — who can start?** `ordinary-launch` is delivered and
`target-turn` is ready; `review-proof` is deferred and does not block
`managed-run`. `managed-run` depends only on `target-turn`; `swarm-view`
follows it before `linux-qualification`. Separately,
`linux-rollout-source` is a ready prerequisite source slice in
`native-slice-builders`, disjoint from `target-turn` and
`executable_dbsctrctl`. Sources are serialized when they edit the shared
`dot_local/bin/executable_dbsctrctl`, its benchmark fingerprint, shared
fixtures, skills, context README/CHANGELOG and coordinator contracts. Keep
unmerged owners' work intact, recheck overlapping work before each promotion,
and consume equivalent delivered proof instead of duplicating it.

### Ordinary merge commit and completion

| Given | When | Then |
|---|---|---|
| A qualified ordinary candidate | Preflight runs | Read repository merge settings and fail closed when merge-commit merging is disabled, absent or inconsistent; refuse with `native_merge_queue_unsupported` only when active rulesets or branch rules endpoint expose a `merge_queue` rule (classic protection and repository settings expose no merge-queue field, so hidden requirement is caught only by post-submission queue refusal) and with `native_push_checks_unenrolled` when the enrolled plan has no push producer; require `merge_method: "merge"` and the exact authorized `candidate.head`; required checks derive from observed native protection matched to enrolled `pull_request` producers with no hard-coded check name or app ID and the repository's current required check and app producer come from that observed policy; current default-branch ref head and observed PR base both equal `candidate.base`; `mergeStateStatus == "CLEAN"`; the required check's current producer, run, job and attempt; and `observe_policy()` success. |
| A native merge request is submitted | Response is 401, 403, 404, 405, 409 or 422, the merge method is disabled, or a queue refusal returns after submission | Record definite no-effect `NativeRejection`, keep its reason in controller report, release any matching pre-effect claim, and do not retry. |
| A native merge request is submitted | Response or outcome is unknown | Record `Ambiguous`; reconcile read-only and never submit a second merge. Reconcile returns `NoEffect` only for a recorded definite no-effect refusal or authoritative proof the mutation was not applied; otherwise it stays ambiguous. |
| Native merge reports `merged is true` | Merge-commit proof is checked | Require response SHA equal to native merge OID, ordered parents exactly `(candidate.base, candidate.head)`, `tree(merge_oid) == candidate.tree` against durably recorded candidate tested OID/tree/parents, default-branch ancestry/inclusion and PR introduction attribution. Prove from the landed merge commit and fetched source/projection objects, optionally cross-check the tested object only when locally present, and never require the provider test-merge ref after merge. Hold or fail closed on base movement, parent/tree mismatch, extra parent or rebase-shaped commit; historical rebase delivery decoding remains for prior records only and new delivery refuses rebase. |
| A verified native merge is recorded | Accounting completes | Order: reserve/CAS → native merge → verify parents, tree, base-race and inclusion → durable `record_delivery` CAS settling reservation, releasing slot and marking `DELIVERED` → real `GitHub` adapter observes only configured main push checks from enrolled plan producers whose event is `push` on the merge commit (default-setup code-scanning results are not observed) → record push-check result → immutable local outcome/completion receipt through `record_completion` on observed success → archive terminal ticket last; completion order, observation window, terminal failed-check behavior, managed-route states and coordinator digests/proof follow [runtime completion](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting) and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion); push-check classification follows [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior); completion capacity, turn-record bound and archive bound follow [runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle) and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger). Lost delivery append reconciles the same merge read-only and records once; lost completion write retries completion only. |
| The enrolled plan has no push producer | Push-check observation runs | Raise `Unavailable("native_push_checks_unenrolled")`; never produce a digest over no checks. |

The shared-exclusion entry points, guard admission, owner identity binding (authority digest for authority-bound claims, stable repair principal for repair claims),
release, tracked-turn reservation enforcement and repair-ceiling requirements
are the D1–D12 contracts in the [runtime adapter
reconciliation](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts).
Turn principal, reuse, `owner_changed`, hold and renewal, native rechecks,
closure, first-CI-only `turn_ci` and the 4,128-record `invalid_population` bound
follow [runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting)
and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion).
Shared exclusion scope, claim hold/fence/release, publication invocation reuse
and approval-change limit, repair claim rules and no-read-only-reconciliation
limit and verification follow
[runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization),
[coordinator repairs](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#sourceseries-repairs-and-completion)
and [protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior).
Ordinary local `final-push` of an unenrolled cycle
([definition](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization))
is exempt by decision, keeps
local-only custody, writes no shared claim, needs no new credential and is a
known threat-model gap; a claim-only publication credential is a later GitHub
pilot G2 qualification outside A3. Local `ci-repair` refuses the PR whose outbox
packet is unreadable and refuses every repair when an unreadable packet's PR
cannot be determined (`integration_enrolled_obligation_unavailable`). Enabled
enrollment missing `policy_digest` or `enrollment_digest` refuses
`integration_publication_enrollment_digest_missing`, and non-merge strategy
refuses `integration_publication_strategy_not_merge`. Source verification requires
D11 production adapter/construction-site tests with exact refusal reasons and
zero effects and D12 zero new `ty` diagnostics for changed files without
suppression. Completion capacity and turn-record bound follow
[runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)
and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger).
Archive bound: a loaded view carries at most 32 archive records
(`MAX_ARCHIVE_CONTEXT`); production reads load archive records only for requested
handles and obligations whose current ticket is not live, so the bound is not
reached through the lifecycle
([runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)).

## Readiness and gates

Use [OpenCode](../../specs/opencode_control_plane/PROFILE.md),
[Lifecycle](../../specs/dbsctr_v3_lifecycle/PROFILE.md) and
[Distribution](../../specs/dotfiles_ai_distribution/PROFILE.md) as committed;
the existing [Product Intent](../../specs/dotfiles_ai_distribution/PRODUCT.md)
owns the coordinated delivery journey. **Critical** risk: a stale or misbound
decision can authorize a write. Source work uses draft PRs with verified
merge completion. The plan describes the required outcome, not consent to merge.

| Applicability plan | Modules and overrides | Gate ledger |
|---|---|---|
| [OpenCode source](OPENCODE.plan.json) | ML/AI, Security; managed native interface, Python contract fixtures | Kernel, Review/Integrate and Maintain/Retire required. |
| [Lifecycle source](LIFECYCLE.plan.json) | Python, Security; launch, recovery and protected coordination | Kernel, Review/Integrate and Maintain/Retire required. |
| [Paired qualification](QUALIFICATION.plan.json) | Python, Security, Cloud; managed Linux targets only | Same gates plus Deploy and Operate required. |

Each plan enumerates every gate and the reasons for exclusions. Required
results are pending; inapplicable gates are not run. No exceptions. Keep
completion evidence with Build. Reopen readiness on a material interface,
scope, trust, compatibility or deployment finding. The later slices wait for
verified predecessor delivery and a fresh manifest decision. A controlled
source result cannot close an installed qualification.

At each promotion check the full publication inventory, including carried
documents, with `tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers`.
Run `dbsctrctl initiative-check --manifest docs/initiatives/dbsctr-moving-base/MANIFEST.json --json`.
Build obtains a fresh committed `initiative-receipt` for the selected slice
and exact `begin --preflight` in a clean linked checkout at the selected
upstream. Use today's explicit launch approval until the new path is qualified.
Neither this map nor a successful check registers work.

## Visual Evidence

Review question: which owner may advance the next stage? Boundary, interaction
and dependency/deployment are **required: ordered handoff table** above.
State, data/trust and schema are **not_applicable: this index owns no runtime
transition or record**; the linked contracts define them. Quantitative is
**not_applicable: no measured speedup**. The Initiative owner maintains the
table and its Text Equivalent here when the graph or ownership changes.
