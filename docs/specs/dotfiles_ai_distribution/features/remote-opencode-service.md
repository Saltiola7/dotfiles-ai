# Remote OpenCode Boot Service (RRW-F01)

## Omarchy desktop startup

Distribution supplies `opencode-shared.service` and its desktop drop-in for
native and Try Omarchy managed workstations (Linux x86-64 and ARM64). The
[managed upgrade contract](opencode-managed-upgrades.md) adds managed Arch
Linux ARM workstations on ARM64 and supersedes the ephemeral desktop port.
It defines command eligibility, address checks and qualification for both
desktop and remote profiles. Personal host configuration owns graphical
activation and orders Herdr after the unit. Desktop apply installs the unit
and drop-in without enabling, starting or restarting the service. The remote
install hook, lingering, per-user port formula and idle policy do not apply.

| Given | When | Result |
|---|---|---|
| Native shared service is stopped | The desktop requests startup | systemd owns one foreground native service on loopback at the stable configured or native default port. The wrapper resolves the same binary and state as ordinary desktop clients. |
| Native shared service is already compatible | Startup checks it | Leave it running untouched. Skip managed startup; guarded clients can use the existing service. |
| Discovery reports an existing endpoint that cannot be verified | Startup checks it | Fail visibly without replacing the existing process. |
| systemd starts the foreground process | A dependent awaits its start job | Wait up to 30 seconds for guarded-client checks against the exact main PID: private registration, authenticated loopback API and matching version. An exec or a socket alone does not prove readiness. |
| Verification times out or the process exits | The managed start job fails | Report failure without credentials or API output. Dependents may retain manual operation; no independent fallback daemon is launched. |

Validate desktop and remote chezmoi projection separately, then exercise cold,
delayed and failed starts and an existing compatible service with isolated
state. For live acceptance, apply distribution before personal ordering and
reload the user manager without restarting active clients. Check unit ordering,
main PID and client resume at an operator-selected login. Remove the personal
ordering before retiring this projection in a supervised maintenance window;
preserve native registration, sessions and database.

**Visual Evidence:** Boundary, interaction, state, data/trust and
dependency/deployment are required and represented in the desktop transition
table. Schema is not applicable: no persisted format changes. Quantitative is
not applicable: the wait is a bound, not a performance claim.
**Text Equivalent:** Graphical activation requests one native foreground
backend at a stable loopback address. The start job completes after authenticated
PID/version verification or reports failure; a compatible existing service
needs no replacement.
Private discovery stays with the user and is never logged. Distribution owns
updates to this table when the unit, wrapper or readiness contract changes.

## Ownership and contract

This completes the remaining INT-066 repair in `rrw-007d-remote-profile-repairs`.
F03/F04/F05 are already merged. Fork A owns host user declaration, INT-068
lingering, VM start and approved rollout; dotfiles-ai owns the remote user unit
and its idempotent enablement. Personal overlays own neither service nor wrapper.
The user still owns authentication, native service configuration, sessions and
database. No credential, service registration or database is projected/reset.

On remote users, `opencode-shared.service` is enabled under `default.target` and
runs the managed wrapper in foreground native shared-service mode on IPv4
loopback at the stable port selected by the remote launcher. The wrapper validates
the native binary and keeps normal remote XDG routing. Native OpenCode owns its
private discovery registration/password, database and API. Loopback is explicit;
no public listener, forwarded port, second daemon or private API is added.

The [remote agent idle contract](remote-agent-idle.md) owns per-user port
selection and the report-only watchdog. A deployed predecessor using `--port 0`
needs a supervised transition. Reapply must preserve the current listener.

Systemd owns the foreground process with `Restart=on-failure`, a three-second
delay and a five-start/60-second limit. Repeated startup failures stop visibly;
do not hide them by resetting limits or replacing native state automatically.
The unit uses private umask 0077 and has a 30-second shutdown timeout.

## Behavior

- Given declared-user lingering and a running user manager, foundation apply
  reloads units and enables the service without restarting an active unit.
  The hook selects `/run/user/UID` and that user's bus explicitly, so observer-
  driven setup does not require login-provided runtime/bus environment variables.
- Given a healthy native shared process predating this unit, preserve it rather
  than taking ownership mid-session. The enabled unit starts on a later boot,
  when that old process is absent. No automatic service restart is performed.
- Native `service status` can return success with `stopped`; exit status alone
  is not health. Require a valid loopback endpoint, private owned registration,
  and authenticated explicit API/PID match. Never log the password or API body.
- Given no healthy native shared service, request native systemd start (a no-op
  for an already active unit) and wait at most 30 one-second retries, each call capped at
  five seconds. An already active unit gets the same bounded readiness check
  without a restart. Failure remains loud;
  no manual `opencode service start` fallback or unrelated process stop occurs.
- Given boot without login, lingering supplies the user manager, whose default
  target starts the enabled foreground service. The wrapper can attach using its
  existing authenticated loopback/PID/version checks without manual startup.
- Given a failed managed process, systemd restarts it within the configured
  limit. Given source reapply with a healthy process, PID/session remain intact.
- Given a newer native binary while an older service is healthy, preserve the
  session. Existing wrapper version checks still refuse incompatible attachment;
  the owner schedules a coordinated restart, rather than apply interrupting it.
- Only remote profiles run the remote hook. The desktop projection above owns
  its own activation rules. Disabling a profile does not silently terminate
  existing processes or erase native state.

## Qualification and operation

Offline tests verify the unit, flags, restart policy, enablement, no-restart
branches, startup failures and disabled-profile effects. Ordinary UBI smoke uses
the existing systemctl fixture and is not boot proof. Required native qualification
uses a separate disposable UBI container with systemd PID 1, dbus/logind and a
real lingering fixture user, with no login sessions. It must prove user-manager
boot startup, native status, authenticated/version-compatible wrapper attachment,
unchanged PID after reapply and restart after killing only its owned MainPID.

The isolated hosted CI fixture may require privileged container/cgroup support.
Unavailable support blocks this required capability; a stubbed pass cannot replace
it. It receives only public source, has no provider credentials and sends no model
request. Container restart is disposable proof, not acceptance of the actual RHEL
VM, SELinux or host lingering rollout. Actual results remain in the cycle ledger.

Fork A previews/pins the merged source and obtains approval for targeted metadata
up and VM start, then verifies service status and wrapper attachment as the owner.
Inspect `systemctl --user status opencode-shared.service` and native
`opencode service status`; keep native registration/password/database private.
For recurring failure, investigate the user unit and native version/configuration;
do not delete service files or reset the database. Retirement requires owner
coordination with active sessions before disabling/stopping the unit. Retain
sessions, history and credentials; this source change performs no live retirement.

## Visual Evidence

| Concern | Decision / review question |
|---|---|
| Boundary | required: flow/state table; who starts which process? |
| Interaction | required: flow/state table; can apply restart a healthy session? |
| State | required: flow/state table; how do boot and failure differ? |
| Data/trust | required: flow/state table; who owns private native state? |
| Schema | not_applicable: no new user configuration or persistent schema |
| Dependency/deployment | required: flow/state table; does startup require login? |
| Quantitative | not_applicable: no benchmark claim |

| Input/action | Owner | Outcome |
|---|---|---|
| Declared user + host lingering | Fork A host bootstrap | User manager available at boot, without login |
| User default target | systemd | Enabled unit runs native foreground shared service |
| Native startup | OpenCode | Private registration, authenticated loopback API, existing database |
| Wrapper attach | Managed wrapper | Require same version/PID and authenticated loopback endpoint |
| Healthy unit or pre-existing native service + reapply | Foundation hook | Enable/reload only; do not restart healthy process |
| Managed process failure | systemd | Bounded restart; persistent failures remain visible |

**Text Equivalent:** Fork A supplies lingering; systemd starts the enabled user
service without a login. Native OpenCode owns discovery and private state; the
existing wrapper authenticates/version-checks attachment. Apply enables/reloads
without restarting healthy work. Systemd restarts failed owned processes within
its limit. Canonical sources: unit, enablement hook and native boot fixture.
Owner: distribution maintainer. Update when process ownership/startup changes.
