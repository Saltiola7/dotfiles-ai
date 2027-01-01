# GitHub Issues qualification

`TICKET-GITHUB-ISSUES-001` · DBSCTR 3.30 · elevated · Python and Security.
One Build primary owns this slice for `Saltiola7/dotfiles-ai`. Reuse
[guarded upkeep](GUARDED-UPKEEP.md), [inventory](GITHUB-STORY-INVENTORY.md)
and the [lifecycle profile](../../specs/dbsctr_v3_lifecycle/PROFILE.md).

## Observations and scope

The [tracker index](https://github.com/Saltiola7/dotfiles-ai/issues/450#issuecomment-8287800716)
links merged #556. The repository scan reached an empty page after 556 rows.
One journaled create discarded its response. Immediate recovery did not
verify; a fresh coordinator used the same journal, scanned 557 rows through
an empty page, and verified a single matching [test issue](https://github.com/Saltiola7/dotfiles-ai/issues/557)
by direct read. No second create. This establishes supervised recovery only.

Keep automatic sync disabled. Bind the outcome `engineering-ticket-reconciliation`
to #450 for visibility and PR linkage only. Preserve #451 closed, #452–#454
parked and all original descriptions. Exclude #439 and #557 from business
adoption. No board, host, credential, workflow or other provider changes.

## Qualification contract

Implement a supervised GitHub qualification path using the existing declaration,
approval, journal, coverage and readback contracts. Add the root `AGENTS.md`
declaration reference and `dbsctr-tracker.toml` for issue descriptions only.
An enrollment alone authorizes nothing. Require independent repository, operator,
target and field approval; explicitly map the test work to #557 for the
disposable full-description exercise only. Verify the native repository ID,
issue ID, node ID, author, state, title and original body against retained
evidence. Never send a create during this slice.

The bounded live exercise, subject to explicit operator approval, permits
one test comment on #557 to verify preservation, one body-only update
adding a qualification note and one guarded restoration of the original
body. Retain the comment as evidence. No automatic closure or retries.
Use an exclusive writer, durable intent before dispatch, a finite deadline,
fresh full readback and one attempt per effect. Restrict transport to the
approved GitHub repository and issue. Hold if scope, identity, complete
coverage or faithful readback cannot be established. Do not claim a
repository-restricted credential from account permissions alone.

## Visual Evidence

**When may the supervised writer advance?** Lifecycle owns this table;
refresh it when the write contract changes.

| Given | When | Required observation |
|---|---|---|
| Complete inventory and explicit mapping | Resolve #450 and #556 | Verify the canonical issue and merged PR link without updating the issue. |
| Missing approval, ambiguous inventory, changed revision, closed issue or wrong target | Plan an effect | Hold before any write. |
| Approved open test issue | Apply and restore the description | Send only the body; verify each result and preserve title, comments, labels, assignees and state. |
| Competing edit or uncertain response | Reconcile the journal | Re-read without retry. Never restore over a different body. Retain unresolved evidence privately. |
| Original body restored | Replay the finished exercise | No additional write. |
| Repository-local declaration and instructions | Preview managed files for Omarchy and RHEL | Neither root file is a home-directory target. Preserve existing managed instructions and tracker settings. |

**Text equivalent:** Only the pinned open test issue can change. Reject stale
input before dispatch and report observed races afterward. Fresh narrow writes
cannot guarantee atomic exclusion of human edits. Disable the exercise on
failure and retain the journal for operator recovery. Quantitative charts
are inapplicable; write counts are safety limits.

## Build handoff and evidence

Writable scope: the two root declaration files, `.chezmoiignore` solely to
exclude those files from installation, GitHub qualification code
under `private_dot_config/dotfiles-ai/engineering_ticket_upkeep/`, affected
`tests/test_engineering_ticket_*.py` and the cycle changelog fragment. Reuse
the shared coordinator. Keep evidence private except sanitized outcomes.
Add a regression in `tests/test_engineering_ticket_declaration.py` using
`chezmoi managed` with isolated Omarchy and RHEL settings. No apply.
Test the table with injected transport, including competing edits, interrupted
dispatch and replay. Run early publication checks, Python 3.14 compilation,
pinned `ty` on affected files, the frozen tracker suite including
`tests/test_synthetic_jira_reported_shape.py`, and hosted `test (3.14)`.
Operate requires actual supervised evidence and verified restoration.
Use [the plan](GITHUB-ISSUES.plan.json) and verified draft PR delivery to
`main`. Revert source and declaration together if needed; retain all claims.
Keep Jira writer alignment blocked until this slice is verified.
