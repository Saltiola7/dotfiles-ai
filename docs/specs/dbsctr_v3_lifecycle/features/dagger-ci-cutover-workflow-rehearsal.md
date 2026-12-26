# Dagger CI Thin-Wrapper Workflow Rehearsal

Status: Ready for Build on 2026-12-25 (`INT-001`..`INT-004`) for initiative
[`ci-workflow-rehearsal`](../../../initiatives/ci-workflow-rehearsal/README.md),
slice `ci-workflow-rehearsal` (context `dbsctr_v3_lifecycle`, risk `elevated`,
delivery `draft_pr`). It completes workstream **T** of the
[Dagger CI cutover](dagger-ci-cutover.md#cutover): rehearse the exact workflow
change in both directions. The execution-policy half landed in #535.

## Problem, Goals, and Non-Goals

The cutover will reshape `.github/workflows/test.yml`. Today fifteen workers and
an early worker each run one fixed shard, and the `test (3.14)` aggregate verifies
receipts for all sixteen. After the cutover a gate job first computes the `#453`
execution plan with the delivered `verify_cutover_gate.py`; only the shards the
plan names run, and the aggregate verifies coverage against the plan. That job
sequence has never run on GitHub Actions.

- **Goals:**
  1. Prove the proposed job sequence on GitHub Actions in both directions, under
     a non-required workflow, while the required check runs unchanged (INT-001).
  2. Make "exact" mechanical: the production `test.yml` is rendered from the
     rehearsal workflow through one closed set of differences (INT-002).
  3. Let the aggregate verify coverage against a plan, with its default
     unchanged (INT-003).
  4. Supply verified and selective evidence from a rehearsal-only fixture tool
     built on the real `#453` record types (INT-004).
- **Non-Goals:**
  - Modifying `.github/workflows/test.yml`, branch protection or any required
    context. The cutover slice makes that change.
  - Provisioning the publisher, its credential or the trusted publication
    channel. The owner decides those at the protection review.
  - Minting evidence that any required check accepts. The required check never
    reads what this slice produces.

## The rehearsal workflow

`.github/workflows/test-cutover-rehearsal.yml` runs on `pull_request` and only
when its own files change. It obeys the repository's
[workflow hardening contract](../../../../tests/test_gha_workflow_hardening.py):
read-only permissions, non-cancelling concurrency, a bounded timeout on every
job, SHA-pinned actions and checkouts without persisted credentials. It is
registered in that contract's inventory.

| Job | Does | In the production render |
|---|---|---|
| `rehearsal-gate` | For each scenario, builds the candidate from the run's own GitHub context, obtains evidence, runs `verify_cutover_gate.py` and writes the plan | `cutover-gate`, once |
| `rehearsal-shard` | A dynamic matrix of `(scenario, shard)` pairs drawn from the plans; each job runs today's partition step and keeps its evidence under a scenario-prefixed name | `test-early` and `test-shard`, drawn from the one plan |
| `rehearsal-aggregate` | Per scenario, checks the plan against the expectation below and verifies partition evidence for exactly the shards the plan named | `test`, the required context |

No job in the rehearsal workflow is named `test (3.14)`, so it cannot satisfy the
required context. The candidate is the run's real merge commit: repository,
target ref, predecessor and head from the merge commit's parents, the tested
commit and tree, ordered parents, actor, fork flag, the current attempt, and the
policy digest. The required checks are `shard-0` to `shard-15`, which the
delivered gate maps to the hosted shards of the same numbers.

## Scenarios

| Scenario | Toggle | Evidence supplied | Plan the gate must emit | Shards that run | Gate exit |
|---|---|---|---|---|---|
| `cold` | `CI_DAGGER_CUTOVER_DISABLED=true` | none | `cold_hosted_full`, `cutover_disabled_by_operator` | all 16 | 0 |
| `enabled` | unset or `false` | none, local execution unavailable, ownership settled | `hosted_dagger_full`, `local_unavailable_ownership_settled` | all 16 | 0 |
| `verified` | unset | every required check verified by a direct trusted execution | `verified_zero_execution`, `all_obligations_verified` | none | 0 |
| `selective` | unset | fourteen of sixteen checks verified | `selective_hosted_uncovered`, `selective_reuse_uncovered_obligations` | the two uncovered | 0 |
| `held` | unset | policy holds integration | `refused`, `integration_window_held`, `hold_integration=true` | none | 1 |
| `tampered` | unset | one proof with an altered digest | `refused`, a typed refusal reason | none | 1 |

**Text Equivalent:** With the toggle on, the workflow runs every shard cold. With
it off and no evidence, it still runs every shard through the hosted fallback.
With complete evidence it runs no shard. With partial evidence it runs only what
is missing. A held window or a tampered proof refuses and runs nothing. In every
row the producer of the aggregate is this workflow's own job, never the required
context.

The `enabled` scenario exists because a repository variable set to the string
`false` must behave as enabled, never as an invalid toggle. The workflow passes
the toggle to the gate only in the gate's closed vocabulary, and the scenario
pins that.

## Evidence for the rehearsal

`verified` and `selective` need evidence bound to the live candidate, so it is
minted in the gate job at run time by a rehearsal-only tool under `.github/ci/`.
The tool builds real `ImmutableExecution`, `EquivalenceProof` and `FreshDecision`
records with the delivered `ci_decision_records` builders, modelled on the
helpers in `tests/test_verify_cutover_gate.py`. It refuses to run without an
explicit rehearsal acknowledgement, prints a rehearsal label on every line it
emits, and lives only in the paths named in [Retirement](#retirement). The
required check never reads its output.

## The production render

`.github/ci/render_cutover_workflow.py` turns the rehearsal workflow into the
intended production `test.yml`. Each difference is marked in the rehearsal file
by a comment carrying a delta id, and the renderer accepts exactly these:

| Delta id | Rehearsal | Production |
|---|---|---|
| `workflow-name` | the rehearsal name | `test` |
| `triggers` | `pull_request` on the rehearsal's paths | today's triggers, unchanged |
| `job-name` | `rehearsal-` prefix | today's job names |
| `scenario` | the scenario axis and scenario-prefixed evidence names | one run, today's evidence names |
| `evidence-source` | the fixture tool | `.github/ci/fetch_cutover_bundle.py`, see below |
| `expectation` | the rehearsal's own expected-mode assertions | none |

The renderer refuses an unknown delta id and a difference it was not told about.
Its output is committed as `tests/fixtures/cutover_workflow/test.yml.expected`,
and a test asserts that the render equals that file byte for byte. The cutover
slice makes the real `test.yml` equal this render.

The `evidence-source` contract is fixed here and implemented by the cutover
slice once the owner selects the publication channel:
`.github/ci/fetch_cutover_bundle.py --candidate FILE --status-context NAME
--producer-id ID --app-id 15368 --output FILE` exits `0` having written a
bundle, or exits `0` having written nothing when no trusted decision exists. It
is the only step of the production render that the rehearsal replaces.

## Planned coverage

`tests/ci_shard.py verify` gains `--plan FILE`. With it, the verifier requires
an executable plan (gate exit `0`, `hold_integration` false), then verifies
partition evidence for exactly the shards in `hosted_shards_to_run` and refuses
any other shard's evidence. Without it, behaviour is unchanged: all sixteen
shards, as today's required check uses it. The per-shard checks are reused, not
duplicated: identity, same attempt, counts and JUnit.

## Behaviour

1. **Given** the rehearsal on its draft PR, **when** every scenario completes,
   **then** each aggregate reports its expected mode and shard count from the
   table above.
2. **Given** `verified`, **when** no shard ran, **then** the aggregate passes,
   because the plan named no shard.
3. **Given** `held` or `tampered`, **when** the gate refuses, **then** no shard
   job is created and the aggregate records the refusal.
4. **Given** a plan naming shards 3 and 11, **when** evidence exists for 3, 11
   and 7, **then** `verify --plan` refuses; **given** evidence for 3 and 11
   only, it passes; **given** either missing, it refuses.
5. **Given** `verify` without `--plan`, **when** evidence covers all sixteen
   shards of one attempt, **then** it passes exactly as today.
6. **Given** the rehearsal workflow and the committed render, **when** the
   renderer runs, **then** its output equals the committed file; **given** an
   unmarked difference or an unknown delta id, it refuses.
7. **Given** the fixture tool without its acknowledgement, **when** it is
   invoked, **then** it exits non-zero and writes nothing.

## Coordinator placement and rollback

Workstream T also records where the one coordinator runs and how it is rolled
back. That record is not source; it lives in the cutover's Discovery README
under *Coordinator placement and rollback*, for the owner's confirmation at the
protection review.

## Retirement

The cutover slice, or a slice it names, removes the rehearsal workflow and the
fixture tool once the real `test.yml` equals the production render. The fixture
tool must therefore live only under `.github/ci/` in files whose names begin
with `rehearsal`, and the renderer with its structural test may stay.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `not_applicable` | No new trust boundary; the required check is untouched and reads nothing from the rehearsal. |
| Interaction | `required: table` | The job table and the scenario table state the sequence and its outcomes. |
| State | `not_applicable` | The plan is an immutable record produced by the delivered gate. |
| Data/trust | `required: table` | The evidence section states where each scenario's evidence comes from and who may read it. |
| Schema | `not_applicable` | Reuses the delivered `CutoverExecutionPlan` and `#453` records. |
| Dependency/deployment | `required: Initiative DAG` | T precedes the owner protection review and the cutover in the [delivery DAG](../../../initiatives/dagger-ci-cutover/README.md#delivery-dag). |
| Quantitative | `not_applicable` | The rehearsal compares modes and shard counts; no measured duration is claimed. |

**Text Equivalent:** The rehearsal proves on GitHub Actions that the gate can
shrink, empty or refuse the shard matrix and that the aggregate verifies exactly
what the plan promised, while the required check keeps running all sixteen
shards.

## Risks and Validation

- **Risk (`elevated`):** A tool that mints gate-valid evidence lives in the
  repository. Mitigated by the acknowledgement flag, the rehearsal label, the
  confined path, the retirement rule above and the fact that the required
  check never reads a bundle from the working tree.
- **Risk:** A dynamic matrix that is empty, or a refusal, must skip cleanly.
  A refused gate may not leave a pending aggregate.
- **Validation:** renderer, verifier and workflow tests written first, the
  hardening contract, and the existing suites for the gate, the shard runner
  and the workflow inventory. Then the hosted rehearsal on the draft PR. Its
  evidence exists only after publication, so `deploy` and `operate` are not
  applicable in the gate plan; the coordinator verifies each scenario's mode and
  shard count from the hosted runs and the owner reviews them before any merge.
  `maintain_retire` is required and is recorded from local evidence that the
  retirement rule and the fixture tool's confinement hold.
