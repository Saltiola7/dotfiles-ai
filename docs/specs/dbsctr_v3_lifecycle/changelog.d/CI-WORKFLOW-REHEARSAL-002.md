## CI-WORKFLOW-REHEARSAL-002 — Dagger CI thin-wrapper workflow rehearsal, renderer, and planned coverage

Deliver workstream **T**'s workflow rehearsal slice (`INT-001`..`INT-004`) to prove the
proposed `.github/workflows/test.yml` cutover job sequence on GitHub Actions in both
directions without modifying the required `test (3.14)` workflow:

- Add planned-coverage mode (`--plan FILE`) to `tests/ci_shard.py verify`: validates a
  closed-schema executable `CutoverExecutionPlan` (exit `0`, `hold_integration=false`),
  reuses every existing per-shard identity, attempt, count, early-order, and JUnit check
  across exactly `hosted_shards_to_run` (including zero shards for
  `verified_zero_execution`), refuses any unexpected or missing shard evidence, and
  leaves `--plan`-omitted behaviour unchanged across all sixteen hosted shards.
- Add rehearsal-only fixture tool `.github/ci/rehearsal_cutover_fixture.py` built on
  the real `#453` `ci_decision_records` types (`ImmutableExecution`, `EquivalenceProof`,
  `FreshDecision`) to derive candidates from GitHub merge-commit context and mint
  `verified`, `selective` (14 of 16 covered, leaving shards 0 and 15 uncovered), and
  `tampered` bundles. Refuses execution and writes nothing without
  `--i-understand-this-is-rehearsal-only`, and labels every output line with
  `[REHEARSAL-ONLY]`.
- Add non-required rehearsal workflow `.github/workflows/test-cutover-rehearsal.yml`
  (`rehearsal-gate`, `rehearsal-shard`, `rehearsal-aggregate`) registered in
  `tests/test_gha_workflow_hardening.py::COMPANION_WORKFLOWS`, exercising all six
  scenarios (`cold`, `enabled`, `verified`, `selective`, `held`, `tampered`) via one
  gate job emitting a single JSON `include` matrix (34 shard jobs per run: 16 + 16 + 0
  + 2 + 0 + 0), scenario-prefixed artifacts unprefixed before verification, and
  `if: ${{ always() }}` aggregates.
- Add `.github/ci/render_cutover_workflow.py` and committed production render
  `tests/fixtures/cutover_workflow/test.yml.expected` applying only the six closed delta
  ids (`workflow-name`, `triggers`, `job-name`, `scenario`, `evidence-source`,
  `expectation`), refusing unknown delta ids and unmarked differences, naming the
  production aggregate `test (${{ matrix.python-version }})`, adding `--plan`, and
  binding `evidence-source` to `.github/ci/fetch_cutover_bundle.py` (`--app-id 15368`).
- Add `tests/test_cutover_workflow_rehearsal.py` covering fixture refusal/minting,
  byte-for-byte renderer parity and refusal cases, structural invariants (including
  unchanged `.github/workflows/test.yml`), and a local end-to-end dry run of the gate
  and expectation steps against a real two-parent merge commit.

Validated with `tests/test_cutover_workflow_rehearsal.py`, `tests/test_ci_shard.py`,
`tests/test_gha_workflow_hardening.py`, `tests/test_verify_cutover_gate.py`,
`tests/test_dagger_ci_verifier.py`, `tests/test_ci_decision_records.py`,
`tests/test_dagger_ci_module.py`,
`tests/test_continuous_validation_dotfiles_adapter.py`,
`tests/test_dotfiles_validation_adapter.py`,
`test_public_tree_has_no_maintainer_identifiers`,
`tests/test_opencode_control_plane.py`, `tests/test_dbsctr_lifecycle.py`,
`unittest discover -s .github/ci`, and `ty check` under CPython 3.14. Delivery targets
a draft PR on branch `dbsctr/dbsctr_v3_lifecycle/CI-WORKFLOW-REHEARSAL-002`. In the
gate plan `deploy` and `operate` are not applicable, because the rehearsal's evidence
exists only after publication; the coordinator verifies each scenario from the draft
PR's GitHub Actions runs and the owner reviews them before any merge. `maintain_retire`
is recorded from local evidence of the retirement rule. This cycle carries work first
prepared under `CI-WORKFLOW-REHEARSAL-001`, unpublished, under a corrected gate plan.

## Visual Evidence

Canonical job, scenario, evidence, and retirement tables live in
`docs/specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover-workflow-rehearsal.md`.

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `not_applicable` | Changelog fragment; required `test.yml` is untouched and reads nothing from the rehearsal. |
| Interaction | `not_applicable` | Canonical job sequence and six-scenario tables live in `docs/specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover-workflow-rehearsal.md`. |
| State | `not_applicable` | Reuses immutable `CutoverExecutionPlan` emitted by `verify_cutover_gate.py`. |
| Data/trust | `not_applicable` | Rehearsal evidence isolation and acknowledgement rules are specified in the feature doc. |
| Schema | `not_applicable` | Reuses delivered `#453` records and `CutoverExecutionPlan` schema. |
| Dependency/deployment | `not_applicable` | Workstream T placement in the cutover delivery DAG lives in `docs/initiatives/dagger-ci-cutover/README.md`. |
| Quantitative | `not_applicable` | Expected hosted cost (34 shard jobs per run) is a deterministic count from the scenario table, not a measured benchmark. |
