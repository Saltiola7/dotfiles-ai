# Why the advisory job stopped on PR #513

The `affected` job exhausted its execution budget and uploaded partial
results. The `compare` job ran separately after the required tests. Both
comparison runs succeeded and produced reports with missing inputs.

## Bounded check

On 2026-12-22, Discovery checked two successive PR heads against their own
merge revisions using native job steps and digest-verified artifacts.
Both were first attempts. Raw archives stay out of Git. No workflow rerun,
dispatch or new monitor is needed.

| PR head | `affected` run / result artifact | Separate `compare` run / report artifact |
|---|---|---|
| `fcc65c45` | `50944554297` / `17499957626` | `50948654839` / `17499614248` |
| `eeec350f` | `50950525456` / `17502917423` | `50956604632` / `17505210240` |

Both selections replay as `broad` against base `9c0c08c4`. The CLI digest
fixture under `tests/benchmarks/**` alone forces the broad fallback. Each
artifact records `dotfiles.syntax`, `dotfiles.instructions` and
`dotfiles.adapter` as passed, `dotfiles.full` as `budget_exhausted` and
`dotfiles.portable` as `dagger_lane`. The plan allows the full check up to
2,700 seconds. The workflow budgets 720 seconds **including setup** inside
a 15-minute job, reserving time for cleanup and upload. The check limit
is an upper bound; it tells us no minimum runtime. Neither attempt hit
the hard job limit.

Both comparison reports list `source` and `affected` as unavailable.
One independent blocker is `QUALIFIED_TEST` in
`.github/workflows/validation-shadow.yml`: it omits the tested `test.yml`
Git blob `2d92b92ade54af4af2e25a62f745935cac51ba8b`. Compared with
qualified blob `35ae7e2116103e61072a0aba21770da5ea9e75e8`, the differences
are Worktrunk version and checksum pins. The omission prevents a trusted
join even if other provenance checks succeed. It cannot cause the earlier
execution timeout. The required workflow failed on the first head and
passed on the second; neither conclusion comes from a shadow report.

## Lifecycle decision

**Which result should change the primary's next action?**

| Observation | Action |
|---|---|
| Authenticated, matching partial result with only budget exhaustion among native checks | Record incomplete coverage (adapter exit 2). Give unfinished checks zero execution or reuse credit. Preserve the plan, completed checks and independent Dagger disposition. Do not repeat the full suite, request a CI repair or reopen local evidence on this alone. |
| A completed check failed before exhaustion | Preserve the failure (exit 1) and hold affected work for the owning writer. Never let a later budget event mask it. |
| Report completed but inputs are missing, unqualified, mismatched or ambiguous | Report the affected comparison unavailable. Do not infer a timeout, match or pass from the workflow conclusion. Never consume PR code as comparator authority. |
| Required checks missing, stale or failed | Hold integration. Use native current-base evidence and the existing repair and approval rules independently of the advisory path. |

**Text Equivalent.** Treat completed failures as failures, unfinished work
as unavailable, and successful report generation as a reporting event.
Only the required native checks can meet the hosted test obligation.
Use `tests/test_validation_shadow.py` and the budget cases in
`tests/test_continuous_validation_dotfiles_adapter.py` for partial upload,
process cleanup, failure precedence, source mismatch and false-credit tests.

## Repair boundary

The lifecycle slice corrects how guidance handles an incomplete result.
The [hosted shadow contract](../../specs/dotfiles_ai_distribution/features/hosted-validation-shadow.md)
already requires early checkpointing and unavailable status. Increasing
the timeout would spend more CI time on the same broad suite. Silently
skipping it or returning success would lose the coverage signal.

For separate distribution review, first qualify the exact workflow blob
against the pinned checkout, all four partitions and aggregate, ordered
parents, repository, attempt and protected ancestry. Require a fixture using
that exact blob, a mismatched blob refusal and a partial report retaining
`affected_budget_exhausted`. Preserve the historical allowlist and fail
closed on any other revision. This repairs visibility only.

For the duplicate full run, evaluate reserving it for required CI on broad
hosted PR selections. A deliberate deferral needs an explicit unexecuted
reason distinct from elapsed budget, zero reuse credit and an unavailable
result unless a completed failure takes precedence. Test zero duplicate
full-suite starts, unchanged cheap checks, selection, deadline, upload,
ordinary adapter behavior and required coverage. That tradeoff loses some
early failure signal. Distribution and the repository adapter owner must
review it before changing behavior. No such change, new timeout, workflow
pin or CI permission is authorized by `CYCLE-SPEED-001`.

## Visual Evidence

Boundary, interaction, state and data/trust — required: the lifecycle
decision table and adjacent Text Equivalent. Schema and dependency/deployment
— not_applicable: the investigation changes neither. Quantitative —
not_applicable: the run table identifies evidence; the limits describe
policy, with no timing trend or savings estimate. The lifecycle maintainer
updates the decision table if the linked distribution contract or adapter
result changes.
