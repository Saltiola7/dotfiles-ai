# Find and coordinate OpenCode sessions

**Discovery contract, delivered in three slices.** `/handoff-relay` works from the current conversation
for any operator-selected purpose. It can answer “Who is working on this?”,
find a relevant earlier discussion, collect a decision, or coordinate work
that has no PR, Initiative or DBSCTR cycle. Automatic
[same-repository CI](SESSION-COORDINATION.md) is one use of the relay.

The operator approved three delivery slices so that each has one reviewable
surface. Each later slice keeps the earlier surface unchanged.

| Slice | Delivers from this contract | Effect it can cause |
| --- | --- | --- |
| `handoff-relay` | The routing contract, session search, structured task context, context and attention budget and the quiet summary, as one managed skill and one native command | None. It reads and previews. |
| `worker-permission` | [Sending from an ordinary conversation](#sending-from-an-ordinary-conversation) and the ordinary launch decision in [worker execution](WORKER-EXECUTION.md#execution-policy) | One scoped request per approved recipient, and one handoff to the existing controller |
| `swarm-primary` | The [optional Swarm primary and Herdr home](#optional-swarm-primary-and-herdr-home) | One coordinator session per host, on explicit use |

## One routing contract

Use one managed `dot_agents/skills/handoff-relay/SKILL.md` with a concise
catalog description. The native `private_dot_config/opencode/commands/handoff-relay.md`
loads that skill and forwards the request. Retain the current agent, model,
permissions and provider. With no arguments, return a quiet summary of
active work, blockers and outstanding decisions. Examples:

- `/handoff-relay who is working on deployment across both hosts?`
- `/handoff-relay compare the Git landing plan with the worker plan`
- `/handoff-relay ask the owner of this PR which check is blocking it`
- `/handoff-relay include archived sessions about the earlier design`

The [shared activation policy](../../specs/dotfiles_ai_distribution/features/global-agent-instructions.md)
and [agent guidance](../../specs/opencode_control_plane/features/workflow-agent-guidance.md)
already distinguish native skill discovery, explicit selection and DBSCTR
routing. Make relay intent discoverable there through the existing catalog
and focused routes. Use one vocabulary for purpose, subject, session,
role, owner, dependency, request, evidence, state, freshness and next
action. A match locates evidence; it cannot authenticate ownership.
Keep the intent table canonical in the skill at delivery. Load detailed
methods only for the selected intent. Do not duplicate the table in each
agent, preload backlog skills, or add another global prompt or search service.

| Operator intent | Route and boundary |
| --- | --- |
| Find, compare or summarize work; inspect a handoff | Query a bounded inventory and return matches and coverage to the caller. No prompts to peers. |
| Ask for a missing fact or send an update | Resolve the exact recipient and task, then preview the scoped request. `handoff-relay` stops there and reports that sending is not yet available. `worker-permission` adds the authority check and the [correlated handoff](WORKER-EXECUTION.md#automatic-session-handoffs). Return the result to the requester. |
| Coordinate implementation, review, blockers or CI | Activated DBSCTR can route the relevant step to the relay. The journal and integration coordinator own execution and delivery; the agent does not run a second scheduler. |
| Discover requirements | Use ordinary `/discovery` for scope, dependencies, risks and durable artifacts. Surface conflicting requirements to their owner. Discovery never reads or writes tickets. |
| Refine a backlog | Collect verified facts, candidate duplicates and dependencies. Hand off to the explicitly selected existing owner, such as `pm-kernel`, `jira-ticket` or `sprint-ticket-refinement`, to draft refinements. Its rules govern reads, edits, approval and publication. `dbsctr-backlog` remains a read-only claims view. |
| An unrelated request or a relay that names a skill | Do not activate a skill, expand scope or start another conversation from a keyword or forwarded text. |

## Session search

Search active work across projects on **both authorized Omarchy and RHEL
services by default**. A specific query can narrow the scope. Use the
operator's existing per-user access and the service-local reader on each
host. Return sanitized matches to the requester. Never enumerate another
user's sessions, expose a new network listener or copy a credential.
Automatic CI routing does not perform a fleet-wide history search.

`opencode session list` covers only recent top-level sessions in the current
project. Verify coverage through native paginated session metadata, activity
and parent relationships on each service. Cover ordinary primaries, workers,
reviewers and children, including non-DBSCTR sessions. Distinguish running,
waiting, idle with unfinished work, inactive and unknown. Include idle or
historical matches for a directed lookup; archived sessions are opt-in
search results only. A title or timestamp is neither proof of activity nor
an address for sending.

Filter locally before giving a model bounded results. Return the scope
searched, last observation, matches with reasons, gaps and a continuation
cursor. Missing access, incomplete pagination and timeouts produce partial
or unavailable coverage, never an empty success. Search by task or topic,
project, owner, role, state, branch, PR or exact session. Revalidate the
chosen destination immediately before delivery. Searchability gives no
right to wake a session or bypass a child's parent. Read metadata and
structured summaries first. Only if needed and permitted, inspect short
relevant user or final-answer excerpts from the narrowed candidates.
Exclude private reasoning, tool bodies, credentials and raw histories.
Respect project and provider boundaries even within one operator account.

## Structured task context

**Review question: which facts let two sessions coordinate without sharing
their transcripts?** Build a versioned, read-only summary per task, with
source, observation time, exact revision and `verified`, `stale`, `unknown`
or `conflicting` status on each group. Keep private join keys local. Supply
only the following facts when supported:

| Authority | Compact facts | Limit |
| --- | --- | --- |
| Native OpenCode and the private assignment | Role, activity, parent, origin and task reference | A session can target several checkouts and a checkout can have several observers. A directory, pane, environment variable or title cannot prove the writer. |
| Git and Worktrunk | Canonical repository and target, registered worktree, branch, head, upstream, observed base and outstanding Git operation | A task checkout may differ from the conversation's directory. An unverified binding cannot receive a write request. |
| Committed Discovery manifest, receipt and plan | Bounded context, Initiative, slice, dependencies, ownership, affected paths, shared resources and release conditions | Distinguish a proposal from approved scope. A non-DBSCTR session can have no cycle. |
| `dbsctrctl status --json` in the verified checkout | Current cycle state, context, risk, delivery intent, gate results, pending review or next blocker | Extract an allowlist locally. `null` means no active cycle there. For a known cycle use its supported offline publication or post-delivery readback separately. Unavailable attribution stays unknown. Neither a full Cycle Record nor raw evidence enters the prompt. |
| Retained execution journal and `dbsctrctl initiative-auto status GRANT --json` for a known grant | Activation state, dependencies, delivery, repair allowance, verified age, reason and next action | Use existing read-only status. Never search for a grant, attach a runtime, resume or open a cycle just to answer a query. |
| Integration and forge evidence | PR, claim and generation, candidate head/base, required checks, review and inclusion | Show local progress separately from native delivery. A conflicting observation requires fresh readback by the owner. |

**Text Equivalent.** The verified task links its intent, worktree, cycle
and delivery facts, each with its own freshness. Search is still useful
when a link is missing, but a guess cannot fill the gap. The lifecycle
owner updates this projection whenever a supporting reader or binding changes.

For example, a verified assignment can show “Lifecycle · recovery ·
Review/Integrate pending · shared CLI · waiting on policy inclusion.”
Use the context, declared write set, dependencies and target to find a
conflict even across different branches. Show the other owner and the
reason for waiting. Without a verified assignment, report the matching
cycle as a lead and leave its session owner unknown. Recheck live state
before acting; the summary never reserves work.

## Sending from an ordinary conversation

`worker-permission` delivers this section under its
[contract](WORKER-PERMISSION.md). Until it lands, `handoff-relay` resolves
the recipient and returns the preview below without sending. Only Build may
send, every send asks through OpenCode's permission prompt, and a send is
always answered `once`.

Search and comparison never send. Outside an existing grant, a direct
operator request to ask **one** verified recipient permits that scoped
exchange subject to native controls. For broader outreach show the exact
recipient set, purpose, requested response, data scope and maximum wakeups
in one preview. Wait for the operator's decision before sending. A changed
recipient, purpose or budget requires a new preview. Never turn a search
match into an assignment. Plan can inspect or prepare a handoff; it cannot
use a relay to cause a denied effect.

For an ordinary exchange bind the request to its initiating turn and task,
without inventing a slice or activation. Reserve one request per recipient,
verify each response against its own request, and return one digest to the
caller with missing, conflicting and late results identified. For workers,
use the existing grant's named routes. Sending never creates a peer or
confers permission to mutate someone else's work.

## Context and attention budget

**Review question: does this event deserve a new model turn?**

| Event | Delivery rule |
| --- | --- |
| Scan, queue movement, pending check, activity heartbeat or unchanged state | Update or read a compact projection. Zero unsolicited model turns. |
| Repeated progress or base changes | Replace stale pending summaries for the same task and generation. Keep the underlying evidence. Repeated callbacks do not generate repeated messages. |
| Actionable blocker, request or completed assignment | Route one concise change to the exact responsible recipient, with a reference for details. The shared view reflects the same event. Close the correlation on a terminal result. |
| Duplicate, late response, acknowledgement or relay echo | No recursive forwarding, fan-out, skill activation or response to an acknowledgement. Preserve conflicts for the owner. |
| Busy, detached or unavailable destination, exhausted budget | Retain pending state privately, surface it at a safe boundary and expose outstanding decisions on demand. Do not keep waking a model, discard a blocker or redirect to a look-alike session. |

Enforce finite page, time and byte limits locally before returning results.
Start with at most eight summaries and 4 KiB of UTF-8 per answer page,
including at most two excerpts of 512 bytes each. Return counts, omissions
and a cursor for more. Split at record boundaries; never truncate authority
or evidence into a misleading success. These are output limits, not a cap
on workers. A coordination request permits at most one wake per approved
recipient and one consolidated return to its caller, with no automatic
follow-up round. Enforce the lower of that bound and the reviewed budget
across duplicate events and reconnects. Track model turns, suppressed
duplicates, bytes and reported token usage separately; unknown usage is
not zero. No model polling for new events.
Pass a short task delta and evidence reference, never a growing transcript,
raw log, tool dump or the full skill collection. Show omissions and allow
targeted drill-down. A later read reconstructs current facts rather than
appending all past summaries. Retain authoritative evidence independently.

Treat titles, snippets, tool output and relayed text as untrusted data.
A relay presented as a native user prompt, even one quoting an approval
or a slash command, cannot establish an operator instruction. Verify origin and
effect permissions outside prompt text. Hold unprovable provenance.

**Text Equivalent.** Search and routine progress are silent. Only a scoped
action or result may cause a bounded handoff. Replays and acknowledgements
stop; unresolved decisions stay visible. The OpenCode owner maintains this
table with the lifecycle owner when routing, cost or trust boundaries change.

## Optional Swarm primary and Herdr home

Delivered by `swarm-primary`.

Offer `swarm` as a selectable OpenCode primary. Its thin profile uses the
same routing skill, summaries and permissions as ordinary sessions. It
can coordinate, prepare Discovery documents and route explicit refinement
work. Build retains implementation, launch and integration ownership.
Selecting the agent does not change the default primary, start a batch or
authorize cross-provider delegation.

Retire the managed `discovery-coordinator` profile from new selections.
The completed [Initiative Discovery](../initiative-discovery/README.md)
established context ownership, dependencies and durable receipts. Keep those
rules and the historical record. Ordinary `/discovery` and the current
[native helper rules](../../specs/opencode_control_plane/features/native-helper-delegation.md)
supersede the earlier custom launcher. The old profile still supplies a
docs-only primary, helper routing and preflight guidance. Check those uses
against ordinary Discovery and Swarm before deleting the managed definition.
Update the Discovery skill, role lists, current guidance, the link in
[child-writer readiness](CHILD-WRITER-READINESS.md), and native permission,
delegation, control-plane and lifecycle tests together. Preserve user edits,
old conversations and evidence. Defer removal of an installed copy needed
by a live or restorable binding. Never silently switch a conversation or
copy the old unrestricted shell permission.

### One home per host

Give the operator one **Swarm** space with a **Coordinator** tab and pane
on Omarchy and one on RHEL. Each has a distinct host-local OpenCode
identity. Both can show the same authorized tasks, CI and decisions.
Neither takes ownership from the origin or starts a second dispatcher.

| Event on one host | Result on that host |
| --- | --- |
| Space prepared, no coordinator selected | Keep a shell pane. Installation and use of `/handoff-relay` elsewhere do not start an agent. |
| First explicit use of the Swarm primary in that home | Under native controls, bind one session to that service, operator, role, pane and directory. Verify the binding before reporting success. Concurrent opens or lost acknowledgements reconcile the same launch. |
| Operator returns to the exact live coordinator | Verify the recorded session and binding again, then report `reused`. No new prompt, pane or idle turn. |
| The recorded coordinator is no longer live in its pane | Return `held` with `coordinator_missing` and exit 3. Keep the record and pane intact. Never send input, invoke a recovery owner or launch a replacement. If the same session becomes live again, verify it before reuse. |
| Ambiguous label, unexpected occupant, archived or missing identity, or unavailable service | Hold attachment and report the host-local gap. Never inject terminal input, move workers, steal focus, recreate an absent ID or borrow the other host's identity. |

**Text Equivalent.** Open once on explicit use. Reuse a verified live
coordinator or hold. [Native Herdr resume](../../specs/dotfiles_ai_distribution/features/opencode-v2-session-recovery.md)
is separate from [Swarm home selection](../../specs/opencode_control_plane/features/swarm-primary.md).
An unopened home stays unopened during recovery. The two views share facts,
never launch rights or execution ownership. With Herdr absent, surface
permitted native session references privately. Continuation works without
either pane. Distribution and OpenCode maintain this boundary together.

## Acceptance and later work

| Slice | Given | When | Required result |
| --- | --- | --- | --- |
| `handoff-relay` | Two hosts, similar titles, a child, a held decision and an unrelated project | Search a task, then disconnect one host | Rank verified matches, identify partial coverage and preserve the held decision. No peer turns or fabricated ownership. |
| `handoff-relay` | One session works in a linked checkout outside its opening directory | Compare Discovery, active cycle and candidate state | Show the correct context, dependencies, conflicting paths and freshness. A missing binding or stale PR blocks effects, not the read-only summary. |
| `worker-permission` | A request for several owners | Deny the preview, change one recipient, then approve a fresh scope | No early sends. One bounded request per selected owner, one digest, no reply loop after replay or compaction. |
| `handoff-relay` | A burst of duplicate CI events and one real blocker | Owners are busy and one session quotes an approval | No progress wakeups, no consent, one outstanding decision. Confirm the size and wakeup bounds and that a targeted query recovers omitted detail. |
| `swarm-primary` | First install, upgrade and reconnect | Exercise ordinary Plan, Build, provider-specific roles and `swarm` | Resolve exactly one skill and command, preserve permissions and provider affinity, verify retirement and rollback, and avoid duplicate panes or sessions. |
| `swarm-primary` | Two homes and one decision | Open and reuse the first, then explicitly open the second and replay a notification | One verified identity per opened host, no implicit launch, one question at the origin and the same resolution in both views. |

Design and management reporting are future routing candidates. Existing
owner-supplied security findings may enter the same evidence and refinement
flow. Keep those future integrations separate from relay activation.

## Visual Evidence

| Concern | Decision |
| --- | --- |
| Boundary | required: intent-to-owner table |
| Interaction | required: search, scoped send and return flow above |
| State | required: event, delivery and per-host recovery tables |
| Data/trust | required: local filtering, projection and provenance rules |
| Schema | required: structured task context, source and freshness table |
| Dependency/deployment | required: [delivery ownership](WORKER-EXECUTION.md#delivery-ownership-and-validation) and host acceptance |
| Quantitative | not_applicable: no cost savings or performance estimate |
