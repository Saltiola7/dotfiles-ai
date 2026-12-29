# Recover an interrupted scoped RHEL update

`scoped-update-recovery` · INT-083 · Distribution · critical risk.
The [product intent](../../specs/dotfiles_ai_distribution/PRODUCT.md)
requires preserving working configuration across an update. The
[RHEL target](../../specs/dotfiles_ai_distribution/features/rhel-target.md)
and [update guide](../../UPDATES.md) retain their CLI contracts. A partial
apply can currently leave both selected files and persistent state changed
before the updater records the final snapshots. This specification covers
that interval, failed convergence and recovery interrupted in turn.

## Ownership and recovery

Use the existing `--scoped preview`, `apply` and `rollback` entry points.
The update owner is the invoking user. Require the clean fetched source,
exact pin, managed targets, safe paths, kinds and edit checks on apply.
Keep scripts excluded. Preview uses isolated cache and state, never creates
configured state and never mutates the destination. A converged second
apply does no work and consumes no new preimage.

| State | Permitted transition | Stop condition |
| --- | --- | --- |
| Unchanged | Durably capture the exact target tree, including modes, absence and unmanaged descendants, and the configured state path, bytes, mode or absence before the first destination write. | A mismatch, competing writer or unsafe preimage stops the apply. |
| Prepared | Bind each intended change to the pinned managed output and its exact prior value. Establish verifiable ownership of the output before exposing it. Recheck the source and destination. | A write whose effect cannot be proved must stay isolated. |
| Applying | Make only those changes. Keep durable evidence sufficient to distinguish untouched entries from any interrupted subset, including state. | On error, signal, lost response, failed diff or nonempty post-diff, stop, report failure and retain evidence. Never replay the apply. |
| Converged | Check the entire observed result against the owned changes. Persist verified `after` and `state_after` together. | An unrelated change cannot become owned through a snapshot taken after failure or success. |
| Rollback requested | Validate the whole preimage, its blobs and live scope before restoring anything. Reverse only proven changes under the original pin, target list and state path. | A later edit, ambiguous entry, invalid input or missing proof refuses restoration and retains all evidence. |
| Restoring | Recheck each change and restore original bytes, modes and absence. Recognize a proven restoration after interruption. | Stop on drift. Never remove an unmanaged entry or overwrite a newer value. |
| Restored | Verify the complete destination and state precondition. Retain the original evidence. | A repeated request must leave the restored result intact. |

**Text Equivalent.** A caller can request rollback after any failure.
Either the destination already matches its preimage, or each difference
must be attributable to this operation before recovery can proceed. The
same rule covers state created by the updater and a pre-existing database.
The original failure remains visible even when recovery succeeds.

## Evidence and compatibility

- Keep one private preimage per apply, directories `0700` and files `0600`.
  Preserve the completed schema-1 manifest and verified rollback of existing
  complete preimages. Reject an incomplete historical preimage without
  independent evidence. Never synthesize a postimage from current bytes.
- Bind any additional private recovery evidence to that preimage, pin,
  canonical destination, ordered targets, prior snapshots and state path.
  Version it explicitly. Keep immutable before-values and validated content
  digests. Persist changes atomically and sync both data and containing
  directories before relying on them. A missing or malformed record cannot
  expand the permitted scope. Hold incompatible readers before downgrade.
- Stage changes privately or use equivalent durable evidence. Preserve
  chezmoi's managed output, local-edit refusal and destination-specific state
  semantics. A trial invocation must never write to the actual destination.
  A trial result for another home cannot qualify a destination-dependent
  template or database. Keep state, scratch and preimage disjoint from
  selected paths. Protect against path replacement and overlapping updates.
- Keep the existing `--force` and `--parent-dirs` refusals. Leave unrelated
  files, user edits, unmanaged descendants, unselected parent modes and
  ordinary update and full rollback behavior intact. Do not start a service,
  run an installer, enroll a worker or change live configuration.

## Acceptance and handoff

The [Distribution profile](../../specs/dotfiles_ai_distribution/PROFILE.md)
applies to RHEL 10 x86-64, Python 3.14 and the existing Bash smoke harness.
Retain the Omarchy preview guard. One supervised implementation writer owns
`dot_local/bin/executable_dotfiles-ai-update`, `tests/test_rhel_target.py`
and `tests/rhel_target_smoke.sh`. The primary owns the shared Discovery
import and `docs/specs/dotfiles_ai_distribution/changelog.d/SCOPED-UPDATE-RECOVERY-001.md`.
Keep unrelated source, workflow policy, Worktrunk templates and other
owners' documentation unchanged.

1. Reproduce the failure using disposable homes, both state preconditions
   and a controlled updater. Assert the actual target tree and state after
   recovery. Checking only that the manifest exists is insufficient.
2. Interrupt before and after destination writes, including between files,
   between targets and state, before final evidence publication and during
   restoration. Include child failure, abrupt process exit without cleanup,
   failed convergence and a no-change retry. Demonstrate recovery in a fresh
   process without a second apply. Check exact bytes, absence and modes.
3. Change a target, state, containing path, mode or unmanaged child between
   operations. Exercise changed pins, target lists, corrupt blobs, missing
   records and competing operations. Verify refusal preserves every entry.
   Exercise legacy complete and incomplete preimages, conflict refusal and
   successful real chezmoi operation in an isolated RHEL fixture.
4. Use root `pyproject.toml`, `uv.lock` and the frozen test group. Run
   `tests/test_rhel_target.py`, affected `tests/test_portable_distribution.py`
   and `tests/test_worktrunk_native_policy.py` cases, Python compilation,
   pinned `ty` on the affected Python including the extensionless helper,
   `bash -n tests/rhel_target_smoke.sh` and the repository's RHEL smoke.
   Record actual platform and unavailable checks. Keep raw fixtures private.
5. Follow the [plan](SCOPED-UPDATE-RECOVERY.plan.json) and
   [shared handoff](README.md#d8-source-handoff-and-paired-review).
   Independent review, draft PR, exact protected checks, tested tree and
   verified merge precede renewed Linux review. Retain compatible recovery
   code and preimages until every outstanding operation is reconciled.

## Visual Evidence

| Concern | Decision |
| --- | --- |
| Boundary | required: updater, private staging and destination in the ownership table |
| Interaction | required: ordered apply and rollback transitions |
| State | required: interruption and refusal rows |
| Data/trust | required: pinned input, private evidence and owned output above |
| Schema | required: one preimage per apply, legacy and additional evidence rules |
| Dependency/deployment | required: [Linux delivery order](README.md#linux-delivery-order) |
| Quantitative | not_applicable: no throughput or capacity claim |
