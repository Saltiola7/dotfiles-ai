# Generic RHEL Target (RRW-007L)

## Authority and readiness

Coordinator: the `rhel-remote-workspace` Initiative in the private remote-workspace coordinator repository,
slice `rrw-007l-generic-rhel-target`, requirements INT-086, INT-088, INT-091 to
INT-098, INT-100 and INT-102 to INT-108; INT-109 is a deferred follow-up. Owner decisions are dated 2026-12-02 and
2026-12-03. Fork A carries this work while Fork B is paused (INT-098).

The stock Herdr restore test (`rrw-018`, INT-096) ran on 2026-12-03 and gave the
outcome **stock**:

- stock Herdr 0.9.5 under a transient systemd user unit passed two graceful
  stop/start runs and two server-kill/restart runs;
- each run restored tabs, pane names and the split ratio, each OpenCode pane
  resumed its exact session once, and the shell pane returned as a shell;
- there was no duplicate client 15 seconds after ready, and ready took 1.7
  seconds;
- agents also resumed within 10 seconds with no client attached.

This specification is normative for the RHEL target. Where it conflicts with
[`remote-herdr-runtime.md`](remote-herdr-runtime.md),
[`remote-user-rollout-runtime.md`](remote-user-rollout-runtime.md) or the
remote-user rows of the context README, this file wins on the RHEL target. Those
documents remain the historical record. The macOS and Omarchy targets do not
change.

Risk is **elevated**. The slice changes executable installers, shell startup,
user services, the OpenCode provider configuration and a live runtime with about
70 agent sessions. It does not change an authentication boundary: provider
sign-in stays interactive and user-owned.

## Domain and boundaries

| Term | Meaning |
|---|---|
| RHEL target | dotfiles-ai rendered for one user on any RHEL 10 x86_64 machine, personal or client, selected by the existing `[data.dotfiles_ai.remote_user_environment] enabled = true` key (kept for compatibility) |
| Core | Installed for every user: stock Herdr and its user unit, OpenCode with the shared service, DBSCTR and its skills, Graphify and its OpenCode skill, mise and uv, managed DVC, Worktrunk |
| Optional feature | Chosen per user at setup and off by default (INT-097, INT-108) |
| Host prerequisite | A root-level package or setting the user cannot provide; the machine owner supplies it (INT-093) |
| Machine environment | Values a machine owner exports for every user, for example the company `GOOGLE_VERTEX_PROJECT` and `GOOGLE_VERTEX_LOCATION` (INT-094) |

Ownership on a RHEL machine:

| Owner | Owns |
|---|---|
| dotfiles-ai (this target) | Herdr, OpenCode and its shared service, agents, skills, DBSCTR, mise/uv, managed DVC, Worktrunk, optional features, and drop-ins under `~/.bashrc.d/` |
| Personal dotfiles (each user's own, optional) | `.bashrc`, `.bash_profile`, `.common_profile`, prompt (starship binary and config), aliases, atuin (binary, config, local history), editor, git identity and per-owner credential routing (INT-102, INT-105) |
| Machine owner (for example the employer that provides a shared workspace) | Host prerequisites, users, linger, machine environment, company sign-ins and repositories |

The target holds **no company values**. No employer project, account, repository or
host name appears in rendered output or defaults.

## Install, update and rollback (INT-092, INT-106)

The install runbook `docs/RHEL_INSTALL.md` and the `dotfiles-ai-install` skill
guide each user. Users run them themselves; no machine provisioning calls them.

**Scenario: Install on a prepared RHEL machine.**
- Given the host prerequisites are present and the user has no dotfiles-ai source yet
- When the user runs the documented install command and answers the setup interview
- Then chezmoi at the pinned version is placed in `~/.local/bin` after its SHA-256
  checks out
- And the public source is cloned to `~/.local/share/chezmoi-dotfiles-ai`, tracking `main`
- And the answers are written to `~/.config/dotfiles-ai/chezmoi.toml`, and the target is applied
- And nothing is written outside the user's home, `sudo` is never called, and no
  credential is requested or stored

**Scenario: A missing host prerequisite stops before any write.**
- Given one host prerequisite is missing
- When the user runs the install command
- Then it exits non-zero, names each missing prerequisite with the guidance to give
  a machine administrator, and writes nothing

**Scenario: A changed chezmoi download stops the install.**
- Given the downloaded chezmoi archive does not match the pinned SHA-256
- When the install runs
- Then it stops and installs nothing

**Scenario: Update follows main.**
- Given an installed target whose source checkout has no local changes
- When the user runs `dotfiles-ai-update`, which wraps `chezmoi update` with the
  dotfiles-ai configuration
- Then the source moves to the latest `main` and is applied
- And with local changes in the source checkout, the update refuses and changes nothing

**Scenario: Scoped update and preview follow the reviewed target set.**
- Given a clean source checkout whose fetched `origin main` is a full lowercase
  40-hex pin and an exact reviewed list of canonical home-relative targets
- When `dotfiles-ai-update --scoped preview --pin <40hex> --target <home-rel>...` runs
- Then it validates the pin, source cleanliness, managed target membership and
  expected file/dir kinds, refusing local edits, wrong types, symlinks,
  traversal, drift, abbreviated/unknown pins and unlisted mutations
- And preview compares only the selected managed targets, including absent paths
  and modes, using isolated `--persistent-state <scratch>/state.boltdb` and
  `--cache <scratch>/cache` so no configured state database, state database
  outside the preview or unlisted path is created or changed
- When `dotfiles-ai-update --scoped apply --pin <40hex> --target <home-rel>... --preimage <dir>`
  runs
- Then it rechecks the pin, source cleanliness, target types and drift, captures
  the exact target tree and configured state precondition in a private
  `0700`/`0600` `<preimage>/manifest.json` before writing only the selected
  targets through the managed owner (refusing unsafe state/preimages, flag
  conflicts, `--force` and `--parent-dirs`), and a second apply is empty
- When `dotfiles-ai-update --scoped rollback --pin <40hex> --target <home-rel>... --preimage <dir>`
  runs
- Then it refuses and preserves intervening target, unmanaged or configured-state
  edits; otherwise it restores the captured targets, modes and state
  precondition, and a partial apply failure retains the preimage without replay
- And plain `dotfiles-ai-update` and `dotfiles-ai-update --rollback <full-sha>`
  keep their existing follow-main/apply behavior unchanged

**Scenario: Roll back to an earlier commit.**
- Given an installed target
- When the user runs the documented rollback with an earlier full commit of `main`
- Then that commit is checked out and applied, and the next update returns to `main`

**Scenario: An existing revision-pinned install converts in place.**
- Given an install created by the retired `remote-user-bootstrap` at a pinned revision
- When the user runs the install command
- Then the existing source checkout and configuration are reused, the checkout is
  moved from its detached revision to `main`, and existing answers are kept
- And keys the target no longer reads (the Herdr runtime selection, `herdr-core`
  options) are reported as ignored and are not deleted

A second install or update with unchanged inputs changes nothing.

Retired on the RHEL target: `remote-user-bootstrap <revision>`, and
`remote-user-foundation apply`, `retry`, `rollback`, `status`, `refresh-auth` and
`supported-flags`, together with their revision pin and convergence state. The
user's own update replaces them.

## Feature selection (INT-097, INT-108)

The setup interview asks about each optional feature. Answers live only in the
user's configuration.

| Optional feature | Notes |
|---|---|
| Personal AI | Personal provider credentials (OpenAI, Codex CLI), personal default models and tools; the user signs in |
| 1Password CLI | The CLI cannot run under OS Login, because it reads `/etc/passwd` directly; setup says so when the account is not listed there |
| PM Kernel | Local PostgreSQL in rootless Podman |
| Prefect MCP | mise-managed Python 3.13 adapter |
| JFrog CLI | |
| History projection | |

- **Not offered:** the DBSCTR knowledge services (DKS), which are retired everywhere
  pending a redesign ([`dks-feature-retirement.md`](dks-feature-retirement.md)), other
  retired experimental features, and GUI applications (Cline desktop, the Herdr
  desktop app).
- **Not yet:** Hermes and the R&D worker exist only as macOS launchd jobs. The target
  keeps refusing them, with a message naming the follow-up port (INT-109), until a
  later slice ports them to systemd user units.
- **Owner's profile:** on the workspace, the owner enables every optional feature.
  Each other user chooses at setup; a colleague's selection is tailored in RRW-006.

## Host prerequisites (INT-093)

The install runbook publishes this list. Machine owners declare it; the installer
checks it and never installs it.

| Prerequisite | Needed for |
|---|---|
| `bubblewrap`, with `/usr/bin/bwrap` root-owned, no setuid or setgid, and no group or other write | DBSCTR evidence sandbox |
| `git` | Source checkout, Worktrunk, DBSCTR |
| System Python 3.12 to 3.14 (`python3`) | Installer, DBSCTR, helpers |
| `curl` and `tar` | Installer downloads |
| A systemd user manager with linger enabled for the user | Herdr and the OpenCode service survive logout and start at boot |
| Rootless Podman with subordinate IDs | Only when PM Kernel is selected |

## Shell (INT-105)

On the RHEL target, dotfiles-ai stops managing `.bashrc`, `.bash_profile`,
`.common_profile`, the starship binary and configuration, and the atuin binary,
configuration and server. It adds only drop-ins under `~/.bashrc.d/`, such as
PATH for `~/.local/bin` and mise shims, tool environment, and helper functions.

**Scenario: Previously managed shell files stay in place.**
- Given a user whose `.bashrc` and related files were rendered by an earlier release
- When the user updates to this release
- Then those files are no longer tracked and are left unchanged, never deleted,
  until the user's personal dotfiles take them over

**Scenario: A `.bashrc` that does not read the drop-ins is reported.**
- Given the user's `.bashrc` does not source `~/.bashrc.d/*` (RHEL's default
  `.bashrc` does)
- When install or update runs
- Then it reports how to enable the drop-ins and does not edit `.bashrc`

Atuin, when a user wants it, is per user with local history, and comes from that
user's personal dotfiles. It runs in no container and uses no sync server on a
shared machine.

## Herdr runtime (INT-088, INT-095, INT-096)

- **Binary:** stock Herdr installed to `~/.local/bin/herdr`. The release, asset and
  SHA-256 are pinned in `.chezmoidata.toml` and listed in `docs/UPDATES.md`; the
  pin changes only through a reviewed source change. Today's pin is 0.9.5, the
  `herdr-linux-x86_64` asset with SHA-256
  `14d9e8bc8b4a9e0118d77c32266f76d461f09b40342eb23752960bd89f59929d`.
- **Unit:** the systemd user unit `herdr.service` runs `herdr server` for the
  default session. It is enabled at install, restarts on failure, and uses
  `KillMode=mixed` with a bounded stop timeout. It needs no client to restore
  agents.
- **Configuration:** `[session] resume_agents_on_restore = true`, and agent starts
  are paced with `startup_per_agent_delay_ms`. Herdr's OpenCode integration is
  installed and kept current at install and update.
- **Attach:** users attach with `herdr` over SSH (`ssh -t <host> herdr`) or a saved
  Herdr machine. The TUI is the only runtime.
- **Retired on the RHEL target:**
  - the `remote-herdr` controller and its journal, observation and rebuild commands;
  - `remote-herdr-core`, `herdr-host` and the desktop runtime;
  - the custom Herdr build (RRW-007K) and `herdr-server-owner`;
  - `remote-agent-readiness` and the `remote-herdr-tui.service` unit.

  The controller's held state is kept until the owner verifies the cutover, then
  deleted in an owner-approved step.

**Scenario: Graceful stop and start.**
- Given a Herdr session with tabs, named panes, a resized split and OpenCode panes
  that reported their sessions
- When `herdr.service` is stopped and started
- Then tabs, pane names and split ratios return within Herdr's precision
- And each OpenCode pane resumes its exact session exactly once, and shell panes
  return as shells in their saved directories

**Scenario: Server crash.**
- Given the same session
- When the server process is killed and the unit restarts
- Then the restored state is the same as after a graceful restart, apart from
  changes made after the last save

**Scenario: Boot without a client.**
- Given linger is enabled and the machine boots
- When no client attaches
- Then agent panes resume within a bounded time anyway

**Scenario: The user's own edits are kept (INT-088).**
- Given the user added an exact OpenCode pane, closed another and resized a split
- When Herdr restarts or the machine reboots
- Then the added pane resumes its exact session, the closed pane does not return,
  and the resize is kept

**Scenario: No duplicate clients.**
- Given any restart above
- When restore completes
- Then no session has more than one client

Agent panes resume as `opencode --session <id>`. That command resolves through
the managed OpenCode wrapper, so resumed agents connect to the shared service.

## OpenCode (INT-086, INT-094, INT-107)

The [RHEL Vertex source slice](../../../initiatives/opencode-vertex-isolation/README.md#rhel-source-handoff)
revises only the provider binding below. Its critical-risk, source-only gates
are separate from the historical workspace cutover. The current remote
template writes `provider.google-vertex.options.googleAuthOptions.keyFilename`.
OpenCode 2.5.0 does not use that option to select its native Vertex credential.
A working login and a rendered path do not prove which identity a request
used. A failed agent turn alone does not establish the installed version or
cause. Reproduce the routing gap with the selected binary before changing it.

- **Shared service:** unchanged ([`remote-opencode-service.md`](remote-opencode-service.md)).
  It reads the machine environment from the user manager.
- **Provider:** for the Linux remote-user role, select the native V2
  `providers.google-vertex.settings` HTTP route with the inert marker and
  exactly one registration of the shared isolated Vertex package. Honor the
  existing [request contract](opencode-vertex-isolation.md#request-contract)
  for every model, streaming and auxiliary call. Do not maintain a second
  token exchange, inject a process-wide credential or change provider affinity.
- **Inputs:** for each nonempty machine value use `{env:GOOGLE_VERTEX_PROJECT}`
  or `{env:GOOGLE_VERTEX_LOCATION}` respectively; otherwise use that field's
  local answer (location defaults to `global`). Machine values win even when
  local values disagree. The private binding records the effective pair at
  render. Native resolution and destination must agree with that pair before
  credential use. Missing or changed referenced values, malformed settings or
  conflicting workspace overrides fail closed. Re-render after a binding change.
  No effective project means no managed route or plugin registration.
- **Credential:** use the same explicit isolated file as `vertex-reauth`,
  defaulting to the user's `.config/gcloud-vertex/application_default_credentials.json`
  relative to home when the remote answer is empty. Apply the same file,
  optional account, project and quota checks as on the workstation. Keep
  file selection out of workspace configuration. Missing or rejected input
  must never select ordinary ADC, the VM identity or another user.
- **Migration:** accept the old singular `provider.google-vertex` only
  when the entire entry matches the prior managed render for
  these inputs, including environment references and the isolated filename.
  Recognize a current generation by its complete owned settings and package
  pair. Keep the existing retirement of the managed `google-vertex-anthropic`
  ID; never infer ownership of custom entries from an ID alone. Reject
  ambiguous legacy values, mixed owners, duplicate keys, conflicting plugin
  aliases or exclusions before overwriting configuration. If an old unmarked
  render cannot be identified, require reconciliation, not guessed deletion.
  Preserve private plugin options, ordering, the optional idle-hold package,
  permissions, MCP, personal-AI selection, model defaults and session history.
  An old stored model ID may still require manual reselection.

**Scenario: Company machine values reach OpenCode.**
- Given the machine exports `GOOGLE_VERTEX_PROJECT` and `GOOGLE_VERTEX_LOCATION`
  and the user ran `vertex-reauth`
- When the user starts an agent on a `google-vertex` model
- Then the provider uses those values and the isolated credential, and the default
  application credential and the gcloud core project stay unchanged

**Scenario: A login changes while an agent stays open.**
- Given an existing server with retained Gemini and Vertex Claude sessions
  and a separate usable ordinary Google login
- When the owner replaces the isolated credential
- Then the next request in each session and in a fresh session uses the new
  credential without restart. A replacement during acquisition prevents stale
  dispatch. A failed request is never replayed by the adapter. Shell, tools
  and MCP keep their ordinary environment, including explicit overrides.

**Scenario: Update and removal.**
- Given an owned prior generation and a private configuration preimage
- When applying twice, changing settings, disabling the route and reversing
  the update in a disposable home
- Then each enabled generation resolves once, disablement withdraws only the
  owned registration, and reversal restores the paired preimages. Never
  delete credentials. Verify package-before-config ordering for activation
  and registration-before-package removal for retirement. A partial update
  must not allow ambient authentication. Keep a restored legacy route out of
  use until verified.

**Scenario: A personal machine without machine values.**
- Given neither variable is exported and the user set a local `vertex_project`
- When rendering
- Then the provider uses the local values, and without either, the provider entry
  is omitted rather than rendered empty

## Workspace cutover and live acceptance (INT-100)

On the owner's workspace, the cutover from the retained `remote-herdr` runtime to
stock Herdr is part of Deploy. Every VM or TUI action needs the owner's approval.

1. The owner pauses saved Herdr machines on every client.
2. The owner's install converts in place (see above).
3. The retained runtime stops gracefully, saving the layout. `herdr.service`
   starts on the same `session.json`.
4. Evidence records counts only: tabs and panes against before, agent panes with
   their exact session once, no duplicates, and time to ready.
5. One owner-approved VM restart proves the INT-100 acceptance moved from RRW-011:
   - a later-added exact client is restored;
   - a closed pane is absent;
   - a resize is kept;
   - there are no duplicate clients.
6. **Rollback:** until the owner verifies the result, the retained runtime and its
   state stay on disk. If restore fails, `herdr.service` is disabled and the
   retained runtime is re-enabled. After verification, the held state and retired
   binaries are removed in an owner-approved step.

A colleague installs from the runbook in RRW-006. An earlier partial install
converts in place like any other.

## Non-goals

- **Unchanged targets:** no change to the macOS or Omarchy targets.
- **No company values:** no company value, credential or host name in source.
- **No root or GUI:** no system-wide install, no `sudo`, and no GUI application.
- **No shell files:** dotfiles-ai does not manage the user's shell files, prompt
  or atuin on this target.
- **Stays with the machine owner:** the machine owner's host prerequisites, linger
  and machine environment.

## Validation strategy

| Concern | Authority |
|---|---|
| Rendering | `pytest` render tests of the RHEL target. They check that there is no target for `.bashrc`, `.bash_profile`, `.common_profile`, starship or atuin; that the drop-ins are present; and the `herdr.service` content and Herdr pin. They check that nothing retired remains: `remote-herdr`, `remote-herdr-core`, `herdr-host`, the custom build, `remote-agent-readiness` and `remote-herdr-tui.service`. They check the `google-vertex` provider with the environment mapping and no `google-vertex-anthropic`, and that optional features render, while DKS, Hermes and the R&D worker are refused with a clear message. |
| No company values | Rendered output and defaults contain no company project, account, repository or host name |
| Installer | Stub-tool tests: refusal on a missing prerequisite before any write, refusal on a checksum mismatch, idempotent second run, in-place conversion of a revision-pinned install, update refusal on a changed checkout, rollback to a full commit, scoped preview/apply/rollback CLI/pin/target/flag-conflict refusals, isolated persistent-state/cache preview with no state-database creation, private preimage/state-precondition capture, empty second apply, rollback intervening-edit refusal and partial-failure retention |
| RHEL lane | The existing RHEL CI workflow renders and installs into a RHEL 10 container without systemd; units are checked statically there |
| Live | Workspace cutover counts and the owner-verified restart (above) |

Gate applicability for the cycle:
- **Required:** the kernel gates and Review/Integrate.
- **Release `not_applicable`:** no versioned package or image is published.
- **Deploy required:** the owner's workspace install and cutover.
- **Operate required:** the restart acceptance.
- **Maintain/Retire required:** retiring the controller, custom build, held state
  and revision-pinned commands, plus the `docs/UPDATES.md` inventory.

## Visual Evidence

| Concern | Decision evidence |
|---|---|
| Boundary | required: ownership table in "Domain and boundaries" |
| Interaction | required: cutover sequence below; scoped update/preview contracts keep updates and previews bounded to the reviewed target set |
| State | required: runtime transition table below |
| Data/trust | required: Vertex value flow table below |
| Schema | not_applicable: no persistent entity changes; configuration keys are listed in prose |
| Dependency/deployment | required: user unit table below |
| Quantitative | not_applicable: the rrw-018 timings are single values reported in prose |

```mermaid
sequenceDiagram
  accTitle: Workspace cutover from remote-herdr to stock Herdr
  accDescr: The owner pauses saved machines, installs the update, the retained runtime saves and stops, herdr.service restores the same layout, evidence is counted, a VM restart is verified, and only then is held state removed.
  participant O as Owner
  participant I as dotfiles-ai install
  participant R as Retained remote-herdr runtime
  participant H as herdr.service
  O->>O: Pause saved Herdr machines
  O->>I: Run install (converts in place)
  I->>R: Graceful stop (layout saved)
  I->>H: Enable and start on the same session.json
  H-->>O: Counts: tabs, panes, exact sessions, no duplicates
  O->>H: Approved VM restart
  H-->>O: Later-added pane restored, closed pane absent, resize kept
  O->>I: Approve removal of held state and retired binaries
```

**Text Equivalent:** The owner pauses saved machines first. The install converts
the existing source in place, stops the retained runtime gracefully so it saves
the layout, then starts `herdr.service` on the same `session.json`. Evidence counts
tabs, panes, exact sessions and duplicates. An owner-approved VM restart proves
that added panes return, closed panes stay closed and resizes persist. Only after
that does the owner approve deleting the held state. Until then, rollback
re-enables the retained runtime. Scoped update preview and apply operate only on
the reviewed target set from a clean pin; preview uses an isolated state path and
creates no database outside the selection, while apply/rollback refuse drift,
wrong types or local changes and preserve intervening edits.

| Runtime state | Event | Next state |
|---|---|---|
| Retained remote-herdr runtime active | Install converts and stops it gracefully | Stock Herdr active, retained runtime kept on disk |
| Stock Herdr active | Restore counts fail | Retained runtime re-enabled (rollback) |
| Stock Herdr active | Owner verifies the restart | Verified |
| Verified | Owner approves removal | Held state and retired binaries deleted |

**Text Equivalent:** Rollback is possible only before the owner verifies the
result. Verification enables deletion, and deletion happens only with the
owner's approval.

| Value | Source | Consumer | Never |
|---|---|---|---|
| Vertex project and location | Machine environment (profile.d and environment.d), else local answers per field | Provider settings via environment references or local literals, checked against the private binding | Machine-specific values in public source or defaults |
| Vertex credential | `vertex-reauth`, in the user's isolated gcloud directory | Per-request isolated server hook for `google-vertex` | Default ADC, VM identity, gcloud core project, child environment, logs |

**Text Equivalent:** Machine values reach the provider through environment
references; local answers supply missing fields. The isolated hook checks
the effective binding and reads this user's current login on each request.
It cannot use ordinary ADC or the VM identity, alter the ordinary project,
export credentials to children or log them. The [request flow](opencode-vertex-isolation.md#visual-evidence)
specifies the server boundary and ordering. Source: OpenCode section above.
Distribution maintainers update these views when input or routing rules change.

| User unit | Runs | Starts | Depends on |
|---|---|---|---|
| `herdr.service` | `herdr server` (default session) | At boot through linger; enabled at install | Linger; the OpenCode wrapper for resumed agents |
| OpenCode shared service | The shared OpenCode server | As today | Machine environment in the user manager |
| Optional feature units | PM Kernel PostgreSQL (Podman quadlet) | When selected | Rootless Podman |

**Text Equivalent:** Herdr and OpenCode are separate user services. Resumed agents
reach the shared OpenCode service through the managed wrapper. Optional features
add their own units only when selected.

Canonical sources: this file, `.chezmoidata.toml`, the RHEL target templates and
`docs/RHEL_INSTALL.md`. Owner: the distribution maintainer. Update these tables
when units, ownership, value flow or cutover steps change.
