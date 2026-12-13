# Delegate DBSCTR slices from Discovery

Discovery proposal. The operator selected end-to-end delegation, durable
managed source, reusable worker test results, and one review of the selected
plan. No builder or grant is activated by this document.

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

The handoff (#359), model routes (#382), [draft batches](DRAFT-WORKER-BATCH.md)
(#384), [draft enrollment](DRAFT-ENROLL.md) (#391) and
[writer qualification](WRITER-QUALIFICATION.md) (#393) landed on `main`.
[Offline overlap](WIRE-OVERLAP-QUALIFICATION.md) (#446) exercises a transport
double. Approval reuse (#438), ordinary restart composition (#447) and
interrupted batch recovery (#455) supply individual mechanisms. These results
do not establish installed unattended delivery on either current host.
Draft #373 and its separate regression remain outside this rollout.

## The operator journey

Discovery shows what can run independently, what must wait, and why. The
operator reviews the selected work, delivery choices and limits. Before
starting multiple sessions, Build requests native permission and offers
sequential execution. Under YOLO that permission covers later eligible
workers within the grant. Supervised execution asks before additional launches.
The builder follows the normal DBSCTR cycle for that slice,
including its test and review gates, draft PR or other approved output, CI
feedback and bounded repair. A fresh session can read how many slices have
finished. A draft awaiting review is distinct from a verified merge.

The first Build slice can improve today's handoff before a writer has any new
permissions. It changes the managed Discovery and Build guidance to derive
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
| CI, merge and progress | Existing [delivery preference](../dbsctr-auto-forge-parity/DELIVERY-PREFERENCE.md) and [integration coordinator](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md) | Own draft versus Auto, trusted CI, the protected candidate, repair limits, inclusion and the tally. |

For new managed Omarchy and RHEL selections the requested defaults are
YOLO and Auto. Each can be disabled independently. A missing enrollment
blocks Auto; an explicit Draft PR selection uses the publication-only path.
Existing grants retain their recorded scope. Keep the single protected
candidate slot and serialize same-target implementation until the controller
qualifies disjoint claims. Worktree selection alone is not write confinement.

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
merge. Independent review remains independent.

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
    accDescr: Discovery recommends work groups. The existing controller checks the grant and dependencies, then assigns a single writer per eligible slice. Test evidence returns to the cycle and the coordinator owns CI and protected integration.
    D[Discovery graph] --> O[Operator reviews selected plan]
    O --> P[Native permission for multiple sessions or sequential choice]
    P --> C[Initiative controller]
    C -->|Exact eligible slice| W[Native writer in its checkout]
    W -->|Attested test result| R[Cycle Record]
    W -->|Authorized delivery| I[Integration coordinator]
    I -->|CI and delivery evidence| C
    C --> T[Operator tally]
```

**Text Equivalent.** Discovery recommends. The operator reviews the plan
and chooses whether to permit multiple sessions. The controller checks
the grant, launch permissions and dependencies, then assigns each writable slice once.
The writer supplies test evidence to its cycle and delivery to the existing
coordinator. The controller derives progress from their receipts.

Boundary, interaction and data/trust: required, shown above. Dependency:
required, shown in the ownership table and ordering rules. State: reuse the
linked Auto transition table. Schema: not applicable to this proposal;
receipt and grant formats belong to their respective owners. Quantitative:
not applicable; no speedup is claimed. The two owning contexts update the
flow when grant, evidence or delivery ownership changes.
