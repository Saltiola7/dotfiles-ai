# Worktrunk Bootstrap Policy and Offline Parallel-DAG Batch Planning

Initiative `agentic-platform-engineering`, slice `dbsctr-worktrunk-dag`
(`DBSCTR-WORKTRUNK-DAG-001`), statements `INT-001`–`INT-004`, `INT-014`–`INT-018`
([Initiative README](../../../initiatives/agentic-platform-engineering/README.md),
[MANIFEST](../../../initiatives/agentic-platform-engineering/MANIFEST.json)).

## Problem

Managed worker waves and qualified native worker variants are already delivered
by PRs `#544` and `#546`. Two preparation gaps remain in Worktrunk workspace
policy and offline `draft-worker-batch` planning:

1. **Worktrunk zero-copy bootstrap & inspection (`dot_local/bin/executable_workflow-policy`)**:
   - `native_config()` currently excludes only `{".dvc/", ".venv/", "data/", "artifacts/", "outputs/"}` from Worktrunk `step.copy-ignored.exclude`, leaving heavy rebuildable cache and build directories (`.mypy_cache/`, `.pytest_cache/`, `.ruff_cache/`, `.ty/`, `__pycache__/`, `node_modules/`, `.uv-cache/`, `dist/`, `build/`, `.tox/`, `.nox/`) unexcluded during ignored-file copies across Python/JS/ML worktrees.
   - Operators have no read-only CLI command (`workflow-policy explain`) to inspect effective worktree policy, managed exclusions, activation state, and `wt` version compatibility for a checkout without running `check` (which exits non-zero on failure with a single terse error) or mutating state.
2. **Offline parallel-DAG claims & wave validation (`draft_worker_batch.py` + `dbsctrctl_core.py`)**:
   - Today, `dbsctrctl draft-worker-batch preview` requires every slice's Worktrunk checkout to already exist on disk and a live OpenCode service to be running before validating `CLAIMS.json` / `claims/<slice_id>.json` against `MANIFEST.json`.
   - Discovery and Build lack an offline, read-only `dbsctrctl draft-worker-batch plan` command that validates claim syntax, manifest alignment, disjoint `write_set` / imported `artifacts` / `shared_resources`, and dependency acyclicity up front—and outputs deterministic topological **execution waves** (`Wave 0`, `Wave 1`, …) plus explicit conflict diagnostics before allocating any worktree.

## Engineering Profile Overrides

- **Context / Profile**: `dbsctr_v3_lifecycle` (`docs/specs/dbsctr_v3_lifecycle/PROFILE.md`)
- **Modules**: Python, Security, Cloud
- **Risk**: `elevated` (touches managed Worktrunk native-config rendering and coordinator batch-planning code; preserves all existing activation, version-pin, and approval-digest security boundaries)
- **Delivery Intent**: `draft_pr` (source-only PR; host installation via `chezmoi apply` is separate)
- **Routing Freeze (`INT-001`)**: Zero changes to `opencode.json` or agent/model/permission defaults.

## Behavior

### Part A — Worktrunk Bootstrap Exclusions and `workflow-policy explain`

- **Given** `workflow-policy render` generates the Worktrunk native configuration,
  **When** `native_config()` computes `step.copy-ignored.exclude`,
  **Then** it unions any user-preserved exclude entries with the managed
  default exclusion set `{".dvc/", ".mypy_cache/", ".nox/", ".pytest_cache/", ".ruff_cache/", ".tox/", ".ty/", ".uv-cache/", ".venv/", "__pycache__/", "artifacts/", "build/", "data/", "dist/", "node_modules/", "outputs/"}` sorted deterministically, while preserving existing `remove`, `commit`, `merge`, `pre-remove`, `pre-switch`, and `projects` safety contracts and existing pinned `wt` versions (`v0.80.0`, `v0.81.0`, `v0.83.0`).
- **Given** an operator invokes `workflow-policy explain [--checkout PATH]`,
  **When** inspecting an activated, unactivated, or invalid policy state,
  **Then** it emits a single deterministic, sanitized JSON document describing:
  - `schema_version`: `1`
  - `activation`: `"valid" | "missing" | "invalid"`
  - `worktrunk_version_supported`: boolean (checked against existing version guard without mutating anything)
  - `root_class`: `"default_home" | "custom" | "unavailable"`
  - `copy_ignored_exclude`: sorted list of effective managed exclusions (or `null` if policy unreadable); do not print user-added patterns, which may name private paths
  - `policy_digest`: policy digest when readable (never raw machine secrets or private credentials)
  and performs **zero** filesystem writes, directory creations, or hook executions.

### Part B — Offline `dbsctrctl draft-worker-batch plan`

- **Given** an operator or Discovery workflow runs
  `dbsctrctl draft-worker-batch plan --source <discovery-checkout> --manifest <manifest-path> --claims <claims-path-or-dir> [--json]`,
  **When** no worker worktrees exist yet and no OpenCode service is running,
  **Then** it initializes `integration_lifecycle_owner()` first, reads the
  committed or file-based claims (`CLAIMS.json`, `claims/<slice_id>.json`, or
  `--claims -`) and `MANIFEST.json`, and validates:
  1. Claim schema (`write_set`, `shared_resources`, `agent`, `model`, `variant`,
     and consistent `cycle_id`/`risk` presence),
  2. Every claimed slice exists in `MANIFEST.json`, is `execution_owner == "build"`,
     and is not `rejected`/`deferred`,
  3. No overlapping `write_set` paths (including parent/child containment),
     declared artifact paths, or `shared_resources` between slices in the
     **same** wave. Report cross-wave overlaps as requiring separate reviews
     and retained batches; the live batch still refuses overlapping ownership
     within one grant. Compare declared paths offline and leave projection of
     actual import blobs to live preview.
  4. Acyclicity of `depends_on` across the selected slice graph.
- **Given** a valid claim set and manifest,
  **When** `draft-worker-batch plan` succeeds,
  **Then** it outputs deterministic JSON with:
  - `schema_version`: `1`
  - `manifest_digest`: exact `MANIFEST.json` digest
  - `valid`: `true`
  - `waves`: ordered list of `{"wave": <int>, "slices": [<sorted slice_ids>], "waiting_on": {<slice_id>: [<prereq_ids>]}}` where Wave 0 contains slices whose prerequisites are all already `"delivered"` (or empty), Wave 1 contains slices unblocked after Wave 0, and so on
  - `external_blockers`: any prerequisites outside the claimed batch that are not `"delivered"`; omit affected slices and their transitive dependents from executable waves until the blocker is delivered
  - `conflicts`: `[]`
  and writes **zero** files, custody journals, locks, or Git refs.
- **Given** a claim set with a dependency cycle, overlapping write set/shared
  resource within a wave, unknown slice ID, or invalid claim schema,
  **When** `draft-worker-batch plan` evaluates it,
  **Then** it exits non-zero and emits structured diagnostics naming the exact
  offending slice IDs and conflict class without mutating state or leaking
  private host paths.
- **Given** existing `draft-worker-batch preview|accept|build|scope` commands,
  **When** run after this slice,
  **Then** all existing approval digests, schema versions (`2`/`3`), custody
  locks, and `#542` controller invariants remain strictly unchanged.

## Interfaces and Contracts

- **Owned files**:
  - `dot_local/bin/executable_workflow-policy` (expanded managed `copy-ignored.exclude` + `explain` subcommand)
  - `private_dot_config/dotfiles-ai/integration_coordinator/draft_worker_batch.py` (`plan_waves(...)` pure offline planner)
  - `dot_local/share/dotfiles-ai/dbsctrctl_core.py` (`draft-worker-batch plan` CLI wiring using `integration_lifecycle_owner()`)
  - `dot_agents/skills/dbsctr/references/delegation-handoff.md` (document offline `draft-worker-batch plan` pre-check before worktree allocation)
  - `tests/test_worktrunk_native_policy.py` (exclusion-set preservation + `workflow-policy explain` tests)
  - `tests/test_draft_batch_enroll.py` (offline `draft-worker-batch plan` wave, conflict, cycle, external-blocker, and `-IB` CLI tests)
  - `tests/benchmarks/fixtures/cli_workloads.json` (updated `core_sha256` for `dbsctrctl_core.py`)
  - `docs/specs/dbsctr_v3_lifecycle/changelog.d/DBSCTR-WORKTRUNK-DAG-001.md`
- **Non-goals (`INT-017`)**: No change to `wt` version pins (`v0.80.0`/`v0.81.0`/`v0.83.0`),
  no automatic worktree creation inside `dbsctrctl` (Worktrunk retains
  allocation authority), and no change to protected-delivery or merge-queue
  custody schemas. Offline route syntax checking does not verify that a native
  service serves a claimed route or variant; that stays with live preview.

## Validation Strategy

1. Unit and CLI tests in `tests/test_worktrunk_native_policy.py` covering the
   expanded default `copy-ignored.exclude` set, preservation of custom user
   excludes, and read-only `workflow-policy explain` across valid, missing, and
   invalid activation states (proving zero file writes).
2. Unit and isolated `python -IB` CLI tests in `tests/test_draft_batch_enroll.py`
   covering multi-wave topological ordering, same-wave write-set/shared-resource
   conflict rejection, cycle rejection, unmet external dependency reporting,
   zero-checkout/offline execution (no OpenCode service), and strict
   backward-compatibility of existing `preview`/`accept`/`build`/`scope` tests.
3. Run `tests/test_dbsctrctl.py`, `tests/test_dbsctr_lifecycle.py`,
   `tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers`,
   and CLI workload digest verification.

## Gate Ledger

| Gate | Applicability | Reason |
|---|---|---|
| Kernel (`domain`..`refactor`) | `required` | Policy rendering contract, offline DAG planner, and read-only guarantees |
| `review_integrate` | `required` | PR review and `test (3.14)` required check |
| `release` | `not_applicable` | Source-only repository change; no standalone versioned release |
| `deploy` | `not_applicable` | Operator-approved host `chezmoi apply` follows verified merge |
| `operate` | `not_applicable` | Both new CLI surfaces are strictly read-only; no host service changes |
| `maintain_retire` | `required` | Changelog fragment, workload digest, and compatibility with existing pins |

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | Separation between Worktrunk (`workflow-policy`), offline planning (`draft-worker-batch plan`), and live dispatch (`preview`/`accept`/`build`) is contractual. |
| Interaction | `required: table` | Ordered Discovery -> offline `plan` -> Worktrunk allocation -> `preview` -> operator approval -> `accept`/`build` handoff. |
| State | `required: table` | `workflow-policy explain` activation states (`valid`, `missing`, `invalid`) and wave readiness (`ready`, `waiting`, `blocked`). |
| Data/trust | `required: table` | Both commands are read-only, fail-closed on unverified owners/policies, and emit sanitized output without private secrets or host paths. |
| Schema | `required: table` | Top-level JSON output fields for `workflow-policy explain` and `draft-worker-batch plan` are specified above. |
| Dependency/deployment | `required: table` | Depends serially on `session-relay-send-owner` (shared `dbsctrctl_core.py` and `cli_workloads.json`); preserves all existing `wt` pins. |
| Quantitative | `not_applicable` | No measured speedup threshold claim is made. |

| Stage | Command / Owner | Live Service / Checkouts Required? | Writes State? | Output / Gate |
|---|---|---|---|---|
| 1. Policy inspect | `workflow-policy explain` | No | No | Sanitized JSON (`activation`, `root_class`, `copy_ignored_exclude`, `worktrunk_version_supported`) |
| 2. Offline DAG plan | `dbsctrctl draft-worker-batch plan` | No (offline) | No | Sanitized JSON (`manifest_digest`, `valid`, deterministic `waves`, `external_blockers`, `conflicts`) |
| 3. Checkout allocation | Native `wt switch --create` | Local Git/Worktrunk | Creates worktree | Enforces managed `copy-ignored.exclude` and `pre-switch` guard |
| 4. Live batch review | `dbsctrctl draft-worker-batch preview` | Yes (existing contract) | No | Expiring `approval_digest` requiring explicit operator approval |

**Text Equivalent.** Operators inspect Worktrunk readiness via read-only
`workflow-policy explain` and verify parallel batch claims offline via
read-only `dbsctrctl draft-worker-batch plan` (emitting topological waves and
conflict diagnostics) before creating any Worktrunk checkout or calling live
`draft-worker-batch preview`. Worktrunk native config automatically excludes
heavy rebuildable cache/build directories during `copy-ignored` while
preserving user exclusions, safety hooks, and pinned `wt` versions. The
lifecycle maintainer updates this table whenever policy rendering or batch
planning boundaries change.
