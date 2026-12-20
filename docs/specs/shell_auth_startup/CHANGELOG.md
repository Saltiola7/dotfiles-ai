# Shell Auth Startup Changelog

## RECOVERY-HELPER-RETIREMENT-001 — Retire the Herdr OpenCode recovery helper

- Remove the legacy restore owner, capture watcher, paced-start command, the V2
  admission suite that imported the retired fixture, and their dedicated tests.
  Native Herdr handles agent resume on supported hosts.
- Keep OpenCode's normal Herdr launch behavior and state-root routing. Installed
  copies require a separately approved cleanup; source retirement restarts no
  sessions or services.

## 2026-12-18 — PACING-CLOCK-PINS-001

- Treat a pacing timestamp ahead of the clock as recent. The wrapper handed
  over at once for a future stamp where the contract named only an older or
  missing record, so after a step back of the clock the next start left at
  once (Session B's probe: 33 ms after the first handover). A start now
  waits six seconds from its own admission whenever the recorded stamp is
  not older than a minute, a future one included; only an older or missing
  record hands over at once.
- Pin what the review of `PACING-HANDOVER-001` left open. The tests now
  assert that the four cancellation signals are deferred across the native
  acquisition, that an old stamp hands over at once, and that the lock file
  is never written; the deadline test bounds its fake clock, so a wrapper
  without the stall deadline fails it within a moment instead of hanging.
- State the future-stamp rule and that the lock file is never written in
  the Pacing handover and cancellation contract. No live helper activation
  or session restart.

## 2026-12-18 — PACING-HANDOVER-001

- Hold the pacing lock until the handover. The lock is one in-process
  `flock` that the kernel closes at `exec`, so no start is admitted before
  the earlier session was handed over; the lock file stays in place. A start
  that finds a handover recorded within the last minute waits six seconds
  from its own admission, and hands over at once otherwise. Run 49928416586
  on `main` had shown the gap the admission rule left: one handover 3.0
  seconds late let the next session start 3.0 seconds behind it. The
  80-resume test asserts handover spacing again.
- Remove the macOS `shlock` path, its darwin-only test and the macOS wording
  of the pacing contract. The operator decided on 2026-12-17 that macOS is
  out of support; only Omarchy and RHEL remain.

## 2026-12-17 — PACING-ADMISSION-SIGNALS-001

- Judge pacing spacing at admission. The 80-resume test asserts the write of
  the pacing timestamp, which the next start spaces from, and reports the
  handover instead of asserting it; a new test holds one handover back 3.5
  seconds to show why. Post-merge run 49928416586 on `main` failed the old
  assertion once on a handover about 3.5 seconds late, not reproduced on the
  host under CPU or I/O load. No wrapper change for spacing.
- Defer SIGHUP and SIGQUIT across the native lock acquisition like SIGINT and
  SIGTERM, on Linux and macOS, with the same owner-checked cleanup and signal
  exit status. The real-process probe and the deterministic cases cover all
  four signals.

## 2026-12-16 — PACING-CANCEL-RACE-002

- Defer SIGINT and SIGTERM across the Linux native lock acquisition, from
  creating the lock file until ownership is recorded; cancellation then uses the
  existing owner-checked cleanup before exiting. The macOS `shlock` path already
  deferred cancellation (PACING-CANCEL-RACE-001); the Linux path could exit with
  the signal status and leave behind the lock it had just created.
- Preserve other owners, lock identity, bounded acquisition, spacing and queue
  deadlines. Add a deterministic Linux test for acquisition success and failure
  with both signals; the real-process probe stays.
- Found by post-merge run 49904075227 on `main`, which failed the real-process
  probe once. A later start reclaims a dead owner's lock, so admission was not
  blocked. Source-only repair: no live helper activation or session restart.
- Follow-up cycle PACING-CANCEL-RACE-002-R1 (2026-12-17) reconciled this change
  with `main` at `a56a437c` after PR #491 landed. A base update only: no
  conflict and no source change; all eight gates are re-recorded on the merged
  tree.

## 2026-10-17 — HERDR-ABSOLUTE-PROGRAM-SOURCE

- Prepared build3 / version1.0.2 with native absolute `Program` injected before
  signing, bound to the existing canonical wrapper. Retained app/agent/Mach-service
  identities, signing requirements, health schema/host version1 and all Swift
  provenance, ownership, privacy and exact-volume admission guards.
- New updates stage under a hidden mode-0700 noindex Applications child; aliased,
  unsafe and cross-filesystem staging fail closed. Existing apps/candidates remain
  in place; no new path option, metadata registration or cleanup introduced.
- Corrected the prior BTM-display-path readiness requirement: healthy controls
  can display the same nonexistent-home prefix. Require live canonical executable
  identity and fresh registered volume health, not that diagnostic string.
- Failing-first authority and affected native/publication checks cover packaged
  Program injection/escaping, staging preservation/refusal, source fixtures and
  both changed instruction files. Cycle Record retains exact gate/delivery results.
- Source candidate only: no confirmed live repair, deployment, grant, migration or
  restart; failed earlier operations remain retained. No Gate Exceptions. Intended
  Final Push: feature branch/draft PR into `Saltiola7/dotfiles-ai:main`.

## 2026-10-17 — HERDR-VERSIONED-REGISTRATION-SOURCE

- Advanced signed app metadata to build 2 / version 1.0.1, retaining bundle and
  signing identity, canonical home-relative location and schema/host version 1.
  Added native BTM parent-path verification to update/cutover guidance; enabled
  child registration or source tests alone do not prove live parent resolution.
- Documented independent existing source/state/new-worktree/DVC-cache TOML paths
  with a portable worked example, migration and replacement-volume boundaries.
  Example Herdr pins match the already delivered 0.9.5 defaults; no new release
  choice or guest pin changes. No additional path settings or allocator introduced.
- Regression authorities cover version/identity/schema separation, actual example
  parsing/rendering, custom roots, publication/instruction checks and signed-host
  fixtures. Cycle Record retains failing-first, review, gates and delivery evidence.
- No Gate Exceptions, live app promotion, re-registration, path/data relocation,
  health/database edits, background-item reset or restart. The earlier deployment
  and operation failures remain preserved; versioning is not claimed to resolve
  them. Intended Final Push: feature branch/draft PR into `Saltiola7/dotfiles-ai:main`.

## 2026-10-17 — HERDR-PROBE-DIAGNOSTICS

- Added optional schema-1 health diagnostics distinguishing volume-device lookup,
  subprocess launch/deadline, exit/signal, malformed plist and absent UUID. Only
  fixed enum classifications and bounded numeric status persist; no raw output,
  command arguments, paths or credentials. Older records remain readable; healthy
  probes clear diagnostics, and malformed diagnostic metadata refuses.
- Preserved existing UUID/sentinel/read-write admission, errno categories, native
  probe ownership and existing-process protection. Test-only volume faults are
  compiled out of production. Focused native fixtures cover actual failed launch,
  timeout and signal, output privacy, schema compatibility and failure recovery.
- Cycle Record retains failing-first evidence, affected validation, review and
  Gate Commits. No Gate Exceptions, dependency/schema-version change, signed app
  deployment, registration/TCC modification, service restart or cutover. Source
  delivery cannot establish the cause or resolution of a deployed probe failure.
- Intended Final Push: feature branch and draft PR into
  `Saltiola7/dotfiles-ai:main`; any live probe-only activation is separately approved.

## 2026-10-16 — Compatible Herdr source pin

- Updated the coherent defaults tuple from 0.9.1 to 0.9.5, retaining protocol 22
  and existing installers/guards. Downloaded macOS ARM64 and Linux AMD64 assets
  matched the release SHA-256 pins; the existing isolated macOS named-server
  probe passed version, protocol, compatibility, socket-root and pane-list checks.
- Updated exact pin regressions and maintenance guidance. Codex turn-hook changes
  require separate integration review; no native integration rewrite or status
  authority change is implied. Guest literals remain separately owned at 0.9.1.
- No live install, handoff, Linux execution, guest operation, capture/restore,
  service restart, migration or host qualification. Existing operation holds remain.

## 2026-10-10 — HARNESS-HERDR-INDEPENDENCE

- Removed implicit Herdr Host and pacing-helper admission from ordinary OpenCode
  launch/resume; native storage, executable and shared-service safety stay intact.
- Explicit Herdr recovery now invokes existing paced-start admission around the
  managed wrapper, preserving exact session/cwd/options and recovery checks.
- Regression fixtures cover absent/failing optional helpers and shell quoting;
  pacing, cancellation and unsafe-lock authorities remain scoped to recovery.
- Passed affected source/fixture authorities, including 80-session paced recovery,
  and deployed only the paired managed scripts from the approved task checkout.
  Native administrative smoke preserved the shared server and all 77 original
  recovery identity tuples. No live restore or restart occurred.
- Private preimages and rollback qualification remain retained. Canonical source
  convergence follows human-reviewed PR integration; do not reapply its older
  pair or remove the candidate checkout before convergence. The Cycle Record
  owns Gate Commits, Final Push and actual draft-PR delivery evidence.

## 2026-10-08 — SSD-HOST-VOLUME-REPAIR

- Completed the approved one-time signed Host volume-binding repair. Native
  registration is enabled; fresh doctor and probe verify the configured volume
  and probe-only ownership. No Herdr server restart or active-owner transition.
- Passed 16 synthetic operation/recovery checks and the existing affected
  signed-host validation, including shell/Swift and managed-rendering authorities.
  All 75 exact pane/terminal/session mappings and the server PID were preserved.
- Preserved the initial failed Deploy evidence: the new bundle rejected an
  old-volume health record. Separately approved narrow recovery archived that
  record intact while the probe agent was unregistered, then obtained fresh native
  health. Both signed bundles, all journals and failed attempts remain retained.
- No Gate Exceptions. No permanent promotion helper installed; its prior unfinished
  cycle remains preserved. Intended Final Push is this cycle's feature branch and
  draft PR to main; the Cycle Record owns Gate Commit and actual delivery evidence.

## 2026-09-29 - Pacing Cancellation Ownership

- Defer SIGINT/SIGTERM across native lock acquisition until ownership is recorded;
  cancellation then uses existing owner-checked cleanup before exiting.
- Preserve other owners, lock identity, bounded acquisition, spacing and queue
  deadlines. Add deterministic interruption tests for acquisition success/failure.
- Source-only repair for PR #188 CI; no live helper activation or session restart.
  Hosted checks remain required before merge; Codex deployment is separate.


## 2026-09-27 — HERDR-STATE-ROOT-RECOVERY

- Corrected standalone recovery's missing-XDG fallback to the configured central
  data root. The supervisor supplies that root; an unrelated legacy internal
  database must not determine whether the expected conversations exist.
- The central fixture first failed against the old fallback with an empty legacy
  store. Explicit-XDG, central-default, occupied/mismatched/unknown target and
  read-only intent checks cover the correction. No data or live session moved.
- Deployment remains held until checked source delivery. Gate Exceptions: none.
  Intended delivery is a normal feature PR to main; actual gate evidence and
  commits are recorded in the Cycle Record.

## 2026-09-27 — MACOS27-RUNTIME-MAINTENANCE

- Added shared exact native/argv identity resolution for implicit sessions,
  rejecting conflicts and malformed native metadata. Read-only live inventory
  recognized all 72 unique OpenCode conversations, including the current implicit
  session; unidentified companion processes no longer hide a verified OpenCode
  foreground process. No live manifest was modified during this probe.
- Extended total paced admission to ten minutes and the real-process regression
  workload to eighty resumes; twenty-second stall detection and spacing remain.
- Updated macOS and Linux Herdr pins to 0.9.1, wire protocol 22, with upstream
  SHA-256 assets. An isolated named native server passed version, checksum,
  protocol and pane-API qualification; old-server handoff guards remain intact.
- Source-only delivery precedes host installation. Homebrew maintenance occurred
  separately under operator approval; VM operations were subsequently deferred.
  No administrator password is collected and no raw VM-control denial is bypassed.
  Gate Exceptions: none. Actual validation IDs, commits and PR delivery are in
  the Cycle Record; live restart success is not inferred from source tests.

## 2026-09-26 — HERDR-SESSION-RECOVERY

- Reproduced premature startup admission failure and erased failed-recovery
  intent against the old source. Preserved native shlock interoperability while
  moving pacing to the existing Python helper for monotonic progress/stall and
  total-admission deadlines; the wrapper execs the helper and final runtime.
- Added atomic schema-2 pending/observed intent with legacy reads, shared
  capture/restore locking, manual-reopen reconciliation, intentional closure,
  and fail-closed collision, symlink, identity and directory checks.
- A thirty-process disposable resume burst passed with spacing; affected tests
  cover stalled admission, stale owners, cancellation, pending retention,
  helper restart, occupied targets, read-only checks and atomic-write failure.
- No live manifest, configuration or process changed. Deployment and live
  qualification remain operator-held; wrapper/helper rollout must be coordinated.
  Gate Exceptions: none. Intended delivery: feature branch and draft PR to main;
  actual evidence IDs, commits and delivery result belong to the Cycle Record.

## 2026-09-01 - Remote Authentication Readiness

- Kept remote shell startup credential-free while adding an explicit content-free
  readiness command for user-initiated OpenAI, Vertex, Codex, and 1Password login.
- Missing authentication reports `auth_pending` without account, credential,
  content, session, or path data and never starts an interactive login.

## 2026-08-31 - Remote Interactive Authentication Discovery

- Defined credential-free CentOS SSH startup and explicit per-user 1Password,
  OpenAI, Vertex, Codex, and Atuin authentication after foundation readiness.
- Excluded macOS Keychain, copied service tokens, shared caches, and automatic
  interactive login from remote behavior. No shell or credential state changed.

## 2026-08-30 - Refined Codex Recovery Preconditions

- Required exact-session recovery to use an existing login in the current host
  or guest boundary and prohibited automatic login, shared API-key injection, or
  auth copying.
- Kept recovery dependency-blocked on distribution, identity correlation, and
  worker routing. No shell, signed host, external-volume state, or runtime was
  changed in Discovery.

## 2026-08-29 - Captured Codex State And Recovery Contract

- Extended the signed-host and external-volume contract to future Codex CLI
  preflight, circuit breaking, content-free snapshots, and exact supported-thread
  recovery while preserving existing processes and OpenCode behavior.
- Kept implementation and live capability proof blocked on Codex installation,
  identity correlation, and a separate approved Build readiness mechanism.
- Initiative validation, 57 focused helper/lifecycle/distribution tests, Python
  compilation, Git whitespace, and independent elevated-risk review passed.
  Gate Exceptions: none. Release, Deploy, and Operate: not applicable. Gate
  Commit: the commit containing this entry.

## 2026-08-28 - AUTH-016 Probe-Only Local Deployment

- Provisioned one machine-local signing identity whose trust is limited to Code
  Signing, then proved two strict-valid host builds share the same designated
  requirement before installing the canonical `~/Applications/Herdr Host.app`.
- Registered the bundled agent through ServiceManagement and verified its status
  is `enabled`. The operator added the exact `Herdr Host.app` entry to Full Disk
  Access and enabled it.
- Verified the registered-agent probe is healthy against the configured volume
  UUID: the sentinel and atomic read/write checks pass, the strict bundle
  signature and designated requirement pass, and no matching new TCC denial was
  observed in the verification window.
- Preserved the existing process coalition without a restart: host PID `7028`,
  Herdr PIDs `15287`, `27922`, and `92506`, and all 35 OpenCode processes were
  unchanged. The deployed host remains sealed in probe-only mode with
  `activation_supported=false` and `child_running=false`; AUTH-014 remains
  authoritative, while activation, fault injection, and soak remain not run.

## 2026-08-28 - AUTH-016 Probe-Only Herdr Host

- Added an opt-in, signed `~/Applications/Herdr Host.app` with a bundled,
  distinctly labelled `SMAppService` LaunchAgent and a direct managed CLI link.
  Build, registration, consent, and process activation remain separate gates.
- Added a host-owned exact-volume probe, private atomic health/ownership records,
  bounded retry, deduplicated incident notification, signed-resource validation,
  and fail-closed wrong-volume, permission, unavailable, and I/O states.
- Added OpenCode, restore/capture, state-root, and Herdr-owner circuit breakers.
  New work pauses on active-host degradation; existing processes are never
  restarted by recovery logic.
- Kept authoritative OpenCode and Herdr state on the external volume. Internal
  storage contains only bounded health metadata with no prompt, response,
  session, database, repository, or state-root-path content.
- This is a probe-only staging slice: `activation_supported=false` is sealed into
  the signed bundle, manual activation markers are rejected, and no build/apply
  action registers, grants FDA, replaces AUTH-014, or restarts Herdr/OpenCode.
- Validation passed 100 affected tests, production/test Swift compilation,
  rendered shell syntax, plist lint, privacy scans, and independent probe-only
  security review. No valid signing identity exists, so trusted two-build,
  ServiceManagement, FDA, activation, and soak gates remain not run.

## 2026-08-28 - AUTH-016 Durable External-Volume Discovery

- Recorded the third observed recurrence of macOS TCC attribution-chain failure:
  the mounted, healthy `/Volumes/ext` remained accessible to fresh authorized
  processes while the existing Herdr/OpenCode coalition received System Policy
  denials. OpenCode's low-file-descriptor suggestion was a generic consequence,
  not the cause.
- Chose a stable signed `Herdr Host.app`, bundled SMAppService agent, explicit
  Login Items approval, and Full Disk Access as the durable privacy identity.
  The accepted machine-local signing-certificate provisioning, rotation, and
  removal workflow is an operator-visible lifecycle documented in
  `OPERATION.md`.
- Kept all authoritative OpenCode state on `/Volumes/ext`. The internal disk may
  contain only atomic, non-authoritative health metadata without session,
  prompt, or database content.
- Defined exact-volume identity checks, fail-closed degraded operation, bounded
  recovery probes, deduplicated notification, and manual process lifecycle.
  Permission loss never automatically restarts Herdr, OpenCode, Kitty, or panes.
- The operator added the existing AUTH-014 supervisor to Full Disk Access as a
  stopgap. Access recovered without a Kitty or Herdr restart; denials stopped
  before the first observed FDA-related registration event, so causation remains
  unproven.
- At this discovery checkpoint, no host implementation, registration migration,
  process restart, TCC reset, or authoritative-state migration was performed.

## 2026-08-25 - AUTH-014 Lifecycle Reconciliation

- Verified AUTH-014 is clean, fully integrated, and has no commits ahead of
  protected `main`. Its cycle remains unchanged in `finalizing` because the typed
  retirement contract rejects that state; recovery is assigned to the lifecycle
  state-machine fix.

## 2026-08-24 - Herdr External-Volume Responsibility

- Added a native LaunchAgent supervisor so macOS attributes Herdr and pane
  removable-volume access to one narrow, user-grantable executable instead of
  the platform shell, while retaining the state guard, owner monitor, live
  handoff, and paced exact-session recovery.
- Passed 44 affected tests, rendered shell and plist checks, strict Mach-O
  signature verification, and independent security/process review.
- Deployed the signed supervisor and one-line plist change without interrupting
  the old server, then completed the separately approved restart. TCC recorded
  the supervisor as the responsible allowed subject; a fresh pane read and wrote
  the external volume with no new System Policy denial.
- Restored 32 panes with 20 unique detected sessions and closed the temporary
  probe tab. Gate Exceptions: none. Gate commit: `75e6836`.

## 2026-08-23 - Paced OpenCode Session Recovery

- Added Herdr-only `--auto`, stale-safe five-second session-start pacing, exact
  session parsing with trailing flags, serialized restore helpers, and resilient
  manifest watching.
- Passed 78 affected tests, rendered syntax checks, and independent review with
  no actionable findings.
- Applied and verified the three managed executables, recovered 45 stalled exact
  sessions, and verified 46 unique rendered `--auto` sessions while preserving
  Herdr owner/server PIDs `2974` and `3109`.
- Left the duplicate pane open at its shell while retaining that session identity
  in the active operator pane. Gate commits: `01ef8fa`, `828c539`, `36715c4`,
  `1980b9b`.

## 2026-08-22 - Native Herdr Ownership

- Pinned and installed native Herdr 0.8.2 under `~/.local/bin` with SHA-256
  verification, exact protocol checks, bounded live handoff, and rollback.
- Kept the Aqua LaunchAgent owner alive across handoff, added five-probe
  tolerance, and made unexpected server disappearance restartable.
- Live deployment exposed repeated post-handoff shutdowns and session restores;
  recovery finished with 54 panes, 46 live session identities, native server PID
  `47444`, LaunchAgent owner PID `73813`, and a three-minute stable ownership soak.
- Validation passed 75 affected tests, rendered shell and plist checks, and an
  independent final review with no actionable findings. Gate commits: `12f402a`,
  `9020e21`.

## 2026-08-18 - Canonical Ticket Migration

- Migrated completed shell-auth work records to independently validated PM
  Kernel tickets with original row provenance.

## 2026-07-30 - V3.35 Documentation Reconciliation

- Added the missing Engineering Profile and completed AUTH-011 Gate Ledger,
  ordered history newest-first, and archived the completed AUTH-011 start plan.
  Credential precedence and deployed Aqua LaunchAgent behavior are unchanged.

## 2026-07-28

- Made unmanaged Herdr handoff fail without stopping the active server so chezmoi keeps the deployment retryable.
- Replaced unreliable `herdr status server` exit-code checks with structured `running` status in the loader and owner wrapper.
- Added a bounded managed-server shutdown wait before LaunchAgent bootstrap.
- Validated three focused tests, rendered shell syntax, targeted chezmoi deployment, a running Aqua LaunchAgent, Keychain access, and Herdr-mode `op-session`.
- Gate commits: `e858602`, `4a05198`. Deployment: local macOS Aqua session.

## 2026-07-15

- Made Keychain diagnostic capture compatible with inherited Bash `noclobber`.
- Added a rendered-helper regression test proving Herdr service-token validation succeeds under `set -C` without exposing credentials.

## 2026-07-13

- Preserved actionable macOS Keychain errors while keeping service-account tokens out of output.
- Added Keychain Access repair guidance after `security -w` interactive input truncated the service-account token to 128 characters.
- Added a credential-free Aqua LaunchAgent after RCA found the headless persistent Herdr server could not access the login Keychain.

## 2026-07-02

- Changed Herdr secret loading to use `OP_SERVICE_ACCOUNT_TOKEN` from the environment or a machine-local macOS Keychain service/account.
- Herdr panes now fail fast instead of attempting delegated desktop `op signin`.
- Added explicit `Automation` vault scoping for the `Shell Secrets` item fetch required by service accounts.
- Changed the default `ShellSecretsItem` id to the copied item in `Automation`.
- Changed `secret` to source sibling `op-session` directly so existing panes do not need `hash -r` after deploys.

## 2026-06-22

- Created shell auth startup spec after RCA found stuck `op read` processes and Herdr auth fanout.
- Removed Herdr profile auto-hydration so restored panes do not run `secret` automatically.
- Added bounded 1Password CLI execution and session-cache locking for `secret` / `op-session`.
- Changed Clockify SketchyBar polling to use only cached/env API keys; poll loop no longer calls `op read`.
- Removed Databricks `onepasswordRead` template calls; `secret` now exports Databricks env vars.
- Verification: shell syntax checks passed; `secret` with `OP_TIMEOUT_SECONDS=2` failed fast in non-TTY.
