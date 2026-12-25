# Dagger CI Lane Isolation Proof and Privilege-Hardening Plan

Closes launch prerequisite H of [Dagger-only CI cutover](../dagger-ci-cutover/README.md).
The cutover slice may not launch until the privilege-hardening plan exists and its
controls are verified. The plan is `PRIVILEGE-HARDENING.md` in this directory;
the control is the `lane-isolation` check of the repository's Dagger module.

## Context map

| Context | Repository | Responsibility |
|---|---|---|
| `continuous_validation` | `Saltiola7/dotfiles-ai` | The Dagger module, the executor command and the isolation proof |

## Statements

| ID | Kind | Summary |
|---|---|---|
| INT-001 | requirement | A `lane-isolation` check records a closed proof of what the container's root identity and its lane user can reach. |
| INT-002 | decision | The lane user has no passwordless sudo and no path to root inside the container. |
| INT-003 | requirement | The proof runs on the managed executor as a named check and inside `full`, and fails closed. |
| INT-004 | requirement | The privilege-hardening plan consolidates privileges, actors, isolation, limits, recovery, risks, owners and the exception list. |
| INT-005 | decision | Binding the proof into published decisions is a separate slice, decided at the owner protection review. |

## Delegation handoff

- **Single writer (`CI-LANE-ISOLATION-001`):** owns
  `.github/ci/dagger/src/dotfiles_ci/toolchain.py` and `main.py`,
  `private_dot_config/dotfiles-ai/continuous_validation/ci_executor_run.py`,
  the tests that pin them, the Parity contract's lane and escalation text,
  `PRIVILEGE-HARDENING.md` and the slice's changelog fragment.
- **Does not touch:** the hosted runners' workflow steps, branch protection,
  `.github/workflows/test.yml`, `#453` records, the status publisher and the
  three verifiers.
- **Live qualification:** the operator runs the new check and then `full` on the
  managed executor; the coordinator records `deploy`, `operate` and
  `maintain_retire` from that evidence. The worker records the source gates.
- **Validation:** module and executor-command tests written first,
  `ty check`, a real `lane-isolation` run and a real `full` run on the executor.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | The lane privilege model and the proof facts live in the [feature specification](../../specs/continuous_validation/features/dagger-ci-lane-isolation.md). |
| Interaction | `not_applicable` | One check produces one record; no sequence changes. |
| State | `not_applicable` | The record is immutable and carries a digest. |
| Data/trust | `required: table` | Each proof fact names the identity that establishes it. |
| Schema | `not_applicable` | One closed record; no wire format is shared yet (INT-005). |
| Dependency/deployment | `required: Initiative DAG` | H precedes the owner protection review and the cutover in the [delivery DAG](../dagger-ci-cutover/README.md#delivery-dag). |
| Quantitative | `not_applicable` | The proof holds boolean facts; no measured comparison is claimed. |
