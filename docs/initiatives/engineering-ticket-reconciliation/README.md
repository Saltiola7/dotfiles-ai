# Engineering ticket reconciliation

DBSCTR verified four of eleven slices: `offline-reconciliation` in #469
(`55864921`), `enrollment-and-events` in #471 (`73e77baf`) including the
benchmark repair, [guarded upkeep](GUARDED-UPKEEP.md) in #474 (`09255100`)
and [tracker distribution](../../specs/dotfiles_ai_distribution/features/tracker-distribution.md)
in #476 (`e87b4564`). Both parts of the five-point managed-upkeep outcome
have landed. The supervised draft-to-merge path in #476 verified source
delivery. [Offline Jira Story content](#offline-jira-story-content) is ready
for Build preflight. The live pilot waits for that fix and separate ready PR
qualification.

[Manifest and dependencies](MANIFEST.json) · [Outcome contract](../../specs/dbsctr_v3_lifecycle/features/ticket-reconciliation.md) · [Jira content plan](JIRA-STORY-CONTENT.plan.json)

The operator currently reconstructs sprint outcomes from Git history and
manually aligns the backlog. Instead, propose Stories during planning, keep
them current as work lands, and use sprint refinement to find exceptions.
Success means a reviewer can identify each delivered outcome once, the
evidence for it and what remains, without tracing every implementation cycle.

## Contexts and consumer boundaries

| Home | Responsibility |
|---|---|
| [DBSCTR Lifecycle](../../specs/dbsctr_v3_lifecycle/PROFILE.md) in dotfiles-ai | Own the outcome mapping, planning decisions, post-lock events, issue adapters, journal and reporting. Consume verified delivery from the existing coordinator. |
| [Distribution](../../specs/dotfiles_ai_distribution/PROFILE.md) in dotfiles-ai | Own the default-off installation, host opt-in and declared Jira CLI. Follow [Product Intent](../../specs/dotfiles_ai_distribution/PRODUCT.md) for preview, activation, upgrades and rollback. |
| Each consumer repository | Own its root declaration, approved bindings and local evidence. The public coordinator carries roles and synthetic examples only. |

**Text Equivalent:** Lifecycle decides what belongs on a Story, Distribution
ships the tools, and consumers control destinations and data. The coordinator
updates this map with the manifest when responsibility changes.

Keep the existing rollout order: a GitHub-hosted consumer using Jira Stories,
then dotfiles-ai using GitHub Issues, then the private dotfiles consumer using
Forgejo Issues. The source forge does not select the tracker. Resolve the
private repository, instance, project, account and workflow in the corresponding
consumer only. No consumer enrollment is asserted here.

Use [existing upkeep](../../specs/dbsctr_v3_lifecycle/features/engineering-ticket-upkeep.md)
for declaration, approval, renderer, exact readback and interrupted-create
semantics. Its offline fixtures, isolated reads and loopback create candidates
do not prove comprehensive search or a live writer. Existing GitHub link/read
authority cannot adopt or mutate a ticket. There is no PM Kernel integration,
CI runner change or dependency on continuous validation being installed.

## Proposed Story grouping

These are planning estimates for review, not board assignments or point writes.
The supplied estimate covers the outcome, not each row of its slice backlog.
Re-estimate after provider qualification; unknown external effort stays visible.

| Outcome | Slice backlog | Initial estimate | Acceptance |
|---|---|---:|---|
| Preview the backlog from approved work | `offline-reconciliation`, `enrollment-and-events` | 3 | An operator can see what would change and why, including conflicts and missing work. |
| Keep an enrolled backlog current | `guarded-upkeep`, `tracker-distribution` | 5 | Replays, restarts and partial results preserve ownership and pending work; the host can opt out. |
| Report accepted delivery | `ready-merge-delivery` | Pending delivery-owner assessment | A published PR alone never closes work; review and repair retain ordinary protections. |
| Keep Jira Stories accurate through delivery | `jira-story-content`, `jira-pilot` | Estimate after workflow review | Generated progress survives native readback. Verify coverage, writes, lineage and recovery in the approved consumer. |
| Qualify each remaining destination | `github-issues`, `forgejo-issues` | Estimate separately per consumer | Each consumer accepts its own read, write, lineage and recovery proofs. No shared cross-consumer ticket. |

Allocation and production Jira fallback are later decisions. The table is
neither a request to populate a tracker nor the source of runtime mappings.

## Offline planner handoff: TICKET-RECONCILE-001

Method Revision 3.30. `dbsctr_v3_lifecycle`, elevated risk, Python and Security.
First slice: a deterministic read-only planner in
`private_dot_config/dotfiles-ai/engineering_ticket_upkeep/` with synthetic tests
under `tests/test_engineering_ticket_*.py`. Its input is projected facts, not
raw Git or tracker data. Its output is a proposal. Do not instantiate the
SQLite coordinator to preview work. No CLI, adapter, journal, skill, installer,
policy, enrollment, real issue, board or delivery changes in this slice.

One lifecycle writer owns the shared decision rules, tests and eventual
cycle changelog. Start with a failing test for many slices mapped to one Story
and a late follow-up after closure. Exercise the same contract for all three
providers. The rest of the first slice's acceptance matrix is:

| Given | When | Required observation |
|---|---|---|
| One approved group of many slices plus a standalone cycle | Approval, launch, opt-out and duplicate events arrive out of order | One proposed Story per distinct approved outcome, automatic standalone coverage unless opted out, stable order and no effects. |
| A pre-existing backlog | Search is complete, incomplete, ambiguous, mismatched or text-only | Update only an approved exact open match; distinguish proposed adoption, held ambiguity, no change, pending uncertainty and a proven gap. |
| A prior unconfirmed create | The issue is absent from a later scan | Pending, never a second create. |
| Active, retired, rejected and reviewing members | One of several required PRs merges | Preserve remaining scope; no Blocked inference, early Done or retirement-driven cancellation. |
| Verified delivery and acceptance | A correction is pending, explicitly separate, or starts after closure | Keep the original open for same-scope corrections; new linked work never rewrites a closed Story. |
| A reporting period with partial, zero, unknown or full acceptance | Refinement also finds untracked Git changes | Split, carry, hold or complete respectively. Propose uncovered work once, without backdating or double credit. |
| Disabled binding, stale evidence, a conflicting target or an unavailable provider | The planner is called | No lookup, mutation, fallback or gate decision. Other independently valid outcomes retain their decisions. |

The [applicability plan](RECONCILIATION.plan.json) binds the existing profile.
Domain, Behavior, Spec, Contract, Test-driven Implementation, Refactor,
Review/Integrate and Maintain/Retire are required and pending. Release, Deploy
and Operate are inapplicable for the stated source-only reasons. No exceptions.
Review backward compatibility with existing fixtures; rollback removes the
unused planner without migrating records or affecting an in-flight intent.

Before receipt, stage the exact Discovery set and run the repository's
[early publication checks](../../specs/dbsctr_v3_lifecycle/features/early-delivery-checks.md).
Check the manifest and referenced artifacts. For later implementation use
the frozen Python 3.14 test environment, compile changed modules, and run
`uv run --frozen --python 3.14 --group test pytest tests/test_engineering_ticket_*.py tests/test_synthetic_jira_reported_shape.py -q`.
Retain native CI and review requirements. Discovery checks give no Build gate
credit. Reopen Discovery for a material contract change.

**Delivery for `TICKET-RECONCILE-001` only:** The operator selected a draft PR
to `main` while coordinator qualification proceeds separately. Use
`--delivery-intent draft_pr --integration-mode draft_pr` with the existing
[verified merge](../../specs/dbsctr_v3_lifecycle/features/draft-merge-completion.md)
completion contract. Publication releases the checkout and leaves the cycle
awaiting merge. After ordinary protected review and merge, verify delivery
through the external completion route. Ready PRs remain the default for
future slices, subject to qualification. Preflight is not registration or
approval.

## Offline Jira Story content

`jira-story-content` · `TICKET-JIRA-CONTENT-001` · Method Revision 3.30 ·
[DBSCTR Lifecycle](../../specs/dbsctr_v3_lifecycle/PROFILE.md) · Elevated risk ·
Python and Security

Reviewers need to distinguish delivered members from work awaiting evidence.
The Jira codec accepts the Story template alone but rejects the checklist
added by the preview, including on first approval. Keep the fix in the Jira
outcome, with no additional Story or point allocation. Start red with an
actual preview and use the [literal checklist contract](../../specs/dbsctr_v3_lifecycle/features/engineering-ticket-upkeep.md#literal-story-progress)
for acceptance. Exercise the guarded writer's generated content with synthetic
issue JSON. The codec must not turn an edited checklist into proof.

One writer owns `private_dot_config/dotfiles-ai/engineering_ticket_upkeep/jira_readback.py`,
the affected `tests/test_engineering_ticket_*.py` and the Lifecycle changelog.
Exercise the existing renderer, planner, approvals and journal as consumers.
No transport, credential, enrollment, host, workflow, CLI or board changes.
Rollback restores the earlier refusal without migrating or clearing pending work.
Recheck the round trip whenever the progress format or ADF subset changes.

Use the [early publication checks](../../specs/dbsctr_v3_lifecycle/features/early-delivery-checks.md),
the root frozen Python 3.14 test group, changed Python compilation and scoped
`ty check` with `--extra-search-path private_dot_config/dotfiles-ai` and
`--extra-search-path tests`. Run `pytest tests/test_engineering_ticket_*.py
tests/test_synthetic_jira_reported_shape.py -q`, including generated round trips
and malformed native responses. Keep native CI and ordinary protected review.
The [plan](JIRA-STORY-CONTENT.plan.json) requires the six kernel gates,
Review/Integrate and Maintain/Retire, initially pending without exceptions.
Release, Deploy and Operate are inapplicable for this offline source change.
Prefer enrolled ready publication. If inactive, the operator allows
`--delivery-intent draft_pr --integration-mode draft_pr` for this slice only.
Require exact launch approval and verified merge into `main`.

## Subsequent work and open proofs

* **[Enrollment and events](ENROLLMENT-AND-EVENTS.md).** The source harness
  previews approved work from pinned artifacts and saved lifecycle events.
  It exercises the post-lock Gate Commit handoff with injected readers.
  Other event sources and live consumers still require qualification.
* **[Tracker distribution](../../specs/dotfiles_ai_distribution/features/tracker-distribution.md).**
  The writer uses injected adapters. Distribution can now ship the package
  and, by separate choice, managed ACLI on Linux. Disabling retains the code,
  binary and journal. These are the two halves of the same five-point outcome.
  The Jira pilot must still verify runtime support, structured output, lossless
  readback and each operation. Neither installation nor MCP reference access
  qualifies an unattended writer.
* **Ready PR delivery** is independent Discovery in the existing
  [forge parity](../dbsctr-auto-forge-parity/README.md) and
  [consumer delivery](../dbsctr-forgejo-consumer-auto/README.md) work.
  Reuse the [integration coordinator](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md).
  Publish ready by default; drafts only on explicit request. Reconcile exact
  candidate CI until verified merge. At a repair limit or an external
  impediment, report and retain pending work for resumption. Release the waiting checkout
  under the existing contract. No scheduler or parallelism redesign.
  Ordinary merge for both dotfiles repositories. The only possible admin
  exception is the privately designated Jira consumer's GitHub repository,
  with the enrolled operator both authenticated actor and verified PR author.
  Require exact policy, native protection and check evidence. Missing or
  mismatched authority refuses the exception. Critical risk; no grant here.
* **Jira pilot.** Check the pinned CLI against the actual consumer before
  trusting structured output. Verify full visibility and fresh pagination,
  raw ADF and identity, the Story type, all five workflow mappings, available
  transitions and required fields. Prove the requested initial state on create;
  a separate transition needs its own durable intent. A successful link command
  alone cannot establish the successor's lineage. Reconcile native direction,
  identity and competing or duplicate links without editing closed history.
  Verify attribution of lost replies, including completion comments. Hold
  unsupported operations. Keep project facts and workflow evidence private.
* **Provider rollout.** After the shared dependencies, separately verify the
  intended issue destination, complete coverage, status transitions, labels
  or native type, fresh narrow writes, lost-response recovery, competing edits,
  evidence comment and linked follow-up. Start read-only; require separate
  sandbox and activation authority per target. Jira workflow and board facts
  remain unverified. One writer per destination; retain uncertain operations
  when disabling. Board writes and production fallback remain deferred.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary and data/trust | required: context table above and outcome contract's authority flow |
| Interaction and state | required: outcome contract's decision, convergence and status rules |
| Dependency/deployment | required: qualification order below |
| Schema | not_applicable: use the existing Initiative manifest and Cycle Record schemas |
| Quantitative | not_applicable: estimates are proposals, not measured throughput |

**Which work may proceed independently?**

```mermaid
flowchart LR
    accTitle: Ticket delivery dependencies
    accDescr: Enrollment enables the writer and distribution. The writer enables offline Jira content. That content, the writer, distribution and ready delivery must all precede the live Jira pilot. GitHub and Forgejo follow in order.
    P[Offline planner] --> E[Enrollment and events]
    E --> W[Guarded upkeep]
    E --> D[Distribution]
    W --> C[Offline Jira Story content]
    W --> J[Live Jira pilot]
    C --> J
    D --> J
    M[Ready PR delivery qualification] --> J
    J --> G[GitHub Issues]
    G --> F[Forgejo Issues]
```

**Text Equivalent:** Lifecycle owns the shared planner and event interface.
After that interface, writer and distribution work may proceed independently.
The offline Jira content fix needs the writer and can proceed while the delivery
owner qualifies ready PRs. The live Jira pilot requires the writer, distribution,
lossless content and ready delivery. GitHub and Forgejo follow in order. Consumer
data stays with its owner. The coordinator updates this view when dependencies
in the manifest change.
