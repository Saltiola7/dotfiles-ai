# Manual dependency updates

Use this when an upstream release becomes available. **There is no universal
upgrade-all command or background autoupdate enabled by this runbook.** “All
dependencies” means the manifests, installers and supported optional features in
this repository—not every program already installed on a host.

This is operator reference, not activation approval. The active workflow backlog
is source-only: merge it first, then approve an exact host plan before activation.
No fleet rollout, VM operation, service restart or ownership migration is implied.
The [native-platform update contract](specs/dotfiles_ai_distribution/features/native-platform-updates.md)
distinguishes prepared source from deployed qualification; do not infer host state
from a branch's templates.

The shared `dotfiles-ai-update` skill is the conversational entry point for
dependency checks and explicit updates. It resolves this selected source even
when invoked from another project. It reads this runbook rather than maintaining
a second inventory. Source preparation does not install the skill automatically.

## Dependency cutover and CI lane retirement

Use the managed [Dependency Upgrade skill](../dot_agents/skills/dependency-upgrade/SKILL.md)
for upgrade planning and matrix review. This runbook owns the repo-specific
commands, required contexts, and release sequencing.

For each dependency and owned deployment target, **choose one active version**.
Qualify a candidate before changing the active pin; don't leave the previous pin
running the full suite after cutover. Treat a different OS, architecture,
supported language runtime or genuinely different deployed service as a
separate compatibility contract, not as a reason to test old packages on every
platform. Keep compatibility for retained state and data formats distinct from
support for the executable that originally produced them.

1. **Inventory.** Record the active and candidate versions, owning installer,
   affected deployment targets, package/lock digests, and the exact workflows,
   aggregate names, required contexts and coordinator policy affected by the
   update. Include local tools, guests, remotes and production where applicable.
2. **Qualify.** Run the same required suite with the proposed pin on the
   appropriate target. Add focused tests for changed APIs/CLI behavior and
   existing-state migration. Compare against the old pin only to isolate a
   regression or prove a rollback path; prefer one-off/manual qualification,
   not an evergreen PR or schedule lane.
3. **Cut over atomically in source.** Update manifests, lockfiles, installers,
   digests, validators, docs, and CI together. Keep one full suite for the
   selected dependency set per target/runtime profile. Do not add a second
   version-named required context for routine upgrades. When an existing
   required context must change, first verify exact candidate evidence and
   plan the native protection and coordinator migration as a separately
   approved step. Do not bypass, fake, or temporarily drop required evidence.
4. **Activate and retire.** Apply the separately approved target plan and
   verify each target's installed identity, service/workspace smoke and relevant
   acceptance checks. Remove retired installer/validator/CI entries when
   that target cuts over, including manual/scheduled jobs, stale cache scopes
   and obsolete check mappings. If a temporary overlap is unavoidable, record
   a named owner, reason, UTC expiry and removal ticket; keep any old-pin
   comparison scoped and outside normal required PR CI. Expiry triggers review
   or removal, not silent extension.
5. **Rollback.** Keep the exact known-good release/configuration and artifact
   identities as rollback material; test restoration on a disposable target.
   Rollback restores a previously qualified profile under its own authorization
   and revalidation. It does not require perpetual old-pin PR CI or unreviewed
   downgrade of state.

### Advisory matrix check

The [audit inventory](../.github/ci/dependency-lanes.toml) identifies full-suite
jobs whose actual YAML matrices should be inspected. Explicitly classify every
axis as a dependency pin, target/runtime profile or shard. The audit groups by
event and profile, ignores declared shard axes, and reports multiple
dependency pin combinations for the same profile. A new full-suite matrix
or new dependency axis must be added to the inventory in the same PR. Run it
locally with:

```bash
uv run --isolated --no-project --with pyyaml==6.0.3 --python 3.14 \
  python .github/ci/audit-dependency-lanes.py
```

The [advisory workflow](../.github/workflows/dependency-lane-audit.yml) runs on
protected main when workflow or inventory files change, or on demand from main.
Run locally before reviewing a PR; it does not execute pull-request code. Do
**not** make it a required check. This is not a general Actions evaluator or proof a job covers a full suite:
it only reads declared jobs, bounded static axes, literal `include`/`exclude`
and the supported
event-conditioned `fromJSON` pattern. Treat `UNREVIEWED` output, shell-selected
versions, multiple full-suite jobs with different names, and reusable workflows
as a manual audit, not a pass. It does not change tests, pins, protections or
the coordinator.

### Worktrunk retirement gate

The current ordinary full-suite workflow uses a single Worktrunk pin on Linux.
The Python compatibility profiles on scheduled or manual runs are separate
runtime contracts, and each profile's four partitions make up one full suite.
The former macOS 0.80.0/0.81.0 dual full-suite matrix is historical; do not
reintroduce it to qualify a routine tool upgrade. This describes workflow
source, not every machine's installed binary or live protection settings.

* Qualify the selected replacement, including hook behavior and old worktree
  state, on each affected deployment target. Preserve user branches,
  worktrees, and data. Do not synthesize receipts or reinterpret an old run.
* Read the current native protection contexts and integration policy before
  changing workflow jobs. Preserve the current worker coverage, aggregate,
  strict base/status requirements and exact-attempt receipt verification
  unless an explicitly coordinated migration changes their implementation.
* Remove a version-specific temporary lane once the affected target cuts over.
  Keep migration fixtures even after retiring the executable. Treat the
  Python runtime floor and scheduled compatibility cadence as separate
  decisions.

## Remote-user setup inputs

### Default worktree activation (RRW-007E)

Explicit remote apply initializes missing activation at the exact default
`$HOME/.local/state/worktrees` on the home filesystem. No new flag/manual step
is needed for a fresh default. Existing activation is never overwritten; changed
source/policy, Worktrunk version or mount bindings still require review. See the
[activation contract](specs/dotfiles_ai_distribution/features/remote-worktree-activation.md).

### OpenCode after remote boot (RRW-F01)

The remote profile enables `opencode-shared.service` under the user's default
target. Fork A supplies systemd lingering for declared users; no login is needed
for the manager to start this loopback-only foreground native shared service.
Reapply does not restart healthy sessions, including pre-existing native services
which the unit leaves intact until a later boot. On a qualified managed Linux
service, run `opencode-upgrade` from an independent shell and keep the service
quiet until it returns. Idle terminals may stay open. The command checks the
owner and activity, installs through the native updater, and restarts only
the user unit when a qualified newer version needs activation. For a native
update outside this route, a separate owner-coordinated restart may still be
needed before the wrapper accepts attachment. See the
[boot-service contract](specs/dotfiles_ai_distribution/features/remote-opencode-service.md).

For RHEL users enrolled in [idle-stop integration](RHEL_INSTALL.md#idle-stop-integration),
requalify the native event, provider-wait, child-work and attachment fixtures on
each OpenCode update. In 2.3.2, reconnecting to the same saved session does not
restore an unsent TUI draft. Save unsent work and close retained clients before
an unqualified transition. Before updating or removing an enrolled runtime,
restore conservative host accounting;
verify the new version and the participating hold writers before reenabling it.
The watchdog only reports. A restarted watchdog needs a new uninterrupted
ten-minute observation to report a lost endpoint.

### Native mise lock formatting (RRW-F04)

The managed remote lock matches native mise's exact generated header, blank lines
and final newline. Interpreter pins and artifact hashes are unchanged. If native
mise has rewritten only that known formatting, the updated desired bytes match
the existing file and ordinary apply converges without a reset or `--force`.
Do not overwrite a live lock to conceal other drift; investigate it separately.

### Repository Python version files (RRW-F05)

Remote mise enables `idiomatic_version_file_enable_tools = ["python"]`.
Repository `.python-version` files now select project Python instead of inheriting
the global Prefect baseline. Install the requested interpreter with mise in that
repository; uv still never downloads interpreters. Installer and adapter calls
remain isolated from project/HOME version files and keep their pinned adapter Python.

### Remote Worktrunk activation (RRW-F03)

The remote profile renders private workflow-policy.json from the workspace data
alongside native Worktrunk config. Apply does not activate it. The owner must
review `workflow-policy snapshot` and separately install that exact proposal as
mode-0600 workflow-policy.activation.json; see the
[owner activation steps](specs/dotfiles_ai_distribution/features/remote-worktrunk-policy.md).

### Lifecycle registration on the remote profile (REMOTE-LIFECYCLE-PREREQ-001)

Explicit remote apply installs the pinned user-local `uv` beside mise and gh,
with or without the Prefect option, and owns the managed DVC runtime: the lock
renders at `~/.config/dotfiles-ai/runtime/dvc/requirements.txt` and
`install-managed-dvc.sh` creates the hash-qualified generation with the system
interpreter. The host needs a system Python 3.12 to 3.14, package-index
reachability during apply, and bubblewrap at `/usr/bin/bwrap` (root-owned, not
writable by group or others) for lifecycle evidence isolation. A `~/.local/bin/uv`
that is a symlink fails the tool hook; remove or replace it before apply. See the
[storage contract](specs/dotfiles_ai_distribution/features/workflow-storage-policy.md#managed-dvc-runtime-qualification).
Fork A may document this step, but neither fork writes the owner's activation.
Without it new allocation still refuses; existing work remains retained.

### Existing Codex users upgrading

`codex-project` preserves native top-level `tui` and `notice` tables, including
first-launch screen-reader detection, without accepting edits to managed models,
hooks, approval/sandbox controls or arbitrary project-trust entries. Automatic
legacy migration requires a verifiable managed baseline; unknown drift remains
blocked. Do not reset `CODEX_HOME/config.toml` or delete its ownership manifest.
The version-2 private manifest separates managed-setting fingerprints from full
file digests; exact private preimages and transaction recovery remain in place.
Old projectors cannot read version 2, so downgrading to one needs separately
reviewed metadata migration, not an unconditional rollback/reset.

On the RHEL target each user receives this repair with their own
`dotfiles-ai-update`; the retired revision fetch through `remote-user-bootstrap`
no longer applies. This repair does not touch the owner's live config, sessions,
history or authentication.
Keep native config writers quiescent for a guaranteed upgrade snapshot; projector
locks coordinate projectors, not an independently writing Codex process. Observed
intervening writes cause refusal with the journal retained, not an automatic reset.

### Setup keys and features (RRW-007L)

Each user installs the RHEL target with [`install/rhel.py`](../install/rhel.py) as
described in the [RHEL install runbook](RHEL_INSTALL.md). The installer writes
`~/.config/dotfiles-ai/chezmoi.toml` (shaped like `config.remote-user.example.toml`)
only when it is missing; keep it private. It records these non-secret settings:

| TOML key | Type / value | Ownership |
|---|---|---|
| `sourceDir` | absolute path to the source clone, tracking `main` | Installer |
| `persistentState` | absolute user-owned chezmoi state file | Installer. Scoped preview and preimage checks isolate both `--persistent-state <scratch>/state.boltdb` and `--cache <scratch>/cache` and create no state database or unlisted path outside the reviewed selection; apply captures the verified state and target precondition in the private `0700`/`0600` preimage before writing. |
| `data.dotfiles_ai.remote_user_environment.enabled` | boolean `true` | RHEL target selection |
| `data.dotfiles_ai.workspaces.schema_version` | integer `1` | Existing Worktrunk policy |
| `data.dotfiles_ai.workspaces.root` | absolute `HOME/.local/state/worktrees` | Policy retains `<repo>-<path-hash>/<branch>` |

Each optional feature is off unless chosen with `--feature`. To change one later,
edit its `enabled` key and run `dotfiles-ai-update`.

| `--feature` | TOML key | Type / default |
|---|---|---|
| `personal-ai` | `data.dotfiles_ai.personal_ai.enabled` | boolean / `false` |
| `onepassword` | `data.dotfiles_ai.onepassword.enabled` | boolean / `false` |
| `atlassian-mcp` | `data.dotfiles_ai.atlassian_mcp.enabled` | boolean / `false` |
| `prefect-mcp` | `data.dotfiles_ai.prefect_mcp.enabled` | boolean / `false` |
| `pm-kernel` | `data.dotfiles_ai.pm_kernel.enabled` | boolean / `false` |
| `jfrog-cli` | `data.dotfiles_ai.jfrog_cli.enabled` | boolean / `false` |
| `history-projection` | `data.dotfiles_ai.history_projection.enabled` | boolean / `false` |

`personal-ai` gates Codex CLI on the RHEL target. `remote-user-bootstrap` and
`remote-user-foundation` (`apply`, `retry`, `rollback`, `status`, `refresh-auth`,
`supported-flags`) are retired on this target; `dotfiles-ai-update` follows `main`
and `dotfiles-ai-update --rollback <full sha>` applies an earlier commit.
Scoped operations are:

```bash
dotfiles-ai-update --scoped preview  --pin <40hex> --target <home-rel>...
dotfiles-ai-update --scoped apply    --pin <40hex> --target <home-rel>... --preimage <dir>
dotfiles-ai-update --scoped rollback --pin <40hex> --target <home-rel>... --preimage <dir>
```

`--pin` is a full lowercase 40-hex commit matching clean fetched `origin main`;
targets are canonical relative non-symlink paths in pinned `managed` output with
expected file/directory kind. Local edits, drift, wrong types, traversal,
symlinks, abbreviated/unknown pins, unlisted mutations, `--force`, `--parent-dirs`,
flag conflicts and unsafe preimages or state paths are refused. Preview and
preimage checks pass isolated `--persistent-state <scratch>/state.boltdb` and
`--cache <scratch>/cache`; preview creates no configured or outside state
database. Apply captures the exact target tree and configured state precondition
in a private `0700`/`0600` `<preimage>/manifest.json` before writing; a second
apply is empty, and partial failure retains the preimage without replay. Rollback
refuses and preserves intervening target, unmanaged or state edits, otherwise
restoring captured bytes, modes and state. Plain update and rollback behavior
remain unchanged.
Keys this target no longer reads (`herdr.runtime`, the `herdr_core` table) are
reported as ignored and left in place.

DKS is retired, and Hermes and the R&D worker stay macOS-only until a later
systemd port: the installer and render refuse `knowledge_store`, `hermes` and
`rnd` on this target.

Existing per-user options retain their owners: Vertex location/account, 1Password
account selection, and Prefect profile/API URL plus credential
**environment-variable names** may be supplied through their existing documented
tables. Never put tokens or copied provider state in setup config. Enabling a
feature does not log the user in or grant permission to copy another user's data.
Choosing `pm-kernel` at install also sets `pm_kernel.postgres_enabled`; history
projection does not imply a Linux refresh daemon.

The RHEL target installs checksum-pinned user-local `mise`, `gh` and `uv`.
Enabling `prefect_mcp` additionally installs **mise-managed Python 3.13.18**
through the reviewed global config/lock. RRW-007C supersedes the earlier
host-provisioned Python prerequisite; an enabled Prefect is verified on the next
install or update. The existing adapter retains its frozen lock,
`--system` interpreter selection and `--no-python-downloads`; no Python download
by uv or lock migration is implied. Remote integrity checks effective local data and
the installed tool bytes. The source owns pins; local config cannot override them.
The bounded tool check runs on every apply without redownloading matching bytes;
a repeated install or update repairs damaged tools.

Worktrunk root qualification/activation remains separately governed by
`workflow-policy`; creating the root or setting a data key does not bypass its
storage checks. Existing checkouts do not move.

On the RHEL target dotfiles-ai no longer manages `.bashrc`, `.bash_profile`,
`.common_profile`, starship (binary and config), atuin (binary, config and server)
or bash-preexec; the user's personal dotfiles own shell, prompt and atuin. Files an
earlier release rendered stay in place. dotfiles-ai adds only `~/.bashrc.d/`
drop-ins: `00-dotfiles-ai-env.sh` (PATH for `~/.local/bin` and mise shims,
`UV_PYTHON_DOWNLOADS=never`), `00-dotfiles-ai-mise.sh` and
`10-dotfiles-ai-worktrunk.sh`. RHEL's default `.bashrc` sources them; the installer
reports how to enable them otherwise and never edits `.bashrc`.

Herdr on the RHEL target is stock Herdr 0.9.5 (the `linux_amd64_asset_*` pin)
under the systemd user unit `herdr.service`, which runs `herdr server`, is enabled
at install and resumes agents with `[session] resume_agents_on_restore = true`,
paced by `startup_per_agent_delay_ms = 250`. Herdr receives its release's generated
skill and native OpenCode integration. The `remote-herdr` controller,
`remote-herdr-core` (herdr-core 0.1.18), the custom `0.9.5+rrw.007k.1` build,
`remote-herdr-tui.service`, `remote-herdr-restore.{service,timer}` and
`remote-agent-readiness` are retired. Move from the old runtime with
`dotfiles-ai-herdr-cutover` (`--rollback`, then `--retire` after a verified
restart); see section 6 of the [RHEL install runbook](RHEL_INSTALL.md#6-herdr).

OpenCode on the RHEL target uses the built-in `google-vertex` provider with
`project: "{env:GOOGLE_VERTEX_PROJECT}"` and `location: "{env:GOOGLE_VERTEX_LOCATION}"`
when the machine exports them, otherwise the local `vertex_project` and
`vertex_location`, and the isolated `vertex-reauth` credential.
`google-vertex-anthropic` is no longer rendered there; macOS and Omarchy are
unchanged.

The remote shared source owns `.config/mise/config.toml`, its Linux-x64
`mise.lock`, and `.bashrc.d/00-dotfiles-ai-mise.sh`. Its locked native installer
runs after the mise/gh/uv bootstrap and before the frozen Prefect installer. A
cached reapply does not upgrade interpreters; source changes and missing installs
use the same mise owner. Disabling Prefect leaves installed Python/environments
intact. mise shims are available noninteractively; interactive activation retains
each repository's own version selection. uv never downloads interpreters, and a
global `UV_PYTHON` value does not override project toolchains. See the
[remote mise contract](specs/dotfiles_ai_distribution/features/remote-mise-toolchain.md).
Adapter installation uses the thin `remote-mise` context to isolate
that reviewed global config from HOME/project configs and global fragments.
Remote Prefect's source-owned `.python-version` participates in its immutable
generation digest: a pin update creates a new qualified generation and retains
the older environment, rather than silently reusing a different interpreter.

This is a source contract, not a live RHEL acceptance receipt. The normative
contract is the [RHEL target specification](specs/dotfiles_ai_distribution/features/rhel-target.md);
live install, Herdr cutover, authentication and other users' acceptance remain
separate.

## Check after a package-manager upgrade

A check is read-only. Use the owner table and bounded version/health probes below;
do not run the update sequence's pull, backup, apply, installer or restart commands.
Compare actual selected executables with their platform-specific source owner,
then report each family as checked, incompatible, unavailable or disabled. Version
output establishes availability only; distinguish it from running-service health,
authentication, stored-state compatibility and activation. Native diagnostic
commands may start a service: verify their interface before using them as a check.

“All dependencies” covers the declared families below, including plugins, optional
services and CI inputs. Resolve effective profile conditions before probing them.
In particular, disabled knowledge-store ownership also disables its managed
quality/reconcile routes even if subordinate flags remain true. Configuration
exclusion does not prove an old installed process has stopped. Do not start a
disabled feature to complete an inventory or claim fleet health from one host.

For each family record privately: source revision/declaration, selected environment,
installer owner, source constraint, installed/running version, check/result, and
remaining action. Review transitive dependencies through their existing locks;
wheel hashes or direct pins alone are not full dependency locks. Published reports
contain portable conclusions, not resolved configuration or host inventories.

If a Worktrunk upgrade blocks the repair checkout, preserve installed state and
seek explicit approval for an isolated official previously qualified binary.
Verify its archive against the recorded checksum and use it only for native
checkout creation with unchanged hooks. Keep the normal executable, configuration,
activation and existing work in place. This is a bounded bootstrap, not a fake
version response, hook bypass or automatic downgrade; fresh source qualification
and separately approved activation still follow.

## Quick checklist

1. Check release notes; select **one tool on one environment**.
2. Find its owner below. Back up affected state and record installed/running versions.
3. Review any required pin change and tests; preview the exact deployment.
4. After approval, use that owner's update route; do not restart unrelated services.
5. Verify the new binary **and** running service; stop on failure, preserving backups.

For an already qualified native installation: OpenCode uses its interactive
`/update`; Codex uses `codex update` in its managed environment. Herdr and
Worktrunk need the reviewed pin/qualification procedure below, not a generic
“latest” command. These instructions do not authorize executing an update now.

## Detailed sequence

1. **Choose one environment and one update family.** Read its release notes and
   the owner table below. Check the selected machine-local chezmoi TOML against
   [the example](../config.example.toml): local overrides can retain old pins,
   change state roots or enable services. Inspect privately; never publish values.
2. **Preserve before changing.** Inspect the source checkout's branch and dirty
   state; stop on unreviewed local changes. Record the current revision, selected
   executable paths/versions and running-service versions separately. Back up the
   affected configuration and state privately; obtain service-consistent database
   backups before a migration. Confirm the configured state volume is available.
3. **Review source first.** For an already clean checkout on the intended tracking
   branch, the [README](../README.md#update-and-validate) uses:

   ```sh
   git -C ~/.local/share/chezmoi-dotfiles-ai pull --ff-only
   chezmoi -c ~/.config/dotfiles-ai/chezmoi.toml apply --dry-run --verbose
   ```

   Substitute the actual selected source/config paths. A fast-forward is not a
   review: inspect the incoming changes and rendered scripts before activation.
   Dry-run output can contain private configuration; keep it local. A pin change
   still needs a reviewed source change and qualification, not an ad-hoc host edit.
4. **Apply only the approved change.** After backlog merge and exact host-plan
   approval, use the selected owner's route below. For chezmoi changes, preview
   the exact target selection again and activate only the reviewed target/script
   set. Do not copy the README's unqualified full `apply` as a harmless refresh:
   scripts can download binaries, provision guests, migrate databases or reload
   services. Do not guess target paths or run raw template scripts.
5. **Verify, record, stop.** Use the checks below. Leave other environments alone;
   record deferred families/platforms rather than trying to force version equality.

## Which owner updates what?

| Family | Existing owner and safe maintenance boundary |
|---|---|
| Optional Cline Desktop / CLI | Independent default-off `cline_desktop.enabled` and `cline_cli.enabled` switches select missing-only installation. Desktop uses the official Homebrew `cline-app` cask on macOS; new CLI installations use npm `cline@3.0.77` on macOS/Linux. Existing installations keep their owner/version. Desktop updates use its native updater or explicitly selected Homebrew cask upgrade; CLI updates use explicit npm installation after reviewing the candidate. Do not replace the deprecated Homebrew CLI formula with npm implicitly. Shared Vertex configuration requires CLI 3+, uses `cline_vertex.enabled` and inherits `opencode.vertex_*`; `cline-vertex` / `cline-desktop` supply the exact ADC path renewed by `vertex-reauth` in a dedicated `~/.cline-vertex` profile and loopback Hub. Finish managed sessions and stop only that profile Hub before changing ADC paths/ports; reauthentication may require restarting it. Default Cline profiles/history remain separate. Check local readiness with each launcher's `--check`, not a paid model request. Native settings preimages under `~/.config/dotfiles-ai/backups/cline/` can contain secrets: retain privately, restore only with Cline stopped, and never publish them. Setting a switch false does not uninstall or delete native data. |
| Native OpenCode | [Bootstrap](../dot_local/bin/executable_opencode-install.tmpl) is missing-only on supported macOS ARM64 and Linux ARM64/AMD64 source routes; reapply is not an upgrade and must not downgrade a healthy newer binary. The [contract](specs/dotfiles_ai_distribution/features/native-platform-updates.md) selects native notify/manual `/update`, no automatic installation or implicit shared-service restart. Use only after that environment's native ownership is qualified/activated. Do not invoke legacy `opencode-update-all` on selected native routes. Legacy Linux pins in TOML are not native update authority. |
| Native Codex | macOS ARM64 [bootstrap](../dot_local/bin/executable_codex-install.tmpl) owns the separate native install directory and preserves `CODEX_HOME`. On the qualified native route, use explicit `codex update` through the managed environment exporting `CODEX_INSTALL_DIR`; no legacy `codex-update-all`. The explicit [headless Linux ARM64 profile](../config.headless-server.example.toml) has its own native missing-only route; ordinary Linux routing remains distinct in [the apply hook](../run_after_update-codex.sh.tmpl). The contract requires native daemon automatic installation disabled independently of notifications; its settings interface was qualified for 0.160.1 and needs requalification on later releases. |
| Herdr | Chezmoi owns the version/protocol/asset URL/SHA-256 tuple in [defaults](../.chezmoidata.toml), with selected local TOML overrides. Review/update the coherent tuple for each supported architecture, installers and matching skill; this is not a `herdr update` command. The [macOS installer](../run_onchange_before_install-herdr.sh.tmpl) checks the asset, version and server protocol, then uses supported live handoff without killing/restarting panes. It refuses incompatible clients, missing handoff support or more than 64 panes. The [Omarchy installer](../run_onchange_after_install-00-remote-herdr.sh.tmpl) refuses an executable upgrade while its server is active; defer to a separately approved maintenance plan, not an automatic stop. The RHEL target installs the stock 0.9.5 `herdr-linux-x86_64` asset from the same `linux_amd64_asset_url`/`linux_amd64_asset_sha256` pin (SHA-256 `14d9e8bc8b4a9e0118d77c32266f76d461f09b40342eb23752960bd89f59929d`) and runs it under the systemd user unit `herdr.service` through [its service script](../run_after_install-05-herdr-service.sh.tmpl), which changes nothing while the retired runtime is still in use and, on a pin bump, replaces the executable and asks for a unit restart (agents resume); the custom build and `herdr-core` are retired there. See the operational hold below. |
| Worktrunk | Homebrew owns the Mac executable. The source validator supports exact **0.83.0, 0.81.0 and 0.80.0** on every host; activation binds the actual version. The macOS bundle hook requires and pins 0.81.0 before non-upgrading reapply. [Linux workstation](../run_onchange_after_install-00-workstation-tools.sh.tmpl) pins 0.83.0 and refuses to replace another installed version; [guest/remote](../run_onchange_after_install-guest-development-tools.sh.tmpl) stays on checksum-pinned 0.80.0. [CI](../.github/workflows/test.yml) exercises 0.83.0. Follow [Worktrunk on macOS](#worktrunk-on-macos) and [Worktrunk on the Linux workstation](#worktrunk-on-the-linux-workstation); source support does not activate a host. |
| Homebrew and host prerequisites | Brewfile contains only the Anomaly tap, `mise` and `worktrunk`; it is not a complete host inventory. Chezmoi, Git, Python, uv, Bun, Lima and other preinstalled host prerequisites retain their actual native installation owner unless a source installer explicitly owns them. Review each owner's supported update procedure separately; no blanket Brew/OS upgrade or second competing installer. |
| Python / uv / Bun / CI | [pyproject.toml](../pyproject.toml) requires CPython `>=3.14,<3.15` and a pytest test group; [uv.lock](../uv.lock) owns its resolved transitive test dependencies. Review constraints and regenerate/review the lock together when changing that family; updating uv itself is separate from updating this lock. [CI](../.github/workflows/test.yml) selects CPython `3.14` across pull requests, weekly Monday runs, and manual dispatch with parallel `shard 0` early checks plus 15 LPT-balanced pytest workers (no duplicate `push: main` rerun; `Semgrep` and `CodeQL` retain `main` coverage), caching verified tool archives and precompiling `dot_local/share/dotfiles-ai/dbsctrctl_core.py`. It retains Node 26.12.1, Node-24-based setup, cache, and artifact actions (`cache` v6.1.0, `upload-artifact` v7.0.2, `download-artifact` v8.0.2), Bun 1.4.4, and the separate `opencode-ai@1.19.4` test fixture. Those are not live OpenCode pins or permission for a global Bun upgrade. Scoped host updates to `dbsctrctl` must apply `~/.local/bin/dbsctrctl` and `~/.local/share/dotfiles-ai/dbsctrctl_core.py` together. The [RHEL userland workflow](../.github/workflows/rhel-remote-user.yml) also runs on CPython `3.14` while [remote tools](../run_after_install-02-remote-tools.sh.tmpl) provisions `uv`-managed `python3.14` for root managed CLI helpers on RHEL 10. |
| Optional Hermes | Disabled by default. [Installer](../run_onchange_before_install-hermes.sh.tmpl) pins Hermes 0.19.0 wheel/SHA and Python 3.13.16 and rejects unsupported existing versions. README documents manual `hermes update --backup` followed by profile health verification, but a newer version can conflict with that installer guard. Reconcile/requalify the source pin before approved maintenance; do not promise any latest release works on reapply. Preserve the backup and authenticate only interactively in that environment. |
| Optional PR-Agent review | The [review contract](specs/continuous_validation/PR-AGENT.md) selects PR-Agent 0.49.0 at an immutable image digest, including its Python and LiteLLM dependencies. Shared continuous-validation installation owns the private worker integration; upstream image tags alone never select an upgrade. Source changes, image provenance, dependency risk and affected regression/runtime qualification must be reviewed together. Review and feedback remain default-off. Interactive Vertex renewal stays with the existing isolated `vertex-reauth` owner. Installation and synthetic qualification never make a live provider call; real review needs separately explicit private model/disclosure settings and activation. |
| Podman, Compose, PostgreSQL and Atuin server | Supported containers are rootless **inside selected managed guests**, not a host-runtime rollout ([configuration](../config.example.toml)). Podman comes from guest provisioning; Compose is asset-pinned. PostgreSQL image/backup location are selected local inputs. PostgreSQL runs as a rootless podman quadlet selected by `enable-pm-postgres` (the darwin Lima configure path retired 2026-11-18). Review enabled Atuin/Postgres service configuration, image compatibility, backups and exact restart/migration plan separately. |
| Embeddings, reranker and models | Optional [embedding installer](../run_onchange_after_install-dbsctr-embedding.sh.tmpl) owns exact llama.cpp/model revisions, sizes and hashes. [Quality installer](../run_onchange_after_install-dbsctr-quality-services.sh.tmpl) and [space manifests](../private_dot_config/dotfiles-ai/knowledge/) own additional runtime/model identities. A new model is not just “latest”: preserve dimensions, space compatibility, artifact verification and required benchmark activation. Keep retrieval activation separate from candidate installation. No paid model requests are needed for this runbook. |
| Auth CLIs | Guest/remote `op` and gcloud are version/checksum-pinned by the guest installer; host `op`, gcloud, `gh` and optional Tailscale retain their actual installation owner unless explicitly provisioned. Updating a binary is not credential migration or reauthentication consent. Preserve isolated ADC, Keychain and per-environment boundaries; never print tokens or copy credentials between hosts/guests. |
| Shell tools and skills | [Atuin](../run_onchange_after_install-atuin.sh.tmpl), [Starship](../run_onchange_after_install-starship.sh.tmpl) and [bash-preexec](../run_onchange_after_install-bash-preexec.sh.tmpl) retain their selected source-owned pins where those installers still run. They no longer apply to the RHEL target, where personal dotfiles own shell, prompt and atuin and dotfiles-ai adds only `~/.bashrc.d/` drop-ins. Repository [skills](../dot_agents/skills/) update with reviewed source; [Herdr skill](../run_onchange_after_install-herdr-skill.sh.tmpl) is generated by its matching binary. Other preinstalled skills are not automatically owned here. |
| Global Graphify | This source's [native uv bootstrap and skill hook](../run_onchange_after_install-graphify.sh.tmpl) owns the single executable version/dependency recipe on macOS ARM64, the RHEL target and Linux workstations. Existing healthy installations are retained, not upgraded or migrated on reapply. The [project adapter](../dot_local/bin/executable_dbsctr-project-graphify) consumes a repository's locked `tools/graphify` project when `tools/graphify/uv.lock` exists and otherwise this `PATH` CLI, verifying each cycle's exact version selection. Follow [Graphify](#graphify) before an explicit update; personal dotfiles must not retain a competing package/installer declaration. |
| Optional DKS Graphify | The [quality installer](../run_onchange_after_install-dbsctr-quality-services.sh.tmpl) stages the separate hash-pinned SQL runtime 0.9.48 used by [dbsctr-graphify](../dot_local/bin/executable_dbsctr-graphify). Package, Python, runtime and producer identities are jointly bound. Preserve it and its disabled state; updating the global CLI neither updates nor qualifies this consumer. |
| OpenCode plugins and SDKs | [Managed configuration](../.chezmoitemplates/opencode.json.tmpl) selects `@dietrichgebert/ponytail@4.10.3` and unversioned `@ai-sdk/openai-compatible` provider adapters. Repository [DKS tool](../private_dot_config/opencode/tools/dks.ts) and [maintenance observer](../private_dot_config/dotfiles-ai/opencode-maintenance-observer/tui.ts) consume distinct OpenCode plugin APIs. Review their native runtime compatibility and actual resolver ownership; source identifiers alone are not a transitive lock. Preserve vendor-owned caches/locks excluded by [.chezmoiignore](../.chezmoiignore). Loading/installing a plugin is not a read-only probe. |
| MCP and Node tooling | [Managed configuration](../.chezmoitemplates/opencode.json.tmpl) declares remote Context7, macOS `1password-mcp`, and disabled browser tools `chrome-devtools-mcp@1.12.0` / `@playwright/mcp@0.0.83`. Node/npm/npx and the 1Password MCP executable retain their installed owners. `npx` may download packages; do not invoke it merely to inventory a disabled server. Authentication and enabling a server are separate actions. |
| Optional JFrog CLI and skills | The default-off [missing-only installer](../run_onchange_after_install-jfrog-cli.sh.tmpl) owns official 2.139.0 assets only when no selected CLI exists. Preserve existing compatible native owners; do not silently upgrade an older CLI. Review upstream release, all supported hashes, isolated qualification and failure/idempotence tests before updating. Seven complete [skills](../dot_agents/skills/jfrog/UPSTREAM.md) share immutable provenance and reversible adaptations in the specialist inventory; review the full resource/helper tree and local ownership patches together. Skill updates do not install a plugin, Agent Guard or MCP, log in, change native client settings or bypass project scans. Retain private deployment preimages and existing authentication for rollback. |
| Optional self-hosted Prefect MCP | [Dedicated project and lock](../private_dot_config/dotfiles-ai/runtime/prefect-mcp/pyproject.toml) bind official source commit, runtime closure and hash-pinned isolated build constraints. The [launcher](../dot_local/bin/executable_prefect-mcp) is the explicit installer/qualifier; use an existing Python 3.13, never a project environment or interpreter download. Review upstream factory/settings/tool changes and advisory results before regenerating the lock; run offline qualification and native stdio/catalog tests again. Native clients own registration, private settings own API/authentication selection, and the existing Prefect owner retains backend service/profile changes. Disabling opt-in does not uninstall a generation or remove a previously registered Codex entry: remove only the exact reviewed entry with the native writer and explicitly reconcile its projector. Retain generations and private preimages for rollback. |
| Inference providers and local models | [Defaults](../.chezmoidata.toml), [managed configuration](../.chezmoitemplates/opencode.json.tmpl) and [agent definitions](../private_dot_config/opencode/agents/) select hosted model IDs and optional LM Studio models. IDs such as an `@default` model are service selections, not immutable artifact checksums. Report configured identities without issuing paid requests; separately qualify availability, capabilities and any changed model behavior. LM Studio owns its installation and model downloads. |
| Optional PostgreSQL/pgvector build | [Containerfile](../dot_local/share/pm-kernel/Containerfile.pgvector) pins the PostgreSQL 19beta3 base digest, development-package version and pgvector 0.8.6 source tuple. [Image builder](../dot_local/bin/executable_pm-postgres-image-build) owns building; configured runtime image selection is separate. Build tools still resolve from the package repository. Image rebuild, data migration, backup and service activation each require their own reviewed scope. |
| Optional Atuin server | [Quadlet](../private_dot_config/containers/systemd/atuin.container) pins Atuin 18.17.1 by image digest and stores SQLite state. This is distinct from the platform's Atuin client owner; changing a client does not update or qualify the server. Preserve server data and review compatibility before container replacement. |
| Dagger CI executor | The [installer](../dot_local/bin/executable_ci-executor) on the Linux ARM64 workstation owns the executor's pins together with the managed [SDK project](../private_dot_config/dotfiles-ai/continuous_validation/dagger_runtime/pyproject.toml) and [runtime lockfile](../private_dot_config/dotfiles-ai/continuous_validation/dagger_runtime/uv.lock): Dagger CLI 0.21.10 (release archive SHA-256 `d1b20d4b8815badc5a8478e7c8fc1031c355c02a7c1beb05509aff32965dc58e`, binary SHA-256 `67e1568cb0908ab99e279984a455dc6cacd2e98f8e06d10f2d634fea82c6b47f`), `dagger-io` 0.21.10 from the frozen lock, and the engine image index `registry.dagger.io/engine@sha256:2a7c054e0864e297671c24a0726ebf1c9747d70291b8843b1726daaff200a334` (`linux/arm64` manifest `sha256:ed032251c9adb0b1ecf2836d8187bae024f4600c55dcb6142a9f3f15e7b2d9b3`). Podman, systemd, uv and the system Python stay host prerequisites with their existing owners. A pin changes only together with the [bootstrap contract](specs/dotfiles_ai_distribution/features/ci-executor-bootstrap.md), the requalification the continuous validation Profile requires and a repeated real apply. The installer never performs the owner's root steps. |
| Dagger CI module toolchain | The [native checks module](../.github/ci/dagger/dagger.json) owns the toolchain its containers build. Its [toolchain data](../.github/ci/dagger/src/dotfiles_ci/toolchain.py) pins UBI 10 `10.1-1779773234`, uv 0.13.15 (also the module runtime's uv, through `[tool.dagger]`), CPython 3.14.10 installed by uv, Node 26.12.1, Bun 1.4.4, chezmoi 2.74.1, Worktrunk 0.83.0 and OpenCode 1.19.4, and builds bubblewrap 0.9.0 from its upstream release tarball (SHA-256 `c6347eaced49ac0141996f46bba3b089e5e6ea4408bc1c43bab9f2d05dd094e1`, recorded after its detached signature verified), because no UBI 10 repository ships it; each release archive is checked against a recorded SHA-256 before use. The [workspace lock](../.github/ci/dagger/.dagger/lock) pins both image tags for `linux/arm64` and `linux/amd64` by index digest: `registry.access.redhat.com/ubi10/ubi` `sha256:15f0a6e2b448ac7aa24425c9ab541e6402dc32b782844a285ccaeffb1c938fe1` and `ghcr.io/astral-sh/uv` `sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027`. `dagger --lock=frozen` refuses a missing entry. The module's own [project lock](../.github/ci/dagger/uv.lock) freezes `dagger-io` 0.21.10 and `uv_build` 0.8.24. A pin changes only together with the [Dagger CI contract](specs/continuous_validation/features/dagger-ci-cutover.md) and a repeated real check on the pinned executor. |
| Optional Omarchy security toolchain | Default-off `blackarch.enabled` gate. The [installer](../run_onchange_after_install-blackarch-toolchain.sh.tmpl) jointly owns the pinned BlackArch `strap.sh` SHA-256 and the curated pacman package list; a strap refresh reviews the new upstream script and re-pins its SHA-256 in the same change, and package-list edits re-trigger the `run_onchange` installer. pacman (official `extra` plus BlackArch repository) owns installed tools on the opting-in host; the pinned security-toolkit runtime stays the exclusive owner of Semgrep CE/Gitleaks/OSV-Scanner and is never installed through this path. AUR-only additions are host operator choices, not source-owned. The [contract](specs/dotfiles_ai_distribution/features/omarchy-security-toolchain.md) owns authorization and evidence boundaries. |
| Reranker Python closure | [Requirements input](specs/dbsctr_knowledge_store/DKS-003.reranker-requirements.in), [macOS ARM64 hash lock](specs/dbsctr_knowledge_store/DKS-003.reranker-macos-arm64-py312.lock) and [runtime/model manifest](../private_dot_config/dotfiles-ai/knowledge/reranker-space.json.tmpl) jointly own Python 3.12.11, torch 2.9.1, transformers 5.5.0, tokenizers 0.22.2 and safetensors 0.7.0. Preserve artifact/model revisions and activation benchmark boundaries; a different global Python or package set is not equivalent. |
| Jira and native platform utilities | Jira `acli` on PATH, Git/gh, lsof, xz, native mount tools and Apple Swift/SDK are prerequisites with their existing platform owners. [Jira adapter](../dot_local/bin/executable_pm-jira.tmpl) and [Host build hook](../run_onchange_before_build-herdr-host.sh.tmpl) define consumers. Updating the CLI/compiler does not grant authentication, publication, signing, app registration or process-control authority. |
| Engineering ticket upkeep | Distribution owns the default-off [Linux package and private setting](../README.md#offline-engineering-ticket-upkeep). The separately selected [ACLI installer](../run_after_install-tracker-acli.sh.tmpl) and [offline reader](../private_dot_config/dotfiles-ai/engineering_ticket_upkeep/host.py) share a versioned pin. Follow the procedure below. |

### Atlassian MCP for OpenCode

Before **1 March 2027**, move v1 users to the standard
`https://mcp.atlassian.com/v2/mcp` endpoint. Distribution maintainers should
recheck [Atlassian's upgrade guide](https://support.atlassian.com/atlassian-ai-gateway/docs/how-to-upgrade-from-atlassian-rovo-mcp-v1-to-atlassian-rovo-mcp-v2/)
and native OAuth support when updating OpenCode.

1. Keep a private copy of the previous settings. [Opt in](../README.md#atlassian-mcp-v2-for-opencode)
   and preview the OpenCode target. A plain `atlassian` remote on `/v1/mcp`
   or `/v1/mcp/authv2` upgrades; an exact v2 entry is adopted. If the name
   has custom settings or another name uses the endpoint, reconcile ownership
   before retrying. Keep credentials out of the TOML.
2. After apply, sign in to v2 yourself with `opencode mcp auth atlassian`.
   Check `opencode mcp list` in a fresh directory and the intended checkout.
   Before publishing a project removal, verify one connected v2 server and
   its nonempty tool catalog in the clean candidate. Existing worktrees
   pick up project changes on normal refresh.
3. To withdraw, set `enabled = false` first. This stops management without
   deleting anything. Remove only an entry you added and verified still
   matches the installed version. For an adopted or changed entry, review
   the saved prior setting with its owner. Preserve newer edits; v1 is not
   a working fallback. Reapply and verify in a fresh directory. OAuth logout
   is a separate user choice.

See the [registration and recovery contract](specs/dotfiles_ai_distribution/features/atlassian-mcp.md)
for scoped rollout and conflict handling.

### Managed ACLI for engineering tickets

Distribution maintainers review the [Atlassian Linux guide](https://developer.atlassian.com/cloud/acli/guides/install-linux/)
monthly and on security or deprecation notices. Reassess `1.3.42-stable`
before June 2027 given the six-month support window and planned deprecation.
Qualify a successor separately. No login or Jira execution is part of this check.

For supervised OpenCode reads on Omarchy or RHEL, verify the installed
generation with `host.py --check` first. With both switches enabled, set
`read_keys = ["TEST-7"]` (up to 16 approved issue keys) in the machine-local
`[data.dotfiles_ai.engineering_ticket_upkeep]` table. Keep real keys private.
Preview and apply the managed OpenCode JSON. The modifier grants exact
absolute commands for `--version`, `jira auth status`, `jira workitem view
--help` and each `jira workitem view TEST-7 --fields project,issuetype,summary,description,status,resolution,updated --json`.
No PATH change, sign-in, search or write grant is included. The operator
signs in separately. Verify the JSON contains a native document and a full
revision before using it for synchronization. Clear `read_keys` and reapply
the OpenCode target to revoke these grants. Reapply it on disable or upgrade.

1. Verify the stable `InRelease` signature and each architecture's `Packages.gz`
   hash against the [reviewed key and provenance](specs/dotfiles_ai_distribution/features/tracker-distribution.md#how-does-managed-acli-arrive-and-roll-back).
   Verify the indexed versioned `.deb` files before extracting `./usr/bin/acli`.
   Update the version (including the OpenCode modifier), both package and
   binary sizes and SHA-256 pins, and the test fixtures together.
   Run `tests/test_tracker_distribution.py` in the
   frozen root test environment.
2. Preview the [two Linux choices](../README.md#offline-engineering-ticket-upkeep).
   The installer requires both, Python 3.12+, HTTPS access to `acli.atlassian.com`
   for a missing generation, `/proc` and a filesystem supporting `O_TMPFILE`
   and hard links. Each apply checks the selected
   `~/.local/share/dotfiles-ai/acli/<version>-linux-<arch>/acli` without
   running it. Keep the previous generation. Verify with `host.py --check`.
3. On failure, inspect the private setting, ownership, permissions and hashes.
   Resolve conflicts individually. Reapply after fixing an outage; there is
   no replacement of conflicting bytes or automatic fallback to another pin.
   To roll back, disable both switches, apply on the current profile and
   verify `enabled: false` before changing roles or restoring reviewed source.
   Re-enable only the intended choices and check again.
4. The host owner separately reviews any removal of retained code or binaries.
   Preserve private receipts, journals and unresolved work. Consumer access
   and credential revocation remain with their owners.

### Python runtime review and qualification policy

Distribution maintainers review every declared Python runtime family in the owner
table monthly. Relevant upstream security releases or advisories trigger urgent
out-of-cycle assessment and prioritized fix qualification through the same owner.
This is a review expectation, not a scheduler or automatic installation policy.
Preserve disabled features and use bounded metadata; do not start an optional
runtime merely to complete the review.

Distinguish the root metadata floor, actual qualified targets, exact source pins,
installed interpreter and running-service identity. Review upstream support and
the owner's dependency/artifact constraints; an exact patch or upper bound stays
authoritative until that owner qualifies a coherent candidate. A root test pass
does not qualify Dagger SDK/workload, either Graphify owner, reranker, DVC, Hermes,
PR-Agent, Prefect MCP, security-toolkit or other isolated runtimes. Host
prerequisites retain native ownership.

Retain review date, evidence, affected family, disposition, owner and next review
condition in existing private maintenance/lifecycle evidence. Missing qualification
or an unresolved security fix remains visible; it is not an implicit exception.
Use this runbook's existing candidate, recovery and activation procedures.

[PY-08](specs/dotfiles_ai_distribution/features/python-runtime-qualification.md)
defines root 3.15 weekly/manual compatibility validation and the required
exact-source qualification evidence. PR/main jobs remain on 3.14; the 3.12 floor
and isolated runtime pins remain unchanged. Source configuration is not evidence
that a particular interpreter or installed runtime passed. CI adoption does not
grant installation, restart, minor-version migration or fleet authority.

### Platform and lock distinctions

- The October 2026 Node security releases are 22.23.4, 24.22.1 and 26.12.1.
  Check both installed and running runtimes: replacing a binary does not update
  existing MCP processes. Application-bundled Node and OpenCode's compiled Bun
  runtime require their own installer owners; a host Node/Bun update does not
  patch them. CI action runtimes come from the runner, independently of the
  Node version selected for test commands. Bun 1.4.4 includes separate security
  fixes; retain installer ownership if a package-manager release lags.

- Host Atuin/Starship may be Homebrew-owned while guest installers pin
  Atuin 18.17.1 and Starship 1.26.0. Their source installers exclude macOS and no
  longer apply to the RHEL target; do not diagnose newer host or RHEL clients as
  guest pin violations.
- Hermes pins its wheel and Python interpreter, but does not supply a repository
  transitive dependency lock. Record its resolved environment separately before
  any explicit upgrade; do not promise reproducibility from the wheel hash alone.
- The [RHEL installer](../install/rhel.py) separately pins chezmoi 2.75.0 on Linux
  AMD64 and verifies its SHA-256. Lima's guest literals and ordinary Codex guest
  bootstrap are independent of the current host's native installation.
- CI action tags and runner/container tags may move. The
  [RHEL userland job](../.github/workflows/rhel-remote-user.yml) uses `ubuntu-latest` and
  `registry.access.redhat.com/ubi10/ubi`; OS package managers own their package versions. Review CI changes
  as CI input changes, not evidence that the live host was updated.
- RRW-002 replaces the remote-user image for RHEL 10 userland qualification.
  Native x86_64 UBI smoke passed in RRW-002; full RHEL-host acceptance remains
  separate. Record the selected base revision,
  runtime versions and any workflow/check-name migration in implementation
  evidence; UBI installation does not establish live RHEL, SELinux, systemd,
  OS Login or rootless-Podman qualification. The RHEL target no longer manages
  Atuin; any per-user local history comes from personal dotfiles and must not
  disable host/Fedora sync. See the
  [RHEL successor contract](specs/dotfiles_ai_distribution/features/remote-user-rollout-runtime.md#approved-rhel-successor-rrw-002)
  (historical) and the
  [RHEL target specification](specs/dotfiles_ai_distribution/features/rhel-target.md).
- Explicitly select the supported validation interpreter. An unconstrained
  `uv run` may choose a newer installed Python than the tested CI matrix even
  while `python3` resolves another interpreter. Package lock identity does not
  pin the interpreter or keep a Homebrew-backed virtual environment alive after
  its base interpreter is removed.

## Graphify

`graphifyy` is the Python package; `graphify` is its CLI. The
[hook](../run_onchange_after_install-graphify.sh.tmpl) is the sole executable recipe:
review its `VERSION` and `ADDITIONS` together, rather than maintaining a second
install command here. The bootstrap selects an already-installed system Python
3.12–3.14 through uv (preferring 3.12–3.13 where prebuilt `tree-sitter` wheels exist);
it never downloads Python. Existing native runtimes retain their actual interpreter
and package version. Unselected bare Linux, headless and Intel Mac profiles do not
acquire a new installation route.

### Check without changing the environment

1. Inspect `command -v graphify` and resolve that entry point's symlink. In its
   real native uv environment, identify sibling `bin/python` and
   `uv-receipt.toml`; verify receipt ownership and the recorded `graphify` entry
   point. Read only bounded version and requirement metadata, privately.
2. Compare that environment's parent tool root with `uv tool dir` and its recorded
   entry-point directory with `uv tool dir --bin`. A changed XDG root can make
   plain `uv tool list` miss an existing CLI. Inventory the confirmed owner with
   explicit `UV_TOOL_DIR`; never interpret an empty default inventory as consent
   to install a second environment. Broken links, orphan receipts or competing
   owners stop maintenance; no `--force` or silent migration.
3. Check the actual runtime's `graphify --version`, package/interpreter identity,
   required imports and `uv pip check --python <actual-runtime-python>`. Check the
   OpenCode skill's `.graphify_version`, `SKILL.md` and complete packaged references
   separately. These checks establish neither provider authentication nor project
   graph freshness. Do not use `uv tool run`/`uvx` merely to locate an interpreter;
   they can install another environment.

### Qualify, update and verify

1. Review the exact candidate and hook recipe before any host change. Preserve
   adapter additions (`boto3`, HCL, language-pack and SQL grammars) and existing
   extras such as `anthropic[vertex]`. Follow upstream's parser ABI and grammar
   constraints; newest grammar versions are not automatically compatible.
   Direct pins and uv receipts are not a full transitive hash lock. Retain the
   complete resolved package inventory and actual Python identity privately.
2. Account for active cycles and batches selecting the old exact Graphify version.
   Their adapter snapshots do **not** snapshot the external CLI environment.
   Finish those consumers or prepare a separately qualified preserved runtime
   before switching their selected executable. Never rewrite their recorded
   version or interpret an unknown consumer inventory as safe to upgrade.
3. In disposable fixtures, with independent HOME/tool/bin/cache directories and
   no credentials or external provider access, qualify imports, Python/SQL/HCL/R
   parsing, native AST/update/query, complete skill installation and native
   OpenCode discovery. Run the managed adapter's tests against that exact runtime,
   including genuine warm/cold/partial cache counters and no-change provenance.
   Version output or mocked fixtures alone do not qualify the candidate. The
   optional `GRAPHIFY_NATIVE_TEST_EXECUTABLE` (installer suite) and
   `DBSCTR_GRAPHIFY_NATIVE_TEST_EXECUTABLE` (adapter suite) inputs select an
   already-prepared test runtime; neither is a production override or installer.
4. Preserve runtime, interpreter, receipt/extra requirements and skill preimages
   privately. Verify recovery can restore the compatible generation at its
   original identity; a copied/moved virtual environment is not automatically
   relocatable. Preview the exact native update, source/hook deployment, skill
   refresh, checks and recovery, then obtain separate approval for that host plan.
5. Only after approval, use native `uv tool install --upgrade` with the exact
   approved requirement and qualified existing Python, `--no-python-downloads`,
   and the complete reviewed `--with` requirements. Address the **confirmed**
   `UV_TOOL_DIR` and `UV_TOOL_BIN_DIR`, not a new default root. Merge the hook's
   requirements with retained required extras; omission can silently drop them.
   This is one selected tool, not `uv tool upgrade --all`, a Python upgrade or
   authorization to replace an unknown owner.
6. Preview/select only the reviewed Graphify hook through native chezmoi with the
   selected source and machine config. `apply --dry-run --verbose --source-path`
   accepts its exact source script path. Confirm the plan actually runs it: an
   unchanged `run_onchange` hook is not re-triggered by a package upgrade alone.
   The reviewed recipe/source change normally supplies that trigger; otherwise
   stop and plan an exact native rerun, not a blanket state-history reset. Never
   execute a raw template or run `graphify install` from a working repository.
7. The hook checks the actual runtime, invokes native skill installation inside
   private scratch, validates its complete packaged bundle, and publishes only
   the matching user skill. Changed prior skills are retained privately under
   OpenCode's `graphify-backups`, outside skill discovery. Repeat checks must show
   matching CLI/package/skill versions, required imports and unchanged unrelated
   project/config/plugin/hook state. Do not rebuild a real project's graph merely
   to complete a binary update.

On failure retain the observed installation, preimages and failed evidence. Stop
dependent updates; restore only a reviewed compatible runtime/skill generation,
not an assumed automatic downgrade. Keep real graphs, caches, cycle receipts and
the separate DKS 0.9.48 runtime untouched. No deletion, fleet rollout, paid request
or live activation follows from source delivery or this runbook.

## Worktrunk on macOS

Use Homebrew's native pin so ordinary `brew update && brew upgrade` skips
Worktrunk. A pin protects the installed version; it is neither a lockfile nor a
promise that an arbitrary older release can later be installed by Homebrew.

1. Inspect the selected `wt --version`, Homebrew executable owner,
   `brew list --versions worktrunk`, `brew list --pinned --versions`, and private
   workflow activation. Keep effective roots and host details private.
2. Select an exact upstream release. Review hooks, templates, destination
   variables, project selectors, config precedence and foreground removal. Verify
   official archive checksums and run disposable native compatibility tests before
   changing the live binary. Compare the current and candidate routes as a
   bounded upgrade qualification, not a recurring old-pin CI requirement.
   Follow the [retirement gate](#worktrunk-retirement-gate) before removing
   existing required checks.
3. Prepare the matching source helper, removal check, CI checksums, guidance and
   configuration. The current 0.81.0 successor preserves template creation; custom
   `switch --path` remains an explicit operator exception outside automatic agent
   allocation. Do not describe its destination as validated by pre-switch.
4. Preview the exact host generation and preserve binary/configuration preimages.
   Confirm the proposed Brew candidate still matches the qualified release using
   `brew info --json=v2 worktrunk`. If it advanced, stop and requalify; do not
   unpin and silently install whatever is latest. Include any prerequisite changes
   and rollback route in the separately approved host plan.
5. After approval, use native `brew unpin worktrunk`, the selected `brew upgrade
   worktrunk` (or reviewed first installation), and `brew pin worktrunk` only as
   needed for the exact version. Preserve preimages before Brew cleanup can remove
   a previous keg. Verify actual selected binary and pinned version afterwards.
   Stop on failure; retain/report actual state rather than claiming rollback.
6. Apply the reviewed helpers and generated policy/configuration coherently, then
   install the freshly validated activation snapshot **last**. `workflow-policy
   snapshot` only prints a proposal; it does not activate it. Old-version snapshots
   deliberately remain invalid after upgrading.
7. Check installed byte identities, `workflow-policy check`, and disposable native
   creation/navigation and hook refusal. Preserve existing branches, worktrees and
   data. A successful version command alone is not a successful deployment.

The managed bundle hook refuses missing, shadowed or unsupported Worktrunk and a
conflicting pin before invoking the bundle. It verifies the pin and uses
`brew bundle --no-upgrade`. That flag suppresses requested upgrades, but installing
a missing formula may still change required dependencies; review missing
prerequisites before applying. `HOMEBREW_NO_AUTO_UPDATE=1` alone only suppresses
formula metadata refresh, not package upgrades. Unrelated package pins are kept.

Recovery when new Worktrunk blocks repair checkout creation: explicitly approve
an isolated, official checksum-verified previously qualified binary for that
bootstrap only. Select it consistently for native Worktrunk and its unchanged
hooks; never fake version output or bypass hooks. Keep the Homebrew installation
and saved activation unchanged while preparing the repair. Later activation
requires its own compatible generation and approval.

## Worktrunk on the Linux workstation

The installer pins one exact version and refuses to replace an installed `wt`
of another version, so an upgrade is an owner-run procedure. The normative
order and verification list are in the [Worktrunk upgrade
contract](specs/dotfiles_ai_distribution/features/worktrunk-upgrade.md);
never delete the old binary, the activation or the policy document.

1. Record `wt --version` and confirm the private activation binds it. Declare
   the worktree root in the local configuration as the examples do.
2. Back up the binary, activation and policy document. Verify each backup's
   content and mode before setting aside the old binary and activation.
3. Apply in a terminal and confirm the reviewed document
   replacement. The installer checks the checksum and the exact version, the
   guards change in the same apply, and the activation stage finds no
   activation and creates one for the new version.
4. Verify: `wt --version`, the activation's version, one `wt switch --create`
   in the policy root, the pre-switch check and one `wt remove`.
5. After a failed step, restore the three verified preimages and the prior
   configuration. Check the original version, activation and allocation.

New worktrees are refused from the removal to the end of the apply; existing
ones stay reachable. A workstation whose worktree root is not
`~/.local/state/worktrees` keeps its activation to itself: an apply renders
the policy and attempts nothing there. `dotfiles-ai-omarchy-setup` creates
`~/.local/state/worktrees` and `~/.cache/dotfiles-ai/dvc` when that root is
declared and they are missing.

## Dagger CI executor on the Linux workstation

The [bootstrap contract](specs/dotfiles_ai_distribution/features/ci-executor-bootstrap.md)
is normative. `ci-executor` reports by default and changes nothing.

1. Run `ci-executor`. It reports outstanding root steps, disk headroom, the
   Podman version, pin drift (`unknown` while the CI user's private
   `last-success.json` is inaccessible from the owner account), and planned
   changes without prompting, downloading or writing files.
2. Perform the owner root steps: create the `ci-executor` account with
   subordinate ID ranges, enable lingering for it, and grow the guest disk by
   at least 40 GiB (150 GiB to at least 190 GiB) then extend the backing
   partition and CI filesystem so at least 40 GiB are free for initial
   provisioning. The installer prints guest resize commands only for a verified
   last partition on a single disk and never performs root steps.
3. Run `sudo -v && ci-executor --apply` in one terminal. The installer acts
   as `ci-executor` through `sudo -n`, verifies CLI, frozen SDK and pinned
   engine index plus `linux/arm64` manifest, reloads the user manager to
   generate the Quadlet units (never `systemctl enable`), verifies the private
   Unix socket and SDK probe, and writes `~ci-executor/.local/state/dagger-ci/last-success.json`.
   Reapply checks total CI usage against the 25 GiB budget plus 8 GiB free floor.
   An engine start prints nothing and can take about 90 seconds: Podman's
   generated unit waits for the host's `network-online.target`, which Omarchy
   leaves inactive by masking the wait-online services. The wait times out
   harmlessly and the engine starts anyway.
4. Read the result on stdout: `applied` once, then `already_current` on an
   unchanged reapply (no writes or receipt updates). A `refused` result names
   its reason in the contract's failure table and the bounded tool error
   behind a failed probe, without overwriting prior last-success evidence.
5. Stop the executor with `ci-executor --stop` (works even under disk pressure
   and permits the lingering user manager and ordinary OS services). Reapply
   restores and verifies service without reinstalling current components.
6. Health and logs: rerun `--apply`; `already_current` means the engine
   answered the SDK probe. `journalctl _UID=$(id -u ci-executor)` shows the unit
   lifecycle and the engine log. Rollback is `--stop`: it keeps installed
   files, the engine volume and `last-success.json`, so a later apply restores
   service.
7. Retirement requires explicit owner authorization and stops first:

   ```sh
   ci-executor --stop
   sudo loginctl disable-linger ci-executor
   sudo userdel --remove ci-executor
   ```

   `userdel` also removes the subordinate ID ranges; the home directory holds
   the engine image, volume, cache and last-success evidence.

## Managed DVC owner and update boundary

The distribution owns the distinct `managed-dvc` executable and its isolated
runtime, not existing bare `dvc` installations or project virtual environments.
The [source input](../private_dot_config/dotfiles-ai/runtime/dvc/requirements.in)
pins DVC 3.67.1, dvc-gs 3.1.0 and the preservation-qualified dvc-data 3.18.3.
The adjacent `requirements.txt` is the resolved transitive hash authority. Review
both together; DVC's direct pin alone is not a reproducible environment.

Regenerate only this lock using existing uv, then review the diff and run the
affected native-runtime/installer/preservation tests:

```sh
uv pip compile private_dot_config/dotfiles-ai/runtime/dvc/requirements.in \
  --python-version 3.12 --universal --generate-hashes --no-annotate --no-header \
  --default-index https://pypi.org/simple \
  --output-file private_dot_config/dotfiles-ai/runtime/dvc/requirements.txt
```

The [installer](../run_onchange_after_install-managed-dvc.sh.tmpl) uses installed
Python 3.12–3.14 and uv; it does not update them or download another interpreter.
It installs hash-checked packages into a generation selected by the lock SHA-256,
qualifies GCS import and exact versions, then marks that generation complete.
A missing uv or system interpreter stops the installer with a fixed diagnostic
before any runtime write.
Completed generations are verified on reapply. An incomplete or unsafe generation
refuses and requires explicit recovery; the installer does not remove or reuse it.
Package installation uses independent copies; this does not change DVC's
reflink-only cache policy. No old generation or shared cache is collected.

Preview and separately approve the exact lock, managed entry point, installer,
bootstrap and lifecycle-helper target set before activation. Keep their preimages
and deploy them coherently; do not install only a new caller that requires a
missing runtime. Verify `managed-dvc --check-runtime`, installed file identity,
and bounded helper execution. On failure retain work and restore only a reviewed
compatible helper/lock generation; an unavailable backend is not proof of dirty
outputs, failed authentication or missing remote data. GCS connectivity needs its
own authorized check. Guest/remote environments remain unactivated until their
own qualification; the source installer is not fleet consent.
Automatic installation is qualified for macOS and for the RHEL target (Linux
x86_64), where the user's install or `dotfiles-ai-update` deploys the lock and
installer and installs the pinned user-local uv. Other platforms, including the Linux
workstation profile, exclude the installer, and explicit unsupported execution
refuses before writes. Managed DVC consumers on those platforms require a
separately qualified runtime; an unavailable runtime retains work without
reverting to project/global PATH.

For offline native regression coverage, select an already prepared disposable
managed test home with `MANAGED_DVC_TEST_HOME`; fixtures create their own temporary
configuration and data and read only that home's qualified runtime. The default
test environment does not install DVC implicitly. This selection is test-only and
is never a production runtime override.

## Verification and recovery

Herdr source defaults now select 0.9.5/protocol 22. The macOS ARM64 isolated
named-server probe and both selected asset checksums qualify only those source
inputs—not live handoff, Linux execution, guest updates or deployment. The separate
guest literals remain 0.9.1. The RHEL target uses the stock Linux x86_64 pin
(`herdr-linux-x86_64`, SHA-256
`14d9e8bc8b4a9e0118d77c32266f76d461f09b40342eb23752960bd89f59929d`) under
`herdr.service`; the stock restore test passed graceful and server-kill restarts
on that release. Upstream 0.9.5 stops installing Codex turn hooks and
uses screen detection for Codex status; review existing integration configuration
and any `herdr integration install codex` change inside the exact approved host
plan, never run it automatically as pin maintenance. See the
[release notes](https://github.com/herdrdev/herdr/releases/tag/v0.9.5).
The operation hold, old-sender pane bound and all installer refusal guards remain.

- In the reviewed source checkout, [the existing validation command](../README.md#update-and-validate)
  is `uv run --group test pytest`. It may resolve/install test dependencies;
  run only in the approved validation environment. Passing source tests does not
  prove host activation or a release's live compatibility.
- Compare selected installed paths/versions against the approved owner/pins and
  running-service versions separately. For Herdr, existing non-mutating checks
  include `herdr --version` and `herdr status server --json`; privately compare
  pane inventory and process continuity before/after any approved handoff.
  Never treat binary replacement as proof that a running service changed.
- The [Herdr operation authority](specs/shell_auth_startup/OPERATION.md) retains
  an operator hold on restart, live capture/restore and recovery-manifest mutation.
  A large-server cold restart is a separately controlled procedure, not a fallback
  in this update sequence. Probe-only `Herdr Host.app` staging does not activate
  ownership or grant privacy permissions. Do not kill/restart a server to bypass
  handoff refusal, alter TCC, or create fallback state on a missing volume.
- Keep private preimages, backups and failure evidence. On failure stop dependent
  updates and diagnose actual binary/service/data versions. Revert only the
  reviewed configuration/binary unit when compatible; preserve paired wrapper/helper
  versions and recovery schema evidence. **Never blindly restore an old OpenCode
  database or PostgreSQL volume after newer software may have written it.** Use
  the service's separately reviewed restore/migration procedure.
- Record locally: source revision, environment, owners, before/after versions,
  checksums where pinned, approved changes, checks/failures and deferrals. Do not
  include credentials, session content or private host inventory in public Git.

## Deliberately unresolved

No new updater, release poller or universal notification service is specified here.
Adding one, qualifying newer Worktrunk/Herdr/Hermes releases, reconciling remaining
legacy/native callers, and activating any source-only platform require future
Discovery with an exact scope and host plan. Existing native OpenCode notification
policy is not a promise to notify for every dependency. Local ownership and live
qualification must be checked by the operator; this document cannot establish them.
