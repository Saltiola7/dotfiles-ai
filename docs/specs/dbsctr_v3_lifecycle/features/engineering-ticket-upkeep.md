# Engineering ticket upkeep

DBSCTR owns engineering ticket upkeep. Discovery approves the consumer
repository, native destinations and capabilities, stable work identities, managed
fields, planning reallocations, and any fallback location. Routine writes
covered by that approval require no per-write approval. Material changes to
approved domain behavior, specifications, contracts, required tests, or the
mapping return the affected scope to Discovery.

Activation requires a default-off machine-local DBSCTR opt-in and a versioned,
repository-local declaration referenced by its AGENTS.md. A missing, ambiguous,
or unverified destination holds the affected write. Native issues own tracker
records. Native boards own approved planning metadata. Versioned Markdown owns
specifications and runbooks. Tracker state confers no lifecycle gate authority.

## Coverage and ownership

The [outcome reconciliation contract](ticket-reconciliation.md) defines how
to choose work identities, account for delivery and plan the next action.
It extends this feature prospectively. The existing description-only fixtures
below retain their narrower approval, revision and field contracts.

Search the entire approved coverage scope, including overlapping slices, before
creating. Reuse a unique explicit link or exact work identity. Incomplete search,
conflicting matches, multiple matches, or plausible text-only candidates hold the
write. An exact match establishes coverage, not permission to adopt. Only a
complete search establishing a genuine gap permits creation.

For deliberately enrolled issues, DBSCTR owns the entire description. It
regenerates the body from approved artifacts and the applicable Jira ticket
template. Adopting an existing issue requires Discovery to grant full-description
ownership explicitly in its issue mapping. Never rewrite unenrolled descriptions
or a closed ticket. Human feedback belongs in comments. Preserve comments and
unrelated fields. Description-only operations preserve status. Managing status
requires a separately approved mapping. A fresh guarded sync can replace
out-of-band edits to managed fields on an open ticket.

## Recovery and planning

One coordinator records a durable intent before dispatch. Concurrent workers and
restarts share that journal. Unknown create outcomes stay pending until reconciled
against the approved destination. An empty search alone never allows resubmission.
A Jira outage permits a temporary committed Markdown fallback in the explicitly
approved consumer repository. Replay retains one fallback per identity. Remove
it through a normal Git change only after verifying the corresponding Jira
write. Jira stays authoritative.

The SEO Jira pilot caps resulting sprint allocations at eight points per
contributor across existing and proposed work. Count each issue once. Unknown
capacity or unapproved changes hold. Serialize overlapping planning writes and
revalidate the allocation before dispatch. Keep employer planning evidence and
credentials out of personal repositories.

## Offline source slice

The Python core accepts synthetic, already-approved inputs and uses fake tracker
and fallback adapters. Its SQLite claim is committed before a simulated create.
A claim left by an interrupted process is conservatively pending. No automatic
retry is implemented. Description rendering, declaration loading, live adapter
qualification, Git fallback commits, and lifecycle hooks are later work. Fake
allocation callbacks use one shared journal lock and must provide complete
current points for one contributor and sprint. Native moves and live concurrency
qualification are later work.

Rollout starts with GitHub Issues on `dotfiles-ai` (first a dated status-index
comment on `#450` covering current and unfinished outcomes while preserving
original issue descriptions and synthetic `#439`, then repository-scoped write
and recovery qualification), followed by the separately approved Jira consumer
(starting with one existing mapped Story after shared-terminal writer alignment)
and finally native Forgejo `dotfiles-private`. Qualify native issue and board
capabilities independently. PM Kernel and standalone ticket/planning skills
retain their independent, explicit invocation contracts.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary and data/trust | Required flow diagram for the approved source, fake adapter and journal; [mapped Story inputs and output](#offline-mapped-jira-story) for the read-only planner. |
| Interaction and state | Required tables for offline create recovery, [literal progress round trips](#literal-story-progress) and [mapped Story decisions](#offline-mapped-jira-story). |
| Schema | Not applicable. The journal retains a single claim keyed by destination and work identity. |
| Dependency/deployment | Not applicable. The source slice installs no runtime. |
| Quantitative | Not applicable. Eight points is a policy threshold with boundary tests. |

```mermaid
flowchart LR
  accTitle: Offline upkeep boundaries
  accDescr: Approved input enters the coordinator, which records an intent before calling the fake tracker.
  A[Approved synthetic input] --> C[DBSCTR coordinator]
  C -->|Persist claim before create| J[Local SQLite journal]
  C -->|Search and guarded writes| T[Fake tracker]
  C -->|Retain pending or remove verified| F[Temporary fallback adapter]
```

**Text Equivalent:** The coordinator consumes approved synthetic input. It
persists a claim in the SQLite journal before create, searches and writes
through the fake tracker, and retains or removes fallback through its test port.

| Observation | Result |
|---|---|
| Complete gap and claim acquired | Dispatch once. |
| Claim exists and no unique verified result | Keep pending. An empty search confers no new dispatch authority. |
| Unique matching issue with verified intended description | Remove the pending fallback. |

**Text Equivalent:** Only the worker that acquires the durable claim dispatches.
The coordinator holds pending work without a unique verified result and removes
fallback only after verifying the intended remote write. This feature is the
canonical source for both visuals. DBSCTR updates them when the boundaries or
recovery transitions change.

## Offline declaration and approval binding

Schema 1 uses a single exact reference in the consumer repository's root
`AGENTS.md`.

```markdown
The DBSCTR tracker declaration is [dbsctr-tracker.toml](dbsctr-tracker.toml).
```

The declaration contains repository and tracker identities, explicit issue and
planning capabilities, and managed field IDs or description ownership. It can
declare the Jira capacity policy and a repository-relative fallback directory.
Here is a synthetic example.

```toml
schema_version = 1

[repository]
provider = "github"
origin = "https://source.example.invalid"
repository = "synthetic/consumer"

[tracker]
provider = "jira"
origin = "https://jira.example.invalid"
project_id = "10001"
board_id = "20001"

[capabilities]
issues = true
planning = true

[managed_fields]
description = "full"
sprint = "customfield_10020"

[planning]
max_points_per_contributor_per_sprint = 8

[fallback]
path = "docs/tracker-pending"
```

GitHub and Forgejo targets use `repository` in place of `project_id`. A board ID
is required for declared planning capability. Issue verification binds to the
native issue destination independently of board verification. The trusted caller
supplies the observed consumer identity and capability-specific verified target
for this offline binding step. Provider adapters must establish those facts
before live use.

Binding defaults to disabled. It requires one valid reference, a strictly
validated declaration, exactly one matching verified destination for the
requested capability, and an existing Discovery approval for the same normalized
declaration. Match the approved work identity, issue link, capability and field
scope. A planning request must also match the approved field values. Replacing
an existing description requires explicit full-description ownership. Repeated
requests and base movement retain approval when these inputs are unchanged.
A declaration file cannot grant approval.

Invalid files, unverified or ambiguous targets, and mismatches return a
hold reason with no bound destination. They confer no authority to write a
fallback. An outage after successful binding can use the separately approved
Jira fallback path under the recovery contract. The loader itself performs no
tracker or Git mutation. This slice leaves runtime hookup and verification of
actual destinations for subsequent work.

## Offline description rendering

A trusted caller supplies the approved work identity, explicit Jira work-item
type, and an exact inventory of artifact IDs and SHA-256 digests. Each artifact
is a UTF-8 JSON projection of approved content with schema version 1, its
`work_id`, and a `sections` object whose values are nonempty Markdown strings.
These projections are synthetic in the offline slice. The repository adapter
still needs to obtain the projections and revision pins from its approved
artifacts at runtime.

The renderer uses the body fields and ordering of the standalone Jira ticket
templates. It emits one complete Markdown body with normalized line endings.
Optional sections appear when supplied. The native issue title is outside
the body. Input order, existing issue content, comments, and timestamps do
not affect rendering. The renderer returns text and performs no tracker write.

Mismatched work identity, missing or extra artifacts, stale digests,
unsupported templates, malformed projections, competing section owners,
unknown sections, and missing required sections hold the description update.
No partial body is returned. The existing guarded description update remains
responsible for checking ownership and remote freshness before dispatch.

### Offline coordinator entry point

`Coordinator.upkeep_approved_description` binds the declared issue destination
and approved description scope, renders the pinned artifacts, and checks the
injected adapter identity before searching. It submits the result to the
existing guarded writer. Missing or conflicting inputs hold before tracker
operations. A covering issue with a different native key, or a read that
returns a different key, holds before mutation. Replaying the same approved
description at an unchanged issue revision does not send a second update.

The approved entry point supplies the fallback port only for a Jira create
scope with an approved repository-relative location. The factory receives that
location after binding and rendering. An out-of-tree or symlinked location
holds the request. The disposable Git fixture commits pending Markdown once,
preserves it across an outage, a lost response, and a read that disagrees with
the intended write, and commits its removal after verified recovery. Production
Git fallback, update-failure fallback, runtime artifact resolution and native
tracker transport remain outside this slice.

### Offline lifecycle seam

The lifecycle helper already produces a successful Gate Commit event with
worktree, cycle, commit and gates after its mutation locks close. The offline
checkpoint consumer accepts that shape in a fixture. It requires explicit
enablement, a matching approved cycle, and the current worktree commit.
It reads regular Git blobs at that exact commit through an approved
artifact-ID-to-path mapping. The renderer checks their byte digests before
the existing coordinator can call the injected fake adapter. Working-tree
artifact edits are outside the committed snapshot. An old checkpoint or a new
commit containing changed artifact bytes cannot dispatch under the old pins.

The existing post-lock router belongs to continuous validation. Activating
tracker upkeep there requires its own qualified enrollment, trusted approval
and repository identity resolution, and an owner that preserves the original
Gate Commit result on failure. This slice installs no hook and supplies no
native transport or fallback port.

### Offline post-lock owner

The native CLI dispatcher exits its lifecycle mutation guard before handing a
successful Gate Commit event to optional continuous validation. The tracker
fixture reproduces this handoff with a lock-owning commit callback. Advisory
failures leave the formal commit result intact.

The owner selects one enabled checkout enrollment and one cycle receipt from
injected trusted fixture records. It checks the enrolled repository against
the receipt and exactly one canonical configured and effective Git origin.
The local origin is consistency evidence within that trusted enrollment.
The checkpoint reads both declaration files and artifact bytes at the event's
commit. Working-tree copies have no authority in this path.

The issue target comes from enrollment and must match exactly one separately
qualified adapter. The synthetic Jira, GitHub and Forgejo cases require exact
issue lookup, stale-write protection, and description-only mutation. Board
verification is independent. This owner admits updates of explicitly linked
issues. Create and fallback authority require separate qualification.

Fixture records exercise authority selection and rejection. The production
dependencies are authenticated enrollment and Discovery receipt acquisition,
native repository and target verification, and provider-specific proof of
the guarded description operation. The production router remains unchanged.

### Synthetic provider capability contracts

The Jira, GitHub Issues and Projects, and Forgejo Issues and Projects fixtures
qualify issue and planning destinations independently. An approved issue
destination can use the existing guarded description writer while its board
is unresolved. A qualified board alone grants no issue write. The fake
planning harness requires one verified board identity and one supported fake
adapter for that exact provider and target. An unavailable adapter, ambiguous
identity, or unsupported capability holds the operation without trying
another destination.

The Jira fixture additionally runs the existing capacity check on the
verified board. A resulting allocation of eight points passes, a value over
eight or an incomplete inventory holds, and an unapproved allocation makes
no planning call. The issue fixture preserves comments, status, and unrelated
fields during guarded full-description replacement. The GitHub and Forgejo
planning cases use synthetic capabilities. They establish no actual Project
availability or native API behavior.

Native issue reads, native guarded writes, and board or allocation authority
are separate qualification gates. A successful read of one known issue is
not an enrollment, a complete coverage search, or evidence of a conditional
write. The local fixture qualifications below do not activate runtime routing.

### Offline Jira Cloud description readback

The proposed projection takes raw Jira Cloud v3 issue JSON and a separately
verified response site. It verifies the expected site, project ID, issue ID and
issue key before interpreting ADF version 1. Rendered Markdown or HTML is
insufficient evidence. Invalid JSON, repeated keys, missing identity and unknown
or unrepresentable ADF return a refusal. The offline subset preserves headings,
paragraphs, bullet items and labeled HTTPS links, including their exact href.
Object key order and adjacent text with identical marks do not change the
canonical Markdown. The coordinator can use that string for equality and
digest verification. Transport provenance and atomic conditional writes are
separate qualifications. This slice installs no provider adapter.

The synthetic inline-code extension preserves single-line ADF code text as a
canonical Markdown code span. It selects a fence longer than any literal
backtick run and pads the span only where needed to preserve its exact
contents. Adjacent code runs can be joined without changing the description.
Unsupported controls, multiline code, combined marks, and lossy Markdown
round-trips hold the operation. Link labels and destinations remain separate.

#### Literal Story progress

Preserve the [preview](../../../initiatives/engineering-ticket-reconciliation/ENROLLMENT-AND-EVENTS.md)
checklist in the bullet list immediately following `## Progress`. Each item is
one paragraph of unmarked ADF text, not an interactive task. The marker, space,
member ID, colon, space and state are literal. Use the preview's member IDs:
1–128 ASCII letters, digits, dots, underscores or hyphens, starting with a
letter or digit. Use `[ ]` for `awaiting evidence`, `planned`, `active`,
`review` or `retired` and `[x]` only for `delivered`. For example:

```markdown
## Progress

- [x] first_slice: delivered
- [ ] next-slice: review
```

| Given | When | Then |
|---|---|---|
| An approved Initiative or standalone Story with supported body content | Encode its full preview, including unreported, partial or verified progress, and project the bound raw v3 issue | Recover the exact Markdown, including member order, case, spacing and final newline. Adjacent unmarked text runs may split anywhere. |
| Edited, reordered, missing or repeated rows | Compare against the approved body | Preserve the difference or refuse. Never infer delivery from a checkmark, sort the response, fill gaps or discard duplicates. |
| A malformed checklist, extra attributes, marked checklist text, task node or unsupported content | Encode or read the document | Refuse unsupported input. Keep the existing restriction on arbitrary bracketed text outside this format, and preserve existing link and code handling. |
| A changed binding or unrepresentable native result | Reconcile a pending write | Existing identity, size, JSON and ADF checks still apply. Never verify a mismatched body or release a pending claim from it. |

**Text Equivalent:** The preview owns progress. The offline codec preserves
supported rows as text and reports differences without assigning status.
Only saved delivery evidence can establish completion. Lifecycle owns this
table and revises it with changes to the preview or readback contract.

### Offline mapped Jira Story

**What can the planner learn from one already-mapped Story?** A matching
description alone says nothing about its title, type, status or revision.
Keep `project_raw_issue` compatible with description-only fixtures. Add a
pure entry point in `jira_readback` for synthetic Jira Cloud v3 issue JSON:

```python
def project_mapped_story(
    payload: bytes, *, response_site: str, expected: NativeIssue,
    key: StoryKey, story_type_id: str, workflow: Workflow,
    terminal_resolutions: TerminalResolutions | None = None,
) -> Issue: ...
```

`TerminalResolutions` is two pairs, `Done` and `Won't Do` in that order,
each with the native resolution ID its consumer approved.

| Source | Evidence crossing the boundary | Destination |
|---|---|---|
| Trusted caller | One approved `reconciliation.StoryKey`, its pinned `NativeIssue` (site, project ID, immutable issue ID and key), Story type ID, `story_effects.Workflow` and, for a shared terminal status, the two approved resolution IDs | Reader checks the canonical Jira issue destination for that site and project. Consumer and work ID come from the mapping, never from issue text. |
| Independently established response site and untrusted bytes | One successful raw issue response, bound to every native pin | Reader applies the existing 256 KiB, UTF-8, duplicate-key, identity and ADF v1 checks before returning any field. |
| Reader | One `reconciliation.Issue` with the supplied work key, pinned issue key as reference, `exact=True`, observed revision, closed flag and exactly `title`, `description`, `status` | Caller supplies independent coverage, freshness, approval and pending facts to the [planner](ticket-reconciliation.md#which-ticket-should-change). |

**Text Equivalent:** The caller owns the mapping and response provenance.
The reader verifies the native identity and projects one observation. It
cannot establish an inventory, adopt a match, verify a write or decide
delivery. Lifecycle owns this flow and updates it when either interface changes.

Use a deliberately narrow fixture shape. Require a nonblank consumer and
work ID, the approved HTTPS origin and an exact issue key. Native IDs are
canonical ASCII decimal strings of 1–128 digits, compared without coercion
or leading zeros. Require
`fields.issuetype.id` to match the approved Story type and its name to be
`Story`. Refuse a subtask. Preserve the exact nonblank, printable single-line
`fields.summary` and canonical Markdown from `fields.description`, including
[literal progress](#literal-story-progress). Ignore unrelated fields and
display labels when comparing status.

Require each of the [five lifecycle states](ticket-reconciliation.md#what-counts-as-done)
exactly once. To Do, In Progress and In Review each need their own native
status ID, distinct from one another and from every terminal ID. Done and
Won't Do either keep two IDs of their own, or share one terminal status ID
when the caller also supplies `terminal_resolutions`: the two approved
native resolution IDs, one per terminal state, distinct and canonical. The
binding is the ordered pair `Done`, then `Won't Do`. Without that binding,
five distinct IDs remain required. The whole map is validated before any
read, whatever status the issue carries.

Only `fields.status.id` selects the observed state, except that on a shared
terminal status the approved `fields.resolution.id` selects between Done and
Won't Do. Require `fields.resolution` explicitly: null for open states, an
object with an ID for Done or Won't Do. With separate terminal statuses,
resolution only checks consistency; it never chooses between outcomes. On a
shared terminal status, any other resolution or none is refused. If supplied,
`status.statusCategory.key` must agree with closure (`done` for closed, `new`
or `indeterminate` for open). A read-only pass on the approved consumer's
workflow checked this subset; see the
[qualification record](#redacted-read-only-qualification-record).

Require a valid timestamp in `fields.updated` with milliseconds and a numeric
offset as in `2026-01-02T03:04:05.000+0000`. Use a deterministic SHA-256 observation
revision over the bound native identity, type, status and resolution IDs,
exact update stamp, title and canonical body. Compare the projected values,
not JSON ordering or ADF run boundaries. This fingerprint is neither an
ordering guarantee nor a server-side write precondition.

| Given | When | Then |
|---|---|---|
| An approved open Story and independent, complete, fresh coverage | Only the summary, body or mapped status differs | The planner proposes just the owned difference. Equivalent content yields no change. An updated stamp alone changes the revision without proposing a field edit. |
| Either terminal ID and a consistent resolution | Earlier work replays | Preserve closed history regardless of body drift. Native closure supplies no acceptance or rejection evidence. |
| A shared terminal status with an approved resolution ID | `fields.resolution.id` equals the ID approved for Done or for Won't Do | Project exactly that terminal state, closed. A later replay preserves closed history as above. |
| A shared terminal status with any other resolution, or none | Project the issue | Refuse with `jira_unapproved_terminal_resolution`. Treat the read as unverified, never as a gap. |
| A shared terminal status without `terminal_resolutions` | Project the issue | Refuse with `jira_invalid_workflow`, as for any ambiguous workflow before this binding existed. |
| A malformed binding: a missing or reversed pair, repeated resolution IDs, or a resolution bound to a non-terminal state | Project the issue | Refuse with `jira_invalid_terminal_resolutions`. |
| Open states sharing a status with one another or with a terminal state, whatever status is then read | Project the issue | Refuse with `jira_invalid_workflow`; the whole map is validated before any read. |
| Separate terminal statuses | `terminal_resolutions` absent or supplied | Existing behavior: resolution only checks consistency and nothing selects between outcomes. |
| A missing or repeated mapping, a status shared outside the terminal pair, unknown status, conflicting closure, wrong type or identity, missing field or malformed response | Project the issue | Refuse with a bounded `ValueError` reason, without payload text or partial facts. Treat the read as unverified, never as a gap. |
| One valid read | Coverage is incomplete, stale or conflicting, or an earlier effect is uncertain | The planner holds incomplete evidence and keeps uncertain work pending. One read never clears an intent or permits creation. |

**Text Equivalent:** Only a coherent observation with separate coverage can
support a field comparison. Preserve closed Stories and retain uncertainty
until independent evidence resolves it. Lifecycle maintains these cases with
the projection and planner. No I/O, transport, journal, comment or link proof
is part of this reader.

### Offline GitHub issue readback

The proposed GitHub Cloud projection requires a successful raw issue response
from the exact API URL and an independently verified repository ID. It binds
the repository URL, issue number, numeric ID and node ID, and refuses pull
requests, ambiguous JSON and rendered-only content. The Markdown body is
returned unchanged for exact equality and digest checks.

For outcome inventory and visibility-first indexing, `project_mapped_issue`
extends this verification to project a bound `NativeStory` with plain
single-line `title`, canonical UTF-8 `body`, `"open"`/`"closed"` `state`,
canonical label names, RFC 3339 `updated_at` and a deterministic SHA-256
observation `revision`, while refusing synthetic smoke `#439` and pull-request
rows. Mixed GitHub `/issues?state=all` pagination must scale beyond 500
combined issue and pull-request rows (to at least 5,000 scanned combined rows
before failing closed) and still require an empty terminating page rather than
treating a short page as complete. Projects identity and authorization remain
separate from issue readback. The fixture exercises the shared fallback check
without granting GitHub a production fallback. Live transport and conditional
issue edits remain separately qualified in `github-issues`.

### Shared-terminal Jira upkeep alignment

`jira_readback.project_mapped_story` supports workflows where `Done` and
`Won't Do` share one native Jira status selected by distinct approved
resolution IDs. Before live Jira writes run (`jira-terminal-upkeep`),
`story_effects.Qualification`, `NativeStory.lifecycle` and `story_plan` must
accept that same optional `TerminalResolutions` binding for Jira targets while
preserving five distinct workflow labels/statuses where no resolution binding
is approved.

### Offline Forgejo issue readback

The synthetic contract projects a raw `200` issue JSON response only for the exact
bound HTTPS instance, repository (including its independently verified numeric ID),
and issue number and numeric ID. The response and payload URLs must both match,
the nested repository coordinates must agree, and the response must explicitly
identify a non-PR. The body is preserved as exact UTF-8 Markdown. Missing or
invalid identity or body is not a verified read. Only a verified matching issue
and body can retire a shared coordinator fallback fixture. This does not grant
Forgejo production fallback, transport, update, or Projects capability. Instance
versions and URL layouts outside this fixture require separate qualification,
as do atomic stale-write protection and board identity and permissions.

### Isolated Forgejo issue proof

The default-off proof requires one trusted enrollment and one matching unexpired
one-issue read permit. It runs outside the coordinator and has no fallback,
board, search, or mutation port. Its sole request is a direct TLS GET of the
bound issue and it returns only a redacted result. A redirect, unavailable
credential, transport failure, or nonmatching raw issue holds the proof.
The optional Linux credential reader accepts only the dedicated system unit's
bound envelope. Source contains no installation or activation. An operator
must independently verify provider-side least privilege and the enrolled
numeric identities before provisioning or running a live proof.


### Redacted read-only qualification record

One authorized Jira Cloud v3 sample verified the native issue and project
identity and ADF version 1, including headings, bullets, links and inline
code. No employer issue content, IDs, or authentication data are retained here.

An authorized read-only pass on the approved consumer on 2026-12-15 verified
the same identity and ADF checks, an update stamp with milliseconds and a
numeric offset, token-based result pagination, and a create screen that needs
only issue type, project, reporter and summary. Its workflow closes every
issue through one native status and records the outcome in the resolution,
which led to the shared-terminal binding above. Several other native states
have no lifecycle equivalent and stay refused as unmapped. The initial state
on create, Story transitions out of the review state, link lineage and
structured output from the managed CLI remain unproven. No employer issue
content, native IDs, or authentication data are retained here.

One raw GitHub issue response for the synthetic smoke issue matched the native
repository and issue binding and the exact Markdown body. The smoke issue
was created manually, not by the upkeep coordinator.

One Forgejo 15.0.10 guest proof used an independently verified repository
and issue binding and a dedicated repository-restricted issue-read token
on an existing synthetic issue. The operator reported vault access verified,
independent identity verified, one guest GET, a verified result with exit
zero, and transient unit teardown. No token, native IDs, or issue body are
stored in this record. The guest proof used an independently exercised
transient user service, not a production dispatcher integration or the
optional system-service credential reader. Delivery to that user service
does not establish isolation from other processes running as the same user.

None of these samples proves native atomic stale-write rejection, general
issue coverage or enrollment, production fallback retirement, or planning
authority. Keep write and board routing disabled. For newly approved managed
fields, [verified convergence](ticket-reconciliation.md#verified-convergence)
supersedes the earlier universal atomic-precondition requirement. A competing
edit remains a required case in a separately authorized sandbox proof.
