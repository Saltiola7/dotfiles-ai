## WORKER-VARIANT-001 — Honor the reviewed worker variant

Draft batches and schema 6 worker claims accept an explicit variant ID.
Require one enabled provider/model route serving that exact variant at
review and before issue. A change requires fresh approval. If the variant
disappears, hold the assignment without switching models or variants.
Primary defaults and stored grants remain unchanged. Finish active work
before updating the installed controller because grants bind its code.

## Visual Evidence

| Worker request | Decision |
| --- | --- |
| One enabled route serves the exact approved model and variant | Allow the assignment if all other checks pass |
| The approved variant disappears before issue | Hold the assignment |
| The requested model or variant changes | Require fresh approval |

**Text Equivalent.** The controller checks the exact approved pair again
before issue. It holds work if the variant disappears and requires a new
approval to switch models or variants.

Quantitative evidence is inapplicable because this change makes no performance claim.
