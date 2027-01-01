# Ready-merge delivery qualification

Discovery handoff for `ready-merge-delivery`. State: **blocked on existing
delivery-owner qualification**. This document grants no publication, merge,
enrollment, preference, grant or administrator authority.

## Outcome and ownership

DBSCTR must obtain a verified delivery fact for an accepted Story without
treating a published or merged PR as sufficient by itself. That fact comes from
the existing delivery path, not a second tracker pump or merge engine.

| Owner | Responsibility |
|---|---|
| DBSCTR Lifecycle | Consume a verified delivery fact in outcome progress and completion; keep the Story open until required scope, acceptance evidence and follow-ups are settled |
| Existing delivery owner | Qualify the effective ready-PR route, installed generation, native protections and merge proof for the exact repository |
| Tracker provider boundary | Receive only approved metadata and evidence references; never grant merge, board or publication authority |

Reuse [automatic delivery](../../specs/dbsctr_v3_lifecycle/features/automatic-delivery.md),
[complete at verified merge](../../specs/dbsctr_v3_lifecycle/features/draft-merge-completion.md),
[engineering ticket upkeep](../../specs/dbsctr_v3_lifecycle/features/engineering-ticket-upkeep.md),
[ticket reconciliation](../../specs/dbsctr_v3_lifecycle/features/ticket-reconciliation.md),
the [integration coordinator](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md)
and the [runtime adapters](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md).
No scheduler, queue, CI producer or provider adapter is added here.

## Current evidence

Source baseline `89842205`. Subsequent source through `4061ab11` does
not qualify installed delivery. Draft #506 still needs a verified correction.

| Requirement | Evidence | Disposition |
|---|---|---|
| INT-017: ready publication and exact-candidate reconciliation | Existing coordinator source and lifecycle source exercise an explicitly selected ready publication, exact-head transition, ordinary merge dispatch and follow-up readiness. Eight focused lifecycle tests passed on this evidence review. | Source capability exists; no installed target qualification is claimed. |
| INT-018: ordinary merge and restrictive exception | Integration coordinator and GitHub protection-reader source are on `main`. The enabled coordinator state is off. | Ordinary target remains unqualified; no exception is requested. |
| INT-007: verified completion | The draft path has merged receipt evidence, including #504. The lifecycle verified-merge contract is deliberately limited to a bound GitHub `draft_pr` plan, and a coordinator outcome does not replace its stored observation. | Review merged, but required ready-path outcome consumption and target qualification remain unproved. |
| INT-019: qualification before effective delivery | The new preference selects ready delivery only on a qualified route. The checked-in coordinator configuration is disabled. The parity Initiative owns installed GitHub delivery. | **Open blocker.** Keep Wave 5 with Discovery until the verified outcome reaches the tracker. |

This is a blocker in the delivery owner's existing work, not evidence for a new
tracker implementation or a hidden draft fallback. A test double, local recipe,
successful source suite, another cycle's draft merge or an administrator UI merge
does not close it.

## Acceptance evidence to collect

The delivery owner records private, target-scoped evidence. Only safe references
and outcomes may enter this public Initiative.

| Case | Required observation |
|---|---|
| Ready publication | An approved source cycle selects the qualified ready route and publishes exactly the approved head and base. A missing qualification, invalid grant or disabled enrollment refuses before native mutation; it does not silently publish a draft. |
| Current candidate | The exact head, current base, effective protections and required check attempts are re-observed. Red, missing, stale, wrong-producer or bypassed authority blocks merge. |
| Ordinary landing | Verify a confirmed current turn, separate protection reader and non-admin writer, provider refusal on concurrent base movement and one merge commit with ordered parents `[base, head]`. Verify the tested tree, source inclusion and post-merge CI before accounting. |
| Installed recovery | Verify paired inert role delivery, declared enrollment, schema 7 recipe and a real dependent pair. Recover the same grant and journal across a pilot controller restart after the first delivery. Prove exactly one first launch of the second member. Preserve running OpenCode. |
| Repair and independent work | A bounded repair or refresh creates a new revision without erasing the original source. Unrelated eligible work can continue; exhausted authority or external impediment retains pending work and releases the waiting checkout only under the existing contract. |
| Tracker fact | Outcome progress consumes the verified delivery and required acceptance evidence. Publication alone keeps the Story in review; a pending correction keeps it open; a new linked outcome never reopens a closed Story. |
| Authority boundary | A restricted administrator exception remains confined to a separately approved private Jira consumer's exact repository and operator-authored PR. It cannot be inferred for dotfiles-ai, Forgejo or this slice. |
| Disable and recovery | Disabling blocks new ready publication and admissions without losing accepted work or turning an uncertain mutation into a duplicate. Existing records retain their original contract. |

## Exit and handoff

The blocker clears only when the delivery owner accepts installed target evidence
for ready publication, exact-candidate checks, ordinary protected merge, outcome
correlation, recovery and rollback, and records where the tracker consumes that
verified fact. Then update INT-019, change this slice from `blocked` to the
applicable next state or `delivered`, refresh the manifest and linkage, and rerun
`initiative-check`.

This slice gates **unattended Auto ready-merge Story closure** only. Under
INT-030 and INT-032, visibility-first `#450` status indexing and supervised
provider rollouts (`github-story-inventory` → `github-issues`, then
`jira-terminal-upkeep` → `jira-pilot` starting with one existing mapped Story)
may proceed using existing verified-merge proofs (`draft-merge-completion.md`)
without claiming Auto qualification. Bind one documented target per pilot,
approved fields and transitions, minimal reversible records, cost limit and
recovery before live access. Require independent readback of content, lineage,
coverage and restoration. Unknown effects, an ambiguous write or missing
authorization hold that pilot. No unrelated board edits, administrator bypass
or Wave 9.
