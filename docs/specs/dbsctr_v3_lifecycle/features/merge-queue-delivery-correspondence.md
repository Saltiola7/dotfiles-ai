# Merge Queue delivery correspondence

Owner: lifecycle maintainer for post-merge receipt admission and merge-latency
readback. Moving-base and target-turn retain ownership of pre-launch approval
and active protected-candidate advancement (see the moving-base Discovery
checkout at `71210c2b`). This slice does not change `begin`, queue ordering, or
retirement eligibility.
Profile: [lifecycle](../PROFILE.md). Risk: critical. The operator's retained
audit reports 196 of 200 completed cycles without merge latency; Discovery has
not independently attributed every missing sample to Merge Queue. Use local
sanitized cohorts to establish coverage; no historical credit from counts alone.

This extends [rebased delivery](rebased-delivery.md) and
[completion reconciliation](workflow-completion-reconciliation.md).
Keep version-1 exact-tree and version-2 per-commit rebase correspondence.
One squash cannot satisfy a one-original-to-one-landed mapping. A terminal
group SHA or matching PR description cannot prove an individual contribution.

| Input or event | Accepted proof / refusal |
|---|---|
| Native settled rebase | Existing per-commit replay and original-to-landed attribution remain mandatory. |
| Native queue squash for one PR | Authenticate repository, PR head, exact queue base, tested candidate and landed object using native observations. Require a bounded deterministic isolated replay of the full ordered source contribution onto that base and exact resulting-tree equality. Bind the squash as one landed contribution with immutable original evidence, not as fabricated individual commits. |
| Queue group or target advances | Require authoritative per-PR position, predecessor and result before proving a contribution; otherwise return typed unavailability. Verify actual ultimate-default inclusion even after subsequent target advances. No cross-PR attribution based on matching content. |
| Failed or interrupted proof | Preserve prior evidence and retained source. Read-only preview reports availability; exact approved append and crash recovery use existing immutable receipt custody. Unverified provenance, unknown Git transformations, unsupported source shape or ambiguous replay never pass. |
| Retirement or latency query | Verified native merge time and publication time may feed the existing aggregate. Receipt admission and retirement eligibility are separate: preserve every existing data, session, DVC, source retention and cleanup predicate; no automatic deletion. |

**Text Equivalent.** Evidence moves from the authenticated native producer
and actual Git objects through a bounded no-network Git replay to a private
verified receipt. The result proves one PR's attributable effect, not merge
permission, CI compliance, review, or retirement. Replay may not execute
repository hooks, filters or merge drivers or mutate the original worktree.
Rollback stops new admission and keeps compatible readers and all receipts.

## Qualified GitHub observation

An authenticated representative squash delivery showed the same commit as both
the successful Actions `merge_group` run's `head_sha` and the merged PR's
`mergeCommit.oid`. The native queue ref identified the target, PR number, and
queue base; that base was also the landed commit's sole parent. The PR's queue
and merge events linked the landing to the PR, and isolated replay of the exact
PR head against that parent reproduced the candidate and landed tree.

For this shape, correlate the authenticated PR, queue events, workflow run,
and Git objects in the same repository. Verify that the run tested the exact
candidate, that the queue ref identifies the PR and agrees with the parent,
that replay matches the tree, and that the landed commit remains on the
ultimate default branch. A queue ref name, successful check, or matching tree
alone cannot establish correspondence. Refuse grouped or other queue shapes
without independent native evidence of the PR's individual contribution.

Use `complete-external --cycle-id ID --pr-number NUMBER --expected-head HEAD
--expected-merge MERGE --proof merge_queue_squash --preview` with a frozen
publication. Append with the same pins and proof selector plus the exact
receipt digest and approval. The existing schema-2 observation stores the
queue evidence under `delivery.queue`; existing exact-tree and rebase
records retain their formats.

## Validation and promotion

Use disposable real Git graphs and native-provider doubles: nonempty bounded
squash with unrelated base edits, exact existing rebase and merge paths,
group ambiguity, conflicting integration, wrong head/base, stale observation,
old-format readback, race, crash/retry, and unchanged retirement refusal.
Use the authenticated observation to qualify the source contract. Validate the
implemented collector against an independently owned native route before
consumer enrollment. The
[applicability plan](../../../initiatives/dbsctr-cycle-speed/QUEUE-RECEIPTS.plan.json)
does not authorize enrollment or live queue actions.

### Published benchmark correction

PR #517 changed the helper bytes while the CLI benchmark fixture still
identified the protected base's helper. Refresh the fixture's exact helper
digest after checking the CLI workload outputs, and run the committed-source
smoke cohort. Retain source identity checks and the existing help oracles
when their outputs match. Re-run required CI on the corrective PR head.

## Visual Evidence

Boundary, interaction, state, data/trust, schema and dependency: required
table and Text Equivalent above (what correspondence can be recorded?).
Quantitative: not applicable to proof admission; reported cohort counts
are audit context, not an independently qualified causal estimate.
Lifecycle owns updates when proof inputs, formats or retirement rules change.
