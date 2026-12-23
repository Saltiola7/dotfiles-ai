# Remote OpenCode: stable attachment and bounded activity

**Status: numeric holds, the report-only watchdog and the default-off enrolled idle
observation shipped. [Observation latency, peer verification and diagnostics](#observation-latency-peer-verification-and-diagnostics)
shipped in PR #461. [Location-independent heartbeat and eviction continuity](#location-independent-heartbeat-and-eviction-continuity)
shipped in PR #464. [Prompt-blocked session idle classification](#prompt-blocked-session-idle-classification)
shipped in PR #508. [Service-restart client attachment verification](#service-restart-client-attachment-verification)
is specified; its Build awaits registration approval.** The distribution owns the user service, managed launcher,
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
| Explicit wait for the next user prompt, unanswered `permission` or `form` (`question`) prompt with no unblocked running tool/stream/inbox/job/shell, attached UI without a turn, or parked pane; no outstanding work | No new agent hold. An existing one lapses; a parked UI or stalled interactive prompt cannot renew it; answering the prompt re-acquires the hold immediately. |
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
reconciles activity on runtime transitions and at most one in-flight sample. OpenCode
plugins are location-scoped, so the 60-second heartbeat is sustained across
zero-location startup and location eviction by a user timer, per
[Location-independent heartbeat and eviction continuity](#location-independent-heartbeat-and-eviction-continuity),
while the plugin provides immediate event-driven sampling on loaded locations. Loaded locations are enumerated before checking
their shell registries; empty global active-session and job lists alone are not enough.

## Enrolled idle observation: distinguish verified idle from loss of observation

**Shipped in OCIDLE-HEALTH-001; off by default.** The numeric-only release
leaves the last expiry untouched on both `idle` and `unknown`. In a disposable
2.3.2 session the presenter returned `unknown` while a local provider was still
waiting and `idle` after it finished. The file contents, inode and timestamps
were identical. The watchdog proves attachment, not that the activity reader
completed its latest observation. An expired deadline is not that proof.

Keep the existing per-UID request, atomic presenter and cap. No new privileged
endpoint, polling service, credential or alternate writer. An upgraded producer
may emit the following **additional idle-only form** when the host has explicitly
enrolled it (`DOTFILES_AI_IDLE_OBSERVATION_V1=1` in addition to the existing
hold settings). Legacy hosts and unenrolled users keep the numeric-only protocol.

| Observation or writer action | Contents of this UID's request |
|---|---|
| Any unexpired manual, sequence or agent hold | The same single numeric maximum expiry as today. A busy sample must publish the hold; it never publishes idle. |
| Complete authenticated idle snapshot across all protected locations, no unexpired hold, unchanged server generation | Atomically publish `idle-v1 GENERATION OBSERVED_MS` followed by one newline. This is an observation, never a positive keep-awake lease. |
| Incomplete/failed observation, replaced service, or interrupted publication | No fresh idle marker. Invalidate an earlier marker when possible under the same lock; preserve unexpired deadlines. A crash cannot refresh an old marker. |
| Manual or sequence set/cancel | Update only its own source. Never create an idle observation or advance its timestamp. Without a hold, zero grants no idle clearance. |

`GENERATION` is the first 32 lowercase hex digits of SHA-256 of the NUL-separated
ASCII fields `opencode-idle-v1`, Linux boot UUID, UID, service PID, and service
start ticks (field 22 of `/proc/PID/stat`). Integers use canonical unsigned
decimal. `OBSERVED_MS` is the monotonic time in whole milliseconds **at the
start** of the observation, at most 16 decimal digits. The entire line is at
most 64 bytes. Bind the authenticated service to that process instance before
and after sampling. The digest is a generation identifier, not an authentication
secret. The host computes the expected identity independently.

Serialize publication and deadline changes. An earlier idle sample that finishes
late must not reinstate clearance after a newer busy or unknown observation, or
overwrite a concurrently renewed hold. All participating commands must understand the
marker as *no future deadline*, including migration and recovery. Only a
successful idle sample can mint it. Do not enable emission alongside an old
writer or a reader that removes expired slots. Restore conservative host
accounting before rolling back the producer. Retain active leases, user data
and the no-signal disposition. Operators own enrollment and site qualification.

**Qualification:** on native OpenCode, interrupt only the observer's access
while a synthetic provider remains blocked; compare with a settled observation.
Use an injected clock to expire the former hold. Verify distinct outcomes,
the same boot's `CLOCK_MONOTONIC` time base as the consumer, the 90-second
maximum observation age, future timestamps, service reuse/replacement,
interrupted writes and manual/sequence cancellation racing a refresh. The
legacy numeric path, CLI return contracts and quiet-work renewals must still pass.
No live clients, terminals or power actions belong in these checks.

**Text equivalent of the protocol:** a numeric deadline protects work. An idle
marker is limited to its own UID, current enrolled service generation and a
single fresh observation. It does not establish process role, draft safety or
host-wide inactivity and cannot override any independent host signal.

## Observation latency, peer verification and diagnostics

**Shipped in OCIDLE-LATENCY-001 / OCIDLE-LATENCY-002 (PR #461). Elevated risk, draft PR.** It changes the order of bytes at a
security boundary and the reliability of the enrolled idle observation. The hold
protocol, marker format, opt-ins and host interface are unchanged.

**Field finding (OpenCode 2.3.2, managed RHEL host).** The first natural idle window
on an enrolled host did not stop. It failed safe: the observer returned `unknown`,
no marker was published and the host kept ordinary accounting. The shared
service's listener completes `accept()` only when the client's first bytes arrive,
or after the kernel's first SYN-ACK retransmission. Until then, the server half of
the connection stays in `SYN_RECV`. The presenter verified the connected peer
before writing anything, so each request waited about one second (1.015–1.035 s
measured). After a 4-byte prefix, verification took 0.003–0.004 s. One idle
observation makes seven requests plus one per loaded location, within a 15-second
deadline. At roughly eight loaded locations it timed out, so it depended on how
many projects the user had recently opened.

| Step of each activity request | Rule |
|---|---|
| Connect | IPv4 loopback endpoint from the private registration only (unchanged). |
| Before verifying the connected peer | Write exactly four ASCII bytes, `GET ` (method token and one space). No path, query, header, credential, location or host-specific byte. |
| Verify | Unchanged and equally strict: the server end of **this** established connection is a socket held by the registered PID, owned by the invoking UID. Retry only within the request deadline. |
| After verification | Write the rest of the same HTTP/1.1 request: path and query, version, `Host`, `Authorization`, `Accept` and `Connection: close`. No proxy, redirect or keep-alive. |
| Verification fails | Close without writing more. The sample is `unknown`. A foreign listener can have received only the four-byte token. |
| Response | Unchanged: `/api/info` identity first, status 200, at most 1 MiB, JSON, route allowlist. |

Keep the per-request timeout of at most 3 seconds, the 15-second observation
deadline, the 90-second maximum marker age and serial requests. Pooling, parallel
reads and a longer deadline are out of scope. Each would leave a per-observation
cost tied to the listener's accept behavior or to the number of loaded locations.

**Multiple users.** A presenter speaks only for its own UID, registration, private
state and slot; samplers of different users share nothing. If another user's
process holds the registered endpoint, for example after a service replacement,
the sample is `unknown`. That process has received at most `GET `. After the
legitimate service recovers, the next sample is valid again.

**Diagnostics.** Presenter stdout and exit status are unchanged: `idle` or `busy`
exit 0 and `unknown` exits 75. Manual and sequence modes are unchanged. A
registration sample writes at most one stderr line:

```text
observation=OUTCOME reason=REASON elapsed_ms=N locations=N
```

`REASON` is one of `none`, `registration`, `peer`, `identity`, `deadline`, `response`,
`location_changed`, `generation_changed` or `publication`. `elapsed_ms` is measured
on the monotonic clock from the start of the sample. `locations` is the number of
loaded locations read, or 0 if the sample didn't get that far. The line never
contains paths, directory names, ports, URLs, session or process IDs, credentials
or exception text.

The plugin accepts only a line matching that exact grammar; anything else becomes
`reason=unreported`. It never logs presenter output verbatim. It logs once per
transition between three states:
- **Unavailable:** `OpenCode idle hold unavailable (reason=R, elapsed_ms=N, locations=N)`.
- **Slow:** a successful sample above 7,500 ms, half the deadline. It logs
  `OpenCode idle observation slow (elapsed_ms=N of 15000, locations=N)`.
- **Restored:** returning to normal logs `OpenCode idle hold restored (elapsed_ms=N, locations=N)`.

The process timeout stays above the presenter deadline. Either component can be
upgraded first: an old plugin ignores the line, and an old presenter yields
`reason=unreported`. A plugin change loads only when that user's shared service
restarts, which the owner schedules. The presenter takes effect on its next sample.

**Acceptance.**
- **Deferred-accept fixture:** a deterministic local listener defers accept until
  data arrives (Linux `TCP_DEFER_ACCEPT`), with at least 50 loaded locations and
  empty shell registries. The predecessor's order of bytes must return `unknown`
  (failing first). The fix returns `idle` within the production deadline. Record
  the request count and elapsed time.
- **Byte-order contract:** for a refused peer, exactly `GET ` reaches the socket
  before close. For an accepted peer, no credential or path byte is written before
  verification succeeds.
- **Native service:** in the disposable service fixture, load at least 16 locations
  through supported session creation and require an `idle` sample, recording count
  and time.
- **Two users:** use two Unix users with distinct ports. A listener owned by the
  other user on the registered endpoint yields `unknown`. Its received bytes are at
  most `GET `, and the owner's later sample recovers.
- **Diagnostics:** cover every reason class, the slow and restored transitions and
  malformed lines. Use synthetic inputs only: no real prompts, sessions or
  credentials.

**Delivery and recovery.** No versioned release. Deploy: the owner applies the
merged presenter and plugin for each enrolled user, then schedules the service
restart. Operate: site evidence with many loaded locations and a natural idle
window belongs to the host owner. Rolling back to the predecessor restores the
location-count limit and fails safe; the host keeps the VM up. Enrollment and host
accounting don't change.

## Location-independent heartbeat and eviction continuity

**Shipped in OCIDLE-HEARTBEAT-001 (PR #464). Elevated risk, draft PR.**

**Field finding (2026-12-09, OpenCode 2.3.2 and 2.4.6, managed RHEL 10 host).**
OpenCode plugins (`Plugin.define`) run per loaded project location, not once per
`opencode serve --service` process.
- At service startup or reboot, before any project location is opened, `setup()`
  never runs.
- After about 3,600 s (`http.span=3600167` ms) without client activity in a
  location, OpenCode evicts idle location services (`location services evicted`).
  It does so even when managed clients stay attached (`healthy=78` on 2.3.2) and
  even when `GET /api/shell?location[directory]=...` was polled every minute on 2.4.6.
- Evicting the last location invoked `setup()`'s cleanup callback (`clearInterval`),
  which halted `idle-v1` marker publication. `agent_unverified` followed, and
  ten minutes later `idle_blocked cause=agent_unverified`.

An enrolled user whose lingering service boots with zero opened locations, or any
legitimate hold longer than 60 minutes (a `2h` manual keep-awake, a CI or job run
over an hour, or shell work while OpenCode sits untouched), therefore left
`locations=0` and blocked the host's idle stop indefinitely.

**Contract.**
1. **Presenter unchanged.** Keep `dot_local/share/dotfiles-ai/remote-agent-hold.py`
   byte-identical (SHA-256
   `f5ac3546171aade258f7a499359b57a8fc535fe0ee783a72f407376486550e08`). That
   preserves compatibility with the host's `QUALIFIED_PRESENTERS` without a host
   update. With zero loaded locations (`/api/debug/location` returning `[]`), an
   authenticated idle service already yields `observation=idle reason=none ...
   locations=0` and a valid `idle-v1` marker.
2. **User systemd heartbeat.** On the remote profile
   (`remote_user_environment.enabled`), `opencode-idle-hold.timer` binds to
   `opencode-shared.service` (`BindsTo=opencode-shared.service`,
   `After=opencode-shared.service`, `OnActiveSec=10s`, `OnUnitActiveSec=60s`,
   `AccuracySec=5s`). It starts with the shared service, restarts across service
   restarts so the new generation publishes promptly, and stops cleanly when the
   owner stops `opencode-shared.service`. The oneshot `opencode-idle-hold.service`
   loads `EnvironmentFile=-%h/.config/dotfiles-ai/opencode-shared.env`
   (`UMask=0077`, `NoNewPrivileges=yes`) and runs
   `dot_local/share/dotfiles-ai/opencode-idle-hold-tick.py`.
3. **Tick wrapper.** `opencode-idle-hold-tick.py` exits `0` silently unless
   `DOTFILES_AI_IDLE_HOLD_ENABLED=1` and `HOME`, `DOTFILES_AI_IDLE_HOLD_STATE`,
   `DOTFILES_AI_IDLE_HOLD_SPOOL`, `DOTFILES_AI_IDLE_HOLD_REQUESTS` and
   `DOTFILES_AI_IDLE_HOLD_REGISTRATION` are absolute paths. Otherwise it invokes
   `/usr/bin/python3 -I ~/.local/share/dotfiles-ai/remote-agent-hold.py --state ...
   --spool ... --requests ... --registration ...`, serialized with the plugin via
   `observer.lock`, with an 18 s process timeout. It persists the prior observer
   state (`ok`, `slow` or `unavailable`) in the private `$STATE` directory and emits
   the same bounded state-transition warnings as the plugin
   (`OpenCode idle hold unavailable ...`, `OpenCode idle observation slow ...`,
   `OpenCode idle hold restored ...`) to stderr and the journal, without raw
   presenter output. It exits `0`, so a transient `unknown` sample does not mark
   the user unit failed.
4. **Apply and enablement** (`run_after_install-04-remote-opencode-service.sh.tmpl`).
   When `remote_user_environment.idle_hold = true`, reload user units, enable
   `opencode-idle-hold.timer`, and start it whenever `opencode-shared.service` is
   active, **without restarting a healthy `opencode-shared.service`**. When
   `idle_hold = false`, disable and stop the timer without interrupting active
   sessions or erasing live holds.
5. **In-process plugin** (`private_dot_config/dotfiles-ai/opencode-idle-hold/index.ts`).
   It keeps immediate event-driven sampling on `setup()` and `eventTypes`, so busy
   turns, shells and jobs acquire holds without waiting for the next 60 s tick.
   When a location is evicted, teardown aborts only that location's event
   subscription (`events.abort()`). It does not tear down process-wide coordination;
   `observer.lock` serializes concurrent timer and plugin samples.

**Acceptance.**
- **Render and apply:** unit tests verify `opencode-idle-hold.timer`,
  `opencode-idle-hold.service` and the `run_after_install-04` enablement and
  disablement, without restarting a healthy `opencode-shared.service`.
- **Tick wrapper:** tests verify the non-opted-in no-op (`exit 0`), `idle-v1`
  publication with zero locations against a synthetic listener, exit `0` on
  `unknown` (presenter `exit 75`), and the exact `unavailable`, `slow` and
  `restored` messages persisted across invocations in `$STATE`, with raw paths and
  tracebacks withheld.
- **Plugin:** tests verify that evicting all locations (`release()` down to zero
  active locations) aborts that location's event stream without aborting an
  in-flight sample or breaking later location re-instantiation.
- **Byte identity (historical slice):** for `OCIDLE-HEARTBEAT-001`, a check pinned
  `dot_local/share/dotfiles-ai/remote-agent-hold.py` to SHA-256
  `f5ac3546171aade258f7a499359b57a8fc535fe0ee783a72f407376486550e08`; the
  prompt-blocked amendment below advances that pin in lockstep with host
  presenter qualification.

## Prompt-blocked session idle classification

**Specified; Build awaits registration approval. Elevated risk, draft PR.**

**Field finding (OpenCode 2.5.1, managed RHEL 10 host).** `GET /api/session/active`
reports a session waiting on an unanswered interactive `permission` approval or
`form` (`question` tool) prompt as `{"type": "running"}`. When an unattended batch
pauses on a `permission` or `form` prompt and every sibling tool has finished, the
predecessor presenter treats that `running` entry as `"busy"` and renews the
10-minute `agent` hold every minute indefinitely. Note that `"executed": false` on
a message tool item indicates harness-side (non-provider) tool execution rather
than an unapproved prompt: actively running `shell` tools also carry
`"executed": false`, so inspection must bind pending `permission` and `form`
records by `(messageID, callID)`.

**Contract.**
1. **Bounded route allowlist and peer verification.** Keep the `GET `-then-peer-verify
   byte order, 3-second per-request timeout, 15-second observation deadline, 1 MiB
   response limit, and bounded stderr grammar unchanged. Extend allowed activity
   routes to permit, in addition to `/api/session/active`, `/api/experimental/job`,
   `/api/debug/location` and `/api/shell`, only session routes whose `sessionID`
   matches `^ses_[A-Za-z0-9]+$`:
   - `GET /api/session/{sessionID}/inbox` (no query),
   - `GET /api/session/{sessionID}/permission` (no query),
   - `GET /api/session/{sessionID}/form` (no query), and
   - `GET /api/session/{sessionID}/message` with query `{"limit": "1"}` only.
2. **Active-session classification (`global_activity`).**
   - If `/api/session/active` has more than `64` entries, or any entry key fails
     `^ses_[A-Za-z0-9]+$` or lacks `{"type": "running"}`, return `"unknown"`.
   - For each active `sessionID` in sorted order, inspect prompt-block status:
     1. Read `/api/session/{sessionID}/inbox`: `data` must be a list; if non-empty,
        return `"busy"` immediately.
     2. Read `/api/session/{sessionID}/permission` and `/api/session/{sessionID}/form`:
        `data` must be lists. Collect `(messageID, callID)` blockers from permission
        items whose `source` is `{"type": "tool", "messageID": str, "id": str}` (non-empty
        strings) and form items whose `metadata.tool` is `{"messageID": str, "id": str}`
        (non-empty strings). If any item is not a dict or the combined blocker set is
        empty, return `"busy"` immediately without reading `/message` (`O(1)`
        short-circuit on active unblocked execution).
     3. Read `/api/session/{sessionID}/message?limit=1`: `data` must be a non-empty
        list whose first item `M` is a dict. If `M.get("type") != "assistant"`,
        `M.get("id")` is not a non-empty string, `M.get("time")` is not a dict,
        `M["time"].get("streamed")` is not an `int` or `float` (excluding `bool`),
        or `M["time"].get("completed") is not None`, return `"busy"` (provider still
        streaming or turn transitioning).
     4. `M.get("content")` must be a list. Collect every dict item in `M["content"]`
        whose `state` is a dict with `state.get("status") == "running"`. If any
        `M["content"]` entry is not a dict, return `"unknown"`. If the `running` list
        is empty, or any `running` item is not `type == "tool"` with a non-empty
        string `id` where `(M["id"], item["id"])` is in the session's blocker set,
        return `"busy"` (sibling tool still running or state in transition).
   - Only when **every** session in `/api/session/active` is proven prompt-blocked
     does `global_activity` proceed to check `/api/experimental/job?status=running`
     (returning `"busy"` if non-empty, else `"idle"`), followed by the existing
     location enumeration, per-location `/api/shell` check, location-set recheck, and
     second `global_activity` snapshot in `observe_activity`.
   - Any HTTP error (including `404` if a session disappears mid-sample), malformed
     envelope, response above 1 MiB, or timeout returns `"unknown"` (`exit 75`),
     never `"idle"`. No extra grace window is added beyond the unexpired `<= 10 m`
     agent hold and the host's own idle window. Never log or persist prompt text,
     commands, paths, or session IDs.
3. **Plugin prompt-lifecycle events** (`private_dot_config/dotfiles-ai/opencode-idle-hold/index.ts`).
   Add `"permission.asked"`, `"permission.replied"`, `"form.created"`,
   `"form.replied"` and `"form.cancelled"` to `eventTypes` so replying to or
   cancelling a prompt triggers an immediate sample and renews the hold without
   waiting for the next 60-second tick.
4. **Presenter digest pin and deployment order.** Update
   `tests/test_remote_agent_hold.py::test_presenter_digest_remains_pinned_for_host_writers`
   to pin the new `dot_local/share/dotfiles-ai/remote-agent-hold.py` SHA-256. On an
   enrolled host that checks presenter digests, qualify and install the new digest
   alongside its predecessor on the host **before** applying the updated presenter
   and plugin to any enrolled user's `$HOME`. Applying the presenter and plugin does
   not restart a healthy `opencode-shared.service`: the updated presenter takes
   effect on the next 60-second tick without interrupting active turns, while the
   updated plugin event list loads on the next natural service or host restart.

**Acceptance.**
- **Unit (`tests/test_remote_agent_hold.py`, `tests/test_remote_idle_hold_plugin.py`):**
  1. Single and multi-session `permission`-blocked and `form` (`question`)-blocked
     sessions return `"idle"` and emit a valid `idle-v1` marker when jobs and shells
     are idle.
  2. Parallel sibling `running` tool without a matching `permission`/`form` blocker,
     unstreamed assistant turn (`time.streamed` absent), completed assistant message
     (`time.completed` set), non-empty `/inbox`, empty blocker set (`O(1)`
     short-circuit without calling `/message`), running `/experimental/job`, or
     running location `/shell` each return `"busy"` and renew the 10-minute hold.
  3. Invalid session IDs, `> 64` active sessions, mid-sample `404`, malformed JSON
     shapes, oversized responses, and foreign-peer / byte-order checks return
     `"unknown"` (`exit 75`) without leaking paths, commands, or session IDs.
  4. Plugin test verifies `eventTypes` subscribes to `permission.asked`,
     `permission.replied`, `form.created`, `form.replied`, and `form.cancelled` and
     triggers `sample()` on each.
  5. `test_presenter_digest_remains_pinned_for_host_writers` pins the exact new
     `remote-agent-hold.py` SHA-256.
- **Disposable native service (`tests/remote_opencode_systemd/verify-user.py`):**
  against native `opencode serve` with the synthetic local provider, prove a turn
  blocked on a `shell` permission ask and/or `question` form publishes `idle-v1`
  once no sibling tool or shell is running, while a parallel running shell tool
  keeps renewing the numeric hold until that shell finishes.

## Service-restart client attachment verification

**Specified; Build awaits registration approval. Elevated risk, draft PR.**

**Field finding (managed RHEL 10 host).** When `opencode-shared.service` restarts
(via systemd `Restart=on-failure` crash recovery or a managed service restart) on
the user's stable loopback port with the same installed binary, pre-existing
managed TUI clients reconnect cleanly to the new `opencode serve --service` PID.
Because `dot_local/share/dotfiles-ai/remote-agent-watchdog.py` verified only the
original `receipt.server` PID and `receipt.generation` written at client launch,
`sample()` classified every reconnected client as `unverified` for the remainder
of the boot, blocking host idle-stop UI CPU discounting (`agent_unverified`).

**Contract.**
1. **Unchanged trust boundaries.** Preserve read-only reporting (never signal a
   process), no server credentials (never read `service.json`), strict private
   `.attach` receipt validation (boot ID, client PID/start time, client binary
   device/inode, endpoint URL, port range `1024..65535`), and fail-closed
   binary-upgrade handling (`os.path.samestat(native_info, target)` required for
   both client and server; `(deleted)` or mismatched binaries remain `unverified`).
2. **Absence window unchanged.** When `not listening and not generation_exists`,
   keep the exact 10-minute `pending` -> `retained` monotonic absence window.
3. **Same-generation and restarted-service verification (`sample`).** When
   `listening` is non-empty on `receipt.port` and `os.path.samestat(native_info, target)`
   holds:
   - If `generation_exists` is `True`, verify only the recorded `receipt.server`
     PID exactly as before (never fall back to another process while the original
     generation still exists).
   - If `generation_exists` is `False` (the recorded `receipt.server` exited),
     resolve the replacement managed shared service in the same `/proc` snapshot:
     a same-UID process whose `/proc/<pid>/exe` satisfies
     `os.path.samestat(native_info, service_exe)` and whose bounded `cmdline`
     proves the managed service role (`argv[1] == b"serve"` and `b"--service"` in
     its leading arguments), that owns **every** listening socket on `receipt.port`
     (all loopback `0100007F`, same UID) **and** owns the server-side established
     TCP socket paired with `client_fds` in `pairs[receipt.port]`.
   - Only when every check passes is `disposition = "healthy"` (clearing any prior
     absence window); otherwise `disposition = "unverified"`.
4. **Bounded single-pass `/proc` indexing.** Collect candidate same-UID
   `serve --service` PIDs matching `native_info` once per `sample()` call rather
   than rescanning `/proc` per client, keeping verification `O(N)` across dozens
   of attached terminals.

**Acceptance.**
- **Unit (`tests/test_remote_agent_watchdog.py`):**
  1. After `receipt.server` exits and a new same-UID, same-binary `opencode serve --service`
     PID binds `receipt.port` and holds the client's established loopback TCP pair,
     `sample()` reports `healthy == 1, unverified == 0, retained == 0` (including
     recovery after a `pending` or `retained` absence window).
  2. A replacement listener that lacks `--service`, runs a different or upgraded
     binary (`ordinary-work` or `(deleted)`), is owned by another UID, does not
     own every listener on `receipt.port`, or has no established TCP pair with the
     client remains `unverified == 1, healthy == 0`.
  3. While the original `receipt.server` generation still exists, a wrong binary or
     missing listener never falls back to another process (`unverified == 1`).
  4. All existing absence, PID-reuse, legacy-client, binary-upgrade, protected-sibling
     and receipt-hygiene tests pass unchanged.
- **Disposable native service (`tests/remote_opencode_systemd/verify-user.py`):**
  keep a managed `attached_tui` open across `SIGKILL` + systemd recovery of
  `opencode-shared.service` (`pid` -> `new_pid` on the same port) and prove
  `remote-agent-watchdog.py` reports `healthy == 1, unverified == 0` once the
  client reconnects to `new_pid`.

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
| Schema | Required: the observation/writer table distinguishes the existing numeric deadline from the enrolled-only idle record. The diagnostic grammar above is the only new payload. |
| Interaction (request byte order) | Required: the request-step table above. A sequence diagram would repeat its single ordering rule. |
| Interaction and lifecycle (heartbeat) | Required: the contract list in the heartbeat section covers the timer and plugin → `observer.lock` → presenter boundary and the zero-location and eviction lifecycle. A sequence diagram would repeat its single rule: the timer never depends on a loaded location. |
| State and interaction (prompt-blocked sessions) | Required: the state/action table and numbered active-session classification steps above specify exact transitions between active work (`busy`), sole `permission`/`form` prompt wait (`idle`), and observation failure (`unknown`). |
| State and trust boundary (service-restart watchdog) | Required: the numbered verification rules above define exact `healthy`, `pending`/`retained`, and fail-closed `unverified` outcomes across `opencode-shared.service` restarts without reading server credentials. |
| Quantitative | Not applicable: age, session-count (`64`) and duration limits are acceptance boundaries, not measured trends. |

**Text equivalent:** A managed client can reconnect to its user's service, including across
same-binary `opencode-shared.service` restarts where the watchdog verifies the replacement
same-UID `serve --service` listener and TCP pair without reading credentials while failing
closed on binary upgrades or foreign listeners. A confirmed orphan
is reported and retained for its owner. Live work renews a bounded hold, whereas a session
whose streamed turn is blocked solely on unanswered `permission` or `form` prompts with an
empty inbox and no running sibling tools, jobs or shells does not renew the hold and allows
an enrolled `idle-v1` observation; replying to the prompt immediately re-samples and renews
the hold. Only a successful idle observation may publish the idle record. A user timer, not
a loaded location, sustains that observation every minute. Host presenter qualification
precedes user-home apply on enrolled hosts. Owner: distribution maintainer; source: this
contract and the remote boot service. Revisit on runtime, launcher or hold-protocol changes.
