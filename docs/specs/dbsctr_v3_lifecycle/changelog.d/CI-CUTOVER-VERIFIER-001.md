## CI-CUTOVER-VERIFIER-001 — Dagger CI privilege-hardening boundary and thin-wrapper verifier

Add pure-stdlib verifier `private_dot_config/dotfiles-ai/integration_coordinator/dagger_ci_verifier.py`
implementing the `test (3.14)` (`app_id: 15368`) thin-wrapper cutover gate and
four-part privilege-hardening validator ahead of Wave 3 coordinator status
consumption and Wave 4 live workflow cutover:

- Enforce separate non-empty OS identities (`ci_engine_user`, `publisher_user`,
  `coordinator_user`), capability-dropped/sandboxed gitless local runner proofs
  (`lane_capabilities_dropped`, `sandbox_probe_passed`, `staged_without_git`),
  and strict same-repository owner-actor scoping via
  `verify_privilege_boundary(policy, candidate, receipt)`.
- Implement closed-schema `evaluate_cutover_gate(policy, candidate, decision=None, *, env=None)`
  returning immutable, JSON-serializable `GateEvaluation(disposition, reason, required_context="test (3.14)")`
  across `cold_hosted_rollback`, `hosted_dagger_fallback`,
  `verified_dagger_decision`, and `refused`.
- Support instant cold-hosted rollback via `CI_DAGGER_CUTOVER_DISABLED` (failing
  closed on unrecognized toggle values), fork/non-owner hosted routing and
  forged-local-receipt refusal, anti-verdict-shopping refusal on genuine check
  failures, settled-ownership gating on unavailable local owner runs, and exact
  producer/candidate/parent/authority/attempt/base-full/obligation checks.

Validated with `tests/test_dagger_ci_verifier.py`, `ty check` under CPython
3.14, `test_public_tree_has_no_maintainer_identifiers`,
`tests/test_opencode_control_plane.py`, and `tests/test_dbsctr_lifecycle.py`.
No `.github/workflows/test.yml`, branch-protection, or host deployment changes
occur in this slice; delivery targets draft PR on branch
`dbsctr/dbsctr_v3_lifecycle/CI-CUTOVER-VERIFIER-001` for coordinator-serialized
landing.

## Visual Evidence

Canonical Boundary and Data/trust tables live in
`docs/specs/dbsctr_v3_lifecycle/features/dagger-ci-privilege-and-verifier.md`;
Quantitative visual evidence is `not_applicable` for this changelog fragment.
