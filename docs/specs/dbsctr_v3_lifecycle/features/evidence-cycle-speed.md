# Finish evidence once on a settled candidate

Discovery proposal for `CYCLE-SPEED-001`, slice `evidence-cycle-speed` of
[DBSCTR Cycle Speed](../../../initiatives/dbsctr-cycle-speed/README.md).
Owner: lifecycle maintainer. [Engineering Profile](../PROFILE.md), Method
Revision 3.30, Python and Security. **Critical risk:** the shared helper
executes validators and records the evidence used to authorize publication.
The [source plan](../../../initiatives/dbsctr-cycle-speed/EVIDENCE.plan.json)
targets a draft PR into protected `main`, with verified merge completion.

At the merge of PR #513 the child inherits the caller's bytecode setting.
In a repository that does not ignore Python caches, a normal import can
change the candidate inventory. Separately, a gate with no file changes
can pass before the last commit and fail freshness at Final Push. Keep
the current [isolation](evidence-checkout-isolation.md),
[evidence bindings](workflow-evidence-bindings.md) or
[execution reuse](execution-evidence-reuse.md).

**Hard non-goal:** do not change any `agent`, `model` or provider routing
default anywhere in `Saltiola7/dotfiles-ai`. Keep all defaults company-,
provider- and model-neutral. No new CLI options, record fields, approval
paths, worker launches, timers, installations or live activation. Existing
plans and historical records keep their meaning.

## A. Prevent imports from writing bytecode

**Which inputs can the validator see and who owns writes?**

| Given | When | Required outcome |
|---|---|---|
| A source gate has no inherited `PYTHONDONTWRITEBYTECODE` and no explicit policy selection of that name | `record-evidence` constructs the sandbox environment | Default that key to `1` in the private child environment shared by the program probe and execution. Normal Python imports and inheriting descendants suppress bytecode. Keep parent state, literal argv and non-Python program selection unchanged. |
| The caller supplies the key, including an empty value, or the gate declares that environment input | Building the child environment | Preserve presence, absence and exact value. A declared missing value stays missing. Keep before/after checks and keyed private comparison over the declared inputs. Never attest one selected value and execute another. Runtime capture and recovery retain their existing environments. |
| An approved interpreter is already provisioned for the project | Selecting the literal command before capture | Use the verified absolute launcher of that environment, including the virtual environment's own `bin/python` when applicable. Verify the supported Python, environment prefix, installed test dependencies and project lock against the selected authority. Keep the launcher path for execution even when it links to a base interpreter. The sandbox sees installed tools through the read-only host view. |
| Dependencies, the approved environment or the sandbox cannot be verified | Preparing or probing the command | Report the missing capability. Preserve `program_unavailable` on a missing program and the existing isolation refusals. Never silently select another interpreter, search neighboring checkouts, activate or copy an environment, install, sync, download or mount a writable host path. |
| Python ignores environment variables (`-I` or `-E`), or a tool writes its own cache | Defining an approved command | Include `-B` explicitly for such Python invocations. Use `-m pytest -p no:cacheprovider` with the selected interpreter where appropriate. Direct other disposable output to private `TMPDIR`. Never rewrite approved argv, add import paths to the live checkout or ignore newly generated candidate files. |

**Text Equivalent.** The primary selects installed tools read-only; the
helper gives the child a private environment, a faithful disposable checkout
and scratch. Ignored `.venv` contents stay outside the copy. Only the
parent records results. A Linux probe with an existing virtual environment
confirmed ordinary imports respected the variable, `-I` ignored it and
`-I -B` suppressed bytecode. This establishes interpreter behavior only.
The project's own ignore rules can already hide bytecode; always test the
unignored case too.

Keep Bubblewrap, seccomp, namespace restrictions, the read-only host and Git
mounts, offline execution, the 600-second maximum, output limits and redaction.
Retain literal toolchain and environment identity checks. Recheck the original
and candidate including index, refs, modes, absences and nonignored untracked
inputs. A validator that edits candidate source still fails; drift of the
original is unavailable. A zero exit cannot override either. Keep failed and
unavailable attempts private with the existing downstream invalidation rules.

## B. Bind each changed gate and finish the rest in order

`--path` identifies Gate Commit outputs. A matching Git tree alone cannot
establish the validator's inputs, staged state, toolchain, environment or
effective requirements. Keep `gate-commit`, `require_completion_source` and
cross-HEAD admission unchanged. Improve the `dbsctr` instructions and test
the following path through the public commands.

**When does a gate need another execution?**

| Checkpoint | Decision and transition |
|---|---|
| Edits for an increment settle | Inspect the diff and plan actual outputs, including intended documentation. Satisfy required predecessors in order. Use `evidence-plan --gate GATE` to find potential executions. For each obligation use an admissible `reference-evidence` or run the missing authority via `record-evidence`. Each gate owns its own decision. |
| Ready to commit | Name the associated gates in `gate-commit --gates` and their common exact output set in `--paths`. Group adjacent gates only when the evidence covers each obligation at this HEAD. Split incompatible path sets. Verify staged and committed paths, modes, blobs and resulting commit. Never claim unrelated paths, manufacture an empty commit or attach evidence retroactively. |
| After the last Gate Commit, including changelog and any reconciliation | At the stable final HEAD, inspect `dbsctrctl status --json` once in gate order. Follow each current gate's evidence ID to its commit or capture HEAD. Keep valid commit-bound gates and policy-retained evidence. Finish outstanding no-file gates here when ordering permits. Refresh an earlier unbound prerequisite only if stale; prefer an admissible reference, otherwise run only its missing authority. Check final-source requirements before Final Push. |
| A later edit, base reconciliation, changed declaration, superseding failure or unavailable input | Stop affected delivery. Preserve prior executions and recompute affected obligations and downstream invalidation. Require fresh reconciliation review and union checks where applicable. Never loop on Final Push or clear gates to hide a refusal. |

**Text Equivalent.** Validate actual edits before committing. Keep gates
with valid bindings. Make one ordered pass over residual work at each
settled HEAD. A read-only plan cannot dispose a predecessor. An old direct
execution needs the existing retained declaration for cross-HEAD reuse;
a snapshot receipt needs the owner's current scope check. Otherwise preserve
`evidence_head_advanced` and `uncommitted gate evidence HEAD is stale`.
No new exemption applies to empty commits, references or equal trees.

For example, if Review/Integrate changes the changelog and Maintain/Retire
has no files, commit the reviewed changelog first. Then finish maintenance
on that HEAD. If both gates reviewed and validated that exact file, each can
instead bind its own decision to the same commit.

On an enrolled project, keep the [remote proof](../../../initiatives/dbsctr-swarm-validation/TREE-PROOF.md)
after all edits and local obligations. Use one verified run per settled tree
and plan; an advisory result cannot replace it. This source plan does not
enroll a producer.

## C. Separate partial shadow results from required failures

Use the [bounded investigation and decision table](../../../initiatives/dbsctr-cycle-speed/SHADOW-BUDGET.md)
when reviewing CI. Teach the primary to distinguish an incomplete report,
a completed failure and missing provenance before considering a repair.
Check existing budget and comparison fixtures. A report-only timeout by
itself creates no repeat execution, gate reopening, repair or merge authority.
Distribution owns changes to hosted checks. Preserve required CI and hold
real failures with their owning writer.

## Build handoff and acceptance

**Who may deliver each step?**

| Order | Owner, prerequisites and evidence |
|---|---|
| 1 | Discovery verifies publication safety on the full staged documentation set, commits it, checks the manifest, obtains a slice receipt and runs exact `begin --preflight` at the verified base. Wait for explicit launch approval before registration. |
| 2 | One Build primary owns the CLI, guidance and shared fixtures. After registration reproduce the cache mutation and the stale no-file failure in disposable Git checkouts. Change only `dot_local/bin/executable_dbsctrctl`, `dot_agents/skills/dbsctr/SKILL.md`, the helper digest in `tests/benchmarks/fixtures/cli_workloads.json` and focused tests in `tests/test_dbsctrctl.py`, `tests/test_evidence_reuse.py`, `tests/test_completion_binding_cli.py` and `tests/test_dbsctr_lifecycle.py`. |
| 3 | The same primary reviews `docs/specs/dbsctr_v3_lifecycle/README.md`, adds its durable guidance link and records the outcome in `docs/specs/dbsctr_v3_lifecycle/CHANGELOG.md` using the installed writer. Retain imported Discovery authority. Review the combined candidate, get independent security review where qualified, and serialize publication through the target owner. |
| 4 | Verify the actual draft and native checks. Protected merge requires separate approval. Verify landing and complete private accounting through the existing preview and exact receipt procedure. Distribution separately qualifies installation and rollout. |

**Text Equivalent.** One primary owns these overlapping changes through
review. No additional worker or session is needed. The Discovery documents
and committed profile define scope. Check adjacent CLI, test, digest and
changelog changes, including PRs #457, #506 and #510, before registration and
integration. Preserve other branches and evidence. One owner refreshes the
target. Pause affected work for failed tests, uncertain ownership, material
adjacent changes or production infrastructure risk. Return material
scope changes to Discovery. Keep the consumer's CI and proof production
with its original owner.

- **Sandbox:** Use real Linux isolation on the host and hosted Linux. Cover
  ordinary and isolated imports, a Python descendant, explicit and absent
  policy keys, inherited empty values, read-only virtual environment identity,
  ignored and unignored caches, missing tools, a non-Python command, candidate
  mutation, source drift, timeout and denied host writes. Compare original
  bytes, index, refs, modes and environment. Keep private values out of
  output. A nested sandbox refusal requires the qualified host fixture.
- **Gate order:** Count actual executions on an unchanged candidate. Require
  one passing execution for two legitimately covered adjacent gates with
  distinct evidence, a real Gate Commit, one final no-file pass and zero
  stale-HEAD reopenings or extra executions on a repeated read-only check.
  Exercise an earlier unbound prerequisite, equal tree at another HEAD,
  changed input outside output paths, declaration drift, stale receipts,
  failure invalidation, amendment and reconciliation. Verify a genuine
  change still blocks publication until resolved.
- **Quality:** Use `pyproject.toml`, `uv.lock` and the frozen root test group.
  Run focused `pytest -p no:cacheprovider`, then affected CLI, reuse,
  completion, shadow, instruction and Python performance tests. Include
  `test_completion_binding_capture.py`, `test_completion_reconciliation.py`,
  `test_python_performance.py` and the [publication checks](early-delivery-checks.md).
  Compile changed Python for supported runtimes (current matrix 3.12–3.15).
  Run affected `ty` 0.0.95 analysis including the extensionless helper and
  tests, compare diagnostics to the same base and report gaps separately.
  No new diagnostics, suppressions, exclusions or weakened required checks.
  Verify the exact helper digest and inspect the diff for routing neutrality.
  Retain native full-suite partitions, aggregation and security checks.
- **Recovery:** Revert the source and matching digest together through a
  reviewed PR. Existing readers must still read prior records. Keep all
  failed attempts, bindings, receipts and branches. No state rewrite,
  installation or live change follows from rollback of source.

**Gate ledger:** Domain, Behavior, Spec, Contract, Test-driven implementation,
Refactor, Review/Integrate and Maintain/Retire are required and pending.
Release, Deploy and Operate are not applicable and have not run for the
reasons in the plan. No exceptions. No measured cycle-time gain is claimed.

## Visual Evidence

Boundary and data/trust — required: A's ownership and input table.
Interaction and state — required: B's ordered transition table and C's
linked decision table. Dependency/deployment — required: the handoff table.
Schema — not_applicable: no new persisted relationship or format.
Quantitative — not_applicable: execution counts are test assertions; no
performance comparison is inferred. The lifecycle maintainer updates the
tables and adjacent Text Equivalents when the corresponding CLI, isolation,
CI interpretation or ownership contract changes.
