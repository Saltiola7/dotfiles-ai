# OpenCode V2 History opaque payload fallback

`HISTORY-V2-OPAQUE-FALLBACK-001` · elevated · Lifecycle source draft.
Use the [Lifecycle Engineering Profile](../PROFILE.md) and the delivered
[snapshot rebuild contract](history-v2-refresh-reliability.md). Lifecycle owns
the V2 source reader, projection, and History/Incident evidence. Distribution's
scheduler and its typed failure interface stay compatible.

## Trigger and scope

A live rebuild on a roughly 24 GiB V2 source returned
`unsupported_history_source` after 360 seconds. Operator feedback places the
failure after the structural metadata pass. Static inspection identifies the
remaining row-local abort paths, but the exact failing row and branch are
unconfirmed. Use disposable fixtures; live payload inspection and refresh are
outside this source draft.

| Boundary | Outcome |
|---|---|
| Native row admission | Validate SQLite schema, rowids, session and message identity, parentage and ownership, sequence and ordinal uniqueness, native creation time, storage class, and privacy first. Preserve existing validated pruned-lineage handling. An unrecognized but bounded native type label is an interpretation issue. Missing identities, corrupt row relationships, unsupported SQLite layouts, known invalid parent kinds, privacy contradictions, and unreadable source bytes remain fatal. |
| Typed interpretation | Decode trusted-shape text within the existing per-row limit, aggregate per-message decode budget of 16 MiB, and 4,096 materialized-part cap. Interpret ordinary rows as before. Unsupported JSON, structured or missing user text, malformed inner timestamps, unknown part or state labels, and unproven `callID`/`id` or `tool`/`name` variants yield opaque evidence at the smallest independently trustworthy scope. Do not infer a call or outcome from an alias. |
| Mixed inline and split storage | Process native identities and ordinals deterministically. Duplicate structural ordinals remain fatal. A duplicate or conflicting payload call across inline and split storage grants no duplicate or ambiguous tool evidence. If independence cannot be established, mark the containing message opaque. |
| Limit exceeded | After a decode or materialization budget is reached, fold remaining rows into deterministic payload digests with bounded reads and deadline checks. Do not grow the materialized list or accumulate raw bodies. Bind hashes and ordering to the admitted row metadata; opaque coverage is never counted as successful decoding. |
| Publication and readers | Unaffected messages still contribute their verified evidence. Reuse the existing unavailable count and affected Incident-scope refusal for evidence a skipped body could contain. No phantom sessions, markers, failures, complete counts, or zero-filled metrics. Qualify the same structural-versus-payload decisions on rebuild and live V2 read paths. Snapshots remain full, bounded, and atomic; failed preparation retains the last qualified generation. |

## Acceptance

- Prove both sides of the 4 MiB per-body decision, the 16 MiB cumulative limit,
  and the 4,096-part cap. Exercise ordinary evidence before and after opaque
  rows, dual-written calls, conflicting aliases, unknown bounded labels,
  invalid JSON, structured user text, and float or null inner clocks.
- Prove that invalid IDs, duplicate structural ordinals, wrong ownership,
  broken privacy or snapshot invariants, and a timeout cannot become opaque
  success. Verify retained generation after failure and repeat rebuild parity.
- Check exact-body hash sensitivity and deterministic ordering without retaining
  a body sentinel, native call labels, paths, or private payload fragments in
  stored material, reported errors, or published evidence. Exercise existing
  scheduler errors, History and Incident compatibility, scoped typing,
  and committed-source publication/privacy checks.
- Reuse `dot_local/bin/executable_dbsctrctl`, V2 disposable projection fixtures,
  and affected reader and scheduler contract tests. Incremental continuation,
  timer changes, adapter packaging or activation, and `INT-103` routing changes
  are separate. The managed adapter `package.json` remains a control-plane
  follow-up. Host rollout and a live rebuild require separate approval.

## Visual Evidence

| Concern | Plan |
|---|---|
| Boundary, interaction, state, and data/trust | Required: decision flow below, owned by Lifecycle. |
| Schema and deployment | Not applicable: retain the native reader, existing projection schema, and installed schedule. |
| Quantitative | Required: fixture assertions at each stated resource bound. The reported 360 seconds is context, with no performance acceptance claim. |

```mermaid
flowchart TD
    accTitle: V2 History row admission and publication
    accDescr: Invalid source structure or incomplete rebuild retains the previous generation. Valid rows yield either typed facts or opaque metadata and hashes before atomic publication.
    A["Pinned SQLite read snapshot"] --> B{"Structural and privacy checks pass?"}
    B -->|"No"| F["Retain previous generation"]
    B -->|"Yes"| C{"Payload supports bounded interpretation?"}
    C -->|"Yes"| D["Project verified facts"]
    C -->|"No"| E["Project opaque metadata and hashes; mark affected counts unavailable"]
    D --> G{"Rebuild complete before deadline?"}
    E --> G
    G -->|"Yes"| H["Atomically publish generation"]
    G -->|"No"| F
```

**Text Equivalent.** Admit row ownership and privacy inside a pinned source
snapshot first. A structurally valid row gives verified facts or opaque metadata
with unavailable coverage. Publish only after completing the bounded rebuild;
otherwise preserve the prior generation. Update the diagram when these
admission or activation decisions change.
