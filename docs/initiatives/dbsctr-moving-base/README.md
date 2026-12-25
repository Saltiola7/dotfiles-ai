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
| 2 · `target-turn` · `dbsctr_v3_lifecycle` | **Ready after 1b.** [Prove one refresh owner](COORDINATION.md) across local Git, publication and protected turns. Absorb the missing `github.py` ordinary merge (`merge_method: "merge"`) with exact authorized head and repository merge-settings preflight, ordered `[base, head]` parents, provider base-race refusal, HTTP 405/disabled-method no-effect refusal and reconcile `NoEffect`, durable pre-merge candidate facts with landed merge-commit proof not dependent on the post-merge test-merge ref, observed main push-check completion with pending revisit and failed-check behavior, merge-only enrollment/delivery refusing rebase, historical rebase decoding, target-turn shared-exclusion entry points and guard admission with authority-bound owners and definite-refusal release, tracked-turn reservation enforcement/replay, grant-derived repair ceiling with local `ci-repair` consultation, #524 tested-tree/race-proof accounting on the single required `test (3.14)` (app `15368`) with no redundant post-merge full-suite rerun, production-adapter tests and zero new `ty` diagnostics. Exact D1–D12 Given/When/Then contracts and current-source gaps are in the [runtime adapter reconciliation](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts). |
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
| A qualified ordinary candidate | Preflight runs | Read repository merge settings and fail closed when merge-commit merging is disabled, absent or inconsistent; require `merge_method: "merge"` and the exact authorized `candidate.head`; the current default-branch ref head and observed PR base both equal `candidate.base`; `mergeStateStatus == "CLEAN"`; the required `test (3.14)` app `15368` check with current producer, run, job and attempt; and `observe_policy()` success. Fail closed on native merge queue or unsupported merge policy. |
| A native merge request is submitted | Response is 401, 403, 404, 405, 409 or 422, or the merge method is disabled | Record definite no-effect `NativeRejection`, release any matching pre-effect claim, and do not retry. |
| A native merge request is submitted | Response or outcome is unknown | Record `Ambiguous`; reconcile read-only and never submit a second merge. Reconcile returns `NoEffect` only for a recorded definite no-effect refusal or authoritative proof the mutation was not applied; otherwise it stays ambiguous. |
| Native merge reports `merged is true` | Merge-commit proof is checked | Require response SHA equal to native merge OID, ordered parents exactly `(candidate.base, candidate.head)`, `tree(merge_oid) == candidate.tree` against durably recorded candidate tested OID/tree/parents, default-branch ancestry/inclusion and PR introduction attribution. Prove from the landed merge commit and fetched source/projection objects, optionally cross-check the tested object only when locally present, and never require the provider test-merge ref after merge. Hold or fail closed on base movement, parent/tree mismatch, extra parent or rebase-shaped commit; historical rebase delivery decoding remains for prior records only and new delivery refuses rebase. |
| A verified native merge is recorded | Accounting completes | Order: reserve/CAS → native merge → verify parents, tree, base-race and inclusion → durable `record_delivery` CAS settling the reservation, releasing the slot and marking `DELIVERED` → archive terminal ticket → real `GitHub` adapter observes configured main push checks on the merge commit (Semgrep, CodeQL and dependency; no retired `push: main` test rerun) → immutable local outcome/completion receipt through `record_completion`; coordinator completion validation accepts the observed push-check proof only. A delivered ticket with pending push checks is revisited by later ticks; a failed required push check records durable failure with no successful receipt or automatic success retry. Lost delivery append reconciles the same merge read-only and records once; a lost completion write retries completion only. |

The shared-exclusion entry points, guard admission, owner authority binding,
release, tracked-turn reservation enforcement and repair-ceiling requirements
for this slice are the D1–D10 contracts in the [runtime adapter
reconciliation](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts);
these are required target-turn behavior and do not claim current production
wiring. Shared exclusion protects enrolled coordinator tasks (refresh and merge
reservations and repair-ref claims), enrolled publication through the enrolled
ledger client, and the freeze claim API; ordinary local `final-push` of an
unenrolled cycle is exempt by decision, keeps local-only custody, writes no
shared claim, needs no new credential and is explicitly not protected by shared
exclusion as a known threat-model gap. A claim-only publication credential is a
later GitHub pilot G2 qualification outside A3. Source verification requires D11
production adapter/construction-site tests with exact refusal reasons and zero
effects and D12 zero new `ty` diagnostics for changed files without suppression.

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
