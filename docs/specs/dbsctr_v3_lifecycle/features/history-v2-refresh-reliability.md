# OpenCode V2 History refresh with bounded snapshot rebuilds

`HISTORY-V2-REFRESH-001` · elevated · source reliability slice after the CI rebalance.
Lifecycle owns History extraction, snapshot identity and read-side consumers.
Distribution co-owns the scheduled refresh wrapper and its status contract.
Use the [Lifecycle](../PROFILE.md) and
[Distribution](../../dotfiles_ai_distribution/PROFILE.md) profiles.

| Boundary | Required behavior |
|---|---|
| Native source → extractor | Accept valid non-tool types including step, patch, file, subtask, snapshot, compaction and retry, supported pending/cancelled tool states and pruned parent/fork links. Retain bounded classifications and metadata; hash or classify oversized parts without unbounded reads or copying bodies. Unsupported/corrupt rows have typed outcomes and cannot invent sessions or parents, erase compatible evidence, or grant false complete coverage. |
| SQLite → projection | Pin a read transaction and per-table ceilings. WAL append after the snapshot is a later generation, not proof that the pinned generation changed. Bind source generation, schema, privacy policy and coverage; source replacement, destructive edits, incompatible schema, rowid reuse and privacy invalidation require a fresh bounded rebuild or explicit unavailability. Do not use WAL mtime equality as snapshot identity. |
| Projection → next refresh | Rebuild from a pinned read snapshot. Stage new coverage and atomically publish when complete. Retry is idempotent; interrupted refresh retains the last qualified generation. Incremental rowid continuation is deferred. |
| Wrapper → operators | Persist closed typed failure classes in `status.json` without raw stderr, paths, payloads or private identifiers. Retain bounded stage/timing and last-success evidence and keep existing reader compatibility. |

A disposable WAL fixture confirmed that a pinned reader keeps its original
rows during a concurrent commit. A separate fixture held rowid, native ID,
timestamp, and body length constant when editing a covered body and appending a
new row. A rowid-only delta also misses deletes whose rowids are reused. No
durable change feed is qualified for the read-only source interface. The
snapshot rebuild remains authoritative until `INT-134` is separately qualified.

Split parts and whole message envelopes over 4 MiB use validated native
metadata and a bounded streaming payload hash. They supply no body-derived
markers, tool name, or tool outcome. If a skipped body could contain tool or
provider evidence, History reports the affected counts as unavailable.
Incident summary refuses an affected scope rather than treating missing
signals as zero. A missing parent or fork target can participate in privacy
suppression but does not create a projected session. The schedule wrapper
accepts a closed mapping of refresh exit codes; private payloads and file
paths do not enter the summary.

The reported daily refresh failure took approximately 192 seconds on a roughly
24 GiB V2 source. Treat these as an operator-reported trigger, not a measured
post-change benchmark. Validate disposable mixed-version and malformed rows,
large/oversized parts, pruned references, concurrent WAL append/checkpoint,
in-place update/delete and database replacement, repeat and interrupted full
rebuilds, privacy invalidation and unchanged History/Incident reader contracts.
Verify atomic publication and retention of the last qualified generation on
failure. Actual host scheduling and rollout require separate approval.

## Visual Evidence

**Text Equivalent.** The boundary table follows source rows to a transaction
and atomic projection, then to the next rebuild and status. A new WAL
append does not revoke the pinned generation; invalid source ancestry or privacy
does. An incomplete rebuild cannot establish complete coverage. Lifecycle updates
the boundary, interaction, state and schema evidence with Distribution when
the source or wrapper changes. No quantitative success is claimed.
