# Linux rollout prerequisite source slice

**Ready source slice · `linux-rollout-source` · `dotfiles_ai_distribution`.**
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
missing runtime/update controls land here, in one reviewed source PR, rather
than inside `LINUX-WORKER-ROLLOUT-001`. This slice is ready to run beside
`target-turn`: its write set excludes `dot_local/bin/executable_dbsctrctl`,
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

The source PR changes only the owned paths above and its plans. Validate with:

- `dbsctrctl initiative-check --manifest docs/initiatives/native-slice-builders/MANIFEST.json --json`
  and a fresh `initiative-receipt` for `linux-rollout-source`;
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
| `linux-rollout-source` | Ready now, in parallel with `target-turn` | Distribution owner in one Omarchy checkout. Deliver the three reviewed controls and tests listed above; validation authority is the affected pytest suites, Python compilation, rendered helper/runbook checks and repository publication checks. Intended output is one merged source revision with no `executable_dbsctrctl` changes. |
| `target-turn` | Ready separately | Lifecycle owner owns `executable_dbsctrctl`, its #525 (`183bc33c`) split core `dot_local/share/dotfiles-ai/dbsctrctl_core.py`, coordinator merge/accounting modules and their tests. Do not share files with this slice. |
| `linux-worker-rollout` | Blocked after this slice and `managed-run` delivery | Distribution uses this merged source and a new pin for L2–L8; L1–L4 run on Omarchy and L5–L8 wait for restored RHEL IAP auth. |

## Visual Evidence

Review question: which source controls must land before the rollout can move,
and which stay outside this slice? `target-turn` owns `executable_dbsctrctl`
and its #525 (`183bc33c`) split core `dbsctrctl_core.py`; this slice excludes
both. The later paired rollout runs L1–L4 on Omarchy and holds L5–L8 for RHEL
IAP auth.

```mermaid
flowchart LR
    accTitle: Linux rollout prerequisite source slice boundaries
    accDescr: One Omarchy source slice delivers explicit project selection for the helper and relay, scoped RHEL updater support, and a preview-safe state database guard. It is disjoint from target-turn, executable_dbsctrctl and the #525 split core dbsctrctl_core.py. After source delivery and a new pin, the paired rollout runs L1-L4 on Omarchy and waits for restored RHEL IAP auth before L5-L8.
    S[linux-rollout-source ready slice] --> P[Explicit --project helper binding]
    S --> U[Scoped RHEL dotfiles-ai-update]
    S --> D[Preview-safe state DB guard on Omarchy]
    P --> R[linux-worker-rollout after fresh pin]
    U --> R
    D --> R
    R --> O[L1-L4 Omarchy]
    R --> G{RHEL IAP auth restored?}
    G -->|no| H[Hold L5-L8; preserve evidence]
    G -->|yes| E[L5-L8 RHEL and recovery]
    T["target-turn: executable_dbsctrctl + dbsctrctl_core.py"] -. disjoint write set .-> S
```

**Text Equivalent.** One ready source slice on Omarchy owns explicit
`--project` selection, scoped RHEL updater support and the preview-safe state
database guard. Its write set is disjoint from `target-turn`,
`executable_dbsctrctl` and its #525 split `dbsctrctl_core.py`. Once it is
delivered and a new pin is recorded, the
rollout runs L1–L4 on Omarchy and holds L5–L8 until RHEL IAP authentication is
restored. Canonical source: this page and the linked helper/updater contracts.
Owner: Distribution maintainer with OpenCode and Lifecycle owners. Change
trigger: a change in project binding, updater scope, preview state handling,
or rollout dependencies.
