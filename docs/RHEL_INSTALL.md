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

Scoped operations are explicit and never change the plain update or rollback
behavior:

```bash
dotfiles-ai-update --scoped preview  --pin <40hex> --target <home-rel>...
dotfiles-ai-update --scoped apply    --pin <40hex> --target <home-rel>... --preimage <dir>
dotfiles-ai-update --scoped rollback --pin <40hex> --target <home-rel>... --preimage <dir>
```

`--pin` must be a full lowercase 40-hex commit matching clean fetched `origin main`.
Each `--target` must be a canonical relative non-symlink path present in the pinned
`managed` output with the expected file or directory kind. Local edits, wrong
target types, symlinks, traversal, drift, abbreviated or unknown pins, unlisted
mutations, `--force`, `--parent-dirs`, flag conflicts and unsafe preimages or
state paths are refused. Preview and preimage checks use isolated
`--persistent-state <scratch>/state.boltdb` and `--cache <scratch>/cache`; they
create or change no configured state database or unlisted path. Apply captures
the exact target tree and configured state precondition in a private
`0700`/`0600` `<preimage>/manifest.json` before writing only selected targets;
a second apply is empty, and a partial failure retains the preimage without
replay. Rollback requires the same pin, target list and preimage; it refuses and
preserves intervening target, unmanaged or state edits, otherwise restores the
captured targets, modes and state precondition.

To change features later, edit the `enabled` keys in
`~/.config/dotfiles-ai/chezmoi.toml`, then run `dotfiles-ai-update`.
For Atlassian, add `[data.dotfiles_ai.atlassian_mcp]` with `enabled = true`
if absent. A new installer flag won't replace saved answers. Setting it to
`false` stops management; follow [the removal steps](UPDATES.md#atlassian-mcp-for-opencode)
to withdraw a registration.

### Scoped Linux worker rollout retry

**Isolated rehearsal only. Do not run this procedure on live hosts.**
The #509 baseline refuses multiple workers. After the ready
[`linux-rollout-source`](initiatives/native-slice-builders/LINUX-ROLLOUT-SOURCE.md)
slice is delivered, re-pin in Discovery, verify both update owners and repeat
the rehearsal. Require an approved amendment, independent exact-head review,
fresh paired previews and preimages, and separate deployment approval.
The retry uses a clean detached worktree and the existing private `chezmoi.toml`
for an exact-target `chezmoi` apply. Recheck the remote `main` tip against
the pin before each host's apply. Stop on fetch failure or a mismatch.
Set the source path for this host (`~/Projects/dotfiles-ai` on Omarchy,
`~/.local/share/chezmoi-dotfiles-ai` on RHEL). L1–L4 run on Omarchy only;
L5–L8 remain held until RHEL IAP SSH authentication is restored.

```bash
PIN=1b384d7c85d1d7490c3c9921aeab9d3168323fe2
SOURCE="$HOME/Projects/dotfiles-ai"       # RHEL: "$HOME/.local/share/chezmoi-dotfiles-ai"
CONFIG="$HOME/.config/dotfiles-ai/chezmoi.toml"
check_main() {
  git -C "$SOURCE" fetch origin refs/heads/main || return 1
  test "$(git -C "$SOURCE" rev-parse 'FETCH_HEAD^{commit}')" = "$PIN"
}
check_main || exit 1
scratch="$(mktemp -d)" || exit 1
PINNED="$scratch/dotfiles-ai"
(umask 022; git -C "$SOURCE" worktree add --detach "$PINNED" "$PIN") || exit 1
check_source() {
  local changes
  test "$(git -C "$PINNED" rev-parse HEAD)" = "$PIN" || return 1
  changes="$(git -C "$PINNED" status --porcelain)" || return 1
  test -z "$changes"
}
check_source || exit 1
```

Leave installed `herdr-opencode-restore` and `herdr-server-owner` copies
untouched. Their retirement from source grants no host cleanup authority.
Select only the managed worker targets and refuse a wrong target type before
writing. A conditional Vertex agent is included only if the host's rendered
`managed` output contains it. Do not use `--parent-dirs` or `--force`.

```bash
MANAGED="$(chezmoi --config "$CONFIG" --source "$PINNED" \
  --persistent-state "$scratch/preview-state.boltdb" \
  --cache "$scratch/cache" managed)"
targets=(
  "$HOME/.agents/skills/dbsctr/references/delegation-handoff.md"
  "$HOME/.agents/skills/handoff-relay"
  "$HOME/.config/dotfiles-ai/integration_coordinator"
  "$HOME/.config/dotfiles-ai/workflow-policy.json"
  "$HOME/.local/bin/dbsctrctl"
  "$HOME/.local/bin/workflow-policy"
  "$HOME/.local/bin/swarm-home"
  "$HOME/.config/opencode/opencode.json"
  "$HOME/.config/opencode/agents/build-gpt.md"
  "$HOME/.config/opencode/agents/builder-openai.md"
  "$HOME/.config/opencode/commands/handoff-relay.md"
  "$HOME/.config/opencode/commands/swarm.md"
)
for optional in "$HOME/.config/opencode/agents/build-claude.md" \
                "$HOME/.config/opencode/agents/builder-vertex.md"; do
  if grep -Fxq "${optional#"$HOME/"}" <<<"$MANAGED"; then targets+=("$optional"); fi
done
for t in "${targets[@]}"; do
  rel="${t#"$HOME/"}"
  grep -Fxq "$rel" <<<"$MANAGED" || { echo "not managed: $rel" >&2; exit 1; }
  case "$rel" in
    .agents/skills/handoff-relay|.config/dotfiles-ai/integration_coordinator)
      if [ -e "$t" ] || [ -L "$t" ]; then [ -d "$t" ] && [ ! -L "$t" ] || { echo "wrong target type: $rel" >&2; exit 1; }; fi ;;
    *)
      if [ -e "$t" ] || [ -L "$t" ]; then [ -f "$t" ] && [ ! -L "$t" ] || { echo "wrong target type: $rel" >&2; exit 1; }; fi ;;
  esac
done
(umask 022; chezmoi --config "$CONFIG" --source "$PINNED" \
  --persistent-state "$scratch/preview-state.boltdb" \
  --cache "$scratch/cache" \
  diff --exclude scripts --recursive --no-pager "${targets[@]}")
```

Review the preview; it must contain only the selected worker paths. Delete
only the scratch preview state after the readback; the preview must not
create or change the configured state database or any unlisted path outside
the preview. At #509, check `integration_coordinator/review_proof.py` with the
other managed modules. The idle-hold plugin and presenter stay outside this
list. Stop if the rendered configuration requires a change to either. Capture
a private preimage of every selected target before applying, including absent
paths and existing unmanaged files inside the coordinator directory:

```bash
PREIMAGE="$HOME/.local/state/dotfiles-ai/rollout-preimages/$(date -u +%Y%m%dT%H%M%SZ)-worker"
(umask 077; mkdir -p "$(dirname "$PREIMAGE")"; mkdir -m 700 "$PREIMAGE")
present=(); absent=()
for t in "${targets[@]}"; do
  rel="${t#"$HOME/"}"
  if [ -e "$t" ] || [ -L "$t" ]; then present+=("$rel"); else absent+=("$rel"); fi
done
printf '%s\n' "${present[@]}" > "$PREIMAGE/present"
printf '%s\n' "${absent[@]}" > "$PREIMAGE/absent"
(umask 077; if ((${#present[@]})); then tar --same-permissions --numeric-owner -C "$HOME" -cpf "$PREIMAGE/targets.tar" "${present[@]}"; fi)
(umask 077; cd "$HOME" && for rel in "${present[@]}"; do stat -c '%F %u %g %a %s %n %N' "$rel"; done > "$PREIMAGE/manifest.txt")
(umask 077; if [ -f "$PREIMAGE/targets.tar" ]; then sha256sum "$PREIMAGE/targets.tar" > "$PREIMAGE/targets.sha256"; fi)
if [ -e "$HOME/.config/opencode/agents/discovery-coordinator.md" ]; then
  (umask 077; tar --same-permissions --numeric-owner -C "$HOME" -cpf "$PREIMAGE/legacy-discovery-coordinator.tar" .config/opencode/agents/discovery-coordinator.md)
fi
```

Apply with an explicit permissive umask, verify an empty second delta and check
the exact modes (`755` for the three `.local/bin` helpers and the two target
directories, `600` for `workflow-policy.json` and `opencode.json`, `644` for
the managed coordinator/agent/command/reference files). After
`linux-rollout-source` is delivered, use `dotfiles-ai-update`'s scoped
preview/apply/rollback mode for the reviewed target set and pin; never invoke
the plain full update as a scoped operation. In isolation before that source
slice, the explicit commands below remain the rehearsal baseline:

```bash
check_main && check_source || exit 1
(umask 022; chezmoi --config "$CONFIG" --source "$PINNED" \
  apply --exclude scripts --recursive --no-tty "${targets[@]}") || exit 1
check_main && check_source || exit 1
(umask 022; chezmoi --config "$CONFIG" --source "$PINNED" \
  apply --exclude scripts --recursive --no-tty "${targets[@]}") || exit 1
(umask 022; chezmoi --config "$CONFIG" --source "$PINNED" \
  diff --exclude scripts --recursive --no-pager "${targets[@]}")  # require no output
```

Do not restart the system or the running OpenCode service. Verify installed
bytes, modes, rendered policy `source_commit`, and helper/CLI identity without
opening a home. Agent, permission and command changes that load at service
start remain installed but inactive until the next legitimate start. During
separately approved active verification, Swarm opens once with explicit
`--project` selection and reuses only the exact live coordinator in the
selected project. A missing recorded coordinator holds with
`coordinator_missing` (exit 3); preserve the pane and record. Never invoke a
retired helper or start a replacement to clear the hold. RHEL L5–L8 wait for
restored RHEL IAP SSH authentication.

**Rollback rehearsal only.** The previous procedure below can remove later
edits recursively. Keep it off live hosts until the owner proves preservation
of new and unmanaged entries at the new pin. On drift,
prompt EOF, unexpected diff or partial failure, stop new launches, retain the
preimage and either reconcile with the owner or roll back:

```bash
# Stop new launches. Preserve any later edit that matches neither the pinned
# target nor the preimage; reconcile it with its owner before removing targets.
for t in "${targets[@]}"; do
  rel="${t#"$HOME/"}"
  if [ -e "$HOME/$rel" ] || [ -L "$HOME/$rel" ]; then rm -rf -- "$HOME/$rel"; fi
done
(umask 077; if [ -f "$PREIMAGE/targets.tar" ]; then tar --same-permissions --numeric-owner -xpf "$PREIMAGE/targets.tar" -C "$HOME"; fi)
```

After confirming no live session binds the retired agent, remove only
`~/.config/opencode/agents/discovery-coordinator.md` and record it in the
receipt; restore `legacy-discovery-coordinator.tar` on rollback if removed.
A plain `dotfiles-ai-update` still follows `main` and is not a scoped apply.
The contract and exact target ownership are in
[`LINUX-WORKER-ROLLOUT.md`](initiatives/native-slice-builders/LINUX-WORKER-ROLLOUT.md#scoped-retry-implementation)
and [`LINUX-ROLLOUT-SOURCE.md`](initiatives/native-slice-builders/LINUX-ROLLOUT-SOURCE.md).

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
