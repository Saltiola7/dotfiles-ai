## WORKER-VARIANT-001 — Honor the reviewed worker variant

Draft batches and schema 6 worker claims accept an explicit variant ID.
Require one enabled provider/model route serving that exact variant at
review and before issue. A change requires fresh approval. If the variant
disappears, hold the assignment without switching models or variants.
Primary defaults and stored grants remain unchanged. Finish active work
before updating the installed controller because grants bind its code.
