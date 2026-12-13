# Keep an approved Story current across retries and restarts

`guarded-upkeep` · `TICKET-GUARDED-UPKEEP-001` · DBSCTR Lifecycle ·
Method Revision 3.30 · Elevated risk · Python and Security

This slice covers the writer half of **Keep an enrolled backlog current** in
the [Initiative](README.md#proposed-story-grouping). An operator should see one
Story for an approved outcome, know which changes were verified and be able
to resume after an interruption without creating a duplicate or losing human
work. The estimate covers this outcome and distribution together.

DBSCTR verified [enrollment and events](ENROLLMENT-AND-EVENTS.md) and its
follow-up in #471 at `73e77baf`.
Exercise real local Git and SQLite with injected synthetic issue adapters.
Production enrollment, transports, credentials, field and workflow discovery,
installation, board operations, fallback commits and activation belong to
separate slices. The source harness changes no lifecycle result or CI policy.

## What can authorize an effect?

Extend `engineering_ticket_upkeep.core.Coordinator` with the in-process
`sync_stories(notice, facts, grants, adapter, *, enabled=False)` entry point.
Pass a `Notice`, trusted `ReadFacts`, separately approved operation scopes
and one qualified issue adapter. The coordinator owns the journal. Return
one bounded disposition per affected `StoryKey` in stable order, or an
admission failure before any key is known. Distinguish skipped, held, pending,
unchanged and verified results. Include the reason and outstanding step, never provider
payloads, local paths, private prose or raw exceptions.

| Source | What the writer may use | What it must check |
|---|---|---|
| Saved lifecycle result and trusted enrollment | Resolve the notice after lifecycle locks close, using the same checks as `event_preview.preview` | Enabled machine and consumer, exact repository and issue destination, current record, grouping or standalone policy, opt-out, committed declaration, approved work and artifact pins |
| Discovery approval and adapter qualification | Intersection of approved work, declared fields, operation grants and proven adapter capabilities | Separate create, existing title, full description, workflow/status, managed labels, successor link and completion-comment permissions. A schema-1 issue binding alone grants no new operation. |
| Fresh issue reads and private journal | Complete all-state coverage, exact native identity, revision, open state, managed values and outstanding effects | Include overlapping work, all pages and closed history. Reject PRs, unstable coverage, target or identity changes, ambiguous matches and conflicting assignments. |
| Whole-outcome facts | Recompute with `reconciliation.plan`, including pending intent, verified members, acceptance, rejection and corrections | A notice, old `Decision`, matching text, issue key or successful HTTP result cannot authorize dispatch. Recheck before every effect. |

**Text Equivalent:** Lifecycle supplies saved facts, Discovery limits ownership,
the adapter proves what it can do, and fresh native reads plus the journal
constrain the planner. Only their intersection can reach the writer. Disabled
or opted-out work reaches no provider port. Missing or contradictory authority
holds that outcome. Keep preview read-only and usable without a journal.

Reuse [binding and rendering](../../specs/dbsctr_v3_lifecycle/features/engineering-ticket-upkeep.md#offline-declaration-and-approval-binding)
and the [outcome rules](../../specs/dbsctr_v3_lifecycle/features/ticket-reconciliation.md).
Keep the existing declaration schema and approval checks. Supply additional
operation grants as trusted fixture facts bound to the same consumer, target,
work, approved scope and native mapping. An adapter cannot grant itself
ownership. A board, read-only link, description-only fixture or loopback
create candidate cannot stand in for a Story writer.

Use the same binding and freshness checks for preview and sync. For the
writer, project the verified journal mapping into `Inventory.approved_issue`
only after checking it against current grants and any explicit pin. Never
accept a pin supplied by issue search. Keep the saved `WorkScope` intact.
The adapter must supply the same inventory used for planning and exact reads.

The injected adapter supplies one narrow `apply(effect)` call
and `observe(intent)` for readback or recovery. An effect identifies one
operation, destination, outcome, native target and expected revision where
known, and just the approved change. Keep payloads in memory. Observations
must distinguish verified application, definitive non-application and unknown
outcome with the matching native proof. Never pass a whole preview to `apply`.
Use the same verified target for inventory, dispatch and observation.

## Which proposal can change a Story?

| Current proposal | Permitted effects |
|---|---|
| `create` | Require a proven gap and saved Initiative approval or standalone registration. Create one Story with the approved plain title, rendered body and initial state: To Do for an Initiative, In Progress for a standalone launch. Require the complete creation and readback capability before starting. |
| `follow_up` | Apply the same create rule for a distinct approved key. Verify the predecessor in the same destination and link authority before creation. Record and verify the link on the successor. Never edit the predecessor. |
| `update` | Only the exact approved open issue and only owned differences. Regenerate the complete owned description, including attributed progress. Title ownership after creation is separate. Check current proof before status, comment or closure. |
| `pending` | Reconcile the outstanding operation or refresh unavailable reads. No new effect while its outcome is unknown. |
| `skip`, `hold`, `noop`, `adopt`, `missing_work`, `split`, `carry` | No new write. Existing candidates need explicit adoption. Refinement proposals never allocate, create from history or close scope by themselves. Verify an approved remainder mapping before closing a narrowed original. |

**Text Equivalent:** Only a fresh approved create, linked follow-up or update
may start a write. Reconcile unfinished steps before considering new work.
The planner's desired status is informative unless status is owned. Closed
history is final.

The planner compares title, description and status. Project a matching
status only when the complete native representation agrees. Keep required
steps of a multi-call operation in the journal until each is verified.
For example, a successor can already match all three fields after creation
but still lack its link. A fresh `noop` for `already_current` starts no new
operation. It can finish that recorded link only if the same open successor,
predecessor, approval, capability and missing link are all verified again.
An observed matching link needs no dispatch. A conflicting link holds.

Bind a new issue to its key only after unique native readback connects it to
the recorded create, destination, actor and intended content. A title or an
empty search is never that proof. Persist its immutable native identity and
reference. Subsequent syncs may reuse it only within the original approved
post-create scope, subject to current authority. A conflicting explicit
mapping holds. A lost mapping or missing pinned issue never starts a new
create. For pre-existing issues require the explicit approved mapping and
full-description grant before taking over a description.

For Jira require native Story and an approved transition mapping. For GitHub
and Forgejo require `kind/story`, exactly one approved lifecycle label and
the corresponding open/closed state. Change only managed labels; preserve
unrelated labels, human comments, assignments and other fields. Refuse lossy
content, unsupported transitions and stale whole-label replacement. If a
provider needs several calls, verify each separately and resume from observed
state. A partial label/state change is not a verified transition.

### Closing an outcome

1. Re-evaluate every required member, verified delivery, acceptance, evidence
   and same-ticket corrections. Publication, a partial merge, a retired cycle
   or a failed check cannot establish Done or rejection. Only explicit outcome
   rejection permits Won't Do; it gets no Done summary.
2. For Done, finish outstanding content and links. Render one
   [completion summary](../../../dot_agents/skills/jira-ticket/references/completion.md)
   from pinned evidence: status, delivered outcome, validation, deviations
   and risks, blockers and follow-up. Distinguish deployment from merge.
   Missing material evidence or comment authority keeps the issue open.
3. Append and read back that exact comment **before** terminal effects. Bind
   the native comment ID, writer, content digest and completion proof to the
   mapped Story. Check for the existing verified comment on replay. Changed
   proof or conflicting content after append holds for review, never a second
   post or a rewrite of human history.
4. Recheck eligibility and open state, then apply the approved terminal
   transition, closing last where calls are separate. Verify the final state
   and representation together. A new correction stops closure. If someone
   closed the issue meanwhile, reconcile by reading only; never reopen,
   backfill or claim an unverified closure.

## What survives an interruption?

Use one shared, file-backed SQLite journal under the existing coordinator.
All workers for overlapping work must share it. Keep the legacy `intent`
table and its description-only callers compatible. Use versioned, additive
Story records; an overlapping legacy claim with no attributable resolution
blocks a new create. Do not infer its consumer or promote it to a Story grant.
Mixed independent writers on the same scope are unsupported.

| Durable identity | Relationship and minimum retained facts |
|---|---|
| `(consumer, destination, work_id)` | One outcome across cycles and checkouts; at most one current verified native mapping. A native issue at that destination cannot be owned by two outcomes. |
| Outcome and operation | Remaining steps, ordered attempts, effect kind, stable business identity, approved source/proof and payload digests, expected native identity and revision when known, disposition and verified readback reference. Distinguish a later managed edit from replay of the same attempt. |
| Outstanding effect | At most one unresolved dispatch per overlapping claim. Create uniqueness survives changes to event, revision or payload. Link uniqueness includes the predecessor; completion-comment uniqueness is per mapped Story, not per event or proof revision. |

**Text Equivalent:** One outcome owns at most one native issue. It can have
many recorded steps but only one unresolved overlapping dispatch. Neither a
new checkout nor a changed payload resets create or comment protection.
Retain identifiers and digests privately for reconciliation, not raw bodies,
credentials, adapter responses or a second backlog.

| State or observation | Required next action |
|---|---|
| Admitted, reads unavailable before dispatch | Retain pending work identified by the approved scope. On recovery resolve current facts again; no request was sent. |
| Fresh eligible difference | Atomically check that the observed claims and mappings are still current, reserve overlapping work and commit the exact intent **before** the adapter call. A losing worker returns pending. Journal failure prevents dispatch. |
| Intent committed | Only the winning invocation can issue that call once. Recheck authority, identity, open state and relevant revision immediately before dispatch. If changed before sending, record no dispatch and replan from fresh facts. |
| Effect may have run, including crash after reservation | Treat as pending. Read back by exact target and operation identity. Timeout, elapsed time, an empty listing or a new event cannot release the claim for retry. |
| Verified matching result | Persist proof and any newly verified mapping atomically before advancing. Resume remaining steps from fresh facts. Identical replay makes no second change. |
| Definitive non-application | Only the winning invocation can abandon an unsent call. Otherwise require proof that this exact attempt was rejected and cannot still take effect. A later authorized sync can replan. Denied or unsupported operations hold. |
| Ambiguous, partial or contradictory readback | Retain evidence and outstanding intent. Require attributable resolution before another overlapping dispatch. Report the missing fact; unrelated outcomes can proceed. |

**Text Equivalent:** Persist the claim before sending. Only its winner can
dispatch. Reconcile after interruption, including a crash between commit and
send. Proof of success or definite non-application resolves that attempt;
uncertainty never becomes permission to try again.

Use one dispatch attempt per step with a finite call deadline and no hidden
adapter retries. Stop on drift or uncertainty; resume from a new sync of
current facts. No sleeping worker, lease expiry or database write transaction
spanning provider I/O. Use a provider precondition when available.
Otherwise require fresh narrow writes and
verified convergence, not mutual exclusion with human edits. Report observed
conflicts; a subsequent guarded sync may restore approved managed fields
after a known result. If preservation or faithful readback cannot be
established, hold before dispatch or keep an ambiguous result pending.

## Acceptance and Build handoff

Start red with two workers sharing a real temporary journal, a successful
create whose reply is lost and a restart seeing an empty inventory. Assert
one call, durable pending state, then verified recovery without adoption or
a duplicate. Use the same injected contract for all three provider shapes.

| Given | When | Then |
|---|---|---|
| Valid and invalid Stories together | Disable enrollment, opt out, substitute a target, change a pin, or omit a grant | No unauthorized call; valid independent work retains its result. Preview alone changes neither adapter nor journal. |
| A gap, plausible match, partial page, shared issue or closed predecessor | Replay approval and standalone events, including a late correction | Only proven gaps create; adopt nothing implicitly. Verify one successor and link, preserve closed history. |
| A verified successor with current fields | Restart between recording its mapping and linking its predecessor | Finish only the missing link. Revoke its grant or close the successor before restart and observe no write. |
| Two workers saw the same gap | Pause the winner before send, or pause the loser until after proof commits | An empty read cannot release a live claim. A stale gap cannot override a newly verified mapping. Exactly one create reaches the adapter. |
| An open approved Story | A person edits owned content and unrelated labels between reads | Reject stale work or detect conflict, then converge on the next fresh sync. Preserve unrelated data with and without provider preconditions. |
| Each effect, including link, labels, transition and comment | Interrupt before dispatch, after effect or before proof commit; reorder notices and restart | Inspect the committed intent from a second connection. No blind replay; verified steps survive. Unsupported, corrupt or unavailable storage never permits a write. |
| All but one member merged, acceptance unknown or correction pending | Review, rejection, retirement and delivery arrive out of order | Apply whole-outcome rules. Only verified Done gets one readable summary before closure. Lose its reply, change proof, or close externally and verify no duplicate or backfill. |
| Existing declaration, description-only, fallback and post-lock fixtures | Exercise the new path through the injected post-lock seam, including adapter failure | Preserve previous callers, command output, exit status and gate results. No network, board, fallback, installer or continuous validation dependency. |

One Lifecycle writer owns the coordinator, journal, operation contracts and
fixtures together because they share dispatch and recovery invariants. Limit
changes to `private_dot_config/dotfiles-ai/engineering_ticket_upkeep/`,
`tests/test_engineering_ticket_*.py` and the Lifecycle changelog. Reuse the
existing dispatcher injection point. Distribution may proceed separately
after the same prerequisite, owning installation and opt-in tests. Native
adapters wait for their provider slices and authorized sandbox evidence.

Use the [Engineering Profile](../../specs/dbsctr_v3_lifecycle/PROFILE.md),
[early publication checks](../../specs/dbsctr_v3_lifecycle/features/early-delivery-checks.md)
and frozen Python 3.14 test group. Compile changed Python; run
`uv run --frozen --python 3.14 --group test ty check --extra-search-path private_dot_config/dotfiles-ai private_dot_config/dotfiles-ai/engineering_ticket_upkeep`
including changed tests as additional paths, then
`uv run --frozen --python 3.14 --group test pytest tests/test_engineering_ticket_*.py tests/test_synthetic_jira_reported_shape.py -q`.
Keep native CI and review. Test isolation, restarts and competing writers
against disposable stores; fixture results establish no production capability.

The [applicability plan](GUARDED-UPKEEP.plan.json) requires all six kernel
gates, Review/Integrate and Maintain/Retire. Results start pending; no
exceptions. Release, Deploy and Operate are inapplicable for this source-only
change. To roll back, disable the writer and retain its journal and unresolved
claims for a compatible reader. Never resume a legacy writer over pending work.

**Delivery for `TICKET-GUARDED-UPKEEP-001` only:** the operator selected a
draft PR to `main`. Preflight with `--delivery-intent draft_pr` and
`--integration-mode draft_pr`. Build requires separate launch approval.
Publication leaves the cycle awaiting protected review and verified merge.
Ready PRs remain the preference for later slices.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary and data/trust | required: authority table, from approved facts to writer |
| Interaction and state | required: proposal and recovery tables, including ordered closure |
| Schema | required: durable identity and cardinality table |
| Dependency/deployment | required: [Initiative dependency diagram](README.md#visual-evidence) and Build handoff |
| Quantitative | not_applicable: no throughput, cost or capacity claim |

Lifecycle owns these tables and their Text Equivalents. Update them with
changes to the authority, effect order, journal identity or recovery rules
above. The Initiative owns the shared rollout order.
