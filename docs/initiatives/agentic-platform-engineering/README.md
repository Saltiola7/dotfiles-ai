# Agentic Platform Engineering

This Initiative delivers five bounded platform capabilities and fixes in
`Saltiola7/dotfiles-ai`:

1. **Session-relay send owner bootstrap fix (`session-relay-send-owner`)**:
   initialize the verified `integration_lifecycle_owner()` before importing
   `integration_coordinator.relay_cli` in `command_session_relay` `"send"` so
   installed Linux/RHEL helpers resolve the managed coordinator package without
   mutating ambient `sys.path`.
2. **CI toolkit expansion (`ci-toolkit-expansion`)**: add self-authored
   `cicd-observability` and `agentic-cicd-scaffold` internal reference playbooks
   and offline router-evaluation cases to `ci-toolkit`.
3. **GitOps and headless Flux v2.10+ toolkit (`gitops-flux-toolkit`)**: add the
   self-authored `gitops-toolkit` router and sibling `flux-gitops` headless Flux
   v2.10+ specialist, with offline router-evaluation cases and platform
   specialist pointers.
4. **Autoresearch RSI hill-climbing toolkit (`autoresearch-toolkit`)**: add the
   self-authored `autoresearch-toolkit` router with bounded experiment-loop and
   anti-reward-hacking playbooks, offline router-evaluation cases, and ML/AI
   module routing guidance.
5. **Worktrunk bootstrap and offline parallel-DAG planning (`dbsctr-worktrunk-dag`)**:
   expand managed Worktrunk `step.copy-ignored.exclude` defaults and add a
   read-only `workflow-policy explain` inspection command, plus an offline
   read-only `dbsctrctl draft-worker-batch plan` claims validator and
   topological wave planner.

## Context Map

| Context | Repository | Profile | Responsibility | Depends On |
|---|---|---|---|---|
| `dbsctr_v3_lifecycle` | `Saltiola7/dotfiles-ai` | `docs/specs/dbsctr_v3_lifecycle/PROFILE.md` | `dbsctrctl` session-relay owner bootstrap, offline `draft-worker-batch plan` wave/claims validation, and `workflow-policy` Worktrunk bootstrap ergonomics | — |
| `dotfiles_ai_distribution` | `Saltiola7/dotfiles-ai` | `docs/specs/dotfiles_ai_distribution/PROFILE.md` | Portable self-authored skill routers (`ci-toolkit`, `gitops-toolkit`, `flux-gitops`, `autoresearch-toolkit`), specialist index pointers, and offline router-evaluation fixtures | — |

## Statements

| ID | Kind | Disposition | Summary |
|---|---|---|---|
| `INT-001` | constraint | ready | Preserve routing defaults: never modify `agent`, `model`, provider, or permission routing defaults (`opencode.json` untouched). |
| `INT-002` | constraint | ready | Enforce public-content hygiene across all new docs, skills, fixtures, and tests: no private hostnames, cluster identifiers, internal URLs, credentials, or machine paths. |
| `INT-003` | constraint | ready | Keep root `requires-python = ">=3.14,<3.15"` while preserving RHEL 10 `Python 3.12` bootstrap safety and isolated third-party lockfiles. |
| `INT-004` | constraint | ready | All slices are source-only draft PR deliveries; host `chezmoi apply`, service restarts, and verified-merge completion receipts remain separate operator-approved actions. |
| `INT-005` | requirement | ready | Initialize `integration_lifecycle_owner()` inside the `"send"` branch of `command_session_relay` before importing `relay_cli`, failing closed without ambient `sys.path` mutation. |
| `INT-006` | requirement | ready | Verify isolated `python -IB` CLI invocation of `dbsctrctl session-relay send` across source-checkout, installed-layout, and missing-owner failure paths, and refresh `cli_workloads.json` digests. |
| `INT-007` | decision | ready | Package `cicd-observability` and `agentic-cicd-scaffold` as internal playbooks under `dot_agents/skills/ci-toolkit/references/` routed from `ci-toolkit/SKILL.md`. |
| `INT-008` | requirement | ready | `cicd-observability` covers CI telemetry/latency attribution, flake budgets, critical-path measurement, and secret/log redaction without prescribing or installing a hosted backend. |
| `INT-009` | requirement | ready | `agentic-cicd-scaffold` covers deterministic PR vs. full gates, fail-closed affected-scope fallback, structured failure outputs, bounded repair limits, and untrusted-evidence prompt-injection boundaries. |
| `INT-010` | decision | ready | Package GitOps guidance as a top-level `gitops-toolkit` router plus a sibling `flux-gitops` specialist (matching `ci-toolkit` -> `dagger-pipelines`), self-authored Markdown only with offline router-eval fixtures. |
| `INT-011` | requirement | ready | `flux-gitops` covers headless Flux v2.10+ (`GitRepository`/`OCIRepository`, `Kustomization`, `HelmRelease`, `ImageUpdateAutomation`, readiness/CEL health) with read-only-first diagnosis before any cluster mutation. |
| `INT-012` | decision | ready | Package RSI hill-climbing guidance as a self-authored top-level `autoresearch-toolkit` router with internal playbooks and offline router-eval fixtures, with no background daemon or automatic merge authority. |
| `INT-013` | requirement | ready | `autoresearch-toolkit` mandates a fixed reproducible oracle, append-only experiment ledger, deterministic keep/revert rules, hard wall-time/iteration/cost caps, held-out anti-reward-hacking separation, and human promotion review. |
| `INT-014` | requirement | ready | Expand `workflow-policy` managed `step.copy-ignored.exclude` defaults to skip heavy rebuildable cache/build trees while preserving user-added exclusions, `pre-switch`/`pre-remove` guards, and pinned `wt` versions (`v0.80.0`, `v0.81.0`, `v0.83.0`). |
| `INT-015` | requirement | ready | Add read-only `workflow-policy explain` reporting sanitized effective worktree root class, managed exclusions, activation state, and `wt` compatibility without mutating host state. |
| `INT-016` | requirement | ready | Add offline read-only `dbsctrctl draft-worker-batch plan` validating `CLAIMS.json`/`claims/` against `MANIFEST.json` and emitting deterministic topological execution waves and conflict diagnostics without requiring checkouts or a live service. |
| `INT-017` | non-goal | ready | Do not vendor third-party skill repositories, bundle executable runtime scripts inside the new Markdown skill routers, change `wt` version pins, or alter protected-delivery/merge-queue custody schemas. |
| `INT-018` | risk | ready | Shared test/index touchpoints (`tests/test_skill_router_eval.py`, `dot_agents/skills/dbsctr/references/platform-specialists.md`, `dot_local/share/dotfiles-ai/dbsctrctl_core.py`, `tests/benchmarks/fixtures/cli_workloads.json`) must retain a single active writer per wave to avoid merge conflicts and digest drift. |

## Delegation Handoff and Execution Waves

Delivery is organized into four dependency-safe waves so overlapping files
always have one writer while disjoint work can run concurrently once Wave 0
lands:

| Wave | Slice | Context | Risk | Owned Write Set | Shared Resources / Reason for Ordering |
|---|---|---|---|---|---|
| 0 (ready now) | `session-relay-send-owner` (`SESSION-RELAY-IMPORT-001`) | `dbsctr_v3_lifecycle` | `elevated` | `dot_local/share/dotfiles-ai/dbsctrctl_core.py`, `tests/test_relay_view.py`, `tests/benchmarks/fixtures/cli_workloads.json`, `docs/specs/dbsctr_v3_lifecycle/changelog.d/SESSION-RELAY-IMPORT-001.md` | First priority to unblock installed Linux/RHEL `session-relay send` and land the Initiative manifest cleanly with deferred specs for later slices. |
| 1 (parallel-safe after Wave 0 merge) | `ci-toolkit-expansion` (`CI-TOOLKIT-EXPANSION-001`) | `dotfiles_ai_distribution` | `routine` | `dot_agents/skills/ci-toolkit/SKILL.md`, `dot_agents/skills/ci-toolkit/references/cicd-observability.md`, `dot_agents/skills/ci-toolkit/references/agentic-cicd-scaffold.md`, `tests/fixtures/skill_router/ci-cases.json`, `docs/specs/dotfiles_ai_distribution/changelog.d/CI-TOOLKIT-EXPANSION-001.md` | Disjoint from `dbsctr-worktrunk-dag`; precedes `gitops-flux-toolkit` so `ci-cases.json` and `test_skill_router_eval.py` stay clean. |
| 1 (parallel-safe after Wave 0 merge) | `dbsctr-worktrunk-dag` (`DBSCTR-WORKTRUNK-DAG-001`) | `dbsctr_v3_lifecycle` | `elevated` | `dot_local/bin/executable_workflow-policy`, `private_dot_config/dotfiles-ai/integration_coordinator/draft_worker_batch.py`, `dot_local/share/dotfiles-ai/dbsctrctl_core.py`, `dot_agents/skills/dbsctr/references/delegation-handoff.md`, `tests/test_worktrunk_native_policy.py`, `tests/test_draft_batch_enroll.py`, `tests/benchmarks/fixtures/cli_workloads.json`, `docs/specs/dbsctr_v3_lifecycle/changelog.d/DBSCTR-WORKTRUNK-DAG-001.md` | Waits for Wave 0 merge because both touch `dbsctrctl_core.py` and `cli_workloads.json`. Disjoint from `ci-toolkit-expansion`. |
| 2 (after `ci-toolkit-expansion` merge) | `gitops-flux-toolkit` (`GITOPS-FLUX-TOOLKIT-001`) | `dotfiles_ai_distribution` | `routine` | `dot_agents/skills/gitops-toolkit/**`, `dot_agents/skills/flux-gitops/**`, `dot_agents/skills/dbsctr/references/platform-specialists.md`, `tests/fixtures/skill_router/gitops-cases.json`, `tests/test_skill_router_eval.py`, `tests/test_platform_specialists.py`, `docs/specs/dotfiles_ai_distribution/README.md`, `docs/specs/dotfiles_ai_distribution/changelog.d/GITOPS-FLUX-TOOLKIT-001.md` | Serializes `test_skill_router_eval.py`, `platform-specialists.md`, and distribution README edits. |
| 3 (after `gitops-flux-toolkit` merge) | `autoresearch-toolkit` (`AUTORESEARCH-TOOLKIT-001`) | `dotfiles_ai_distribution` | `routine` | `dot_agents/skills/autoresearch-toolkit/**`, `dot_agents/skills/dbsctr/modules/ml.md`, `tests/fixtures/skill_router/autoresearch-cases.json`, `tests/test_skill_router_eval.py`, `tests/test_platform_specialists.py`, `docs/specs/dotfiles_ai_distribution/README.md`, `docs/specs/dotfiles_ai_distribution/changelog.d/AUTORESEARCH-TOOLKIT-001.md` | Serializes `test_skill_router_eval.py`, `test_platform_specialists.py`, and distribution README edits after `gitops-flux-toolkit`. |

- **Validation authorities**: affected `pytest` under `uv run --python 3.14 --frozen --group test pytest`, `tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers`, `tests/test_skill_router_eval.py`, `tests/test_platform_specialists.py`, `tests/test_relay_view.py`, `tests/test_worktrunk_native_policy.py`, `tests/test_draft_batch_enroll.py`, `tests/test_dbsctr_lifecycle.py`, and GitHub required check `test (3.14)`.
- **Single writer in Wave 0**: `session-relay-send-owner` runs alone first in one primary Build session because it fixes an active RHEL operator regression and establishes the Initiative baseline on `main`. After Wave 0 merges, Wave 1 (`ci-toolkit-expansion` and `dbsctr-worktrunk-dag`) can run either serially in the primary or in two separate Worktrunk checkouts with disjoint write sets.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | The Context Map and Delegation Handoff tables define exact context ownership and disjoint write sets across all five slices. |
| Interaction | `required: table` | Slice feature specifications own the CLI, router-dispatch, and offline planning interaction tables. |
| State | `required: table` | Wave readiness (`ready` vs `captured` -> `delivered`) and `workflow-policy explain` / `draft-worker-batch plan` outcome states are specified in the feature contracts. |
| Data/trust | `required: table` | `INT-001`, `INT-002`, and each feature spec enforce fail-closed owner loading, untrusted-evidence isolation, and public-content hygiene. |
| Schema | `not_applicable` | No persisted Cycle Record, Manifest, or custody journal wire schema version changes; `draft-worker-batch plan` and `workflow-policy explain` emit read-only JSON projections defined in their feature spec. |
| Dependency/deployment | `required: table` | The Execution Waves table above defines the exact DAG ordering (`Wave 0 -> Wave 1 -> Wave 2 -> Wave 3`) and why overlapping owners serialize. |
| Quantitative | `not_applicable` | No measured latency or throughput claim is made by this Initiative. |

**Text Equivalent.** Wave 0 (`session-relay-send-owner`) runs first in
`dbsctr_v3_lifecycle`. Once merged, Wave 1 unblocks two disjoint slices in
parallel (`ci-toolkit-expansion` in `dotfiles_ai_distribution` and
`dbsctr-worktrunk-dag` in `dbsctr_v3_lifecycle`). Wave 2 (`gitops-flux-toolkit`)
follows `ci-toolkit-expansion`, and Wave 3 (`autoresearch-toolkit`) follows
`gitops-flux-toolkit`. All five slices are source-only PRs preserving routing
defaults (`INT-001`) and public-content hygiene (`INT-002`). Initiative
maintainers update this table whenever slice dependencies, context boundaries,
or owned write sets change.
