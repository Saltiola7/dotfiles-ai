# Shell Auth Startup

**RRW-002 successor Discovery:** Initiative `rhel-remote-workspace`, slice
`rrw-002-rhel-user-runtime`, approves RHEL 10 x86_64 for the standalone remote
successor only. This is not implementation or deployment evidence. Readiness,
gate applicability/results, and release qualification remain pending coordinator
authority and primary verification; prior completion and RWUE checks remain
history for their recorded cycles and platforms.

## OpenCode capture uncertainty

The [guarded maintenance contract](../dotfiles_ai_distribution/features/opencode-safe-maintenance.md)
extends the existing capture owner with schema 3. Reads remain compatible with
v1/v2; capture writes pane-unique entries that may share a session ID. Missing
observed mappings, conflicting occupants and malformed/unavailable observations
retain the old identity as uncertain. Existing explicit pending intent is retained;
seeing the same session in another pane does not prove that intent was moved.
Uncertain entries cannot be automatically cleared, converted to pending or launched
by startup restore. Exact route evidence comes from the separately managed V2
observer and maintenance checkpoints; the legacy native/argv identity remains a
limited observation. Short `-s` launch arguments are recognized. Startup pacing,
V2 database admission and the separately qualified legacy launch policy remain.
This is source behavior awaiting separate deployment, not a live watcher change.


## Versioned probe-only update boundary

HERDR-ABSOLUTE-PROGRAM-SOURCE prepares app build `3` / version `1.0.2`.
The bundle identifier, signing requirement, home-relative canonical app location,
health schema and host compatibility version remain unchanged. Existing private
TOML selects development/state/worktree/cache roots independently; see the
[portable path map](../../../README.md#choose-your-storage-paths). These settings
do not change macOS's signed-app registration location or authorize data moves.

The bundled agent uses native `Program`, injected before signing as the absolute
canonical executable path. The source plist's `__HERDR_HOST_EXECUTABLE__` marker is
never a runtime path. This avoids `BundleProgram`'s relative executable-resolution
route while retaining SMAppService, the same agent/Mach-service identities, sealed
configuration, and all existing provenance, signature and admission guards. It
does not make the app relocatable; its canonical home-relative location remains
required. State/development roots remain independently configurable.

Given an updated signed bundle, a separately approved deployment must verify the
canonical executable vnode of the live native agent, its strict signed app, and a
fresh doctor response with `probe_responsibility=registered_agent`. The displayed BTM URLs are not
executable-resolution authority: healthy native controls can display the same
nonexistent-home prefix as a failing app. An enabled child, a displayed URL or a
LaunchServices default alone cannot qualify readiness. Missing native execution or
unhealthy registered UUID/sentinel/write proof leaves cutover unready. Preserve
failures; do not create home aliases, reset background items, edit databases or
restart unrelated processes to manufacture a pass.

Given an existing app, new candidates are retained under user-owned mode-0700
`~/Applications/.herdr-host-staging.noindex/`; never overwrite the canonical app
or earlier candidates. Reject aliased, unsafe or cross-filesystem staging instead
of chmod, migration or copy fallback. Existing top-level pending apps stay in place;
the builder does not register candidate metadata or claim indexing is impossible.

The version/path update is a source repair candidate, not proof of production
recovery or an explanation of macOS internals. Fresh native execution and
registered volume health, exact conversations, ownership and rollback remain
mandatory after a separately approved trial. Source and isolated fixture success
never supersede failed live evidence.

## Volume-probe diagnostic contract

HERDR-PROBE-DIAGNOSTICS adds optional `probe_diagnostic` to existing schema-1
health, without changing admission or granting deployment authority. Older
records without it remain readable. Given a failed volume-identity query, the
registered probe records only the bounded classifications below; a successful
fresh probe clears them. Diagnostic metadata never substitutes for exact UUID,
sentinel and read/write proof, and cannot make unhealthy state healthy.

| Field | Allowed values |
|---|---|
| `operation` | `volume_device`, `volume_launch`, `volume_timeout`, `volume_exit`, `volume_signal`, `volume_plist`, `volume_uuid` |
| `status` | Omitted for device/launch/timeout; exit status 1–255; signal 1–127; zero for plist/UUID failure after successful command exit |
| `stdout_class` | `empty`, `property_list`, `other` |
| `stderr_class` | `empty`, `permission`, `unavailable`, `other` |

Given untrusted command output, no raw text, path, credential, argument, or
property-list value enters the diagnostic. Stderr classification reads at most
4096 bytes; plist parsing is limited to 65536 bytes. Given malformed enum/status
metadata, health loading refuses. Existing errno/error-category semantics and
fail-closed process-preservation behavior remain authoritative. Source/native
fixture success does not diagnose a deployed probe or qualify live cutover.
Any signed bundle replacement, registration, permission or service change needs
its separate reviewed identity/rollback plan and explicit approval.

## Signed Host replacement-volume repair evidence

SSD-HOST-VOLUME-REPAIR completed the approved one-time signed-bundle promotion
and native unregister/register sequence. Fresh registered-host probe and doctor
checks verify the configured replacement volume; ownership remains probe-only.
The existing Herdr server PID and all 75 pane/terminal/session mappings survived.
The exact old signed bundle, old-volume health record, journal and failed attempts
remain in private retained evidence. No permanent promotion command was installed.
The unfinished managed-helper cycle remains separately preserved, not completed
by this operation. See OPERATION.md for the bounded repair and retention result.

**Standalone routing correction:** HERDR-STATE-ROOT-RECOVERY implements the
[central-state fallback contract](../../initiatives/gpt6-herdr-recovery/state-root-recovery.md).
Recovery invoked by a supervisor without XDG_DATA_HOME selects the configured
central database. Explicit overrides remain supported; no legacy fallback or
data migration is introduced. Live deployment remains separately verified.

## macOS Upgrade Maintenance Evidence

MACOS27-RUNTIME-MAINTENANCE implements the
[approved native-identity and workload correction](../../initiatives/gpt6-herdr-recovery/maintenance.md).
Capture and restoration observation share native/argv identity validation; a
verified OpenCode process remains recognizable when companion processes have
unavailable argv. A wholly incomplete inventory still preserves existing intent.
The eighty-session qualification supersedes the earlier thirty-session target,
and total paced admission is now ten minutes while stalled admission remains
twenty seconds. Managed Herdr source pins select 0.9.1/protocol 22; installation
and exact live restoration remain separate operation evidence.

## Pacing handover and cancellation contract

The paced start takes one in-process `flock` on the shared native startup
lock file and holds it until the handover: the descriptor closes at `exec`,
so no later start is admitted before the earlier session has been handed
over. The lock file stays in place, the `flock` is the only arbiter, and a
start that finds the path no longer names its open lock queues again. A
start that finds a handover recorded within the last minute, or a record
ahead of the clock, waits six seconds from its own admission; with an older
or missing record it hands over at once. The lock file is never written.
Given SIGINT, SIGTERM, SIGHUP or SIGQUIT arriving after lock creation but
before acquisition returns, cancellation is deferred until the helper
records whether it owns the lock. The helper releases its own lock
before returning the signal exit status and never removes or rewrites the
lock file, so another owner's lock remains intact. The queue deadlines and
the exec argument boundary are unchanged. macOS is not supported and its
`shlock` path is removed. This source change does not activate the helper
or restart existing sessions.

## Session Recovery Repair Evidence

HARNESS-HERDR-INDEPENDENCE implements the
[approved launcher/recovery boundary](../../initiatives/ssd-toolchain-recovery/HARNESS-HERDR-INDEPENDENCE.md).
Ordinary OpenCode commands no longer consult Herdr Host or invoke recovery pacing.
Explicit restore invokes the existing paced-start helper before the wrapper,
retaining state-root routing and exact session arguments. This supersedes the
wrapper-owned pacing described below; native storage/service admission remains
unchanged. Source qualification alone is not deployment evidence.

HERDR-SESSION-RECOVERY implements the
[approved paced-start and pending-entry contract](../../initiatives/gpt6-herdr-recovery/recovery.md).
The wrapper delegates paced launches through the existing Python recovery helper,
which holds one native `flock` until the handover and keeps the exec argument
boundary. The
helper uses monotonic queue deadlines and schema-2 pending/observed recovery
entries under one capture/restore lock. This supersedes the older fixed-budget
startup and schema-1 capture behavior described in historical cycle sections.
Source/fixture qualification does not constitute installed or live restart proof.
The operator's no-restart hold remains in effect.

**Status:** AUTH-016 probe-only host is signed, installed, registered, FDA-approved,
and healthy; AUTH-014 remains deployed and authoritative. Activation and restart
have not been performed.

## Engineering Profile

### Defaults

| Field | Value |
|---|---|
| Deliverable | Managed shell startup, bounded 1Password loading, Keychain-backed Herdr authentication, durable Herdr host identity, external-volume health handling, native Herdr installation, exact OpenCode/Codex recovery, and status-bar polling contracts |
| Languages/frameworks | Bash, Zsh, C, Swift, ServiceManagement, Go templates, app bundles, launchd plists, and Markdown |
| Applicable modules | Security |
| Runtime/platform support | Interactive macOS shells, SSH, Herdr panes, macOS Aqua, SMAppService, Full Disk Access, OpenCode, Codex CLI, managed Fedora Lima guests, intended RHEL 10 x86_64 remote successor with release qualification pending, chezmoi, 1Password CLI, Keychain, and Linux runtime-local authentication |
| Public compatibility | Shell startup remains non-blocking; optional authentication does not become a startup dependency |
| Trust/data classification | Public configuration and private credentials; tokens remain in environment, Keychain, cache, or 1Password and never enter Git or logs. Authoritative OpenCode state remains on the configured external volume; internal health metadata contains no prompt or session content. |
| Operational owner | Dotfiles owner maintains shell, Keychain, 1Password, and Herdr startup compatibility |
| Release/deployment | No public release; managed configuration builds and signs a local app bundle, registers its agent explicitly, and deploys through reviewed chezmoi apply |
| Maintenance/retirement | Rotate or revoke credentials externally; document signing-certificate provisioning and rotation; upgrade native Herdr through reviewed version and checksum pins; preserve bounded failure and explicit Herdr ownership handoff |

### RRW-002 RHEL Successor Override — Discovery Only

| Field | Value |
|---|---|
| Risk | Elevated: SSH startup and per-user authentication on a shared remote host |
| Delivery intent | Normal PR approval without admin bypass; disposable UBI10 userland proof, with actual RHEL qualification and private rollout separate |
| Scope | RHEL 10 x86_64 nonblocking shell, explicit per-user login, runtime-local stores, and local-only Atuin with history preserved |
| Overrides | Both users supported; no owner/peer credential copying; colleague readiness unverified until independently exercised |

Given either RHEL remote user opens a shell, startup invokes no `op`, OpenAI,
Vertex, Codex, Atuin, or network authentication. Explicit login occurs only in
that user's interactive session and never copies macOS/peer tokens, uses Keychain,
or creates a shared token cache. Remote Atuin neither signs in nor syncs; update
and rollback preserve existing history. Missing authentication remains
`auth_pending`, distinct from retryable structural failure, and never blocks SSH.

Given bootstrap fails, root-cause investigation preserves safe output and the
retryable failure rather than asserting a known cause without evidence. The
[distribution runtime contract](../dotfiles_ai_distribution/features/remote-user-rollout-runtime.md)
owns those diagnostics and state semantics; no new secret-bearing log is added.

Given `registry.access.redhat.com/ubi10/ubi` smoke succeeds, it proves userland
only, not full RHEL VM, SELinux, rootless Podman, systemd, or IAP behavior. The
standalone remote client is IAP-only; unrelated macOS/Fedora Lima Tailscale and
the existing macOS credential/recovery diagrams remain unchanged. Tools remain
user-local; optional UBI10 Toolbx adds no new containerized toolchain.

### Historical RWUE-002 Remote Workspace Override

The predecessor contract below retains its CentOS scope, not RHEL acceptance.

| Field | Value |
|---|---|
| Risk | Elevated: changes SSH shell startup and interactive authentication behavior on a shared remote host |
| Delivery intent | Draft pull request; disposable CentOS proof before separately approved two-user deployment |
| Scope | Nonblocking remote shell, interactive per-user 1Password login, runtime-local provider stores, and credential-free render/startup |
| Overrides | Linux remote sessions never use macOS Keychain or copied service tokens; missing authentication reports `auth_pending` and preserves the shell |

On CentOS remote workspaces, shell startup never invokes `op`, OpenAI, Vertex,
Codex, Atuin, or network authentication. A user explicitly starts each login in
their own interactive session. Missing, expired, or failed authentication is
bounded and retryable, never copied from macOS or another user, and never blocks
SSH or creates a shared token cache. Machine-local TOML contains identifiers and
endpoints only.

### AUTH-011 Delivered Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes ownership handoff for a persistent credential-aware Herdr server |
| Delivery intent | Deployed to the local macOS Aqua session after targeted validation |
| Scope | Structured running-state detection, unmanaged-server refusal, bounded managed shutdown, and retryable chezmoi handoff |
| Overrides | Never stop an unmanaged server; never expose credentials; a blocked handoff remains retryable |

### AUTH-014 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes the responsible executable at a macOS removable-volume privacy boundary |
| Delivery intent | Draft pull request plus approved local deployment and managed server restart |
| Scope | Native responsibility supervisor, reviewed local build, LaunchAgent ancestry, signal propagation, and TCC-aware operation |
| Overrides | Preserve live handoff, state-root validation, exact-session recovery, and all active pane processes until an approved restart |

### AUTH-016 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: replaces the privacy identity responsible for persistent Herdr and OpenCode access to an external volume |
| Delivery intent | Merge reviewed implementation, install it locally, and activate it only during an explicitly approved maintenance restart |
| Scope | Stable signed app identity, SMAppService registration, Full Disk Access setup, exact-volume health checks, degraded-mode circuit breaking, recovery, diagnostics, migration, and rollback |
| Overrides | Keep all authoritative OpenCode state on `/Volumes/ext`; never restart panes or Herdr automatically; never edit the TCC database; fail closed on a missing or substituted volume; retain the AUTH-014 supervisor until the replacement completes its rollback window |

## Domain

Bounded context: shell authentication startup for interactive panes, agents, and
status-bar plugins. Managed Codex state and recovery behavior is specified in
[`codex-cli.md`](codex-cli.md).

Entities:
- `LoginShell`: shell started by terminal, Herdr pane, or SSH.
- `SecretLoader`: sourceable `secret` command that exports credentials into current shell.
- `OnePasswordCommand`: `op` CLI command that can require app integration or biometric approval.
- `TemplateRenderer`: chezmoi render path that must not require live 1Password access.
- `HerdrPane`: restored or newly opened Herdr pane with `HERDR_ENV` set.
- `HerdrServer`: persistent pane owner launched in the macOS Aqua bootstrap context.
- `HerdrResponsibilitySupervisor`: native process launched directly by launchd so macOS attributes removable-volume access to a user-grantable executable while the handoff-aware shell owner remains its child.
- `HerdrHostApplication`: managed macOS app bundle that supplies the stable privacy identity, registers the bundled Herdr agent, exposes health diagnostics, and owns the external-volume access boundary.
- `StableSigningIdentity`: machine-local code-signing identity used consistently for the host bundle and nested executables so their designated requirement survives rebuilds.
- `ExternalVolumeHealthController`: host component that validates the expected volume, detects access degradation, blocks unsafe new work, and confirms recovery without restarting active processes.
- `NativeHerdrRelease`: reviewed macOS Herdr version, protocol, asset URL, and SHA-256 pin installed under `~/.local/bin`.
- `OpenCodeSession`: persisted OpenCode identity resumed in its recorded `HerdrPane`.
- `CodexSession`: supported Codex thread identity resumed in its recorded `HerdrPane` without reading private storage.
- `CodexHome`: managed CLI state root distinct from desktop `~/.codex` and every guest runtime.
- `ClockifyPoller`: SketchyBar plugin that checks current Clockify timer.

Value objects:
- `CachedClockifyApiKey`: local API key file used by the poller.
- `OnePasswordSessionCache`: local token cache under `~/.cache/op/session`.
- `OnePasswordServiceAccountToken`: per-session token injected into SSH/Herdr environments as `OP_SERVICE_ACCOUNT_TOKEN`.
- `MacOSKeychainServiceToken`: local login-Keychain item that stores `OnePasswordServiceAccountToken` for Herdr panes.
- `ShellSecretsItem`: consolidated 1Password item containing every secret required by `SecretLoader`.
- `ShellSecretsVault`: non-Personal 1Password vault (`Automation`) containing `ShellSecretsItem` for service-account access.
- `InjectedSecretBundle`: JSON document produced by the `ShellSecretsItem` fetch.
- `OnePasswordItemId`: stable item UUID used to fetch a secret item without title search.
- `ProjectedSecretSet`: validated JSON object containing every scalar secret and file payload needed by the shell.
- `CommandTimeout`: maximum wall time for external auth calls.
- `ExternalVolumeIdentity`: configured volume UUID plus a managed sentinel that distinguishes the intended state volume from another filesystem mounted at the same path.
- `ExternalVolumeHealthStatus`: non-authoritative internal record containing state, timestamps, errno class, and volume identity but no OpenCode session, prompt, or database content.

Events:
- `LoginShellStarted`
- `SecretLoadRequested`
- `OnePasswordCommandTimedOut`
- `HerdrPaneRestored`
- `OpenCodeSessionResumed`
- `CodexSessionCaptured`
- `CodexSessionResumed`
- `NativeHerdrReleaseApplied`
- `HerdrLiveHandoffCompleted`
- `HerdrResponsibilityChanged`
- `HerdrHostIdentityProvisioned`
- `ExternalVolumeAccessDegraded`
- `ExternalVolumeAccessRecovered`
- `ClockifyPollSkipped`

Glossary:
- **Startup-safe**: shell/profile path must not block on interactive auth or network credentials.
- **Fail-fast**: auth command exits with an error after a bounded timeout.
- **Poll loop**: recurring SketchyBar script execution driven by `update_freq`.
- **Full Disk Access (FDA)**: the macOS Privacy & Security permission the operator grants to the responsible Herdr host application. It is necessary for the durable design but is never granted or inferred by managed code.

## Visual Evidence

| Concern | Decision | Review question | Canonical source | Owner/change trigger |
|---|---|---|---|---|
| Boundary | required: authentication decision flow and Herdr responsibility chain | Which executable owns authentication and removable-volume policy decisions? | Domain, HerdrServer scenarios, and contracts | Shell-auth owner; authentication or process-ancestry changes |
| Interaction | required: authentication decision flow and OpenCode restore sequence | In what order are authentication sources and restored OpenCode sessions started? | Behavior Scenarios | Shell-auth owner; precedence, restore order, or failure changes |
| State | required: authentication decision flow and external-volume health state | Where must loading fail instead of prompting, and when must new OpenCode work be circuit-broken without restarting existing processes? | OnePasswordSessionCache and ExternalVolumeHealthController invariants | Shell-auth owner; session-state or volume-health changes |
| Data/trust | required: authentication decision flow and health-record boundary | Where can a service-account token originate, and what minimal health evidence may remain on the internal disk? | SecretLoader, Keychain, and ExternalVolumeHealthStatus contracts | Shell-auth owner; credential-source or health-data changes |
| Schema | not_applicable: projected JSON and optional health diagnostics are fully defined by field/validation contracts; no entity relationship changes | - | SecretLoader invariants and Volume-probe diagnostic contract | Shell-auth owner |
| Dependency/deployment | required: signed host installation and native upgrade decision table | How does chezmoi replace the privacy identity without terminating pane processes or losing rollback? | HerdrHostApplication and HerdrServer scenarios and contracts | Shell-auth owner; signing identity, registration, release pin, or launchd ownership changes |
| Quantitative | not_applicable: timeouts are fixed safety bounds, not comparative evidence | - | CommandTimeout contract | Shell-auth owner |

V3.35 adds the missing profile and completion ledger without changing credential
precedence or the authentication boundary. The existing decision flow and Text
Equivalent remain current.

The following diagnostic boundary answers what failed native output may enter
health. Canonical source: Volume-probe diagnostic contract; owner: shell-auth
maintainer; update whenever diagnostic fields, classifications or sinks change.

```mermaid
flowchart LR
    accTitle: Volume-probe diagnostic privacy boundary
    accDescr: Native disk metadata output is untrusted. The probe emits only fixed enum classifications and bounded numeric status into private health. Raw output, arguments and secrets are not persisted. Existing health admission remains separate and unchanged.
    N[Untrusted native command outcome] --> C[Bounded classification]
    C --> E[Fixed enum labels and bounded status]
    E --> H[Private health and native doctor response]
    N --> D[Raw output and arguments excluded from health]
```

**Text Equivalent:** Native command outcomes cross into private health only as
fixed enum labels and bounded numeric status. Raw output, command arguments,
paths and credentials are excluded. Existing admission still requires exact
UUID, sentinel and successful read/write checks; diagnostics grant no authority.

```mermaid
flowchart TD
    accTitle: Shell secret authentication decision flow
    accDescr: Startup never loads secrets. An explicit secret request prefers a valid environment service token, then permits Keychain only in Herdr, permits a valid cache or biometric mint only in an interactive local shell, and fails fast in SSH or noninteractive contexts without valid credentials.
    S[Login shell starts] -->|Never auto-load| N[Startup completes]
    N -->|Explicit secret request| E{Valid service token in environment?}
    E -->|Yes| F[Fetch one secret item]
    E -->|No| H{Herdr pane?}
    H -->|Yes| K{Valid Keychain service token?}
    K -->|Yes| F
    K -->|No| X[Fail fast without biometric signin]
    H -->|No| C{Valid cached session?}
    C -->|Yes| F
    C -->|No| T{Interactive local TTY?}
    T -->|Yes| M[Mint one bounded session]
    M --> F
    T -->|No| X
    F --> P[Validate complete projected secret set]
    P -->|Complete| O[Export values and materialize files]
    P -->|Missing or invalid| X
```

**Text Equivalent:** Shell startup never loads secrets. An explicit request first
uses a valid environment service token. A Herdr pane may then use only a valid
Keychain service token and otherwise fails without biometric sign-in. Other
shells may use a valid cache; only an interactive local TTY may mint a new bounded
session. SSH and noninteractive contexts without valid credentials fail fast.
One grouped fetch succeeds only after the complete projected secret set validates.

### Signed host installation and native upgrade decisions

| Scope and guard | Ordered action | Failure or hold |
|---|---|---|
| Host: reviewed sources and explicitly provisioned identity | Build the app and bundled agent; bind canonical `Program`; sign nested code before the outer bundle | Preserve the current server and rollback |
| Host: strict signatures and stable designated requirement verified | Register through SMAppService; operator decides Login Items and FDA consent | No consent substitution or activation |
| Host: consent available | Verify live canonical executable identity and fresh registered exact-volume health | Retain failures and rollback; displayed BTM paths cannot qualify execution |
| Host: all prior gates passed | Require separately approved maintenance activation before assuming responsibility | No approval means keep current server and AUTH-014 rollback |
| Native Herdr: release pin changed | Download and verify SHA-256 independently of Host activation | Reject unverified bytes |
| Native Herdr: no server running | Install native executable | Retain recoverable prior executable |
| Native Herdr: server running and handoff capable | Install atomically and request native live handoff | Unsupported handoff fails without replacement or stop; failed response restores prior executable and keeps old server |
| Native Herdr: replacement responds and managed supervisor/owner are active | Owner remains alive for replacement | Without managed ownership, defer LaunchAgent reload until the next natural start |

**Text Equivalent:** An operator explicitly provisions the documented local
signing identity. Chezmoi builds the app bundle and nested agent, signs nested
code before the outer bundle, verifies both the strict signature and stable
designated requirement, and asks the app to register its agent through
SMAppService. The operator grants the visible Login Items and Full Disk Access
permissions. The live executable must match the signed canonical app; missing or
failed native identity proof retains the current server and rollback without
activation. Displayed BTM paths do not establish that proof.
Installation does not disturb the current server. During an
approved maintenance window, the signed host validates the exact external
volume before assuming responsibility; failed activation retains the AUTH-014
supervisor as rollback. Chezmoi separately downloads and verifies a changed
native Herdr asset. With no running server it installs directly. A compatible
running server receives an atomic replacement and live-handoff request.
Unsupported or failed handoff never triggers a stop and restores the prior
executable where present.

```mermaid
stateDiagram-v2
    accTitle: External-volume health and recovery states
    accDescr: The Herdr host starts by validating the expected volume identity and read-write access. A healthy host permits new work. Permission errors enter a degraded state that blocks new starts and capture writes but leaves all existing processes untouched. Bounded probes can restore health only after the exact volume and read-write checks pass. A missing, unavailable, or substituted volume remains failed closed.
    [*] --> Starting
    Starting --> Healthy: expected UUID, sentinel, and read-write probe pass
    Starting --> DegradedPermission: EPERM or EACCES
    Starting --> DegradedUnavailable: missing, I/O failure, or wrong identity
    Healthy --> DegradedPermission: permission probe fails
    Healthy --> DegradedUnavailable: volume identity or availability fails
    DegradedPermission --> Recovering: bounded retry begins
    DegradedUnavailable --> Recovering: bounded retry begins
    Recovering --> Healthy: exact identity and read-write probe pass
    Recovering --> DegradedPermission: permission denial remains
    Recovering --> DegradedUnavailable: unavailable or wrong identity remains
```

**Text Equivalent:** The host begins in `Starting` and becomes `Healthy` only
after the configured volume UUID, sentinel, and atomic read/write probe pass.
`EPERM` or `EACCES` moves it to `DegradedPermission`; a missing volume, I/O
failure, or identity mismatch moves it to `DegradedUnavailable`. Either degraded
state blocks new OpenCode starts, restores, and capture writes while leaving all
existing Herdr panes and processes untouched. Bounded probes enter `Recovering`.
Only the exact volume plus a successful read/write probe returns the host to
`Healthy`; otherwise it remains failed closed. Recovery never restarts Herdr or
OpenCode automatically.

```mermaid
sequenceDiagram
    accTitle: Paced OpenCode session restoration
    accDescr: Herdr restores each recorded OpenCode session through the managed wrapper. The wrapper adds automatic permission approval, takes a stale-safe lock, waits until five seconds after the previous session start, records the new start, and launches the exact session. A failed entry does not prevent the manifest watcher from starting.
    participant H as Herdr owner
    participant R as Restore helper
    participant W as Managed OpenCode wrapper
    participant O as OpenCode
    H->>R: Restore recorded pane/session entries
    loop Each valid unoccupied entry
        R->>W: opencode --session exact-id --auto
        W->>W: Acquire stale-safe startup lock
        W->>W: Wait for five-second spacing
        W->>O: Launch exact session with one --auto
        R->>R: Verify pane reports exact session
    end
    R-->>H: Success or actionable partial failure
    H->>R: Start manifest watcher regardless
```

**Text Equivalent:** The Herdr owner asks the restore helper to process valid,
unoccupied manifest entries. Each entry invokes the managed wrapper with its
exact session ID and automatic permission approval. The wrapper uses a stale-safe
lock and a shared timestamp so session starts occur at least five seconds apart,
then OpenCode starts. The helper verifies the exact pane/session identity. Any
entry failure remains actionable but does not prevent the owner from starting
the manifest watcher.

## Behavior Scenarios

### Feature: Startup-safe Herdr panes

**Scenario: Restored Herdr pane starts without auth fanout**
- Given many `HerdrPane` instances are restored at once
- When each `LoginShell` starts
- Then no `SecretLoader` runs automatically
- And no `OnePasswordCommand` runs from shell startup

**Scenario: Herdr resumes OpenCode sessions without a startup stampede**
- Given multiple recorded `OpenCodeSession` identities require restoration
- When the managed restore helper starts them
- Then each exact identity starts in its recorded `HerdrPane`
- And starts are serialized at least five seconds apart
- And each OpenCode process receives exactly one `--auto` flag
- And a non-Herdr OpenCode invocation receives no implicit permission flag or delay
- And a failed restore entry does not prevent manifest capture from continuing

**Scenario: Herdr server starts in the GUI security context**
- Given the user has an active Aqua login session
- When the managed `HerdrServer` starts
- Then launchd runs it with `LimitLoadToSessionType=Aqua`
- And no credential is stored in its plist or environment configuration
- And restored `HerdrPane` processes can request the login-Keychain service token

**Scenario: Herdr panes access a configured external state root**
- Given the managed state root and project directories are on a removable macOS volume
- And the operator has allowed removable-volume access for `HerdrResponsibilitySupervisor`
- When launchd starts the managed `HerdrServer`
- Then launchd executes `HerdrResponsibilitySupervisor` as its direct program
- And the supervisor starts the state-root guard and handoff-aware owner as children
- And new `HerdrPane` shells inherit the supervisor's responsible process identity
- And Herdr and pane processes can traverse the configured external volume

**Scenario: Durable Herdr host identity is registered without disturbing active panes**
- Given the operator has explicitly provisioned the configured `StableSigningIdentity`
- And AUTH-014 currently owns a live `HerdrServer`
- When chezmoi builds and installs `HerdrHostApplication`
- Then its executable and outer bundle are signed with that identity
- And strict signature and designated-requirement checks pass
- And the build initializes only a `probe_only` ownership record
- When the operator separately runs `herdr-host register`
- Then the distinct bundled agent is registered through SMAppService and remains `probe_only`
- And the active Herdr server and every pane remain untouched until a separately approved activation

**Scenario: External-volume permission becomes degraded**
- Given `HerdrHostApplication` is healthy and the expected external volume is mounted
- When its access probe receives `EPERM` or `EACCES`
- Then `ExternalVolumeHealthController` records `degraded_permission` internally without prompt or session content
- And it blocks new OpenCode starts, session restores, and manifest writes with an actionable macOS permission diagnostic
- And it emits at most one operator notification for the incident
- And it leaves the Herdr server, OpenCode processes, and panes untouched
- And it never edits the TCC database or requests an automatic restart

**Scenario: External-volume access recovers without process restart**
- Given `ExternalVolumeHealthController` is degraded
- When a bounded recovery probe confirms the expected volume UUID, sentinel, and read/write access
- Then it records `healthy` and resumes new starts, restores, and capture writes
- And it does not restart Herdr, OpenCode, or any pane
- And a previously failed user prompt remains explicitly retryable by the user

**Scenario: Another filesystem appears at the configured mount path**
- Given `ExternalVolumeHealthController` expects a configured volume UUID and sentinel
- When a different filesystem is mounted at the same path
- Then health remains `degraded_unavailable`
- And no state, probe artifact, or recovery metadata is written to that filesystem
- And the operator receives an identity-mismatch diagnostic

**Scenario: Native responsibility supervisor stops**
- Given `HerdrResponsibilitySupervisor` has started the managed owner
- When launchd sends termination to the supervisor
- Then the supervisor forwards termination to the managed owner
- And it waits for the owner and returns the owner's exit status

**Scenario: Unmanaged Herdr server blocks managed handoff**
- Given an unmanaged `HerdrServer` owns the Herdr socket
- And the managed Aqua LaunchAgent is not loaded
- When chezmoi applies the managed `HerdrServer`
- Then deployment fails without stopping the unmanaged server
- And the handoff remains pending for a retry after the operator stops the server
- And server ownership is determined from structured Herdr status rather than command exit status

**Scenario: Chezmoi installs the pinned native Herdr release**
- Given no native `HerdrServer` executable exists at the configured path
- And no `HerdrServer` is running
- When chezmoi applies `NativeHerdrRelease`
- Then it downloads the pinned asset
- And it verifies the pinned SHA-256 before installation
- And the installed executable reports the pinned version

**Scenario: Chezmoi upgrades a running Herdr server**
- Given a live-handoff-capable `HerdrServer` owns pane processes
- And `NativeHerdrRelease` pins a different version or protocol
- When chezmoi applies the release pin
- Then it installs the verified native executable atomically
- And it requests live handoff with the pinned version and protocol
- And it never requests a normal server stop
- And the replacement server retains the pane processes
- And a managed owner remains alive while the replacement serves them

**Scenario: Managed Herdr owner observes a transient probe failure**
- Given the Aqua LaunchAgent owns a live `HerdrServer`
- When fewer than five consecutive structured health probes fail
- Then the owner remains active and does not terminate the server coalition
- And an unexpected server disappearance exits as failure so launchd restarts it

**Scenario: Native Herdr live handoff fails**
- Given a live `HerdrServer` owns pane processes
- When the pinned replacement cannot complete live handoff
- Then chezmoi leaves the old server running
- And it restores the previous native executable when one existed
- And deployment fails without invoking a stop fallback

**Scenario: Active Herdr defers LaunchAgent reconciliation**
- Given any `HerdrServer` is running when chezmoi reconciles the Aqua LaunchAgent
- When the managed plist, responsibility supervisor, or owner wrapper changed
- Then deployment does not boot out the LaunchAgent
- And managed ownership resumes at the next natural login or reboot

**Scenario: Herdr panes do not inherit OpenCode XDG state**
- Given centralized OpenCode state is configured on an external drive
- When launchd starts the managed `HerdrServer`
- Then the server environment contains the explicit state, DBSCTR, and Hermes roots
- And it does not contain `XDG_DATA_HOME` or `XDG_STATE_HOME`
- And the managed OpenCode wrapper still routes OpenCode data and state to the external drive
- And an active server is not restarted merely to adopt the corrected environment

### Feature: Fail-fast secret loading

**Scenario: OnePassword command hangs**
- Given `SecretLoadRequested` runs while `OnePasswordCommand` is wedged
- When an `op read` or session probe exceeds `CommandTimeout`
- Then `SecretLoader` fails fast
- And partial credential state is cleaned up

**Scenario: Secrets are loaded from one consolidated item**
- Given `SecretLoadRequested` runs with a valid 1Password session
- When `SecretLoader` resolves required secrets
- Then it fetches exactly one `ShellSecretsItem` by `OnePasswordItemId`
- And it projects them into one `ProjectedSecretSet`
- And it exports all required environment variables
- And it materializes required credential files
- And missing required values fail the whole load

**Scenario: SSH session uses injected service account token**
- Given `SecretLoadRequested` runs in an SSH `LoginShell`
- And `OnePasswordServiceAccountToken` is present in the environment
- When the token passes the session validity probe
- Then `SecretLoader` uses that token for the `ShellSecretsItem` fetch
- And no biometric session mint is attempted
- And no `OnePasswordSessionCache` is written

**Scenario: Herdr session uses Keychain-backed service account token**
- Given `SecretLoadRequested` runs in a `HerdrPane`
- And no `OnePasswordServiceAccountToken` is present in the environment
- And a `MacOSKeychainServiceToken` exists
- When the token passes the session validity probe
- Then `SecretLoader` uses that token for the `ShellSecretsItem` fetch
- And no biometric or delegated `op signin` is attempted
- And no `OnePasswordSessionCache` is read or written
- And the `ShellSecretsItem` fetch specifies `ShellSecretsVault`
- And `SecretLoader` sources sibling `op-session` directly instead of using shell command lookup

**Scenario: Herdr session reads Keychain with shell noclobber enabled**
- Given `SecretLoadRequested` runs in a `HerdrPane`
- And the shell has `noclobber` enabled
- And a `MacOSKeychainServiceToken` exists
- When `SecretLoader` resolves 1Password authentication
- Then it reads and validates the service token
- And temporary diagnostic capture does not block the Keychain command

**Scenario: Herdr session lacks service account token**
- Given `SecretLoadRequested` runs in a `HerdrPane`
- And no `OnePasswordServiceAccountToken` is present in the environment
- And no `MacOSKeychainServiceToken` is available
- When `SecretLoader` resolves 1Password authentication
- Then it fails fast without calling `op signin`
- And it tells the user to configure a Keychain-backed `OP_SERVICE_ACCOUNT_TOKEN`

**Scenario: Herdr cannot read the Keychain service token**
- Given the Keychain item exists but macOS denies non-interactive access
- When `SecretLoader` resolves 1Password authentication
- Then it reports the Keychain failure without exposing the token
- And it provides Keychain Access guidance that trusts `/usr/bin/security`
- And it does not call delegated `op signin`

**Scenario: SSH session lacks service account token**
- Given `SecretLoadRequested` runs in an SSH `LoginShell`
- And no valid `OnePasswordSessionCache` is available
- And no `OnePasswordServiceAccountToken` is present in the environment
- When `SecretLoader` resolves 1Password authentication
- Then it fails fast without calling `op signin`
- And it tells the user to inject `OP_SERVICE_ACCOUNT_TOKEN`

**Scenario: Cached session is stale**
- Given `SecretLoadRequested` reads a cached `OnePasswordSessionCache`
- When the cached token is expired or rejected by the session validity probe
- Then `SecretLoader` mints one fresh `OnePasswordSessionCache` in a TTY shell
- And no grouped item fetch starts before the session is valid
- And partial credential state is cleaned up

**Scenario: Exported session is stale while a lock remains**
- Given `OnePasswordSessionEnv` contains a stale token
- And `OnePasswordSessionLock` remains from an earlier attempt
- When the session validity probe rejects the exported token
- Then `SecretLoader` discards the exported token
- And it force-mints one fresh `OnePasswordSessionCache` in a TTY shell
- And it removes the stale lock before minting

### Feature: Clockify polling without auth storm

**Scenario: Cached Clockify API key is missing**
- Given `ClockifyPoller` runs in its poll loop
- And no `CachedClockifyApiKey` exists
- When the poller checks Clockify state
- Then it does not call `OnePasswordCommand`
- And it hides the Clockify item

## Contracts & Invariants

### LoginShell
- **Invariant:** profile startup must not invoke `secret` automatically.
- **Invariant:** profile startup must not run `op` commands.

### TemplateRenderer
- **Invariant:** `chezmoi status` and `chezmoi apply` must not call template-time `onepasswordRead` for routine config files.

### SecretLoader
- **Pre:** `secret` is sourced, not executed.
- **Post:** every `op` command either returns successfully or fails within `CommandTimeout`.
- **Post:** failed secret loading unsets `_SECRETS_LOADED`.
- **Invariant:** secret values are parsed from `InjectedSecretBundle` as JSON, not shell-evaluated text.
- **Invariant:** `ShellSecretsItem` is fetched by `OnePasswordItemId`, not title lookup.
- **Invariant:** `ShellSecretsItem` is fetched from `ShellSecretsVault` so service-account reads satisfy 1Password CLI vault scoping.
- **Invariant:** `SecretLoader` performs one secret item fetch per load after session validation.
- **Invariant:** required fields are projected into `ProjectedSecretSet` by one JSON projection step before exports or file writes.
- **Invariant:** the grouped secret path requires `jq` for JSON field extraction.
- **Invariant:** installed `SecretLoader` sources sibling `op-session` by path so stale shell command hashes cannot select an old broker.
- **Post:** all required secrets are non-empty before `_SECRETS_LOADED` is set.

### HerdrHostApplication
- **Pre:** signing-identity creation, trust, rotation, and removal are explicit interactive operator actions documented in `OPERATION.md`; managed code never silently creates or trusts a certificate.
- **Pre:** activation requires the operator to approve the app's Login Items entry and Full Disk Access before a maintenance restart.
- **Invariant:** the host app, nested agent, and responsible executable use the configured stable signing identity and pass strict signature plus designated-requirement verification before registration.
- **Invariant:** build and install never register, unregister, activate, stop, or restart a service; registration is an explicit operator command.
- **Invariant:** the bundled agent uses the distinct `dev.dotfiles-ai.herdr-host-agent` label and is registered through SMAppService in `probe_only` mode; registration cannot assume Herdr ownership.
- **Invariant:** the durable design does not rely on a raw ad-hoc-signed executable as its privacy identity.
- **Invariant:** managed code never reads, writes, resets, or attempts to grant entries in the macOS TCC database.
- **Invariant:** authoritative Herdr and OpenCode state remains on `/Volumes/ext`; no OpenCode database, session manifest, or prompt content is copied to the internal disk.
- **Invariant:** internal `ExternalVolumeHealthStatus` is atomic, non-authoritative, and limited to state, transition timestamps, errno class, expected and observed volume identity, and probe outcome.
- **Invariant:** internal ownership is either `probe_only` or `active`; a missing, malformed, symlinked, or mode-unsafe ownership record fails closed, and only an explicit activation may change it to `active`.
- **Invariant:** health probes verify the expected volume UUID and sentinel before any write and use a bounded atomic read/write probe only on the verified volume.
- **Invariant:** a missing volume, unexpected identity, `EPERM`, `EACCES`, or I/O failure fails closed for new OpenCode starts, restores, and capture writes.
- **Invariant:** degraded health never terminates or restarts the Herdr server, an OpenCode process, or a pane.
- **Invariant:** recovery uses bounded backoff and returns to healthy only after exact-volume identity and read/write validation pass.
- **Invariant:** permission degradation emits one deduplicated operator notification and one structured incident transition; repeated probes do not create a notification storm.
- **Post:** successful recovery permits new work but leaves failed prompts and existing process lifecycle under operator control.
- **Post:** failed activation preserves the running AUTH-014 path and its files until the documented rollback window ends.

### OnePasswordSessionCache
- **Invariant:** cached tokens must pass one bounded validity probe before grouped item fetches start.
- **Invariant:** `OnePasswordServiceAccountToken` takes precedence over cached and biometric session paths.
- **Invariant:** `HerdrPane` uses `OnePasswordServiceAccountToken` from environment or `MacOSKeychainServiceToken` only; it must not call delegated desktop `op signin`.
- **Invariant:** `MacOSKeychainServiceToken` service and account names come from machine-local configuration.
- **Invariant:** Keychain failures retain actionable diagnostics without printing credential values.
- **Invariant:** Keychain diagnostic capture works when the calling shell enables `noclobber`.
- **Invariant:** Keychain repair is explicit and interactive; `SecretLoader` never mutates Keychain ACLs.
- **Invariant:** repair guidance does not use `security -w` interactive input because it truncates the service-account token.
- **Invariant:** `HerdrServer` runs in the Aqua launchd domain without embedding credentials in its plist.
- **Invariant:** launchd directly executes a native `HerdrResponsibilitySupervisor`; no script or platform shell precedes it in the managed process ancestry.
- **Invariant:** the responsibility supervisor starts the state-root guard and handoff-aware owner as children, forwards termination, waits for the owner, and preserves its exit status.
- **Invariant:** the legacy AUTH-014 rollback path rebuilds one ad-hoc-signed Mach-O executable at the fixed managed path only when supervisor source changes; unchanged applies do not replace its TCC identity.
- **Invariant:** removable-volume access is granted only through macOS privacy controls; managed code never edits the TCC database or grants Full Disk Access. The operator-managed AUTH-014 supervisor FDA entry remains a stopgap until AUTH-016 completes its rollback window.
- **Invariant:** chezmoi owns the native Herdr version, protocol, asset URL, SHA-256, installation path, and upgrade workflow.
- **Invariant:** native release bytes are installed only after SHA-256 verification and executable version validation.
- **Invariant:** chezmoi deployment never stops a running `HerdrServer`; compatible upgrades use live handoff and LaunchAgent reconciliation waits for the next GUI login or reboot.
- **Invariant:** `HerdrServer` ownership checks use the structured `running` status because the Herdr status command exits successfully when no server is running.
- **Invariant:** failed live handoff never falls back to `herdr server stop`.
- **Invariant:** a managed owner remains active across live handoff and tolerates fewer than five consecutive failed health probes.
- **Invariant:** every Herdr OpenCode launch receives one `--auto`; non-Herdr launches preserve caller arguments.
- **Invariant:** Herdr `--session` starts use a stale-safe lock and occur at least five seconds apart.
- **Invariant:** OpenCode session capture recognizes `--session` regardless of later arguments.
- **Post:** failed live handoff leaves the old server available and restores the prior native executable when applicable.
- **Post:** an active server causes LaunchAgent reconciliation to succeed as deferred rather than terminate pane processes.
- **Post:** valid service account tokens must not call `op signin` or write `OnePasswordSessionCache`.
- **Post:** invalid service account tokens fail fast with a service-account-specific error.
- **Post:** SSH shells without a service account token must not attempt biometric or password-based `op signin`.
- **Post:** stale exported session tokens are discarded before a forced mint.
- **Post:** stale cached tokens are refreshed once in a TTY shell before parallel 1Password item fetches run.
- **Post:** non-TTY shells fail fast when no valid cached token is available.

### ClockifyPoller
- **Invariant:** recurring poll path reads `CachedClockifyApiKey` only.
- **Invariant:** recurring poll path never calls `op read`.
- **Post:** missing API key hides the Clockify item and exits successfully.

## Gate Ledger - AUTH-011

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Managed and unmanaged Herdr ownership language | required | passed | This README and BACKLOG | - | Primary |
| Behavior | Structured status, refusal, bounded handoff, and retry scenarios | required | passed | Focused regression tests | - | Primary |
| Spec | Loader, owner wrapper, and LaunchAgent handoff | required | passed | README and `_archive/AUTH-011.plan.json` start plan | - | Primary |
| Contract | Preserve unmanaged server, credentials, and retryability | required | passed | Rendered shell and ownership assertions | - | Primary |
| Test-driven implementation | Regression failures followed by focused pass | required | passed | 3 focused tests | - | Primary |
| Refactor | One structured running-state authority and bounded wait | required | passed | Shell syntax and integrated diff | - | Primary |
| Review/Integrate | Authentication and ownership safety | required | passed | Targeted review and deployment evidence | - | Primary |
| Release | Publish a versioned artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply managed Herdr ownership configuration | required | passed | Targeted chezmoi deployment; `e858602`, `4a05198` | - | Primary |
| Operate | Verify Aqua LaunchAgent and Herdr-mode authentication | required | passed | Running Aqua LaunchAgent, Keychain access, and `op-session` | - | Primary |
| Maintain/Retire | Keep failed ownership handoff retryable | required | passed | Unmanaged refusal and bounded shutdown contracts | - | Primary |

## Gate Ledger - AUTH-012

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Native release and durable handoff ownership | required | passed | This README and AUTH-012 ticket | - | Primary |
| Behavior | Install, handoff, rollback, and owner continuity | required | passed | Focused regression tests | - | Primary |
| Spec | Pinned native lifecycle and managed/unmanaged ownership | required | passed | README and `AUTH-012.plan.json` | - | Primary |
| Contract | Preserve panes; never stop on upgrade failure | required | passed | Rendered shell and runtime identity checks | - | Primary |
| Test-driven implementation | Native installer and owner regressions | required | passed | `tests/test_herdr_launchagent.py` | - | Primary |
| Refactor | Shared structured status and bounded owner probes | required | passed | Shell syntax and integrated diff | - | Primary |
| Review/Integrate | Process and ownership safety | required | passed | Independent review clean; 75 affected tests passed | - | Primary |
| Release | Publish a versioned artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply native binary and owner wrapper | required | passed | Native `0.8.2`; targeted chezmoi deployment | - | Primary |
| Operate | Verify pane/session health and durable ownership | required | passed | 54 panes, 46 sessions, stable owner/server PIDs over three minutes | - | Primary |
| Maintain/Retire | Retire Homebrew source declaration and retain rollback | required | passed | Brewfile declaration removed; installed keg retained as temporary rollback | - | Primary |

## Gate Ledger - AUTH-013

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Exact OpenCode identity and paced Herdr startup | required | passed | This README and AUTH-013 ticket | - | Primary |
| Behavior | Auto approval, serial restore, and partial failure | required | passed | Focused regression tests | - | Primary |
| Spec | Herdr restore sequence and trust boundary | required | passed | README and `AUTH-013.plan.json` | - | Primary |
| Contract | Preserve session identity and explicit permission denies | required | passed | Rendered wrapper and helper assertions | - | Primary |
| Test-driven implementation | Wrapper and restore regressions | required | passed | 78 affected tests | - | Primary |
| Refactor | Native stale-safe startup lock | required | passed | Rendered shell and Python syntax | - | Primary |
| Review/Integrate | Permission and process safety | required | passed | Independent review: no actionable findings | - | Primary |
| Release | Publish a versioned artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply wrapper, helper, and owner | required | passed | Targeted chezmoi apply and verify | - | Primary |
| Operate | Recover stalled exact sessions | required | passed | 45 recovered; 46 unique exact `--auto` sessions verified | - | Primary |
| Maintain/Retire | Keep pacing stale-safe and wrapper-owned | required | passed | Stale-lock regression; duplicate pane retained as an open shell | - | Primary |

## Gate Ledger - AUTH-014

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Native macOS responsibility identity and inherited pane access | required | passed | This README and AUTH-014 ticket | - | Primary |
| Behavior | External-volume access, handoff continuity, and termination | required | passed | 44 affected regressions and deployment preview | - | Primary |
| Spec | Native supervisor build and LaunchAgent process ancestry | required | passed | README and `AUTH-014-plan.json` | - | Primary |
| Contract | Narrow TCC grant without pane loss or Full Disk Access | required | passed | Rendered plist and strict Mach-O signature checks | - | Primary |
| Test-driven implementation | Supervisor and rendering regressions | required | passed | Red: 3 failed; green: 44 passed | - | Primary |
| Refactor | Reuse existing guard and handoff-aware owner | required | passed | Integrated diff and affected tests | - | Primary |
| Review/Integrate | Security boundary and process-lifecycle safety | required | passed | Independent review findings resolved; affected QA passed | - | Primary |
| Release | Publish a versioned artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Install supervisor and managed plist without stopping active Herdr | required | passed | Targeted apply; owner/server PIDs `2974`/`3109` preserved | - | Primary |
| Operate | Activate supervisor and verify fresh-pane removable-volume access | required | passed | TCC attribution, allowed grant, read/write probe, and no new denial | - | User + Primary |
| Maintain/Retire | Rebuild only on source change and retain explicit privacy approval | required | passed | On-change embedded-source build and disabled-platform exclusions | - | Primary |

## Gate Ledger - AUTH-016

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Stable privacy identity and external-volume health boundary | required | passed | This README, AUTH-016 ticket, and 2026-08-28 incident evidence | - | Primary |
| Behavior | Degradation, fail-closed operation, non-disruptive recovery, and rollback | required | passed | Behavior scenarios and `OPERATION.md` | - | Primary |
| Spec | Signed app bundle, SMAppService agent, status interface, and exact-volume probe | required | passed | AUTH-016 ticket and visual/text equivalents | - | Primary |
| Contract | Preserve external authoritative state and every active process | required | passed | `HerdrHostApplication` invariants | - | Primary |
| Test-driven implementation | Probe-only host, fault injection, identity checks, build refusal, circuit breakers, and affected regressions | required | passed | 100 affected tests; production/test Swift compiles; rendered shell and plist checks | - | Primary |
| Refactor | Coherent probe-only staging boundary, private health authority, and durable runbook | required | passed | Integrated diff, canonical ticket, CHANGELOG, and `git diff --check` | - | Primary |
| Review/Integrate | Probe-only privacy identity and process-preservation boundary | required | passed | Independent review found the probe-only slice clean; merged PRs 63-65 retain active-mode blockers as excluded follow-up scope | - | Primary |
| Release | Publish a versioned artifact | not_applicable | not_run | No public release requested | - | User |
| Deploy | Provision identity, prove two mutually compatible signed builds, install, register, grant FDA, and probe without stopping active Herdr | required | passed | Code-Signing-only identity; strict two-build proof; ServiceManagement `enabled`; exact `Herdr Host.app` FDA entry on; registered-agent UUID, sentinel, and read/write probe healthy; host, Herdr, and OpenCode processes preserved | - | User + Primary |
| Operate | Activate in a maintenance window, inject faults, and soak | required | not_run | Activation remains sealed off and unsafe lifecycle findings remain; requires explicit restart and fault-injection approval | - | User + Primary |
| Maintain/Retire | Document certificate rotation, rollback, FDA cleanup, and legacy retirement | required | not_run | `OPERATION.md` defines procedure; execution follows successful soak | - | Primary |

## Verification

- AUTH-016 Discovery records the 2026-08-28 TCC attribution-chain failure, System Policy denials, healthy mounted APFS volume, and spontaneous recovery without a Herdr or Kitty restart.
- AUTH-016 probe-only implementation passed 100 affected tests plus Swift,
  rendered-shell, plist, privacy, and diff checks. Independent security review
  found no remaining probe-only defect.
- Trusted two-build signing, real SMAppService registration, exact-app FDA, and
  the registered-agent external-volume probe passed without changing the host,
  Herdr, or OpenCode process coalition. Active ownership, fault injection,
  sleep/wake, and rebuild soak remain intentionally not run. The ticket stays
  open, AUTH-014 remains authoritative, and the signed config rejects active
  ownership.
- Shell syntax checks pass for edited scripts.
- Static search confirms no Herdr profile auto-`secret` block remains.
- Static search confirms Clockify poller has no `op read` call.
- Static search confirms Databricks config has no `onepasswordRead` call.
