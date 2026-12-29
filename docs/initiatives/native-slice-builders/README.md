# Coordinate OpenCode sessions and deliver DBSCTR slices

The operator can work in one conversation while independent sessions build,
review and land changes. Sessions share the relevant state without copying
messages between windows. The operator reviews one bounded plan and gets
one question at the responsible conversation when work needs a decision.

| I want to… | Discovery contract |
| --- | --- |
| Review the remaining work once and know when coordination stops | [Completion DAG, owners and limits](COMPLETION-DAG.md) · INT-074–078 |
| Resume the existing work without duplicating other sessions | [Discovery and Build responsibilities](COMPLETION-DAG.md#delegation-handoff) · [informational handoffs](SESSION-COORDINATION.md#direct-and-managed-messages) · INT-080–081 |
| Start disjoint workers and recover them after closing the chat | [Worker execution and automatic handoffs](WORKER-EXECUTION.md) · INT-015–INT-023, INT-036, INT-038 |
| Keep independently opened sessions in sync when `main` moves | [CI coordination and frozen landing claims](SESSION-COORDINATION.md) · INT-024–INT-027, INT-034, INT-037 |
| Share one current CI result across sessions on this repository | [Local Dagger evidence and fallback](SESSION-COORDINATION.md#local-dagger-evidence-for-dotfiles-ai) · INT-039 |
| Find work across both hosts or coordinate any task from my current session | [The `/handoff-relay` skill and optional `swarm` primary](HANDOFF-RELAY.md) · INT-028–INT-033 |
| Check what can proceed while worker admission is blocked | [Source prerequisite](LINUX-WORKER-ROLLOUT.md#native-worker-admission) and [owner handoffs](SESSION-COORDINATION.md#handoff-to-the-other-owners) · INT-065–071, INT-073 |
| Deliver ordinary work without a separate manual PR review | [Protected merge and explicit delivery limits](SESSION-COORDINATION.md#delivery-choices-and-approval) · INT-067, INT-072 |
| Prepare the Linux rollout source prerequisites before live rollout | [Prerequisite source slice](LINUX-ROLLOUT-SOURCE.md) · INT-079 |

The completion DAG selects outcomes from existing Initiatives. It preserves
their release groups and delivery evidence. Checkpoints within a slice never
create another cycle. These are Discovery decisions. The [manifest](MANIFEST.json) and declared
artifacts control readiness. No preference, message or coordinator pane
enrolls work or authorizes an effect.

For this 35-checkpoint selection the original conversation owns all Discovery
and verifies the results. Its remaining work covers managed workers, Swarm
visibility and the paired Linux rollout. The [existing owners](COMPLETION-DAG.md#coordinator-and-owner-map)
retain local waves and consumer wrap-up, GitHub and tracker qualification,
and Dagger CI. Pause at DBSCTR preflight before any new effect.

The [same-repository marker test](CHILD-WRITER-READINESS.md#marker-test-routing-overlap-and-feedback)
verified concurrent work and result collection for two Herdr-launched
OpenCode Build sessions in separate Worktrunk worktrees. The operator chose
the [one-worker draft-PR proof](HERDR-LOCAL-WORKER.md), followed by the
[four-worker qualification](HERDR-FOUR-WORKERS.md). Four separately
approved top-level Build sessions completed cycles in one repository;
their drafts merged serially. Three Build intervals overlapped for
12.8 seconds and four focused test processes for 0.92 seconds. This
qualifies the supervised procedure; it is not a throughput benchmark.

## Production readiness

The [Linux worker rollout](WORKER-EXECUTION.md) defines the current delivery
and permission decisions for ordinary `/discovery` in Plan and `/dbsctr` in
Build. It uses top-level workers. Native child writers remain deferred.
The [earlier context lanes](../initiative-discovery/README.md) established
the ownership and evidence model. Keep those contracts while retiring the
separate Discovery primary and its obsolete launch guidance. Ordinary
commands retain the selected primary.

The handoff (#359), model routes (#382), [draft batches](DRAFT-WORKER-BATCH.md)
(#384), [draft enrollment](DRAFT-ENROLL.md) (#391) and
[writer qualification](WRITER-QUALIFICATION.md) (#393) landed on `main`.
Eight of these slices — the handoff (#359), the four-worker proofs (#375 to
#378), model routes (#382), writer qualification (#393) and offline overlap
(#446) — were still `ready` in the manifest until the `command-prefix-guard`
import: their cycles were closed at publication, without a merge observation.
The lifecycle observed each merge on 12-18. Offline overlap has no cycle
record and is marked on this line and GitHub's merge record. `command-prefix-guard`
merged in #503 as `9f17dcef`; its post-delivery receipt observed that merge,
and this promote commit marks it `delivered`. `protected-ci` merged in #504 as
`89842205`; its post-delivery receipt observed that merge, and this promote
commit marks it `delivered`.
[Offline overlap](WIRE-OVERLAP-QUALIFICATION.md) (#446) exercises a transport
double. Approval reuse (#438), ordinary restart composition (#447) and
interrupted batch recovery (#455) supply individual mechanisms. These results
do not establish installed unattended delivery on either current host.
Draft #373 and its separate regression remain outside this rollout.

The [direct status exchange](SESSION-COORDINATION.md#direct-and-managed-messages)
verified four requests and correlated replies on one service. Managed
dispatch, automated return, fleet search and CI coordination require
separate proof.

## Linux delivery order

**Can the two Discovery efforts proceed together?** Yes, with one boundary:
the local Git owner orders frozen sources on an isolated landing ref.
The existing integration coordinator orders individual protected PRs.
Swarm reports the state of both. It never orders a merge. The two paths
cannot concurrently change a claimed source. The
[landing agreement](SESSION-COORDINATION.md#shared-landing-interlock)
pins the local owner's committed contract and the consumer checks.

| When | Build handoff | What must be true |
| --- | --- | --- |
| Delivered | `worker-policy` · [plan](WORKER-POLICY.plan.json) | #470 merged at `8c0b7b93`. All four source cycles verified delivery. The paired rollout owns activation. |
| Delivered | `worker-continuation` · [plan](WORKER-CONTINUATION.plan.json) | #475 merged at `e9aac895`. Verified all 13 source commits. The [recovery cases](WORKER-EXECUTION.md#regression-obligations-for-continuation) cover controlled transports; the paired rollout verifies installed behavior. |
| Delivered | `session-relay` · [plan](SESSION-RELAY.plan.json) | #482 merged at `e48d883f`. Verified the source commits in the original cycle and its follow-up. The [relay limits](HANDOFF-RELAY.md#context-and-attention-budget) are tested with controlled transports; the paired rollout verifies installed behavior. |
| Delivered | `handoff-relay` · [plan](HANDOFF-RELAY.plan.json) | #490 merged at `c7aee21c`. Verified the source through four review rounds. The skill reads and previews in Build; Plan and General wait for the next slice. |
| Delivered | `worker-permission` · [plan](WORKER-PERMISSION.plan.json) · [contract](WORKER-PERMISSION.md) | #496 merged at `bbeb97cc`. Verified the source through eight review rounds. The dispatch commands and the send ask, and a remembered allow ends with its grant. |
| Delivered | `swarm-primary` · [plan](SWARM-PRIMARY.plan.json) · [contract](SWARM-PRIMARY.md) | #501 merged at `3b54ddb1`. Verified the source through five review rounds. Plan and `swarm` take GPT-6.3 Astra Max at the next service start; the paired rollout opens the homes when the running service serves the reviewed agent, and otherwise records them inactive until the next legitimate start. |
| Delivered | `command-prefix-guard` · [plan](COMMAND-PREFIX-GUARD.plan.json) · [contract](COMMAND-PREFIX-GUARD.md) | #503 merged at `9f17dcef`. Verified the source through five review rounds. 71 new ask twins stand at the head of the global block ahead of every refuse rule (the six that already have one stay where they stand), and each refuse rule is followed directly by its own twin: 38 in the global block, 5 in `general` and 55 per builder; `plan` and `swarm` untouched. |
| Delivered | `protected-ci` · [plan](PROTECTED-CI.plan.json) · [contract](PROTECTED-CI.md) | #504 merged at `89842205`. Verified the source through four review rounds. Shared exclusion at `runtime.reserve_native`, guarded refresh on the local Initiative route, the refresh-only turn under an explicit refresh right that never reaches a merge reservation, and the typed exact-candidate CI consumer boundary. Controlled transports; no enrollment or activation. |
| Blocked | `linux-rollout-source` · [plan](LINUX-ROLLOUT-SOURCE.plan.json) · [contract](LINUX-ROLLOUT-SOURCE.md) | #533 merged at `476e47e1`. The original cycle reports `head_changed_beyond_base_refresh`. Resolve the pending correspondence before L2 without repeating the launch. |
| Ready for source preflight | `managed-relay-host` · [plan](MANAGED-RELAY-HOST.plan.json) · [contract](MANAGED-RELAY-HOST.md) | OpenCode: use the managed role and platform together for local readers and search. Preserve explicit project and permission checks. |
| Ready for source preflight | `scoped-update-recovery` · [plan](SCOPED-UPDATE-RECOVERY.plan.json) · [contract](SCOPED-UPDATE-RECOVERY.md) | Distribution: prove which target and state changes the updater owns before restoring an interrupted apply. Keep edits and unmanaged entries. |
| Blocked | `linux-worker-rollout` · [plan](LINUX-WORKER-ROLLOUT.plan.json) · [contract](LINUX-WORKER-ROLLOUT.md) | Keep #509 as a rehearsal baseline. L1 evidence only. Require verified `linux-rollout-source` and `managed-run` (#454) before L2, `swarm-view` before L3, a fresh pin, [renewed 9A–9C evidence](LINUX-WORKER-ROLLOUT.md#remediation-dag-and-backlog) and a separately approved amendment to the existing cycle. Verify Omarchy before RHEL. |

**Text Equivalent.** The policy, recovery and relay share a source and
custody chain. The handoff relay then makes that chain usable from any
conversation, permissions add its effects and the Swarm primary adds the
optional homes. Protected CI has a different owner and is delivered: shared
exclusion at the reservation boundary, guarded refresh, the refresh-only turn
under an explicit refresh right and the exact-candidate CI consumer boundary.
The paired rollout's earlier rehearsal covered #504. At #509, Swarm can
open a new home or reuse the exact live coordinator. A missing recorded
coordinator holds with `coordinator_missing`. Installed copies of the retired
helpers stay untouched. The merged `linux-rollout-source` slice includes
explicit project selection, scoped RHEL updater support and the
preview-safe state-database guard on Omarchy; its write set is disjoint from
`target-turn` and `executable_dbsctrctl`. Live deployment then requires a new
rehearsal, independent review, fresh paired previews and preimages, and
separate approval. Its target is one merged revision on Omarchy and RHEL,
installed and active behavior verified separately without a restart, Auto and
protected delivery left disabled, draft delivery and real operator work for
acceptance, and preimages retained for managed rollback. L1–L4 run on
Omarchy; L5–L8 require fresh RHEL IAP checks after the recovery observed
on 2026-12-26. The local
landing design is settled. Overlapping live writers stay disabled until
shared exclusion is proven or they operate on disjoint refs.
The primary updates the [manifest](MANIFEST.json) and this table together
when dependencies change. See [exclusive writes](WORKER-EXECUTION.md#delivery-ownership-and-validation).

At each promotion reconcile Discovery against the actual merged base and
account for every changed document in the import, including sibling plans.
The first import has one writer even if a later slice uses the same files.
Recheck publication, the manifest, receipt and exact launch preview before
requesting approval. The release group is a delivery plan, not a grant.

### D8 source handoff and paired review

INT-082 and INT-083 address separate findings from the
[D8 review](LINUX-WORKER-ROLLOUT.md#d8-source-review). Both can use the
merged source for isolated development. Each needs its own exact launch
decision, checkout, eight gates, independent review and verified merge.
The primary owns this README, the manifest, both specifications and both
plans as one import. Run the OpenCode and Distribution writers serially,
OpenCode first. Keep sibling documents fixed. Recheck the import against
each new base. Only the primary registers, commits gates and handles delivery.

INT-084 keeps L2 blocked until both sources and `linux-rollout-source`
verify independently. Retain the original rollout cycle, pending observation
and all preimages. Renew L1 against a single merged revision. For each role
compare `.config/worktrunk/config.toml` **with** the generated workflow
policy, storage and activation binding. Review the actual paths, modes,
preferences and exclusions. The initial comparison added eleven
`step.copy-ignored.exclude` entries; it authorizes no future difference.
Preserve local overrides, private parent modes, Codex and Graphify exclusions,
service ownership and saved permissions. A missing member, role mismatch
or unexplained difference stops the pair. No live apply, activation,
enrollment, service restart or operational acceptance occurs in these slices.

## The operator journey

Discovery shows what can run independently, what must wait, and why. The
operator reviews the selected work, delivery choices and limits. Before
starting multiple sessions, Build requests native permission and offers
sequential execution. Under YOLO that permission covers later eligible
workers within the grant. Supervised execution asks before additional launches.
The builder runs the slice's DBSCTR gates, including Review/Integrate, and
handles CI feedback and bounded repair. New qualified ordinary work targets
verified protected merge through one ready PR. The operator can choose a
narrower outcome. A fresh session shows which changes were published,
which landed and which need a decision.

Independently opened sessions automatically share verified repository CI
state. A moving base can trigger one authorized clean refresh at the
appropriate turn, never a race between sessions. A frozen member cannot
be rewritten. A supervised or draft PR may have refresh rights without
merge rights. The optional [Swarm home on each host](HANDOFF-RELAY.md#one-home-per-host)
shows the same information on demand. Ordinary CI progress requires no model turn.

The first planning slice changed the managed Discovery and Build guidance to derive
the graph, match tasks to actual native capabilities, and present runnable
groups and reasons to serialize. An ordinary coding helper can edit and test
an owned set; the primary handles operations the helper cannot perform.
The handoff must distinguish that supported path from end-to-end slice
ownership, which depends on the qualified writer and grant below.

This extends [native helper delegation](../../specs/opencode_control_plane/features/native-helper-delegation.md)
for a **separately qualified writer role**. Research, Plan, docs writers and
ordinary coding helpers keep their contracts. A provider-specific coding
helper is not a qualified slice writer merely because it is named a builder.
Use the selected runtime's native agent mechanism and provider restrictions.
The original proposal preferred a dedicated subagent. A separate primary,
whether started fresh in a worktree or forked, must meet the same writer
checks. The marker test informs that choice; it does not qualify either
form to own a cycle.

## Ownership and dependencies

| Part | Owner and input | Outcome |
| --- | --- | --- |
| Plan and routing | Discovery and OpenCode Control Plane; read the reviewed Initiative | Recommend one writer, bounded helpers, or multiple forked sessions from dependencies and exclusive write ownership. |
| Writer and evidence | DBSCTR Lifecycle and the native runtime | Bind the writer to the approved slice and checkout. Admit its actual test results and its delivery handoff. |
| Approval and continuation | Existing [Initiative Auto](../dbsctr-auto-forge-parity/INITIATIVE-AUTO.md) work | Own the bounded grant, dependency eligibility, revocation, durable controller, and restart/replay. |
| Session relay | OpenCode Control Plane and DBSCTR Lifecycle | Find relevant work, read verified task context and route bounded requests and results. The same skill serves ordinary sessions and the optional Swarm pane. |
| Local landing | [Delivery Lifecycle](../dbsctr-delivery-lifecycle/INTEGRATION-COORDINATOR.md) and local Git owner | Own frozen membership, local landing order, worktree custody and the actual landed base. The relay consumes evidence; it cannot claim a batch. |
| CI execution | [Dagger cutover handoff](SESSION-COORDINATION.md#local-dagger-evidence-for-dotfiles-ai) and Continuous Validation | Own execution and receipt reuse. Reconcile the exact candidate and execution owner before reporting status or requesting another run. |
| CI, merge and progress | Existing [delivery preference](../dbsctr-auto-forge-parity/DELIVERY-PREFERENCE.md) and [integration coordinator](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md) | Own draft versus Auto, trusted CI, the protected candidate, repair limits, inclusion and the tally. |

For new managed Omarchy and RHEL selections the requested defaults are
YOLO and Auto. Each can be disabled independently. A missing enrollment
blocks Auto; an explicit Draft PR selection uses the publication-only path.
Existing grants retain their recorded scope. Keep the single protected
candidate slot and serialize same-target implementation until the controller
qualifies disjoint claims. Worktree selection alone is not write confinement.
For [ordinary delivery](SESSION-COORDINATION.md#delivery-choices-and-approval),
DBSCTR adds no manual PR sign-off or standing second reviewer. Enforce the
repository's actual rules and hold known blockers. Preserve each separate
effect approval and this rollout's draft acceptance route.

## What the dependency graph must decide

For each selected slice, name its repository and target, prerequisite
delivery conditions, writable paths and shared resources, validation inputs,
writer/reviewer roles and delivery intent. Shared generators, fixtures,
services and migrations can conflict even when paths differ. Reject cycles
and missing owners. Order overlaps explicitly. A dependency waits for the
declared evidence, not a "done" message from another session.

One short task or one shared write set stays with one writer. For independent
work, recommend the runnable groups and show the blocking edge for each
deferred group. Recommend separate primary sessions only where a separate
checkout and owner are useful and the runtime supports them. A fork receives
the reviewed plan reference; conversation history, a pane or a changed shell
directory does not grant authority. Each writable slice has one live claim.
Repeated dispatch, cancellation and ambiguous worker handoff must reconcile
the old claim before another writer can mutate it.

## What counts as a gate result

The writer can perform the full authorized DBSCTR workflow for **its slice**.
Bind mutations and evidence to the private grant, authenticated writer,
cycle, repository, branch and actual registered checkout. Validate them at
the operation boundary; a shell command pattern or a prompt is not an access
boundary for a host process. Never confer broad forge credentials or
privileges on General. A worker cannot widen its plan, approve itself, admit
another cycle, bypass review, change branch protection or self-authorize a
merge. When a control requires an independent assessor, keep that role
separate from the writer.

Accept a builder's test run once for an applicable gate when a trusted runner
attests the exact tested tree, relevant inputs and environment, command or
selection, exit result, and evidence digest, attributable to this slice and
writer. Retain failed and partial results. The primary can verify and use the
receipt without re-executing an identical run. Preserve
[input-bound reuse](../../specs/dbsctr_v3_lifecycle/features/workflow-evidence-bindings.md):
an unrelated commit need not invalidate the original test if all its declared
inputs still match under policy. An unsupported producer, changed test inputs,
stale candidate-specific proof or missing provenance cannot satisfy the gate.
Local evidence does not replace protected CI for the integration candidate.
Return confirmed CI failures to the owning builder; use the Auto owner's
repair and stop rules. No second CI poller or merge path belongs here.

## Earlier fixture plan

The following scenarios describe the original fixture scope. Current
host acceptance uses [operator work](WORKER-EXECUTION.md#rollout-and-acceptance).

See the [worked handoff](BUILDER-HANDOFF.md) for the planning slice's
acceptance cases and its limit under current permissions.

1. Use synthetic tasks with one shared file, two independent write sets and
   one dependent. Verify default recommendations, single-writer exclusion,
   cycle rejection and a clear reason for every wait.
2. In an isolated enrolled fixture, accept the exact plan once. Verify a
   real child runs its gates and opens the authorized draft. Accept a valid
   test receipt without a second test invocation. Reject a copied receipt,
   wrong writer, wrong checkout, stale inputs and an attempt to write into
   the sibling's slice. Test both success and failure under actual native
   permissions rather than relying on an agent definition.
3. Fork independent sessions in the fixture. Interrupt a writer and restart
   the controller. Observe one claim and one admitted delivery per slice.
   A material change or revocation blocks new mutations. Distinguish draft
   delivered, waiting for CI, bounded repair, and verified inclusion using
   the existing tally. Only enable each path when its owner qualifies it.
4. Ship through managed source. Linux CI qualifies the source. Verify the
   installed role on direct deployment without disrupting live sessions.

## Visual Evidence

Review question: who can turn a Discovery recommendation into a write?

```mermaid
flowchart LR
    accTitle: One approved plan, distinct writer and integration owners
    accDescr: Discovery recommends work groups. The controller checks authority and assigns writers. Test evidence returns to the cycle and the integration coordinator owns protected delivery. Both workers and independently started sessions share scoped status through the relay.
    D[Discovery graph] --> O[Operator reviews selected plan]
    O --> P[Native permission for multiple sessions or sequential choice]
    P --> C[Initiative controller]
    C -->|Exact eligible slice| W[Native writer in its checkout]
    W -->|Attested test result| R[Cycle Record]
    W -->|Authorized delivery| I[Integration coordinator]
    I -->|CI and delivery evidence| C
    C --> T[Operator tally]
    C -->|Verified assignment and outcome| RY[Session relay]
    I -->|Current target facts| RY
    RY <-->|Scoped questions and results| W
    RY <-->|Scoped handoffs| S[Independent sessions]
    RY -->|Quiet status and decisions| T
```

**Text Equivalent.** Discovery recommends. The operator reviews the plan
and chooses whether to permit multiple sessions. The controller checks
the grant, launch permissions and dependencies, then assigns each writable slice once.
The writer supplies test evidence to its cycle and delivery to the existing
coordinator. The controller derives progress from their receipts. The
relay uses current target and assignment facts to route questions and
results between their owners and summarize outstanding decisions for the
operator. Independent sessions can participate without joining a worker
batch. The relay cannot grant authority.

| Concern | Decision |
| --- | --- |
| Boundary | required: approval and ownership flow above |
| Interaction | required: writer, controller and relay handoffs in the flow |
| State | required: linked Auto and [CI transitions](SESSION-COORDINATION.md#one-target-one-final-candidate) |
| Data/trust | required: directional evidence and decision flow above |
| Schema | required: [structured task context](HANDOFF-RELAY.md#structured-task-context) and private handoff contract |
| Dependency/deployment | required: Linux delivery order and entry conditions above |
| Quantitative | not_applicable: no speedup claim |

Lifecycle and OpenCode owners update the flow from the linked execution
and integration contracts when grants, evidence or ownership change.
