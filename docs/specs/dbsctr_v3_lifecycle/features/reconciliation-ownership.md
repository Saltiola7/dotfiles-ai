# Attribute reconciliation and DVC obligations to the cycle

Owner: lifecycle maintainer. [Engineering Profile](../PROFILE.md). Critical risk:
Python and Security. Reconciliation affects gate authority and remote object
availability. This source-only draft uses the existing Core source disposition:
all six kernel gates, Review/Integrate and Maintain/Retire are required;
Release, Deploy and Operate are not applicable with the plan's reasons.
All required results begin pending. No exception is selected.

## Domain and contract

The cycle head is the recorded first-parent tip before reconciliation. The
incoming parent is the exact verified upstream object selected by preparation.
The review candidate is the resolved index tree. An inherited entry is a
target-side change whose path, mode and blob or absence agree with the incoming
parent, with no competing cycle-side change since the proven merge base. Git is
the tree authority. The cycle ledger owns accepted lineage. The DVC remote is
the authority for exact supported object presence.

| Given | Required result |
|---|---|
| Clean recorded lineage; protected target diverged | `reconcile-target --mode prepare --json` verifies the target, binds both parents, and prepares the merge without committing. Report bounded counts; keep explicit conflict paths and a bounded detail route for callers that need the inventory. |
| The recognized merge is interrupted | `--mode preview` reports the bound parents, outstanding conflicts and how to continue or abort. It does not change the index or start another merge. Refuse a wrong parent, stale target, foreign Git operation or unverifiable binding with guidance; never abort by inference. |
| The resolved index contains unchanged inherited paths only | Fresh Review/Integrate still validates the actual candidate and binds both parents and root tree. Inherited paths require no repeated `--path` arguments. An evidence item for another tree or parent pairing supplies no credit. |
| Both sides changed a path, a conflict was resolved, or the index includes work beyond the incoming changes | Require explicit reviewed coverage of merge-sensitive staged paths. A resolution choosing upstream cannot silently discard cycle work. Unsupported ancestry or ambiguous attribution retains strict coverage or refuses with a reason. |
| Stage, HEAD, merge parent or source drifts before commit/finalization | Reject rather than reusing evidence for a different candidate. Recheck actual committed tree and parents through the same proof at delivery, including the published follow-up route. Preserve original evidence and existing native CI, prerequisite and artifact checks. |
| Only inherited DVC metadata survives in the candidate | No DVC status, hydration, push or preservation evidence is required for it. |
| A surviving cycle-attributable DVC file target has exact approved metadata and destination | Verify exact supported remote presence using the declared preservation authority (`dvc status --cloud --json` on the selected targets). It may pass without an upload. Missing, mismatched, unavailable or unproved objects block. Freely supplied text remains historical, never remote proof. |
| A pointer is removed, configuration changes without a provable target, or an owned output is a directory | A removed target is not queried as a current output; existing preservation/retirement checks still apply. Report ambiguous scope or `remote_directory_closure_unverified` when applicable. Never treat an empty directory-status response or successful upload as proof of every member. |

**Text equivalent:** The lifecycle controller prepares and recognizes one native
Git merge. Fresh review binds the actual resolved tree and parent identities;
only independently verified inherited paths can omit explicit path arguments.
Finalization rechecks the same proof. Only surviving cycle-owned DVC targets
require the selected remote check. Missing ownership or object proof receives
no passing result. Canonical source: this contract and the existing evidence
and preservation contracts. Owner: lifecycle maintainer. Update when merge
admission, coverage, custody or remote verification changes.

## Compatibility and validation

Reuse [reconciled gate evidence](reconciled-gate-reuse.md),
[trusted evidence bindings](workflow-evidence-bindings.md) and
[declared preservation](workflow-preservation-retirement.md). Preserve existing
strict behavior for old evidence without the new proof. Any additive private
binding has explicit version, cycle/repository, exact Git parents and tree,
immutable evidence identity and bounded reasons; older readers receive no new
credit. Native Git object verification excludes replacement objects. No
automatic conflict resolution, upload, cleanup, record migration or managed
installation. Reverting source leaves old records and evidence intact and
must not reassign ownership or grant cleanup eligibility.

Start with failing native regressions in `tests/test_dbsctrctl.py` and
`tests/test_completion_binding_cli.py`: large upstream-only merge, clean
disjoint cycle change, conflict taking upstream, extra staged edit, repeated
target advance, foreign and interrupted operations, candidate drift, and Final
Push/follow-up validation. Exercise current active and supported historical
delivery callers of the shared DVC check. Use `tests/test_native_dvc_removal.py`
and a disposable DVC remote for owned file present/missing, directory closure,
wrong destination, deleted metadata and no read/write calls for upstream-only
metadata. Prove no implicit push, pull or worktree removal. Check both Git
status and record/evidence custody after refusals and retries.

Run the affected pytest suites, Python compilation and exact helper benchmark
pin check, followed by the configured publication/instruction checks and
native CI. Use the repository's Python and DVC lock authorities; no new
dependency or runtime floor. Record source validation separately from
installation or consumer qualification.

## Visual Evidence

Boundary, interaction, state and trust: required; the contract table and text
equivalent show the Git, controller, review and remote sequence and who can
establish each fact. Schema: required; the compatibility paragraph defines
binding identity and the historical-reader boundary. Dependency/deployment:
required; the Initiative handoff orders this source slice and separates managed
activation. Quantitative: no performance or savings claim.
