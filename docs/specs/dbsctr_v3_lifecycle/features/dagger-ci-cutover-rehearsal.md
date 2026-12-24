# Dagger CI Thin-Wrapper Gate CLI and Cutover Rehearsal

Status: Ready for Build on 2026-12-24 (`INT-001`..`INT-003`) for initiative
[`ci-cutover-rehearsal`](../../../initiatives/ci-cutover-rehearsal/README.md),
slice `ci-cutover-rehearsal` (context `dbsctr_v3_lifecycle`, risk `elevated`,
delivery `draft_pr`).

## Problem, Goals, and Non-Goals

Before Wave 4 switches `.github/workflows/test.yml`'s required `test (3.14)`
(`app_id: 15368`) job to consume Dagger CI decisions, `dagger-ci-cutover`
workstream `T` requires rehearsing the exact thin-wrapper verification and
execution-policy transitions in both directions: whole-wave reuse, selective
per-check reuse (running only uncovered obligations), settled hosted fallback,
held integration windows, and instant `CI_DAGGER_CUTOVER_DISABLED=true`
cold-hosted recovery.

- **Goals:**
  1. Implement `.github/ci/verify_cutover_gate.py` (pure Python stdlib,
     executable both as a library and CLI `--policy ... --candidate ... [--bundle ...]`)
     that composes `continuous_validation.ci_decision_records` (#530) and
     `integration_coordinator.dagger_ci_verifier` (#532).
  2. Emit a closed JSON `CutoverExecutionPlan` binding `required_context`
     (`"test (3.14)"`), `producer_app_id` (`15368`), `mode`
     (`"cold_hosted_full"`, `"verified_zero_execution"`,
     `"selective_hosted_uncovered"`, `"hosted_dagger_full"`, or `"refused"`),
     `verified_checks`, `uncovered_checks`, `hosted_shards_to_run`,
     `hold_integration`, and `reason`.
  3. Prove bidirectional `C -> M -> X -> V` policy rehearsal in
     `tests/test_verify_cutover_gate.py` without touching live workflows or
     branch protection.
- **Non-Goals:**
  - Editing `.github/workflows/test.yml` or GitHub branch protection in Wave 2
    (reserved for Wave 4 `dagger-ci-cutover`).

## Rehearsal Transitions and Gate Dispositions

| Stage / Input | Policy State | Emitted `mode` | Hosted Execution & Integration Consequence |
|---|---|---|---|
| `C` / Whole-wave verified bundle | Cutover enabled, `hold_integration=false`, all required checks verified (direct or `EquivalenceProof`) | `verified_zero_execution` (exit `0`) | `uncovered_checks=[]`, `hosted_shards_to_run=[]`; `test (3.14)` succeeds immediately as independent verifier |
| `C` / Selective reuse bundle | Cutover enabled, subset of required checks verified with valid `EquivalenceProof`s, remaining obligations uncovered (not failed) | `selective_hosted_uncovered` (exit `0`) | Preserves verified checks and lists exact `uncovered_checks` / hosted obligations to execute |
| Settled fallback / fork PR | Cutover enabled, fork/non-owner actor or owner `local_unavailable=true` with `local_ownership_settled=true` | `hosted_dagger_fallback` / `hosted_dagger_full` (exit `0`) | Runs full hosted qualification (`shards 0..15` or hosted Dagger check) under unchanged `test (3.14)` (`15368`) |
| Held integration window | `policy.hold_integration=true` or uncertain publication/ownership | `refused` (exit `1`, `hold_integration=true`) | Blocks integration (`integration_window_held` / `ownership_unsettled`) until owner clears hold |
| Genuine failure or tampered proof | Any check `status="failed"`, digest tamper, parent/predecessor mismatch, or untrusted producer | `refused` (exit `1`) | Fails closed (`check_failed`, `digest_mismatch`, `untrusted_producer`, etc.); never falls back to shop for green |
| `X` / Instant rollback toggle | `CI_DAGGER_CUTOVER_DISABLED=true` | `cold_hosted_full` (exit `0`) | Immediately selects cold hosted `0..15` partition execution under `test (3.14)` (`15368`) without reading Dagger bundles |
| `V` / Reapply policy | `CI_DAGGER_CUTOVER_DISABLED` cleared/false with fresh decision bundle | `verified_zero_execution` or `selective_hosted_uncovered` (exit `0`) | Restores verified `#453` reuse with unchanged `test (3.14)` protection |

**Text Equivalent:** When cutover is enabled, `verify_cutover_gate.py`
cryptographically validates the `#453` execution, equivalence-proof, and
decision bundle plus the `#532` privilege and actor boundary: whole-wave reuse
runs zero hosted shards, selective reuse runs only uncovered obligations,
settled unavailability or fork PRs run full hosted fallback, and held windows,
failed checks, or tampered proofs fail closed with exit code `1`. Setting
`CI_DAGGER_CUTOVER_DISABLED=true` (`X`) bypasses Dagger bundles immediately into
cold-hosted `0..15` execution, and clearing it (`V`) restores verified reuse.

## Behavior

1. **Given** a candidate with a complete `#453` bundle (direct executions or
   valid `EquivalenceProof`s across unrelated base movement) and passing `#532`
   privilege checks, **when** `verify_cutover_gate.py` runs with cutover
   enabled, **then** it exits `0` with `mode == "verified_zero_execution"` and
   `uncovered_checks == []`.
2. **Given** a candidate where a base advance invalidated one required check's
   input closure while leaving remaining checks proven equivalent (and no check
   failed), **when** `verify_cutover_gate.py` evaluates selective reuse,
   **then** it credits only the proven-equivalent checks and emits the exact
   uncovered obligation(s) in `uncovered_checks`.
3. **Given** `CI_DAGGER_CUTOVER_DISABLED=true` (`X`), **when**
   `verify_cutover_gate.py` runs, **then** it exits `0` with
   `mode == "cold_hosted_full"` and `hosted_shards_to_run == list(range(16))`;
   clearing the toggle (`V`) immediately restores `verified_zero_execution`.
4. **Given** `hold_integration=true`, unsettled local ownership, a failed local
   check, or a tampered `#453` digest, **when** `verify_cutover_gate.py` runs,
   **then** it exits `1` with `mode == "refused"` and a typed non-secret reason.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `not_applicable` | Composes `#530` and `#532` stdlib modules inside `.github/ci`. |
| Interaction | `not_applicable` | Single-shot deterministic CLI invocation. |
| State | `required: table` | Rehearsal Transitions and Gate Dispositions table and Text Equivalent above. |
| Data/trust | `not_applicable` | Enforces `#532` trust boundaries without adding new credentials. |
| Schema | `not_applicable` | Closed JSON CLI output specified above. |
| Dependency/deployment | `not_applicable` | Source-only rehearsal CLI prepared ahead of Wave 4 `test.yml` wiring. |
| Quantitative | `not_applicable` | Behavioral correctness and rollback rehearsal contract. |

## Risks and Validation

- **Risk (`elevated`):** `.github/ci` houses `unittest discover -s .github/ci`
  (`dependency-lane-audit.yml`), so adding a file under `.github/ci` must remain
  100% compatible with `python3 -m unittest discover -s .github/ci`.
- **Validation:** `pytest tests/test_verify_cutover_gate.py -q`,
  `python3 -m unittest discover -s .github/ci -p "test_*.py"`, `ty check`, and
  publication/lifecycle contract suites.
