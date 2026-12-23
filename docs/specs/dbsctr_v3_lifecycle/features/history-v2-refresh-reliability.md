# OpenCode V2 History refresh with snapshot continuation

`HISTORY-V2-REFRESH-001` · elevated · ready for source preflight after the CI rebalance.
Lifecycle owns History extraction, snapshot identity and read-side consumers.
Distribution co-owns the scheduled refresh wrapper and its status contract.
Use the [Lifecycle](../PROFILE.md) and
[Distribution](../../dotfiles_ai_distribution/PROFILE.md) profiles.

| Boundary | Required behavior |
|---|---|
| Native source → extractor | Accept valid non-tool types including step, patch, file, subtask, snapshot, compaction and retry, supported pending/cancelled tool states and pruned parent/fork links. Retain bounded classifications and metadata; hash or classify oversized parts without unbounded reads or copying bodies. Unsupported/corrupt rows have typed outcomes and cannot invent sessions or parents, erase compatible evidence, or grant false complete coverage. |
| SQLite → projection | Pin a read transaction and per-table ceilings. WAL append after the snapshot is a later generation, not proof that the pinned generation changed. Bind source generation, schema, privacy policy and coverage; source replacement, destructive edits, incompatible schema, rowid reuse and privacy invalidation require a fresh bounded rebuild or explicit unavailability. Do not use WAL mtime equality as snapshot identity. |
| Projection → next refresh | Reuse only a compatible committed checkpoint with per-table rowid ceilings and a mutation strategy that covers rows updated or deleted below those ceilings. Stage new coverage and atomically publish when complete. Retry is idempotent; interrupted refresh retains the last qualified generation. |
| Wrapper → operators | Persist closed typed failure classes in `status.json` without raw stderr, paths, payloads or private identifiers. Retain bounded stage/timing and last-success evidence and keep existing reader compatibility. |

A disposable WAL fixture confirmed that a pinned reader keeps its original
rows during a concurrent commit, and that a rowid-only delta misses updates
and deleted rows whose rowids are reused. Use the delta fast path only when
source continuity and detection of below-ceiling mutations are proven. If that
evidence is absent, do a bounded rebuild or report typed unavailability; a
matching maximum rowid or source timestamp cannot prove append-only behavior.

The reported daily refresh failure took approximately 192 seconds on a roughly
24 GiB V2 source. Treat these as an operator-reported trigger, not a measured
post-change benchmark. Validate disposable mixed-version and malformed rows,
large/oversized parts, pruned references, concurrent WAL append/checkpoint,
in-place update/delete and database replacement, repeat and interrupted
continuation, privacy invalidation and unchanged History/Incident reader
contracts. Compare full versus incremental outputs and scan bounds on the
same fixture. Actual host scheduling and rollout require separate approval.

## Visual Evidence

**Text Equivalent.** The boundary table follows source rows to a transaction
and atomic projection, then to consecutive refresh and status. A new WAL
append does not revoke the pinned generation; invalid source ancestry or privacy
does. A stale checkpoint cannot establish complete coverage. Lifecycle updates
the boundary, interaction, state and schema evidence with Distribution when
the source or wrapper changes. No quantitative success is claimed.
