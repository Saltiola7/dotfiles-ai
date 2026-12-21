# Keep open OpenCode terminals connected through upgrades

An operator runs `opencode-upgrade` once on a managed Linux machine. After a
compatible upgrade, the same terminals must receive new activity in the same
conversations without intervention. A replacement client can load a saved
conversation even when the original terminal has lost its connection.

**Discovery handoff.** [Manifest](MANIFEST.json), two approved contexts, four
Build slices. None delivered at handoff. Only `managed-upgrade` is ready for
launch review. This plan establishes no gate result, host access or activation.

## Ownership and delivery

`Saltiola7/dotfiles-ai` coordinates. Its `dotfiles_ai_distribution` context owns
the command, launcher, service, qualification and user-level rollout. Reuse the
[Engineering Profile](../../specs/dotfiles_ai_distribution/PROFILE.md) and
[Product Intent](../../specs/dotfiles_ai_distribution/PRODUCT.md) journeys 1,
2, 5, 12 and 17. Apply Python and Security, with the existing Cloud boundaries
for remote access. No infrastructure, provider or power-policy change.

`Saltiola7/dotfiles` owns `host_tool_maintenance`. Its existing
`docs/specs/host_tool_maintenance/PROFILE.md` and
`features/omarchy-herdr-login.md` govern personal graphical startup. Use
the host repository's committed profile at promotion. No second copy of the
service or change to the personal login contract is planned.

| Slice and risk | Prerequisite | Owner's deliverable |
|---|---|---|
| `managed-upgrade` · elevated · [plan](SOURCE.plan.json) | Committed Discovery, publication checks, fresh receipt, preflight and approval for `OPENCODE-UPGRADE-001` | Distribution: [command and service contract](../../specs/dotfiles_ai_distribution/features/opencode-managed-upgrades.md), implementation, isolated deployment and operation proof, reviewed PR with verified inclusion in `main`. |
| `fleet-rollout` · elevated · [plan](ROLLOUT.plan.json) | Verified distribution merge, exact target and safe preview | Distribution: stage that revision on native installations, verify healthy owners and repair ownership only where required. Retain independent pending targets. |
| `legacy-migration` · critical · [plan](ROLLOUT.plan.json) | Same merged revision, plus unambiguous state ownership and tested recovery | Distribution: qualify and migrate the legacy installation separately. A refusal here leaves other machines eligible. |
| `desktop-ordering` · elevated · [plan](HOST.plan.json) | Distribution merged; on each desktop its projection and prerequisites must already verify | Host maintainer: apply missing personal Herdr ordering from reviewed source, verify the loaded relationship and retain the running processes. |

The [rollout checklist](ROLLOUT.md) binds INT-005–012 to per-target evidence.
Qualification and rollback belong to **each** writer. Promotion waits for the
actual prerequisite, a refreshed manifest and a fresh launch decision. Keep
the tally per slice and per target; an unreachable target stays pending.

## Build handoff

1. One distribution writer owns `.chezmoiignore`, the OpenCode templates in
   `dot_local/bin/`, service helpers in `dot_local/share/dotfiles-ai/`,
   `private_dot_config/systemd/user/opencode-shared.service` and its desktop
   drop-in, affected tests, `tests/remote_opencode_systemd/`, corresponding CI
   selection, `docs/UPDATES.md` and distribution docs. The wrapper, service and
   fixtures must agree on one endpoint and client identity. Serialize edits.
   Reproduce the failure before changing the implementation.
2. A read-only reviewer can examine the frozen candidate, rendered units and
   terminal evidence together. Review ownership races, credential handling,
   busy and unknown states, native update failures, cross-platform controls
   and rollback. The primary owns QA, publication, CI fixes and merge proof.
   Record the tested revision, inputs, tool versions, commands, results and
   omissions privately. Review the context README and CHANGELOG each cycle;
   record completed outcomes only. Reopen Discovery if a native capability,
   trust boundary or deployment constraint changes the approved contract.
3. Before receipt, preflight and publication check the full candidate including
   new indexed documents with the frozen test group:
   `tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers`
   and `tests/test_rhel_target.py::test_no_company_values_in_rhel_sources`.
   Validate the manifest after every material change. Import the committed
   Discovery documents with the implementation PR. Use GitHub `draft_pr`
   with `verified_merge` completion, ordinary protected review, current
   candidate CI and verified target inclusion. No direct push or bypass.
4. After merge the two owners can prepare separate previews. Use one writer
   per target and user manager. Sequence distribution, then personal ordering
   on each desktop. Resolve the legacy database decision independently.
   No host work is delegated by a source receipt. Subsequent installation
   evidence stays private. A new source change requires its own review.

## Gate ledger

All required gates are **pending**. No exceptions. The source plan exercises
Deploy and Operate in isolated installations with real services. The downstream
plans require the corresponding installed evidence on the approved machines.
Source proof cannot satisfy a live gate.

| Gate | Applicability | Evidence needed |
|---|---|---|
| Domain | Required | Client, conversation, endpoint, service generation, installer and host owners |
| Behavior | Required | Retained terminals, current version, refusal and partial failure cases |
| Spec | Required | Profile, product, feature, host handoff and changelog review |
| Contract | Required | CLI, authenticated peer, stable address, activation order, preservation and diagnostics |
| Test-driven implementation | Required | Reproduce stale clients; prove retained clients render fresh distinct activity; exercise refusals and migration rehearsal |
| Refactor | Required | Reuse owner checks, preserve native routes and isolate remote-only behavior |
| Review/Integrate | Required | Independent review, affected QA, publication safety and protected delivery of changed source |
| Release | Not applicable; not run | Chezmoi consumes reviewed source. No independent package is released. |
| Deploy | Required | Scoped preview, installation, repeat apply, collision checks and inverse |
| Operate | Required | Authenticated owner and client continuity, readiness failure and safe recovery |
| Maintain/Retire | Required | Update guidance, repeat qualification, rollback and retained user data |

## Visual Evidence

Boundary, interaction and dependency/deployment are required: the delivery
table answers which owner can act and when. State and data/trust are required:
the [feature transitions](../../specs/dotfiles_ai_distribution/features/opencode-managed-upgrades.md#visual-evidence)
and [rollout table](ROLLOUT.md#visual-evidence) govern service and data decisions.
Schema is not applicable: no new persistent product model. Quantitative is
not applicable: no performance comparison.

**Text Equivalent:** Distribution proves the command in isolation and verifies
the merge before any rollout. Native and legacy targets proceed independently.
On each desktop the AI service precedes personal ordering. Each owner verifies
and can reverse its own changes. The coordinator updates this table and the
manifest together when scope, a dependency or ownership changes.
