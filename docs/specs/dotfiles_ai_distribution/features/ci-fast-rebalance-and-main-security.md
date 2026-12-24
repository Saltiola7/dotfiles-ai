# Faster GitHub validation with equivalent coverage

`GH-CI-FAST-001` · Distribution · elevated risk · [Engineering Profile](../PROFILE.md).
Source draft for the existing GitHub repository. Distribution owns workflow and
partition changes; lifecycle owns the evidence and publication contracts.

## Execution and protection

- Retire `.github/workflows/validation-shadow.yml` from PR execution and remove
  only workflow-specific references and tests that no longer apply. Preserve the
  continuous-validation library, adapter, benchmark fixtures and evidence
  contracts for later Dagger work. Dagger migration is out of scope.
- Rebalance `.github/workflows/test.yml`, `tests/ci_shard.py`, and
  `tests/ci_shard_allocation.json` using hosted per-test durations where available.
  Prefer more workers with measured fixture-aware balancing; if the large
  lifecycle module alone exceeds the target, split it at existing fixture/class
  boundaries or prove an equivalent deterministic sub-shard. Keep the Python
  coverage of scheduled/manual lanes and exact Worktrunk/runtime qualification.
- Deduplicate early publication and instruction identities under the existing
  [execution contract](validation-execution-performance.md). Preserve early
  failure behavior and retain per-partition evidence. Fold early execution into
  reconciliation exactly once: the selected and completed identity union must
  equal the required collected union, with explicit skips and collection
  dispositions and no silent omissions, duplicates, or count-only substitute.
  Changed inputs, failure, missing evidence or incompatible order/fixtures
  must fail closed.
- Keep the five currently protected check contexts satisfiable on the source
  transition. Auxiliary workers can be added behind stable protected partition
  summaries and the existing aggregate; they do not count as a passing summary
  unless all delegated work passes and reconciliation agrees. Reverify strict
  base protection and exact tested head. Any replacement of protected contexts
  needs a separately approved protection transition backed by equivalent checks.
- Move Semgrep to pushes to `main`, scheduled execution and manual dispatch.
  Remove the five-minute integration timer while integration is disabled; retain
  legitimate manual and completion events and reconcile `workflow_run` names
  against the final trigger inventory. CodeQL is currently hosted Default Setup
  (`dynamic`), not a checked-in workflow. Verify its effective triggers and
  record the settings-owner action if main coverage cannot be controlled here.
  Changes to hosted security settings are outside this source draft.

## Acceptance and rollback

Collect exact source, runtime, attempt, partition identities and timing for the
candidate and a comparable native baseline. Aim for a slowest shard of 10–12
minutes or less and approximately 8–11 minutes for routine PR validation where
the hosted critical path permits. Report actual elapsed time, setup, queue,
test time and remaining bottlenecks separately. Do not claim a latency win from
estimates, a different workload, or passing a subset. Exercise missing, duplicate,
misassigned, failing and stale evidence, disabled integration, and the new
security trigger matrix. Include affected Python typing and committed-snapshot
publication/privacy checks. Roll back workflow and allocation together while
retaining branch protection and the last complete evidence.

## Visual Evidence

| Baseline indicator | Observed or reported | Decision |
|---|---|---|
| Partition 0 elapsed | 34–40 min; one verified attempt took 33 min 45 s | Measure and rebalance the slow tail first. |
| Partition 1 elapsed | 10–14 min; one verified attempt took 14 min 5 s | Use the disparity to select candidates, not as proof of equivalence. |
| New slowest-shard target | At most 10–12 min | Verify only against complete reconciled hosted evidence. |

**Text Equivalent.** Every worker hands exact identity evidence to the
existing protected summaries and reconciliation; a worker gap blocks delivery.
Security moves to the stated main/scheduled/manual ownership; no change to
protected checks or routing defaults is implied. The table supplies the
baseline and target; it is not a performance prediction.

Quantitative evidence uses the table. Interaction, state, dependency and trust
concerns are captured in the execution sequence and protection rules; no new
persistent schema or runtime topology is introduced. Distribution maintains
this evidence when allocation, triggers or required-check ownership changes.
