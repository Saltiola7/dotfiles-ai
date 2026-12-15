---
name: dotfiles-ai-install
description: Install or convert dotfiles-ai's generic RHEL target for the invoking user, choosing optional features, through the public install runbook. Never signs in or uses sudo.
---

# dotfiles-ai Install (RHEL)

Guide one user through `docs/RHEL_INSTALL.md` in the dotfiles-ai source. The user
runs the installer; this skill gathers choices and explains results. It never
signs in for anyone, copies a credential, uses `sudo` or writes outside the
user's home.

## Steps

1. **Prerequisites.** Read the runbook's host prerequisite table. If the installer
   reports a missing one, stop and give the user the exact line to pass to the
   machine's administrator. Don't work around it.
2. **Features.** Ask which optional features the user wants. Each is off unless
   chosen: `personal-ai`, `onepassword`, `pm-kernel`, `atlassian-mcp`,
   `prefect-mcp`, `jfrog-cli`, `history-projection`.
   - DKS is retired.
   - Hermes and the R&D worker are not available on RHEL yet.
   - Mention that the 1Password CLI can't run under OS Login.
3. **Install.** Run the runbook's download and `python3 … --feature …` command with
   the chosen features, and report its summary lines.
   - An existing `remote-user-bootstrap` install converts in place, and its answers
     are kept.
   - To change features on an existing install, edit the `enabled` keys in
     `~/.config/dotfiles-ai/chezmoi.toml`, then run `dotfiles-ai-update`.
4. **Shell.** If the installer says `~/.bashrc` doesn't source `~/.bashrc.d/*`,
   show the loop to add and let the user decide. Personal dotfiles own `.bashrc`.
5. **Sign-in guidance.** The user runs `vertex-reauth` for Vertex, and the
   provider's own login for personal AI. For `atlassian-mcp`, have the user
   run `opencode mcp auth atlassian` outside a project, then `opencode mcp list`.
6. **Herdr.** On a machine moving from the retired `remote-herdr` runtime, follow
   the runbook's Herdr section in order: pause saved machines,
   `dotfiles-ai-herdr-cutover`, verify, and only after a verified restart
   `--retire`. Each step needs the user's yes.
