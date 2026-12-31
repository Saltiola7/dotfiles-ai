# AUTORESEARCH-TOOLKIT-002 — Separate spending authority from execution limits

Operators can explicitly approve uncapped spend for an experiment or campaign.
Missing pricing is recorded as `unavailable` in that scope. Capped runs still
require a verifiable remaining allowance. All runs retain attempt and time
limits, independent evaluation and human promotion review.

CI experiments use the approved CI target throughout. An unavailable target
blocks execution. Development VM and simulator timings cannot qualify a change.

## Visual Evidence

See the [experiment state table](../features/autoresearch-toolkit.md#visual-evidence).
**Text Equivalent.** The operator chooses the spending policy. The experiment
keeps its execution target and operational limits under either policy.
Quantitative: not applicable; this guidance makes no performance claim.
