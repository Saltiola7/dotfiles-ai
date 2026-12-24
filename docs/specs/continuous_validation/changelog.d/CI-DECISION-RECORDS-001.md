## 2026-12-24 — CI-DECISION-RECORDS-001: issue #453 three-record CI decision verifier

- Initiative `ci-decision-records`, slice `ci-decision-records` (`continuous_validation`, risk `elevated`, `INT-001`..`INT-003`).
- Added pure standard-library `private_dot_config/dotfiles-ai/continuous_validation/ci_decision_records.py` providing duplicate-key-rejecting JSON parsing (`parse_json_record`), canonical SHA-256 digesting (`canonical_bytes`, `record_digest`), closed-vocabulary `DecisionRefused`, deeply immutable schema-1 record types (`ImmutableExecution`, `EquivalenceProof`, `FreshDecision`), and fail-closed verifiers (`verify_equivalence_proof`, `verify_fresh_decision`).
- Added unit, matrix, and property-based tests in `tests/test_ci_decision_records.py` covering direct execution, cross-base equivalence reuse without mutating original executions, and every tamper, drift, trust, attempt-freshness, and schema refusal vector.
- Validation: `pytest tests/test_ci_decision_records.py`, `ty check` on implementation and tests, `test_public_tree_has_no_maintainer_identifiers`, `test_opencode_control_plane.py`, and `test_dbsctr_lifecycle.py` passed.
- Exceptions: none (`release`, `deploy`, `operate` are `not_applicable` for this source-only library slice).
- Deployment: none (prepares Wave 2 publication without runtime services). Target: draft PR from `dbsctr/continuous_validation/CI-DECISION-RECORDS-001` to `main`.

## Visual Evidence

Canonical visual evidence and Text Equivalent live in [`features/ci-decision-records.md`](../features/ci-decision-records.md#visual-evidence) (schema table required; boundary, interaction, state, data/trust, dependency/deployment, and quantitative concerns are `not_applicable`).
