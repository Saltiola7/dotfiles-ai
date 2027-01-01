# Reconcile engineering tickets by outcome

Owner: DBSCTR Lifecycle. This extends [engineering ticket upkeep](engineering-ticket-upkeep.md).
The [Initiative](../../../initiatives/engineering-ticket-reconciliation/README.md)
separates the offline decision contract from later provider effects.

## Domain

An operator should be able to review what a sprint delivered without rebuilding
the backlog from two weeks of commits. A **Story** covers an independently
reportable outcome. A **slice** is a delivery boundary, and a **cycle** is one
attempt at delivery. Neither implies a new Story.

Discovery proposes the outcome, grouping, acceptance criteria and estimate
alongside the implementation plan. Default to one Story for an Initiative,
with a generated backlog of its slices. Group a large Initiative into several
Stories when outcomes can be accepted and reported independently. Show which
slices each covers. Do not group unrelated work to fit a points limit.

Use a stable `work_id` per approved outcome within a consumer and verified
issue destination. It survives new attempts, rewritten titles, base refreshes
and sprint moves. A split or separate follow-up gets a distinct identity and
a predecessor link. Lineage is not a dependency or a parent-child hierarchy.
An optional parent rolls up outcomes without counting their work or points twice.
It is not required to manage a backlog.

Committed specifications and Initiative artifacts own scope. Cycle Records,
gate evidence, changelogs and verified delivery proofs establish progress.
Native issues own their records; boards own allocation. Neither tracker state
nor a proposal can satisfy a gate. A historical manifest `tickets` array is
not authority. No PM Kernel store or second hand-maintained backlog is needed.

## Offline decision contract

`offline-reconciliation` consumes bounded, already projected synthetic facts.
It must work with the same inputs for Jira, GitHub and Forgejo, without opening
a checkout, database, network connection, credential store or tracker client.
Reuse the existing declaration, work scope, coverage and rendering concepts;
keep the planner outside the mutating `Coordinator` path.

| Input | Required meaning |
|---|---|
| Binding | Explicit opt-in, one matched consumer and verified issue target, approved scope and managed fields. Planning authority is independent. |
| Work | Stable identity, approved outcome and slice membership or standalone launch, opt-out, predecessor if any, pinned source revision and Story projection. |
| Progress | Attributed cycles and evidence per outcome, outstanding required merges and follow-ups, independent acceptance, rejection, and reporting period. Unknown is distinct from false. |
| Inventory | All-state coverage of the approved scope, including overlaps; completeness, exact and plausible matches, approved native binding, revision, terminal history, managed-field snapshot and any outstanding intent. |
| Refinement | Optional sprint boundary, attributable Git changes and accepted versus remaining scope. Estimates are proposals, never allocation inputs by implication. |

Return at most one decision per `(consumer, destination, work_id)`, sorted by
that key. Each carries an action, reason, relevant issue or predecessor reference,
evidence references and, where applicable, desired status and managed-field
differences. A split is **one** proposal with two disjoint scopes. Reports
need no raw issue payloads or credentials. Identical facts, including reordered
or duplicated observations, produce the same decisions. Contradictory facts
hold the affected outcome. A plan is not a write request or durable receipt.

### Which ticket should change?

Apply these rules before projecting status. Initial enrollment and regular
sync use the same coverage test; there is no bulk adoption pass.

| Given | When | Decision |
|---|---|---|
| Disabled or opted-out work | Any event arrives | Skip without a lookup. Missing, mismatched or stale authority holds instead. |
| An unavailable provider or an uncertain prior effect | The result cannot be verified | Pending. Reconcile that intent first; even a later empty list cannot authorize replay. |
| Partial pagination, cross-target evidence, a missing pinned issue, conflicting assignments or multiple candidates | Coverage is evaluated | Hold with a reason. Never choose by title, issue age or search rank. |
| One plausible or exact existing issue without approved ownership | A match is found | Propose adoption for explicit Discovery mapping. No create or update; text similarity alone never binds an issue. |
| One approved open issue | Its approved scope progresses | Propose an update only for managed differences, otherwise no change. A new attempt or same-outcome correction normally stays here. |
| A complete gap for an approved Initiative group | The Initiative is approved | Propose one create in To Do, independently of sprint capacity. Each slice launch reuses that identity. |
| A complete gap for an enrolled standalone cycle | It starts under the approved automatic policy | Propose one create in In Progress unless explicitly opted out. No Initiative required. |
| A separate outcome is selected at launch, or new work follows closure | The new identity has complete coverage | Reuse its own approved open issue or propose a linked follow-up on a proven gap. Never edit or reopen the closed predecessor. |
| No new scope, including a late event for a closed Story | Old evidence is replayed | No change. Ambiguous closure or attribution holds; do not manufacture a follow-up. |

An unapproved change of scope returns to Discovery. Separate follow-ups go
through the same binding, coverage and pending-intent checks as first creates.
Name the predecessor on the new ticket; no reverse edit to history is required.
For example, if twelve slices contribute to one approved Story, the first
eleven landings can update its checklist but cannot close it. A correction
after closure gets its own identity. Replaying that correction finds the same
successor, not another new Story.

### What counts as Done?

Use the whole approved outcome. For an open Story, evaluate explicit rejection,
then complete acceptance, then outstanding work. A single cycle's last event
cannot override the other members.

| Evidence | Desired status | GitHub / Forgejo state |
|---|---|---|
| Approved, not started | To Do | Open |
| Work underway, active correction, or unfinished implementation even if a sibling merged | In Progress | Open |
| Implementation submitted or finalizing; review, merge or acceptance verification outstanding | In Review | Open |
| Every required merge and delivery proof verified, acceptance criteria met, required evidence complete and no pending same-ticket follow-up | Done | Closed |
| The approved outcome is explicitly rejected | Won't Do | Closed |

**Text Equivalent:** Planned, active and reviewing outcomes stay open. Only
accepted delivery or explicit rejection closes them. The lifecycle maintainer
updates this table whenever the outcome rules change.

Retiring a cycle does not reject its Story. Rejecting one slice of a larger
Story requires reassessing its remaining scope; it cannot cancel siblings.
Keep an unresolved started Story open. Neither a failed check nor an external
impediment produces a Blocked transition. Only the operator declares impediments.
An open Story's managed status converges to the lifecycle state on the next
guarded sync; leave human notes and unrelated labels alone.

Publication is not completion. Use the [verified merge contract](draft-merge-completion.md)
and the applicable provider's delivery proof. Supervised verified-merge proofs
satisfy delivery accounting for visibility indexing and single-Story pilot
qualification; unattended Auto ready-PR outcome consumption waits separately on
`ready-merge-delivery`. A merged PR can be one checkpoint among many. A closed
unmerged PR, publication-only legacy completion or merge without source
correspondence does not prove delivery. Keep a known immediate follow-up open;
after closure, new scope always starts a new record.

### Visibility-first status index and rollout focus

Before automatic GitHub issue mutations are enabled on `dotfiles-ai`, DBSCTR
may project a deterministic, dated status-index comment for the canonical
tracker issue (`#450`) covering current and unfinished outcomes: existing
canonical outcome issues (`#450`–`#454`, preserving closed `#451`) and grouped
uncovered unfinished work. Status-index projection never rewrites original
issue descriptions, never adopts or mutates synthetic smoke `#439`, never
performs retrospective historical ticket creation for settled past work, and
enforces single-active-outcome focus by default while exposing parked/blocked
outcomes, concrete blockers, next steps and verified PR links.

After GitHub visibility and write qualification are usable, the approved Jira
consumer rollout starts with **one existing mapped Story** followed through
verified delivery (with shared-terminal resolution support aligned across
readback and guarded upkeep) before expanding to other active work.

### Sprint refinement

Compare the selected period's attributed Git and PR evidence with all statuses
in the approved inventory. Treat older evidence as baseline. Distinguish sprint
membership, merge, acceptance and closure dates. Count a contribution once
across rollups and specific Stories. For an uncovered change outside DBSCTR,
propose a missing Story for review; never create one solely from Git history.
If coverage or attribution is uncertain, report the gap.

At a sprint boundary:

* **Some independently accepted outcomes:** propose a split. Show the accepted
  scope, its evidence and the linked remainder. Only after approval can the
  narrower original close against its own criteria. Verify the remainder's
  mapping before closure so nothing disappears or gets reported twice.
* **None delivered:** propose carrying the same open Story forward. No new key.
* **All delivered:** apply the Done rule. An unknown acceptance result holds
  the decision; a count of merged slices is not an acceptance test.

For the Jira pilot the smallest estimate is 0.5 points. The eight-point limit
applies per contributor per sprint, not to the backlog. A later allocation
must deduplicate existing and proposed work, recheck the full resulting total
and hold on unknown capacity or a total above eight. No sprint, point or
assignment change follows from a grouping, split or carry proposal.

## Later integration contracts

### Enrollment and projection

Use the [repository declaration and approval binding](engineering-ticket-upkeep.md#offline-declaration-and-approval-binding).
The committed root reference and declaration, machine opt-in, exact observed
origin and verified native target must agree with separate Discovery authority.
Approve the standalone policy explicitly at enrollment. Keep project IDs,
private mappings and provider evidence in the consumer's own boundary.
No provider or repository fallback. Issue authority never implies board access.

Render the [Story template](../../../../dot_agents/skills/jira-ticket/references/issue-types.md#story)
on all providers: plain outcome title, context, optional user outcome,
observable acceptance criteria, evidence and constraints. Generate slice
progress from pinned facts. Retain deviations and distinguish delivered work
from intent. Follow [sprint refinement](../../../../dot_agents/skills/sprint-ticket-refinement/SKILL.md)
for attribution. These are content standards, not calls to skills or grants
to publish. Title updates require ownership beyond creation.

Jira uses native Story and approved workflow transitions. GitHub and Forgejo
use `kind/story`, exactly one declared lifecycle label and the open/closed
mapping above. No title prefix or project columns. Preserve other labels.
As part of Done, append one [completion summary](../../../../dot_agents/skills/jira-ticket/references/completion.md)
covering delivery, validation, deviations, risks and follow-up. Bind it to the
outcome and completion proof. Verify the comment before closing. Reconcile
a lost response before posting again; never backfill a closed ticket.
Missing evidence keeps the Story open. Status, labels, links and append-only
comments require explicit capabilities; the current offline writer grants none.

### Verified convergence

For explicitly owned fields, prefer a provider precondition where supported.
Otherwise the approved guarantee is convergence, not exclusion of concurrent
edits. Re-read identity, open state, authority and managed fields immediately
before dispatch. Replan on drift. Journal intent before each effect, send only
the owned change, read it back and compare. Report observed conflicts. A later
fresh sync may replace a competing managed edit. If the provider cannot
preserve unrelated fields, represent the content faithfully or verify the
result, hold or retain the uncertain effect. Never replace an entire shared
label set from a stale read.

Serialize overlapping work through one durable owner. On outage, retain
pending work locally and reconcile from fresh evidence after recovery. An
unverified create, link, transition or comment never receives blind retries.
Preserve the existing separately approved Jira fallback rules. A tracker
failure cannot reverse a successful gate or prevent unrelated delivery.
Each provider must prove recovery, competing edits, preservation and readback
in an authorized sandbox before live writes.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary and data/trust | required: flow below distinguishes approved facts, proposals and effects |
| Interaction | required: ordered dispatch and verification path below |
| State | required: outcome status table above |
| Schema | not_applicable: the planner persists nothing; input and decision tables define the boundary |
| Dependency/deployment | not_applicable: no runtime ships in this slice; the Initiative owns rollout dependencies |
| Quantitative | not_applicable: capacity is a policy limit, not a measured comparison |

**Where does the offline planner stop?**

```mermaid
flowchart LR
    accTitle: Ticket proposal and later execution
    accDescr: Approved work, delivery facts and coverage enter the offline planner. Only a separately qualified writer can act after a new read and durable intent.
    A[Approved outcome and delivery facts] --> P[Offline planner]
    I[Scoped inventory and pending facts] --> P
    P --> R[Proposal or reason to wait]
    R -. separate admission .-> W[Recheck binding and fresh state]
    W --> J[Record intent]
    J --> T[Apply owned change]
    T --> V[Verify native readback]
    V -->|uncertain| I
```

**Text Equivalent:** The planner stops at a decision from approved work and
inventory. Later admission requires a fresh binding and state check, durable
intent, a narrow effect and native readback. Uncertainty feeds the next
reconciliation. The lifecycle maintainer updates this diagram with changes
to the decision and convergence rules in this feature.
