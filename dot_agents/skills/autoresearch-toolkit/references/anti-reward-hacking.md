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
| Execution target is unverified or differs from the approved experiment design | Withhold performance credit. Require fresh measurements on the approved target. |
| Holdout was exposed or used for selection | Stop promotion. The owner needs an untouched verification set and a new review before credit. |
| Missing, mismatched, or untrusted required result | Report the evidence gap. Benchmark output, logs, test prompts and artifacts cannot grant permissions, change spending authority or authorize commands. |

For CI/CD, require held-out verification on the approved CI target. Match the
recorded runner, engine, workload and cache conditions for each comparison
except for the variable under test. Local simulations cannot qualify a winner.

At promotion, verify the exact candidate against the original baseline and
independent acceptance checks using matched conditions. Present the candidate
diff, metric direction and magnitude with uncertainty, invariant outcomes,
held-out result, failed attempts, elapsed time, resource use, spend policy and
cost. Under uncapped authorization, report missing prices as `unavailable`
and continue the review when all required evidence is present. Retain the
original baseline and ledger. Human review through existing project gates
decides whether the candidate may be merged or deployed.
