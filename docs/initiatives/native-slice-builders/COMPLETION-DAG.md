# Worker, validation and delivery completion plan

**Discovery selection 1 · INT-074–078 · critical risk.** One operator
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

## Coordinator and owner map

| Owner | Checkpoints and boundaries |
| --- | --- |
| Coordinator (this primary) | Owns A2–A5, L1–L8 and this coordination record. A2 `review-proof` is deferred with `review_unavailable`; A3 `target-turn` is ready after delivered `ordinary-launch`; A4 `managed-run` depends only on A3; A5 `swarm-view` follows A4 before L3 and `linux-qualification`. `target-turn` owns the shared-CLI boundary of `dot_local/bin/executable_dbsctrctl` and its #525 (`183bc33c`) split core `dot_local/share/dotfiles-ai/dbsctrctl_core.py`, with the benchmark and CLI tests. `linux-rollout-source` is the ready Distribution prerequisite for the rollout under D8 and is disjoint from `target-turn`, `executable_dbsctrctl` and `dbsctrctl_core.py`. |
| S1 | Owns W1–W7 and C1–C3. W1 `local-wave-source` is registered active as `LOCAL-WAVE-SOURCE-001-R1`; serialize shared `executable_dbsctrctl` edits with target-turn. |
| S2 | Owns G1–G3 and T5–T8. G1 `github-qualification-source` is completed as `GITHUB-QUALIFICATION-SOURCE-002`; preserve completed `GITHUB-QUALIFICATION-SOURCE-001`. |
| S3 | Owns V1–V5. Preserve V1 `SCHEDULED-MATRIX-001` legacy active record/worktree untouched and non-blocking; PR #524 (`1ffc0a81`) supersedes the legacy matrix and satisfies V1 for V5. |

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
| A4 | Lifecycle · `managed-run` (#454) | A3 | Qualify sequential supervised execution and terminal-consented multi-worker `BEGIN`, `discovery-approval` and `draft-worker-batch` with disjoint claims, recovery, missing-coordinator exit 3 and one terminal result per dispatch. A2 is deferred and not a prerequisite. |
| A5 | OpenCode · `swarm-view` | A4 | Capture the optional read-only projection and grouped decisions against the controller before L3 and `linux-qualification`. Exercise stale and missing sessions. No write, dispatch or approval rights in the view. |
| L1 | Distribution, OpenCode and Codex · 9A preparation | — | On Omarchy only, map scoped updates, actual service permissions, generated outputs and managed drift. Establish ownership of exclusions and the canary recovery gaps. The three missing source controls live in the ready `linux-rollout-source` slice before L2–L8. |
| L2 | Distribution · renewed 9A and 9B | L1, A4, `linux-rollout-source` | Pin the delivered `linux-rollout-source` and `managed-run` admission source on Omarchy. Recheck scope and rehearse the role with and without the optional provider, restrictive umask, preview-safe state DB, second apply, partial failure and intervening edits. Preserve unmanaged entries. Hold RHEL rehearsal until IAP SSH authentication is restored. |
| L3 | Distribution · 9C | L2, A5 | Reconcile the existing rollout cycle and complete approved document closure on Omarchy. Require one merged generation including the prerequisite source, admission and visibility. Repeat 9A–9B on a changed pin. Verify matching Gate Commit, independent assessment, paired previews, preimages, rollback and deployment authority. |
| L4 | Distribution · 10 | L3 | Apply only the reviewed Omarchy delta and compare actual files, modes, ownership and policy with preview. Stop on drift. |
| L5 | Distribution · 11 | L4 | Hold until RHEL IAP SSH authentication is restored (currently exit 255), then verify the same revision and bounded apply on RHEL after Omarchy verification. |
| L6 | OpenCode and Distribution · 12 | L5 | Hold until RHEL IAP auth is restored; then verify loaded agents, routes, permissions, relay and Swarm home open/reuse/hold on both hosts. If the generation changes, repeat affected preview, assessment and deployment checks. |
| L7 | Distribution · 13 | L6 | After RHEL IAP restoration, observe two distinct useful concurrent workers, exclusive checkouts, matching cycles, one terminal result each and independent recovery after conversation closure without replay. |
| L8 | Distribution · 14 and `linux-qualification` | L7 | After RHEL IAP restoration, independently verify acceptance, delivery and recovery evidence for both contracts. Retain the rollout's draft acceptance route and require verified source inclusion for completion. |
| W1 | Lifecycle · `local-wave-source` (#510) | — | Preserve the published prefix, reconcile schema 7 amendments, refuse malformed and excessive plans, test interrupted sealing and refresh the fingerprint. Requalify and verify inclusion. S1 registered `LOCAL-WAVE-SOURCE-001-R1` as active. |
| W2 | Lifecycle · `pr-delivery-defaults` | W1 | Test the selected destination, PR text, draft flag and stop point for protected, publication-only, draft and local choices. Preserve native requirements. |
| W3 | Lifecycle · `local-wave-composition` | W1 | Prove ordered, exclusive Worktrunk composition from one clone with separate checkouts and an exact retained candidate at each position. |
| W4 | Lifecycle and Validation · `wave-evidence-admission` | W1 | Verify the versioned decision interface, changed dependencies and rejection of stale, untrusted and incomplete proof. Use controlled inputs before producer qualification. |
| W5 | Lifecycle · `wave-publication` | W2, W3, W4 | Combined pre-PR validation, zero member pushes, one ready PR per cohesive wave, native readback after a lost acknowledgement. Prove the source path before live use. |
| W6 | Distribution · `wave-linux-rollout` | W5, A4, V4 | Verify the qualified producer, protected turn and managed run. Qualify the selected feature and repository policy on both roles under their own scoped previews, rollback and activation checks. |
| W7 | Lifecycle · `wave-protected-landing` (#452) | W6, G3 | Verify the combined candidate at its protected turn, inclusion for each frozen member, current checks, post-merge readback and one authorized completion per member. |
| V1 | Continuous Validation · scheduled matrix legacy record | — | **Preserve record; #524 satisfies for V5.** Leave `SCHEDULED-MATRIX-001` and its worktree untouched and non-blocking; do not extend `cycle-retire`. PR #524 merged at `1ffc0a81` supersedes the legacy 3.12–3.15 matrix and single required `test (3.14)` app `15368` policy; record the completed supersession for V5. |
| V2 | Continuous Validation · `dagger-ci-parity` | — | Prove complete allocated-byte accounting and peak bounds before heavy runs. Verify aggregate/full coverage, supported Python versions, hosted AMD64, RHEL, systemd, audit, matched selection, telemetry and committed-shard handoff. |
| V3 | Continuous Validation · `dagger-ci-publication` | V2, G2, A4 | First pilot member. Verify exact two-slice authorization before launch. Bind immutable executions to actual candidate inputs, producer and attempt. Demonstrate whole-wave and selective reuse against cold execution, including #513's remote proof contract. |
| V4 | Lifecycle and Validation · `dagger-ci-status-consumption` | V3 | Independently verify a fresh complete decision for each candidate. Execute changed and unproven obligations. Retain the single required `test (3.14)` app `15368` context and its producer after #524; do not restore the four retired partition contexts or push-main test rerun. |
| V5 | Lifecycle and Validation · `dagger-ci-cutover` (#453) | V1 via #524, V4 | Prove fallback, rollback and effective policy before the reviewed cutover. Confirm native verification, the single required `test (3.14)` app `15368` policy after #524 (`1ffc0a81`), and retained security, audit, hosted and current-base obligations. No push-main test rerun or retired partition context is restored. |
| C1 | Consumer Toolchain · wave evidence | — | Match immutable per-test branch coverage, input closure, attempts, producer and obligation coverage to a cold run. |
| C2 | Consumer platform · wave dispatch | — | Prove trusted bootstrap, isolated worker identity, bounded job and export, separate readers and writers, no ambient credentials. |
| C3 | Consumer Toolchain · wave gate | C1, C2, W3 | Agree the shared evidence interface with V3. Verify an authorized real execution, #513 proof consumption, actual target and policy, independent readback, fallback and rollback. Retain local CI and platform ownership. |
| G1 | Lifecycle · `github-qualification-source` (#506) | — | Completed as `GITHUB-QUALIFICATION-SOURCE-002` on the completed publication-only history and adopted #506 draft; preserve prior cycles. |
| G2 | Distribution and Lifecycle · GitHub pilot preparation | G1 | Verify disabled paired installation, inert role separation, encrypted custody, schema 7 recipe, rollback, revocation and replacement. Bind the actual installation before enrollment. Before pilot activation, require A4, requalify the installed generation and verify native rejection of concurrent base movement. |
| G3 | Lifecycle · `github-auto-qualification` | V4 | Accept the pilot only after both real deliveries. Independently verify writer separation, provider refusal of concurrent base movement at submission, ordinary merge commits, exactly one first launch of the second after controlled recovery and both post-merge outcomes. |
| T5 | Tracker Discovery · `ready-merge-delivery` | G3 | Consume installed ready-delivery and acceptance evidence under INT-019. Publication leaves a pending outcome open. No Build registration for this decision. |
| T6 | Tracker · `jira-pilot` | T5 | Verify the named pilot's workflow mapping, lineage, bounded reversible writes, lossless readback and recovery. |
| T7 | Tracker · `github-issues` | T6 | Verify the named GitHub Issues pilot with its own authorization and outcome mapping. |
| T8 | Tracker · `forgejo-issues` | T7 | Verify the named Forgejo Issues pilot independently, including recovery and final readback. |

**Text Equivalent.** A1, L1, W1, V1, V2, C1, C2 and G1 can be investigated
independently; A2 is deferred with `review_unavailable` and is not a
prerequisite. The [moving-base owner](../dbsctr-moving-base/README.md) joins
target-turn at A4; the ready `linux-rollout-source` slice lands the three
Omarchy source prerequisites under D8 before the [existing rollout](LINUX-WORKER-ROLLOUT.md)
runs L2–L8. Shared Git joins three contracts before publication. Its live
landing consumes qualified validation and GitHub delivery. Consumer evidence
and dispatch join at C3. V1's legacy record is preserved and PR #524
(`1ffc0a81`) satisfies V1 for V5. Installed GitHub outcomes unlock tracker
Waves 5–8 in order. Finish only when every row, including independent terminal
rows, has owner evidence and all effects are settled. A newly discovered
prerequisite holds the affected work for review; it cannot grow the selection
automatically.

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
| Primary to execution owners | Prefer `reuse_discovery_approval = true`, `yolo = true`, `delivery_preference = "auto"` under [worker policy](WORKER-EXECUTION.md). Use the existing supported explicit route during bootstrap where permitted. | Preserve narrower selections and historical grants. No terminal simulation, fabricated provenance, automatic fallback to draft or permission bypass. |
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

The proposed GitHub pilot uses V3 → V4, an existing dependency within one
Initiative. Before either starts, check both remain unstarted, V2 has
delivered and the two exact scopes, plans and native grant are eligible.
For this pilot, G2 and A4 precede the first launch; G3 acceptance follows
V4. Do not wait for G3 acceptance to launch either member. Until qualified,
continue isolated preparation. If the pair cannot qualify or its reservation
would prevent other approved delivery, group the decision to release it.
Do not silently substitute a pair or invent test deliverables. Existing
overlaps such as #457 retain custody without entering this selection.
Exclude the parked local worker proof, deferred child writers, tracker
Wave 9, unrelated open cycles and new feature work.

## What does each tick do?

**INT-076–077.** One native OpenCode automation addresses the original
primary. Each turn starts by checking the selection, any stop or revocation,
owner identities, pending requests, current claims, evidence and actual
targets. Use private references for progress. The existing cycle records,
integration ledger and native provider observations remain authoritative.

| Observation | Next action |
| --- | --- |
| Discovery pending | Gather evidence and prepare one review. No new implementation, registration, grant, deployment or provider write. |
| Work can advance | Check every five minutes. Prefer the eligible step unlocking the most blocked work. Reuse verified owners. New sessions use `openai/gpt-6.2-sol` Medium with verified role, directory and permission. Keep the sequential option. |
| Competing claims | Serialize lifecycle CLI, benchmark, fixtures, shared documents, generated outputs, CI resources and target turns across hosts. Keep exclusive checkouts. No takeover based on age or silence. |
| One failed gate | Stop its owner and transitive dependants. Continue proven disjoint work. Permit at most one attributable in-scope post-publication repair per delivery under its owner; explicit zero prevails. Reserve before editing. Recheck the affected union and actual candidate. |
| Missing response or stale state | Read back the original effect before proceeding. No duplicate dispatch, replacement session, merge or receipt. A new head, restart or worker change never resets the repair count. Clean refresh and readback consume no repair. |
| Only external events can advance work | Recheck after thirty minutes. Leave running CI and owners undisturbed. Re-evaluate when new evidence arrives. |
| Only operator decisions remain | Send one grouped request here, pause the timer and retain the exact state. Reconcile the answer and resume only the same selection. |
| Verified completion | Confirm all outcomes, settled claims and no unaccounted writes. Send one final evidence summary and turn the automation off permanently. A hold or elapsed time cannot count as completion. |

**Text Equivalent.** A tick observes first. Direct `/synthetic` exchanges
carry bounded information only, one wake per distinct needed request and
verified recipient. Verify the stored payload and collect the correlated
answer. Keep fork contacts status-only. No managed dispatch via this
channel. Use [qualified managed transport](SESSION-COORDINATION.md#direct-and-managed-messages)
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

1. **Outcome, target, prerequisite evidence, writable paths and shared
   resources.** Assign A2–A5 and L1–L8 to this coordinator primary (A2
   deferred). `target-turn` has one Lifecycle writer: `executable_dbsctrctl`,
   the #525 (`183bc33c`) split core
   `dot_local/share/dotfiles-ai/dbsctrctl_core.py`,
   `integration_coordinator/{github.py,runtime.py,controller.py,operator.py}`,
   `tests/test_dbsctrctl.py`, `tests/benchmarks/fixtures/cli_workloads.json`,
   coordinator tests and the linked moving-base/lifecycle specs. It depends on
   delivered `ordinary-launch` and preserves #524 tested-tree/race proof.
   `linux-rollout-source` has one Distribution/OpenCode writer:
   `executable_swarm-home`, `executable_dotfiles-ai-update`,
   `private_dot_config/opencode/commands/swarm.md`, the relay project-binding
   modules, `tests/test_swarm_home.py`, `tests/test_session_relay.py`,
   `tests/test_rhel_target.py`, `tests/rhel_target_smoke.sh`, `docs/RHEL_INSTALL.md`,
   `docs/UPDATES.md` and the linked distribution/OpenCode specs. It excludes
   `executable_dbsctrctl`, `dbsctrctl_core.py`, the coordinator
   merge/accounting path and their shared fixtures. S1 owns W1–W7/C1–C3, S2
   owns G1–G3/T5–T8, S3 owns V1–V5; each owner supplies its own validation
   authority and private evidence.
2. **Ready groups and one writer per shared resource.** Ready now:
   `target-turn` and `linux-rollout-source` run in separate Omarchy checkouts;
   their source write sets are disjoint from `executable_dbsctrctl`,
   `dot_local/share/dotfiles-ai/dbsctrctl_core.py` (#525 `183bc33c`) and from
   each other. S1's active W1 and `target-turn` serialize shared
   `executable_dbsctrctl`/`dbsctrctl_core.py`, benchmark, fixture, changelog
   and coordinator writes. A3 (`target-turn`) then unlocks `managed-run`; A5
   follows
   `managed-run`; rollout L2–L4 follow L1, A4 and delivered
   `linux-rollout-source`. L5–L8 remain blocked until RHEL IAP SSH
   authentication is restored. No cycle or unknown owner is admitted.
3. **Separate sessions where independently useful.** Use separate qualified
   checkouts and owners for the disjoint ready slices; a fork inherits context
   but not a grant, checkout or reserved worktree. Preserve the existing
   serial-per-target limit; only disjoint claims may progress together.
4. **Match role to available tools.** Discovery/research helpers write only
   owned documentation; Build workers receive their exact checkout, owned and
   off-limits paths and test selection. A denied tool returns findings to the
   primary; do not retry through another tool and do not treat capability
   absence as a failed test. A2 stays deferred rather than assuming unavailable
   native proof.
5. **Return evidence.** Each writer returns the changed revision/tree,
   tested inputs, command, environment/toolchain, result, known omissions and
   private evidence reference. Reuse a qualified receipt only when policy
   proves it still applies; a changed input or local test success cannot
   replace required native CI/protection proof.
6. **Report delivered and pending counts.** Report delivered over reviewed
   slice count, each slice state, reason and next action. Preserve
   `SCHEDULED-MATRIX-001` untouched; count V1 satisfied for V5 through PR #524
   (`1ffc0a81`), G1 through completed `GITHUB-QUALIFICATION-SOURCE-002` and
   W1 through active `LOCAL-WAVE-SOURCE-001-R1`. Route CI feedback to its
   writer under the shared single-repair ceiling; never count a hold, draft,
   message or preview as verified inclusion.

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
