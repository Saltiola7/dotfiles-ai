# AUTORESEARCH-TOOLKIT-001 — Add bounded autoresearch guidance

Add a portable router and two playbooks covering fixed evaluations, hard
experiment budgets, auditable keep/revert decisions and independent holdout
verification before human promotion. One-shot profiling and routine bugfixes
retain their current routes.

Offline routing cases and disposable chezmoi delivery checks cover the new
bundle. Implementation: `8e3a209b`. Delivery: draft PR to `main`. No
experiment runner, background job or host configuration ships in this slice.

## Visual Evidence

See the [experiment state table](../features/autoresearch-toolkit.md#visual-evidence).
**Text Equivalent.** Compare candidates to a fixed baseline, keep only verified
improvements, and stop at the declared budget or when evaluation integrity
fails. Human review controls promotion. Quantitative: not applicable; no
optimization result is claimed.
