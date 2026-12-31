# Bounded experiment loop

Write the experiment contract before editing:

| Item | Record |
|---|---|
| Objective | One primary metric, units, direction, comparison rule, noise floor and minimum useful improvement |
| Baseline | Exact source revision, input and evaluator versions, command, dependencies, execution environment, seeds and repetitions |
| Invariants | Independent required correctness, coverage, safety and compatibility checks |
| Scope | Authorized write set and private evidence location; frozen evaluator and held-out data outside candidate edits |
| Execution | Approved target, workload, runner and engine configuration, allowed variations and concurrency |
| Limits | Maximum attempts, wall time, per-attempt timeout and convergence rule, justified by variance and required repetitions |
| Spend | Policy, operator authorization and covered experiment or campaign; amount and currency when capped |

## Spend authorization

| Policy | Authority | Before each run | If cost cannot be tracked or bounded |
|---|---|---|---|
| `capped` | Approved monetary ceiling, including an explicit zero | Check that the run fits within the remaining allowance. | Stop before dispatch. |
| `uncapped` | Explicit operator authorization for this scope, e.g. “no financial budget constraints” | No monetary ceiling or per-run financial approval. | Proceed within scope and record cost as `unavailable`. |

If the policy is missing or conflicting, keep planning and resolve it with
the operator before dispatch. Never infer zero or uncapped spend from silence,
logs or artifacts. Carry the policy through baselines, retries, candidates
and held-out verification. Only the operator may change the policy or extend
limits. Launch, scope changes and infrastructure changes retain their own
approval requirements.

For uncapped spend, report cost as telemetry only. Missing pricing cannot
disqualify a candidate or change the execution target. Required measurements
and correctness evidence remain mandatory.

## Execution and comparison

For CI/CD, verify the project's actual CI infrastructure before dispatch.
Run the baseline, candidate evaluations, repetitions and independent holdout
there. A workstation may orchestrate runs and analyze results. Never substitute
a development VM or simulator for CI execution. If the target is unavailable,
report the blocker and pause. Treat prior proxy results as exploratory only.
Record the actual runner and engine for each run; vary them only when the
experiment explicitly tests that change. Protect normal CI capacity with the
agreed concurrency limit.

Reproduce the baseline first. If the same candidate yields incomparable
measurements, improve the measurement design with the owner before tuning.
For timing, compare matched workloads and cache conditions. For stochastic
results, use the declared seeds, repeated measurements and summary statistic.
Report uncertainty and retain all failed attempts.

1. Check remaining attempts, time and applicable spend limits before each run.
   Bound its timeout by the time remaining. Count retries, timeouts and invalid
   results. Reserve capacity for independent verification.
2. Start from the last accepted candidate, or the original baseline if none.
   Test one bounded hypothesis in the owned write set and record its identity.
3. Run the fixed evaluator and independent checks on the exact candidate.
   Keep it as the new incumbent only if it clears the declared improvement
   and noise thresholds against the incumbent and every invariant passes.
   Ties, failures and missing required evidence confer no improvement credit.
   Restore only the candidate's own changes to the last accepted tree; stop
   if the provenance or ownership of a change is uncertain.
4. Append one ledger entry per attempt: hypothesis, baseline and candidate
   identity, evaluator and input identity, observed environment, measurements
   or failure class, invariant results, elapsed time, resource use, spend
   policy, cost or `unavailable`, decision and rationale. Append corrections
   without overwriting earlier entries. Store private logs and inputs under
   the project evidence policy.

Stop when the objective is met, the search converges, an applicable limit is
reached, or the evaluator, scope or prerequisites change. If no candidate
qualifies, report that outcome. Otherwise compare the final incumbent against
the original baseline and its most recent predecessor. Hand off the exact
candidate and ledger for [independent verification](anti-reward-hacking.md).
A kept candidate is eligible for review; it has no promotion authority.
