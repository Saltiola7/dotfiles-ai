# Dagger CI status consumption and execution cutover

**Status-Consumption ready (`DAGGER-CI-CUTOVER-005R`); Cutover in Discovery.** The
[delivery DAG](../../../initiatives/dagger-ci-cutover/README.md#delivery-dag)
assigns two PRs to Lifecycle under its [Engineering Profile](../PROFILE.md).
Status consumption (`STATUS-CONSUMPTION.plan.json`) is elevated risk and
implements `private_dot_config/dotfiles-ai/integration_coordinator/dagger_status_consumer.py`
and `tests/test_dagger_status_consumer.py` against delivered Publication (#536),
#453 decision records (#530), privilege-hardening verifier (#532), and cutover
rehearsal (#535). Cutover is critical because required checks will use evidence
from another executor. Each waits for delivery of its predecessor, fresh
Discovery reconciliation and a verified launch. The single required GitHub
Actions context `test (3.14)` and its producer stay required throughout (#524).

## Status consumption

`dagger-ci-status-consumption` (INT-005, 006, 010, 011, 030, 031, 033).
Independently verify the [publication contract](../../continuous_validation/features/dagger-ci-cutover.md#publication)
through the [existing coordinator](integration-coordinator.md). Prepare
the following cases (A) during Parity and Publication. Exercise them with
fixture transports, then verify a live advisory round trip on an approved
draft PR. A successful status alone is insufficient.

| Given | Required coordinator decision |
|---|---|
| Current candidate | Derive repository, target ref, predecessor, frozen head, tested object/tree, ordered parents, ticket and generation, policy and required plan from independent current authority. Match the complete decision and digest. |
| Offline frozen claim | Match checkpoint digest, generation, position and full landing ref. Require the same pinned Git object with parents `[predecessor, head]` across polls and restart. A PR status or matching tree on another object grants no credit. |
| Complete evidence | Require exactly the plan's checks. For each verify context, definition and plan digests, registered producer on that exact commit, run, job, current attempt, success, receipt and any positive equivalence proof. Verify current-base full qualification independently. |
| Same head, different predecessor, ref, generation or plan | Invalidate the previous decision. Require a fresh decision for the new candidate. Only the producer may supply proven per-check reuse; stale green cannot transfer. |
| Wrong producer, wrong parents, missing or duplicate check, stale attempt, red nightly, failed or unsupported proof | Hold or reject as appropriate; never waive, merge or substitute an advisory result. Recheck the actual base, native guards and reservation immediately before writing. |
| Hosted fallback | Require settled prior execution, the same qualified module, platform and trust policy, and publication by the registered CI identity. A genuine failure stays failed. Unknown ownership or unavailable publication blocks merging. |

An omitted input is not evidence. For an obligation on the local privileged
lane, require the lane receipt and the candidate actor. A missing, empty,
partial or negative receipt refuses, and so does a candidate without an
actor; neither is replaced by an assumed value. The hosted lane needs no lane
receipt. `.github/ci/verify_cutover_gate.py` already keeps this rule.

Reconcile the delivered [#452 frozen claim](integration-coordinator.md#frozen-batch-claim)
and #453 contracts before launch. Only the Git owner can pin or advance a
local ref. Offline checks do not enroll a live batch. Swarm projects
verified status, scope, age and blockers and routes decisions; it has no
queue, status-writing or merge authority.

### One protected writer

Keep the existing FIFO, ledger, reservations, native review, conversation,
analyzer, base and protection guards. Verify actual enrollment before
claiming a working coordinator. The target runs alongside the executor
under a separate OS identity inside the same isolation boundary. Only that
coordinator holds the merge credential. The publisher has only CI status
authority. No credential crosses into tests.

Before moving an enrolled writer, stop new reservations, let active work
settle and reconcile pending writes. Fence the old writer, preserve ledger
identity, ordering, generations, leases and operation receipts, then verify
exclusive recovery before resuming. Exercise restart, delayed acknowledgments
and loss of contact at each handoff. Uncertain ownership holds the queue.
Use the same handoff in reverse for recovery. A hosted trigger cannot become
a second writer. Preserve the [coordinator amendment](../../../initiatives/dbsctr-delivery-lifecycle/INTEGRATION-COORDINATOR.md)
and live actor boundaries through the transition.

## Cutover

`dagger-ci-cutover` (INT-003, 009, 014, 017, 024, 031–033). The following
are **launch prerequisites**, separate from permission for each live edit:

1. Publication and status consumption landed. Matched parity, #453 reuse
   and refusal evidence, nightly and shared on-demand base runs, hosted
   fallback, live producer verification and single-writer recovery qualify.
   Reconcile every [workflow obligation](../../../initiatives/dagger-ci-cutover/README.md#workflow-coverage-and-telemetry)
   and any named exceptions. Record the measured comparison and gaps.
2. **H — hardening.** From the F2 census, document which steps need which
   privileges, who may run them, how test isolation from the publisher and
   coordinator is verified, resource limits, recovery, residual risks and
   owners. Verify the controls. A rootful change needs separate approval.
   The earlier deferral expires before this slice launches.
3. **T — migration.** During status consumption rehearse the exact workflow
   and execution-policy changes in both directions. Compare whole-wave and
   selective reuse with cold execution. Prove fallback on missing or
   invalid proof, unchanged producer bindings and the held integration window.
   Include the placement and rollback path for the one coordinator.
4. **G — owner review.** Re-read live protections and rulesets with the
   owner. Reconfirm strict base, administrator enforcement, review and
   conversation requirements, bypass settings, analyzer configuration,
   exact names and enforceable producer bindings. Resolve drift before
   launch. At #485 the reference set was `test (3.14)` plus
   `Full suite (3.14, partition N)` for N = 0–3; #524 consolidated `main`
   to `test (3.14)` alone, bound to GitHub Actions app `15368`. That
   observation cannot authorize an edit.

### Owner transition and recovery

After affected validation, verify the owner's authority for each external
change. Preserve required coverage throughout. On drift, failed
readback, missing evidence or uncertain publication, hold merges and
reconcile with the owner. Never downgrade protection automatically.

| Stage | Action | Evidence required to advance |
|---|---|---|
| C | Enable qualified evidence consumption within the `test (3.14)` thin-wrapper gate | Resolves the current candidate and independently verifies each assigned execution and attempt. Runs uncovered obligations or blocks. Confirms unchanged `test (3.14)` name, producer and native protections. |
| M | Complete one ordinary protected merge on the current base | Exact authorized head, tested tree, rejection of a concurrent base move, ordered parents, current checks and successful post-merge security runs before accounting |
| X | Disable reuse via the reviewed instant rollback toggle (`CI_DAGGER_CUTOVER_DISABLED=true`) | Confirms cold hosted execution covers the full obligation under the same `test (3.14)` context and producer |
| V | Reapply the approved execution policy | Independently verifies fresh decisions, selective and complete reuse, cold fallback, unchanged protection and trusted publication |

**Text Equivalent:** C switches execution inside the `test (3.14)` gate. M proves a protected
landing. X proves instant cold-hosted recovery. Only successful V completes the cutover.
If recovery ends with reuse disabled, the Initiative remains
incomplete. Record each observation, time and sanitized result; retain raw
proof privately.

After V, GitHub Actions keeps the `test (3.14)` verifier, bridges, Semgrep and CodeQL,
the same Dagger module for qualified fallback and non-blocking x86 nightly,
and the cold hosted rollback path. Its retirement needs a later
explicit owner decision with matched performance evidence. Requalify
producer, definition, context or protection changes before relying on them.

## Visual Evidence

| Concern | Decision | Question and canonical source |
|---|---|---|
| Boundary | required: Initiative authority diagram | Who can publish, merge or change protection? INT-010, 011, 024 |
| Interaction | required: Initiative sequence and C–V table | What is checked before a protected merge? INT-005, 030 |
| State | required: C–V transition table above | When is rollback proven and the switch complete? INT-014, 033 |
| Data/trust | required: status decision table | Which evidence may satisfy a candidate? A and the producer contract |
| Schema | not_applicable: the producer owns decision bindings; the coordinator retains its ledger | Reconcile wire versions before launch |
| Dependency/deployment | required: Initiative DAG | Which handoffs precede execution cutover? H, T, G |
| Quantitative | not_applicable: no measured comparison in this draft | P5 supplies the matched record for owner review |

**Text Equivalent:** The coordinator independently verifies current
candidate and native evidence, including exact producer, per-check proof
and base health. The publisher cannot merge. Only the owner changes
protection. The Lifecycle owner updates these tables with any guard,
placement or transition change. The Initiative owner keeps the
[shared diagrams](../../../initiatives/dagger-ci-cutover/README.md#visual-evidence)
and their text equivalents current.
