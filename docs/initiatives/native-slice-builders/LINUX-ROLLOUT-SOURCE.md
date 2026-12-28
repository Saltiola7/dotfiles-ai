# Linux rollout prerequisite source slice

**Merged, verification blocked · `linux-rollout-source` · `dotfiles_ai_distribution`.**
PR #533 merged at `476e47e1`. The smoke-test correction after publication
leaves [delivery correspondence pending](LINUX-WORKER-ROLLOUT.md#prerequisite-source-slice).
Retain the original cycle and its observation. Do not issue another launch.

Owner: Distribution with the OpenCode and DBSCTR Lifecycle owners. Risk:
critical: the slice changes the helper's project binding, the RHEL update
owner's scoped operations and the preview safety guard on Omarchy. It is the
single prerequisite source slice required by decision
[L1 fixes](README.md) before
`LINUX-WORKER-ROLLOUT-001` runs L2–L8. It carries no live installation,
activation, credential, enrollment, review-proof or merge authority.

The rollout contract keeps
[D8](LINUX-WORKER-ROLLOUT.md#decisions): the rollout cycle changes only
documents, activation evidence, the runbook and their tests. The three
runtime/update controls landed in #533. This source was disjoint from
`target-turn`: its write set excluded `dot_local/bin/executable_dbsctrctl`,
the coordinator merge/accounting path and their shared fixtures.

## Required outcomes and write set

| Outcome | Reviewed change | Owner paths |
|---|---|---|
| Explicit project selection | `swarm-home` and the relay/helper reads select one explicit project (`--project`) instead of a service's different default project. Verify service, operator role, project ID and directory before reporting a home or permission decision. Preserve saved permissions and refuse an ambiguous or default-project binding. | `dot_local/bin/executable_swarm-home`, `private_dot_config/opencode/commands/swarm.md`, `private_dot_config/dotfiles-ai/integration_coordinator/{relay_cli.py,relay_native.py,initiative_opencode.py}`, `docs/specs/opencode_control_plane/features/{swarm-primary.md,worker-permission.md}`, `docs/specs/dbsctr_v3_lifecycle/features/session-relay.md`, `tests/test_swarm_home.py`, `tests/test_session_relay.py` |
| Scoped RHEL updater | Extend `dotfiles-ai-update` with an explicit scoped preview/apply/rollback mode over the reviewed target set and pinned clean source. Keep the ordinary update and rollback behavior unchanged. Refuse local edits, wrong target types, drift, an unknown or abbreviated commit and any mutation outside the selected targets; never force an apply. | `dot_local/bin/executable_dotfiles-ai-update`, `docs/RHEL_INSTALL.md`, `docs/UPDATES.md`, `docs/specs/dotfiles_ai_distribution/features/rhel-target.md`, `tests/test_rhel_target.py`, `tests/rhel_target_smoke.sh` |
| Preview-safe state database on Omarchy | Preview and preimage checks use an isolated explicit `persistentState` path and report the delta without creating or changing the configured state database, another unlisted path or a new database outside the preview. An apply requires the verified state precondition and retains it in the preimage or refuses before writing. | `dot_local/bin/executable_dotfiles-ai-update` (shared preview guard), `docs/RHEL_INSTALL.md`, `tests/test_rhel_target.py` |

Shared resources are limited to the helper/updater tests and rendered-target
fixtures. Do not edit `dot_local/bin/executable_dbsctrctl`, its #525
(`183bc33c`) split core `dot_local/share/dotfiles-ai/dbsctrctl_core.py`,
`tests/benchmarks/fixtures/cli_workloads.json`, `tests/test_dbsctrctl.py`,
`docs/initiatives/dbsctr-moving-base/**`, the coordinator merge path or the
`linux-worker-rollout` activation documents. One writer owns the slice.

## Behavior

| Given | When | Then |
|---|---|---|
| Both hosts' services resolve a default project different from the selected owner | The helper or permission reader runs | Refuse to infer the selected project from the service default. Use the explicit `--project` selection and verify it against the read-back session/project before reporting success. |
| An existing saved permission or home record | The helper opens, verifies or reads permissions | Preserve existing entries and legacy record fields. An explicit project mismatch holds with a bounded reason; no permission is created, deleted or replayed. |
| A clean pinned source and exact target list | Scoped RHEL preview runs | Compare only the selected managed targets, including absent paths and modes, and make no host write outside the isolated preview state. |
| The operator approves that exact preview | Scoped RHEL apply runs | Re-check pin, clean source, target types and local edits first, then apply only the selected targets through the managed owner. A second apply is empty. |
| Drift, a local edit, a changed pin or a partial failure | Scoped apply or rollback runs | Stop before further mutation, retain the preimage and original evidence, and reconcile without force or replay. Rollback preserves intervening edits or refuses. |
| A configured state database is absent or would change | Omarchy preview or apply checks run | Preview creates no state database; apply refuses or captures the verified state precondition in the preimage before writing. |
| The existing plain `dotfiles-ai-update` or ordinary full update path runs | No scoped flag is selected | Existing semantics remain: follow `main` or roll back a full commit, refusing local changes. |

**Text Equivalent.** Explicit project selection replaces the service default,
scoped RHEL operations replace ad hoc full applies, and preview never creates
an unlisted state file. Every successful result is read back; a gap leaves
the old generation, permissions and evidence unchanged.

## Acceptance and validation

Retain the original source validation and launch authority:

- `dbsctrctl initiative-check --manifest docs/initiatives/native-slice-builders/MANIFEST.json --json`
  and the original `initiative-receipt` for `linux-rollout-source`;
- `uv run --frozen --python 3.14 --group test pytest tests/test_swarm_home.py tests/test_session_relay.py tests/test_rhel_target.py tests/test_portable_distribution.py -q`
  plus the RHEL smoke where available and Python compilation of changed helpers;
- rendered configuration and helper checks proving explicit project binding,
  preserved saved permissions, scoped preview/apply/rollback refusal cases,
  exact modes and absent-path handling, preview with no state-database write,
  and zero `executable_dbsctrctl` or shared-fixture changes.

No live host apply, OpenCode restart, credential enrollment, Auto enrollment,
protected delivery or merge right is part of this source slice. The paired
rollout remains blocked until this source is delivered and a fresh pin is
recorded.

## Delegation handoff

| Task | Can start | Target, evidence and owner |
|---|---|---|
| `linux-rollout-source` | #533 verification blocked | Distribution retains source and test evidence. Require supported correspondence to the published head. |
| `target-turn` | Delivered in #542 | Lifecycle owns `executable_dbsctrctl`, its #525 split core, coordinator merge/accounting modules and their tests. |
| `linux-worker-rollout` | L1 evidence only | L2 requires verified #533 and `managed-run` delivery. L3 adds `swarm-view`. Verify Omarchy before RHEL and recheck IAP access. |

## Visual Evidence

Review question: which source controls must land before the rollout can move,
and which stay outside this slice? `target-turn` owns `executable_dbsctrctl`
and its #525 (`183bc33c`) split core `dbsctrctl_core.py`; this slice excludes
both. The later paired rollout runs L1–L4 on Omarchy and holds L5–L8 for RHEL
IAP auth.

```mermaid
flowchart LR
    accTitle: Linux rollout prerequisite source slice boundaries
    accDescr: The three controls merged in PR 533. Verify correspondence and managed-run before L2 and include swarm-view before L3. Verify Omarchy before RHEL and recheck IAP access.
    S[linux-rollout-source merged] --> P[Explicit --project helper binding]
    S --> U[Scoped RHEL dotfiles-ai-update]
    S --> D[Preview-safe state DB guard on Omarchy]
    P --> R[Verify correspondence and pin with managed-run]
    U --> R
    D --> R
    R --> O[L2-L4 Omarchy with swarm-view by L3]
    O --> G{Omarchy verified and RHEL IAP current?}
    G -->|no| H[Hold L5-L8; preserve evidence]
    G -->|yes| E[L5-L8 RHEL and recovery]
    T["target-turn: executable_dbsctrctl + dbsctrctl_core.py"] -. disjoint write set .-> S
```

**Text Equivalent.** The merged source slice on Omarchy owns explicit
`--project` selection, scoped RHEL updater support and the preview-safe state
database guard. Its write set is disjoint from `target-turn`,
`executable_dbsctrctl` and its #525 split `dbsctrctl_core.py`. Once it is
verified and a new pin includes `managed-run`, L2 can follow L1 on Omarchy.
L3 adds `swarm-view`. L5–L8 require verified Omarchy and current RHEL IAP
access. Canonical source: this page and the linked helper/updater contracts.
Owner: Distribution maintainer with OpenCode and Lifecycle owners. Change
trigger: a change in project binding, updater scope, preview state handling,
or rollout dependencies.
