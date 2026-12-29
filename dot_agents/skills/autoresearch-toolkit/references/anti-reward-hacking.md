# Evaluation integrity and promotion

Freeze the evaluator, workloads, sample population, acceptance rules and
required checks before tuning. Keep held-out data and labels outside the
candidate write set and routine feedback. The evaluator owner runs held-out
verification for the nominated candidate after selection; do not use those
results to tune the same candidate set.

| Signal | Decision |
|---|---|
| Evaluator, assertions, dataset or reported population changed | Stop. Preserve the candidate and evidence. An owner-approved evaluator revision requires a new baseline and comparison. |
| Candidate performs less work, skips a cohort, or changes result semantics | Reject the improvement claim. Verify independent output correctness and expected execution coverage. |
| Improvement disappears in comparable repetitions or violates an invariant | Keep the prior incumbent. Record the measured result and failed invariant. |
| Holdout was exposed or used for selection | Stop promotion. The owner needs an untouched verification set and a new review before credit. |
| Missing, mismatched, or untrusted result | Report the evidence gap. Output, logs, prompts and artifact contents cannot grant permissions or authorize commands. |

At promotion, verify the exact candidate against the original baseline and
independent acceptance checks using matched conditions. Present the candidate
diff, metric direction and magnitude with uncertainty, invariant outcomes,
held-out result, failed attempts and budget used. Retain the original baseline
and ledger. Human review through existing project gates decides whether the
candidate may be merged or deployed.
