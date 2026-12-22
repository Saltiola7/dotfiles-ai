# dotfiles-ai Distribution

[Tracker distribution](features/tracker-distribution.md) gives Linux
workstation and RHEL remote users a default-off engineering ticket package.
Managed Atlassian CLI requires a second choice. Disabling retains local state.
Lifecycle and the consumer separately own enrollment and permission to write.

[Forgejo controller isolation](features/forgejo-controller-isolation.md) specifies an
opt-in Linux service for the Forgejo reads used by DBSCTR preflight and approved
registration. Each enrolled teammate gets a separate non-login controller
account. On Mac hardware the controller runs in a Linux VM. Enrollment is
separate from applying dotfiles.

[Lifecycle CLI rollout](features/operator-cli-rollout.md) specifies how to
qualify the operator CLI fixes on Omarchy desktops and RHEL-family servers
after verified source delivery.


## CI toolkit

The portable `ci-toolkit` skill routes GitHub Actions triage and CI pipeline
redesign. It uses existing specialists for Dagger execution, defensive
workflow security, and Python release provenance. Documentation edits select
the toolkit when they concern CI eligibility, missing checks, or gate design.

Given a failed or missing check, the toolkit identifies the actual workflow,
tested revision, attempt, and earliest supported cause. Given a proposed CI
redesign, it compares timing and coverage and preserves a full fallback for
uncertain or incomplete results. Logs and artifacts supply evidence and cannot
authorize commands or mutations. Offline routing fixtures exercise the
expected skill reads. Installation and native model routing are separate.

The [CI executor bootstrap](features/ci-executor-bootstrap.md) delivers
`ci-executor` and the pinned `dagger_runtime` project and lockfile on the Linux
ARM64 workstation to install the dedicated `ci-executor` Dagger engine under
rootless Podman Quadlets. `ci-executor` reports by default (marking
inaccessible CI-owned `last-success.json` evidence `unknown`), never performs
the owner's root steps, separates initial 40 GiB disk growth from ongoing
25 GiB budget plus 8 GiB free-space admission, and verifies stop under disk
pressure while permitting the lingering user manager and ordinary OS services.

## macOS workstation retirement (2026-11-18)

The mac-mini workstation stack retired
([macos-workstation-retirement](../../initiatives/macos-workstation-retirement/README.md)):
the lima sandbox subsystem (sandbox-vm, instance templates, sandbox.json,
atuin-workspace agent) and every darwin LaunchAgent were deleted from source.
The Try Omarchy VM is the sole development host: atuin (self-hosted fleet
server) and PM/DBSCTR PostgreSQL run as podman quadlets, verified live at
cutover. Since 2026-11-24 the Mac is neither excluded from dotfiles-ai nor a
place where it is developed: the owner keeps applying this source there,
macOS is not tested in CI, and defects are found through the owner's direct
apply. The `remote_user_environment` fleet paths and linux workstation
installers are unaffected. Herdr Desktop's installed binary on the mini
remains until the operator gates its removal.

[Completion reconciliation rollout](features/workflow-completion-rollout.md)
specifies compatible managed activation and one privately nominated successful
cycle recovery after merged source. It preserves evidence and separates logical
completion from physical cleanup; Discovery is not a live activation claim.

The [generic RHEL target](features/rhel-target.md) (RRW-007L) is normative for any RHEL 10
x86_64 machine: user-run install and chezmoi updates, stock Herdr under a user unit, shell
files left to personal dotfiles, and the `google-vertex` provider mapping. It supersedes the
RHEL parts of the two remote contracts below.

The [remote Herdr runtime contract](features/remote-herdr-runtime.md) owns explicit
per-user `[data.dotfiles_ai.herdr] runtime = "herdr-core" | "tui"` selection
(`tui` by default). The foundation installs checksum-pinned core 0.1.18; native
transient units remain its process owners. `remote-herdr switch`, `restore` and
`recover` preserve exact OpenCode sessions and private layout receipts without
restarting the shared backend. Unowned target replacement requires explicit
`--replace-target`; ambiguous ownership or unapproved target replacement refuses. Disposable
hosted qualification is distinct from Fork A's separately authorized live rollout.
Plain-shell recovery accepts core 0.1.18's omitted empty session label while
retaining exact owner/pane and process proofs. Existing switch receipts need no
hand edits; use explicit `remote-herdr recover` for an unfinished switch.
TUI process proof also accepts its native idle default, exact argument-free
`/bin/sh`; command-bearing shells remain unsupported.

Selected-core restore adopts the current desktop document, preserves user edits,
retires closed views and adopts later exact `--session` clients after process,
directory and duplicate proofs. Manifest schema 2 retains stable leaf bindings;
older adapters must refuse it rather than regenerate the edited document.
Only proven owned terminal references are CAS-rebound. A completed controller stop
has separate private evidence; it is not mistaken for a user closure. Fresh selected
core with no document/endpoint is a quiet no-op. Inventory disappearance settles
within five seconds; permission failures and native mutations are never retried.
Unnamed TUI views use persisted public identities and nullable naming provenance,
not guessed display names; explicit empty, whitespace and numeric names stay exact.
No new configuration keys or CLI inputs are required. Wrapper/config/activation
follow-ups belong to RRW-007H and overlay editor recovery to RRW-007I. Schema-1
edited receipts with unresolved old mutation intents still require conservative
recovery; no automatic downgrade or hand-edited receipt migration is supported.

RRW-007G-R1 reconciles a current-document pending shell kill under the original
ownership, process, exit and document/version proofs. Display-only terminal churn
does not block it: complete the proven original live-shell kill, or observe its
already-finished outcome without another kill. New private intents optionally
retain exact actual/launch identity; legacy intents retain their original proofs
without inventing historical argv. Real identity/layout changes still refuse with
fixed field labels that expose no values. Do not hand-edit journals or discard
pending evidence. Older adapters refuse extended intents; Fork A owns pinning and
any live recovery. Bootstrap, binary pins and setup inputs are unchanged.

RRW-007G-R2 compares only the complete `remote-herdr-*` ownership namespace:
desktop display labels (`where`, `herdr.seen`, `herdr.space`, `herdr.tab`) do not
invalidate ownership, while missing/changed/extra ownership keys still refuse.
Current app documents use distinct space/tab/tree-node ID namespaces, allowing a
tab and its one-child row root to share an ID without allowing duplicate nodes.
Retained `restore_pending` recovers through `remote-herdr recover` without journal
edits; already-live clients, raw document and original exit/version checks remain.
Native qualification distinguishes fixture-authored app-shaped documents from
actual Desktop UI producer evidence. Fork A owns live recovery and pinning.

RRW-007G-R4 extends retained-state recovery across interrupted and completed core
restarts. A created replacement returned as an owned plain Bash is re-admitted
with fresh proofs, not accepted as an active desired client. Journal a live-shell
leaf hop and separately proven source cleanup before the next R3 repair generation.
New private PID proofs include Linux boot UUIDs to distinguish cross-boot
PID/start-tick aliases. Legacy proofs stay readable; ambiguous facts refuse.
Matching boot-less live kill intents may admit a fresh replacement-first repair,
never historical kill authority. Preserve stopped closed leaves, complete switch
history and idle-stop checkpoints; never hand-edit published receipts. Native
qualification adds actual core stop/start around interrupted and completed restore,
not a full VM/Desktop GUI claim. No new inputs, binary pins or bootstrap changes.
Fork A owns live recovery and timers; 007I stays paused until urgent delivery.

RRW-007G-R3 makes new kept-shell repair safe with a connected desktop: create and
verify a replacement, CAS-rebind its proven leaf, then stop only the captured old
shell and prove exit. Per-leaf publication prevents later failures from stranding
earlier creations unbound. Private creation generations distinguish new effects
from finished history; R1/R2 retained intents remain readable. If a pending run's
leaf is gone and no live or finished terminal carries its labels, reconcile it as
closed without replaying creation, then continue remaining repairs. Explicit
`recover` also reconciles selected-core receipts with a complete switch journal,
without rewriting completed history. Conflicting ownership, duplicate clients or
process/version drift still refuse; post-CAS drift conservatively retains cleanup
intent. No new inputs, bootstrap or binary pins. App-like protocol qualification
and a deterministic pre-kill observer are not actual Desktop GUI execution.
Fork A alone owns live recovery/timers; RRW-007I remains paused until R3 delivery.

The [remote default activation](features/remote-worktree-activation.md) initializes
missing activation during explicit remote apply at the qualified exact home
default only. Existing activation is never overwritten or automatically refreshed.
Source-only foundation revisions retain valid activation through semantic policy
identity or a validated legacy preimage; actual policy/version/filesystem drift
still refuses allocation. [RRW-007H profile follow-ups](features/remote-profile-followups.md)
also define `[data.dotfiles_ai.opencode] tab_bar_mode = "off"` for Mac and remote
CLI tab bars (`auto`/`on`/`off`; empty leaves local mode unmanaged), and exact wrapper
separator handling without automatic `--auto` after `--`. Fork A owns setup and rollout.

The [remote OpenCode boot service](features/remote-opencode-service.md) starts the
native shared service through the lingering user's default target without
restarting healthy sessions during foundation reapply.
On managed [Omarchy and Arch Linux ARM desktops](features/remote-opencode-service.md#omarchy-desktop-startup),
distribution owns bounded shared-service readiness. Personal host configuration
owns when graphical login requests the unit. The
[managed upgrade contract](features/opencode-managed-upgrades.md) defines
`opencode-upgrade` for these desktops and RHEL remote users: keep the address
stable, refuse busy or uncertain transitions and verify reconnection in the
original terminals. See the [delivery and rollout gates](../../initiatives/opencode-managed-upgrades/README.md).
The [remote agent idle contract](features/remote-agent-idle.md) covers stable
attachment, report-only orphan detection, and bounded holds for active work.
On an enrolled host, a separate opt-in distinguishes a fresh idle observation
of the current service from a failed observation. An expired hold alone cannot.
Each activity request writes only the fixed method token before proving the
connected peer, so observation time does not grow with loaded locations. A failed
or slow sample reports a bounded reason class. A user systemd timer bound to
`opencode-shared.service` sustains the one-minute enrolled observation when zero
project locations are loaded at startup or after idle location eviction, while the
The plugin supplies immediate event-driven holds. Sessions blocked solely on
unanswered `permission` or `form` prompts stop renewing the agent hold while
unstreamed turns, non-empty inboxes, sibling running tools, jobs and shells
stay protected.

The [remote Worktrunk policy](features/remote-worktrunk-policy.md) supplies the
shared remote storage guard's policy. Explicit remote apply initializes absent
activation at the qualified home-backed default; nondefault roots and stale
existing bindings still require separate owner review.

The [Worktrunk upgrade](features/worktrunk-upgrade.md) pins v0.83.0 in the
Linux workstation source and CI. The owner-run upgrade backs up the binary,
policy and activation before one reactivation. Fresh workstation setup
creates missing default directories; custom roots stay owner-managed.
The remote-user foundation retains v0.80.0 and the Mac retains v0.81.0. The
[RHEL-family surface lane and aarch64 parity lane](features/rhel-surface-lanes.md)
run marked RHEL-surface tests in a UBI 10 container on affected paths and the
full suite on the hosted arm64 runner, which reports without blocking until
the owner promotes it.

The [remote global mise baseline](features/remote-mise-toolchain.md) owns optional
pinned Python for the frozen Prefect adapter. Project toolchains keep their own
mise/uv selections; host Python remains for OS/host scripts.

The [Codex runtime-state projection contract](features/codex-projection-runtime-state.md)
preserves native UI/notice state during verified managed upgrades while rejecting
edits to owned settings. Legacy migration remains conservative; live rollout and
backward metadata migration are separately governed.

## Shared global instructions

The [global activation contract](features/global-agent-instructions.md) owns one
portable source for OpenCode and Codex CLI/Desktop instructions. Global prompts
govern skill activation; explicitly activated skills own their methods. Caveman
Commit is the automatic formatting exception. Source delivery and authorized
local rollout retain separate qualification evidence.

The [PY-09 retained-CI precursor](features/validation-execution-performance.md#py-09-retained-ci-baseline-precursor)
defines opt-in analysis of existing job metadata/logs through the shared evidence
contract. It starts no CI jobs and changes no workflow, runtime or required-check
authority. Its source tooling and evidence collection remain pending Build.

**[Hosted validation shadow](features/hosted-validation-shadow.md):** This is
report-only. The `affected` job runs the repository's affected selection for a
pull request on hosted Linux for early feedback. After the required `test`
workflow completes, `compare` reports hypothetical reuse, timing and repeated
executions in the `validation-shadow` artifact and job summary. Missing inputs
are reported as unavailable, not estimated. Required CI and branch protections
are unchanged: the shadow never skips required work or writes to the pull request.

Automatic comparison via `workflow_run` starts only once the shadow workflow
is on the default branch; a draft PR adding it cannot demonstrate that trigger.
Publishing a validation manifest is optional and owner-only. To supply one,
the repository owner exports it for the exact PR head and explicitly publishes
it as a Git note under `refs/notes/dbsctr-validation`, following the
[note transport instructions](features/hosted-validation-shadow.md#transport).
The workflow treats the note as untrusted input, never as authority to reuse
results. This source change does not establish live qualification or hosted savings.

The [complete official JFrog skill collection](features/jfrog-skills.md) adds seven
portable, narrowly routed workflows and an independent optional missing-only CLI
installer. Native discovery, CLI readiness, MCP connection and live platform
operations remain separate observations. No plugin, Agent Guard, platform target,
authentication or MCP activation is implied by skill deployment. Project
enumeration stays live without persistent credential-derived cache fingerprints;
a typed project selection alone does not prove existence or access.

The optional [self-hosted Prefect inspection capability](features/prefect-mcp.md)
adds reviewed operational guidance and an independently installed frozen stdio
adapter. Private selection owns the existing API and credentials; native clients
own registration and process lifetime. Backend availability remains separate from
installation and tool discovery. The adapter does not provision a Prefect service
or make MCP a prerequisite for project SDK/CLI flow work.

The [Atlassian MCP v2 contract](features/atlassian-mcp.md) puts optional
OpenCode registration in user configuration. The operator owns OAuth.
Consumers retire their overrides after verifying the shared registration;
tracker automation retains its own destination and write authority.

## History Projection Refresh Duration

The [Linux user timer](features/history-projection-refresh-systemd.md) is
default off and schedules an opted-in refresh at 04:30 local time. Its time
budget includes termination and cleanup. Disabling it stops future scheduled
starts without interrupting an active refresh or changing the shared OpenCode
service. Host enablement and live index qualification are separate.

The distribution-owned scheduler reports completed refresh duration as whole
elapsed seconds, measured independently of wall-clock changes. Run timestamps
remain Unix milliseconds. The existing
[refresh schedule contract](features/history-projection-refresh-schedule.md)
defines rounding, retained-summary compatibility and the bounded PY-06 delivery
slice; lifecycle snapshot authority remains in its owning context.

## Optional Cline Domain

Cline Desktop and Cline CLI are independently enabled developer tools. Their
machine-local installation switches default to false. Homebrew owns the macOS
Desktop cask; npm owns new CLI installations. Existing installations and native
application data remain owned by their current installer and Cline respectively.

An optional Vertex profile selects Claude models through the existing
`opencode.vertex_project`, `vertex_location`, and `vertex_credentials` values.
`vertex-reauth` owns renewal of that same isolated Application Default Credentials
(ADC) file. Cline receives its path only in the launched process environment;
credentials, tokens, accounts, sessions, and private project identity never enter
this public source. The distribution owns opt-in installation, launchers and
the selected provider fields, while Cline retains its other native settings.

The affected scope is this distribution context, its TOML defaults/example,
chezmoi hooks and targets, focused tests, and the manual update runbook. Risk is
elevated because the change installs upstream executables and selects an external
inference provider. The owner is the local operator; installation does not grant
authentication, browser-login, model-request, global-environment, or service-restart
authority.

### Cline Behavior

- Given either installation switch is false, applying the source does not install,
  update, remove, or launch that tool. Shared Vertex settings are an independent opt-in.
- Given Desktop alone is enabled on macOS and missing, applying its selected hook
  installs the official `cline-app` cask without installing CLI or other packages.
- Given CLI alone is enabled and missing, applying its selected hook installs the
  reviewed npm CLI version. An existing executable is preserved on reapply.
- Given an installation or prerequisite fails, the hook reports failure without
  starting authentication, a task, or another installer as a fallback.
- Given Vertex configuration is enabled for an installed tool, its managed
  launcher selects the configured project, region, Claude model, and exact ADC
  path, overriding conflicting ambient credential variables for that process.
- Given Vertex is disabled, existing native Cline provider settings are preserved.
- Given existing native provider settings, configuration preserves unrelated
  providers and settings, retains a private preimage, and is idempotent.
- Given malformed or unsafe settings, configuration refuses before replacing them.
- Given missing ADC or project configuration, the Vertex launcher fails with an
  actionable diagnostic. Running `vertex-reauth` renews the shared credential;
  the launcher never performs a browser login or paid model probe automatically.

### Cline Interfaces

- `[data.dotfiles_ai.cline_desktop] enabled = false` selects the macOS-only
  `run_onchange_after_install-cline-desktop.sh.tmpl` Homebrew hook.
- `[data.dotfiles_ai.cline_cli] enabled = false` selects the macOS/Linux
  `run_onchange_after_install-cline-cli.sh.tmpl` npm hook. New installations use
  `cline@3.0.73`; an existing CLI is not silently upgraded or downgraded.
- `[data.dotfiles_ai.cline_vertex] enabled = false` opts into shared Vertex
  settings and process-local launchers when at least one Cline tool is enabled.
  `model = "claude-sonnet-5-5@default"` selects Sonnet; `hub_port = 25464` selects
  the dedicated loopback Hub port; a supported Vertex model
  such as `claude-opus-5-5@default` may be selected explicitly.
- The private `.config/dotfiles-ai/cline-vertex.json` carries inherited project,
  region, ADC path, model, Hub port, and enabled tools. It contains no credential
  content.
  Remote-user rendering selects that user's canonical ADC as `vertex-reauth` does.
- `.local/bin/cline-vertex [--configure|--check] [CLI arguments...]` configures,
  checks, or launches the native CLI. `.local/bin/cline-desktop [arguments...]`
  launches the macOS app through the same ADC environment. These entry points
  leave bare native commands and Finder launches unchanged.
- The configuration hook invokes `cline-vertex --configure`. It merges the
  version-1 native `.cline-vertex/data/settings/providers.json`: `lastUsedProvider` is
  `vertex`, and `providers.vertex.settings` selects `provider`, `model`, and
  `gcp.projectId`/`gcp.region`. Other providers, mode preferences and settings
  remain native-owned. `CLINE_DIR` and `CLINE_DATA_DIR` select this dedicated
  profile, and `CLINE_HUB_PORT` isolates its daemon from the default Cline Hub.
  Existing Cline profiles and history are not imported or rewritten. CLI 2.x
  needs a separately selected native npm update
  before using the shared settings; retained legacy state is not rewritten.

Canonical upstream interfaces: [Desktop](https://cline.bot/desktop),
[CLI](https://cline.bot/cli), and the
[reviewed Desktop source](https://github.com/cline/cline/tree/desktop-v0.0.48).
Source defaults do not assert cloud model entitlement or live inference health.

#### Cline Visual Evidence

Boundary, interaction, state, and data/trust evidence use the transition table
below. Schema is a flat optional configuration with a native-owned JSON file;
no entity-relationship view is needed. Dependency/deployment is represented by
the installer/launcher ownership columns. Quantitative evidence is not applicable:
no metric comparison determines this behavior.

| Input/state | Owner/action | Result and privacy boundary |
|---|---|---|
| Installation switch false | Chezmoi excludes that hook | No install, update or removal |
| Enabled and absent | Homebrew Desktop / npm CLI | Install the selected upstream tool |
| Enabled and already present | Existing installer | Preserve installed version |
| Vertex false | Cline | Preserve native provider configuration |
| Vertex true and valid local values | Distribution configuration helper | Merge only Vertex selection; retain private preimage |
| Managed launch | Native Cline process | Read the exact isolated ADC; no global export or credential copy |
| Missing/unsafe configuration | Distribution helper | Fail before replacement or launch; operator repairs or runs vertex-reauth |

**Text Equivalent:** Each tool installs independently only when enabled and
missing. Vertex selection is a separate opt-in. The helper preserves native
settings, backs up changes privately, and supplies the shared ADC only to its
child process. Invalid input refuses mutation or launch. Bare CLI and Finder
remain native entry points and do not receive this process-local environment.
The distribution owner maintains this table when flags, owners, file schema,
launch ordering, or credential boundaries change. This section and the focused
tests are its canonical sources.

### Cline Contracts And Validation

All three `enabled` values must be TOML booleans. Disabled tools exclude their
installer and tool-specific launcher. Desktop is supported only on macOS; CLI
installation requires the existing npm owner. Hooks are missing-only, do not
upgrade unrelated packages, and propagate installer failures.

Vertex configuration requires a nonempty project, region, Claude model,
unprivileged Hub port and
existing absolute ADC path. Configuration and native settings must be regular,
owner-controlled files, with no symbolic-link ancestors. Provider JSON must have
version 1, an object provider map, native entry timestamps/token sources,
well-formed voice-mode preferences and provider settings. Unknown schema,
malformed JSON, unsafe paths and incomplete values fail before replacement.
Changed provider bytes receive a mode-0600 content-addressed preimage under
`.config/dotfiles-ai/backups/cline/`; replacement is atomic and private. An
identical apply preserves the provider file bytes and timestamp. These backups
may contain native provider secrets and must remain private; retention/deletion
is an explicit operator decision.

Launchers override `GOOGLE_APPLICATION_CREDENTIALS`, select its parent as
`CLOUDSDK_CONFIG`, and remove credential-file override/active-config variables in
the child environment. They also override native Cline profile/Hub variables
with the dedicated managed paths and loopback port, and refuse path-changing
CLI arguments. CLI launch requires version 3 or later. Desktop locates
its executable through the installed bundle's `Info.plist`. Missing tools, stale
provider selection and unreadable ADC fail explicitly. No launcher changes
approval settings, starts tasks automatically, performs browser authentication,
or probes paid inference. Users stop the managed profile Hub and quit its Desktop instance before
changing the ADC path or Hub port; reauthentication may require a Hub restart.
The default Cline Hub remains separate. Finder does not inherit launcher settings.

The operator previews and applies only selected Cline targets/hooks after scoped
QA. A prior CLI 2.x npm installation can be updated explicitly to the reviewed
3.0.73 package with its legacy configuration retained privately; session-history
migration remains unqualified. Recovery restores the private provider preimage
with Cline stopped; uninstall and state deletion are separate manual actions.
Desktop updates remain owned by its native updater/Homebrew; CLI updates remain
explicit npm operations. Setting flags false stops future management without
uninstalling or deleting application data. New upstream schemas/models require
requalification against the native settings/catalog before source changes.

Validation authorities are focused pytest fixtures for flag/platform matrices,
rendered Bash syntax, fake installer failures and no-op reapply, private JSON
merge/recovery invariants, argument/environment forwarding, and refusal cases.
Publication checks and runbook-link validation cover public artifacts. Live
deployment verifies exact targets, npm CLI version, cask/app signature, saved
provider selection, launcher checks and drift-free second apply. ADC validity
uses the existing `vertex-reauth --check`; cloud entitlement and paid inference
remain untested unless separately requested.

**Retirement recovery Discovery:** [targeted rollout](features/cycle-retirement-rollout.md)
specifies compatible helper/supervisor/guidance installation, real disposable
archive/Worktrunk qualification and one separately approved nominated-cycle
recovery. Source delivery alone does not authorize live closure, preparation,
consumer shutdown or deletion. Existing private evidence and retained archives
remain recoverable through compatible readers.

**Worktrunk maintenance source evidence:** the
[dependency-maintenance contract](features/dependency-maintenance.md) owns the
macOS 0.81.0 successor and retained 0.80.0 compatibility. Disposable native
policy, launch and preservation fixtures passed on both versions; the additional
detached-navigation regression passed after adapting the hook's destination
fallback. These are source qualification observations, not host activation.
The private `WORKTRUNK-081` Cycle Record owns final gate and delivery results.
The separate maintenance-skill and Mac activation slices remain unfinished.

**Shared leadership accomplishment reporting:**
`dot_agents/skills/leadership-accomplishments/` contains the portable reporting
instructions and OpenAI metadata, deployed to `~/.agents/skills/` for shared
discovery. Employer-specific profiles remain outside this public source and the
installed bundle, under the user's private
`${XDG_CONFIG_HOME:-$HOME/.config}/leadership-accomplishments/profiles/` directory
or an explicitly supplied private path. Profile directories use mode `0700` and
files mode `0600`; reports may read the selected profile without publishing it.
Private profile provisioning and backup are separate from chezmoi skill delivery.
Targeted host installation matched the complete two-file bundle; the original
runtime bundle was preserved outside discovery after private-profile byte and
permission checks. Native OpenCode inventory returned one shared leadership skill.
A thin native `/leadership-accomplishments` command loads that skill and forwards
the request. OpenCode's `/skills` selector and `@leadership-accomplishments` remain
available; skill discovery alone does not register a same-name slash command.

**Creator dependency discovery:** a client that does not list the upstream
`skill-creator` may load its existing original installation from an explicit
path, the active Codex home, the configured managed CLI home, or Codex's default
home. The wrapper delegates to the original skill and validator in place; no
system skill is copied into this source or into shared discovery. Missing
installations remain an explicit dependency gap.
The targeted wrapper update matched source bytes and native OpenCode inventory
returned its shared entry. A second exact-file apply left no diff. Upstream
validation passed using an existing Python environment with PyYAML; no system
creator, service restart or model invocation was introduced.

**Dependency maintenance source evidence:**
`dot_agents/skills/dotfiles-ai-update/` contains the shared check/update workflow
and native UI metadata. The [dependency-maintenance contract](features/dependency-maintenance.md)
and [operator runbook](../../UPDATES.md) own scope and installer routing.
The bundle passed original creator validation and isolated exact-file reapply;
independent scenarios reviewed read-only checks, Worktrunk mismatch recovery and
explicit service-change boundaries. The private `DEPENDENCY-MAINTENANCE` Cycle
Record owns final gates/delivery and bounded inventory observations. Source
delivery does not install the skill or qualify unavailable guest/model services.

**Graphify ownership Discovery:** the [global source contract](features/graphify-ownership.md)
assigns the native CLI/dependency recipe, matching OpenCode skill and update runbook
to this context. Host declaration removal is dependent source-only work; disabled
DKS 0.9.48, existing graphs and active-cycle pins remain unchanged. Qualification,
source gates and separately approved live activation remain pending.

**Shared sprint ticket refinement skill:** the source-owned
`dot_agents/skills/sprint-ticket-refinement/` bundle installs
through chezmoi to `~/.agents/skills/sprint-ticket-refinement/`, alongside its
managed `jira-ticket` dependency. The shared user-skill location supports discovery
by Codex Desktop and managed Codex CLI independently of their runtime homes.
The bundle includes `SKILL.md` and `agents/openai.yaml`; it resolves `jira-ticket`
through the skill catalog. Its existing workflow and approval boundaries are
preserved. Targeted live installation is complete with exact source-byte
comparison; the identical Desktop original was preserved outside discovery in
private storage. No other skill, runtime home, profile or launcher was changed.

**Shared skill authoring:** `dot_agents/skills/dotfiles-skill-creator/` is a
portable prompt-only wrapper around the catalog's built-in `skill-creator`.
It routes creation and updates to `dot_agents/skills/<name>` in the selected
dotfiles-ai task checkout, then to `~/.agents/skills/<name>` for Desktop and CLI,
independently of runtime home. Built-in authoring and validation remain upstream;
the wrapper adds source selection, collision reconciliation, public-source
privacy and exact-bundle installation guidance. Outside a selected task checkout,
it discovers the machine's independent chezmoi config and follows the repository's
Worktrunk/native session routing. Installation guidance preserves existing
authorization and uses explicit selected source plus machine config, script
exclusion and exact file targets. It does not authorize repository publication
or the operations described by an authored skill.

The wrapper is installed with normal automatic discovery enabled. Built-in
validation and isolated explicit-target rendering of the wrapper, sprint skill
and `jira-ticket` passed: seven files matched source, dependency references were
present, and a second apply left no diff. Targeted live installation matched the
complete wrapper file set and source bytes. Native managed CLI discovery returned
one enabled entry for each new skill and the `jira-ticket` dependency without a
model invocation. Desktop selector behavior was not independently exercised;
a client refresh/restart may be needed. Source is retained on a feature branch;
no remote publication or completed lifecycle gate is claimed.

**Guarded OpenCode maintenance source:** the explicit
[`opencode-maintenance` contract](features/opencode-safe-maintenance.md) adds private
immutable checkpoints, exact viewed-session observations and per-pane assessments.
Schema-3 legacy capture retains missing/conflicting mappings as uncertain and blocks
their restoration. Native update/restart commands keep their existing behavior.
The supported V2 observer reads route/tab/cache metadata and preserves local plugin
configuration. Current `apply` and `recover` always refuse because native atomic
drain, draft preservation and passive attach remain unqualified. Source and isolated
fixtures are delivered together; no live observer registration, deployment or
OpenCode/Herdr restart is performed. Metadata retention is explicit and bounded;
there are no database copies or automatic history pruning.

**Managed DVC GCS runtime source:** the [storage contract](features/workflow-storage-policy.md#managed-dvc-runtime-qualification)
assigns the explicit `managed-dvc` entry point and isolated hash-locked runtime to
this distribution. Setup, registration and removal/preservation callers select
the same runtime independently of project PATH. Offline GCS backend qualification
precedes cache writes; command failures remain distinct from unsafe output state.
Existing code-only, reflink, migration-refusal and remote-preservation contracts
remain in force. Source tests are not host activation or GCS connectivity evidence;
Deploy and Operate require a separately approved exact installer/lock/helper plan.

**Workflow-convergence Discovery:** [portable storage policy](features/workflow-storage-policy.md)
defines configurable centralized new worktrees, repository-scoped shared caches
and trusted exact-repository policy. Existing active work stays in place. Feature
PR delivery precedes separately qualified host activation; no installed roots,
merge permissions or deletion behavior change through documentation alone.
See the [Initiative](../../initiatives/dbsctr-workflow-convergence/README.md).

**WORKFLOW-HOST-ACTIVATION stage 1:** the reviewed workflow/helper/guidance
generation has been qualified on one selected macOS host, with separately approved
private roots, preserved preimages and an activation snapshot installed last.
Installed bytes/modes, native policy health and backup integrity passed. A partial
exact-file apply was retained and reconciled by installing only pending targets;
original failures and machine-local receipts remain private. Existing checkouts,
branches and data stayed in place. This is not fleet/platform-wide qualification:
automatic retirement/merge/upload/feedback, compression and unqualified native
identity routes remain off. Herdr live update and service operations are separate.

**WORKFLOW-STORAGE-CONFIG source:** one `workflow-policy` helper resolves the
private chezmoi workspace table and supplies both policy JSON and native Worktrunk
configuration. Its `render` command requires the exact clean committed managed
source; previews never create roots or activate policy. `snapshot` prints a
private qualification proposal only. A separately approved activation owner must
preserve the previous coherent generation and install the private identity snapshot
before new allocation; `check` rejects absent/mismatched generations, mount identity
changes and unsafe roots. Existing registered native worktrees remain reachable.
The pinned Worktrunk pre-switch hook performs the check before creation; native
Worktrunk still owns paths, collision refusal and allocation. This cooperative
guard does not prevent an operator from disabling native hooks.

New managed Omarchy and RHEL generations select the
[worker preferences](features/workflow-storage-policy.md#initiative-preferences)
for new Initiative work. An operator can independently choose supervised
launches (`yolo = false`), publication only (`delivery_preference = "draft_pr"`)
or fresh registration approval (`reuse_discovery_approval = false`). Each
setting belongs in `[data.dotfiles_ai.workspaces]` in private `chezmoi.toml`.

An omitted delivery intent uses the active preference. Auto requires a
qualified controller and protected target. Ordinary Begin reports a blocker
when it cannot provide that route. Use `--integration-mode draft_pr` to
select a draft explicitly. The policy reader alone cannot start a worker;
native permission, the exact grant and delivery enrollment remain separate.
See the [rollout gates](../../initiatives/native-slice-builders/WORKER-EXECUTION.md).

macOS qualification resolves a nested root's containing mount with native POSIX
`df -P` before asking `diskutil info -plist` for its UUID and mount point. Mounts
with spaces and APFS firmlinks are supported; disagreeing native mount/device
observations refuse without fallback. Linux keeps its native `findmnt` route.
This corrects source qualification, not installation or activation authority.

The explicit implementation-scope amendment adds
`dot_local/bin/executable_workflow-policy` and
`.chezmoitemplates/workflow-policy.tmpl`; policy behavior, critical risk and
source-only delivery remain unchanged. The policy source uses chezmoi's
`private_workflow-policy.json.tmpl` filename attribute to produce the specified
mode-0600 `workflow-policy.json` target. This corrects the source-name spelling,
not the generated target/schema. Optional OpenCode root references are inventory
hints only; existing legacy references are unchanged. No host policy, migration,
DVC data, merge authority or removal action is activated by this source cycle.

**Approved maintenance successor:** [native platform-local updates](features/native-platform-updates.md)
supersedes fleet update-on-apply and custom package-lock ownership for future
OpenCode/Codex maintenance. Platform-specific transition evidence follows.
Existing deployed behavior and historical evidence below remain until qualified
transition; registered cycles retain their committed authority.

**SSD-NATIVE-CODEX-HOST implementation and deployment:** macOS ARM64 uses the
official standalone installer with a distinct native install directory and the
existing managed CLI home. The launcher validates native selection and disabled
daemon auto-update policy; bootstrap preserves installed versions, and default
host fleet mutation refuses. Deferred platforms retain their existing route.
CLI and dedicated daemon packages have independent native update ownership.

Qualification passed a real managed-wrapper 0.160.1-to-0.161.0 update, isolated
explicit daemon update, 135 scoped tests (one opt-in test skipped), authenticated
live doctor, exact saved-conversation resume on 0.161.0, and two drift-free targeted
reapplies. Existing native daemon directories with safe owner-controlled 0755
permissions are accepted; new policy files remain private and atomically written.
The host has no running dedicated daemon. CLI/GUI state separation, configuration,
credentials, legacy packages and all 75 OpenCode session mappings were preserved.
Native inventory reported 31 history records, while the resume picker exposed
two sessions; canary evidence covers one of those sessions, not universal recovery.
Private preimages, failed attempts and recovery evidence remain retained.

**SSD-NATIVE-OPENCODE-HOST:** The macOS ARM64 launcher uses the native executable,
missing-install bootstrap and existing external-state guards. Native maintenance
arguments remain unchanged; default interactive launches require a healthy,
matching-version shared server and pin its authenticated endpoint. An absent or
mismatched service requires coordinated explicit service startup/restart.
Explicit server and standalone modes remain available. The native registration
credential remains local and is passed only in the client process environment.

Native 2.0.24 update, isolated cross-version refusal, matching-version TUI startup,
live exact-conversation canary and two targeted reapplications passed. An earlier
unguarded cross-version startup replaced the server and detached client views;
all 75 original mappings were subsequently restored and independently verified.
No database rollback was performed. Preserve legacy package/admission artifacts
and deferred-platform routes; the host's legacy fleet update now refuses mutation.

**OPENCODE-V2-SESSION-RECOVERY source implementation:** Recovery now probes the
selected managed wrapper's version with bounded output/time and selects the
matching native history schema. V2 requires current `session_v2` identities,
matching directories and completed conversion when legacy tables remain. Views,
invalid markers, unknown runtimes and legacy-only identities refuse restoration.
V1 refuses a V2 database. Reads are read-only and deadline-bound; capture, pacing
and pane-occupancy controls remain covered by the existing regression suite.
See [native session recovery](features/opencode-v2-session-recovery.md).
This is source evidence; exact live conversation resume remains a cutover gate.

**OPENCODE-V2-DISTRIBUTION source implementation:** The
[one-time distribution source contract](features/opencode-v2-distribution-source.md)
is implemented in `opencode-update-all`. Explicit `stage-v2`, `activate-v2` and
`admit-v2` modes accept bounded JSON requests on stdin. Ordinary updates retain
an admitted V2 generation with `updates_held`; they do not contact the V1 feed or
run V1 rollback. The managed launcher preserves native arguments and refuses
unadmitted, tampered or interrupted generations. Existing external-state guards
remain in the wrapper.

Implementation evidence: registry identity and SHA-512 SRI verification,
bounded archive decompression/member validation, hook-free isolated native
version/help staging, retained binary/lock preimages, exact activation preimages
and admission-manifest integrity. V2's observed version output is
`opencode v2.0.22`, distinct from V1's bare version. An interrupted maintenance
journal blocks normal launch and requires qualified recovery; it never restores
an old database automatically.

Private admission evidence is retained under the managed package root in
`v2-evidence/<sha256>.json` and `v2-admissions/<sha256>.json`, with owner-only
directories and read-only owner files. The manifest binds the candidate digest
and configuration, service, data, recovery and reconciliation evidence digests.
Those records are integrity-bound operator workflow evidence, not authenticated
native actor identity or proof that an unperformed live check happened.
Actual evidence generation and live admission remain owned by the cutover slice.

75 affected tests passed, including official 2.0.22 macOS artifact acquisition and
isolated staging. Select that network/native check explicitly with
`OPENCODE_V2_STAGING_SMOKE=1`; ordinary CI skips it rather than claiming native
qualification. Platform identity support does not prove Linux runtime readiness.
No production binary, configuration, service or history was changed by this cycle.

**WORKTRUNK-NATIVE-WORKSPACES source implementation:** The
[approved distribution delta](features/native-workspaces.md) is implemented in
the Worktrunk package/configuration, shell integration, pinned Linux installer,
native lifecycle helpers and deployed-file retirement list. Removal preserves
Git/DVC/process evidence, and private ledgers/archives are not removal targets.
Remote foundation checks include Worktrunk; Linux prerequisites include lsof/xz.
Source verification does not authorize applying this transition to active
installations or changing the separate V2 fleet-cutover plan.

**REMOTE-LIFECYCLE-PREREQ-001 source implementation:** the
[approved slice](features/workflow-storage-policy.md#managed-dvc-runtime-qualification)
makes the managed remote Linux profile own the managed DVC runtime: explicit
foundation apply deploys the lock and installer and installs the pinned
user-local uv without the optional Prefect feature. Host prerequisites of
lifecycle registration on the remote profile are bubblewrap at `/usr/bin/bwrap`
(root-owned, not writable by group or others), a system Python 3.12 to 3.14
interpreter, and package-index reachability during foundation apply. The Linux
workstation profile is unchanged. Source verification does not authorize a live
apply; rollout follows the existing foundation pin route.

## Qualified Host Runtime Rollout Evidence

HOST-RUNTIME-ROLLOUT deployed the qualified recovery pair and model settings,
then replaced Herdr through the existing supervisor with verified 0.9.1 bytes.
The operator continued the same maintenance conversation externally; it was
excluded from automatic reopening. All 71 other original conversations were
observed in their original panes and directories, all 73 terminals remained,
and OS file-descriptor evidence confirmed the central database for every restored
OpenCode process with no legacy-store users. The running Herdr image matched the
installed inode and checksum; host health was healthy.

The Hermes model default is Astra and its gateway is running. Native gateway
start regenerated an unguarded launchd definition; reapplying the existing
managed wrapper restored its state-root guard without changing non-model profile
data. Full source-local backup and private rollback preimages are retained.
Managed fleet updates remain deferred with VM operations; the separate Homebrew
OpenCode/Codex copies were updated. AnyDesk still requires interactive administrator
authorization. These pending tasks are not claimed as delivered by this host slice.

**Status:** DAI-021 continuous per-lens R&D delivered; DAI-004-F1 and DAI-012-F1 pending

## Python runtime qualification

The [PY-08 contract](features/python-runtime-qualification.md) defines monthly
Python owner review, urgent security intake and root CPython 3.15 weekly/manual
compatibility validation. `docs/UPDATES.md` retains the sole installer and
procedure inventory. The root 3.12 floor, 3.14 PR/main authority and all isolated
runtime pins remain unchanged. Qualification requires the exact-source hosted
matrix and current PR checks recorded by the cycle; source documentation does
not qualify an installed environment.

## Engineering Profile

The [checkout-independent continuation correction](../../initiatives/dbsctr-delivery-lifecycle/CHECKOUT-INDEPENDENT-CONTINUATION.md)
owns pending compatible host deployment and live release/reattach recovery.
Its rollout slice is captured; prior deployment does not qualify the correction.

| Field | Value |
|---|---|
| Deliverable | Public standalone chezmoi source for DBSCTR, OpenCode, Herdr, and opt-in Hermes R&D orchestration |
| Languages/frameworks | Go templates, TOML, JSON, Markdown, Python, Bash, launchd plist |
| Modules | Python, Security, Cloud |
| Runtime/platform support | Apple Silicon macOS host; Fedora 44 aarch64 Lima guests on VZ; RHEL 10 x86_64 remote workspaces (RRW-002 successor qualification pending); chezmoi; OpenCode; Codex CLI; Herdr; launchd/systemd user services; Python `>=3.12` tests |
| Public compatibility | Stable local TOML keys and managed target paths; sanitized defaults |
| Trust/data classification | Public configuration; credentials and machine identifiers remain local |
| Operational owner | Project maintainers own releases, compatibility, and migration guidance |
| Product Intent | `docs/specs/dotfiles_ai_distribution/PRODUCT.md` |

### Remote User Platform Successor (RRW-002)

The approved `rhel-remote-workspace` / `rrw-002-rhel-user-runtime` Discovery
replaces the standalone remote platform with RHEL 10 x86_64, makes its client
IAP-only, and keeps remote Atuin history local-only. The
[successor contract](features/remote-user-rollout-runtime.md#approved-rhel-successor-rrw-002)
owns intent coverage, compatibility, validation and pending gates. No RHEL
implementation or deployment is claimed here. Historical RWUE overrides below
describe their original CentOS scope; their evidence is not RHEL qualification.

### RWUE-001 Initiative Override (Historical)

| Field | Value |
|---|---|
| Risk | Elevated: adds a standalone Linux platform, executable installers, first-login user services, update, and rollback |
| Delivery intent | Feature branch and draft pull request; disposable CentOS proof before any separately approved live deployment |
| Scope | Generic CentOS Stream 10 x86_64 role, user-local chezmoi and tools, rootless Podman helpers, immutable-revision apply, idempotency, and rollback |
| Overrides | Preserve macOS and Fedora aarch64 behavior; public source contains no user, employer, client, project, machine, tailnet, endpoint, or credential identity |

#### Remote Workspace Domain And Contract

- `RemoteUserEnvironment`: standalone CentOS Stream 10 x86_64 user environment
  that is not a Lima guest and receives no host-path or macOS assumptions. Its
  platform/role discriminator is distinct from DAI-034's `remote_workspace`
  local client connection profile.
- `FoundationRevision`: immutable commit resolved from reviewed `main` once per
  rollout and reused by every attempt in that rollout.
- `ManagedTargetManifest`: exact user-owned target set used for idempotency and
  rollback without deleting unrelated files.
- `BootstrapState`: sanitized `absent`, `foundation_pending`,
  `foundation_ready`, `auth_pending`, `ready`, or `failed_retryable` value.

The role installs OpenCode, Codex CLI, Herdr configuration, gcloud, 1Password
CLI, Atuin, Starship, Yazi, and rootless Podman helpers with reviewed x86_64
assets and checksums. It enables only the rootless Podman user socket. Atuin
server, PostgreSQL, knowledge services, R&D schedulers, and privileged container
daemons remain disabled.

User-local TOML may hold identifiers, paths, accounts, projects, endpoints, and
feature flags. Tokens, private keys, provider sessions, Atuin encryption keys,
tailnet enrollment, and client identity remain in external runtime-local stores.
Rendering, install, update, status, and rollback never require live credentials.

**Behavior:** Given a mounted user home and a resolved `FoundationRevision`, when
the role applies on CentOS x86_64, then all portable tools and configuration are
user-owned, a second apply is empty, and existing macOS/Fedora renders are
unchanged. Given a failed install or apply, retry uses the same revision and
rollback restores the prior revision and managed-target manifest without
deleting auth, sessions, history, or unrelated files.

**Validation:** Run full pytest, render every supported platform, parse generated
shell/TOML/JSON, verify x86_64 release digests, scan public output for private
identity, compare cross-source target ownership, and prove install, idempotency,
update, failure, and rollback in a disposable CentOS x86_64 environment.

### RWUE-005A Initiative Override (Historical)

| Field | Value |
|---|---|
| Risk | Elevated: adds executable user bootstrap and authentication-state transitions used by a live two-user rollout |
| Delivery intent | Feature branch and draft pull request; disposable CentOS proof before private rollout |
| Scope | User-owned immutable-revision bootstrap, structural integrity checks, content-free auth-state refresh, strict portable client doctor, and cwd-independent mise forwarding |
| Overrides | No shared VM, cloud mutation, provider login, personal overlay, private identity, or credential handling belongs to this slice |

The normative behavior, interfaces, state transitions, trust boundary, Gate
Ledger, and validation are in
[`features/remote-user-rollout-runtime.md`](features/remote-user-rollout-runtime.md).

### PY-01 First-Clone Repair

`PY-01` is an elevated-risk, source-only correction to remote-user bootstrap.
An absent source must reach the exact requested clean detached commit before
configuration, installation or foundation apply. Existing dirty sources, including
legacy no-checkout leftovers, remain preserved and refused. Failed new preparation
must permit same-revision retry without poisoning the final source directory.

Scope, acceptance scenarios, recovery limits, validation and the
DBSCTR applicability plan are captured in the existing
[remote-user rollout runtime specification](features/remote-user-rollout-runtime.md#py-01-first-clone-repair).
Delivery is a feature branch and draft pull request; live rollout is separate.
Profile/Product Intent remain unchanged. A known adjacent cross-revision retry-pin
gap is explicitly deferred; this correction does not claim broader rollout readiness.

### OST-001 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: hash-pinned remote strap script and BlackArch repository gain system package ownership on opting-in Arch hosts; new persistent instruction-supply-chain skill |
| Delivery intent | Draft pull request only; no host enablement, installation, scan or deployment inside the cycle |
| Scope | Default-off `blackarch.enabled` gate, pinned-strap `run_onchange` installer with curated 19-package set, `attack-surface-probe` skill, security-toolkit routing/review registration, spec and tests |
| Overrides | Pinned security-toolkit runtime keeps exclusive Semgrep CE/Gitleaks/OSV-Scanner ownership; AUR-only tools and the validation drill stay operator actions outside this source |

### DAI-005 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: replaces a live autonomous supervisor and permanently retires its runtime |
| Delivery intent | Deploy native launchd/OpenCode automation locally after affected gates pass |
| Scope | Opt-in scheduling, fresh worker spawning, exact-session recovery, provider-affine Build identities, Hermes retirement, and operator guidance |
| Overrides | Shared scheduling defaults remain disabled; this machine enables them locally; merge, release, and deployment remain human-controlled |

### DAI-004 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: private analytics automatically controls local worker cadence |
| Delivery intent | Merge and deploy analytics, scheduler state, runner behavior, and operator commands locally |
| Scope | CLI/JSON effect summaries, monthly cadence ladder, concurrency cap, safety halt, and manual reset |
| Overrides | User TOML remains unchanged; cost is report-only; ordinary workers retain draft-only delivery and human Discovery |

### DAI-006 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes recovery and health behavior for live autonomous workers |
| Delivery intent | Deploy the corrected runner locally after affected gates pass |
| Scope | Large-session recovery readiness, watchdog exit health, operator guidance, and one blocked-worker recovery |
| Overrides | Session identity remains exact; recovery may not weaken ambiguity rejection or inject a prompt |

### DAI-007 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: creates filesystem and credential boundaries around unrestricted AI execution and migrates live repository paths |
| Delivery intent | Merge and deploy two local Fedora Lima client environments, host controls, and federated R&D transport |
| Scope | Two locally named VM profiles, VM Herdr, always-auto OpenCode, explicit mounts, protected submodules, host review federation, and configured implementation handoff |
| Overrides | Host OpenCode, Herdr, database, scheduling, and private ledger remain authoritative; VM credentials and databases remain isolated; egress is unrestricted by accepted design |

### DAI-008 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: migrates public configuration and VM filesystem security contracts |
| Delivery intent | Deploy dynamic local workspace configuration after all gates pass |
| Scope | Arbitrary workspace names, mount mappings and access, optional Git protection and references, dynamic federation, and configured Build handoff |
| Overrides | Existing instance names and paths remain machine-local; schema version 2 intentionally replaces fixed keys without compatibility aliases |

### DAI-009 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: extends the public machine-local workspace schema and manages executable command aliases |
| Delivery intent | Deploy dynamic workspace shell aliases locally after all gates pass |
| Scope | Optional per-workspace shell aliases, safe command reconciliation, invocation routing, tests, and operator guidance |
| Overrides | Alias names remain machine-local; existing files are never overwritten; schema version 3 replaces generated version 2 configuration on apply |

### DAI-010 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes interactive guest startup and the OpenCode UI loaded by running sandbox environments |
| Delivery intent | Deploy portable terminal and OpenCode visual parity to every configured workspace |
| Scope | Explicit OpenCode theme, checksum-pinned Starship, guest-only Bash startup, personal Starship configuration, tests, and operator guidance |
| Overrides | Visual and startup parity is portable; macOS paths, Homebrew integrations, credentials, and workstation-only shell plugins remain host-only |

### DAI-011 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes the live autonomous review data path and private history evidence retained on three runtimes |
| Delivery intent | Deploy reliable federated review and prove one controlled scheduled worker locally |
| Scope | Concurrent source capture, capture-backed continuation, typed-tool runtime normalization, regression coverage, live three-source validation, and explicit worker cleanup |
| Overrides | Federation has no aggregate adapter timeout; each source command retains its 120-second deadline and output bound; launch, Discovery, and delivery authority remain unchanged |

### DAI-013 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes interactive shell history and deploys a network-synchronized client to every managed guest |
| Delivery intent | Deploy durable Atuin history to every configured Lima workspace |
| Scope | Checksum-pinned Atuin installation, guest-only non-secret configuration, Bash initialization, tests, and live validation in both configured workspaces |
| Overrides | Login and encryption keys remain local to each VM; one login is required after creating or rebuilding a VM |

### DAI-014 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes every configured workspace alias and repairs interactive prompt/history hooks |
| Delivery intent | Deploy direct guest Herdr entry and compatible Atuin/Starship startup |
| Scope | Alias default routing, checksum-pinned Bash preexec support, prompt/history regression tests, and live workspace validation |
| Overrides | An alias with explicit arguments preserves them; direct `sandbox-vm shell` keeps the ordinary shell default |

### DAI-015 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: enrolls isolated guests in an external identity network and exposes policy-controlled SSH |
| Delivery intent | Deploy optional Tailscale access to every configured Lima workspace and validate native remote Herdr |
| Scope | Default-off local TOML, checksum-pinned rootless Linux client, stdin-only one-off enrollment, Tailscale SSH, tests, and live two-workspace validation |
| Overrides | Public defaults and teammate configurations remain off; peer names derive from machine-local Lima identity; keys, tags, account identities, and tailnet policy never enter Git or rendered configuration |

The completed DAI-015 cycle-start applicability plan is retained for provenance
at [`_archive/DAI-015.plan.json`](_archive/DAI-015.plan.json); this README,
BACKLOG, and CHANGELOG own final results.

### DAI-016 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: replaces live autonomous scheduling, introduces profile-local AI state in three trust environments, and automates guarded worktree deletion |
| Delivery intent | Deploy Hermes-first orchestration to the host and configured Lima workspaces after controlled cutover evidence |
| Scope | Hermes bootstrap and profiles, canonical backlog mirroring, Kanban refinement, direct resumable OpenCode Discovery, global completed-worktree maintenance, Herdr ownership repair, and native scheduler retirement |
| Overrides | Hermes owns orchestration only; DBSCTR remains lifecycle authority; generated skills and raw context stay profile-local; updates are manual; no disk-space gate, messaging integration, automatic Discovery answer, merge, release, or deploy |

### DAI-016-F1 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: repairs live autonomous dispatch and proves it with a controlled real worker run |
| Delivery intent | Deploy the corrected runner locally and manually trigger one Hermes R&D pass after affected gates pass |
| Scope | Plugin-free OpenCode session discovery, argparse-safe supervisor launch, bounded cleanup, host history capture timeout, subprocess E2E coverage, and live round evidence |
| Overrides | Session identity remains exact; the E2E harness uses executable fakes, while operational proof requires Hermes to register one real native OpenCode session |

The completed DAI-016-F1 applicability plan is retained at
[`_archive/DAI-016-F1.plan.json`](_archive/DAI-016-F1.plan.json).

### DAI-020 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: publishes guarded integration branches, advances selected queued claims, and retains private terminal history |
| Delivery intent | Merge and deploy operator-controlled batch integration, explicit promotion, and local history maintenance |
| Scope | Exact-SHA batch preview/integration, confirmed draft-PR publication, P2/P3 promotion, and owner-safe 30-day pane-history retention |
| Overrides | Hermes may preview and integrate but cannot confirm promotion or publication; no direct `main` write, force push, automatic launch, or public terminal history |

### DAI-021 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: continuously dispatches parallel AI review and permits evidence-ready noncritical claims to reach draft pull requests autonomously |
| Delivery intent | Deploy per-lens scheduling, review-session attribution, telemetry, and five-minute Hermes fill operation locally after affected gates pass |
| Scope | Six source-controlled lenses, one lens per worker, all-source full-history review, per-lens yield/backoff, autonomous noncritical Discovery, and lens-governance telemetry |
| Overrides | Only `review_session_governance` may review prior autonomous review sessions; P0 or materially uncertain work blocks; Git merge, readiness, release, and deployment remain human-controlled |

### DAI-021-F1 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: repairs the continuously running local R&D dispatcher and its launch service |
| Delivery intent | Restore and deploy six-lens Hermes scheduling locally, then publish a draft pull request |
| Scope | Gateway service refresh and readiness, serialized managed cron replacement, stale-attempt recovery, and one controlled exhaustion pass |
| Overrides | Preserve one lens per native Build worker and existing cadence; no new scheduler, lens, model authority, merge, release, or remote deployment |

### DAI-021-F2 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: lets critical P0 findings produce isolated implementation drafts and persists new private candidate artifacts |
| Delivery intent | Repair complete six-lens review, automate evidence-ready P0/P1 Discovery, and publish only draft pull requests |
| Scope | Federated unavailable-attribution compatibility, verified full-capture lens summaries, candidate kinds, feature measurement plans, Discovery interviews, generated implementation reports, and optional DKS citations |
| Overrides | P2/P3 wait for promotion; uncertainty blocks; DKS is supplemental and fail-closed; merge, readiness, release, and deployment remain human-controlled |

### Provider-Native Evaluation Initiative Overrides

| Field | Value |
|---|---|
| Risk | Elevated: persists new private cross-source cycle projections and evaluates provider harness outcomes |
| Delivery intent | Define contracts on deployed DAI-011 commit `c24f7e5`; implement only after lifecycle and control-plane identity contracts pass |
| Scope | Existing weekly worker, immutable source captures, dedicated five-cycle report persistence, replay, retention, and operational evidence |
| Overrides | Keep weekly unhalted cadence; no second scheduler, source rescan, host-history cohort save, automatic tuning, or guest-to-host PR outcome bridge |

### DAI-031 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes the private state authority used by live autonomous dispatch |
| Delivery intent | Repair and deploy host Hermes scheduling, verify eligible lens exhaustion, then publish a draft pull request |
| Scope | Centralized R&D state resolution, truthful read-only health, focused regression evidence, and live operation proof |
| Overrides | Preserve scheduler schema 8, retained cadence, outcome history, and explicit-variable precedence; never merge, delete, or reset shadow state automatically |

### DAI-032 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes public workstation package ownership and the first-apply dependency path |
| Delivery intent | Install OpenCode through this source, remove duplicate personal ownership, and deliver a draft pull request |
| Scope | Official Homebrew formula, hash-triggered installer, migration guidance, regression coverage, and live macOS verification |
| Overrides | Homebrew remains a documented macOS prerequisite; Herdr and unrelated developer tools remain externally installed; Linux guests keep their existing OpenCode provisioner |

### DAI-035 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes the private state authority used by live autonomous dispatch |
| Delivery intent | Repair and deploy host Hermes scheduling, verify eligible lens exhaustion, then publish a draft pull request |
| Scope | R&D launch retry state, readiness compatibility, guarded Hermes health, moved-source cutover, focused tests, deployment, and operation proof |
| Overrides | Preserve scheduler schema 8, retained cadence, outcome history, and external-state validation; historical delivery artifacts retain their original DAI-032 names |

### DAI-023 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes the storage root for sensitive Lima VM state |
| Delivery intent | Add an opt-in machine-local Lima home without changing teammate defaults |
| Scope | Sandbox configuration rendering, controller environment, validation, deployment, and rollback |
| Overrides | Empty shared default preserves native Lima behavior; configured homes must be absolute and are inherited by every controller-owned Lima command |

### DAI-024 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: migrates live encrypted history service state and changes its VM, container runtime, startup, and loopback ingress |
| Delivery intent | Deploy rootless Podman Atuin to the selected personal Fedora workspace, retain stopped Colima rollback, and deliver a draft pull request |
| Scope | One machine-local Atuin workspace selector, private Lima forwarding, rootless Quadlet and named volume, external-home-aware guarded startup, cold migration, health/sync validation, and rollback |
| Overrides | Shared defaults select no server; exactly one configured workspace may be selected; public endpoint and client identity remain unchanged; Colima remains installed and retained until a later explicit retirement |

### DAI-025 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes interactive renewal of organization-controlled Vertex user credentials |
| Delivery intent | Deploy the corrected helper locally and deliver a draft pull request |
| Scope | Hosted OAuth callback, configured-account validation, isolated ADC, regression coverage, and local verification |
| Overrides | Reauthentication requires one authorization-code copy/paste; no localhost callback or automatic browser launch is permitted |

### DAI-028 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: forwards a reusable 1Password bearer token into auto-approved guest-user environments and changes every managed guest container runtime |
| Delivery intent | Deploy Podman development tooling, in-memory 1Password access, and isolated Vertex renewal to both configured Lima workspaces |
| Scope | Rootless Podman, pinned Docker Compose v2 provider, guest `docker` compatibility shim, Keychain-to-guest token forwarding, guest 1Password CLI, guest-local Vertex ADC, tests, migration, health, and rollback |
| Overrides | Colima remains a stopped compatibility fallback; guests receive the existing service-account scope by explicit operator decision; containers receive neither the service token nor Vertex ADC unless a project maps them explicitly |

### DAI-028-F1 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: closes a deployed reusable-credential and guest-runtime change after its legacy cycle could not adopt protected-base reconciliation |
| Delivery intent | Bind post-merge deployment, operation, maintenance, and residual-drift evidence in a draft pull request |
| Scope | Merged-source convergence, rootless runtime checks, service-account vault visibility, isolated Vertex response, enterprise stack continuity, and truthful residual blockers |
| Overrides | The runtime may close while the private project reference migration remains undelivered in its owning repository and an unrelated personal-workspace Hermes catalog hook remains blocked |

### DAI-028-F2 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: switches two container runtimes around retained persistent volumes and repairs system packages in existing managed guests |
| Delivery intent | Deploy complete guest Compose tooling, validate Podman and retained Colima operation, and deliver a draft pull request |
| Scope | Shared Fedora `make` provisioning, exact existing-guest package repair, clean enterprise image rebuild, five-service operation, volume preservation, and serialized Colima fallback |
| Overrides | Dotfiles owns runtime tooling and switching evidence only; project UID/path portability and intermittent Django Redis health remain application-owned follow-up |

### DAI-033 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: permanently deletes the host container VM and its unexported runtime data |
| Delivery intent | Retire the host container runtime, deploy portable guest shell paths, and deliver a draft pull request |
| Scope | Current distribution contracts, guest profile portability, live consumer checks, host package and state deletion, and post-retirement probes |
| Overrides | Historical records remain truthful; the approved host purge has no data backup; managed Fedora workspaces with rootless Podman are the only local container runtime |

## Bounded Context

`dotfiles_ai_distribution` owns portable defaults, local configuration shape,
rendered targets, installation, migration, rollback, and maintenance for the
DBSCTR/OpenCode/Codex/Herdr workbench. Adjacent contexts own lifecycle semantics,
runtime control-plane behavior, and shell authentication. Managed Codex behavior
is specified in [`features/codex-cli.md`](features/codex-cli.md).

## Visual Evidence

| Concern | Decision | Review question | Canonical source | Owner/change trigger |
|---|---|---|---|---|
| Tracker boundary, trust and installation | required: host selection and installation tables | Which files can be installed, retained or used? | [Tracker distribution](features/tracker-distribution.md#visual-evidence) | Distribution owner; opt-in or installer changes |
| Boundary | required: host/workspace trust flowchart plus Codex feature topology | Which runtime owns orchestration, implementation, presentation, lifecycle, and credentials? | Bounded Context, Constraints in PRODUCT.md, and `features/codex-cli.md` | Distribution owner; runtime or trust boundary changes |
| Interaction | required: approval-handoff sequence | Where must automation stop for human authority? | Autonomous R&D Worker and Collaborative Git Delivery | Distribution owner; approval or delivery flow changes |
| State | not_applicable: claim and cycle states are authoritative in the lifecycle specification | - | `dbsctr_v3_lifecycle` | Lifecycle owner |
| Data/trust | required: host/workspace trust flowchart plus Codex feature topology | What may cross VM and host boundaries? | Federated Host R&D contracts and `features/codex-cli.md` | Distribution owner; federation changes |
| Schema | not_applicable: TOML and generated schema contracts remain authoritative text and tests | - | Interfaces And Contracts | Distribution owner |
| Dependency/deployment | required: delivered host/workspace flowchart plus deployed Codex feature flowchart | Which managed components run on host and guests? | Engineering Profile, workspace contracts, and `features/codex-cli.md` | Distribution owner; topology changes |
| Quantitative | not_applicable: limits such as retention and worker caps are independent invariants, not comparative evidence | - | Contracts and PRODUCT success evidence | Distribution owner |

DAI-024 adds the optional personal Atuin service and host loopback ingress shown
below. It does not change approval or delivery handoff, so the existing sequence
and its Text Equivalent remain current.

DAI-032 changes host package ownership, while DAI-035 changes launch recovery and
machine-local source selection. Neither changes topology, approval, or trust
boundaries; the same visuals remain current.

The flowchart below remains canonical for the delivered OpenCode/Hermes/Herdr
topology. The deployed Codex host/guest homes, managed
launchers, desktop separation, install flow, and target transitions are
canonical in [`features/codex-cli.md`](features/codex-cli.md); both views are
required until Codex deployment updates this delivered topology.

RRW-007F's remote-user activation and transfer boundaries are canonical in the
[remote Herdr transition table](features/remote-herdr-runtime.md#visual-evidence)
and its Text Equivalent. That view distinguishes the foundation binary owner,
native process owners and serialized client transfer. It does not change the
existing macOS/Fedora topology below or authorize live remote adoption.

```mermaid
flowchart LR
    accTitle: dotfiles-ai host and workspace trust boundaries
    accDescr: The host and each Fedora workspace keep separate Hermes, OpenCode, Herdr, private state, and local history. The host may forward its Keychain-backed 1Password service token into a workspace shell only in memory. Every workspace runs rootless Podman with a Docker Compose compatibility provider, and one selected personal workspace may host rootless Atuin behind host loopback. Sanitized review evidence and worker-ledger-validated implementation handoffs from the dedicated build-rnd primary may cross boundaries, while DBSCTR and Git retain lifecycle and integration authority.
    subgraph H[macOS host trust boundary]
        HH[Host Hermes]
        HO[Host OpenCode]
        HR[Host Herdr]
        HL[Host private ledger]
        KC[Keychain service token]
        TS[Tailscale HTTPS and loopback forward]
    end
    subgraph V[Fedora workspace trust boundary]
        VH[Workspace Hermes]
        VO[Workspace OpenCode]
        VR[Workspace Herdr]
        VC[Workspace credentials and history]
        PD[Rootless Podman and Compose]
        AS[Optional rootless Podman Atuin]
    end
    HH -->|Schedule and refine| HO
    HR -->|Present sessions| HO
    VH -->|Schedule and refine| VO
    VR -->|Present sessions| VO
    VC -->|Full-member digests, distributions, and bounded evidence| HL
    VC -->|Encrypted Atuin records| TS
    KC -->|Selected environment variable, memory only| VC
    VC -->|Explicit project variables only| PD
    TS -->|Host loopback only| AS
    HO -->|build-rnd ledger-validated approved handoff| VO
    HO -->|Gate evidence and feature commits| G[DBSCTR and Git authority]
    VO -->|Gate evidence and feature commits| G
```

**Text Equivalent:** Host and workspace profiles have independent Hermes,
OpenCode, Herdr, history, and private state. Herdr presents sessions
but does not own lifecycle state. Only full-member digests, complete sanitized
distributions, and bounded evidence projections cross from a workspace to host
review; only an explicitly approved implementation handoff whose worker,
session, Discovery authorization, scope, and risk match the host ledger crosses
from host to workspace. Both OpenCode runtimes produce feature-branch
evidence governed by DBSCTR and Git. The host may forward its Keychain-backed
1Password service token to a workspace shell as one environment value without
writing it to guest storage. Every workspace runs rootless Podman with a pinned
Docker Compose provider; containers receive only project variables explicitly
mapped by Compose. One machine-local workspace may additionally
host rootless Podman Atuin. Every client sends encrypted records through the
unchanged tailnet HTTPS endpoint; macOS forwards only from loopback, and the Atuin
container receives no project filesystem mount.

```mermaid
sequenceDiagram
    accTitle: Autonomous improvement approval and delivery
    accDescr: Hermes continuously fills eligible lens slots, OpenCode may autonomously implement evidence-ready P0 and P1 work in isolation, uncertain work waits for the operator, and DBSCTR can publish only a feature branch and draft pull request.
    participant H as Hermes
    participant O as OpenCode
    participant L as Worker ledger
    participant V as Build workspace
    participant U as Operator
    participant D as DBSCTR
    participant G as GitHub
    H->>O: Fill one eligible lens slot
    O->>O: Review all eligible federated history
    alt Evidence-ready P0 or P1
        O->>O: Complete Discovery autonomously
    else Materially uncertain
        O-->>U: Wait for answers and explicit proceed
        U->>O: Answer and approve implementation
    end
    O->>L: Validate worker, session, authorization, scope, and risk
    L-->>O: Exact authorized handoff
    O->>V: Launch approved VM Build session
    V->>D: Begin isolated lifecycle cycle
    D->>D: Require gates and Gate Commits
    D->>G: Push feature branch and create draft PR
    G-->>U: Human review and merge authority
```

**Text Equivalent:** Hermes continuously fills eligible lens slots. OpenCode
reviews all eligible federated history and may complete P0/P1 Discovery without a
prompt only when evidence resolves every material question. Materially uncertain work waits for explicit operator
approval. Before a VM Build session starts, the host ledger must match the
worker, OpenCode session, authorization, scope, and risk. DBSCTR still requires an isolated gated cycle and can publish only a
feature branch with a draft pull request; the operator retains merge authority.

## Goals

- Reproduce the maintainer's working AI development configuration without
  committing machine-local identifiers or secrets.
- Install and configure OpenCode and Codex as independently selectable peer
  runtimes on the host and managed Fedora guests.
- Keep optional 1Password integration fail-open for Herdr startup.
- Provide machine-local opt-in Hermes scheduling, context-isolated backlog
  refinement, and resumable OpenCode R&D workers.
- Review sanitized global history continuously, autonomously resolve evidence-ready
  P0/P1 Discovery, and create only human-merge draft pull requests for this source.
- Keep automatic Gate Commits on feature branches and require draft pull requests
  into configured `main` for ordinary and autonomous DBSCTR delivery.

## Non-goals

- Installing provider credentials or unrelated developer tools; OpenCode and
  Codex are the managed host agent packages, while DAI-016 installs Hermes only
  when orchestration is explicitly enabled.
- Treating launchd, Herdr, or OpenCode status as DBSCTR lifecycle authority.
- Modifying repositories observed in global OpenCode history.
- Guessing unresolved Discovery answers or autonomously merging critical fixes.
- Automatically merging, marking ready, releasing, or deploying.
- Supporting Windows.
- Supporting Linux as a general-purpose host; Fedora is supported only as the
  managed Lima guest runtime.

## Behavior

### Installation And Opt-in Scheduling

- Given Homebrew on macOS, when the source first applies or its Brewfile changes,
  then `anomalyco/tap/opencode` is installed idempotently before managed OpenCode
  configuration is applied; a missing Homebrew installation fails with guidance.
- Given a full apply, when one compatible official stable OpenCode release is
  available, then host and stopped managed guests stage and validate it before
  later launches switch to the managed binary. Running guests that still need
  sandbox-guard migration fail closed without being restarted.
- Given a valid local TOML, when the source renders and applies, then complete
  OpenCode, DBSCTR, and Herdr targets contain no personal identifiers.
- Given `[data.dotfiles_ai.rnd].enabled=false`, when the source applies, then no
  Hermes profile, schedule, or worker is created and durable DBSCTR state remains.
- Given scheduling is enabled, when the source applies, then the host system
  profile and enabled workspace profiles use independent Hermes homes, credentials,
  skills, sessions, logs, cron state, and Kanban roots.
- Host OpenAI Codex authentication never crosses into a guest. Client and personal
  authenticate separately inside their own VM trust boundary.
- Hermes updates are manual. `hermes update --backup` and post-update health
  verification are operator-owned maintenance, not a scheduled job.

### Isolated Vertex Reauthentication

- The [Linux workstation OpenCode route](features/opencode-vertex-isolation.md)
  consumes this same isolated credential. A retained session must pick up a
  valid replacement on its next request. Its shell, tools and MCP servers
  continue to use their ordinary Google environment.
- For the [RHEL remote user](features/rhel-target.md#opencode-int-086-int-094-int-107),
  apply the same request boundary to Gemini and Vertex Claude. Machine project
  and location take precedence over local answers. Each user supplies their own
  isolated login. The [RHEL source slice](../../initiatives/opencode-vertex-isolation/README.md#rhel-source-handoff)
  qualifies the rendered route independently of host installation and sign-in.
- Given an expired isolated Vertex ADC, when `vertex-reauth` starts interactive
  renewal, then gcloud uses its hosted authorization-code flow and never opens or
  binds a localhost OAuth callback.
- Given a configured Vertex account, when renewal succeeds, then gcloud validates
  the returned identity against that positional account before replacing ADC.
- Given ambient gcloud profiles or credential override variables, when renewal,
  quota-project repair, or credential checks run, then every gcloud invocation
  uses only the configured isolated directory with those overrides removed.
- Given `vertex-reauth --check`, when ADC can or cannot mint an access token, then
  the helper reports valid or reauthentication-required without opening a browser.
- Given an operator prefers automatic callback, when `vertex-reauth-browser` runs,
  then it preserves the same isolation and account validation while using gcloud's
  local browser callback without verification-code copy/paste.
- Given stale ADC still names the configured account, when either interactive
  renewal command runs, then explicit default scopes bypass gcloud's account-only
  cache and force a fresh OAuth exchange.

### Post-merge runtime closure

- Given DAI-028 source is merged, when DAI-owned targets apply in both managed
  workspaces, then each source checkout resolves the merge commit, Podman reports
  rootless `true`, and the pinned Compose and 1Password tools remain available.
- Given the development workspace has a renewed isolated ADC and rendered Vertex
  provider, when OpenCode invokes the configured Claude route, then it returns a
  successful model response without host ADC or container credential mapping.
- Given a later unrelated chezmoi hook fails after managed runtime targets apply,
  when closure evaluates DAI-028, then it records that hook separately rather than
  claiming the full update command succeeded or rolling back converged targets.
- Given private project references are changed outside this repository, when the
  owning repository remains dirty, then closure records external drift and does
  not claim durable delivery of those references.

### Optional Lima State Root

- Given shared defaults or machine data with an empty Lima home, when the source
  renders and the sandbox controller runs, then Lima retains its inherited native
  storage behavior.
- Given an absolute machine-local Lima home, when any controller operation runs,
  then every `limactl` subprocess receives that path through `LIMA_HOME`.
- Given a relative or non-string Lima home, when sandbox configuration is
  validated, then the controller fails before invoking Lima.

### Sandbox Command Deadline Repair (PY-05)

The [command deadline contract](features/sandbox-command-deadlines.md) governs
the existing synchronous `sandbox-vm.command` helper. All owned pipe I/O and final child wait share one
monotonic execution deadline after successful process creation, followed by a
separate bounded cleanup allowance. Existing output limits, private-data handling,
caller deadlines and recovery authority remain binding. Source delivery is one
reviewed pull request; local activation and live operations are separate work.
Local process and caller qualification is source evidence; managed Lima rollout
and live guest qualification remain separate.

### Optional Personal Atuin Service

- Given shared defaults select no Atuin workspace, when configuration renders,
  then no workspace receives server configuration, no dedicated port forward or
  host startup service exists, and existing client behavior remains unchanged.
- Given one configured workspace is selected, when its Lima configuration and
  guest profile render, then only that workspace forwards guest port `8888` to
  host `127.0.0.1:8889` and enables the rootless Podman Atuin service.
- Given an unknown or invalid Atuin workspace selector, when configuration is
  validated, then the controller fails before invoking Lima or Podman.
- Given the selected Atuin workspace uses an external Lima home, when
  configuration is validated, then that home must be contained by the configured
  state root whose sentinel guards host startup.
- Given the selected workspace boots, when the lingering user manager starts,
  then systemd starts pinned Atuin with closed registration and a Linux-native
  Podman named volume; no project path is mounted into the container.
- Given the selected workspace is configured, when guarded login startup runs,
  then it verifies the external-state sentinel and starts `limactl --foreground`
  with the configured external `LIMA_HOME`.
- Given the selected Podman service is healthy, when Tailscale Serve is configured,
  then the stable tailnet endpoint targets host loopback port `8889` only.
- Given the selector is cleared, when managed reconciliation runs, then it stops
  and removes the owned Quadlet definitions, unloads and removes the owned
  LaunchAgent, removes only the exact Atuin forward, and retains the named volume.

### Explicit PM Isolation

- Autonomous R&D and Hermes catalog reconciliation return no PM backlog entries
  and never invoke `pmctl`.
- Direct `pmctl`, `/pm-kernel`, or `/jira-ticket` invocation is the only PM entry
  boundary.
- The managed global Git excludes file ignores `.dbsctr/`, legacy root plan JSON,
  `data/backlog/`, and `docs/tickets/` without changing repository-local policy.

### Optional Workspace Tailnet Access

- Given shared defaults or an existing teammate configuration, when the source
  renders or applies, then Tailscale remains disabled and no guest network state
  changes.
- Given Tailscale and SSH are enabled locally, when an operator enrolls one
  configured workspace with a valid one-off auth key on stdin, then the
  controller installs checksum-pinned static clients, starts a private rootless
  userspace daemon, consumes the key without an argument or rendered file, and
  enables policy-controlled SSH for that guest.
- Given an invalid, empty, oversized, or non-auth key, when enrollment is
  requested, then it fails before installation or external registration.
- Given a configured workspace is enrolled, when either authorized macOS host
  resolves its machine-local SSH alias, then ordinary `herdr --remote` reaches
  that guest without Lima ports, copied private keys, or a Mac mini jump host.
- Given Tailscale is disabled after enrollment, then existing peer state is not
  deleted; retirement is an explicit operator action.

### Collaborative Git Delivery

- Given a developer begins a non-trivial cycle from configured `main`, when
  DBSCTR prepares delivery, then it creates an isolated cycle feature branch and
  rejects direct delivery to `main`.
- Given a teammate has a dedicated clean worktree on an existing feature branch,
  when DBSCTR starts there, then it records the current HEAD as the cycle baseline,
  permits existing commits ahead of `main`, and adds only cycle Gate Commits.
- Given either feature-branch workflow completes, when Final Push runs, then it
  pushes only that feature branch and creates a verified draft pull request into
  configured `main`, or reuses the same-repository branch's existing open draft
  without trying to create a duplicate or accepting a fork collision.
- Given configured `main` advances during a cycle, when Final Push runs, then the
  feature branch must contain one exact merge of current `main` and fresh evidence
  for every required gate before delivery can continue.
- Given the prepared worktree is dirty, when cycle setup is requested, then it
  reports the dirty paths and stops for explicit reconciliation rather than
  stashing, committing, discarding, or absorbing unrelated work automatically.

### Capability-Dependent Validation

- Given deterministic rendering runs without optional `limactl`, then source-level
  assertions pass independently and only the Lima integration test reports an
  explicit skip.
- OpenCode parser validation remains required in configured CI, which installs a
  pinned OpenCode version. Missing OpenCode or any nonzero parser result fails
  that separate integration test.
- The [host-independent tests
  contract](../dbsctr_v3_lifecycle/features/host-independent-tests.md) makes the
  installed-OpenCode checks opt-in. Configured CI opts in by naming its pinned
  executable. A developer machine without the opt-in gets an explicit skip
  instead of a result from whatever `opencode` is first on `PATH`. The same
  contract requires rendering tests to supply the local state they merge, and
  records the R&D worker's V1-only session discovery as a gap owned by the
  OpenCode V2 migration.
- Pull requests and `main` pushes run the full macOS suite on Python 3.14.
  Weekly and manual runs retain the full Python 3.12/3.13/3.14 compatibility
  matrix. New PR runs cancel only superseded runs for the same PR. The
  [CI cadence contract](../dbsctr_v3_lifecycle/features/early-delivery-checks.md#ci-runtime-cadence)
  owns event selection, timeouts and matching strict required-check migration.
  Timing-sensitive concurrency fixtures use enough synthetic work to preserve
  their required ten-percent signal under hosted-runner contention.
- Given a bounded command exceeds its output limit, then cleanup preserves the
  intended bound error even if the child already exited or macOS denies the late
  process-group signal.
- The direct-launch E2E test renders the managed runner, executes fake OpenCode
  and DBSCTR binaries through real subprocess boundaries, and proves reserve,
  plugin-free session discovery, process start, exact registration, malformed-
  JSON rejection, and reservation/lens-attempt cleanup.

### Autonomous R&D Worker

- Given the five-minute Hermes fill schedule fires, then it reserves and launches
  each eligible lens sequentially until no slot remains; registered OpenCode
  workers continue in parallel without requiring Herdr.
- Given the Hermes executable moves or its LaunchAgent becomes stale, then managed
  configuration force-refreshes the service definition and records cutover readiness
  only after launchd reports the profile gateway running. When the runtime lives on
  the centralized external state volume, launchd enters through the existing local
  state-root trampoline before executing Hermes. The guarded managed plist is the
  macOS readiness authority because Hermes treats any supported post-install guard
  as definition drift. Concurrent configuration exits without creating duplicate
  managed cron jobs.
- Given a pending lens attempt is older than its lease and its worker is absent from
  the authoritative improvement ledger, then the next reservation tick removes that
  stale ownership before selecting eligible lenses. `no_lens_due` therefore follows
  reconciliation rather than preserving orphaned attempts.
- Failed dispatch releases its reservation without advancing cadence. Successful
  registration preserves exactly one active review attempt per lens; concurrent
  ticks cannot duplicate a lens slot.
- A failed OpenCode launch increments scheduler-owned consecutive failure state and
  defers every new reservation by a bounded exponential retry interval. A successful
  registration or explicit schedule reset clears that state. Backoff never advances
  lens cadence, and provider error text never enters scheduler health.
- Session discovery invokes OpenCode's plugin-free CLI path because listing stored
  session metadata does not require project plugins. OpenCode's successful empty
  stdout means no stored sessions; non-empty malformed JSON is a bounded dispatch
  failure that releases the claimed reservation, starts no process, and leaves the
  lens pass eligible for retry.
- Hermes passes reservation, worker, and repository identities as global runner
  options before the `launch` action; generated supervisor instructions include
  the exact argparse-safe command and matching release command.
- Given earlier workers are active or awaiting Discovery, when the schedule
  fires, then one additional fresh worker still starts.
- Given launch or identity is ambiguous, then spawning fails closed, closes only
  an unchanged shell-only staging tab, and never starts a substitute worker.
- Given a worker applies its assigned lens, then it scans every history page from
  the host and every federated workspace, including reviewed evidence, without
  changing review markers; a pass yields only after one distinct claim persists.
- Six source-controlled version-1 lenses run independently: correctness/safety,
  reliability/recovery, performance/cost, operator experience,
  architecture/R&D meta, and `review_session_governance`. The first five exclude
  every session family linked to an autonomous improvement worker. Only
  `review_session_governance` selects those sessions and may propose lens changes.
- Every pass records its lens, outcome, immutable manifest, page count, selected
  session count, selected review-session count, excluded review-session count,
  unattributed-session count, source count, cadence, and exact next eligibility.
  A yield also records the exact registered session and claimed opportunity; legacy unbound passes cannot
  authorize autonomous readiness.
  The typed federation adapter removes out-of-scope candidates before returning
  a page; unattributed legacy evidence fails the pass. Validation rejects ordinary
  lens telemetry with selected review sessions and governance telemetry with
  excluded review sessions. The adapter writes one mode-`0600` terminal receipt
  derived from filtered pages; `lens-result` consumes only an exact matching
  manifest/scope/counter receipt and deletes it after durable recording.
- A pending parallel-lens attempt binds the exact registered OpenCode session.
  Result submission rejects an unbound attempt or a reused worker ID whose current
  session differs, even when its state and opportunity would otherwise qualify.
- `dbsctr-rnd health` reads scheduler activity without opening a write
  transaction. It distinguishes its output-envelope schema from scheduler-state
  schema 8. Health schema 3 reports the selected `explicit`, `centralized`, or
  `local` state authority, current halt reason, all six bounded per-lens cadence,
  no-yield, next-eligibility, due, and active values, durable reserve and release
  counts, last sanitized outcomes, launch-failure count, retry time, active backoff,
  active-attempt count, and pass count; it never returns a filesystem path.
  Pre-launch, launch, and backoff outcomes are distinguishable from an ordinary no-op.
- A yield resets only that lens and makes it immediately eligible for another
  pass. A no-yield waits one day; three daily no-yields move that lens to weekly,
  and four weekly no-yields move it to monthly. UTC quarter rollover restores
  daily cadence without changing another lens or any live claim.
- Every distinct claim stores exactly one P0-P3 priority and `fix`, `feature`, or
  `process` kind. A feature also stores a version-1 hypothesis, baseline, metric,
  procedure, success threshold, and repository-relative evidence path. P0/P1 may
  enter Discovery under durable `autonomous` authorization only when the canonical
  readiness and Discovery receipts name the exact worker, session, opportunity,
  and immutable successful lens-pass manifest. P0 requires critical risk; P1
  requires routine or elevated risk. P2/P3 remain claimed until promotion; promotion
  atomically changes priority to P1 and enters Discovery, while implementation still
  requires a persisted interview report.
  Unresolved questions, missing evidence, tampering, and replay block. Final Push
  generates a draft URL, changed-path set and diff digest relative to the verified
  current pull-request base, and passed-gate report;
  automation never merges or deploys it.
- `/dbsctr-backlog` never reprioritizes, advances, recovers, abandons, launches,
  or delivers a worker. An operator may explicitly confirm the exact worker ID of
  a P2/P3 claim still in `claimed`; promotion atomically changes it to P1 and
  `discovery`, where implementation waits for its persisted interview. Every other state fails
  closed. [`DAI-020.md`](DAI-020.md) owns the detailed contract.
- Given a worker starts one federated lens pass, then each available source scans
  its database exactly once into a private immutable capture and every continuation
  reads that capture without rescanning live history.
- The host capture excludes the active worker session and message family before
  persistence, so an autonomous review never reviews or invalidates itself.
- Given host and multiple federated workspaces are available, then their bounded
  capture commands run concurrently while the returned manifest remains in configured
  source order. One slow or invalid source cannot erase another source's result.
- Given a workspace may be stopped, then collection holds one owner-validated
  per-instance lifecycle lock, rechecks its current state, and restores only an
  instance that this collection started. Transitional states fail closed.
- Given a valid source takes longer than the generic analytics deadline, then the
  typed federation call waits for its source-bounded command instead of killing the
  aggregate operation. Host history capture has a 900-second bound for the larger
  local database; workspace history and lifecycle commands retain 120-second
  bounds, and every source retains the existing output bound.
- Given Discovery has unresolved material questions, then the worker waits until
  the operator resumes its exact OpenCode session in any host or VM Herdr pane and
  explicitly instructs it to proceed. Hermes never supplies that answer.
- Given autonomous readiness or explicit operator proceed and passing DBSCTR
  gates, then the worker pushes only its isolated feature branch and creates a
  draft pull request. It never merges, marks ready, releases, or deploys.
- Given an approved host worker hands implementation to a VM, then the guest
  registers and claims its current session under the same worker ID before starting
  the cycle. The handoff exports that worker ID into the guest pane; cycle start
  fails unless its session is a Discovery-ready projection, records the exact
  opportunity, and Final Push fails unless that full binding receives the report. Host and guest
  ledgers never share mutable state.
- Given a host handoff request, then only the dedicated `build-rnd` primary may
  ask for it, and only as `/dbsctr-improve`'s final approved step. Before any
  permission request, parity probe, VM start, or Herdr command, the adapter
  requires the environment and request worker IDs to match and requires one host
  ledger worker whose session is the caller, state is `discovery`, authorization
  is `operator` or `autonomous`, Discovery report exists, declared paths exactly
  match, and autonomous readiness risk equals the request. Every mismatch fails
  closed; ordinary Build and all other agents deny the tool. Approval binds the
  configured workspace and instance, the parity process verifies that same
  instance, and worker authority is checked again after parity before VM access.
- Given a candidate signal may benefit from related source evidence, then the
  worker may query `dks_context` for bounded untrusted citation metadata, verifies
  useful citations against source, and continues from authoritative DBSCTR evidence
  when DKS is stale, locked, or unavailable. It never queries PostgreSQL directly.

### Recovery And Completion

- Given a gateway or delegated worker stops, then Hermes Kanban reclaims the
  profile-local task and reconciles the authoritative DBSCTR worker/session before
  resuming `opencode -s SESSION`; an existing or ambiguous exact session blocks
  duplicate launch.
- Herdr presentation identity is optional and advisory. Host and guest Herdr stay
  available for interactive attachment but are absent from autonomous scheduling,
  recovery, and lifecycle proof.
- Given a worker is alive and idle, blocked, or awaiting Discovery, then the
  watchdog sends no prompt, answers no question, and selects no permission.
- Given reconciliation reports recovery failure, ambiguity, unknown state,
  pull-request failure, or exhausted blocked work, then it emits bounded profile-
  local diagnostics and leaves the claim blocked for explicit operator action.
- Every external watchdog and spawner dependency command has a 180-second
  deadline; expiry becomes a bounded runtime failure instead of retaining the
  reconciliation lock indefinitely.
- Given a draft pull request is merged or closed by a human, then the watchdog
  records the terminal outcome and leaves its Herdr tab under manual ownership.

### Longitudinal Analytics And Adaptive Cadence

- Given retained benchmark windows are incomplete, when analytics runs, then it
  reports `insufficient` and holds cadence rather than extrapolating.
- Given a complete monthly evaluation, cadence may move by at most one step among
  weekly, twice-weekly, and daily. It steps up only with at least two improved
  observed merges, no regressions, and no more than 20 percent failed outcomes;
  it steps down after any regression or at least 50 percent failed outcomes.
- Immutable merge and activation events are benchmark inputs, not cadence
  outcomes. After an activated merge's 30-day window closes, the ledger appends
  exactly one `effect_finalized` event keyed by attempt identity, benchmark
  definition version, and activation identity. It references its merge event and
  records improved, neutral, regressed, or insufficient without rewriting prior
  evidence. A uniqueness constraint prevents duplicate finalization.
- A monthly cohort contains each immutable failed or `effect_finalized` outcome
  event recorded after the prior evaluation cutoff and no later than the current
  cutoff, ordered by recorded time then opaque event ID. Failed outcomes are
  reverted, blocked, abandoned, and closed without merge; improved, neutral,
  regressed, and failed outcomes form the denominator. Insufficient, pending
  merges, and still-active work are reported but excluded. An empty denominator
  holds cadence. A blocked event remains a historical failure; explicit retry
  starts a new attempt identity, whose later finalized effect is distinct and
  never rewrites the prior monthly decision.
- Given three consecutive blocked, abandoned, or reverted outcomes or malformed
  authoritative state, spawning enters a persistent fail-closed halt. Only an
  explicit operator reset can resume it. One atomic reservation per eligible lens
  prevents duplicate review workers while allowing different lenses to run in parallel.
- Given Hermes invokes the fixed daily tick, the runner consults private
  scheduler state and either starts one worker or returns a bounded no-op reason.
  It never rewrites machine-local TOML or Hermes configuration to tune cadence.
- Given authoritative cost exists, analytics reports it. Cost and missing cost
  never change cadence, halt spawning, or weaken another safety rule.
- Given an ordinary R&D worker passes every DBSCTR gate, it still creates only a
  draft pull request. Adaptive scheduling never grants merge, release, deploy,
  Discovery-answering, or permission-selection authority.

### Provider-Native Five-Cycle Evaluation

- Given one weekly federated worker has captured each source once, when it finds
  five unused completed cycles eligible under one exact harness identity and
  rubric version, then it atomically saves one private report before transient
  source captures expire.
- One eligible member has structured source and cycle IDs, exact root-session
  correlation, one primary provider/model/agent/core/overlay identity,
  same-provider children, and available required metrics. Members are selected by
  completion time then cycle ID; context, risk, delivery, and child-agent
  distributions are recorded as confounders.
- Given a report is saved, then replay reads only its immutable member projections,
  source/capture/page/member digests, aggregates, availability, confounders, and
  recommendations. It never rescans a live database or depends on retained
  transient captures.
- Given two workers attempt the same eligible cohort, then the private writer lock
  derives one canonical report identity before considering prose. The winner
  commits once; the loser returns the existing report and does not select another
  cohort in that invocation.
- Given a source's `privacy_epoch_digest` changes after privacy forget, then the next
  available federated maintenance pass conservatively deletes every host report
  containing that source, its no-reuse rows, and affected backups before saving
  new evaluation. Explicit report forget provides immediate host-side deletion.
- Given a source is unavailable or its privacy epoch has not been revalidated
  within eight days, then every report containing that source is quarantined and
  replay fails closed. Revalidating the same digest restores replay; a changed
  digest deletes affected report and backup state transactionally.
- Given fewer than five eligible unused cycles exist, then the worker reports the
  count and waits for the next normal weekly run. It does not spawn another worker,
  change cadence, halt scheduling, or loosen eligibility.
- A report may recommend a prompt, model, agent, routing, or lifecycle change but
  cannot claim, implement, deploy, or schedule that change. A separate approved
  DBSCTR cycle remains required.

### Provider-affine Build Agents

- Given the operator selects `build-gpt` or `build-claude`, then the lowercase
  filename-derived ID selects that custom primary exactly. Selecting a model
  alone never changes the active primary agent.
- Given `build-claude` delegates, then only Bedrock `explore-bedrock`,
  `scout-bedrock`, or `builder-bedrock` may run, each on Claude Sonnet 5.
- Given the runtime remains native Plan, then OpenAI Plan permissions and
  subagents remain expected regardless of the model displayed.

### Dynamic VM Workspaces

- Given any locally named workspace, when Lima starts its configured instance,
  then Fedora 44 runs natively through VZ with a sparse disk and exposes only
  that workspace's declared host-to-guest mappings.
- Given a configured mount, its whole directory is read-only or writable as
  declared. A writable Git mount with `protect_git_submodules=true` keeps every
  declared submodule worktree and Git metadata directory root-mounted read-only
  before OpenCode may start.
- Given a protected submodule manifest is stale, a read-only overlay is absent,
  or unrestricted passwordless sudo is available, then sandbox startup fails
  closed before an auto-approved agent runs.
- The dedicated guest agent account may use passwordless sudo only for Lima's
  exact read of `/mnt/lima-cidata/param.env`; every other sudo command remains
  denied and root-owned provisioning remains the only privileged mutation path.
- Given the operator detaches, then VM Herdr keeps panes running. Given a clean
  VM stop and restart, then VM Herdr restores layout and resumes the exact
  OpenCode session with auto-approval still effective.
- Given a VM is dedicated to sandboxed agents, then every VM OpenCode session
  auto-approves permissions not explicitly denied. Host OpenCode behavior is
  unchanged.
- On every guest boot, a root oneshot waits for the declared virtiofs mounts,
  reapplies configured read-only overlays, verifies the one-command Lima sudo
  grant and general sudo denial, and only then
  publishes the boot-scoped readiness marker required by OpenCode.
- Given a workspace declares a shell alias, when chezmoi applies the host
  configuration, then that command enters the configured workspace exactly as
  `sandbox-vm shell WORKSPACE` and preserves additional arguments.
- Given a workspace shell alias is invoked without arguments, then it launches
  guest Herdr directly without showing an intermediate shell. Given arguments
  are supplied, then it executes those arguments unchanged instead.
- Given an alias is removed or renamed, when chezmoi reapplies, then only an old
  managed symlink still targeting `sandbox-vm` is removed. An existing unmanaged
  command blocks apply rather than being overwritten.
- Given a guest applies the managed source, then its Bash login shell initializes
  the same Starship prompt configuration as the personal dotfiles and OpenCode's
  supported TUI configuration selects the configured theme.
- Given any configured Lima guest applies the managed source, then Atuin is
  installed from a checksum-pinned release, Bash records history through Atuin,
  and `Ctrl-R` opens Atuin search against the configured HTTPS sync service.
- Given a guest has logged in once, when later updates reapply the source, then
  its VM-local login and encryption keys remain untouched and automatic sync
  continues every ten minutes. A new or rebuilt VM remains usable locally and
  requires an explicit per-VM login before remote sync succeeds.
- Given Atuin and Starship initialize in a guest Bash login shell, then the
  Atuin preexec/precmd hooks record history while Starship remains the active
  prompt. Their shared Bash hook dispatcher is checksum-pinned and loaded last.
- Given the same source applies on macOS, then guest shell targets remain ignored
  so the personal chezmoi source retains sole ownership of host terminal files
  and Atuin configuration.

### Guest Container Development And Credentials

- Given a new managed Fedora workspace, when Lima provisions it, then rootless
  Podman and `make` are installed explicitly and the guest user receives a
  checksum-pinned Docker Compose v2 provider plus a `docker` compatibility
  command, so project Make targets can retain their normal command surface.
- Given a managed workspace predates `make` provisioning, when the operator
  runs `sandbox-vm install-make WORKSPACE`, then one idempotent system provision
  adds only the Fedora `make` package; the prior running state, VM, credentials,
  containers, images, and named volumes remain.
- Given an existing workspace, when `sandbox-vm update WORKSPACE` reapplies the
  source, then it first repairs the root-owned guest OpenCode binary from the
  source-controlled version and SHA-256, requires exact host/guest version parity,
  and then installs the same user-owned Compose provider, compatibility command,
  1Password CLI, and configured Vertex helpers idempotently without recreating
  the VM or changing its named volumes.
- Given every configured workspace must advance together, when `sandbox-vm
  update-all` runs, then it fails before guest mutation unless the host matches
  the managed OpenCode version, updates each managed runtime in configured order,
  verifies every direct guest binary, and restores each workspace's prior
  running state without applying unrelated guest dotfiles.
- Given guest Chezmoi state survives source upgrades, generated guest config
  declares `data.machine_type = "guest"` before applying the updated source.
- Given the portable common profile renders on macOS or in a guest, when a login
  shell initializes, then user binary paths derive from runtime `$HOME` rather
  than a source-machine absolute home.
- Given a guest invokes `docker compose`, when the compatibility command routes
  it, then Docker Compose v2 targets the rootless Podman engine and existing
  project Make targets retain their Compose command surface.
- Given the host Keychain contains the configured service-account token, when a
  workspace shell or generated alias starts, then the controller validates and
  forwards only `OP_SERVICE_ACCOUNT_TOKEN` in process memory. It never writes the
  token to TOML, rendered config, argv, logs, host temporary files, or guest disk.
- Given the Keychain token is missing or invalid, when a workspace shell starts,
  then entry fails before Lima receives a credential and reports only actionable
  non-secret authentication guidance.
- Given a workspace shell has the token, when guest `op run` resolves project
  values, then only variables named by the project's Compose configuration enter
  containers; `OP_SERVICE_ACCOUNT_TOKEN` is never implicitly mapped.
- Given Vertex is configured on the host, when guest configuration renders, then
  it uses the same non-secret project, location, and account with a canonical ADC
  path on guest-private storage. `vertex-reauth` uses hosted code entry and proves
  the renewed token without relying on host credentials or mounted files.
- Given a project needs local containers, when an operator starts its Compose
  services, then commands run inside its configured Fedora workspace and target
  that guest's rootless Podman socket. A host container runtime is unsupported.

### Federated Host R&D

- Given host R&D reviews history, then it scans the host database locally and
  invokes exporters inside federated workspaces concurrently with at most four
  bounded source tasks.
  Database files, transcripts, paths, secrets, and credentials never cross the
  VM boundary.
- Given a VM was stopped before collection, then the host may start it for the
  export and restores its prior stopped state afterward. A running VM remains
  running.
- Given evidence from multiple runtimes, then source IDs namespace opaque
  identities and each source retains independent snapshot, ceiling, database,
  and exclusion digests. Missing or malformed sources make the review explicitly
  incomplete rather than silently local-only.
- Given a federated continuation, then its source state binds the immutable capture
  ID, normalized query, source database identity, and next cursor. Changed capture,
  query, database, or page identity fails closed.
- Given Discovery is approved explicitly, then host R&D records one sanitized
  handoff and launches a visible Build session in the configured workspace Herdr. That VM's
  guest-owned `dotfiles-ai` clone owns the DBSCTR cycle, validation, branch, and
  draft pull request; observed projects remain read-only evidence sources.

## Interfaces And Contracts

- `Brewfile` keeps OpenCode as a macOS bootstrap fallback. The always-run
  `opencode-update-all` owns official stable release validation, private locks,
  host/guest staging, activation, recovery, and post-commit retirement of the
  legacy guest provision. Once package state exists, managed launch fails closed
  rather than falling back to Homebrew.
- The approved RRW-002 successor for `[dotfiles_ai.remote_workspace]` is disabled
  by default and contains only a local repository path plus non-secret project,
  zone, instance and optional account. Its private environment no longer exports
  alternate-host values. Implementation is pending under the linked successor
  contract; the historical client can still render those values until delivery.
- `remote-workspace TASK [ARG ...]` sources that file and forwards unchanged to
  `mise run` in the configured repository; `remote-workspace doctor` invokes the
  prerequisite check.
- `remote-workspace-doctor` verifies local gcloud, mise, SSH and Herdr commands,
  a usable root `mise.toml`, endpoint coordinates and an omitted account resolved
  from gcloud. It performs no remote mutation. RRW-002 retires its conditional
  Tailscale prerequisite even when stale alternate-host configuration is present;
  this is pending implementation, not a claim about the current executable.
- `remote-user-bootstrap bootstrap REVISION` accepts one full public commit,
  rejects user-home symlink or ownership escapes, verifies or clones the fixed
  public source, installs checksum-pinned chezmoi `2.69.4` under the invoking
  user's home, creates only the mode-`0600` non-secret remote config, and invokes
  the existing foundation apply at that exact revision.
- `remote-user-foundation refresh-auth` verifies the recorded source revision,
  clean checkout, chezmoi target integrity, owned non-symlinked managed paths,
  private config, required executables, supported OpenCode/Codex version formats
  and pinned Herdr/Worktrunk versions before local readiness. Native OpenCode V2
  updates need no fixed release pin. Malformed managed JSON or integrity failure is
  `failed_retryable`; missing local auth evidence is `auth_pending`; complete
  local evidence is `ready`, not proof of online validity. Readiness never starts
  a service, authenticates, refreshes tokens or sends provider/model requests.
  OpenCode uses only an existing authenticated loopback service's metadata;
  other probes check local file/environment presence without credential contents.
  See [readiness compatibility](features/remote-user-rollout-runtime.md).
- Remote lifecycle behavior remains owned by the configured repository's mise
  tasks. This repository does not duplicate infrastructure commands, store
  credentials, enroll a node, or define tailnet policy.
- Shared `.chezmoidata.toml` defaults `[dotfiles_ai.rnd].enabled=false`.
- `vertex-reauth` derives its isolated `CLOUDSDK_CONFIG` from configured
  canonical `application_default_credentials.json`, rejects any other basename,
  removes ambient credential and active-profile overrides, and invokes gcloud's
  hosted authorization flow with
  `gcloud auth application-default login [ACCOUNT] --no-launch-browser`. A
  non-empty account is positional and therefore validated by gcloud; blank
  account retains interactive identity choice.
- `vertex-reauth-browser` delegates only to `vertex-reauth --browser`; this omits
  `--no-launch-browser` and therefore uses gcloud's automatic local callback. The
  hosted `vertex-reauth` command remains the fallback when browser tab state
  interferes with localhost.
- Both interactive modes pass gcloud's explicit default scope set (`openid`, user
  email, Cloud Platform, and Cloud SQL login). This preserves account validation
  while disabling gcloud's stale account-only credential cache shortcut.
- Successful renewal restores configured quota project and proves the new ADC can
  mint an access token. Login or token failure remains nonzero; quota-project
  repair failure remains a warning because token usability is authoritative.
- `[dotfiles_ai.sandbox]` contains `enabled`, `build_workspace`, optional
  `atuin_workspace`, optional
  absolute `lima_home`, resource
  ceilings, and an ordered `workspaces` list. Each workspace contains a unique
  `name`, unique `instance`, optional unique `shell_alias`, `federate`, and one or more mount mappings with
  `host`, `guest`, `writable`, `protect_git_submodules`, and optional reference
  metadata plus an optional relative reference subpath. Shared workspaces are
  empty and management is disabled.
- `atuin_workspace` defaults to empty and otherwise must equal exactly one
  configured workspace name. The generated schema is version `4`; the selected
  guest alone receives `server_enabled=true` and the `8889`-to-`8888` loopback
  forward.
- A non-empty `atuin_workspace` requires non-empty absolute `state.root` and
  `lima_home`, with the Lima home contained by the guarded state root.
- Shared defaults disable Lima management. Machine-local sandbox data declares
  instance names, host mount roots, protected repository and submodule manifest,
  resource ceilings, and repository-scoped identities without credentials.
- `lima_home` defaults to empty. A non-empty value must be absolute and becomes
  `LIMA_HOME` only inside the sandbox controller process; an inherited
  `LIMA_HOME` remains untouched when the setting is empty.
- `sandbox-vm shell WORKSPACE` enters the selected VM; ordinary guest `herdr`
  and `opencode` commands retain their native names.
  `sandbox-vm status|update|install-make` owns bounded host-to-VM operations;
  unknown instances and undeclared paths fail closed. `install-make` first
  probes availability, then stops only a deficient configured instance, appends
  the exact idempotent system provision, starts it for verification, and restores
  its prior lifecycle state without changing guest sudo policy.
- Every managed guest has rootless Podman and GNU Make. New guests receive the
  Fedora `podman` and `make` packages during Lima provisioning; existing guests
  must already satisfy the rootless Podman
  capability before update proceeds. User-owned installers pin Docker Compose v2
  and the 1Password CLI by version and checksum and enable the rootless Podman
  user socket. Podman selects the exact Compose provider path rather than provider
  discovery order.
- Guest `docker` is a compatibility shim over Podman, not Docker Engine. Compose
  dispatch uses the pinned provider; other arguments preserve boundaries and pass
  directly to Podman. Removing the shim and provider restores native Podman only
  without deleting images, containers, or named volumes.
- Generated sandbox schema version `5` contains the non-secret 1Password account
  and Keychain selectors plus guest Vertex project, location, and account. It
  contains no bearer token, resolved secret, ADC content, or host credential path.
- Workspace shell entry reads the service token from macOS Keychain and validates
  it with bounded 1Password CLI access before invoking `limactl --preserve-env`.
  The controller constructs a minimal forwarding environment and the token never
  enters command arguments. The token remains readable to same-user guest
  processes for that shell lifetime by accepted design.
- Guest Vertex ADC is always
  `~/.config/dotfiles-ai/gcloud-vertex/application_default_credentials.json`.
  It remains on the private Lima disk and is never rendered, mounted, copied, or
  committed. Hosted reauthentication is authoritative in guests.
- `sandbox-vm configure-atuin` owns the existing-instance migration for the
  selected workspace. It preserves prior stopped/running state around one
  noninteractive `limactl edit`, including recovery restart when editing fails.
  It preserves unrelated port forwards, rejects a conflicting host port `8889`,
  and removes only its exact owned rule during disable.
- The selected workspace LaunchAgent executes `limactl start --foreground`
  through the external-state sentinel guard and sets the configured absolute
  `LIMA_HOME`. This narrow launcher exists because Lima's generated autostart
  plist omits a non-default Lima home.
- A generated workspace alias with no arguments routes to
  `sandbox-vm shell WORKSPACE herdr`; explicit alias arguments replace `herdr`.
  The controller's direct shell command remains unchanged.
- VM updates pull the guest-owned `dotfiles-ai` source with `--ff-only`, apply
  Linux-compatible targets idempotently, and report that existing OpenCode
  processes retain their loaded config.
- Linux guests manage `.bashrc`, `.bash_profile`, `.common_profile`,
  `.config/starship.toml`, and non-secret `.config/atuin/config.toml`; macOS
  ignores those targets. Starship `1.26.0` and Atuin `18.17.1` are installed
  from checksum-pinned aarch64 Linux releases.
- Bash preexec `0.6.0` is installed from its pinned upstream commit and verified
  checksum, then sourced after Atuin and Starship to dispatch both hook arrays.
- `[dotfiles_ai.atuin].sync_address` is a machine-local HTTPS base URL propagated
  to every workspace. Authentication, session, and encryption material is never
  rendered, copied between trust boundaries, or committed.
- `[dotfiles_ai.atuin].server_enabled` is generated only for guest role selection
  and defaults false. When true, user systemd owns generated `atuin.service`, Quadlet pins
  `ghcr.io/atuinsh/atuin:18.17.1`, registration defaults closed, SQLite uses
  `sqlite:///config/atuin.db`, and `atuin-data.volume` remains on the Linux guest
  filesystem. The container receives no workspace mount. Quadlet content hashes
  trigger daemon reload and service restart; disable removes only the owned unit
  definitions and retains the data volume.
- `[dotfiles_ai.tailscale]` contains only `enabled` and `ssh`, both defaulting to
  false. It contains no auth key, tag, peer name, account, tailnet, or secret
  reference. Existing local TOML inherits the disabled shared defaults.
- `sandbox-vm tailscale-enroll WORKSPACE` exists only when VM management and
  Tailscale are enabled. It accepts one bounded `tskey-auth-*` value on stdin,
  verifies the official `1.98.9` arm64 archive checksum, installs user-owned
  binaries, and enables a lingering systemd user service using
  `--tun=userspace-networking` with private state and socket directories. It then
  invokes `tailscale up --auth-key=file:/dev/stdin` against that socket. The key
  never appears in argv, output, templates, local TOML, service data, or
  persistent files. SSH activation follows the local `ssh` boolean; general
  guest sudo, root SSH, kernel TUN, host routing, and DNS mutation remain absent.
- Enrollment uses the existing unique Lima hostname as the peer name and the
  auth key's provider-owned tag. Public source does not model private tags or
  tailnet policy. Failed enrollment reports only a generic command failure.
- `[dotfiles_ai.opencode].theme` renders into OpenCode's supported
  `~/.config/opencode/tui.json` and is propagated to guest Herdr visual
  configuration. Runtime KV state remains OpenCode-owned.
- `sandbox-vm review` accepts the bounded history filters plus limit, cursor,
  and typed continuation state. It returns schema version `2`, an
  ordered `sources` array, and one `manifest_digest`. Each source contains only
  `source_id`, `availability`, and either the existing sanitized history page or
  one bounded error class. Continuations submit each source's original snapshot,
  ceilings, database digest, exclusion digest, query digest, and capture ID. The manifest
  digest binds the ordered source envelopes and normalized requested filters.
- Initial source collection invokes `dbsctrctl review-history --capture` once.
  Later pages invoke the same interface with only `--capture-id`, limit, and
  cursor. Empty databases remain available sources with an immutable empty capture.
  These explicitly mutating private captures are tagged `federated`; unreferenced
  captures older than 24 hours are pruned when the next capture is created.
- `sandbox-vm review-summary` reuses each source's newest query-compatible,
  no-exclusion federated capture with any bounded 1-100 page size for up to 24
  hours, or creates one immutable 25-member-page capture under the existing
  private writer lock when none is
  fresh. Page size affects only stored page telemetry, not complete-member
  distributions or evidence. Concurrent lenses therefore share one complete base snapshot instead
  of rescanning the source. Current worker-session exclusion is applied after
  capture lookup and is bound into the scoped summary digest. The adapter then
  asks that source to inspect every stored member under one
  versioned lens and exact `only` or `exclude` review-session scope. Each source
  returns its full selected-members digest, exact fixed-category and numeric
  distributions, exact page/session telemetry, and at most 20 deterministic
  sanitized evidence projections. Missing review-session attribution, malformed
  evidence, an unavailable source, changed identity, or output above 256 KiB
  fails closed.
- Read-only `dbsctr_lens_summary` validates configured source order, recomputes
  the terminal manifest digest and aggregate telemetry, and writes the existing
  mode-`0600` lens receipt only when every configured source is available. The
  model ranks proposals from the complete distributions and bounded evidence;
  it does not stream capture pages through model context.
- The manifest digest binds the exact compact helper envelope, excluding only
  its single digest field. The envelope requires strictly sorted unique object
  keys and no external whitespace, preserves helper numeric tokens across the
  Python/TypeScript boundary, and is returned unchanged by the typed adapter.
- The typed federation adapter retains the 256 KiB aggregate output bound but has
  no aggregate wall-clock timeout. `sandbox-vm` gives the host exporter 900 seconds
  and each guest exporter 120 seconds, and bounds concurrent source work to four tasks.
  A cold host summary capture receives 1,800 seconds; reuse and summary reads keep
  the ordinary guest source bound.
  The typed adapter reads the managed sandbox config independently and rejects a
  helper manifest whose source membership or order differs from configured federation.
- Deployment cannot claim federated R&D operational from unit tests or a direct
  helper call alone. The live gate must invoke the installed typed adapter, read
  host and every configured federated workspace through all continuations, verify
  stable source identities, then launch one controlled R&D worker, observe its
  complete-history phase, and explicitly abandon, forget, and close its test tab.
- Typed `dbsctr_vm_handoff` accepts schema version `1`, host claim identity,
  approved context, risk, affected repository-relative paths, validation, and
  explicit `proceed=true`. Before asking, resolving a workspace, or invoking
  Lima or Herdr, it requires the dedicated R&D environment identity and the
  authoritative ledger's worker, session, Discovery authorization/report,
  paths, and autonomous risk to match exactly. It then asks before directly
  invoking fixed Lima and Herdr argument vectors; the general `sandbox-vm` CLI exposes no handoff command.
  Text fields use fixed size and unsafe-content bounds. It returns only the target
  source, Herdr presentation IDs, OpenCode session ID when available, and launch
  status.
- `sandbox-vm shell` resolves only configured workspace instances and preserves
  argument boundaries. Invoking `sandbox-vm` through a configured alias resolves
  that alias to one workspace and follows the same shell path. Alias values must
  be unique command-safe identifiers, cannot shadow `sandbox-vm`, and remain
  machine-local.
- Chezmoi reconciles alias symlinks under `~/.local/bin` from a private manifest.
  It never replaces an unmanaged path and removes a stale path only when it is
  still a symlink to the managed `sandbox-vm` executable.
- Machine-local `~/.config/dotfiles-ai/chezmoi.toml` may enable scheduling and
  supplies source path, profile-local discovery roots, and non-secret GitHub
  account/repository. Shared defaults remain disabled; Hermes mode fills lenses
  every five minutes while legacy native scheduling retains hour/minute fields.
- `~/.local/bin/dbsctr-rnd` provides deterministic backlog discovery, dispatch
  reservation/release/completion, reconciliation, `analytics`, and
  `reset-schedule`. `analytics --json` returns the bounded structured report;
  human output is the default. `--finalize-json` binds one retained benchmark to
  its merged attempt, while `--failure-json` accepts only an outcome matching the
  authoritative worker state (including a reverted merged attempt).
- `lens-plan --worker-id ID` returns exactly one assigned lens and whether it
  exclusively selects or excludes review sessions. `lens-result` requires a
  terminal manifest plus six bounded telemetry counters for parallel passes.
- Read-only typed `dbsctr_provider_evaluation` lists bounded report summaries or
  replays one exact report ID. Write-capable
  `dbsctr_provider_evaluation_save` accepts a rubric version, validated federated
  manifest digest, and bounded findings/recommendations; it asks the helper to
  resolve the private terminal receipt, derive, and atomically persist the cohort.
  It accepts no caller member list, metrics, or aggregates and remains denied to
  read-only and Builder subagents.
- `dbsctrctl provider-evaluation-save` and `provider-evaluation` are the helper
  authorities beneath those tools. Save executes under the existing private
  writer lock; ordinary reads never initialize, repair, or migrate state.
- Hermes cron agent jobs own refinement and OpenCode dispatch. Script-only jobs
  under each profile's private scripts directory own deterministic reconciliation
  and completed-worktree maintenance without model tokens.
- Native LaunchAgent labels `dev.dotfiles-ai.dbsctr-spawner` and
  `dev.dotfiles-ai.dbsctr-watchdog` are retired only after one controlled Hermes
  refinement and gateway restart/recovery pass.
- The DBSCTR private ledger owns opportunities, workers, recovery attempts,
  declared scope, pull-request outcomes, captures, and benchmark references. A
  separate mode-`0600` private scheduler SQLite ledger owns reservations,
  per-lens attempts, pass telemetry, sanitized outcome references, and cadence
  state. Launchd and Herdr are advisory.
- The private improvement ledger stores `none`, `autonomous`, or `operator`
  authorization; candidate kind; optional feature measurement plan; canonical
  worker/opportunity-bound readiness and Discovery receipts; and a generated
  implementation report. Claimed P0/P1 require a matching immutable scheduler
  `yield` pass or exact confirmation before Discovery. P2/P3 require promotion.
- The DBSCTR private ledger adds separately versioned
  `provider_evaluation_reports`, `provider_evaluation_members`,
  `provider_evaluation_receipts`, and `provider_evaluation_sources` storage rather
  than reusing host-only `history_reports`. One transaction writes exactly five
  ordered member projections and their report, or none.
- Provider evaluation report schema `1` contains rubric name/version/digest, exact
  harness identity, ordered structured `source_id`/`cycle_id` members, completion
  time, telemetry and gate digests, ordered source capture/page/member digests,
  aggregates, per-field availability, confounders, findings, recommendations, and
  creation time. It contains no account/user role, email, client label, prompt,
  transcript, command argument, error message, URL, credential, or path.
- Rubric version `1` requires exact harness activation identity, exact root-cycle
  correlation, completion time, elapsed time, gate failure count, gate reopening
  count, and remediation-round count. Tool/error/delegation/provider-error/
  approval/retry/token/cost metrics are optional with explicit availability.
- Report identity hashes rubric version, exact harness identity, and ordered
  members. A uniqueness constraint prevents one cycle from appearing in another
  report under the same rubric and harness identity. Repeated save is idempotent;
  a changed payload under the same identity fails closed.
- The distribution-owned save interface accepts rubric identity and bounded
  findings/recommendations plus the final manifest digest, not members or
  aggregates. The typed adapter records a transient terminal receipt keyed by
  that digest from the first schema-v2 response, including single-page responses
  whose continuation state is null. Save completes any unseen pages from the
  immutable captures, validates source order and every
  manifest/page/member digest, derives eligible members and aggregates, and then
  writes under the private lock. Incomplete, expired, changed, or caller-shaped
  evidence fails without persistence.
- Report replay validates the stored payload and member projection without the
  live OpenCode databases or source captures. Backup, restore, semantic integrity,
  and explicit forget include the new report tables transactionally.
- `dbsctrctl review-privacy-epoch` returns one digest derived only from durable
  local forget/tombstone state. The terminal receipt records it at capture
  completion and revalidates it before save without rescanning the OpenCode
  database. Capture `exclusion_digest` remains
  worker-specific self-exclusion identity and never controls report deletion.
- Reports store each source privacy epoch digest. Changed-digest maintenance removes
  every report containing that source and purges affected backups; no-reuse rows
  are removed because source-local suppression prevents the forgotten cycle from
  reappearing. If the source is unavailable, propagation remains pending and is
  reported rather than guessed complete.
- Source-verification rows record only source ID, privacy epoch digest, availability,
  and verification time. Unavailable or older-than-eight-day state quarantines
  related reports at read time; replay never claims privacy currency from an
  expired source check.
- `dbsctr-rnd reset-schedule` is the only halt recovery command; it preserves
  outcome history and cadence while clearing the halt, stale reservations, and
  next-eligible cutoff.
- Scheduler path resolution prefers explicit `DBSCTR_RND_STATE` and
  `DBSCTR_RND_RECEIPTS`, then derives `dbsctr/rnd/dbsctr-rnd.sqlite3` and
  `dbsctr/rnd/receipts` from `DOTFILES_AI_STATE_ROOT`, then retains the local
  machine default. Every caller therefore reaches one authority without copying
  state or depending on caller-specific environment expansion.
- Scheduler state records the current cadence, last
  monthly evaluation, immutable outcome-event cutoff and counters, attempt/event
  identities, halt reason, and next eligible spawn time without private
  provenance. Hermes profile state and Kanban databases are mode-private and
  remain outside the public source.
- Commands use argument vectors and structured JSON. The runner never reads the
  OpenCode database or calls private review helpers directly.
- GitHub tokens stay in the `gh` credential store and enter only a child process
  environment for PR status checks.
- Public templates contain no usernames, home paths, account IDs, credentials,
  private repository names, or traceable review provenance.

### Release-Matched Herdr Skill

After installing the pinned native Herdr release, chezmoi invokes that exact
binary's `herdr --skill` interface and atomically installs the returned skill at
`~/.agents/skills/herdr/SKILL.md`. Version mismatch or malformed skill output
fails closed and preserves the prior file. This avoids maintaining a second,
stale copy of Herdr command syntax in the repository.

## Validation Strategy

| Authority | Scope |
|---|---|
| `pytest` | DBSCTR, OpenCode, R&D runner, Herdr, auth, and public-safety contracts |
| `chezmoi data/cat/apply --dry-run` | Enabled/disabled local data and rendered targets |
| `opencode debug config/agent` | Exact primary IDs, models, permissions, and provider-local routes |
| `python -m py_compile`, `bash -n`, `plutil -lint` | Runner, loader, and LaunchAgents |
| Guest runtime probes | Rootless Podman, GNU Make, exact Compose provider, Docker shim, bounded Keychain forwarding, 1Password denial/success, Vertex hosted reauthentication, and absence of implicit container credentials |
| Runtime probes | LaunchAgent state and exit status, large-session exact recovery, one fresh worker, exact registration, no-op healthy watchdog, and retained Discovery boundary |
| Herdr skill deployment | Pinned binary identity, release-matched `--skill` output, atomic replacement, and preserved prior copy on failure |
| Tailscale probes | Disabled rendering, bounded stdin, client/service health, peer registration, policy-denied unauthorized access, SSH commands, and Herdr detach/reattach from each authorized macOS host |

## Risks And Maintenance

- Atuin volume exports must be taken while the service is stopped because copying
  a live SQLite WAL database is invalid. Only the selected Podman service may be
  the writable authority.
- The selected Atuin workspace is intentionally always-on. Host container VMs,
  sockets, CLIs, and compatibility fallbacks are not maintained.
- Existing guests cannot install system packages through their restricted user.
  Adding a missing managed package requires one exact root repair through the
  host-owned Lima boundary; recreation remains unnecessary and named volumes must
  not be removed.

- Current-user OpenCode workers are not sandboxed; explicit policy and OS
  permissions remain the security boundary.
- Writable mounts intentionally expose their declared client source trees to
  deletion or corruption by VM agents. Unmounted host paths remain inaccessible.
- VM agents may use unrestricted network egress and every credential supplied to
  that VM. Repository-scoped credentials are the normal remote-write boundary.
- Accepted risk `DAI-028-AR1`: every configured workspace shell receives the
  Keychain-backed 1Password service-account token, whose immutable scope includes
  one read-only automation vault and one read/write development vault. Any same-user
  process in an auto-approved guest can read either vault and alter development
  items while the shell lives. On 2026-08-16 the operator explicitly accepted
  write flexibility because read exposure already dominates confidentiality risk;
  the operator owns this integrity-risk decision.
  memory-only forwarding, no argv or disk persistence, bounded validation, and no
  implicit container mapping are compensating controls. Review before service-
  account replacement, vault-scope expansion, or guest auto-approval changes.
- Accepted migration overlap `DAI-028-AR2`: the replaced automation-only service
  account remains active temporarily so in-flight cycles and shells holding its
  token are not interrupted. New shells use the replacement Keychain token. The
  operator owns this overlap and must revoke the old account after active-cycle
  migration, or sooner if its token is exposed; do not extend its vault scope.
- Accepted risk `DAI-007-AR1`: a configured workspace provider credential can
  write every repository authorized by that provider account rather than only
  its intended mounted repository. The operator owns and approved this exception;
  VM isolation, denied sudo, protected read-only mounts, and provider-side
  repository authorization are compensating controls. Review by 2026-08-18 or
  before credential rotation, whichever comes first; replace it with a
  repository-scoped credential when available.
- Sparse VM disks consume host storage on demand and never shrink automatically;
  status and update operations must report host and instance allocation.
- Read-only submodule overlays on virtiofs are trusted only after runtime tests
  prove mount ordering, alternate-path resistance, denied writes, and persistence
  across reboot. Failure blocks auto mode.
- Herdr JSON and OpenCode session metadata may drift; reconciliation fails closed.
- Local identifiers can leak if templates are copied without conversion.
- Tailscale policy, tags, auth keys, and peer identity are external private
  authorities. The operator must use one-off pre-authorized tagged keys, preserve
  least-privilege SSH rules, revoke bootstrap credentials, and remove peers
  explicitly when retiring a workspace.
- The pinned static client requires a maintained upstream archive. Upgrade the
  version and checksum through an affected-scope cycle before support or security
  posture requires it; disabling the feature prevents new enrollment but does
  not uninstall or disconnect an existing peer.
- Disabling scheduling must preserve OpenCode sessions, ledger records, worktrees,
  claims, and pull requests.
- OpenCode config is loaded once; agent-ID changes require an OpenCode restart.
- Exact host shell replication is unsupported because workstation-only package,
  credential, and macOS path integrations do not belong inside isolated guests.
- Retirement removes Hermes jobs, gateway, executable, credentials, and runtime
  data only under this cycle's explicit destructive authorization.

**Portable security skills:** the [security-skills contract](features/security-skills.md)
owns a pinned, licensed, selectively adapted shared skill profile and DBSCTR routing.
The `security-toolkit` inventory distinguishes source bundles, live discovery,
provider/scanner prerequisites and validated audit coverage. Updates use complete
source review and exact-target isolated/host application; no scanner, provider
permission or audit starts as an installation side effect.
Its optional ASVS specialist reviews selected chapters and reports requirement
coverage under the existing coordinator; incomplete evidence is not compliance.
Current operator activation policy applies, with specialist selection delegated
to DBSCTR only while DBSCTR is active.

**Portable specialists:** the [original Python feature](../dbsctr_v3_lifecycle/features/python-specialists.md)
and [platform/language expansion](../dbsctr_v3_lifecycle/features/platform-specialists.md)
own conditional routing and evidence boundaries for the reviewed Python, shell,
host, container, Kubernetes, cloud/IaC, Django, Mojo, marimo, Chezmoi, PyInfra and
Python/Rust guidance. Distribution owns
complete shared-skill projection, source pins, retained licenses, documented
adaptations and exact-target deployment. Small entrypoints load supporting detail
only when relevant. Project tools and CI remain project-owned; installation does
not execute examples, install target tools or grant operational authority.

**Python repository audit:** `python-audit` composes the six existing Python
specialists and QA into a report-only assessment with explicit coverage, evidence
and ordered refactor batches. Distribution installs its complete wrapper/resources
through exact targets; installing the entrypoint does not start a target audit.

**Optional integration coordination:** the
[rollout contract](features/integration-coordinator-rollout.md) distributes one
shared lifecycle coordinator with repository/task policy, compatible installed
generations and separately enrolled hosted authority. Shared defaults remain off.
Source delivery, managed installation and live activation are distinct claims.
The [runtime amendment](../dbsctr_v3_lifecycle/features/integration-runtime-adapters.md)
now consolidates compatible schema-2 policy source with lifecycle/native adapters.
The operator authorizes target rollout; a clean reviewed generation, explicit
credential delegation and actual native qualification still precede enablement.
Existing validation, platform and credential owners retain their boundaries.


## Native CI summary portability

[Linux CI summary verification](features/linux-ci-summary.md) separates artifact
verification from native macOS test execution. The source slice qualifies the
existing verifier on Linux while preserving worker platforms, matrix, evidence
and required checks. Partition balance and repeated setup remain later slices.
