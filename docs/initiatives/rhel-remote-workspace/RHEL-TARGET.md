# RRW-007L: Generic RHEL target

**Slice:** `rrw-007l-generic-rhel-target`. **Cycle:** `RRW-007L-RHEL-TARGET`.
**Coordinator:** the `rhel-remote-workspace` Initiative in the private remote-workspace coordinator repository.
**Normative contract:** [`features/rhel-target.md`](../../specs/dotfiles_ai_distribution/features/rhel-target.md).
**Plan:** [`RHEL-TARGET.plan.json`](RHEL-TARGET.plan.json), with the Engineering Profile
`docs/specs/dotfiles_ai_distribution/PROFILE.md`.

| Field | Value |
|---|---|
| Context | `dotfiles_ai_distribution` |
| Risk | elevated |
| Delivery | Draft PR to `main`, then the owner's workspace install and cutover (Deploy, Operate) |
| Executor | Fork A on the workspace (INT-098). It pushes as Saltiola7 through a second `gh` account, routed per repository owner (INT-102) |
| Depends on | `rrw-018` (delivered 2026-12-03, outcome "stock") and `rrw-017` (delivered 2026-12-03: machine environment and host prerequisites on the workspace) |
| Followed by | `rrw-007i` (personal dotfiles take over the shell files) and `rrw-006` (a colleague installs from the runbook) |

## Scope

1. **Install and update:** `docs/RHEL_INSTALL.md`, the `dotfiles-ai-install` skill, an
   install command with pinned chezmoi, `dotfiles-ai-update`, rollback to a full commit,
   and in-place conversion of revision-pinned installs. Retire `remote-user-bootstrap` and
   the `remote-user-foundation` commands on the RHEL target.
2. **Features:** setup asks about each optional feature. Remove the RHEL refusal of
   knowledge services, Hermes and the R&D worker, and render them as on the Linux
   workstation target, using systemd user units.
3. **Host prerequisites:** publish the list in the runbook, and have the installer check
   it before any write.
4. **Shell:** stop managing `.bashrc`, `.bash_profile`, `.common_profile`, starship and
   atuin on the RHEL target, leaving the files in place. Keep only `~/.bashrc.d` drop-ins.
5. **Herdr:** install pinned stock Herdr and the `herdr.service` user unit with paced
   agent resume and a current OpenCode integration. Retire the `remote-herdr`
   controller, `herdr-core`, `herdr-host`, the custom build, `herdr-server-owner`,
   `remote-agent-readiness` and `remote-herdr-tui.service` there.
6. **OpenCode:** configure the `google-vertex` provider with `{env:GOOGLE_VERTEX_PROJECT}`
   and `{env:GOOGLE_VERTEX_LOCATION}`, falling back to local answers, with the
   isolated credential. Remove `google-vertex-anthropic`.
7. **Workspace cutover:** with the owner's approval, convert the owner's install and cut
   the live TUI over to `herdr.service`. Record counts, run one owner-approved VM
   restart, then remove the held state with the owner's approval.

## Constraints

- No company values, credentials or host names in source, tests or evidence.
- No `sudo`, no system-wide writes and no GUI applications.
- The macOS and Omarchy targets are unchanged. Their render tests must still pass.
- Evidence reports counts only: never session IDs, titles, paths or pane identities.
- The retained `remote-herdr` runtime and its state stay on disk until the owner
  verifies the cutover. Rollback re-enables it.

## Acceptance

Acceptance is every scenario in the normative contract, plus the validation strategy
there: render tests, the no-company-values check, installer stub tests, the RHEL CI
lane, and the live cutover with the owner-verified restart.
