# Linux user History projection refresh

Owner: distribution maintainer. Profile: [distribution](../PROFILE.md). This
elevated-risk source-only slice extends the [macOS schedule](history-projection-refresh-schedule.md)
without changing it. The operator reports an unavailable index on a managed
Linux workspace. That observation motivates scheduling; it does not prove the
selected native database is readable or that a refresh would produce a valid
generation. [V2 projection authority](../../dbsctr_v3_lifecycle/features/history-v2-projection.md)
continues to own both decisions.

| Situation | Required behavior |
|---|---|
| Linux user manager available; refresh disabled | Default off. Do not start, enable, or retain an active owned timer. Existing macOS, OpenCode, and other units remain untouched. |
| Owner enables the managed schedule | Use the existing `history_projection` settings and bounds. Render a dedicated timer and user service through chezmoi. Default `OnCalendar` is daily at 04:30 in the manager's local timezone; a persistent timer coalesces missed firings to at most one catch-up. Never change lingering or login policy. |
| Timer fires or the owner requests its unit | Run the installed refresh wrapper at low CPU and I/O priority under the user manager. Resolve the existing per-user data and state roots explicitly, including the enrolled remote volume. Missing, unsupported, or ambiguous authority fails closed; never search other users, homes, or sessions. |
| A refresh already owns the lock | Reuse the wrapper's same lock and lifecycle single-flight; no overlapping work or replacement of the in-progress summary. |
| A run hangs, fails or sees bad data | The wrapper bounds process-group termination and emits only the existing bounded summary. The service also bounds the full unit control group, including termination grace; the configured hard cutoff never exceeds 3,600 seconds. A oneshot uses a start timeout with grace budgeted inside that ceiling. Only the lifecycle helper may promote a validated generation. Prior valid data and its original age remain; a privacy-invalid prior generation remains unavailable. |
| Source is installed, disabled or rolled back | Source installation is separate from activation. At an approved host window, enable or disable only the owned timer. Disabling future runs lets an active run finish unless separately authorized to stop it; do not remove snapshots, captures, summaries or tombstones. Restore the prior unit pair or leave the scheduler disabled. |

**Text Equivalent.** The opt-in timer triggers one user service, which owns one
low-priority wrapper invocation over the existing bounded lifecycle refresh.
Only a successful lifecycle promotion changes snapshot freshness. A missed
schedule, busy skip or failure cannot cause synchronous refresh on query paths.
Logs and machine output never include source content, private paths, account
identities or raw exceptions.

## Build and validation

Change only the refresh wrapper and its owned managed Linux unit, enablement
and rendering boundary, affected fixtures, and reviewed distribution artifacts.
No CLI or projection schema changes, provider calls, packages, root setup,
OpenCode restart, feature activation, or routing changes. Keep configuration
handling identical to the existing contract where shared. Render disabled,
enabled, unsupported-host and macOS fixtures; verify local-time calendar,
catch-up, priority, ownership, single flight, deadline through cleanup,
failure, restart, and no-deletion rollback. Run
`tests/test_history_projection_refresh.py` and affected distribution tests;
native full CI and public-tree checks remain required.

The [source plan](../../../initiatives/dbsctr-cycle-speed/LINUX-HISTORY-REFRESH.plan.json)
requires all kernel gates, Review/Integrate and Maintain/Retire. Release,
Deploy and Operate do not apply to this draft source delivery. Separate
host acceptance must show the same uninterrupted shared service instance,
matching unit identity, successful valid index readback, and both summary
interfaces using metadata only; a safe typed refusal is a failed recovery
qualification, not a successful empty report.

## Visual Evidence

Boundary, interaction, state, data/trust and dependency/deployment: required
table and Text Equivalent above (which owner can start, promote or stop?).
Schema: not applicable; existing formats stay unchanged. Quantitative: not
applicable; the deadline is a requirement, not measured timing. Distribution
owns updates when schedule, activation, custody or timeout behavior changes.
