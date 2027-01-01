## TICKET-JIRA-STATUS-READBACK-001 — Preserve human-owned Jira descriptions

For a mapped Story with a previously approved status-only scope,
`observe_status_only` retains the native document as immutable JSON bytes.
It checks the same site, identity, type, timestamp, workflow and resolution
as managed readback. The observation cannot enter the content editor as
an Issue. No transport, enrollment, write or delivery proof is added.

## Visual Evidence

| Synthetic input | Expected result |
| --- | --- |
| Level-two headings, text, strong or code marks, checklist text and bullet lists up to eight levels | Preserve the document including text runs and list order. |
| Mark, text, nesting or order changes | A different revision even at the same timestamp. |
| Status changes alone | A different revision with identical document bytes. |
| Unknown nodes, invalid scope, malformed or oversized input | Refuse the whole observation. |

**Text equivalent:** Compare the entire retained document before and after
a transition. **Quantitative check:** accept eight list levels, reject
nine, and require zero description changes. The caller must still
establish conditional dispatch and actor attribution. Run the synthetic
Jira and tracker suites on reader changes. Roll back by reverting this
offline reader and its tests; retain existing journals and hold the pilot.
