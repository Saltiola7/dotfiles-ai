# Worker, validation and delivery completion plan

**Discovery selection 1 · INT-074–078, INT-080–081 · critical risk.** One operator
reviews the finite work list below in the originating conversation. Keep
that conversation as coordinator. The [manifest](MANIFEST.json) records
these decisions. Each existing Initiative owns its slices, launch plans
and delivery evidence. A row is a checkpoint; several rows may belong to
one cycle. This selection neither starts a cycle nor changes an old grant.

## What counts as finished?

The source baseline for this review is `4061ab11` on protected `main`; the
Round 2 coordination baseline is `1ffc0a81` (PR #524, `PY314-ONLY-CI-001`).
Retain the eight delivered [Linux source slices](README.md#linux-delivery-order),
the six offline shared-landing increments, executor bootstrap and Foundation,
the seven offline tracker deliveries and the consumer's eight prior deliveries.
Use verified #509 resolver (#511 at `9c0c08c4`) and #513 launch/tree-proof
source; #513 supplies tree-proof admission and worker-file isolation. Its
replacement head `eeec350f` passed the five PR checks in run `50950525461`;
all five push checks on `4061ab11` passed in `50958824068`. Preserve earlier
failures and the [accounting limitations](SESSION-COORDINATION.md#handoff-to-the-other-owners).
Read back [the parent owners and check names](SESSION-COORDINATION.md#delegation-handoff-and-owner-map)
in `SESSION-COORDINATION.md`. PR #524 retired the push-main test workflow and
the four legacy partition contexts, leaving the single required `test (3.14)`
from app `15368` on pull requests. Source inclusion alone cannot qualify a
provider, deployment or live worker.

**Reconciliation at `36059ab4` (#542).** Preserve the original 35 rows
and earlier reviews. A3 has verified delivery, including the tested tree,
ordered parents, all six Gate Commits and the applicable post-merge checks.
A4 now needs only A3; the unavailable A2 issuer stays deferred. Require
verified `linux-rollout-source` correspondence in addition to L1 and A4
before L2. The missing pilot evidence below still holds G3. These changes
to the handoff confer no new execution rights.

## Coordinator and owner map

**Who does the work?** The original conversation coordinates all 35
checkpoints. Its remaining delivery work is A4, A5 and L1–L8. A1 is a
historical handoff, A2 stays deferred and A3 is delivered. Retain the
existing implementation owners below, including their checkouts, models,
permissions and pending work. A paused owner keeps its assignment.

| Owner | Checkpoints and boundaries |
| --- | --- |
| Coordinator | A2–A5, L1–L8. Own Discovery, sequencing, independent acceptance and lifecycle decisions. Continue `MANAGED-RUN-001` for A4, then qualify read-only Swarm and the paired worker rollout. Distribution retains #533 correspondence. |
| S1 | W1–W7 and C1–C3. Own local composition and combined delivery. Preserve `LOCAL-WAVE-SOURCE-001-R1` on #510. Limit consumer work to the existing wrap-up after personal repository priorities. |
| S2 | G1–G3 and T5–T8. Own GitHub Auto qualification and tracker delivery. Preserve both completed `GITHUB-QUALIFICATION-SOURCE` cycles. `002` completed at publication only; verify #506 delivery separately. |
| S3 | V1–V5. The existing Dagger CI session owns parity, publication, consumption and cutover. Preserve the legacy `SCHEDULED-MATRIX-001` record and checkout. #524 supersedes it for V5. |

**Text Equivalent.** Keep all Discovery for this selection in the original
primary (`openai/gpt-6.3-astra#max`), including requirements, investigation,
documents, D8, #533, Swarm and the dependency graph. Verify other owners'
results here. Send only [bounded information](SESSION-COORDINATION.md#direct-and-managed-messages)
to existing owners. Do not open parallel Discovery sessions or duplicate
S1, S2 or S3 work. The [Build handoff](#delegation-handoff) limits new
workers to implementation tasks.

## Checkpoint dependencies

**Review question: which evidence unlocks each outcome?** The table is the
closed membership list. All listed predecessors must pass before accepting
the row. Evidence gathering and isolated preparation may start earlier.
The owner must also verify its original prerequisites, gates, resource
claims and target before acting. A dash means no additional predecessor
in this table. The consuming repository owns its private target bindings.

| ID | Owner and outcome | Needs | Acceptance evidence |
| --- | --- | --- | --- |
| A1 | Lifecycle · #511 and #513 handoff | — | Reconcile actual source, ordered parents, checks and retained records. Preserve deviations and assign missing guards to A3 and G3. Zero repeated effects. |
| A2 | OpenCode · native decision proof | — | **Deferred with `review_unavailable`.** No qualified operator-only issuer exists on the supported runtime; preserve the delivered resolver and existing exact approval routes. Do not enable the new route or block A4 on it. |
| A3 | Lifecycle · `target-turn` | A1 | One confirmed owner across clones and hosts for refresh, freeze, publication, repair and merge. Qualify `merge_method: "merge"` with ordered `[base, head]` parents, provider base-race refusal, cross-clone freeze/turn exclusion and single-repair reservation. Under #524, completion accounting uses `tree(merge_commit) == tree(tested_pr)` plus tested-tree/race proof on the single required `test (3.14)` app `15368`; no redundant post-merge full-suite rerun. |
| A4 | Lifecycle · `managed-run` (#454) | A3 | Resolve the [open evidence question](../dbsctr-moving-base/QUALIFICATION.md#managed-run-evidence-handoff). Qualify supervised sequential execution and terminal-consented multi-worker `BEGIN`, `discovery-approval` and `draft-worker-batch` with disjoint claims, recovery, missing-coordinator exit 3 and one terminal result per dispatch. Require verified delivery. |
| A5 | OpenCode · `swarm-view` | A4 | Verify the [read-only projection](../dbsctr-moving-base/OPENCODE.md#read-a-consistent-snapshot-without-waking-workers) and grouped decisions before L3 and `linux-qualification`. Exercise stale and missing sessions. No write, dispatch or approval rights in the view. |
| L1 | Distribution, OpenCode and Codex · 9A preparation | — | On Omarchy only, map scoped updates, actual service permissions, generated outputs and managed drift. Establish ownership of exclusions and canary recovery gaps. Complete the separate [D8 assessment](LINUX-WORKER-ROLLOUT.md#d8-source-review) and preserve the pending #533 observation. |
| L2 | Distribution · renewed 9A and 9B | L1, A4, `linux-rollout-source` | Pin the verified sources on Omarchy. Recheck scope and rehearse with and without the optional provider, restrictive umask, preview-safe state DB, second apply, partial failure and intervening edits. Preserve unmanaged entries. |
| L3 | Distribution · 9C | L2, A5 | Reconcile the existing rollout cycle and complete approved document closure on Omarchy. Require one merged generation including the prerequisite source, admission and visibility. Repeat 9A–9B on a changed pin. Verify matching Gate Commit, independent assessment, paired previews, preimages, rollback and deployment authority. |
| L4 | Distribution · 10 | L3 | Apply only the reviewed Omarchy delta and compare actual files, modes, ownership and policy with preview. Stop on drift. |
| L5 | Distribution · 11 | L4 | IAP SSH recovered on 2026-12-26 after exit 255. Recheck access, CLI and updater drift, approved preview and pin before the bounded RHEL apply. |
| L6 | OpenCode and Distribution · 12 | L5 | Verify loaded agents, routes, permissions, relay and Swarm home open/reuse/hold on both hosts. If the generation changes, repeat affected preview, assessment and deployment checks. |
| L7 | Distribution · 13 | L6 | Observe two distinct useful concurrent workers, exclusive checkouts, matching cycles, one terminal result each and independent recovery after conversation closure without replay. |
| L8 | Distribution · 14 and `linux-qualification` | L7 | Independently verify acceptance, delivery and recovery evidence for both contracts. Retain the rollout's draft acceptance route and require verified source inclusion for completion. |
| W1 | Lifecycle · `local-wave-source` (#510) | — | Preserve the published prefix, reconcile schema 7 amendments, refuse malformed and excessive plans, test interrupted sealing and refresh the fingerprint. Requalify and verify inclusion. S1 registered `LOCAL-WAVE-SOURCE-001-R1` as active. |
| W2 | Lifecycle · `pr-delivery-defaults` | W1 | Test the selected destination, PR text, draft flag and stop point for protected, publication-only, draft and local choices. Preserve native requirements. |
| W3 | Lifecycle · `local-wave-composition` | W1, W2 | Prove ordered, exclusive Worktrunk composition from one clone with separate checkouts and an exact retained candidate at each position. |
| W4 | Lifecycle and Validation · `wave-evidence-admission` | W1, W3 | Verify the versioned decision interface, changed dependencies and rejection of stale, untrusted and incomplete proof. Use controlled inputs before producer qualification. |
| W5 | Lifecycle · `wave-publication` | W2, W3, W4 | Combined pre-PR validation, zero member pushes, one ready PR per cohesive wave, native readback after a lost acknowledgement. Prove the source path before live use. |
| W6 | Distribution · `wave-linux-rollout` | W5, A4, V4 | Verify the qualified producer, protected turn and managed run. Qualify the selected feature and repository policy on both roles under their own scoped previews, rollback and activation checks. |
| W7 | Lifecycle · `wave-protected-landing` (#452) | W6, G3 | Verify the combined candidate at its protected turn, inclusion for each frozen member, current checks, post-merge readback and one authorized completion per member. |
| V1 | Continuous Validation · scheduled matrix legacy record | — | **Preserve record; #524 satisfies for V5.** Leave `SCHEDULED-MATRIX-001` and its worktree untouched and non-blocking; do not extend `cycle-retire`. PR #524 at `1ffc0a81` supersedes the legacy 3.12–3.15 matrix and retains the single required `test (3.14)` check from app `15368`. |
| V2 | Continuous Validation · `dagger-ci-parity` | — | #534 delivered source. Prove complete allocated-byte accounting and peak bounds before heavy runs. Verify aggregate/full coverage, supported Python versions, hosted AMD64, RHEL, systemd, audit, matched selection, telemetry and committed-shard handoff. |
| V3 | Continuous Validation · `dagger-ci-publication` | V2 | #536 delivered source outside the proposed pilot. Bind immutable executions to actual candidate inputs, producer and attempt. Demonstrate whole-wave and selective reuse against cold execution, including #513's remote proof contract. Keep the separate pilot requirements at G3. |
| V4 | Lifecycle and Validation · `dagger-ci-status-consumption` | V3 | #539 delivered source. Independently verify a fresh complete decision for each candidate. Execute changed and unproven obligations. Retain the single required `test (3.14)` app `15368` context and its producer after #524; do not restore the four retired partition contexts or push-main test rerun. |
| V5 | Lifecycle and Validation · `dagger-ci-cutover` (#453) | V1 via #524, V4 | Prove fallback, rollback and effective policy before the reviewed cutover. Confirm native verification, the single required `test (3.14)` app `15368` policy after #524 (`1ffc0a81`), and retained security, audit, hosted and current-base obligations. No push-main test rerun or retired partition context is restored. |
| C1 | Consumer Toolchain · wave evidence | — | Match immutable per-test branch coverage, input closure, attempts, producer and obligation coverage to a cold run. |
| C2 | Consumer platform · wave dispatch | — | Prove trusted bootstrap, isolated worker identity, bounded job and export, separate readers and writers, no ambient credentials. |
| C3 | Consumer Toolchain · wave gate | C1, C2, W3 | Agree the shared evidence interface with V3. Verify an authorized real execution, #513 proof consumption, actual target and policy, independent readback, fallback and rollback. Retain local CI and platform ownership. |
| G1 | Lifecycle · `github-qualification-source` (#506) | — | Preserve the publication-only history of `GITHUB-QUALIFICATION-SOURCE-002` and its predecessor. Independently verify the corrected source and inclusion under the owning delivery procedure. |
| G2 | Distribution and Lifecycle · GitHub pilot preparation | G1 | Verify disabled paired installation, inert role separation, encrypted custody, schema 7 recipe, rollback, revocation and replacement. Bind the actual installation before enrollment. Before pilot activation, require A4, requalify the installed generation and verify native rejection of concurrent base movement. |
| G3 | Lifecycle · `github-auto-qualification` | G2, A4, V4, approved dependent pair | Held for a [revised pilot decision](#how-does-one-review-work). Independently verify writer separation, provider refusal of concurrent base movement at submission, ordinary merge commits, exactly one first launch of the second after controlled recovery and both post-merge outcomes. |
| T5 | Tracker Discovery · `ready-merge-delivery` | G3 | Consume installed ready-delivery and acceptance evidence under INT-019. Publication leaves a pending outcome open. No Build registration for this decision. |
| T6 | Tracker · `jira-pilot` | T5 | Verify the named pilot's workflow mapping, lineage, bounded reversible writes, lossless readback and recovery. |
| T7 | Tracker · `github-issues` | T6 | Verify the named GitHub Issues pilot with its own authorization and outcome mapping. |
| T8 | Tracker · `forgejo-issues` | T7 | Verify the named Forgejo Issues pilot independently, including recovery and final readback. |

**Text Equivalent.** A1, L1, W1, V1, V2, C1, C2 and G1 can be investigated
independently; A2 is deferred with `review_unavailable` and is not a
prerequisite. The [moving-base owner](../dbsctr-moving-base/README.md) joins
target-turn at A4; #533 contains the three Omarchy source controls under D8.
Resolve delivery correspondence before the [existing rollout](LINUX-WORKER-ROLLOUT.md)
runs L2–L8. S1's delivery manifest (INT-166) orders W1 → W2 → W3 → W4 → W5.
W6 also requires A4 and V4; W7 waits for W6 and G3. C3 requires C1, C2
and W3. V1's legacy record is preserved and PR #524
(`1ffc0a81`) satisfies V1 for V5. Installed GitHub outcomes unlock tracker
Waves 5–8 in order. Finish only when every row, including terminal rows
C3, L8, T8, V5 and W7, has independently verified owner evidence and all
effects are settled. A newly discovered prerequisite holds the affected
work for review; it cannot grow the selection automatically.

## How does one review work?

**INT-074–075.** Present the committed selection, its digest, source and
owner manifest revisions, actual repositories and targets, ordered members,
dependencies, deliverables, risks, writable paths, shared resources, routes,
test obligations, repair budget, pilot limits and stop conditions. Keep
private bindings in the originating review. For each member identify whether
it is new, a continuation, a follow-up or an existing publication requiring
explicit adoption. Preserve the recorded publication, branch, approval and
receipt history. A later head is eligible only after fresh correspondence
and authorization. Never register a checkpoint as an extra implementation.

| Boundary | Granted only within a verified selection | Refusal or recovery |
| --- | --- | --- |
| Operator to primary | One versioned decision may enumerate registration, local work, receipts, CI, source push, PR creation/update, clean refresh, ordinary merge, verified completion and separately identified live effects. | Missing binding, unsupported route or material change holds that portion. Group only the missing decisions here. A review of scope cannot stand in for a required native proof. |
| Primary to execution owners | Use the existing [worker policy](WORKER-EXECUTION.md). A4 defaults to supervised sequential execution. A second simultaneous worker requires terminal consent for one displayed wave and current native permissions. | Preserve narrower selections and historical grants. No terminal simulation, fabricated provenance, automatic fallback to draft or permission bypass. |
| Lifecycle to Git and provider | Only reviewed code-only edges may use a validated local result. Delivery edges require independently verified `DELIVERED` evidence. Confirm one current tracker turn and recheck native protections immediately before submission. | Recheck the actual base, exact authorized head, ordered parents and tested tree. Hold a stale turn, wrong actor, known defect or missing check. After merge verify the push run before writing completion. |
| Operators to live owners | Name exact managed deltas, credential references, pilot targets, test records, cost ceiling and reversal plan before the effect, including any triggering push. | Unpriced expansion, missing target or unknown downstream effects require a new decision. Keep known private values out of messages, source and logs. |

**Text Equivalent.** The proof flows from the operator through the applicable
native owner to each effect. The coordinator checks evidence and orders work.
Each writer enforces scope locally. Use the [existing handoffs](SESSION-COORDINATION.md#handoff-to-the-other-owners)
and the owning repository's committed profile and applicability plan. For
each Build, require the six kernel gates, Review/Integrate and Maintain/Retire;
include Deploy and Operate for live effects and Release for a published
artifact. Verify exclusions in the owning plan. Missing plans or evidence
hold the relevant action. No gate exceptions are selected.

**GitHub pilot held.** The proposed V3 → V4 pair required two unstarted
members after V2, G2 and A4. Publication merged in #536 (`035c41bf`) and
status consumption in #539 (`96886368`) before A4. Verify their source
outcomes separately. Neither can now prove first launch after controller
recovery. Preserve those cycles and hold G3 and its dependants for an
explicit pilot decision. Retain the original review and its launch limits.
G2 and A4 govern pilot activation. Keep S3's V2 → V3 → V4 operational
proof separate from S2's first-launch proof.

Assess existing pairs read-only in this conversation with S2 retaining
pilot ownership. W2 → W3 and W3 → W4 are **candidates only**. Both members
must be ready, unstarted and genuinely dependent within one Initiative.
They are currently captured. Check the owning manifest, prior launches,
shared writer order, exact plans, waiting validation, installed generation
and current protection. Reject a pair that depends on its own pilot outcome.
Flag a viable pair before either first launch; assessment reserves nothing.
Only an explicit revised decision can select the pair and bind its effects.
The second member waits for verified delivery of the first and controlled
controller recovery. If neither qualifies, keep G3 held. Never replay a
launch, silently substitute a pair or invent test deliverables.

Existing overlaps such as #457 retain custody without entering this selection.
Exclude the parked local worker proof, deferred child writers, tracker
Wave 9, unrelated open cycles and new feature work.

## What does each tick do?

**INT-076–077.** Keep the original OpenCode automation paused at DBSCTR
preflight. Only an explicit continuation can resume it. Do not replace it.
When active it addresses the original primary. Each turn starts by checking
the selection, any stop or revocation, owner identities, pending requests,
current claims, evidence and actual targets. Use private references for
progress. The existing cycle records, integration ledger and native provider
observations remain authoritative.

| Observation | Next action |
| --- | --- |
| Discovery pending | Gather evidence and prepare one review. No new implementation, registration, grant, deployment or provider write. |
| Work can advance | Check every five minutes while active. Reuse verified owners and follow the writer order below. New implementation sessions require the exact Build route. Keep the sequential option. |
| Competing claims | Serialize lifecycle CLI, benchmark, fixtures, shared documents, generated outputs, CI resources and target turns across hosts. Keep exclusive checkouts. No takeover based on age or silence. |
| One failed gate | Stop its owner and transitive dependants. Continue proven disjoint work. Permit at most one attributable in-scope post-publication repair per delivery under its owner; explicit zero prevails. Reserve before editing. Recheck the affected union and actual candidate. |
| Missing response or stale state | Read back the original effect before proceeding. No duplicate dispatch, replacement session, merge or receipt. A new head, restart or worker change never resets the repair count. Clean refresh and readback consume no repair. |
| Only external events can advance work | Recheck after thirty minutes. Leave running CI and owners undisturbed. Re-evaluate when new evidence arrives. |
| Only operator decisions remain | Send one grouped request here, pause the timer and retain the exact state. Reconcile the answer and resume only the same selection. |
| Verified completion | Confirm all outcomes, settled claims and no unaccounted writes. Send one final evidence summary and turn the automation off permanently. A hold or elapsed time cannot count as completion. |

**Text Equivalent.** A tick observes first. Direct `/synthetic` handoffs
carry bounded information without waking the recipient. Verify the stored
payload. Only a separately approved status request may wake a verified
recipient once and collect a correlated answer. Keep fork contacts
status-only. Use [qualified managed transport](SESSION-COORDINATION.md#direct-and-managed-messages)
for assignments. A busy or changed route waits for verification. Prevent
overlapping turns, recheck before any effect and report only decisions,
verified wave milestones and the final result.

**INT-078.** Use existing approved resources and at most one expensive
execution. Apply the [storage and parity constraints](SESSION-COORDINATION.md#local-dagger-evidence-for-dotfiles-ai).
Require [independent credential custody](../../specs/dotfiles_ai_distribution/features/integration-coordinator-rollout.md#personal-github-pilot-custody).
Live pilot records must be minimal, reversible and confined to verified
non-production targets. No new IAM, protection changes, production data
mutation, unrelated board operations, forced updates, cleanup, system
restart or restart of running OpenCode. Preserve sessions, edits, evidence,
branches, worktrees and preimages. An installed but inactive feature waits
for a legitimate start and independent observation.

## Delegation Handoff

**INT-080–081 · What can start after the pause?** Keep the primary in
charge of Discovery, independent verification, lifecycle commands, Gate
Commits and separately authorized pushes and merges for its work. Check
the original cycle and pending effects before continuing. Preflight stops
before approval, amendment, registration, messages or dispatch.

| Task and prerequisite | Owner and permitted scope | Return and stop |
| --- | --- | --- |
| A4 evidence after explicit continuation and confirmation of effective authority | One Sol implementation session. Start with the [evidence handoff](../dbsctr-moving-base/QUALIFICATION.md#managed-run-evidence-handoff). Use isolated test state. Only an approved correction may touch [A4 source and tests](../dbsctr-moving-base/COORDINATION.md#what-does-build-own). | Return attributable results or the precise blocker. Preserve failures. No changes to trust checks or effective scope. |
| A4 technical review once candidate inputs are fixed | A different Sol implementation reviewer, read-only on the same candidate. Review disjoint evidence during testing only if overlap is authorized; reconcile final results before acceptance. | Report changed inputs, coverage gaps and findings independently. Only the primary records gate results. |
| L1, D8, #533 and A5 preparation alongside A4 | Original primary only. Read source and retained evidence; keep the Linux review separate. | Record the source owner's required resolution or hold. No host changes. |
| A5 after verified A4, fresh readiness and approval | One Sol implementation session for [Swarm projection and tests](../dbsctr-moving-base/OPENCODE.md#acceptance). Keep controller writes and deployment out of scope. | Return consistent-generation and zero-effect evidence for independent review. |
| L2 after L1, A4 and verified #533; L3 also needs A5 | Use the existing [rollout owner and permitted documents, runbook and tests](LINUX-WORKER-ROLLOUT.md#remediation-dag-and-backlog). Sol implements approved fixtures. Keep the assessor independent. | Return isolated rehearsal, pin, drift, paired preimage and rollback evidence. Hold live steps for exact authority. L4 → L5 → L6 → L7 → L8 in order. |

**Text Equivalent.** Only implementation, fixes, testing, evidence collection
and independent technical review can go to new Build workers. Verify native
`build`, `openai/gpt-6.2-sol#medium`, checkout, role and permissions before
dispatch. No model fallback. A denied tool or unavailable route returns a
blocker. Give each worker one outcome, exact allowed and excluded paths,
test selection, resource claims and stop condition. A fork acquires no
grant. Follow the [wave decision](../dbsctr-moving-base/COORDINATION.md#which-decision-permits-a-second-writer)
and serial registration rules. Supervised helper results cannot qualify
managed concurrency.

**Writer order.** Serialize `dot_local/bin/executable_dbsctrctl`,
`dot_local/share/dotfiles-ai/dbsctrctl_core.py`,
`tests/benchmarks/fixtures/cli_workloads.json`, coordinator interfaces
and overlapping tests and documents. After A4 releases these resources,
prefer S2's G1 over S1's W1 if both are ready. W1 may
proceed if G1 is blocked. Keep priority for disjoint A5 work. Verify actual
claims before each handoff, including generated outputs, the one expensive
execution and the protected target turn. Never overlap writers on shared
resources, even across checkouts.

**Return once.** Provide the revision/tree, tested inputs, command, toolchain,
environment, result, gaps and private evidence reference. Diagnose a failure
before retrying. An unchanged failure with no new evidence goes back to
this primary. Reuse results only where the evidence owner proves applicability.
Report delivered count over reviewed count, changed blockers and the next
decision. Keep publication, verified merge, installation and live proof
distinct. Route CI feedback to the original writer within the repair limit.

## Visual Evidence

The coordination owner updates the tables and their text equivalents when
the membership, runtime capabilities or trust boundaries change.

| Concern | Decision |
| --- | --- |
| Boundary | required: review boundary, owner map and effect-owner table |
| Interaction | required: observation and next-action table and delegation handoff |
| State | required: holds, recovery, pause and verified stop in the tick table |
| Data/trust | required: direction, authorized effects and denial in the review table |
| Schema | not_applicable: existing manifests, cycles, grants and native ledgers own persistence |
| Dependency/deployment | required: closed checkpoint and predecessor table |
| Quantitative | not_applicable: no measured benefit or forecast; timing and storage limits are policy |
