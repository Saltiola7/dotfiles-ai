# Install dotfiles-ai on RHEL

This runbook installs dotfiles-ai's generic RHEL target for **your own user** on any
RHEL 10 x86_64 machine, personal or provided by an employer. You run it yourself.
Nothing here uses `sudo`, writes outside your home or asks for a credential. The
normative contract is
[`features/rhel-target.md`](specs/dotfiles_ai_distribution/features/rhel-target.md).

## 1. Host prerequisites

You can't install these yourself; the machine's administrator provides them. The
installer checks them and stops before writing anything if one is missing.

| Prerequisite | Needed for |
|---|---|
| `bubblewrap`, with `/usr/bin/bwrap` root-owned, no setuid or setgid, and no group or other write | DBSCTR evidence sandbox |
| `git` | Source checkout, Worktrunk, DBSCTR |
| System Python 3.12 to 3.14 (`python3`) | Bootstrapping `install/rhel.py` (apply then provisions `uv`-managed `python3.14` in `~/.local/bin` for managed root CLI helpers) |
| `curl` and `tar` | Downloads |
| A systemd user manager with linger enabled for you (`loginctl enable-linger <user>`, run by an administrator) | Herdr and the OpenCode service survive logout and start at boot |
| Rootless Podman with subordinate IDs | Only if you choose PM Kernel |

## 2. Choose your features

Core is always installed: stock Herdr with its `herdr.service` user unit, OpenCode
with the shared service, DBSCTR and its skills, Graphify and its OpenCode skill,
mise and uv, managed DVC, and Worktrunk. These optional features are off unless you choose them:

| `--feature` | What you get |
|---|---|
| `personal-ai` | Codex CLI and your own OpenAI or Codex sign-in, personal default models and tools |
| `onepassword` | 1Password CLI (it can't run under OS Login, because it reads `/etc/passwd` directly) |
| `pm-kernel` | PM Kernel with local PostgreSQL in rootless Podman |
| `atlassian-mcp` | Atlassian MCP v2 for OpenCode, with your own OAuth sign-in |
| `prefect-mcp` | Prefect MCP adapter (mise-managed Python 3.13) |
| `jfrog-cli` | JFrog CLI |
| `history-projection` | Session history projection |

Not offered: DKS (retired), and Hermes and the R&D worker, which are macOS-only
until their systemd port.

In stock Herdr, press `Ctrl+B`, then `i` to park an idle OpenCode pane.
Press `Ctrl+B`, then `u` in its marker to resume the saved session. If the
legacy Herdr runtime is still in use, apply again after the existing cutover.
To activate the shortcuts in a running server, use `herdr server reload-config`.

## 3. Install

```bash
curl -fsSL https://raw.githubusercontent.com/Saltiola7/dotfiles-ai/main/install/rhel.py -o /tmp/dotfiles-ai-rhel.py
python3 /tmp/dotfiles-ai-rhel.py --feature personal-ai --feature pm-kernel   # your choices
```

The installer:
1. checks the host prerequisites;
2. puts checksum-pinned `chezmoi` in `~/.local/bin`;
3. clones the public source to `~/.local/share/chezmoi-dotfiles-ai`, tracking `main`;
4. writes `~/.config/dotfiles-ai/chezmoi.toml` from your features, if that file doesn't exist yet;
5. applies the target.

Running it again changes nothing.

An install made earlier by `remote-user-bootstrap` converts in place. Your source
checkout and answers are kept, and the checkout moves to `main`. Keys this target no
longer reads, such as `herdr.runtime`, are reported and left alone.

### Your shell

dotfiles-ai adds only drop-ins under `~/.bashrc.d/`. Your `.bashrc`, prompt,
aliases and atuin belong to your own dotfiles, if you have any. RHEL's default
`.bashrc` already loads `~/.bashrc.d/*`. If yours doesn't, the installer tells you
which loop to add. Files an earlier release wrote, such as `.bashrc` and
`starship.toml`, stay where they are.

## 4. Sign in

Sign in to providers yourself:
- **Vertex in OpenCode:** run `vertex-reauth`. The machine or your configuration
  supplies the project.
- **Personal AI:** use the provider's own login.
- **Atlassian MCP:** outside a project, run `opencode mcp auth atlassian`,
  then `opencode mcp list`. Check for project overrides before relying on v2.

## 5. Update and roll back

```bash
dotfiles-ai-update                       # follow main
dotfiles-ai-update --rollback <full-sha> # apply an earlier commit of main
```

Both refuse, changing nothing, while your source checkout has local changes. After
a rollback, the next plain update returns to `main`.

To change features later, edit the `enabled` keys in
`~/.config/dotfiles-ai/chezmoi.toml`, then run `dotfiles-ai-update`.
For Atlassian, add `[data.dotfiles_ai.atlassian_mcp]` with `enabled = true`
if absent. A new installer flag won't replace saved answers. Setting it to
`false` stops management; follow [the removal steps](UPDATES.md#atlassian-mcp-for-opencode)
to withdraw a registration.

### Idle-stop integration

The watchdog only reports. Read the latest per-user report with
`python3 -I ~/.local/share/dotfiles-ai/remote-agent-watchdog.py`.
Save any drafts and close retained or unverified clients yourself before an idle-stop
test. A missing/stale report, or one showing a pending client, isn't clearance.

Leave `remote_user_environment.idle_hold` off until the host owner has migrated
the manual and sequence hold writers and provisioned the per-user runtime paths.
Set it to `true` in the local answers to select the OpenCode server plugin, for
immediate turn, shell and job hold events, and `opencode-idle-hold.timer`. The timer
is bound to `opencode-shared.service` and keeps the 60-second idle observation
running even when no project location is open or after OpenCode evicts idle
locations. Its
separate service enrollment, fixed-port override, hold expiry and rollback order
are in the [runtime contract](specs/dotfiles_ai_distribution/features/remote-agent-idle.md).
Reapply does not restart a healthy service. Coordinate adoption of new service
environment settings with the owner. Restore conservative host accounting before
turning off the producer; keep sessions, holds and credentials intact.

For hosts that recognize the [idle observation format](specs/dotfiles_ai_distribution/features/remote-agent-idle.md#enrolled-idle-observation-distinguish-verified-idle-from-loss-of-observation),
the owner can additionally set `DOTFILES_AI_IDLE_OBSERVATION_V1=1` in that
service environment. Leave it unset with a numeric-only host or old writer.
A live deadline stays numeric. Without one, only an authenticated idle sample
can write a fresh `idle-v1` record. `unknown`, zero or an expired deadline gives
no clearance. Check a quiet provider wait and observer loss in isolated slots
before enrollment. To roll back, restore conservative host accounting first;
keep the upgraded writers and reader until a normal write leaves a numeric
slot. Never erase a live deadline to downgrade.

The plugin and the timer log to
`journalctl --user -u opencode-shared.service -u opencode-idle-hold.service` only
when the observer changes state:
- `OpenCode idle hold unavailable (reason=…)`: the host keeps the VM up.
- `OpenCode idle observation slow (…)`: a sample used more than half its
  15-second deadline.
- `OpenCode idle hold restored (…)`: samples are normal again.

The reason classes, elapsed time and location count are defined in the
[diagnostics contract](specs/dotfiles_ai_distribution/features/remote-agent-idle.md#observation-latency-peer-verification-and-diagnostics).
A plugin update loads only after you restart that service.

## 6. Herdr

`herdr.service` runs your Herdr server and starts at boot. Attach with `herdr`
locally, `ssh -t <host> herdr`, or a saved Herdr machine. Agent panes resume their
exact OpenCode sessions after a restart or reboot, with no client attached.

If you're moving from the retired `remote-herdr` runtime:
1. Pause saved Herdr machines on every client.
2. Run `dotfiles-ai-herdr-cutover`. It stops the old runtime gracefully, so your
   layout is saved, then starts `herdr.service` on the same layout.
3. Undo with `dotfiles-ai-herdr-cutover --rollback` while the old runtime is still
   on disk.
4. Once you've verified a restart, remove the old runtime and its state with
   `dotfiles-ai-herdr-cutover --retire`.
