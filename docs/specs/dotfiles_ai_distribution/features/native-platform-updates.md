# Native platform-local tool updates

## Remote platform successor (RRW-002)

[RRW-002](remote-user-rollout-runtime.md#approved-rhel-successor-rrw-002)
targets RHEL 10 x86_64 for new standalone remote qualification, with UBI 10
userland evidence and separately owned live-RHEL acceptance. Implementation and
qualification are pending. The SSD source-parity contract below retains its
original scope and evidence; prior CentOS results are not relabelled as RHEL
results. This platform transition does not change native installer ownership,
activate services, or authorize a rollout of existing hosts or Lima guests.

## Explicit managed Linux upgrade

For qualified desktop and RHEL user services, the
[managed upgrade contract](opencode-managed-upgrades.md) defines one explicit
`opencode-upgrade` invocation. Native installation and activation by the
systemd user manager remain separate steps. The command verifies ownership
and checks for active work again before requesting a restart. Existing native
commands and bootstrap retain their behavior. The
[rollout contract](../../../initiatives/opencode-managed-upgrades/ROLLOUT.md)
governs supervised Linux handback and the legacy transition independently of
the historical platform limits below.

## Explicit guarded preparation

[Guarded OpenCode maintenance](opencode-safe-maintenance.md) provides source for a
separate `opencode-maintenance` command and read-only V2 observer. Preparation
preserves private checkpoint generations and reports safety blockers; it does not
invoke an installer or service command. `apply` and `recover` always refuse until
native preservation capabilities are qualified. Existing native update/restart
commands remain unchanged and do not automatically enter this workflow. Live
observer installation can rebuild plugin registrations and therefore requires a
separately approved deployment. The linked contract owns its CLI, storage bounds,
retention and visual evidence; native installer ownership below is unchanged.

## Source-parity successor (SSD recovery INT-048/049/050)

The [OpenCode platform-parity contract](../../../initiatives/ssd-toolchain-recovery/OPENCODE-PLATFORM-PARITY.md)
resumes source-only implementation for macOS ARM64, managed Fedora aarch64 guests
and CentOS Stream 10 x86_64 remote users, preserving the existing Linux workstation
role and unsupported routes. Reuse existing native wrapper/bootstrap/service guard
for supported Linux arm64/amd64; no new updater/dependencies. Native installer is
missing-only, does not modify PATH, and preserves healthy newer executables on apply.
Selected native routes refuse legacy mutating/recovery/admission entrypoints before
restoring or revalidating the old owner. Root sandbox guards check readiness then
delegate exact argv; only the managed wrapper handles Herdr interactive `--auto`.
Existing platform state and sandbox markers remain unchanged. Local native update
never requires fleet equality or implicitly restarts the shared service.

This supersedes the historical Linux/guest exclusions below **only for source
preparation**. Source Deploy/Operate are N/A because no environment changes;
Maintain/Retire remains required for regression, no-downgrade and migration handoff.
Separate activation stays Discovery-owned OPEN with required Deploy/Operate after
remote identities/consumers and retained guest provisioning drift are resolved.
No deployed Linux qualification, live owner retirement or permission to boot,
repair SSH, apply, install or restart is implied. No schedules, Codex, OS, Python
or hibernation changes. Historical exclusions and registered-cycle authority remain.
The seven-concern Visual Evidence Plan and accessible text equivalent for this
successor are canonical in the linked contract; the historical plan below remains.

## Historical live-transition scope

Current deployment scope is further narrowed by SSD recovery INT-024: all remaining
guest work is deferred. Activate only macOS ARM64 in this continuation; retain
guest and Linux x86_64 routes and their unfinished qualification evidence.

Status: approved successor policy; implementation and live transition pending.
Authority: SSD recovery Initiative INT-003 and INT-013 through INT-015.
Profile: ../PROFILE.md. Product Intent: ../PRODUCT.md. Risk: elevated.

## Policy and precedence

For future OpenCode and Codex maintenance, this contract supersedes fleet-wide
update-on-apply, fixed package-lock launch authority, and custom updater ownership
in `opencode-rolling-stable.md` and `codex-rolling-stable.md`. It does not declare
their deployed implementations removed or reclassify their historical results.
Registered cycles retain their committed authority. Completed V2 conversion and
its archives, admissions, failed attempts and post-cutover work remain preserved.

The original rolling-stable Initiative's INT-001/003/005 fleet-convergence policy
is superseded for future maintenance. INT-002's artifact-owner choice and INT-008's
custom rejection-digest mechanism become historical implementation choices.
INT-004's no-implicit-restart outcome remains: binary installation and explicit
service restart are distinct. INT-006 state isolation, INT-007 compatibility
validation and INT-009 preservation of legacy rollback evidence remain obligations,
adapted to native ownership. INT-032's deferred periodic/idle automation is not
activated by this successor. One-time V2 migration/retirement obligations remain.

## Ownership and behavior

One upstream-supported installer owns each tool's executable on each platform.
Chezmoi owns bootstrap declarations, configuration, state routing and missing-volume
guards. Native installer targets must be distinct from managed guard paths.
No cross-platform transaction or host/guest version equality is required.

The current transition is limited by SSD recovery INT-023 to macOS ARM64 and Fedora
ARM64. Linux x86_64 activation is explicitly deferred and retains the existing
installer/launch route. One-owner-per-platform remains invariant; do not retire
shared legacy helpers still required by the deferred platform. Rendering and caller
checks must prove platform-local selection before ARM64 deployment.

| Given | When | Required result |
|---|---|---|
| Existing native installation | Chezmoi reapplies | Preserve selected current executable; no pinned downgrade or competing owner |
| Missing installation and available state root | Bootstrap runs | Install a supported stable release; report failure if no healthy executable exists |
| Local native update requested | Installer runs | Only invoked platform changes; unrelated platform availability is irrelevant |
| New OpenCode binary with old running service | Installation finishes | Service continues until explicit restart; report installed and running versions separately |
| Missing or wrong external volume | Supported launch/bootstrap runs | Refuse before creating fallback state or package directories |
| Interrupted update or incompatible candidate | Recovery is considered | Preserve current state; diagnose actual binary/service state, never overwrite current database with old snapshot |
| Historical package lock | Qualified ownership transition completes | Lock no longer gates future native launches; historical evidence remains retained |

OpenCode uses native notify/manual-update policy, including local `/update`.
Automatic installation, periodic fleet polling and idle-session restarts are not
requested. Codex uses native explicit `codex update` with the selected
`CODEX_INSTALL_DIR` exported through the managed launch environment. Its native
daemon policy must disable automatic installation independently of startup update
notifications. For qualified 0.160.1, merge `updater.autoUpdateEnabled = false`
into `$CODEX_HOME/app-server-daemon/settings.json`, preserving unrelated settings.
Requalify the interface on later releases; do not edit native package-selection
markers as a substitute for policy. Running-service persistence remains a gate.
Package-manager lag is reported rather than hidden by adding a second installer.

Retain existing XDG and CODEX_HOME locations, credential boundaries, config
projection, exact-session selection, Herdr health/pacing and guest sandbox checks.
Maintenance subcommands must receive their native arguments without interactive-only
flags appended by wrappers. Direct service startup must use the same state policy.

## Transition and validation

Prove isolated installation, real version-to-version native update, service restart,
exact synthetic session persistence, guarded launch, absent-volume refusal and twice
repeated targeted chezmoi apply before live ownership retirement. Follow with
boundary-local authenticated and operator UI recovery checks. Preserve an exact
private pre-change inventory. Historical V2 admission does not qualify native updates.

Current evidence lives in the SSD recovery `findings/native-updates.md`: native
updates on macOS/Fedora ARM64 and synthetic session persistence pass. Linux requires
`which` for the inspected OpenCode installer. x86_64 runtime qualification remains
deferred. Native interactive update, complete ARM64 wrapper/service integration
and managed reapply remain pending.

Kernel, Review/Integrate, Deploy, Operate and Maintain/Retire apply. Release is not
applicable because no independent package is published. No gate is passed by this
policy document. Concrete writable paths, dependencies, committed applicability plan
and fresh operator-confirmed registration are required before implementation.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary | not_applicable: installer/chezmoi/platform ownership is explicit in prose |
| Interaction | required: transition and validation sequence above |
| State | required: behavior table above |
| Data/trust | not_applicable: state stays in place within existing boundaries |
| Schema | not_applicable: no new persistent schema selected |
| Dependency/deployment | not_applicable: local-only mutation and serialized transition are explicit |
| Quantitative | not_applicable: no comparative measurement claimed |

**Text Equivalent:** bootstrap and update use one native owner per platform while
managed guards retain state boundaries. Installation does not implicitly restart
OpenCode. Qualification precedes live retirement; failures preserve current data.
Canonical source: this contract. Owner: distribution maintainer. Update trigger:
installer, launch, state, activation or recovery semantics change.
