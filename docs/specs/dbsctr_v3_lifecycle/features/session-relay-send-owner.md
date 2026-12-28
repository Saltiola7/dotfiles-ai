# Session-Relay Send Owner Bootstrap

Initiative `agentic-platform-engineering`, slice `session-relay-send-owner`
(`SESSION-RELAY-IMPORT-001`), statements `INT-001`–`INT-006`, `INT-017`, `INT-018`
([Initiative README](../../../initiatives/agentic-platform-engineering/README.md),
[MANIFEST](../../../initiatives/agentic-platform-engineering/MANIFEST.json)).

## Problem

In `dot_local/share/dotfiles-ai/dbsctrctl_core.py`, `command_session_relay`
loads the verified managed coordinator package through
`integration_lifecycle_owner()` before importing `integration_coordinator.relay_cli`
on the read-only actions (`preview`, `search`, `status`, `task`), matching all
other coordinator CLI entrypoints (`command_draft_worker_batch`,
`command_github_recipe`, `command_initiative_auto`, `command_integration_gateway`).

On the `"send"` branch, however, `command_session_relay` imports
`from integration_coordinator import relay_cli` **before** calling
`integration_lifecycle_owner()`. When invoked as an installed helper
(`~/.local/bin/dbsctrctl session-relay send`) or under `python -IB` without
`private_dot_config/dotfiles-ai` on `PYTHONPATH`, Python raises
`ModuleNotFoundError: No module named 'integration_coordinator'` before
`relay_cli.send()` can run.

## Engineering Profile Overrides

- **Context / Profile**: `dbsctr_v3_lifecycle` (`docs/specs/dbsctr_v3_lifecycle/PROFILE.md`)
- **Modules**: Python, Security
- **Risk**: `elevated` (touches the verified managed-coordinator loading boundary inside `dbsctrctl_core.py`)
- **Delivery Intent**: `draft_pr` (source-only PR; host installation via `chezmoi apply` is a separate operator-approved deployment step)
- **Routing Freeze (`INT-001`)**: Zero changes to `opencode.json` or agent/model/permission defaults.

## Behavior

- **Given** `dbsctrctl session-relay send` is invoked from a clean repository
  checkout (`dot_local/bin/executable_dbsctrctl`) or an installed user helper
  (`~/.local/bin/dbsctrctl`) under isolated Python (`-IB`, empty `PYTHONPATH`)
  where the corresponding sibling managed `integration_coordinator` package is
  present and passes `integration_lifecycle_owner()` verification,
  **When** `command_session_relay` enters the `"send"` branch,
  **Then** it calls `integration_lifecycle_owner()` first (restoring `sys.path`
  immediately afterward), imports `integration_coordinator.relay_cli` from that
  verified generation, and dispatches `relay_cli.send(args)` preserving exact
  `relay_cli.Refused` refusal codes and details.
- **Given** `dbsctrctl session-relay send` is invoked from an untrusted copy,
  a symlinked helper, or an installation missing its verified
  `integration_coordinator` package,
  **When** `integration_lifecycle_owner()` fails closed with
  `RuntimeError("integration_owner_unavailable")`,
  **Then** `command_session_relay` catches the failure cleanly and exits
  non-zero with `"session relay send unavailable: integration_owner_unavailable"`
  without emitting an unhandled traceback, without mutating ambient `sys.path`,
  and without attempting any network or OpenCode session write.
- **Given** `relay_cli.send(args)` raises `relay_cli.Refused`,
  **When** `command_session_relay` handles the refusal,
  **Then** it preserves the exact `"session relay send refused: <code> <detail>"`
  operator message (distinct from generic read or owner-unavailable diagnostics).
- **Given** all other top-level coordinator entrypoints in `dbsctrctl_core.py`,
  **When** inspected for `integration_coordinator` imports,
  **Then** every top-level command initializes its verified owner before
  importing `integration_coordinator` submodules.

## Interfaces and Contracts

- **Modified source**: `dot_local/share/dotfiles-ai/dbsctrctl_core.py`
  (`command_session_relay` `"send"` branch).
- **Trust boundary**: `integration_lifecycle_owner()` remains the sole loader
  for managed `integration_coordinator` packages. Never add ambient
  `~/.config/dotfiles-ai` or checkout directories permanently to `sys.path`.
- **Workload digest contract**: updating `dbsctrctl_core.py` updates
  `core_sha256` in `tests/benchmarks/fixtures/cli_workloads.json` in the same PR.

## Validation Strategy

1. Add isolated `python -IB` subprocess tests in `tests/test_relay_view.py`
   covering:
   - repo checkout `dot_local/bin/executable_dbsctrctl session-relay send`
     reaching `relay_cli.send` validation/refusal instead of `ModuleNotFoundError`,
   - simulated installed layout (`HOME/.local/bin/dbsctrctl` +
     `HOME/.local/share/dotfiles-ai/dbsctrctl_core.py` +
     `HOME/.config/dotfiles-ai/integration_coordinator`) under `python -IB`,
   - fail-closed missing/tampered `integration_coordinator` returning
     `"session relay send unavailable: integration_owner_unavailable"` with no
     traceback.
2. Run affected `pytest` (`tests/test_relay_view.py`, `tests/test_session_relay.py`,
   `tests/test_dbsctrctl.py`, `tests/test_dbsctr_lifecycle.py`,
   `tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers`,
   and CLI workload digest verification).

## Gate Ledger

| Gate | Applicability | Reason |
|---|---|---|
| Kernel (`domain`..`refactor`) | `required` | Core lifecycle CLI trust boundary and error contract |
| `review_integrate` | `required` | PR review and `test (3.14)` required check |
| `release` | `not_applicable` | Source-only PR; no separately versioned package |
| `deploy` | `not_applicable` | Operator-approved host `chezmoi apply` follows merge |
| `operate` | `not_applicable` | No host service or daemon activated in source cycle |
| `maintain_retire` | `required` | Changelog fragment and workload digest maintenance |

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | Helper generation -> `integration_lifecycle_owner()` -> `relay_cli.send()` trust boundary is stated below. |
| Interaction | `required: table` | Ordered call/failure path below separates owner bootstrap, refusal handling, and unavailable failures. |
| State | `not_applicable` | Stateless CLI dispatch; no persistent state transitions change. |
| Data/trust | `required: table` | Owner verification prevents loading untrusted `integration_coordinator` code from `sys.path` or task checkouts. |
| Schema | `not_applicable` | Wire payload and stdout JSON schemas of `relay_cli.send()` are unchanged. |
| Dependency/deployment | `not_applicable` | No new runtime dependency or deployment topology; host install uses existing managed `chezmoi apply`. |
| Quantitative | `not_applicable` | Bugfix with no benchmark or speedup threshold claim. |

| Step | Actor / Boundary | Verified Path | Fail-Closed Outcome |
|---|---|---|---|
| 1 | `command_session_relay` (`send`) | Call `integration_lifecycle_owner()` inside `try:` | `RuntimeError("integration_owner_unavailable")` -> `"session relay send unavailable: ..."` (no traceback, `sys.path` unchanged) |
| 2 | `integration_lifecycle_owner()` | Verify regular-file `dbsctrctl` + sibling `integration_coordinator/{__init__,core,lifecycle}.py`, import lifecycle, restore `sys.path` | Rejects symlinks, foreign `sys.modules`, or missing files |
| 3 | `relay_cli.send(args)` | Validate stdin/args, project binding, remembered-allow guard, single post | `relay_cli.Refused` -> `"session relay send refused: <code> <detail>"` |

**Text Equivalent.** `command_session_relay` on `"send"` verifies and loads the
matching `integration_coordinator` generation via `integration_lifecycle_owner()`
before importing `relay_cli`, restores `sys.path` immediately, preserves exact
`Refused` operator diagnostics, and fails closed with `"session relay send
unavailable: ..."` whenever the managed owner is missing or unverified. The
lifecycle maintainer updates this table whenever coordinator loading or relay
error boundaries change.
