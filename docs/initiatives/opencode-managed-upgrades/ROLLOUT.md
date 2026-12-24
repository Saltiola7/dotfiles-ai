# Roll out the managed OpenCode service

This is the post-merge acceptance contract for the operator's account on five
machines. Machine identities, access details, private preimages and live
observations stay outside Git. Match each role to its approved target before
acting. Recheck every observation at deployment. Do not sign in, boot a
machine, change a host policy or operate another account to finish the list.

## Target decisions

| Target role | Discovery evidence | Required disposition |
|---|---|---|
| Try Omarchy desktop | Native daemon outside the shared unit; working and stranded terminals point to different addresses | Stage the stable desktop address. Transfer only the working server to systemd at that address in a quiet window. Leave previously stranded terminals untouched. |
| RHEL remote user | Unit, registration and listener agreed. Clients started before the server had connections to its replacement. Idle timer active. | Install the reviewed command and verify the healthy owner in place. Preserve the per-user address, timer and watchdog. Do not restart a healthy service to demonstrate reconnection. |
| Arch Linux ARM desktop | Native installation and running service; old distribution and personal projections omit the unit and ordering | Check the actual OS data and both projections. Prove version compatibility before handback, then repair personal ordering. |
| Legacy Omarchy desktop | Legacy executable and lock; two distinct databases, including journal or WAL state; missing ordering | Critical migration below. Preserve both stores. Verify the native service before personal ordering. |
| Unreachable Omarchy desktop | No live state established | Keep pending until reachable. Verify identity, owner, platform and state from scratch. Route newly discovered legacy or conflicting state to review before mutation. |

The live socket observations establish attachment at inspection. They cannot
prove fresh content reached a selected conversation. The
[isolated qualification](../../specs/dotfiles_ai_distribution/features/opencode-managed-upgrades.md#qualification)
must prove that behavior before rollout.

## Preflight and staging

1. Verify PR identity, merge and target inclusion. Pin the reviewed revision
   for the selected owner. Verify the account, host identity, user manager,
   configuration source, effective profile and state root. Use existing trusted
   connections only. Check the actual deployed binary and APIs, effective
   unit/drop-ins and environment, listener and client generations. A stale
   registration, enabled flag or process name alone proves nothing.
2. Preview only the relevant distribution targets with their managed chezmoi
   configuration. Check source divergence, local edits, user ownership, modes,
   tool availability, free space, missing prerequisites, and the complete
   rendered diff including hooks. Preserve unrelated changes and refuse
   conflicting paths. Save private reversible preimages and the original unit
   state. No broad apply, reset, background repair or forced overwrite.
3. Stage only the verified command, launcher, helpers and service projection
   needed by that profile. Reload the user manager when unit definitions
   change. Verify the effective command, environment, readiness check and
   expected address. Repeat the targeted preview and check for drift.
   Installation alone must not run an upgrade or restart a healthy process.
   Desktop activation remains with graphical login. Preserve RHEL boot,
   observer and watchdog enrollment; do not change lingering or hold writers.

## Supervised ownership repair

Apply the [command's identity, activity and compatibility checks](../../specs/dotfiles_ai_distribution/features/opencode-managed-upgrades.md#decisions-at-each-step)
to the actual registered owner. For handback establish native daemon identity
independently of the inactive unit. A compatible existing server can cause the
desktop start condition to skip. Inspect ownership again after every transition.

| Observation | Decision |
|---|---|
| Healthy user unit already owns the server | Keep the generation, endpoint and clients. Recheck after staging. A running predecessor at a different address needs a later supervised transition; stage only. |
| Verified native daemon outside the shared unit | Work from a shell independent of the target server. Require a quiet window, unchanged client cohort, proven same-address and authentication continuity, and a recovery path. Recheck just before the owner stops the verified daemon gracefully through its native control. Once it has exited and released the address, start the shared unit once. |
| No running service | Confirm genuine absence, compatibility and a free address. Follow the profile's normal activation owner. A stopped desktop stays staged until an authorized start; never make an upgrade command bootstrap an absent service. |
| Owner changed, work is active, port differs, identity or compatibility uncertain, unsupported old activity API, or readiness fails | Leave the target pending. Preserve existing processes and data. If the stop already succeeded, follow recovery below and report the exact failed phase. |

Never stop `herdr.service`, signal a process group, inject input, relaunch a
client, install a forwarding bridge or run native `service restart` to transfer
ownership. A session running on the affected server cannot supervise its own
stop. Include only terminals already attached to the verified working endpoint
in the handback comparison. Count previously stranded terminals separately;
their repair is out of scope.

## Legacy migration

This target has its own critical review and stop conditions. A missing process
or a newer file timestamp cannot identify the authoritative database.

1. Establish the deployed wrapper, resolved XDG routing, state marker, active
   readers and writers, legacy owner, lock, migration history and native
   compatibility. Verify which store the operator uses. Preserve both stores
   separately and stop for an owner decision if the evidence disagrees.
2. Require quiescence and sufficient space. Make independent private, consistent,
   restorable backups including relevant WAL, journal and companion files,
   permissions, configuration and executable/lock history. Verify integrity and
   rehearse recovery on disposable copies. No service may open the originals
   with a new runtime before compatibility and recovery are proven.
3. Use the established missing-only `opencode-install` bootstrap for the
   reviewed native owner. Preserve the authoritative state route, history,
   authentication and the inactive store. Verify a single effective launcher,
   safe legacy retirement, session continuity, unit readiness and repeat apply.
   Never merge stores, infer a winner, delete files, re-enable a competing
   updater or silently fall back to a new empty database.

## Personal ordering and acceptance

Once distribution verifies on a desktop, the host maintainer checks the
personal source and `tests/test_omarchy_herdr_login.py` against the installed
helper and role, including native ARM64. Preview the existing
`private_dot_config/systemd/user/herdr.service`. Apply just the missing
dependency from its owner when safe. Verify `Wants=` and `After=` include
the shared unit, retain graphical ordering and avoid `Requires=`. Reload
without bouncing Herdr. Preserve existing processes and the plain-shell
fallback. A prerequisite mismatch blocks this target. Use the next normal
operator login for startup timing evidence; do not force logout or reboot.

For each machine record privately the selected revision, checks, versions,
pre/post generations, address comparison, attachment counts, integration
health, pending work and recovery evidence. Require authenticated readiness,
one owner, the same previously working client processes connected to that
owner, and no unexpected configuration drift. Do not collect terminal text or
generate live conversation traffic. Report staged, verified, pending and
failed targets separately. Neither CI nor a partial rollout closes the fleet.

## Recovery and retirement

Stop at the first unsafe transition on a target. Preserve a running owner on
installer failure or deferred activation. After failed startup, inspect only
bounded private diagnostics, version and state compatibility, contention and
systemd limits. Do not reset limits or start another daemon. Reverse affected
managed configuration from verified preimages, personal ordering first if
withdrawing the shared service, then reload the user manager. Re-establish
one compatible owner at the preserved address in a supervised quiet window
and repeat the same checks. If binary or schema rollback is uncertain, retain
all evidence and escalate. Never overwrite current data with an older snapshot.

Retire the command through the distribution owner. Remove dependencies before
units, preserve working listeners until coordinated withdrawal and leave native
state, backups, credentials, history, terminals and unrelated projections intact.

## Visual Evidence

Boundary, state, interaction and dependency/deployment are required: the target
and repair tables show which owner can act and when to stop. Data/trust is
required: the legacy sequence shows how each original store stays under the
user's control through backup, rehearsal and cutover. Schema is not applicable:
no schema design or automatic conversion. Quantitative is not applicable:
the inventory is a checklist, with no measured comparison.

**Text Equivalent:** Check the merged revision and each user's actual service.
Keep a healthy owner. Transfer a verified native daemon only when quiet and
able to retain its address. Unreachable or uncertain targets wait. The legacy
owner protects and tests both stores before any migration. Personal ordering
follows a verified desktop service. The distribution coordinator and host
maintainer update these decisions with the manifest when deployment, ownership
or recovery requirements change.
