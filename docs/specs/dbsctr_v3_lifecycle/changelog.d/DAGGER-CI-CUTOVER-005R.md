## DAGGER-CI-CUTOVER-005R — Independent coordinator Dagger CI status consumption and single-writer fencing

Add pure-stdlib coordinator status-consumption and single-writer fencing module
`private_dot_config/dotfiles-ai/integration_coordinator/dagger_status_consumer.py`
and contract/behavior test suite `tests/test_dagger_status_consumer.py` for Wave-3
slice `dagger-ci-status-consumption` (`INT-005`, `INT-006`, `INT-010`, `INT-011`,
`INT-030`, `INT-031`, `INT-033`):

- Independently derive and verify candidate bindings (`repository`, `target_ref`,
  `predecessor_commit`, frozen `head_commit`, `tested_commit`, `tested_tree`,
  exact ordered parents `[predecessor_commit, head_commit]`, ticket/claim
  authority binding, `policy_digest`, `plan_digest`, and exact check set) by
  composing `continuous_validation.ci_decision_records` (#530),
  `continuous_validation.ci_status_publisher` (#536), and
  `integration_coordinator.dagger_ci_verifier` (#532) without duplicating schemas
  or trusting bare `"success"` forge statuses.
- Refuse omitted lane receipts on the local privileged lane
  (`privileged_lane_unqualified`) and refuse candidates with an omitted, `None`,
  or invalid `actor` (`invalid_candidate`) without synthesizing defaults, while
  keeping hosted-lane verification independent of local lane receipts.
- Enforce registered CI producer identity (`producer_id` and `app_id`),
  `cv-decision:<64-hex>` extraction and canonical `record_digest` verification,
  offline `#452` frozen batch claim pinning across polls and restarts,
  invalidation on candidate movement at fixed head, independent current-base
  `full` qualification (holding on red base nightlies until superseded by a newer
  passing `full` run on `predecessor_commit`), anti-verdict-shopping refusals on
  failed executions, settled hosted fallback rules (`INT-031`), and
  `pre_merge_recheck` native base/head/protection/reservation guards.
- Prove end-to-end advisory round-trip verification (`run_advisory_round_trip`)
  driving `StatusPublisher.poll_once()` over `InMemoryForgeTransport` for both
  direct execution and cross-base `#453` `EquivalenceProof` reuse.
- Implement `SingleWriterCoordinatorFence` (`INT-010`) enforcing distinct OS
  identities (`coordinator_user`, `publisher_user`, `ci_engine_user`), read-only
  sanitized Swarm projection (`can_enqueue=False`, `can_publish_status=False`,
  `can_merge=False`), deterministic relocation and symmetric reverse recovery
  (`active -> draining -> fenced -> recovered_exclusive`), monotonic generation
  fencing against delayed callbacks and hosted triggers, and `"held_uncertain"`
  queue holds on contact loss or ledger/lease/receipt mismatch until explicitly
  reconciled.

Validated with `tests/test_dagger_status_consumer.py`,
`tests/test_ci_status_publisher.py`, `tests/test_verify_cutover_gate.py`,
`tests/test_dagger_ci_verifier.py`, `tests/test_ci_decision_records.py`,
`tests/test_continuous_validation_dotfiles_adapter.py`,
`tests/test_dotfiles_validation_adapter.py`,
`tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers`,
`tests/test_opencode_control_plane.py`, `tests/test_dbsctr_lifecycle.py`, and
`ty check` under CPython 3.14. Delivery targets draft PR on branch
`dbsctr/dbsctr_v3_lifecycle/DAGGER-CI-CUTOVER-005R` for coordinator-serialized
landing.

## Visual Evidence

Canonical authority, sequence, status-decision, and state tables live in
`docs/specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover.md` and
`docs/initiatives/dagger-ci-cutover/README.md`.

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `not_applicable` | Changelog fragment; authority and OS-identity boundaries live in `docs/specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover.md`. |
| Interaction | `not_applicable` | Canonical local-first validation and coordinator verification sequence lives in `docs/initiatives/dagger-ci-cutover/README.md`. |
| State | `not_applicable` | Canonical relocation and cutover transitions live in `docs/specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover.md`. |
| Data/trust | `not_applicable` | Canonical six-row status decision table lives in `docs/specs/dbsctr_v3_lifecycle/features/dagger-ci-cutover.md`. |
| Schema | `not_applicable` | Reuses `#530`, `#532`, and `#536` closed schemas without defining a competing wire format. |
| Dependency/deployment | `not_applicable` | Source-only Wave-3 slice; coordinator remains disabled until Wave-4 owner transition. |
| Quantitative | `not_applicable` | No measured performance or threshold comparison claimed in this changelog fragment. |
