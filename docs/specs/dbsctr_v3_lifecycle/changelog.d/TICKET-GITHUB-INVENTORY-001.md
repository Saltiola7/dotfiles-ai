## TICKET-GITHUB-INVENTORY-001 — Prepare the GitHub tracker inventory

Scan up to 5,000 mixed GitHub rows and 500 issues; require an empty final
page. Preserve the existing Forgejo limits. Project verified, mapped GitHub
issues with stable observation revisions and render a dated, privacy-checked
status comment for #450. Callers supply approved public rows and the
repository's publication identifier patterns. The state digest excludes the
display date so unchanged rows need not produce a new comment.

Validate with offline readback and renderer tests, loopback pagination,
the pinned Python type checker and the repository's publication checks.
Deliver the source as a draft pull request to `main`; verified merge
completes the slice. No installation, restart, or data migration is required.
Revert the source to roll back. Live publication and managed tracker writes
require the separate GitHub Issues qualification.

## Visual Evidence

See the [inventory flow and text equivalent](../../../initiatives/engineering-ticket-reconciliation/GITHUB-STORY-INVENTORY.md#visual-evidence).
Quantitative evidence is inapplicable: pagination limits are policy bounds.
