# Verify one remote result for the tree being pushed

**Proposed lifecycle contract · INT-002 through INT-006.** For an enrolled
profile, run fast focused checks locally, commit the entire candidate, validate
that tree once through the consumer's remote GKE Dagger pipeline and retain its
proof before publication. A successful run on an earlier tree cannot authorize
a push. The target for the local TDD loop is under three seconds per focused
check; record measured time separately from correctness. Keep the current
[Linux sandbox](../../specs/dbsctr_v3_lifecycle/features/evidence-checkout-isolation.md),
network restrictions, credential boundary and 600-second maximum unchanged.

## Selection and trust

**Review question: what proves this producer tested the required inputs?**

| Source to consumer | Required binding |
|---|---|
| Approved applicability plan to Begin | Optional closed `tree_proof` object: `schema_version: 1`, `authority_id` (a bounded check ID) and `check_plan_digest` (SHA-256). Bind the canonical repository, committed Engineering Profile path and blob, selection, plan digest and target to the launch and Cycle Record. |
| Trusted consumer configuration to lifecycle | Match one independently provisioned read-only verifier for the repository, profile and authority. Pin its identity, version, check plan, approved producer and runtime. An enrolled profile requires the matching declaration; missing, unreadable, conflicting or unsupported policy blocks. A branch cannot select a program, endpoint, credential or weaker policy. |
| Remote producer to verifier | Authenticate the successful terminal run and immutable proof generation for the expected repository and full tree ID. The consumer maps its native object, for example `proofs/<tree_sha>.json`, to the verified facts below. Verify provenance and approved writer access independently of the object contents. |
| Verifier to lifecycle | Return a bounded, versioned result over the approved read-only interface. Match producer, repository, check plan, environment, toolchain and tree against trusted expectations. Retain the run, attempt, object identity and digest, verification time, validity and individual check outcomes. |
| Lifecycle to publication | Bind one accepted observation to the cycle, profile, policy, verifier and tree in private custody. Under the publication lock verify applicability again against the exact source being sent. Keep protected candidate CI and merge authority separate. |

**Text Equivalent.** The plan declares what the repository requires. Independent
configuration selects who can attest it. The verifier authenticates the
producer and result; the lifecycle checks the subject and records the decision.
Neither a path, a locally written success document, a matching hash alone,
command output nor a cache-hit label proves origin. Never pass cloud credentials
into `record-evidence`. No repository-provided code executes with verifier
credentials. The lifecycle runs no remote job and needs no cluster write access.

Use the existing [evidence bindings](../../specs/dbsctr_v3_lifecycle/features/workflow-evidence-bindings.md)
and [execution reuse](../../specs/dbsctr_v3_lifecycle/features/execution-evidence-reuse.md)
for their current purposes. The opted-in plan assigns targeted local evidence
to kernel gates and local review, and assigns the full test, coverage and typing
requirements to the publication proof. Review/Integrate still evaluates the
combined change. Preserve every separately declared local obligation and
predecessor. Changing an existing obligation requires reviewed policy change.
Recording a proof cannot set a gate, approve an exception or turn an advisory
observation into a passing execution.

## Interface and lifecycle

`dbsctrctl record-tree-proof --json` uses the active, owned, clean checkout and
the verifier selected above. Resolve the commit and `HEAD^{tree}` from actual
Git objects without replacement history. Request the expected repository, tree
and check plan from the verifier, with bounded time and input/output. Keep the
consumer-specific wire format behind that interface. No caller-supplied
success flags, arbitrary command, proof path or ambient provider selection.

Use one read-only `verify` operation. Follow the managed helper checks in
`continuous_validation/remote_engine.py` for a trusted installation, regular
file, owner, permissions and pinned digest. Pass a closed JSON request on stdin
to the installed verifier outside the checkout, with no shell, repository
imports or inherited agent credentials. Version 1 binds `schema_version`,
`repository`, `authority_id`, `profile_blob`, `check_plan_digest` and `tree_sha`.
Require one bounded JSON reply bound to the request digest. The success reply
also identifies the producer, run, attempt, immutable object generation and
digest, environment and toolchain digests, validity interval, `tested_tree_sha`,
`overall_ok` and per-check results keyed by the approved check IDs. Validate
exact membership against the independently pinned plan. The verifier owns
provider-specific authentication and threshold evaluation. A nonzero exit,
timeout, malformed reply or loss of verification authority yields no credit.
The consumer supplies the verifier separately; source tests use a fixture.

Require `tested_tree_sha` equal to the full Git tree OID in the repository's
object format and `overall_ok` exactly boolean `true`. Require explicit,
successful, complete outcomes for the selected test population, coverage
scope and threshold, and typing scope, environments and diagnostic policy.
Require every other check in the pinned plan. Missing partitions, ignored
failures, skipped checks, mismatched inputs or unverified reuse fail. Reject
duplicate fields or identities, coercion, unknown versions, invalid lengths
and unrecognized status. Keep tokens, native payloads, logs and private
locations out of output and Git.

**Review question: when must validation run again?**

| Given | When | Then |
|---|---|---|
| Neither trusted enrollment nor a proof declaration | Existing workflow runs | Preserve current commands, gate and completion behavior. Perform no verifier lookup against remote infrastructure. |
| Matching enrollment | Worker finishes local Gate Commits including docs, fragment and reconciliation | Select the settled tree. Ask the existing producer for one validation only if admissible proof for these inputs is missing. An in-flight run stays with its owner. |
| Authentic complete result | `record-tree-proof` rechecks the unchanged checkout, profile and policy under lock | Append a verified receipt to the Cycle Record and return its ID, tree and status. Repeating the same observation is idempotent. No Git or provider write. |
| Proof missing, pending, failed, expired, revoked, ambiguous, corrupt or unavailable | Record or Final Push checks it | Report a bounded reason and affected tree, retain the attempt and hold publication. A later failed or revoked decision supersedes earlier success. No heavy local fallback. |
| Same tree and all policy inputs still match | Retry or authorized history-only change | Reuse the verified result when the producer permits tree-based reuse. Recheck current validity and normal lineage. An identity or policy change requires fresh admission. |
| Tree changes, even only a fragment or merge resolution | Final Push, retry or resumed work | Retain old evidence, require proof for the new tree, then reassess. A changed profile, authority or material scope also requires its approved plan transition. |
| Push may have happened | Recovery resumes | Observe the actual ref and PR first. Reconcile the frozen proof for that publication, preserve uncertainty and avoid a second push. No retrospective fabrication. |

**Text Equivalent.** Only a current, complete, authenticated receipt for the
tree and approved inputs permits publication to proceed. Rechecking a receipt
does not rerun the suite. Changed inputs invalidate credit. A changed head
still requires normal Git checks. Failed or uncertain effects retain history.
Technical proof validity is independent of the operator's approval. Expose
`missing`, `verified`, `stale`, `failed` or `unavailable` and a bounded reason
in the private cycle status. Offline readback reports the last observation
and never claims fresh provider verification.

Check all publication routes, including managed drafts and follow-ups. Before
entering `finalizing` or issuing a new push or PR write, re-read the record,
effective policy, authorization, target, clean source and proof. Pin the actual
outgoing object to the verified commit; reject a race instead of sending a
moving `HEAD`. Hold on unavailable freshness or an unsupported route. Do not
hold a target lock while a remote suite runs. Freeze proof identity with the
publication and verify stored correspondence offline during accounting. A
later unrelated base change cannot rewrite historical evidence. Local-only
completion retains its existing offline scope.

## Compatibility, recovery and acceptance

Preserve existing record and plan meanings. Give opted-in records a version
that older writers reject before mutation. Reject attempts to drop the
obligation through resume, plan replacement, amendment, retry or an alternate
completion path. Retain immutable attempts in existing private evidence custody;
use the existing lock and durable write protocol. On rollback stop new
enrollment, keep a compatible reader for pending cycles and receipts, and
resolve outstanding effects before retiring verifier access.

Use disposable Git repositories and a controlled authenticated-verifier
fixture. Exercise plan selection, no enrollment, omitted policy, unsupported
writer, forged success, wrong repository/producer, partial coverage, incomplete
typing, `1` in place of `true`, stale/revoked results, provider loss, redaction,
concurrent recording, input drift between read and write, crash recovery and
post-delivery readback. Assert one producer execution on the successful path,
zero full local executions, zero writes on each failed admission and no
credential or network changes in the sandbox. Extend the affected cases in
`test_dbsctrctl.py`, `test_completion_evidence_policy.py`, `test_evidence_reuse.py`,
`test_draft_merge_completion.py` and `test_published_feature_followup.py`.
Real producer provenance, permissions, latency and cache reuse require
separate consumer qualification. If the producer cannot prove a required
fact, activation stays blocked.

## Visual Evidence

Boundary, data/trust and schema are required: the binding table and Text
Equivalent define each handoff and its cardinality. Interaction and state
are required: the transition table and Text Equivalent define retry and
invalidation. Dependency/deployment is required in the [handoff](README.md).
Quantitative is not_applicable: the TDD target and execution-count assertions
are prospective; there is no measured series. The lifecycle maintainer owns
these tables and updates them with the policy, verifier or publication contract.
