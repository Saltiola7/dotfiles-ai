# Give each worker its own files

**Proposed lifecycle contract · INT-007 through INT-010.** Keep the existing
artifact names and draft approval protocol. Let a repository choose smaller
units of change without weakening ownership checks.

## Changelog review

`dbsctrctl review-artifact CHANGELOG --result changed --reason REASON --path PATH`
selects exactly one of these repository-relative spellings, derived from the
active record:

- `docs/specs/<context>/CHANGELOG.md`
- `docs/specs/<context>/changelog.d/<cycle_id>.md`

Preserve the `CHANGELOG` review key, reason, timestamp and exact path. Keep
README and legacy BACKLOG behavior. Use literal paths and the existing safe
path checks. Reject spelling or case aliases, another context or cycle,
traversal, symlinks in any component, missing files and non-regular objects.
Never infer the selection from a glob. An unchanged review remains valid
during work; completion still requires `changed`. A fragment carries the same
outcome, validation, exceptions, commit references, deployment disposition and
intended target as the shared entry. Keep the shared history in place. No
automatic concatenation, generated index or simultaneous edit is required.

**Review question: which change can earn credit for the selected entry?**

| Given | When | Then |
|---|---|---|
| Work in progress | An earlier Gate Commit has no selected entry | Keep normal incremental commits possible. Do not require a completion entry on every gate. |
| Changed review before commit | A Gate Commit records the chosen path | Verify the staged regular blob, path, evidence and cycle diff before commit, then verify the committed object. A working copy alone cannot count. |
| Entry committed first | Review selects the file later | Verify the same facts from the recorded Gate Commit and current tree. An unrelated commit or preexisting file supplies no credit. |
| Chosen entry already recorded | A later Gate Commit reconciles, deletes, moves or reverts it | Preserve the owned change or block credit. Never count an incoming-only edit, a deletion listed by Git or a sibling's fragment. |
| Ready to publish | Final Push or equivalent completion validates the source | Recompute the accepted path from record identity, require the regular blob at the validated tip, a net change from the cycle baseline and an owned Gate Commit contributing the change. Check before any write. |

**Text Equivalent.** Review can precede or follow the owning Gate Commit.
Both paths require evidence of a real, surviving, cycle-owned change at
completion. Compare against the effective upstream as well as the recorded
baseline during reconciliation. Preserve existing treatment of recorded
follow-up prefixes, local completion, external delivery and frozen historical
records. Reuse one path and membership rule across these decisions.

## Draft worker claims

**Review question: what does each input contribute to the approved graph?**

| Input to `draft-worker-batch preview` and `accept` | Selection and ownership |
|---|---|
| `--claims CLAIMS.json` or `--claims -` | Keep the existing slice-ID-to-claim object, file resolution and stdin behavior. |
| `--claims docs/initiatives/<slug>/claims` | One direct regular `<slice_id>.json` per selected slice. The stem is the key. The JSON value is the existing single claim object, without an outer slice key. Sort by exact ASCII slice ID and construct the same map. |
| Map to `draft_worker_batch.claims` and `prepare` | Preserve write sets, shared resources, agent, model and variant. Draft-only mode adds cycle ID and risk for every entry. Enrolled recipes retain their own identities. Validate the complete selection and dependencies together. |
| Reviewed graph to `accept` and restart | Reread the same authoritative inputs for acceptance; recompute the graph under existing claim exclusion. Require the approved digest and current grant conditions. Resume uses the retained graph and journal. |

**Text Equivalent.** The directory supplies the same logical map as the file.
For example, `claims/alpha.json` contains exactly the value previously under
`"alpha"` in `CLAIMS.json`. With identical source, plan, selection, times and
runtime bindings, directory enumeration and JSON member order cannot change
the approval digest. A changed selection, route, source revision or ownership
must invalidate acceptance. No implicit union of file and directory.

Resolve the directory inside the matching Initiative at the authoritative
Discovery checkout (`--source` or the enrolled recipe). Check a single pinned
commit and matching clean directory inventory. Reject uncommitted, missing,
extra or replaced entries, path escapes, links, nested directories, special
files, case aliases and changes during capture. Use the existing slice ID
grammar `[a-z0-9][a-z0-9-]{0,127}`. Read bounded regular blobs, with strict
JSON and duplicate-key rejection at every depth. Apply the existing 1–64
slice and 256 KiB limits to the whole directory, including the resulting map;
stop reading at the bound. No partial selection, last-writer wins or silent
skip. Invalid input must fail before grant, registration or dispatch.

The claims directory is input to review. It does not grant an import or
write to that directory. Keep `DraftWorkerRuntime.arguments` and
`draft_slice_projection` ownership checks: each worker may import its own
declared claim file only within its approved closure. A sibling's file cannot
enter through a link or broad directory import. Continue to reject shared
generated paths, duplicate resources, ancestor/descendant overlap, conflicting
checkout or branch, and collisions with retained claims. Shared documents
still need a single owner. Keep the existing route, expiry, revocation,
permission and serialized publication checks.

## Acceptance and rollback

Use real temporary Git trees and controlled draft runtimes. Exercise both
review orders and both changelog paths, deletion, reversion, wrong identity,
upstream-only edits and a changed index. Run affected `test_dbsctrctl.py`,
`test_dbsctr_external_completion.py`, `test_draft_merge_completion.py` and
`test_published_feature_followup.py` cases. For claims compare generated
directory permutations with the existing single-map oracle, including
1, 50, 64 and rejected 0/65 members, aggregate size boundaries, malformed
objects, duplicate keys, unsafe files, preview/accept drift, overlapping
imports and restart. Exercise `test_draft_worker_batch.py`,
`test_draft_batch_enroll.py` and `test_draft_slice_projection.py`. Verify no
extra imports, grants or worker launches on refusal.

Use the legacy inputs for new work during rollback. Keep committed fragments,
accepted graphs, reviews and proofs readable; finish or reconcile outstanding
cycles with a compatible helper. Never rewrite historical entries or relaunch
an accepted worker to change representations.

## Visual Evidence

Interaction and state are required: the changelog transition table and Text
Equivalent. Boundary, data/trust and schema are required: the claims mapping
table and Text Equivalent. Dependency/deployment is required in the
[handoff](README.md). Quantitative is not_applicable: input limits are
validation rules. The lifecycle maintainer owns the tables and updates
them when review order, ownership, input shape or grant rules change.
