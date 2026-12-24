# Validate the final tree once and isolate worker files

**Discovery proposal · `swarm-validation` · `SWARM-VALIDATION-001`.** A worker
should be able to publish a proven tree without running the full suite on a
shared development machine or editing another worker's files. The proposed
outcomes are [one verified remote result](TREE-PROOF.md),
[one changelog entry per cycle and one claim per slice](WORKER-FILES.md).
The [manifest](MANIFEST.json) covers all three in one Build slice. Nothing
here enrolls this repository in remote validation.

## Why these changes belong together

`record-evidence` runs offline on Linux. It cannot authenticate a remote run.
`finish_push` checks local evidence and the reviewed changelog but has no
profile-selected remote proof obligation. A worker can repeat expensive tests
locally and still push a different tree. `command_review` fixes the changelog
name to `CHANGELOG.md`. `command_draft_worker_batch` opens a file or stdin.
The latter two choices make otherwise independent workers edit shared files.
Changing all three affects the same CLI, guidance, publication path and test
fixtures. One writer owns their interaction and the final candidate.

## Build handoff

**Review question: who may change each boundary, and in what order?**

| Order and owner | Work and evidence needed to advance |
|---|---|
| 1. Discovery | Bind the [profile](../../specs/dbsctr_v3_lifecycle/PROFILE.md), [plan](SOURCE.plan.json) and both contracts to one receipt. Run publication checks and exact preflight. Wait for explicit chat approval of that launch digest before registration. |
| 2. Lifecycle Build primary | After registration, write failing tests for each boundary. Implement worker file selection, proof admission and publication enforcement in `dot_local/bin/executable_dbsctrctl` and the existing `integration_coordinator` package where shared logic belongs. Use the existing claim validator, evidence store and publication locks. |
| 3. Same primary | Update `dot_agents/skills/dbsctr/SKILL.md`, its delegation handoff and the affected Discovery guidance. Review the lifecycle README and record the cycle in its changelog. Keep proposed acceptance criteria with Discovery. Update only affected tests and the CLI workload fingerprint when required. |
| 4. Review and integration | Check the combined tree, recovery, rollback and security controls. Obtain independent review where qualified. Serialize draft publication to `main`; require separately authorized protected merge and a verified landing receipt for completion. |
| 5. Distribution and consumer owners, separately | Qualify the installed reader, verifier, producer, permissions and actual proof reuse before enabling a profile. Retain the old route for unenrolled work. |

**Text Equivalent.** This one critical-risk Python/Security cycle can enter
Build after approval. No additional workers are needed. A live pipeline,
remote proof production, cluster operation, managed installation and activation
remain outside this source slice. The consumer owns its CI and merge queue.
The [existing draft protocol](../native-slice-builders/DRAFT-WORKER-BATCH.md)
owns dispatch. Use fixtures for parallelism; the source cycle launches no batch.

The [moving-base coordination contract](../dbsctr-moving-base/COORDINATION.md)
continues to govern contention. Check concurrent lifecycle changes, including
the restart, qualification and local-wave work, before registration and
integration. Preserve their branches and records. Reconcile changes once
through the target owner, validate the affected union and invalidate stale
proof. Hold affected work for failed tests, uncertain ownership, changed
contracts or infrastructure risk. Reopen Discovery for material changes.

## Validation and gate ledger

Use the existing Python 3.12+ profile, `pyproject.toml`, `uv.lock` and the
project test group. Scope: lifecycle source and its instruction, CLI, Git,
evidence, batch, recovery and compatibility tests. No dependency, coverage
exclusion, checker migration, policy suppression or service change.

- Before receipt, stage only the proposed documents. Run the
  [publication and instruction checks](../../specs/dbsctr_v3_lifecycle/features/early-delivery-checks.md),
  `git diff --cached --check` and `dbsctrctl initiative-check`. Verify the
  committed import set again at preflight.
- During Build use isolated `pytest -p no:cacheprovider` on focused cases,
  then the affected suites in both contracts. Compile changed Python and
  exercise instruction consumers, including `test_dbsctr_lifecycle.py`,
  `test_opencode_control_plane.py` and `test_python_performance.py` for the CLI
  pin. Follow project-selected typing scope. Retain failures and replacement
  evidence. Required hosted partitions, aggregation and security checks remain
  with native CI.
- Combine fifty disjoint synthetic claims and fragments under one context.
  Vary order, introduce one duplicate resource and one ancestor path overlap,
  and prove exclusion before any dispatch. On a disposable publishing cycle
  include the final fragment in the proven tree, change it after validation
  and prove zero writes until fresh proof. Count actual heavy executions and
  verify repeated reads and recovery never start another suite. This fixture
  makes no claim about live cluster capacity.

Method Revision 3.30. Domain, Behavior, Spec, Contract, Test-driven
implementation, Refactor, Review/Integrate and Maintain/Retire are **required,
pending**. Release, Deploy and Operate are **not applicable, not run** for the
source-only reasons in the plan. No exceptions. Use draft PR delivery with
`verified_merge` completion. An installed older helper must handle this
source cycle using today's supported plan and shared changelog. Preserve old
readers' historical meaning; never use unmerged code to attest its own rollout.

## Visual Evidence

Boundary, interaction and dependency/deployment are required: the ordered
handoff table and its Text Equivalent above. State, schema and data/trust are
required in the two linked contracts. Quantitative is not_applicable: execution
counts are acceptance assertions; no measured performance comparison is made.
The lifecycle maintainer owns these tables and updates them with any change
to ownership, ordering or activation requirements.
