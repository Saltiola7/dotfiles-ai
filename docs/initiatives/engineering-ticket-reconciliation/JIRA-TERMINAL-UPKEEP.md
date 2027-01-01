# Guarded Jira terminal transitions

`TICKET-JIRA-TERMINAL-UPKEEP-001` · elevated · Python and Security.
Lifecycle owns this offline extension of [guarded upkeep](GUARDED-UPKEEP.md)
under INT-029 and INT-032. Use the [plan](JIRA-TERMINAL-UPKEEP.plan.json)
and [profile](../../specs/dbsctr_v3_lifecycle/PROFILE.md).

## Contract

Align grant, adapter qualification, planning and recovery with the Jira
readback contract. Only Jira may share a status between Done and Won't Do.
Bind the exact approved resolution pair to scope and require independent
adapter agreement. Preserve existing scope digests for unbound workflows.
Retain delivery proof, summary, actor, field, transition and close checks.
No real provider calls, consumer data, configuration or automatic sync.

## Visual Evidence

Lifecycle maintains this decision table when transition rules change.

| Input | Required observation |
|---|---|
| Distinct open statuses and shared terminal status with two approved distinct resolution IDs | Plan a single transition with the status and the intended resolution. Read back both. |
| Open status collision, ambiguous or malformed binding, provider mismatch or drift | Hold before dispatch. Never infer an outcome from ordering. |
| Missing, unknown or opposite resolution after dispatch | Preserve the pending evidence. No blind retry, closure credit or reopening. |
| Exact attributable readback after a lost response | Reconcile once and replay without another transition. |
| Legacy distinct statuses or issue labels | Preserve existing behavior and journal compatibility. |

**Text equivalent:** A shared terminal status alone cannot prove which
outcome occurred. Require the approved resolution for that outcome and
all existing evidence. Quantitative charts are inapplicable to these
discrete decisions.

## Delivery

Limit changes to the affected modules in
`private_dot_config/dotfiles-ai/engineering_ticket_upkeep/`, corresponding
`tests/test_engineering_ticket_*.py` and the cycle changelog fragment.
Use synthetic red and green tests for both outcomes, invalid inputs, replay
and legacy workflows. Run the frozen tracker suite including synthetic
Jira shape tests, affected Python 3.14 compilation, pinned ty, publication
checks and hosted CI. Deliver by draft PR and verified merge to `main`.
Revert source together if needed; retain pending journals. Keep the live
pilot blocked until delivery, then privately qualify one mapped Story.
