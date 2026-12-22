# History pages and Incident summaries on OpenCode V2

Part of [cycle and swarm telemetry](cycle-swarm-telemetry.md). Same
`dbsctr_v3_lifecycle` owner, critical risk, source plan, gates and serialized
Build handoff. Extend the existing [query contract](history-incident-query-performance.md)
and [closed summary schemas](history-incident-query-performance.schemas.json).
Preserve [historical record validation](historical-reporting-repair.md).
The helper owns local reporting. Native authority, runtime permissions,
control-plane deadlines and distribution scheduling retain their owners.

## Diagnosis

At PR #514 the installed and source versions of the affected readers and
output guard matched. On 2026-12-22 bounded CLI branch coverage identified
the same early exits in the primary and linked checkouts. The helper checked
for the V1 `session`, `message` and `part` tables before any worktree
correlation. Live `review-history` failed in `review_scan`; `incident-scan
--summary-only` failed in `history_source_layout` before index selection.
`agent_analytics_output` withheld the exceptions. The local sidecar was
also absent. Fixing the source check alone cannot produce a ready index.

Disposable primary and linked checkouts with an empty V2-only source reproduced
both generic errors. With an empty V1 source and no index, History returned
a valid empty page and Incident returned `source_index_unavailable`. These
observations establish the failing prerequisite. No raw live database inspection,
refresh, migration or assumption about actual private contents is required.

OpenCode 2.6.6 source `bd15a6c20e7fc1af357e209f5627f184e644c40c`,
`packages/core/src/session/{sql,history,projector}.ts` and
`packages/schema/src/session-message.ts`, defines split assistant parts
followed by remaining inline content. Older V2 fixtures exercise inline
content alone. Select by validated storage capabilities, never a version
string or checkout path. This reporting extension confers no invocation,
identity, review completion or Incident mutation authority.

## Source selection and reduction

**Which source can serve a request?** Resolve the configured source and
review state once through the existing locators, independently of `.git`
file versus directory. Preserve explicit overrides for fixtures. Use an
escaped, read-only SQLite URI, one consistent read transaction per snapshot
and the existing lock, owner and symlink protections. No alternate home,
sibling lookup, execution from a historical checkout or search for a more
permissive database.

| Given | Select and validate | Failure |
|---|---|---|
| No `session_v2` object | Preserve V1 tables, column aliases, ordering, digest and ceiling semantics. `session_message` alone cannot select V2. | Reject incomplete V1 without fallback. |
| `session_v2` exists | Apply [native V2 storage rules](opencode-v2-native-authority.md#storage-selection-contract). Require actual tables, session identity, parent and agent columns, message identity, session reference, type, sequence and JSON data, plus stable rowids and integer creation times for reporting. | Unsupported object, view, missing key, ambiguous identity or association invalidates the source. |
| Both generations exist | Require the exact completed conversion marker under the native duplicate, shape and size checks. Use V2 only. A fresh V2-only database needs no V1 marker. | Never serve retained V1 rows on V2 failure. |
| V2 has `session_part` | Require a real table and the native message, session, ordinal, type, call ID, time and data columns. Match both parents. Validate nonnegative, unique message-local ordinals and consistency of tool identity and type. | A defective split store cannot be treated as inline-only. |

**Text Equivalent.** The presence of the V2 discriminator selects the
V2 checks, including completed conversion when legacy sessions remain.
Source selection, exclusions, direct pages, refresh, schema fingerprint
and activation recheck must agree. Retain the native two-second identity
budget; use the reporting command's own bounded deadline for reduction.
Do not carry an identity probe's progress handler into a long refresh.

**How does one logical part reach a body-free projection?**

| Local source → reducer | Valid derived facts |
|---|---|
| `session_v2` → session | Validate unique opaque IDs, nullable parent and creation time. When present, validate nullable `fork_session_id` separately as privacy lineage. Preserve the existing parent family closure, safe category checks, project digest and token rules. Missing optional data stays unavailable. Never infer a Build actor. |
| `session_message` → ordered messages | Validate ownership and unique `(session_id, seq)` in the snapshot. Take safe assistant agent and `model.id` only where authoritative. Count one provider error for an assistant message with non-null `data.error`. Ignore credential fields. User `data.text` contributes only marker flags. |
| Assistant → logical parts | In each message, read split parts by ordinal, followed by inline `data.content` in array order. Support empty arrays. Include text and tool items; reasoning can occupy an ordering position but contributes no text or flags. Do not follow files, media, attachments or blob references. Reject duplicate tool identity within a message. The same call ID in another message or session is independent. |
| Logical parts → material rows | Give each user text item and assistant part a unique, one-based logical position in source message rowid order, then storage order within that message. Use this position for V2 `part_rowid` and its maximum (zero when empty) for the part ceiling. Use native item creation time when present, otherwise message creation time. Order boundaries by `(part_time, part_rowid)`; retain the exact first/last 16 and all tool rows once. |
| Local classification → existing schema 3 | Compute only the existing fixed marker bits on the bounded text prefix, sanitized tool class, typed failure, recovery, safe category sets, counters and private digests. Count one tool per logical invocation. Use message-qualified tool identity for dispositions and the existing generation-keyed tool and session match for later success. Running and streaming tools supply no terminal result. |

**Text Equivalent.** Project one session and its ordered messages into
body-free session aggregates and material rows. Split and inline portions
form one ordered stream. Distinct private positions disambiguate equal times.
Keep existing time-based recovery, allowlists and overflow rules. The V2
position has meaning only with the exact pinned snapshot. It never denotes a
V1 row or an execution timestamp.

Use `session_message.type` and `.id` for the envelope. Its JSON need not
repeat them. For split items verify `session_part.type` against `data.type`
and the tool's `call_id` against `data.id`. A non-tool has null `call_id`.
For both representations use the item's `name` as the tool key and `id`
as its message-local call identity. Map `state.status` of `completed` to
`success`, `error` to `failed`, and `streaming` or `running` to `other`.
Use `incident_failure_class` with only the existing structured error fields.
Recovery requires a success of the same private tool in the same session
at a strictly later time. Equal times never establish recovery. A failure
inside a tool does not increment the provider-error count. Ignore idle,
compaction and other known control messages for tool and marker counts.

Validate JSON type, duplicate keys, IDs, integer bounds and parent links
before trusting derived facts. A malformed required identity, duplicate
ordinal, contradictory representation or unknown shape that affects
membership, timing or counts invalidates the result. Use scalar extraction
and fixed marker predicates locally. Do not export, log or persist source
text, tool inputs, output, reasoning, titles, paths, native errors, account
fields or credentials. Unknown tools collapse only after private recovery
matching. Apply family exclusions, forgotten sessions, review markers,
dispositions and the privacy epoch before emitting results. Resolve requested
message and session exclusions against the selected dialect, including the
whole related family. Reject unverifiable exclusion. Never expand a worktree
or path resemblance into exact cycle attribution.

### Fork lineage at the privacy boundary

OpenCode 2.6.6 `projectFork` writes `parent_id = null`, retains
`fork_session_id` and copies the transcript prefix and associated parts. A
parent-only walk therefore omits a copy even when it can resolve subagents.
Keep fork ancestry separate from parentage, eligibility, delegation and cycle
attribution. For older supported layouts without the optional fork column,
retain parent-only resolution. Never infer lineage from text or path matching.

| Given | When | Privacy result |
|---|---|---|
| A verified parent family includes a source with transcript forks | The source is excluded or forgotten | Expand the affected set through existing parent links in both directions and verified fork links from source to copy. Repeat transitively, including parent families reached through copies. Exclude all reached members before reduction or capture. |
| Only a fork is excluded or forgotten | Resolve the affected set | Follow downstream copies and existing parent-family links. A fork link alone never authorizes walking back to its source or across to sibling copies. |
| A previously forgotten source has a newly observed descendant | A read, capture replay or refresh executes | Recompute suppression from retained tombstones against pinned lineage. Withhold a dependent capture rather than returning a filtered substitute. A read never adds tombstones or deletes evidence. |
| Lineage needed to certify the affected set is malformed, ambiguous, missing or changes during the operation | A path would rely on that lineage | Fail closed using the path's existing unavailable result; an explicit forget request fails before any deletion. Never fall back to parent-only resolution for a present but defective lineage column or edge. |

**Text Equivalent.** Native source-to-fork edges widen privacy coverage in
the direction of copied material. They neither classify a fork as a child nor
make the original session forgettable through its copy. Use validated session
metadata only for ready summaries, including capture replay. Bind the lineage
rule and layout in the source digest and verify the relevant metadata against
the generation or continuation. Ancillary identities stay local; no new public
fields or schema-3 sidecar relations.

Use the existing explicit `review-forget` route and its privacy transaction
for affected retained history, captures and index invalidation. Resolve and
recheck the V2 closure under that route's authority before applying effects.
Preserve existing Incident and other deletion guards. No reporting command
performs forgetting; no live mutation, installation or refresh is part of this
source change.

## Read, refresh and failure boundaries

**What may each operation read or change?**

| Operation | Contract |
|---|---|
| `review-history` live detail | Preserve the bounded private candidate page, filters, query, digest and continuation. Support V2 without requiring a prepared summary sidecar. Select eligible membership and the requested page before bulk detail reduction. Use one immutable snapshot, bounded boundary predicates and selected-family work. No unbounded full-body fallback or per-member database loop. Existing archive, replay and capture paths retain their own authority. |
| `history-source-index-refresh` | Only the existing explicitly invoked, single-flight refresh builds a replacement. Stream one V2 snapshot into the current private schema-3 sidecar. Domain-separate the schema digest by dialect, physical table layout and logical position rule. Bind exact session/message ceilings, part ceiling, source identity and privacy epoch. Never publish partially built rows. |
| `review-history --aggregate-only` and `incident-scan --summary-only` | Require a validated ready generation. Use only projected eligibility, counts, tools and metrics plus allowed source metadata. Read no native payload columns, including `session_message.data` or `session_part.data`. Never refresh on demand. Preserve bound captures, exclusions, exact response schemas and truthful overflow. |
| Ready generation missing, preparing only, incompatible, corrupt, privacy-stale or insufficient | Keep exit `75`, empty stdout and exactly `source_index_unavailable` plus newline on stderr. Classify known selection failures at the source boundary, including before opening the index. No successful empty result when authority is absent. |
| Live detailed source unsupported or conversion incomplete | Return exit `1`, empty stdout and exactly `dbsctrctl: analytics projection unavailable: unsupported_history_source` plus newline. Use a typed cause. A bounded live read timeout or contention returns `75`, empty stdout and `history_source_unavailable` plus newline. |
| Unsafe state, malformed output, unexpected error, partial writes to output or privacy violation | Keep the existing fail-closed guard, fixed safe diagnostics and shared 256 KiB UTF-8 stdout/stderr budget. No raw exception, partial stdout, permissive fallback, new free-text reason or debug bypass. Detailed Incident and mutation stay denied. |

**Text Equivalent.** A private detailed page has an independent bounded read.
Summary queries need one already-ready projection. Only refresh may prepare
one. Distinguish operational absence from unsafe output before the guard
emits any byte. The guard still validates every successful result.

Use a single monotonic budget of at most 30 seconds per new interactive read,
including locks, busy time, execution and serialization, respecting shorter
existing deadlines. Preserve the representative warm p95 below 30 seconds
qualification target. Avoid reading every message body to find a page.
Use stable metadata and bounded boundary lookups; stop with explicit
unavailability if full membership cannot be certified in budget. Pin detail
continuation to dialect, source, snapshot, ceilings, ordering, filters,
exclusion and selected identities. Detect in-place updates as well as appends;
never silently substitute a new page or mix generations. A capture retains
its original generation for the existing 24-hour lifetime unless invalidated
by privacy. Apply the existing 100-member limit, 101st-row overflow check
and existing narrower bounds where applicable.

Keep the 0600 owner-private sidecar, 60-minute refresh limit, 1,536 MiB
preparation ceiling, 2,048 MiB free-space floor and 1 GiB representative
final-size limit. Preserve the five-second status boundary. A fresh ready
generation requires completeness, uniqueness, ordering, source and privacy
validation before atomic activation. A failed refresh preserves the prior
compatible generation. Replacement, incompatible layout or forgetting
invalidates affected reads immediately. Preserve dependent captures and
retire only as permitted by the [existing retention rules](history-incident-query-performance.md#materialized-projection-contract).
Rollback stops V2 preparation and keeps unsupported sources unavailable to
older readers. Never downgrade native history, clear tombstones or delete
canonical evidence.

## Acceptance

Use only disposable Git and SQLite fixtures. Include the primary, a linked
worktree with `.git` indirection and a removed historical checkout. Check
the same sanitized results for a fixed snapshot from either valid checkout.

- V1, fresh V2 inline, V2 split plus inline, mixed completed conversion,
  conversion blocked or absent, malformed marker, view substitution, missing
  columns, duplicate keys, crossed sessions and malformed tool state. Include
  a split-only failure and a later inline success, a reused call ID in a
  different message, equal timestamps and a neutral middle row. For example,
  a split `read` error at 10 and inline `read` completion at 11 in one
  session yield two calls, one error and one recovered signal. A completion
  at 10 or in another session leaves that signal unrecovered. Compare to
  independent expected counts and material positions.
- Before refresh: live detail works on supported V2. Both summary modes give
  typed index absence. After one fixture refresh: validate nonempty and empty
  pages, continuation, filters, failure grouping, recovery, overflow at
  100/101, safe unknown categories and strict exclusion of forgotten and
  current families. Enforce zero native payload reads on ready summaries
  with an SQLite authorizer. Check query counts across page sizes.
- Use a source, detached fork, fork of a fork, sibling fork and subagent.
  Test source and fork exclusions, source and fork forgetting, late forks of
  forgotten sources, dependent replay, and unchanged delegation counts.
  Reject malformed, cyclic, ambiguous or unverifiable lineage without changing
  fixture custody. Check both live and indexed routes; summaries still read no
  payload columns, and V1 retains its parent-only behavior.
- Exercise append during refresh, changed inline content, replacement, privacy
  change during preparation, expiry, interrupted activation, prior generation
  replay, lock contention, deadlines and size bounds. Verify no native writes,
  no unintended cache creation, no selection from an incompatible generation
  and no leaked handles. Inspect synthetic sidecar and outputs for sentinels.
- Test escaped and nested private fields, duplicate JSON keys, non-finite
  numbers, secret-like strings, unsafe names, invalid UTF-8, over-budget
  output, mixed streams and exceptions after partial output. Preserve the
  existing typed failures and negative authority tests. Record actual
  runtime, scale and installed refresh qualification separately; no live
  scheduler, service, policy or source change belongs to this slice.

## Visual Evidence

Boundary and state — required: source selection table. Schema and data/trust
— required: logical-part reduction and fork privacy tables. Interaction and dependency/deployment
— required: read and refresh table and the parent handoff. Quantitative —
not_applicable: inherited limits are acceptance criteria; there is no measured
speed comparison. The lifecycle maintainer updates the tables and adjacent
Text Equivalents when dialect, ordering, privacy, failure or storage rules change.
