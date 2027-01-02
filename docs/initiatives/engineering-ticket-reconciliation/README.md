# Engineering ticket reconciliation

DBSCTR verified twelve of eighteen slices: `offline-reconciliation` in #469
(`55864921`), `enrollment-and-events` in #471 (`73e77baf`) including the
benchmark repair, [guarded upkeep](GUARDED-UPKEEP.md) in #474 (`09255100`),
[tracker distribution](../../specs/dotfiles_ai_distribution/features/tracker-distribution.md)
in #476 (`e87b4564`), [offline Jira Story content](#offline-jira-story-content)
in #478 (`ac418325`), [mapped Story readback](#offline-jira-story-readback)
in #480 (`91c17640`) and [terminal outcome by resolution](#terminal-outcome-by-resolution)
in #487 (`8d6eed96`), plus [GitHub inventory](GITHUB-STORY-INVENTORY.md)
in #556 (`41fe1bd6`) and [supervised GitHub Issues](GITHUB-ISSUES.md)
in #558 (`ec2bddaf`). [Guarded Jira terminal transitions](JIRA-TERMINAL-UPKEEP.md)
landed in #559 (`15620d2d`), status-only readback in #561 (`33ae0495`)
and the [guarded Jira writer](#guarded-jira-writer) in #562 (`cdd85109`).

Operator re-prioritization on 2026-12-31 puts **GitHub Issues visibility on
`dotfiles-ai` ([#450](https://github.com/Saltiola7/dotfiles-ai/issues/450))
first** and **the approved Jira consumer second**, focusing on one active
feature slice at a time without blocking visibility or supervised
verified-merge tracking on unattended Auto delivery qualification
(`ready-merge-delivery`).

[Manifest and dependencies](MANIFEST.json) · [Outcome contract](../../specs/dbsctr_v3_lifecycle/features/ticket-reconciliation.md) · [GitHub Story inventory](GITHUB-STORY-INVENTORY.md) · [Jira readback plan](JIRA-STORY-READBACK.plan.json)

## Wave status

Reconciled against `main` at `cdd85109` on 2027-01-02. The manifest owns
the dependency edges. The supervised pilot still needs a qualified live
transport, complete coverage and verified delivery.

| Wave | Slices | State |
|---|---|---|
| 1 | `offline-reconciliation` | Delivered (#469) |
| 2 | `enrollment-and-events` | Delivered (#471) |
| 3 | `guarded-upkeep`, `tracker-distribution` | Delivered (#474, #476) |
| 4 | `jira-story-content`, `jira-story-readback`, `jira-story-terminal-outcome` | Delivered offline (#478, #480, #487) |
| 5 | `github-story-inventory` | Delivered offline (#556) |
| 6 | `github-issues` | Delivered (#558): supervised recovery and guarded edits verified |
| 7 | `jira-terminal-upkeep` | Delivered offline (#559): guarded transitions verify both status and resolution |
| 7a | `jira-status-readback` | Delivered (#561): preserve human-owned ADF for status-only reads |
| 7b | `jira-writer` | Delivered (#562): guarded open-state transitions and controlled recovery tests |
| 7c | `jira-transport` | Ready for Build: authenticated REST v3 client and supervised recovery |
| 8 | `jira-pilot` | Blocked: qualify the installed writer live and verify all Story acceptance evidence. |
| 9 | `ready-merge-delivery` | Blocked independently on delivery-owner Auto qualification: [evidence required](#delivery-qualification) |
| 10 | `forgejo-issues` | Blocked until GitHub Issues and the Jira pilot complete |
| 11 | `sprint-allocation`, `jira-fallback` | Deferred independently after the Jira pilot |

Each live pilot still requires separate target authorization before any remote
write. Completing a source slice grants none.

### Pilot checkpoint — 2027-01-02 UTC

The [public tracker index](https://github.com/Saltiola7/dotfiles-ai/issues/450#issuecomment-8296063488)
records the supervised GitHub results and remaining work. A synthetic Jira
exercise verified one creation, a description edit, direct readback, a
single matching record and closure. It supplies no real delivery proof.
Discovery identified a real Story with multiple required contributions.
The operator approved supervised tracking. The private declaration landed
through the target's protected queue. All four files matched the approved
head. The exception applied only to that enrollment change. It grants no
merge authority elsewhere and supplies no Story delivery credit.

Isolated Omarchy and RHEL profile tests passed installation, reapplication
and disablement. Omarchy also passed managed installation and binary
verification. The installed modules passed 209 synthetic tests.
[PR #560](https://github.com/Saltiola7/dotfiles-ai/pull/560) delivered
machine-scoped read permissions. Its local apply restored version and help
checks in the running session. An initial unauthorized read failed.
After sign-in the CLI returned native ADF and precise timestamps for both
approved records. The original managed reader rejected rich content.
[PR #561](https://github.com/Saltiola7/dotfiles-ai/pull/561) delivered
the separate status-only reader. The installed reader passed 203 tests
and preserved both full documents on repeated authenticated reads.
After enrollment the installed reader verified the same document and
status against the committed declaration. Missing write authority still
held. The first synthetic history confirmed the actor and final state
without identifying an individual request.

A second, separately approved synthetic Story verified supervised
recovery. Before dispatch the operator's private journal recorded the
target, initial revision, document digest and unique attempt. One close
transition carried that attempt in Jira history metadata. After discarding
the reply, a fresh read found one change with the expected actor, attempt,
status and resolution. The installed reader confirmed the original
description and terminal outcome. Reconciliation issued zero repeat
writes. The temporary read permission was removed.

This test exercised the connector under supervision. It did not simulate
a process crash, establish transport retry behavior or qualify the installed
writer. The real Story's required contributions remain open. Keep automatic
writes disabled and preserve both closed synthetic controls.

The status-only declaration cannot grant the completion comment and close
operations required by the guarded planner. Do not broaden it implicitly.
Before any live writer activation, verify the grant, complete overlap
inventory, revision checks, bounded dispatch, and recovery from the
coordinator's own durable journal. A matching final state without the
attempt and actor is insufficient.

### Guarded Jira writer

[PR #562](https://github.com/Saltiola7/dotfiles-ai/pull/562) merged at
`cdd85109` with the approved head's exact tree. Both `TICKET-JIRA-WRITER-001`
and its `-CI1` follow-up have completed delivery receipts. The documentation
correction passed publication checks. A transient fixture copy failure
cleared on a rerun of the failed jobs. All 21 checks passed.

The Omarchy installation matched the merged package. All 31 writer tests
passed with a controlled client, including process interruption and replay.
The [plan](JIRA-WRITER.plan.json) also exercised an isolated RHEL profile.
Actual RHEL operation remains unverified. INT-020 remains open.

The installed adapter requires a trusted client for raw Jira v3 responses,
complete coverage and authenticated requests with enforced deadlines,
zero retries and no redirects. Supervised connector evidence does not
establish those guarantees. A read-only inventory identified a closed
predecessor with explicit carryover. Preserve its history. Visibility
and exclusive ownership still need confirmation before any live grant.

### Jira REST transport and supervised qualification

`TICKET-JIRA-TRANSPORT-001` implements INT-034 under the existing
[writer contract](#writer-contract) and [gate plan](JIRA-TRANSPORT.plan.json).
Risk is critical because the client can send an authenticated transition.
The previous writer exposes a transport interface. This Build supplies
the client and installed invocation. INT-020 remains open until actual
Story delivery. Keep the source receipt, host tests, live proof and
production authority separate.

Use the Linux systemd credential boundary for Omarchy and RHEL. The
operator provisions an external least-privilege credential. Bind the
approved tenant, actor, issue, workflow and expiring private grant outside
the repository. Verify the account before any mutation. Never extract
CLI or connector credentials, accept a repository-selected endpoint,
or place secrets in arguments, logs, Git, receipts or diagnostics.

Allow only fixed HTTPS routes for identity, bounded all-state search,
exact issue and transition reads, paged history and the one approved
transition. Validate TLS and response identity. Enforce a total deadline
including DNS and response reads, byte and page limits, zero redirects
and zero retries. Refuse unsupported destinations, stale or ambiguous
coverage, unrelated fields, malformed data and revoked authority.
Test timeouts, competing edits, interrupted dispatch and retained claims
through the installed coordinator. Verify rollback with the journal intact.

Before creating a test Story, prove credential readiness, visibility
and transport reads. Reserve one disposable identity privately. Check for
duplicates across all states. Supervise setup into an eligible open state,
then use the installed writer for one open-state transition. Discard the
reply, restart from the committed intent, and verify a single attributable
history entry, unchanged content and zero replay writes. Only after proof
may supervised cleanup close that test. Keep ambiguity pending. Never
touch existing Stories, planning fields or synchronization settings.

### Writer contract

Extend [guarded upkeep](GUARDED-UPKEEP.md) and its existing SQLite journal.
Bind one mapped open Story to fresh committed scope, actor, workflow,
approved work, complete overlap coverage and a trusted grant. Carry the
lossless status observation through planning without granting content
ownership. Refuse missing authority, ambiguous matches, unsupported
transitions, terminal outcomes and changes to other fields.

Use one bounded Jira transition request through a trusted transport with
no redirects or retries. Keep authentication outside repository code and
diagnostics. Persist a unique attempt before I/O and carry it in history
metadata. Recheck the exact revision, document and transition immediately
before sending. Use native preconditions where supported; otherwise verify
convergence and retain conflicts without claiming atomic exclusion.

Exercise the installed entry point against a controlled transport. Race
two processes, interrupt before and after dispatch, lose the reply and
restart from disk. Require complete history, exact actor, attempt, target,
status change and preserved ADF. Missing or contradictory proof stays
pending. Verify zero repeat writes, revocation and rollback with the
journal retained. No live grant, new credential, automatic hook, planning
change or real Story mutation is part of this launch.

### Approved status-only readback for the pilot

`TICKET-JIRA-STATUS-READBACK-001` · elevated · Python and Security.
Use the [plan](JIRA-STATUS-READBACK.plan.json) and Lifecycle profile.
Limit implementation to the offline Jira reader, synthetic tracker tests
and changelog fragment. Run the frozen tracker and synthetic Jira suites,
compilation, pinned ty, publication checks and hosted CI. Deliver by draft
PR and verified merge. Revert the isolated reader if needed; keep all
existing approvals, journals and observations intact.

The current reader converts generated ADF to canonical Markdown before
returning any fields. The pilot needs to observe a human-owned description
without rewriting it. Keep the existing conversion rules for managed text.
For an explicitly status-only binding, retain the original ADF and compare
the complete document before and after a transition. Include the document
in the observed revision; never substitute a placeholder or let the
status-only observation authorize a description edit.

Use synthetic fixtures with strong and code marks, nested lists, headings
and literal checklist text. Require a changed mark, nesting level, list
order or text to invalidate the observation. Hold malformed, duplicate,
unsupported or oversized input before returning any facts. Recheck identity,
type, workflow, resolution, transition requirements and actor attribution.
An observed revision is not a server-side precondition. Until conditional
dispatch and lost-response reconciliation are independently verified,
the observation remains read-only. This proposal grants no write authority.

## Outcome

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

Follow the re-prioritized rollout order: `dotfiles-ai` using GitHub Issues
first (starting with a dated status-index comment on `#450` covering canonical
`#450`–`#454` and grouped unfinished outcomes without rewriting original
descriptions or touching synthetic `#439`), then the GitHub-hosted consumer
using Jira Stories (starting with one existing mapped Story followed through
verified delivery after `jira-terminal-upkeep` lands), then the private
dotfiles consumer using Forgejo Issues. The source forge does not select the
tracker. Resolve the private repository, instance, project, account and
workflow in the corresponding consumer only. Enrollment grants no writes.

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
| Make GitHub Issues visible and accurate on `dotfiles-ai` | `github-story-inventory`, `github-issues` | Estimate per consumer | Scale >500-row mixed discovery, project mapped issues, publish the `#450` dated status index for current and unfinished work, then qualify writes and recovery. |
| Keep Jira Stories accurate through delivery | `jira-story-content`, `jira-story-readback`, `jira-story-terminal-outcome`, `jira-terminal-upkeep`, `jira-pilot` | Estimate after workflow review | Detect changes to a mapped Story, align guarded writes with shared terminal resolutions, and follow one existing mapped Story through verified delivery before expanding. |
| Report unattended Auto ready-merge delivery | `ready-merge-delivery` | Pending delivery-owner assessment | Keep unattended Auto ready-PR outcome consumption gated on installed delivery qualification; supervised `verified_merge` proofs remain valid meanwhile. |
| Qualify Forgejo Issues | `forgejo-issues` | Estimate separately per consumer | Accept independent read, write, lineage and recovery proofs in the private consumer boundary. |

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
through the external completion route. Future slices follow the
[delivery qualification](#delivery-qualification) below. Preflight is not
registration or approval.

## Offline Jira Story content

`jira-story-content` · `TICKET-JIRA-CONTENT-001` · Method Revision 3.30 ·
[DBSCTR Lifecycle](../../specs/dbsctr_v3_lifecycle/PROFILE.md) · Elevated risk ·
Python and Security

The Jira codec now preserves the preview's [literal checklist](../../specs/dbsctr_v3_lifecycle/features/engineering-ticket-upkeep.md#literal-story-progress)
as unmarked bullet text. Synthetic issue responses recovered the exact Story
body for approval, standalone launch, partial delivery and verified delivery.
After a lost create reply, edited, missing, repeated or reordered rows left
the attempt pending until exact readback. Only saved evidence establishes
delivery. This work shares the pilot's outcome without another Story or points.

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
All eight required [gates](JIRA-STORY-CONTENT.plan.json) passed without
exceptions. Release, Deploy and Operate were inapplicable for this offline
source change. The slice-specific draft fallback ended with the verified
merge of #478 into `main`. Live Jira readback still requires pilot evidence.

## Offline Jira Story readback

`jira-story-readback` · `TICKET-JIRA-READBACK-001` · Method Revision 3.30 ·
[DBSCTR Lifecycle](../../specs/dbsctr_v3_lifecycle/PROFILE.md) · Elevated risk ·
Python and Security

`project_mapped_story` gives the planner one [mapped Story observation](../../specs/dbsctr_v3_lifecycle/features/engineering-ticket-upkeep.md#offline-mapped-jira-story).
With independent coverage, the planner detected a changed summary even when
the body matched and proposed only a title correction. Synthetic cases covered
all five statuses, preserved closed history and kept uncertain writes pending.
The reader refused ambiguous mappings and inconsistent closure. Equivalent
ADF text runs and JSON order produced the same revision. One read cannot
prove coverage, acceptance or a write. This work shares the pilot's outcome
without another Story or point allocation.

One writer owns `private_dot_config/dotfiles-ai/engineering_ticket_upkeep/jira_readback.py`,
the affected `tests/test_engineering_ticket_*.py` and the Lifecycle changelog.
The two readers share the same raw response and ADF checks. Exercise the
existing planner with synthetic fixtures only. Live transport, search,
credentials, enrollment, writer and journal changes, tracker and board
operations, installation and delivery automation belong to other work.

Run the [early publication checks](../../specs/dbsctr_v3_lifecycle/features/early-delivery-checks.md),
compile changed Python and run the frozen root Python 3.14 test group:
`pytest tests/test_engineering_ticket_*.py tests/test_synthetic_jira_reported_shape.py -q`.
Check changed sources and tests with pinned `ty check` for 3.12 and 3.14,
using `--extra-search-path private_dot_config/dotfiles-ai` and
`--extra-search-path tests`. Recheck on changes to the response shape, codec,
workflow or planner. Rollback removes the unused projection without migrating
bindings or touching pending work.

All eight required [gates](JIRA-STORY-READBACK.plan.json) passed without
exceptions. Release, Deploy and Operate were inapplicable for this source
slice. All 607 affected tests passed, including 59 new cases. After a clean
base refresh, all five required CI checks passed on the tree merged into
`main` in #480. DBSCTR verified the merge and recorded completion. The
supervised draft permission ended with this slice.

## Terminal outcome by resolution

`jira-story-terminal-outcome` · `TICKET-JIRA-TERMINAL-001` · Method Revision 3.30 ·
[DBSCTR Lifecycle](../../specs/dbsctr_v3_lifecycle/PROFILE.md) · Elevated risk ·
Python and Security

An authorized read-only pass on the approved consumer on 2026-12-15 found a
workflow that closes every issue through one native status and records the
outcome in the resolution. The reader delivered in #480 required five distinct
status IDs, so it refused closed Stories there. [INT-029](MANIFEST.json) refines
INT-028: Done and Won't Do may share one terminal status only when each
carries its own approved resolution ID. The operator chose the refined
ready-for-development native state for To Do. That mapping stays in the
consumer's private declaration. No employer issue content, native IDs or
credentials are retained here.

Extend the pure entry point in `jira_readback.py` under the
[mapped Story contract](../../specs/dbsctr_v3_lifecycle/features/engineering-ticket-upkeep.md#offline-mapped-jira-story):

```python
TerminalResolutions = tuple[
    tuple[Literal["Done"], str], tuple[Literal["Won't Do"], str]]

def project_mapped_story(
    payload: bytes, *, response_site: str, expected: NativeIssue,
    key: StoryKey, story_type_id: str, workflow: Workflow,
    terminal_resolutions: TerminalResolutions | None = None,
) -> Issue: ...
```

Start with a failing synthetic example: one terminal status ID bound to both
terminal states, with the resolution selecting the outcome. Then exercise
each approved resolution, a refused foreign or missing resolution, an absent
or malformed binding, separate terminal statuses with the binding absent and
supplied, and a non-terminal state sharing a status ID. Existing fixtures and
readers stay unchanged when the binding is absent. Exercise the existing
planner with synthetic fixtures only.

| Given | When | Required observation |
|---|---|---|
| A shared terminal status with an approved resolution ID | The planner receives the observation | Project exactly that terminal state, closed. A replay preserves closed history. |
| A shared terminal status with any other resolution, or none | Project the issue | Refuse with a bounded reason. Treat the read as unverified and hold that Story for the operator. |
| Separate terminal statuses | Binding absent or supplied | Resolution only checks consistency. Nothing selects between outcomes. |
| Native states without a lifecycle equivalent | A Story sits in one | Refuse as unmapped and hold the upkeep, as today: no write happens, and upkeep resumes when the Story returns to a mapped state. Observing them as held states is deferred until pilot evidence shows how often mapped Stories sit there. |

One writer owns `private_dot_config/dotfiles-ai/engineering_ticket_upkeep/jira_readback.py`,
the affected `tests/test_engineering_ticket_*.py` and the Lifecycle changelog.
No transport, credential, enrollment, host, workflow, CLI or board changes.
The observation digest keeps its inputs, because it already covers status and
resolution IDs. Rollback restores the earlier refusal without migrating or
clearing pending work.

The [applicability plan](JIRA-STORY-TERMINAL-OUTCOME.plan.json) binds the
existing profile. All eight required gates passed without exceptions.
Release, Deploy and Operate were inapplicable for the stated source-only
reasons. All 660 affected tests passed, including 53 new cases; isolated
capture covered 657 and the three sandbox-dependent cases passed on the host.

The first exact-head review of the published draft found that duplicate open
status IDs passed beside a shared terminal status, that one malformed
resolution leaked a `KeyError` and that the binding order was not enforced.
Follow-up cycle `TICKET-JIRA-TERMINAL-001-R1` corrected all four findings
through `c1655b1a`, `d0011f67` and `04df3eb8`; the
[mapped Story contract](../../specs/dbsctr_v3_lifecycle/features/engineering-ticket-upkeep.md#offline-mapped-jira-story)
states the corrected refusals. The second review found no source blockers,
all five required CI checks passed on the merged head, and DBSCTR verified
the merge of #487 into `main` as `8d6eed96`. Both cycle records completed:
the original through its linked follow-up, the follow-up on its unchanged
head.

## Delivery qualification

`ready-merge-delivery` is **blocked on delivery-owner qualification**, with
its assessment and exit criteria in [ready-merge delivery](READY-MERGE-DELIVERY.md).
INT-017 selects ready PRs through protected merge for new qualified work.
Preserve explicit drafts and historical limits under the existing
[delivery preference](../dbsctr-auto-forge-parity/DELIVERY-PREFERENCE.md).
Missing qualification holds delivery. Never silently publish a draft or
enable Auto. The checked-in coordinator configuration is disabled;
a passing source suite or the draft merge in #504 does not establish installed
qualification.

| Requirement | Evidence available on `main` | Evidence still needed from the delivery owner |
|---|---|---|
| INT-007: verified completion | #487 closed the original cycle through its reviewed follow-up. | Trace the ready candidate through protected merge and receipt. Keep the outcome open while required acceptance or a linked correction is pending. |
| INT-017: candidate and repair | #486 added base-refresh evidence; #504 exercised protected CI on a supervised draft. | Show ready publication, exact head/base checks after refresh, bounded repair and resumption without holding unrelated work. |
| INT-018: authority | #488 added GitHub protection readback. | Verify ordinary merge protections for the target and refusal on missing or mismatched authority. No exception transfers between consumers. |
| INT-019: qualification | The [runtime adapter contract](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md) separates source from target activation. | Bind the effective delivery choice, installed generation and provider evidence to the same approved target. Retain private facts there. |

Reconcile existing receipts against these checks before proposing new
implementation. Record any gaps and the delivery owner's verdict in Discovery
before changing the slice state. A green draft alone cannot close INT-019.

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
  Prefer qualified ready delivery; drafts only on explicit request. Reconcile exact
  candidate CI until verified merge. At a repair limit or an external
  impediment, report and retain pending work for resumption. Release the waiting checkout
  under the existing contract. No scheduler or parallelism redesign.
  Ordinary merge for both dotfiles repositories. The only possible admin
  exception is the privately designated Jira consumer's GitHub repository,
  with the enrolled operator both authenticated actor and verified PR author.
  Require exact policy, native protection and check evidence. Missing or
  mismatched authority refuses the exception. Critical risk; no grant here.
* **[GitHub Issues qualification](GITHUB-ISSUES.md).** The dated index on
  #450 links the inventory work. The exercise on #557 restored its original
  description, retained one comment and replayed without writes. Automatic
  sync remains disabled.
* **[Shared-terminal Jira upkeep](JIRA-TERMINAL-UPKEEP.md) and subsequent one-Story pilot.**
  The reader (#487) and guarded writer (#559) accept a shared terminal status
  with distinct approved resolution IDs. `jira-pilot` enrolls the
  approved Jira consumer privately and follows **one existing mapped Story**
  through verified delivery before expanding to other active work. Check the
  pinned CLI against the actual consumer before trusting structured output, verify
  full visibility, raw ADF, identity, transitions, required fields, lineage and
  lost-reply attribution, and keep project facts and workflow evidence private.
* **Provider rollout.** For each destination, separately verify the intended
  issue target, complete coverage, status transitions, labels or native type,
  fresh narrow writes, lost-response recovery, competing edits, evidence comment
  and linked follow-up. Keep historical reconstruction parked outside current
  and unfinished outcomes. One writer per destination; retain uncertain
  operations when disabling. Board writes and production fallback remain deferred.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary and data/trust | required: context table above and outcome contract's authority flow |
| Interaction and state | required: outcome contract's decision, convergence and status rules |
| Dependency/deployment | required: qualification order below and [delegation handoff](GITHUB-STORY-INVENTORY.md#delegation-handoff) |
| Schema | not_applicable: use the existing Initiative manifest and Cycle Record schemas |
| Quantitative | not_applicable: estimates and pagination ceilings are policy bounds, not measured throughput |

**Which work proceeds now and what waits?**

```mermaid
flowchart LR
    accTitle: GitHub-first ticket delivery dependencies
    accDescr: Delivered inventory unlocks GitHub Issues, then shared-terminal Jira upkeep and the one-Story Jira pilot, then Forgejo Issues. Ready-merge Auto qualification is independent.
    P[Offline planner] --> E[Enrollment and events]
    E --> W[Guarded upkeep]
    E --> D[Distribution]
    W --> GI[GitHub Story inventory - delivered]
    D --> GI
    GI --> G[GitHub Issues - delivered]
    W --> C[Offline Jira Story content]
    C --> R[Mapped Story readback]
    R --> T[Terminal outcome by resolution]
    W --> TU[Shared-terminal Jira upkeep - delivered]
    T --> TU
    G --> TU
    TU --> SR[Status-only Jira readback - delivered]
    SR --> JW[Guarded Jira writer - delivered]
    JW --> JT[Authenticated Jira transport]
    JT --> J[Live Jira pilot - one mapped Story first]
    D --> J
    C --> J
    R --> J
    G --> F[Forgejo Issues]
    J --> F
    J --> A[Sprint allocation - deferred]
    J --> B[Jira fallback - deferred]
    M[Unattended ready-PR delivery qualification - independent]
```

**Text Equivalent:** Lifecycle owns the shared planner and event interface, and
both guarded upkeep (#474) and distribution (#476) are delivered alongside all
three offline Jira readback slices (#478, #480, #487). GitHub inventory
landed in #556 and supervised qualification in #558. Guarded Jira upkeep
landed in #559. The pilot awaits live qualification and verified Story delivery.
Forgejo follows GitHub and Jira. Sprint allocation and Jira fallback remain
deferred after `jira-pilot`, and `ready-merge-delivery` stays independently
blocked on installed Auto delivery qualification without blocking supervised
verified-merge tracking. Consumer data stays with its owner.
The coordinator updates this view when dependencies in the manifest change.
