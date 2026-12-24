# Upgrade OpenCode with open terminals

**Approved behavior for implementation.** Distribution owner; elevated risk.
See the [Initiative and gate ledger](../../../initiatives/opencode-managed-upgrades/README.md).
The [native installer](native-platform-updates.md) owns the binary. The user
unit `opencode-shared.service` owns the running server. Each guarded terminal
starts with an explicit server address. After a compatible upgrade it must
reconnect by itself, keep its selected conversation and display fresh activity.

## Supported invocation

Run `opencode-upgrade` with no arguments from an independent shell on the
machine being updated. Save unsent work and keep the service quiet until the
command returns. Idle terminals can remain open. An agent served by the same
process counts as active work. Reject unsupported arguments without mutation.
There is no force option, scheduled update, cross-host transaction or implicit
restart on login, install or reapply.

The command coordinates native `opencode upgrade` and, when needed, a single
`systemctl --user restart opencode-shared.service`. Native `upgrade`, `service`,
`/update`, explicit `--server`, `--standalone`, wrapper separators and Herdr
argument handling retain their meanings. A direct native service restart can
move ownership outside the unit. It is outside this continuity contract.
[Guarded maintenance](opencode-safe-maintenance.md) stays preparation-only:
`apply` and `recover` remain blocked. No checkpoint or observer is activated.

## Endpoint and eligibility

| Managed profile | Required route |
|---|---|
| Linux workstation enabled, remote and headless disabled; Omarchy on amd64 or arm64, including Try, or Arch Linux ARM on arm64 | Select the command, desktop unit/drop-in and wrapper readiness path together. Include managed Arch ARM workstations without a host list or extra opt-in. Recognize `archarm` and Arch on arm64; never infer eligibility from `ID_LIKE` alone. |
| Supported RHEL remote user | Keep the existing user service, remote XDG paths, default-target enablement, optional idle timer and report-only watchdog. Select the command with the native service. |
| Other profiles | Leave projections and startup behavior unchanged, including plain Arch amd64, unmanaged or headless desktops, unrelated guests and macOS. |

- **Desktop:** keep explicit IPv4 loopback. Remove the `--port 0` override
  from `desktop.conf`. Use the native fixed service configuration or its
  default (49374 on the inspected V2 release). Verify the effective address.
  Reject a dynamic, unsafe, unavailable or unexpectedly changed endpoint;
  never accept a fallback port. Retain workstation state-root guards. Desktop
  projection does not opt into the remote installer, watchdog, holds or timer.
- **Remote:** preserve `20000 + (UID mod 10000)` and the validated
  `DOTFILES_AI_OPENCODE_SHARED_PORT` override (1024–65535). Preserve the
  [idle integration](remote-agent-idle.md) including boot, service binding,
  restart limits and per-user collision handling. Never adopt the desktop
  default merely because a native daemon is present. For an enrolled runtime,
  retain the host owner's conservative accounting and requalification rules.
  Update `docs/UPDATES.md` so the existing advice to close clients is scoped
  to unqualified transitions. Qualified idle clients can remain open.
- **Both:** an endpoint is the exact loopback address used at attachment.
  A service generation includes the owner, process identity and start time.
  Require the active unit's `MainPID`, registered PID, listener, connected peer
  and authenticated `/api/info` to agree. Check executable, version and state
  routing. Read only a safe, private, bounded registration. Verify the peer
  before transmitting credentials. Refuse redirects, proxy routing, PID reuse,
  mixed users and ambiguous owners. Keep authentication usable by retained
  clients without exporting or rewriting secrets.

## Decisions at each step

| Given | When | Required result |
|---|---|---|
| Missing native binary, unavailable state, inactive or stale unit, native-only daemon, unverified identity, collision or a changed service definition | The command starts | Refuse before installation. Diagnose the prerequisite. Use the separate supervised rollout for ownership repair. |
| Another upgrade or handback, unsafe lock, busy service or incomplete activity evidence | Preparing to install | Stop without mutation. Serialize cooperating transitions for this user. Keep healthy idle terminals open. |
| Verified owner and quiet service | The native updater runs | Invoke it once for this platform. Retain the original server, endpoint and attached client identities for comparison. Never launch the native daemon as a side effect of a probe. |
| Updater fails, the selected executable cannot be verified, or it would downgrade the running version | Checking the result | Return failure. Leave the service running. Report whether installation changed or is uncertain; never perform a compensating restart. |
| Installed and running versions agree and the original service is still healthy | Checking the result | Return success with no restart. A successful installer exit alone cannot establish this result. |
| Installed version is newer | Immediately before activation | Recheck client cohort, owner, state, endpoint, compatibility and activity against the same running generation. Stop on any unsafe change. Report an installed update awaiting activation distinctly. |
| Compatible update and both checks pass | Activating | Ask only the user unit to restart once. Preserve its native foreground process model, normal failure policy and endpoint. Never restart Herdr. |
| Fresh service generation | Waiting for readiness | Bound the restart job, retain the 30-second desktop readiness check and set a separate finite reconnect deadline. Prove the new unit PID, original address, authenticated identity, installed version and retained client connections. Check enrolled remote integrations. |
| Timeout, ownership change, unexpected version, missing client or unverifiable reconnection | Verifying activation | Return nonzero with the failed phase. Do not loop restarts, kill clients, fall back to another daemon or claim success from a saved session. |

At entry, distinguish a verified newer on-disk installation left by an earlier
manual update or interrupted activation from an unexplained mismatch. The former
can proceed through the same checks; the latter blocks. Preserve the stricter
installed-version requirement for **new** guarded launches. Between installation
and activation, authenticate the previous running version against the original
generation. Comparing it only with the newly installed binary would reject
every real upgrade.

### Activity and failure boundaries

Use fresh, bounded, read-only runtime observations with per-request and total
deadlines. Cover the whole service, including `/api/session/active`, running
or queued jobs, pending permissions/forms, tools and child work, and running
shells or PTYs across the loaded locations. Recheck the location set and
server generation. Missing coverage, unsupported responses, timeout, malformed
data or changing identity mean **unknown** and block activation. Provider waits,
retrying work and unanswered interactive prompts block a restart even if an
idle-stop rule would let a power hold expire. A parked terminal alone is safe.
Reuse qualified peer and activity checks where possible without publishing a
hold, reading conversation text or importing host power policy onto desktops.

An activity check cannot atomically prevent new input. The operator maintains
the quiet window; revalidate immediately before the restart request. Stop if
new work is detected. Do not promise draft restoration, in-flight replay or
continuity across incompatible API, authentication or database migrations.
Unqualified transitions that threaten existing work require owner review.

Return zero only for verified current or upgraded service. For a refusal,
partial installation or failed activation, distinguish the phase, installed
and running versions when known, and the safe next action. Bound diagnostics
to reason classes and aggregate counts. Keep credentials, identifiers, paths,
endpoint values, API bodies, terminal contents and raw child errors out of
diagnostics and published evidence. Retain native data and use the
[recovery procedure](../../../initiatives/opencode-managed-upgrades/ROLLOUT.md#recovery-and-retirement).

## Qualification

1. **Reproduce the gap.** With isolated homes and native V2 clients, show why
   moving the listener strands a terminal pinned to the prior address. A fresh
   attachment and a saved session lookup can both pass. Keep existing crash,
   boot, readiness and orphan-retention coverage.
2. **Prove continuity.** Extend `tests/remote_opencode_systemd/verify-user.py`
   and the desktop equivalent. On both managed routes, keep at least two
   original TUIs in distinct disposable PTYs viewing different synthetic
   conversations. Observe baseline activity, drain output, then exercise a
   controlled restart and a real compatible version-to-version native upgrade
   through the command. Record the actual versions. Use the incident pair
   2.6.5 to 2.6.6 where available. Verify a changed server generation, unchanged
   address, authenticated peer and the same living client processes, start
   times and PTYs. After recovery introduce distinct new content into each
   conversation through a supported fixture API. Within a finite deadline
   each original TUI must display its own new marker in the selected view
   without switching sessions, crossed content, keystrokes, Ctrl+C or relaunch.
   A socket, PID, stored session or replacement TUI alone cannot pass. Keep
   real terminals private; use passive connection evidence on live machines.
3. **Exercise failures.** Cover both activity checks, prompt-only waits,
   second-location work, idle open terminals, unknown activity, partial
   install and retry, already-current versions, conflicting upgrades, stale
   registration, foreign/reused PID, port contention, changed credentials,
   wrong endpoint, delayed start, timeout and failed client recovery. Assert
   installer and restart counts, refusal before unsafe actions and redaction.
   No external provider, real credential or live user state in fixtures.
4. **Render and operate.** Exercise all positive and negative profile rows,
   configured and default ports, missing state, repeat targeted apply, inverse,
   unchanged healthy PID and remote timer/watchdog behavior. Include
   `.chezmoiignore`, wrapper checks, fixture packaging and affected workflow
   paths together. Run rendered shell syntax and unit checks, scoped `ty`
   and frozen pytest including `test_opencode_distribution.py`,
   `test_opencode_service_qualification.py`, `test_remote_opencode_service.py`,
   `test_remote_agent_hold.py`, `test_remote_agent_watchdog.py`,
   `test_opencode_maintenance.py`, workstation, RHEL and publication checks.
   Keep `test.yml`, `remote-opencode-service.yml` and `rhel-remote-user.yml`
   authoritative. Missing native or systemd capabilities remain evidence gaps.
   Requalify on native protocol, port, credentials, update or activity changes.

## Visual Evidence

| Concern | Decision and review question |
|---|---|
| Boundary | required: route table. Who can install and who can activate? |
| Interaction | required: decision table. What must still hold after installation? |
| State | required: decision table. When is an update pending or complete? |
| Data/trust | required: flow below. Which observations can authorize a restart? |
| Schema | not_applicable: no new persistent product schema |
| Dependency/deployment | required: route table and rollout checklist. Which systemd owner applies? |
| Quantitative | not_applicable: no comparative performance claim |

| From | To | Information or action |
|---|---|---|
| User manager and private registration | Local command | Expected process, endpoint and user identity |
| Verified loopback peer | Local command | Authenticated service identity and bounded activity observations |
| Local command | Native installer, then user manager | Explicit local upgrade, then at most one verified restart request |
| Replacement server | Same terminals | Reconnected streams for their original conversations |
| Local command | Operator | Phase, outcome, versions when known and aggregate attachment status |

**Text Equivalent:** The command checks the local user manager and private
registration against the authenticated peer. A safe installation is followed
by another check before any restart. An unchanged healthy version requires
none. Only the verified unit may replace the server. Its original clients must
receive fresh activity at the same address. On doubt, stop and report the
phase without disclosing private inputs. The distribution owner updates these
tables with the decisions above whenever routing, trust or activation changes.
