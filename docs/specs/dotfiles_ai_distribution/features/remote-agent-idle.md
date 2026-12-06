# Remote OpenCode: stable attachment and bounded activity

**Status: specified, not shipped.** The distribution owns the user service, managed launcher,
user-level orphan watchdog and OpenCode activity plugin on the generic RHEL target. The host
owner decides whether to consume a hold or stop the guest. The [Engineering Profile](../PROFILE.md),
[Product Intent](../PRODUCT.md) and [boot service contract](remote-opencode-service.md) apply.
This is an elevated-risk, draft-PR change. A silent client must be able to wait for a provider
without losing its run; leaving clients parked must not require leaving a machine on indefinitely.

## Service and client lifetime

1. Given a managed shared service, its loopback port is **stable per Unix user**, including after
   a service restart and host boot. Different users on the same host must be able to run at once.
   Provision distinct unprivileged ports in local per-user configuration. A conflict is a visible
   bind/readiness failure: never attach to the other listener, kill it, or silently pick another
   port. Retain native private registration and authenticated PID/version/owner checks. A port
   number or a successful connection alone is not proof of identity.
2. Given an upgrade or reapply with a healthy legacy service, preserve its active endpoint, sessions
   and database. Stage the fixed port for the next owner-coordinated service transition. Prove
   reconnection or safe reattachment to the same persisted session in a disposable fixture. The
   watchdog can also recognize a managed attachment to the *previous* dynamic endpoint.
3. Only a **managed attach client** of the invoking user may be closed. Track the client’s process
   identity and the shared-service generation it attached to. A known-gone server and **ten
   continuous minutes** of confirmed endpoint absence make the client eligible for rechecking;
   one failed probe does not. Use monotonic elapsed time. Recovery, a new process/generation or
   a break in observation resets the interval. A responding but unauthenticated or unexpected
   listener, uncertain process ownership or missing observations is indeterminate: retain the client.
4. Immediately before acting, revalidate the same process instance, endpoint and attach-only role.
   Preserve active work, dependent children and unconfirmed recoverability. When safe, request
   graceful exit of **that client alone**; never signal a process group, stop a server/pane/shell,
   force-kill, or erase drafts, session history or credentials. If the client cannot be distinguished
   from work that could be lost, leave it for its owner. No retrospective sweep based on process
   names, ages, CPU samples or an old list of process IDs.

**Current client disposition (OpenCode 2.3.2): retain for owner.** In a disposable PTY a
never-submitted marker was visible before the server disappeared. After graceful client exit,
reattachment to the same persisted session on the restored endpoint did not restore that
marker. Server idleness, a persisted session and a dead endpoint therefore do not prove
that this client is safe to close.

For this delivery the watchdog **detects and reports; it does not send a signal**. A known
managed orphan can be reported after ten continuous minutes of confirmed server absence.
Restart the window on recovery, process reuse or a sampling gap. Keep draft recoverability
separate from absence time: an unproven draft never prevents reporting, and prolonged absence
never changes `retain` into `close`. Keep unverified legacy clients or active children
untouched. Report aggregate reason classes, without reading text from real editors, terminal
buffers or sessions. Their owners save/close the retained clients before host qualification;
never silently discount them to make the idle test pass. Automatic closure is outside this
release until a separately reviewed, positive client recovery proof exists.

The RHEL user unit is `opencode-client-watchdog.service`. Inspect its latest bounded sample
with `python3 -I ~/.local/share/dotfiles-ai/remote-agent-watchdog.py`. Output contains counts:
`healthy` requires a same-generation registered client with an established connection to
the verified listener; `pending` is confirmed absence short of ten minutes; `retained` is
continuous confirmed absence of ten minutes or more; `unverified` includes legacy clients.
An unavailable or stale sample gives no clearance. The watcher runs without reading terminal
contents and has no process-signaling operation. Its boot-scoped private receipts expire with
the process instance. Neither stopping the watcher nor removing its receipts clears a client.

The launcher defaults to `20000 + (UID mod 10000)`. This is stable, not a unique allocator.
On a collision, the user can set `DOTFILES_AI_OPENCODE_SHARED_PORT=<1024..65535>` in
`~/.config/dotfiles-ai/opencode-shared.env`. Assign distinct ports before rollout to users
who would collide. A busy port fails visibly; use the next owner-coordinated service
transition to activate a new value. Reapply never restarts the healthy predecessor.

## Which work requests a hold?

The plugin acts locally as the invoking user. On hosts with the opt-in keep-awake contract it
refreshes the existing bounded per-user request. A host without that contract remains usable
without it. No privileged service queries a user API or reads conversation content.

| Observed state across this user's managed sessions | Operator-visible behavior |
|---|---|
| Any turn executing or waiting on its provider, retrying, running a tool or owning unfinished child work | Request a hold immediately; renew every minute to ten minutes ahead. |
| Parent returns while a tool or owned child still runs; overlapping sessions or projects | Keep renewing until the **last** protected work ends. Duplicates and out-of-order terminal events cannot release another hold. |
| Explicit wait for the next user prompt, attached UI without a turn, or parked pane; no outstanding work | No new agent hold. An existing one lapses; a parked UI cannot renew it. |
| Plugin/service starts, reconnects, or misses lifecycle events | Reconcile in-flight work from the supported runtime before declaring idle. Unknown is not an idle verdict. Surface loss of signal; do not renew forever from stale busy state. |
| User cancels or work fails; producer exits or crashes | Reconcile surviving work; without a live renewal the automated request expires. No background client may extend it merely by existing. |

**Writer contract:** only one unprivileged presenter per user updates the host-consumed request.
Keep manual and automatic deadlines independent. Serialize all participating writers and atomically
publish the maximum valid deadline; a refresh racing a longer manual request may never shorten it.
Manual cancel clears only manual intent. Ending a turn never removes someone else's hold. Honor the
host's existing time cap, ownership, file format and boot lifetime. Do not enable the plugin as
a concurrent writer alongside an uncoordinated legacy writer. If participation or refresh cannot be
proven, report unavailable and leave the conservative host policy in place. Codex is outside this change.

Atomically publish via a private staging directory on the request's filesystem,
outside the host scan. The host may remove invalid entries, including temporary
names inside the scan directory. A separate per-user runtime mount cannot be
assumed to support rename into the request directory. If same-filesystem
publication is unavailable, refuse rather than truncate or copy over a valid hold.
Staging and writer migration must be qualified before site enablement.

The plugin is installed on the remote profile but is inert until selected in native
OpenCode `plugins` and explicitly enrolled by the host owner. The service's private
environment supplies `DOTFILES_AI_IDLE_HOLD_ENABLED=1` with absolute
`DOTFILES_AI_IDLE_HOLD_STATE`, `DOTFILES_AI_IDLE_HOLD_SPOOL`,
`DOTFILES_AI_IDLE_HOLD_REQUESTS` and `DOTFILES_AI_IDLE_HOLD_REGISTRATION` paths.
Use boot-scoped state and an authenticated local shared service. Without the complete
opt-in, no polling or renewal is started. On enrollment a single in-process sampler
reconciles activity on runtime transitions and at most one in-flight sample, with a
minute heartbeat for missed events. Loaded locations are enumerated before checking
their shell registries; empty global active-session and job lists alone are not enough.

## Qualification and recovery

- Test with a fake clock and synthetic same-user clients: reconnect on the same port; two users with
  distinct ports; collision or identity mismatch; brief loss; ten-minute absence; PID reuse; server
  recovery at disposition time; surviving child work. A foreign client, the shared server and
  a retained client survive every case. Prove same-session reattachment separately from draft
  recovery. In the controlled loss case, require a retained-client report and no termination.
- Exercise busy, provider wait with **zero CPU**, live tool/child and overlapping sessions, followed
  by parked/idle. Cover lost/reordered events, crash/expiry, manual extend and cancel racing refresh.
  Assert deadlines, preserved work and final state with an injected clock, not elapsed test runtime.
- Compare the same controlled client parked against a healthy server, attached to a lost server,
  and working. Record process count, interval, CPU as a percentage of **one core**, state and
  watchdog outcome. A persisted session or a bare successful HTTP response is not a liveness proof.
- Use the project's remote service, generic RHEL render and disposable native service fixtures.
  Do not consume real prompts, provider credentials or other users' sessions. Preserve private
  registration and report only reason classes and aggregate counts.
- Release: no separately versioned package. Deploy and Operate: staged managed user installation
  and actual attachment/hold evidence, separately authorized. Maintain/Retire: document version
  compatibility, reattachment and rollback. Restore conservative host CPU accounting before
  withdrawing activity production; schedule service transitions with the owner. No automatic
  interruption or removal of user state.

## Visual Evidence

| Concern | Decision |
|---|---|
| State and interaction | Required: the state/action table above distinguishes a parked client from a quiet, active turn. |
| Boundary and data/trust | Required: user service → user plugin/presenter → bounded host request. Only the user-level watchdog addresses an owned client; power belongs to the host. |
| Dependency/deployment | Required: prove the user signal before the host discounts UI CPU; reverse that order on rollback. |
| Schema and quantitative | Not applicable: the host record stays compatible; measurements are acceptance evidence, not predictions. |

**Text equivalent:** A managed client can reconnect to its user's service. Only a confirmed,
recoverable orphan is closed. Live work renews a bounded hold, idle work does not, and the
host keeps its conservative policy until the signal is proven. Owner: distribution maintainer;
source: this contract and the remote boot service. Revisit on runtime, launcher or hold-protocol changes.
