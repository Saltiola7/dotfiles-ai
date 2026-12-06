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

Search the entire approved coverage scope, including overlapping slices, before
creating. Reuse a unique explicit link or exact work identity. Incomplete search,
conflicting matches, multiple matches, or plausible text-only candidates hold the
write. Only a complete search establishing a genuine gap permits creation.

For deliberately enrolled issues, DBSCTR owns the entire description. It
regenerates the body from approved artifacts and the applicable Jira ticket
template. Adopting an existing issue requires Discovery to grant full-description
ownership explicitly in its issue mapping. Never rewrite unenrolled descriptions.
Human feedback belongs in comments. Preserve comments, status, and unrelated
fields. Guard against stale snapshots and concurrent edits. A fresh guarded
rewrite can replace out-of-band edits to the managed description.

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

Rollout starts with the separately approved Jira pilot. GitHub dotfiles-ai is
the first non-Jira target, followed by native Forgejo dotfiles-private. Qualify
native issue and board capabilities independently. PM Kernel and standalone
ticket/planning skills retain their independent, explicit invocation contracts.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary and data/trust | Required flow diagram for the approved source, fake adapter, and journal boundaries. |
| Interaction and state | Required transition table for offline create recovery. |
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

The first live qualification decision is whether to authorize read-only
verification of the exact Jira issue destination and the provider's support
for a description-only update guarded by a current revision. Board and
allocation qualification is a separate decision.
