# Pipeline redesign and qualification

Inventory the current gate by event, check name, test or build obligation,
runner/architecture, runtime and authority. Include direct dependencies, shared
fixtures, services, packaging and publication checks. Separate PR feedback,
merge queue, main, nightly and release obligations. A nightly can reveal
regressions but has a different feedback and enforcement contract from a PR gate.

## Measure the critical path

Use representative PR and main attempts. Record event-to-required-green,
queue, runner and dependency setup, test execution, upload and aggregation.
Use job timestamps and the dependency graph to find the longest path. Report
wall time separately from summed runner time. Record cache evidence for each
relevant layer and examine cold, warm and slow attempts separately. Label
historical replay as an estimate and report missing strata. Keep one variable
per comparison, with runner image, architecture, resource class, input tree,
toolchain and cache conditions matched or identified as confounders. Compare
Dagger and native execution only after establishing the native baseline and
confirming each graph reached its terminal result.

## Preserve coverage

- For sharding, use complete same-attempt test receipts to weight whole modules
  or existing fixture groups. Freeze a deterministic allocation, measure it
  on unseen runs, and define a stable destination for new modules. Preserve
  full collection and verify the disjoint union of execution identities equals
  the independent expected inventory. Bind manifests and test reports to the
  tested source, run, attempt, lane, runtime and selection authority. Reject
  incomplete, duplicate, mixed, stale or failed evidence, including native
  job failures. Keep time for collection, variance, cleanup and uploads.
- For affected testing, derive the changed paths from the intended source
  comparison. Include both sides of renames and the paths of deletions. Walk
  reverse dependencies through transitive dependents. Exercise shared CI,
  tools, lockfiles, generated inputs, fixtures and graph changes. Document the
  conditions under which a docs-only or unaffected claim is defensible.
  Unknown ownership, incomplete diffs, missing graph evidence, partial
  execution and timeout require full fallback. Treat known unaffected and
  unknown outcomes distinctly at the aggregate gate.
- Shadow the candidate against the authoritative full gate on the same tested
  tree. Compare selected and executed identities with outcomes. Attribute each
  full-only failure to an omitted test, non-test stage, environment divergence
  or unresolved evidence. Include genuine failing examples or controlled
  project-owned regression cases. Green-only matches do not estimate misses.
  Missing, cancelled, timed-out or incompatible pairs need their own denominator.

## Qualify and roll back

Agree acceptance criteria before trials. Require no unexplained coverage
loss or candidate-green/full-red cases in the qualified cohort, explicit
fallback and cancellation outcomes, and an observed change in the target
feedback metric without unacceptable tail regression. Keep the native gate
authoritative during shadow evaluation. Document gate identities, ownership,
evidence retention, cutover authority, rollback triggers and how to restore the
baseline. Rollback must preserve required coverage through in-flight runs.

References: [GitHub workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax),
[Dagger CLI](https://docs.dagger.io/reference/cli/),
[Dagger SDKs](https://docs.dagger.io/reference/sdks/).
