# Swarm home recovery-helper retirement

This corrective Initiative removes the owner-backed reattachment dependency
from the `swarm-home` helper in the `opencode_control_plane` context. The
retirement of `herdr-opencode-restore` is owned by
`gpt6-herdr-recovery` (`RECOVERY-HELPER-RETIREMENT-001`); this Initiative clears
its external dependency from PR #501 on `main` `89842205`.

The coordinator repository is `Saltiola7/dotfiles-ai`. The canonical machine
ledger is [`MANIFEST.json`](MANIFEST.json). The normative contract is
[`SWARM-HOME-HELPER-RETIREMENT.md`](SWARM-HOME-HELPER-RETIREMENT.md); the
applicability plan is
[`SWARM-HOME-HELPER-RETIREMENT.plan.json`](SWARM-HOME-HELPER-RETIREMENT.plan.json).

## Problem and outcome

`dot_local/bin/executable_swarm-home` still resolves
`dot_local/bin/executable_herdr-opencode-restore`, imports its recovery owner
and runs an owner-backed reattachment when a recorded coordinator session has
ended. `tests/test_swarm_home.py` imports the real owner, and the current
swarm-primary contract promises the same behavior. `RECOVERY-HELPER-RETIREMENT-001`
removes both recovery scripts; its INT-032 blocks publication until this owner
clears the dependency and reconciles the contract.

The outcome is a source-only `swarm-home` helper that preserves exact
absent-home open and live-coordinator reuse, never loads or calls the retired
restore owner, and holds safely with `coordinator_missing` when the recorded
coordinator is no longer live. No replacement recovery helper, auto-start,
permission change or deployment is introduced.

## Ownership and order

| Part | Owner | Boundary |
| --- | --- | --- |
| Swarm helper, its tests and OpenCode contract | `opencode_control_plane` corrective slice | `executable_swarm-home`, `tests/test_swarm_home.py`, `features/swarm-primary.md` and context README/changelog. |
| Recovery helper deletion and INT-032 validation | `gpt6-herdr-recovery` / `RECOVERY-HELPER-RETIREMENT-001` | Removes the retired scripts and waits for this dependent source change on protected `main`. |
| Rollout contract, target pin and host deployment | `linux-worker-rollout` (`dotfiles_ai_distribution`) | Reconciles the rollout contract and refreshes its pin after both source changes land; live deployment needs fresh approval. |

Required order:

1. This `opencode_control_plane` corrective slice lands on protected `main`.
2. `RECOVERY-HELPER-RETIREMENT-001` validates the combined tree and lands.
3. `linux-worker-rollout` refreshes its pin to the combined reviewed revision
   and amends its contract to remove the live-reattach promise before any
   deployment.

## Delivery

One Build cycle owns the source change, its focused tests, contract/changelog
updates and verified merge, with a draft PR to `main`. Release, Deploy and
Operate are not applicable to this source-only cycle; live host installation
remains with the separately approved rollout. No running OpenCode or Herdr
session is restarted, signalled, replaced or inspected as recovery evidence.

## Privacy

All helper tests use disposable fake Herdr and fake service readers. Keep
machine paths, session identifiers, runtime state and operator approvals out of
public evidence and Git.
