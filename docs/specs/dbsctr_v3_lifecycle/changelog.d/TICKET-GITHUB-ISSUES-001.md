## TICKET-GITHUB-ISSUES-001 — Qualify supervised GitHub issue edits

Keep the tracker declaration and instructions in the repository. Omarchy
and RHEL managed-file previews exclude both root files. Automatic sync
stays disabled.

The supervised exercise on #557 retained one comment, changed only the
description and restored the original Markdown. Replay issued no writes.
The caller supplies a locked, time-limited transport. A pending attempt
requires readback before proceeding; never repeat a dispatch after an
uncertain response. GitHub edits can race with human changes between
the final read and dispatch. Stop on observed drift and retain the journal.

Validate with the tracker tests, type checks and live readback. Revert the
declaration, exclusions and qualification source together to retire the
exercise. Preserve the journal and comment.

## Visual Evidence

See the [qualification table and text equivalent](../../../initiatives/engineering-ticket-reconciliation/GITHUB-ISSUES.md#visual-evidence).
Quantitative evidence: the exercise posted one comment and made two
description updates, including restoration. Replay made zero writes.
