# Dagger CI Thin-Wrapper Workflow Rehearsal

Completes workstream **T** of [Dagger-only CI cutover](../dagger-ci-cutover/README.md).
The execution-policy half of T landed in #535 at the command-line level. This slice
rehearses the *workflow* change the cutover will make to `.github/workflows/test.yml`,
on GitHub Actions, in both directions, without touching the required check.

## Context map

| Context | Repository | Responsibility |
|---|---|---|
| `dbsctr_v3_lifecycle` | `Saltiola7/dotfiles-ai` | The `test (3.14)` thin-wrapper verifier, its workflow rehearsal and the aggregate's coverage verification |

## Statements

| ID | Kind | Summary |
|---|---|---|
| INT-001 | requirement | A non-required rehearsal workflow exercises the proposed cutover shape of `test.yml` on GitHub Actions in both directions. |
| INT-002 | decision | The production `test.yml` is rendered from the rehearsal through one closed set of differences; `test.yml` itself is not modified. |
| INT-003 | requirement | The aggregate verifier verifies coverage against the plan; its default behaviour is unchanged. |
| INT-004 | decision | Verified and selective evidence comes from a rehearsal-only fixture tool built on the real `#453` record types. |

## Delegation handoff

- **Single writer (`CI-WORKFLOW-REHEARSAL-001`):** owns
  `.github/workflows/test-cutover-rehearsal.yml`,
  `.github/ci/render_cutover_workflow.py`, the rehearsal-only fixture tool under
  `.github/ci/`, `tests/ci_shard.py` and `tests/test_ci_shard.py`,
  `tests/test_cutover_workflow_rehearsal.py`, the workflow-hardening inventory in
  `tests/test_gha_workflow_hardening.py`, the committed production render under
  `tests/fixtures/cutover_workflow/`, and the slice's specification and changelog
  fragment.
- **Does not touch:** `.github/workflows/test.yml`, branch protection, the `#453`
  records, the status publisher, the consumer and the three verifiers' decision logic.
- **Live qualification:** the rehearsal runs on the slice's own draft PR through a
  path-filtered `pull_request` trigger; no one dispatches it by hand. The worker
  records the source gates and the coordinator records `maintain_retire` from local
  evidence of the retirement rule. `deploy` and `operate` are not applicable in the
  gate plan: their evidence exists only after publication, so the coordinator verifies
  each scenario from the hosted runs and the owner reviews them before any merge.
- **Validation:** renderer and verifier tests written first; structural tests that
  tie the rehearsal workflow to the committed production render; then the hosted
  rehearsal itself.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | The scenario table and the closed set of differences live in the [feature specification](../../specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover-workflow-rehearsal.md). |
| Interaction | `required: table` | The workflow's job sequence is the thing rehearsed; the specification's scenario table states it. |
| State | `not_applicable` | The plan is an immutable record produced by the delivered gate. |
| Data/trust | `required: table` | Each scenario names where its evidence comes from. |
| Schema | `not_applicable` | Reuses the delivered `CutoverExecutionPlan`; adds no wire format. |
| Dependency/deployment | `required: Initiative DAG` | T precedes the owner protection review and the cutover in the [delivery DAG](../dagger-ci-cutover/README.md#delivery-dag). |
| Quantitative | `not_applicable` | The rehearsal compares modes and shard counts, not measured durations. |
