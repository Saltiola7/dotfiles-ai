# Retire an unused native registration and keep its checkout

Owner: lifecycle maintainer. [Engineering Profile](../../specs/dbsctr_v3_lifecycle/PROFILE.md).
Critical risk; Python and Security. This is a source plan, not an installed capability.

An operator can register a task, then move the work to another cycle before the
first one starts. The unused registration still owns the active pointer. Success
means recording `retired` and releasing that exact pointer while the original
checkout, branch, files and failed/successful delivery history remain intact.
A retired registration must not count as a completed delivery or make removal eligible.

Implement only this Linux subset of the existing
[administrative retirement contract](../../specs/dbsctr_v3_lifecycle/features/cycle-retirement-recovery.md).
That contract owns the CLI, v1 result and retirement fields, consent, preimage,
replay and pointer semantics. Its broader Initiative, retained registration,
receipt, dependencies and historical failures remain the original owner's work.
Do not reopen it, launch a substitute for it, change its manifest or reactivate
the [historical deletion handler](../../specs/dbsctr_v3_lifecycle/STALE_CYCLE_RETIREMENT.md).

## Selection and effect

Use the installed command from the original linked task checkout once qualified:

```text
dbsctrctl cycle-retire --cycle-id ID --disposition empty --reason TEXT --preview --json
dbsctrctl cycle-retire --cycle-id ID --disposition empty --reason TEXT --expected-state DIGEST --approval interactive
```

Interactive confirmation is `RETIRE ID DIGEST`. The existing `agent-confirmed`
alternative requires presenting the exact preview and obtaining the named operator's
explicit consent and assertion that old writers/jobs cannot write. `--confirm ID`,
an earlier approval to merge/install, or approval of this plan cannot authorize apply.

| Given | When preview or apply checks it | Result |
|---|---|---|
| Active, plain schema 5, `execution.origin=registered`, native Worktrunk checkout | Common repository, admin directory, linked membership, branch/ref, both recorded baseline OIDs, HEAD and sole active pointer match | Continue with emptiness proof. `created_by_dbsctr=false` is not an error and is not itself proof of custody. |
| No pre-cycle ahead commits, cycle commits, import, Initiative/follow-up, enrollment, gate activity, evidence, reviewed artifacts, publication, reconciliation or completion | Index and working files match the baseline; no untracked work, hidden index overrides or in-progress Git operation; bounded local inventory is complete | Only registration-time configuration may remain. A birth-time completion *contract* is not a completion. No network or successor lookup. |
| Ignored registration or DVC bootstrap metadata exists | Verify the precise producer-owned shapes below, inventory names, modes and bytes, and bind them to the preview | Keep all bytes. Anything unclassified, unique, changed, aliased, unsafe, or over bounds blocks `empty`. |
| Different checkout, shared/ambiguous ownership, live writer, held lock, any effective work, or unavailable proof | Preview/apply | Block without mutation. An unfinished interval alone is not proof of a live writer; missing history does not prove quiescence. No process termination. |
| Correct preview and explicit approval | Under common cycle and checkout-registration locks, revalidate selection, identities, writers and exact digest; save private original bytes before replacing the record | Set terminal state first, reconcile only the exact pointer second. Keep checkout, index, refs, evidence, gates, and cache. Do not call a Git/Worktrunk removal command. |
| Lost reply, crash at preimage/replacement/pointer boundary, or reassigned pointer | `status --cycle-id` or original-digest retry | Apply the parent contract's exact preimage, custody, intent, postimage and pointer checks. Never overwrite a new owner. Report pending/conflict truthfully; no second retirement. |

The read-only preview makes no record, pointer, checkout, index, cache or ref changes.
Use local Git with replacement refs, lazy fetch, optional index writes and
external diff/textconv disabled where applicable. Reject skip-worktree,
assume-unchanged, sparse/unsupported index state and ambiguous nested repositories.
Use the parent contract's existing path/byte/time bounds and fail closed. Do not
infer delivery, preservation or removal authority from having zero Gate Commits.

### Bootstrap files are evidence, not a filename allowlist

* A bounded, singly linked, owned regular plan under `.dbsctr/plans/` must parse
  with duplicate/unknown keys refused. Require exactly the stored applicability
  plan, with `completion` matching the separately stored `completion_contract`
  when present. Compare **all** fields; a matching filename or profile alone
  proves nothing. Bind exact file bytes as well as semantic equivalence.
* In a code-only DVC checkout, reuse the managed repository-scoped, external
  reflink-cache contract and read-only checks. Admit only the exact generated
  cache-only `.dvc/config.local` semantics, with no extra sections, keys,
  credentials or other contents. An optional `.dvc/tmp/btime` must be a
  producer-qualified, empty, owned regular marker. No other DVC temp/lock
  file, local cache, materialized output or unknown ignored entry is admitted.
  Prove the absence of unique data obligations through the existing local DVC
  authority; a cache configuration check alone does not establish it. Helpers
  that can write scratch into the target must not run there during preview.
* Bind regular-file mode, ownership and content. Refuse hardlinks, symlinks,
  special files, path traversal, private extras and concurrent changes. Keep
  exact paths, bytes, host locators, cycle identity and operator reasons private.
  Never hydrate data, inspect remote storage or delete bootstrap files.

## Implementation and acceptance

1. Start at `dot_local/bin/executable_dbsctrctl`: the dispatcher currently
   rejects `cycle-retire` before its historical handler. Admit only the new
   selection into a record-only path; legacy `--confirm` must refuse with
   migration guidance. Preserve existing detached orphan recovery. Nonempty,
   adopted, Initiative, finalizing, completed and schema-6 records are outside
   this slice and must remain untouched.
2. Reuse native record/pointer ownership, registration and evidence lock ordering,
   private atomic-write/fsync and inventory helpers. Updated writers that could
   commit or overwrite selected state must serialize and recheck after locking.
   Test races with begin, gate writes and finalization. Do not assume a CLI lock
   fences an old executable, editor or remote actor. No preview grants a writer
   lease. Preserve the parent contract's versioned retirement summary and status.
3. Test a real disposable linked checkout through **public CLI dispatch**:
   begin, preview, deny stale or uncertified selection, approve, inspect distinct
   terminal status, retry, then register a new cycle. Verify original-byte
   backup, branch tip, worktree membership, index, tracked/ignored bytes, other
   cycles and existing evidence. Cover missing/changed pointer, changing ignored
   bytes, DVC/plan variants, held locks, interruption at each persistence boundary,
   tampered preimages and replay after pointer reassignment. Inventory,
   performance and removal readers must not report successful delivery, missing
   checkout, or newly eligible cleanup. Rollback retains a compatible reader;
   old writers must stay out.
4. One source writer owns the helper, its CLI workload checksum, lifecycle
   README/CHANGELOG and affected registration, removal-reader, historical-record
   and new native-empty retirement tests. No concurrent writes to the shared
   helper. Use existing Linux pytest, compilation, benchmark smoke,
   publication/instruction checks and native CI against the combined source.
   If locks, reader compatibility or positive private-data disposition cannot be
   qualified, retain the registration and return to Discovery before expanding.

Use [the source applicability plan](../dbsctr-workflow-convergence/CORE-SOURCE.plan.json):
all kernel gates, Review/Integrate and Maintain/Retire required. Source Release,
Deploy and Operate are N/A. The deliverable is a reviewed draft PR into protected
`main`. After verified merge, request separate managed Linux activation and qualify
the installed public CLI on disposable fixtures. Only then preview one nominated
live registration. Exact live approval and writer quiescence are separate. Archive,
physical checkout removal, branch removal and automatic cleanup are outside scope.

## Visual Evidence

| Concern | Review question and evidence |
|---|---|
| Boundary | Required: selection table; who owns the pointer, checkout and consent? |
| Interaction / state | Required: selection table; when may preview, replacement and pointer release occur? |
| Data/trust | Required: bootstrap rules and selection table; which bytes prove emptiness, and what is retained? |
| Schema | Not applicable: the linked administrative contract owns the v1 shapes. |
| Dependency/deployment | Required: ordered handoff above; source, installed qualification and live approval are separate. |
| Quantitative | Not applicable: no measured performance or comparative numeric claims. |

**Text equivalent:** Git identifies the original checkout, branch and baseline;
the lifecycle record and exact pointer identify the task. A complete local
inventory proves the checkout has only known registration/bootstrap state.
The operator previews and confirms cessation of writes. The helper rechecks
under shared locks, preserves original bytes, records non-success retirement,
then clears only the matching pointer. Failure retains everything; interrupted
cleanup uses the original digest and never clears someone else's pointer.
Worktrunk retains the checkout. Lifecycle maintainer updates this selection
table with any change in custody, allowed inputs, persistence order or rollout.
