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
