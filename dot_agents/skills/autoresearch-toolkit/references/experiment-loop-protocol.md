# Bounded experiment loop

Write the experiment contract before editing:

| Item | Record |
|---|---|
| Objective | One primary metric, units, direction, comparison rule, noise floor and minimum useful improvement |
| Baseline | Exact source revision, input and evaluator versions, command, dependencies, execution environment, seeds and repetitions |
| Invariants | Independent required correctness, coverage, safety and compatibility checks |
| Scope | Authorized write set and private evidence location; frozen evaluator and held-out data outside candidate edits |
| Limits | Maximum attempted iterations, elapsed time, and cost; per-attempt timeout and who can approve a new budget |

Reproduce the baseline first. If the same candidate yields incomparable
measurements, improve the measurement design with the owner before tuning.
For timing, compare matched workloads and cache conditions. For stochastic
results, use the declared seeds, repeated measurements and summary statistic.
Record uncertainty and failures rather than discarding inconvenient attempts.

1. Start from the last accepted candidate, or the original baseline if none.
   Test one bounded hypothesis in the owned write set and record its identity.
2. Charge every attempted iteration, including timeouts and invalid results.
   Check remaining time and cost before starting; bound the attempt by what
   remains. If cost cannot be counted or bounded, stop.
3. Run the fixed evaluator and independent checks on the exact candidate.
   Keep it as the new incumbent only if it clears the declared improvement
   and noise thresholds against the incumbent and every invariant passes.
   Ties, failures and missing evidence confer no improvement credit. Restore
   only the candidate's own changes to the last accepted tree; stop if the
   provenance or ownership of a change is uncertain.
4. Append one ledger entry per attempt: hypothesis, baseline and candidate
   identity, evaluator and input identity, exact measurements or failure class,
   invariant results, consumed budget, decision and rationale. Keep previous
   entries when a decision is corrected. Store private logs and inputs under
   the project evidence policy.

Stop when any budget is exhausted, the objective is met, or the evaluator,
scope, or prerequisites change. Compare the final incumbent against the
original baseline as well as the most recent predecessor. Hand off the exact
candidate and ledger for [independent verification](anti-reward-hacking.md).
A kept candidate is eligible for review; it has no promotion authority.
