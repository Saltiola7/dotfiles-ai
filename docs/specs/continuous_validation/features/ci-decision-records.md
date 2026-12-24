# CI Decision Records for Validation Reuse (Issue #453)

Status: Ready for Build on 2026-12-24 (`INT-001`..`INT-003`) for initiative
[`ci-decision-records`](../../../initiatives/ci-decision-records/README.md),
slice `ci-decision-records` (context `continuous_validation`, risk `elevated`,
delivery `draft_pr`).

## Problem, Goals, and Non-Goals

Local-first Dagger CI must never carry forward an old-base green check without
proving every check input remained equivalent, and must never rewrite an
original execution receipt when issuing a candidate decision. Separating
`ImmutableExecution`, `EquivalenceProof`, and `FreshDecision` in a standalone
pure-stdlib verifier lets Wave 1 verify every `#453` reuse and refusal edge in
parallel with Dagger CI parity before Wave 2 wires forge status publication.

- **Goals:**
  1. Implement closed, duplicate-key-rejecting JSON schemas and canonical
     SHA-256 digests (`schema_version: 1`) for `ImmutableExecution`,
     `EquivalenceProof`, and `FreshDecision` in
     `private_dot_config/dotfiles-ai/continuous_validation/ci_decision_records.py`.
  2. Verify positive per-check equivalence across unrelated base movement and
     require fresh execution whenever any input closure, relevant base content,
     selection/dependency rule, definition/plan digest, platform, tool/image
     pin, or executor trust differs.
  3. Require a fresh complete decision binding repository, target ref, actual
     predecessor, head, tested object/tree, ordered parents, claim or ticket
     binding, current policy/plan, current-base full success, and exactly one
     verified success per required obligation.
- **Non-Goals:**
  - Network calls, GitHub/Forgejo token handling, or timer scheduling (owned by
    Wave 2 `dagger-ci-publication`).

## Domain and Wire Schema

| Record | Kind Tag | Required Bindings |
|---|---|---|
| `ImmutableExecution` | `cv-immutable-execution-v1` | `repository`, `source_commit`, `base_commit`, `tested_tree`, `check_id`, `input_closure_digest`, `selection_rules_digest`, `definition_digest`, `plan_digest`, `toolchain_pins_digest`, `executor_trust`, `platform`, `producer`, `run_id`, `job_id`, `attempt`, `status`, `evidence_digest` |
| `EquivalenceProof` | `cv-equivalence-proof-v1` | `execution_digest`, `check_id`, `candidate_tree`, `candidate_base`, `input_closure_digest`, `relevant_base_digest`, `selection_rules_digest`, `definition_digest`, `plan_digest`, `toolchain_pins_digest`, `platform`, `comparison_policy` |
| `FreshDecision` | `cv-fresh-decision-v1` | `repository`, `target_ref`, `predecessor_commit`, `head_commit`, `tested_commit`, `tested_tree`, `ordered_parents`, `authority_binding`, `policy_digest`, `plan_digest`, `base_full_execution_digest`, `required_checks`, `obligations` (map of `check_id` -> `execution_digest` + optional `equivalence_proof_digest`) |

**Text Equivalent:** `ImmutableExecution` seals one completed check attempt on
one tested tree and never changes. `EquivalenceProof` binds an earlier passing
`execution_digest` to a new candidate only when every input, definition, pin,
platform, and relevant base digest matches. `FreshDecision` binds the exact
merge candidate (`predecessor_commit`, `head_commit`, `ordered_parents`,
`tested_tree`, and claim/ticket generation) to a green full run on
`predecessor_commit` plus one verified passing `ImmutableExecution` (direct or
paired with a valid `EquivalenceProof`) for every required check in
`required_checks`.

## Behavior

1. **Given** a passing `ImmutableExecution` for `check_id` and an unrelated
   advance of `main`, **when** `verify_equivalence_proof` evaluates a proof
   whose input closure, relevant base content, definition, plan, pins, and
   platform match the new candidate, **then** reuse is admitted without
   mutating the original execution record.
2. **Given** a base or candidate change that alters any required input, pin,
   platform (`arm64` vs `amd64`), definition digest, or attempt validity,
   **when** equivalence or decision verification runs, **then** it raises a
   typed `DecisionRefused` reason (`input_closure_mismatch`,
   `platform_mismatch`, `untrusted_producer`, `stale_attempt`,
   `base_full_unqualified`, `obligation_missing`, `parent_mismatch`, or
   `digest_mismatch`).
3. **Given** a PR decision issued for predecessor `B1`, **when** presented to
   authorize a local merge on predecessor `B2 != B1` or different
   `ordered_parents`, **then** `verify_fresh_decision` refuses
   `predecessor_mismatch` / `parent_mismatch`.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `not_applicable` | Pure-stdlib module inside `continuous_validation`. |
| Interaction | `not_applicable` | Stateless validation functions. |
| State | `not_applicable` | Immutable sealed records with no state transitions. |
| Data/trust | `not_applicable` | Producer and executor trust checks are enumerated in the schema table above. |
| Schema | `required: table` | Three-record schema table and Text Equivalent above. |
| Dependency/deployment | `not_applicable` | No runtime deployment in this slice. |
| Quantitative | `not_applicable` | Deterministic verification contract. |

## Risks and Validation

- **Risk (`elevated`):** Over-permissive equivalence would admit stale green CI
  across a breaking base change. Mitigated by requiring positive equality on
  every closed field, rejecting unknown/duplicate JSON keys, and testing every
  tamper and base-drift vector.
- **Validation:** `pytest tests/test_ci_decision_records.py -q`,
  `ty check private_dot_config/dotfiles-ai/continuous_validation/ci_decision_records.py`,
  plus publication and lifecycle contract suites.
