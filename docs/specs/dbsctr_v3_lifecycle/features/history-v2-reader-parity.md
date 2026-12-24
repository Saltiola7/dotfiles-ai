# V2 History sidecar detail parity, partial Incident summaries, and local evidence reuse

`HISTORY-V2-READER-PARITY-001` · Lifecycle · elevated risk · ready after `OPENCODE-ADAPTER-PKG-001`.
Use the [Lifecycle Engineering Profile](../PROFILE.md),
[V2 History projection](history-v2-projection.md), and
[opaque fallback contract](history-v2-opaque-fallback.md).

## Scope and boundaries

| Boundary | Candidate contract |
|---|---|
| Sidecar-backed V2 `review-history` detail | When a ready, freshness-verified V2 `history-source-index.sqlite3` generation covers the requested snapshot and privacy epoch, route `dbsctrctl review-history` detail pagination through the sidecar projection instead of full-scanning multi-GiB native V2 tables within the 25-second interactive deadline. Fall back to bounded live V2 reading only when no sidecar exists and source size/deadline permits; otherwise return typed `source_index_unavailable` (`rc=75`). |
| Partial-coverage `incident-scan --summary-only` | When `incident_scope` contains sessions with opaque V2 tool counts (`tool_error_count < 0`), report verified signal groups from clean sessions together with explicit `"coverage": "partial"` and `"opaque_session_count": N` metadata (or require an explicit `--allow-partial` / schema-versioned summary field) rather than aborting unscoped summaries with `rc=75` or implying zero errors in opaque sessions. |
| Default local pre-commit gate reuse | Provide a bounded `evidence_policy` / commit-binding rule so read-only pre-commit gates (`domain`, `behavior`, `spec`, `contract`) whose declared input blobs did not change across `gate-commit` or disjoint `reconcile-target` advances remain valid without repeating identical local `pytest` runs. |

## Acceptance

- Exercise `review-history --limit 100` and cursor continuation against a
  ready V2 sidecar with native `session_message.data`/`session_part.data` reads
  denied by SQLite authorizer, proving zero native body reads and sub-second
  pagination while preserving forget/fork-exclusion checks.
- Exercise `incident-scan --summary-only` across mixed clean and opaque V2
  sessions, verifying exact opaque-session counts, zero raw body leakage, and no
  false zero-error claims.
- Prove local gate evidence retention when unrelated files commit and fail-closed
  invalidation when any bound input blob changes.

## Visual Evidence

| Concern | Plan |
|---|---|
| Boundary, state, and data/trust | Covered by the scope table above (sidecar-first V2 detail reads, explicit partial-coverage Incident summaries, and blob-bound gate retention). |
| Interaction, schema, and dependency/deployment | Not applicable: reuses existing sidecar tables and Cycle Record schemas unless a versioned summary field is selected before promotion. |
| Quantitative | Not applicable: interactive 25-second deadline is an existing operational bound, not a new benchmark threshold. |

**Text Equivalent.** Interactive V2 History reads consume the validated body-free
sidecar first, Incident summaries distinguish verified counts from opaque-session
gaps, and unchanged pre-commit gate inputs avoid duplicate local reruns. Lifecycle
updates this specification before promoting `HISTORY-V2-READER-PARITY-001` to `ready`.
