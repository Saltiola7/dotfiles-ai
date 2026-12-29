# CI/CD observability

Choose one question first: where feedback time goes, which attempts are flaky,
or whether a change improved the required gate. Use existing provider events,
job timings, and test reports. Establish the gate, tested commit/tree, event,
workflow, run, attempt, and lane before joining observations.

| Signal | Measure | Keep separate |
|---|---|---|
| Feedback latency | Event received to final required result | Queue, dependency wait, runner setup, execution, artifact upload, and aggregation |
| Critical path | Longest observed dependency chain ending at the required gate, including evidenced waits | Wall time, summed runner time, and time spent on optional jobs |
| Caches | Hit, partial hit, miss, or unknown per cache layer | Cold and warm runs; setup time attributable to each layer where measured |
| Flakes | First-attempt failures that pass on a comparable retry, over eligible first attempts | Infrastructure retries, persistent failures, and failed attempts with no comparable retry |

Compare like events, revisions or controlled pairs, runner classes,
architectures, runtime versions, and cache conditions. Report sample count,
missing observations, median and tail latency (for example p95) for each
cohort. Keep non-green attempts and cancelled runs visible. Do not sum
overlapping jobs to estimate wall time or assume an uninstrumented phase took
zero time. Use [pipeline redesign](pipeline-redesign.md) if the findings lead
to a gate or coverage change.

Agree flake and latency budgets with the gate owner. Record the sample window,
denominator, threshold, owner, and action. Keep the first failure when a retry
passes. A rising rate can trigger triage or owner-approved quarantine with
replacement coverage and an expiry; a retry or budget does not waive a
required check.

Export only approved fields. Use bounded labels such as stage, result, event
and runner class; keep run and attempt identifiers in scoped records rather
than metric labels. Drop raw logs, command arguments, environment values, test
payloads, and secrets before sharing or export. Check sanitized examples,
missing and duplicate events, retries, cancellation, and clock skew before
using the signal. If the project already uses OpenTelemetry or another
collector, use its approved endpoint, retention and access policy. Otherwise
report with existing local/provider evidence; guidance alone does not install
or authorize a telemetry backend.
