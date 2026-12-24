# Dagger CI Privilege Hardening and Thin-Wrapper Verifier

Status: Ready for Build on 2026-12-24 (`INT-001`..`INT-003`) for initiative
[`ci-cutover-verifier`](../../../initiatives/ci-cutover-verifier/README.md),
slice `ci-cutover-verifier` (context `dbsctr_v3_lifecycle`, risk `elevated`,
delivery `draft_pr`).

## Problem, Goals, and Non-Goals

Before switching `test (3.14)` (`app_id: 15368`) to consume Dagger CI decisions
or enabling coordinator status consumption, `dagger-ci-cutover` requires (1) a
documented and machine-enforced privilege-hardening boundary (`INT-009`)
preventing fork/non-owner actors or test containers from abusing local
privileged capabilities or reaching publisher/merge credentials, and (2) an
independent stdlib verifier supporting instant cold-hosted rollback
(`CI_DAGGER_CUTOVER_DISABLED=true`) and every coordinator refusal vector.

- **Goals:**
  1. Codify and machine-check the four-part privilege-hardening boundary in
     `private_dot_config/dotfiles-ai/integration_coordinator/dagger_ci_verifier.py`:
     owner-only local privileged actor allowlist, capability-dropped `runner`
     lane proof (`LANE_GATE` + `SANDBOX_GATE`), separate OS account isolation
     between CI engine (`ci-executor`), status publisher, and merge coordinator,
     and mandatory hosted execution for forks or non-owner actors.
  2. Implement `evaluate_cutover_gate(...)` returning a closed disposition:
     - `cold_hosted_rollback` when `CI_DAGGER_CUTOVER_DISABLED` is truthy
       (`"true"` / `"1"`), restoring full hosted `test.yml` execution with zero
       branch-protection changes;
     - `hosted_dagger_fallback` for fork/non-owner PRs or settled unavailable
       local owner evidence (never shopping for a passing verdict after a real
       check failure);
     - `verified_dagger_decision` when producer identity, repository, target
       ref, predecessor, head, tested tree, ordered parents, base full-suite
       qualification, and all required check obligations pass;
     - `refused` with a typed non-secret reason on genuine test failure,
       untrusted producer, actor privilege violation, unsettled prior
       ownership, parent/predecessor drift, or incomplete obligations.
- **Non-Goals:**
  - Editing `.github/workflows/test.yml` or GitHub branch protection in Wave 1
    (reserved for Wave 4 `dagger-ci-cutover` after Wave 2–3 land).

## Trust Boundary and Hardening Controls

| Actor / Surface | Allowed Execution | Credential Access | Enforced Guard |
|---|---|---|---|
| Fork or non-owner PR actor | Hosted GitHub Actions (`cold_hosted` or `hosted_dagger_fallback`) only | Read-only `GITHUB_TOKEN`; zero workstation access | Local privileged producer evidence refused (`non_owner_local_privileged_forbidden`) |
| Verified owner PR / local commit | Local `ci-executor` rootless Podman Dagger or settled hosted fallback | Zero publisher, coordinator, SSH, or developer-home credentials in container | `LANE_GATE` (`Cap*=0`), `SANDBOX_GATE`, immutable staged snapshot without `.git` |
| Registered CI publisher | Timer-driven stdlib Python under dedicated publisher identity | Scoped status-write credential only; no merge rights | Verifier requires exact registered producer identity on `tested_commit` |
| Integration coordinator & `test (3.14)` (`15368`) | Independent verification + protected merge queue | Coordinator alone holds merge credential under separate OS identity | Re-verifies candidate, parents, base freshness, producer app/identity, and `CI_DAGGER_CUTOVER_DISABLED` |

**Text Equivalent:** Untrusted fork or non-owner pull requests never run on the
workstation and cannot satisfy verification with local privileged receipts.
Owner check runs execute inside rootless Podman with all Linux capabilities
dropped before the first test and zero credentials mounted. Status publication
and merge authority live in separate identities, and `test (3.14)` /
coordinator verification fails closed or switches immediately to cold hosted
execution when `CI_DAGGER_CUTOVER_DISABLED=true`.

## Behavior

1. **Given** `CI_DAGGER_CUTOVER_DISABLED=true` in the verifier environment or
   policy input, **when** `evaluate_cutover_gate` runs for any PR or merge
   queue event, **then** it immediately returns `cold_hosted_rollback` without
   consulting Dagger receipts, preserving the required `test (3.14)` check name.
2. **Given** a fork PR or non-owner actor submitting or referencing a local
   privileged execution receipt, **when** `evaluate_cutover_gate` inspects the
   actor and producer trust class, **then** it refuses
   `non_owner_local_privileged_forbidden` (or selects `hosted_dagger_fallback`
   before local dispatch when no forged local receipt is presented).
3. **Given** a genuine local check failure (`status == "failed"`), **when**
   fallback evaluation runs, **then** it refuses `check_failed` rather than
   retrying on hosted runners to shop for a passing result.
4. **Given** a complete, producer-authenticated owner decision whose
   `predecessor_commit`, `head_commit`, `ordered_parents`, `tested_tree`, base
   full run, and required obligations match the live candidate, **when**
   `evaluate_cutover_gate` runs with cutover enabled, **then** it returns
   `verified_dagger_decision`.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | Trust Boundary and Hardening Controls table and Text Equivalent above. |
| Interaction | `not_applicable` | Single pure verification decision function. |
| State | `not_applicable` | Closed four-disposition return contract without mutable state. |
| Data/trust | `required: table` | Actor, execution lane, and credential isolation columns above. |
| Schema | `not_applicable` | Validates structured candidate/decision dictionaries. |
| Dependency/deployment | `not_applicable` | Source-only verifier module prepared ahead of Wave 3–4 wiring. |
| Quantitative | `not_applicable` | Security boundary and verifier correctness contract. |

## Risks and Validation

- **Risk (`elevated`):** Fallback logic must never mask a real failure or
  accept unsettled local ownership. Mitigated by explicit refusal tests for
  failed local runs, unsettled ownership (`ownership_unsettled`), untrusted
  producers, and mismatched merge parents.
- **Validation:** `pytest tests/test_dagger_ci_verifier.py -q`,
  `ty check private_dot_config/dotfiles-ai/integration_coordinator/dagger_ci_verifier.py`,
  plus publication and lifecycle contract suites.
