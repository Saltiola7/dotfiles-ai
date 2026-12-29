# PRIMARY-CONTINUITY-001 — Keep independent work moving after a model change

Build and Discovery share the [primary model continuity rule](../../../../dot_agents/skills/dbsctr/SKILL.md#primary-model-continuity).
Keep the original conversation, worker assignments and approval boundaries.
Report the blocked step, work still proceeding, any decision needed and the
next step. Resume in place after verifying the restored binding and current
state.

Gate Commit `f7c44378` includes the guidance and three regression tests.
The instruction and delegation checks ran on Python 3.14. No gate exceptions.
Delivery: draft PR to `main`. No release, installation or live session change.
The managed update owner can restore the previous instruction set together.

## Visual Evidence

| Observation | Action |
| --- | --- |
| Required model binding changed or cannot be verified | Hold the affected step and its dependents. Preserve the existing grant. |
| Independent work remains | Verify prerequisites, permissions, ownership and outstanding effects before proceeding. |
| Binding restored | Check identity and state. Continue from verified evidence without replay. |

**Text Equivalent.** A model change blocks work that requires the missing
binding. Independent work keeps its own checks. Quantitative evidence is
inapplicable because this change makes no performance claim.
