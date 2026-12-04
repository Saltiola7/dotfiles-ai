# Guide operators to the correct draft merge observation

Owner: lifecycle maintainer. [Engineering Profile](../PROFILE.md).
Initiative: `lifecycle-tooling-reconciliation`, INT-005 (A5).
Existing authorities: [verified merge completion](draft-merge-completion.md)
and [post-delivery receipts](post-delivery-receipts.md).

| Successful Final Push route | Operator guidance |
|---|---|
| Ordinary GitHub draft delivery, including a verified publication retry | Publication completes the source cycle. After the PR merges, preview an observation with `dbsctrctl complete-external --post-delivery --cycle-id ID --pr-number N --expected-head MERGED_PR_HEAD --expected-merge MERGE_COMMIT --preview`. |
| GitHub draft with `verified_merge`, including an identical retry releasing its pointer | Publication leaves the cycle in `awaiting_merge`. After the PR merges, preview with `dbsctrctl complete-external --cycle-id ID --pr-number N --expected-head MERGED_PR_HEAD --expected-merge MERGE_COMMIT --preview`. |
| Branch or local-only delivery, or unsuccessful publication | Emit no GitHub merge guidance. |
| `final-push` in a checkout with no active cycle | Explain that a published cycle is selected explicitly with `status --cycle-id ID --json`. Do not guess a historical record or retry publication. Preserve the nonzero exit. |

Substitute the stored cycle ID and PR number only. The operator supplies the
actual merged PR head and merge commit from GitHub; the published head is not
assumed to be the merged head. Print supplemental guidance on stderr to preserve
the existing publication result on stdout. Preview does not merge, advance a
cycle, or grant approval to write a receipt. Retain all existing completion
states, proof and approval semantics; no new GitHub request is needed to print
the guidance.

Test both success routes, ordinary recovery, an identical frozen-publication
retry, and the no-active and non-draft cases. Reuse the existing native Git and
synthetic GitHub fixtures. Check that stdout and state remain compatible and
that the suggested preview parses with synthetic merge pins. Source-only draft
PR; Kernel, Review/Integrate and Maintain/Retire apply. No deployment or merge
is performed by this feature.

## Visual Evidence

Boundary, interaction, state and data/trust: the table shows how the retained
publication selects the next operator command. Schema: existing record and
receipt types. Dependency/deployment: requires A4 source delivery; activation
is separate. Quantitative: no measured claim.

**Text equivalent:** Final Push describes the recorded cycle outcome and tells
the operator which read-only preview to use after a merge. Native merge pins
come from GitHub, and the applicable existing approval governs any subsequent
write. The lifecycle maintainer owns this contract and updates the table if a
delivery route or preview interface changes.
