# DBSCTR V3 Lifecycle

## Local evidence and advisory CI

[Finish evidence on a settled candidate](features/evidence-cycle-speed.md)
describes how to use a read-only Python environment, bind each changed
gate to its outputs and finish outstanding checks after the last commit.
Source validators default to `PYTHONDONTWRITEBYTECODE=1` only when the key
is unset and undeclared. A partial shadow report gives no credit for
unfinished checks. Required CI and publication proof remain independent.

## Worker files and publication proof

The lifecycle owner checks [worker files](../../initiatives/dbsctr-swarm-validation/WORKER-FILES.md)
and [remote proof](../../initiatives/dbsctr-swarm-validation/TREE-PROOF.md).
Discovery owns the selection. The Build primary owns the final tree. The
consumer authenticates producer identity and native results. Distribution
qualifies each installed pair before enrollment. No live policy ships here.

Use `--claims docs/initiatives/<slug>/claims` for direct committed
`claims/<slice_id>.json` values. The sorted map has the same approval as
`CLAIMS.json` or stdin for identical inputs. The 64-member and 256 KiB limits
apply to the whole selection. Each worker reviews its own
`docs/specs/<context>/changelog.d/<cycle_id>.md` or the shared `CHANGELOG.md`.
Keep the exact regular file in a Gate Commit and in the final diff against
both the cycle baseline and any reconciled upstream.

**Review question: when can an enrolled GitHub draft issue a write?**

| State and owner | Required observation and transition |
|---|---|
| Discovery and Begin | Match the optional `tree_proof` declaration (`schema_version: 1`, `authority_id`, `check_plan_digest`) to independent policy. Pin the policy digest in the launch and native execution version 2 in schema 5. Older writers reject that execution version. Unenrolled records retain their original versions. |
| Active worker | Satisfy local obligations. The consumer reuses or runs one GKE Dagger validation on the settled tree. `dbsctrctl record-tree-proof --json` requests read-only verification, retains the observation privately and leaves gates unchanged. |
| Final Push | Under the publication locks recheck the accepted result before finalizing and before each new effect. Require `tested_tree_sha` equal to `HEAD^{tree}`, `overall_ok` exactly true and all pinned checks passed. Bind the receipt to the outgoing commit and frozen publication. |
| Changed or unavailable proof | Hold the write. Preserve attempts, resolve changed policy through reviewed enrollment, and record fresh proof for changed inputs. A rejected observation supersedes credit. |
| Uncertain publication | Observe issued effects before retry. Keep the frozen receipt for offline accounting. A later expiry does not rewrite a delivered result. Protected CI and merge still have their own owners. |

**Text Equivalent.** Only current authenticated proof for the selected
profile, policy and tree permits a new write. The verifier never starts a
suite. A changed fragment changes the tree. Retain old evidence and resolve
uncertain effects before rollback. Keep a compatible reader for open cycles.
The lifecycle maintainer updates this table with admission or recovery changes.

The independent host policy at `/etc/dotfiles-ai/tree-proof.json` has
`schema_version: 1` and `profiles` with one entry per repository and profile.
Each entry binds `repository`, `profile`, `profile_blob`, `authority_id`,
`check_plan_digest`, `verifier` (absolute installed executable),
`verifier_sha256`, `verifier_version`, `producer`, `environment_digest`,
`toolchain_digest` and `checks` (unique IDs including `tests`, `coverage`
and `typing`). Keep policy and verifier under administrator ownership outside
the checkout. Provision permissions and verify the producer separately.

The installed verifier accepts only `verify` with the linked version-1
request on stdin. Its reply binds `schema_version`, `request_digest`
(SHA-256 of the canonical request), `repository`, `tested_tree_sha`,
`check_plan_digest`, `producer`, `verifier_version`, `environment_digest`,
`toolchain_digest`, `run_id`, positive integer `attempt`, `object_generation`,
`object_digest`, UTC `valid_from` and `valid_until`, boolean `tree_reuse`,
`overall_ok` and `checks` mapping every pinned ID to `passed`. The check plan
defines required populations, partitions, thresholds, environments and
diagnostics. The verifier authenticates them before returning success. Its
service owns access, revocation, security updates and retirement. Hold on
unsupported replies or incomplete provenance. Offline status describes the
last observation only. Retain existing local evidence isolation and limits.

The [reviewed ordinary launch](features/reviewed-ordinary-launch.md) consumer
binds a verified selection to one fresh registration per member, including a
bounded checkout catch-up. Unrelated slices may wait. Each prerequisite of
the selected member must be delivered and present at the observed target.
The committed section and document deferral rules still apply.

After an `uncertain` result, preserve the checkout and claim journal. On the
next authorized turn, use the original request to check Git and the cycle
record before attempting another write. Ordinary Begin, draft workers and
Initiative Auto must all stop if the journal cannot be verified. Never delete
the database or reconstruct its missing identity file to release a claim.
The controlled source tests grant no live authority.

The [ordinary Begin restart contract](../../initiatives/dbsctr-auto-forge-parity/ORDINARY-BEGIN-RESTART.md)
binds a protected retained-approval checkpoint to native Begin. No live startup
trigger or fresh approval issuer is provided.

For a prepared GitHub Initiative, `draft-worker-batch preview` binds the selected
slices and worker routes to one draft-only approval. Without a wave, the grant
expires as before. Build may accept the operator-reviewed digest and resume
its durable grant. See the
[batch contract](../../initiatives/native-slice-builders/DRAFT-WORKER-BATCH.md).
With `--source`, `--manifest`, `--base-branch`, `--github-account` and
`--writer-agent`, the batch is draft-only: its recipe is derived from committed
Discovery material, the native service is qualified live, and a single
worker needs no owner recipe, capacity file or protected-delivery enrollment. New draft-only
grants bind installed code and the exact-message protocol. The writer is
not pinned to an OpenCode release. Each connection must prove the live
service identity and version. Check the exact model and variant at review
and before issue. A parked assignment needs its reserved inbox ID and
payload; consumption needs that same user message by ID with its text and
metadata. A version-only upgrade can resume compatible grants. Older
version-bound grants keep their original checks. OpenCode's state directory may
be an alias owned by root or the user when its target is owned the same way
and private itself or below a private ancestor. Run the opt-in
`test_initiative_opencode_live.py` check to qualify a new host.

[Worker continuation](features/worker-continuation.md) adds optional GitHub
recipe schema 6. Review the worker claims, including generated and imported
paths, before accepting a grant. The controller advances disjoint assignments
in one journal and reports each slice through `initiative-auto status`. Older
recipes stay serial; supervised sequential execution is the default. For one
qualified wave, select `--wave-limit N` at Auto Start or draft preview and
acceptance. Review the members, limits, launch origins and delivery ceiling
at the terminal. Schema 3 retains that
exact operator decision in the original grant across reconnects. New effects
require current technical proof and active native command permission. Only the
independent qualification owner can renew the proof for the identical subject
and unchanged limits; renewal cannot expand scope or bypass revocation. Use
one worker when service capacity, native permission or the exact interactive
decision is unavailable. Live qualification remains separate from the
controlled tests.

After a lost reply, resume the same grant. Final Push retains separate
claims for the feature push and PR creation. A missing or mismatched result
holds the claim. After legacy grant expiry, wave proof expiry or revocation,
the controller can verify issued effects and finish recording an existing
publication. Only verified protected delivery releases a dependency. A native
merge observation alone leaves a pending ledger reservation in place. On
rollback, stop new effects and keep the journal, claims and receipts for a
compatible reader.

Use [`dbsctrctl session-relay`](features/session-relay.md) to search
authorized session metadata, inspect a task, preview an exchange or read
its private status. In Build, `send` delivers one scoped message from
standard input to one verified top-level session after OpenCode's
permission prompt, and is never remembered. Search and status never wake a
peer. One verified
request can receive progress, blockers and one terminal result. A native
message is data; only the owning authority can resolve a decision. The
OpenCode permission and paired Linux rollout slices own activation.

[Completion at verified merge](features/draft-merge-completion.md) specifies
the plan-bound `draft_pr` contract, implemented in source: publication freezes
the source and frees the checkout; a verified native merge can be recorded
while delivery proof is pending. The coordinator consumes frozen publication
rather than waiting for completion. A cycle uses it only when its approved plan
binds the contract; v1 receipts remain the route for historical records.

After two to 32 clean target updates on an original published GitHub draft,
preview the actual merged PR head and merge with `complete-external --cycle-id`.
For the qualified single-PR GitHub queue squash shape, select
[`--proof merge_queue_squash`](features/merge-queue-delivery-correspondence.md)
to bind the native tested candidate and landed result. Queue evidence may
account for merge latency; it does not authorize retirement.
The [refresh history table](features/draft-merge-completion.md#consecutive-clean-base-updates)
shows how `base_refresh_chain` verifies each step against protected history
and preserves the original Gate Commits. Qualify readers before recording
this proof. If verification fails, retain the publication and pending state.
When clean target refreshes alternate with linked follow-up source,
`base_refresh_segments` verifies each refresh and each recorded follow-up
under the [segment table](features/draft-merge-completion.md#refresh-and-follow-up-segments)
instead.

The same [Initiative handoff](../../initiatives/dbsctr-workflow-convergence/BUILD-HANDOFF.md#publication-and-evidence)
sequences [isolated evidence commands](features/evidence-checkout-isolation.md),
[section-scoped document authority](features/initiative-section-authority.md),
[reconciled gate reuse](features/reconciled-gate-reuse.md) and
[later-slice document declarations](features/deferred-discovery-documents.md).

[Initiative Auto continuation](../../initiatives/dbsctr-auto-forge-parity/INITIATIVE-AUTO.md)
defines the private grant and execution contract. The source owner combines
committed material and an enrolled target with a controller, native writer, and
provider proof. The controller reserves the target and verifies native session
and dispatch identity before the managed Begin path can register a fresh slice.
The private execution journal keeps uncertain requests reserved for readback.
Normal Draft PR and follow-up registration preserve their existing approval
paths. A live two-slice demonstration after the originating session closes is
required to qualify the installed controller and writer for Auto.

Managed Start reviews and confirms one exact scope through
`dbsctrctl initiative-auto start`. Resume uses the retained grant and journal
through `dbsctrctl initiative-auto resume`. Its watch option runs the same
controller in an independent process. The repository owner supplies the
private runtime recipe and installed qualification under common-Git custody.
The recipe binds the authority checkout, manifest, named operator account,
writer agent and committed applicability plan for each prepared Worktrunk
checkout. The qualifier binds the running controller and writer source to
the exact OpenCode v2 service.

**Prepare an ordinary GitHub recipe offline.** In the enrolled checkout,
prepare an owner-only (`0600`) JSON file outside version control. Example for
one prepared slice (replace the paths, account, branch, cycle and digest):

```json
{
  "schema_version": 1,
  "authority_checkout": "/home/operator/src/example",
  "manifest_path": "docs/initiatives/example/MANIFEST.json",
  "github_account": "pilot",
  "writer_agent": "build",
  "slices": {
    "first": {
      "branch": "example-first", "cycle_id": "EXAMPLE-FIRST",
      "context": "example", "risk": "critical",
      "plan_path": "docs/initiatives/example/first.plan.json",
      "plan_digest": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    }
  }
}
```

From the authority checkout, compute the plan's raw-byte SHA-256 and put
that value in `plan_digest`. Then install and inspect the recipe:

```sh
git show HEAD:docs/initiatives/example/first.plan.json | sha256sum
dbsctrctl initiative-auto recipe-author --from "$HOME/private/example-recipe.json"
dbsctrctl initiative-auto recipe-preview
```

Both commands check the local fetch and push origins, policy on the enrolled
target branch, and manifest and plans at the authority checkout's HEAD.
Compare `recipe_digest` across both reports; it identifies the normalized
recipe Start reads. Review the manifest digest, target, account, eligible
operator IDs and CI producers separately. Neither command contacts GitHub or
issues a grant. Start still requires live verification and explicit approval.
Authoring the same contents again is safe. A different recipe conflicts with
the immutable `initiative-runtime.json` in common-Git custody: preview the
installed recipe and reconcile the draft before retrying.

The controller parks the exact first Build request in a fresh primary native
session, registers Begin, and releases that request from the native inbox.
The local-only GitHub enrollment rechecks the original grant immediately
before coordinator admission and protected merge. Previously issued effects
can still be observed after mutation authority stops. Use a separately
qualified exclusive writer service for the installed two-slice restart test.

[Post-delivery receipts](features/post-delivery-receipts.md) specifies how a
completed draft delivery can be linked to a later verified merge and individual
review outcomes without changing the original Cycle Record. It distinguishes
machine proof from the named owner's judgment. The source contract is
implemented in source; installed qualification is separate.

[Operator CLI fixes](features/operator-cli-fixes.md) specifies tracked-path
staging, actionable amendment and registration refusals, the handoff for an
already-published PR, and safe removal-check scope and process evidence.
The six fixes have separate source cycles; their installed qualification is
owned by distribution.

[Host-independent tests](features/host-independent-tests.md) specifies that a
test reads no operator-private state from the real home, and that a
version-sensitive capability of an installed tool is asserted only under an
opt-in naming a qualified executable, which configured CI always sets. It also
records the R&D worker's V1-only session discovery as a gap owned by the
OpenCode V2 migration. It is implemented in source and changes no installed
behavior.

[Completion reconciliation](features/workflow-completion-reconciliation.md)
specifies the new Discovery-defined successful-completion route: multi-PR and
amendment provenance, affected evidence reuse, early structural preflight and
cleanup-independent completion. It is normative Discovery, not installed behavior;
historical receipt meanings remain unchanged.

[Evidence bindings](features/workflow-evidence-bindings.md) specifies its trusted
input/requirement declarations, helper-owned capture, runtime freshness probes and
supported legacy enrollment. Neither changed paths nor old status bits substitute
for these identities; this is a source contract, not installed qualification.

The source implementation extends the existing completion and amendment owners:
reconciliation receipts use version 3, with exact-tree segment proofs and separate
version-4 rebased segment payloads. Those segment payloads use reconciliation refs,
not standalone version-2 retention claims. Evidence-policy revisions append
amendment version 3 without replacing the original applicability plan. Historical
reading stays offline; runtime observations occur only on the explicit completion
path after structural checks. Source delivery does not activate managed tooling
or recover a consumer; the distribution slice owns that separate qualification.

[Coordinated delivery](features/integration-runtime-adapters.md) connects explicitly
enrolled tasks to one durable final-candidate slot, rebase qualification and the
original task's repair obligation. Protocol 2 retains version-1 offline records;
source-only delivery and old cycles remain off unless explicitly enrolled. The
shared Actions worker and native producer bindings require separate target
qualification and enrollment after source delivery. Dagger and CI selection keep
their existing owners and activation state. The
[personal GitHub protection reader](features/github-protection-reader.md) adds
an optional GET-only verifier and a credential recipe, so the pilot's PR/merge
credential holds no Administration permission.

[Verified rebased delivery](features/rebased-delivery.md) adds explicit
`complete-external --proof rebased_commits` source support. It retains original
phase IDs/evidence, verifies each landed change and native introducing PR, and
preserves original objects through a private evidence ref. Cleanup-history
verification rechecks that custody and correspondence; other runtime guards
remain authoritative. Managed activation and queue/CI feedback adoption stay
with the existing owners through the delivery Initiative handoff.

[Retained cross-repository Initiative authority](features/cross-repository-initiative-amendment.md)
extends the amendment route for a separate coordinator checkout without importing
its documents into the Build repository. Exact approval, retained native custody,
fresh gates and a local Engineering Profile checkpoint remain required.
Historical profile closure uses the immutable amendment's recorded checkout
commit, not the inspecting task's current profile; current-state admission
continues to require its authorized committed profile.

Supervised mechanical CI repair accounting is specified in
[`features/supervised-ci-repairs.md`](features/supervised-ci-repairs.md).
It is independent of automatic integration policy, grants no merge or gate
authority and requires separate reviewed managed activation before consumer use.
The [settled remote validation guidance](features/remote-validate-once-repair-loop.md)
defines when to reuse a complete result and when an exact, supervised repair
may be proposed. Local gates and native protected-branch checks still apply.

[Evidence rerun invalidation](features/gate-evidence-invalidation.md) specifies
the PY-02 repair: replacing a disposed gate with failed or unavailable evidence
reopens later required passed gates, even when the source HEAD is unchanged.
Historical evidence, current exception rules, schema compatibility and command
admission remain intact. Evidence and manual result replacement share the same
internal transition policy. Source validation and managed installation remain
separate claims.

The [PY-09 measurement foundation](features/python-performance.md#py-09-measurement-only-foundation)
adds opt-in synthetic CLI benchmarks and shared evidence before optimization.
The CLI foundation is implemented as repository-owned stdlib tooling. Retained-CI
analysis and isolated snapshot-memory evidence remain dependent source slices,
owned by distribution and continuous-validation respectively. No measured gain
or runtime activation is claimed.

Run from a clean committed checkout with an existing supported Python interpreter
and qualified native Git. Choose a fresh private output directory outside the
checkout; resolving the temporary parent avoids symlinked system temporary paths:

```sh
output_parent="$(python -c 'import pathlib, tempfile; print(pathlib.Path(tempfile.mkdtemp()).resolve())')"
python tests/benchmarks/python_performance.py cli --source-tree . --output "$output_parent/baseline"
python tests/benchmarks/python_performance.py report --input "$output_parent/baseline/timing-1-help.json" --output "$output_parent/report"
```

The default run measures eight workload/history cells in separate timing and
Git-count cohorts, with one warmup and ten recorded attempts per cell. `--smoke`
uses one recorded attempt and does not satisfy a full baseline. `--profile` adds
a separate attribution cohort and retains private profiles. Repeat `--input` to
validate more records; reports keep input files separate and mark authenticity
unverified. Raw output, paths and profiles remain private. The runner refuses
changed source/tool identities, unsafe paths or unqualified Git configuration;
it never installs tools, activates the harness or profiles private stores.
Standard system Git LFS definitions are accepted only with fresh proof that no
path selects a filter. Active filters, altered definitions and submodule sources
remain unavailable; the runner never edits host Git configuration to qualify.

The [behavior-preserving Python performance specification](features/python-performance.md)
owns the current source-only optimization tranche: query scaling, bounded
optional telemetry, diagnostic correctness, profiling and compatible CI/startup
evaluation. Its implementation and performance gains remain pending; existing
harness behavior and activation authorities are unchanged.

[Platform and language specialists](features/platform-specialists.md) extends
conditional selection to shell, host/container/cloud operations, async Python,
modernization review and Mojo while preserving existing lifecycle and QA ownership.

The [infrastructure/framework follow-up](features/platform-specialists.md#follow-up-infrastructure-and-framework-specialists)
adds three Pulumi methods, Django/DRF, Hetzner Cloud and Dagger through the existing
conditional Python/Cloud routes. Framework and provider detail is selected for
actual task evidence; the existing Python audit retains its generic assessment scope.
Installation supplies guidance, with target execution validated by its project.

The [notebook/host/interop expansion](features/platform-specialists.md#notebook-host-configuration-and-rustpython-expansion)
adds marimo authoring, Jupyter conversion and WASM qualification plus original
Chezmoi, PyInfra and Python/Rust methods. Active notebook mutations retain
`marimo-pair` ownership. Platform and Python tables own their distinct triggers;
only task-relevant resources load. Prefect is outside this expansion.

[Native router qualification](../../../tests/fixtures/skill_router/README.md)
tests implicit selection separately from explicit DBSCTR navigation. The native
catalog supplies descriptions; matching modules own conditional trigger tables;
selected bundles supply methods and resources. Common discovery detail is loaded
only when needed. A bounded physical-sibling resolver handles permitted guidance
missing from registration without searching other homes or bypassing disablement.
The maintenance experiment records actual usage and quality separately; the first
comparison demonstrated no end-to-end token saving.

[Conditional Python specialists](features/python-specialists.md) defines bounded
selection of design, property-testing, profiling and tooling guidance. The Python
module routes; project policy and existing lifecycle/QA authorities retain control.
The standalone `python-audit` entrypoint considers fourteen assessment lenses and
applicable database boundaries for explicit repository assessments and refactor roadmaps.
For architecture-only requests, the same coordinator starts with system/context
boundaries, package/public-import structure, component design and accepted
dependency contracts; other lenses follow relevant evidence. Ask: `Use
$python-audit to audit architecture only and prioritize bounded refactors.`
The [architecture extension](features/python-specialists.md#architecture-assessment-extension)
keeps project policy authoritative and architecture checkers optional unless the
project selects them. It does not claim full cross-language audit coverage.
Its [audit contract](features/python-specialists.md#audit-interfaces) separates
review coverage, validation results and later implementation.

[Python and database composition](features/python-data-specialists.md) adds
conditional test/type/retry/resource/telemetry techniques and Python database
boundaries. The existing Data module routes selected DuckDB, ClickHouse and
Databricks guidance. `database-audit` assesses detected stacks and returns a
source-backed roadmap; both audits separate static review, live/check evidence
and later remediation. Existing targets, tools and installer owners retain authority.

[Conditional Python stack and runtime methods](features/python-specialists.md#conditional-python-stack-and-runtime-expansion)
add Pydantic, FastAPI, Typer, Polars, Atheris, package-release and free-threading
techniques. Python owns the canonical selectors; Data delegates actual Polars
work to the same method. The Python audit retains fourteen generic lenses and
adds relevant methods within its chosen scope. Existing QA, publication authority
and project-selected tools remain unchanged; installing guidance does not run
its framework, fuzzing, build, runtime migration or publication recipes.

[Advanced Python methods](features/python-specialists.md#conditional-advanced-python-methods)
add process/subinterpreter boundaries, dataframe contracts, Arrow interchange,
selected mutation testing and durable jobs. Python owns conditional selection;
Data shares the dataframe and Arrow methods. Both audit scopes assess relevant
boundaries without starting campaigns or workers. These five bundles are locally
authored from primary documentation; the existing vendored inventories remain
unchanged. Project runtimes, backends, queues, QA and delivery authority remain
project-owned.

Codex CLI and Desktop can use the shared lifecycle from the current conversation
by targeting a validated Worktrunk task checkout explicitly. Repository commands
use its working directory and file edits use absolute paths. Desktop attachment
and conversation relocation are not prerequisites; neither explicit targeting
nor unavailable metadata authenticates native session identity. The
[workspace contract](features/worktrunk-native-workspaces.md) preserves checkout,
profile, launch approval and native permission checks.

## Python typing coverage

[Python typing coverage](features/python-typing-coverage.md) defines concise
project-selected typing obligations throughout existing DBSCTR, Discovery and QA.
For the selected migration, ty is the intended primary checker. Full scope includes
tests and notebooks, with environment bindings and separate analysis/diagnostic
results. Consumer projects own migration comparisons and bounded remediation;
temporary legacy-checker guidance is removed after migration acceptance.
Existing core skill entrypoints and lifecycle instruction contracts implement
this policy. Managed installation and consumer qualification follow separately;
source tests do not prove activation. Existing Python specialist routing remains
intact; no checker runtime, skill, module or shared wrapper was added.

## Effective Initiative authority source interface

The [published-feature follow-up prerequisite](features/published-feature-followup.md)
specifies explicit new-cycle admission on one existing published GitHub PR head,
with digest-bound Initiative approval, or the approved applicability plan of a
plain cycle, and accepted-default reconciliation. It
preserves prior completed cycles and does not claim installed qualification or
waive native CI, exact-head merge approval, managed activation or data safeguards.
If a push succeeded but its readback was interrupted, the same feature describes
how to recapture expired host gates for the exact published tip while preserving
the installed writer and the PR's draft or ready state.

[Digest-bound authority amendment](features/initiative-authority-amendment.md)
defines the narrow source interface for explicitly updating effective
Initiative authority on an existing ACTIVE native-owned schema 3/4/5/6 cycle.
Original registration, import, approval, commits and failed evidence remain intact;
validated ordered amendments reopen required gates, not erase their history.
Ordinary begin/resume retains exact effective-receipt matching without silent
amendment. The proposed command changes no Git state and imports no documents;
later ordinary Gate Commit validation owns exact document import and lineage.
`initiative-amend` provides offline preflight and exact-digest terminal or
agent-confirmed apply. Durable private preimages, approved-plan envelopes and
deterministic outcomes preserve exact retry without freezing normal record progress.
Required gates need newly executed evidence. An ordinary recorded Gate Commit
establishes the approved document closure and its versioned checkpoint; completion
checks that closure again at HEAD. Changed selected blobs, including editorial
changes, require fresh amendment authority. Native updated writers share local
serialization; old/incompatible writers must still be kept out operationally.
This is source delivery, not installed/deployed CLI qualification.
Separate merged installation, exact real-cycle amendment consent and independent
native permission repair remain required; preserve the blocked retirement cycle.
The linked feature owns accessible boundary/interaction/state/trust/dependency
tables and Text Equivalent; revisit them together on represented contract changes.

## Administrative retirement Discovery

[Cycle retirement recovery](features/cycle-retirement-recovery.md) specifies
record-only superseded/cancelled/empty dispositions, verified local archival,
separately approved preparation/manual Worktrunk removal, and required lifecycle
reachability across migrations. It reuses existing evidence owners; completion,
preservation and checkout existence remain independent. This is an approved
specification amendment, not implemented CLI behavior or automatic cleanup
activation. Existing failures and immutable local completions remain truthful.

## Operator Git setup

Use the portable [Git identity and signing guide](../../git-identity-signing.md)
to configure native profiles and signing for normal lifecycle commits. Git
configuration supplies these defaults; this reference adds no lifecycle policy,
record schema, or runtime identity checks. Inspect the effective settings in the
actual checkout before committing.

## Completion after an external merge

The [external completion contract](features/external-merge-completion.md) adds
`complete-external --pr-number NUMBER --expected-head OID --expected-merge OID`.
It reconciles an already merged GitHub PR with the retained cycle source, including
an identical-tree squash, without pushing or creating another draft. Existing
completion gates, evidence and source ownership remain required. `--preview`
verifies without completing; `--cycle-id` verifies/retries an already externally
completed record, including a native Initiative whose active pointer was removed.
Native Initiative completion reuses the existing generic shared mutation lease
and continuation checks. The handler verifies the requested cycle and filename,
then rereads delivery, worktree and execution bindings under evidence/target
locks; completed retries retain the original receipt.
This proof grants no merge, deployment or checkout-removal
authority and does not change automatic delivery's merge-only execution contract.

## Forgejo local-only source interface

The [bounded Forgejo contract](features/forgejo-local-registration.md) adds typed
Initiative manifest/receipt schema 2 and native Cycle Record schema 6 for an
explicitly selected Forgejo `local` launch. Existing GitHub schema 1/5 workflows
remain unchanged. All four `--forge-*` selectors and the existing exact Initiative
launch approval are required; non-local Forgejo delivery remains unavailable.

The macOS transport reads an exact origin/account/repository Keychain item with
interaction disabled, using an isolated Git 2.56+ Basic-auth fetch. It never
stores credentials, starts login or infers API principal authority. Missing
runtime capability or Keychain access blocks the read safely.
Transport failures reap the leader, still clean its owned group and always
close pipes; unresolved cleanup reports a fixed unavailable category within a
bounded wait instead of exposing a raw permission error.
Selection enumerates metadata without password access, then reads only the
unique item reference with a single-item query and revalidates its identity.
The Git process keeps its private home; only the dedicated credential child
binds `HOME` to the current operating-system user's account record before native
Keychain discovery. Invalid home metadata fails without lookup or UI.

`complete-local [--cycle-id CYCLE_ID]` validates exact local source and gate
evidence without network activity, then retains an immutable completion with
manual delivery pending. Git helpers and lazy fetch cannot run through completion.
Final Push refuses this mode; local validation cannot authorize publication or
worktree removal. Managed installation and real consumer qualification require
the separately approved rollout of a verified merged revision. Full Forgejo
remote automation remains blocked under its original safety contract.

## Forgejo PR adapter source interface

The [Forgejo parity contract](../../initiatives/dbsctr-auto-forge-parity/FORGEJO-PARITY.md)
defines the PR adapter in `integration_coordinator/forgejo.py`. The adapter
checks an explicit, already qualified Forgejo v15 binding for the origin,
repository, API actor, source ref, target ref and expected head. It uses bounded
PR pagination and distinguishes an exact open match from terminal history.
Native readback verifies identity, refs, head and readiness when creating or
reusing a draft or ready PR.

Draft creation uses the qualified title representation and keeps the intended
title separate from the provider's draft prefix. PR creation is the adapter's
write interface. An uncertain create calls for read-only recovery of the exact
PR. A draft title edit requires a separately qualified conditional operation.

Source acceptance uses synthetic provider fixtures. Live credentials, feature
push, required CI, protected merge guards and deployment require separate
qualification. The installed Forgejo CLI route remains local-only.

## Forgejo CI assessment source interface

The [Forgejo CI source contract](../../initiatives/dbsctr-auto-forge-parity/FORGEJO-PARITY.md#forgejo-ci-source-interface)
pairs complete, bounded v15 commit-status reads in
`integration_coordinator/forgejo_status.py` with read-only assessment in
`integration_coordinator/forgejo_ci.py`. The approved plan binds every required
context to the repository and target, its allowed producer and the definition
digest. Each required context must have native success and a matching receipt
from the delivery owner's qualified execution reader. The assessment binds the
receipt to the native status ID, current run attempt and exact lifecycle
candidate, including the tested object, raw tree and source projection.

Provider-tagged results distinguish passed, waiting, failed, stale and
unavailable assessments. Incomplete observations, ambiguous attempts and
skipped work keep the candidate from advancing. Source fixtures exercise the
receipt interface. Live producer qualification, verified receipt custody and
protected integration remain separate.

## Forgejo protected merge source interface

The [guarded integration contract](../../initiatives/dbsctr-auto-forge-parity/FORGEJO-PARITY.md#integrate-through-the-protected-path)
defines `integration_coordinator/forgejo_merge.py`. The adapter requires a
persisted reservation for the exact candidate, a qualified guard and dispatcher,
an exact fixture grant, independent review, and current Forgejo CI receipts.
It durably claims the submission before requesting an immediate ordinary
expected-head merge through native branch protection.

Success requires native PR readback, the expected merge actor, the raw merge
commit with ordered base and head parents and the tested tree, and inclusion on
the target. The proof records the merge commit separately from its preserved
source projection. A lost response keeps the reservation fenced while the
adapter reconciles through read-only observations.

Source acceptance exercises these boundaries with synthetic fixture ports.
Native fixture qualification and consumer activation each require the
corresponding guard, identity, branch protection, and operating evidence.

## Managed Forgejo fixture source interface

Initiative Auto can use the Forgejo local Build proof with the shared private
controller and journal. The controller owns the ready pull request and the
guarded handoff after the exact required checks. Use the explicitly enrolled
private provider owner and retain approvals and native submission claims in
repository custody. The installed two-slice restart demonstration is the next
acceptance step. [Provider contract](features/forgejo-support.md#managed-initiative-fixture-owner)

### Consumer recipe for a real Forgejo repository

Recipe schema 5 enrolls one real Forgejo repository with the same maintained
controller. It is schema 4 plus a consumer block inside `forgejo`: `kind`
(exactly `consumer`), `provider_program` (a module that must be a regular file
in the coordinator package, pinned by `bridge_digest`), an optional
`pull_request_title` of 1 to 120 printable characters (the fixed candidate
title is the default) and `credentials` (the absolute paths of two owner-only
0600 regular files of at most 64 KiB, validated and never read). The bridge
copies and runs the managed program with `PATH=/usr/local/bin:/usr/bin:/bin`,
`LC_ALL=C` and `PYTHONIOENCODING=utf-8`; a fixture provider gets nothing else and a
consumer provider additionally gets `DBSCTR_CREDENTIALS_DIRECTORY`, under
the same budgets and reply validation. The standard HTTPS port is accepted in either
spelling and bound in its canonical form; the version pin stays. The merge
grant carries `schema_version: 1` and the controller's `activation_id`; the
fixture marker is refused. Review follows the observed protection: with zero
required approvals the matching activation identity is the review, otherwise
the independent reviewer rule applies unchanged. Schemas 2 to 4 keep their
exact field sets and their fixture behavior.
`initiative-auto start` and `initiative-auto resume` run the controller of a
consumer recipe as one transient systemd user service, created with the two
encrypted credential files by path and ended when the grant expires; the
service manager decrypts them into a credential directory that holds exactly
`forgejo-operator` and `forgejo-ci`, which the controller binds and from which
it reads a token only when one is needed. The provider receives that
directory's path in `DBSCTR_CREDENTIALS_DIRECTORY` and never a token, and every
Build and writer process the controller starts receives neither the path nor a
token. Fixture recipes keep their in-process launch. Installation is a
separate step.
[Consumer contract](../../initiatives/dbsctr-forgejo-consumer-auto/CONSUMER-AUTO.md#controller-for-a-real-repository)

## Workflow regression source interface

`WORKFLOW-REGRESSION-TELEMETRY` extends the existing CLI/evidence/phase owners;
there is no new CLI flag, registry, daemon or feature-control file. Typed optional
switches from the validated generated exact-repository workflow policy normalize
to sorted enabled IDs and a digest of non-secret effective settings. Snapshots
identify the selected source release/config; they grant neither native permission
nor action consent. Authorization, redaction, preservation hooks, gates and
approval enforcement are not switches. Missing/invalid activation disables optional
collection/actions and reports unavailable coverage rather than changing safety.

Classified fixed public diagnostic templates—not arbitrary user/project prose—feed
Observation records. Generic secret scrubbing alone does not certify a payload.
No raw args/errors, paths, project content/configuration, prompts, transcripts or
native actor identity enter feedback. Signature inputs are sanitized public
reproduction facts; source/feature correlation is not causation. Unknown schemas
refuse writes/exports without rewriting the original data. Schema compatibility
checks are necessary for flag-off rollback, not proof that a data downgrade or
irreversible migration is safe. No automatic downgrade is implemented here.

The existing private lifecycle evidence directory owns one mutable feedback
envelope. A repository-wide existing evidence lock, bounded to one second,
serializes expiry, dedup, counters and replacement. Temporary-file fsync, rename
and strict directory fsync leave old/new valid records on interruption; failures
report unavailable coverage. Limits: 256 observations, 16 KiB per record, 4 MiB
total, 30 days from last seen. Expire first, coalesce next, then drop new unique
overflow without evicting unexpired evidence. Preserve original failures and
nullable unavailable retry counts; occurrence/counter overflow refuses mutation.

Feedback remains local by default. The ordinary successful Final Push step may
flush only under revalidated exact-repository destination/sanitized-scope consent
and the captured cycle's native account. It pins `github.com`, classifies again,
uses a total 30-second deadline and at most three native API attempts with bounded
1/2-second backoff. It rechecks consent/deadline after backoff. No scan, review,
arbitrary evidence program or import call is an alternate publication authority.
No live GitHub publication was used to qualify this source.

Destination/key markers discover existing issues before creation. Persist create
intent before dispatch; ambiguous creation stays pending until exact rediscovery,
never a blind duplicate. Per-destination bindings preserve earlier pending/published
facts when newly approved destinations change. Bindings remain within the same
queue, bounded to 256 and expired with their observations; capacity blocks export
rather than losing evidence. Rotation prevents unchanged published records from
starving pending local work. Policy-off retains local and published facts.
Native Incident mutation stays `native-incident-invocation-unavailable`.

After coherent activation, selected CLI registration, evidence, commit,
reconciliation, delivery and preservation/removal boundaries capture helper-owned
start/finish times using the existing private phase ledger and its version-1
operation metadata. Starts persist before execution; crashed intervals remain
partial. Preflight is not registration; failed startup has no invented cycle.
Completed delivery reloads its validated captured cycle even after pointer removal.
Known failed exits and failed gate evidence remain failures. Optional capture errors
are bounded diagnostics and never turn a required evidence failure into success.

The existing `phase-report` reader retains its legacy version-1 output when no
operation metadata exists. With new metadata it emits a version-2 envelope:
`{schema_version:2, phase_profile:LEGACY_PROFILE, workflow_operations:COVERAGE}`.
Coverage exposes captured/complete/partial/failed intervals and excluded
unassociated diagnostics. Unknown dropped/unavailable/retry/remediation coverage
is null, not zero; usage/cost remain unavailable. These are helper intervals, not
complete primary autonomous runtime, native actor attribution or provider billing.
Performance comparisons still need predeclared comparable cohorts and all eligible
attempts, failures, retries, partial/unavailable denominators and equivalent quality.

Owner: dotfiles maintainer. Existing Cycle Records retain required gate evidence;
existing review/Incident/backlog/telemetry projections retain separate permissions.
Do not query raw databases/transcripts or read/create PM Kernel tickets to fill
availability gaps. Activation needs separate persistence/consent/redaction and
native GitHub permission-negative smokes. Rollback stops compatible optional new
actions while retaining evidence and work; no unmerge, migration, cleanup or restart
is authorized by source delivery.

## Supervised retirement source guards

`WORKFLOW-MERGE-CLEANUP` adds `agent-worktree --remove ABSOLUTE_WORKTREE_PATH`
to the existing foreground supervisor. The mode accepts no command, native
Worktrunk options or busy override. It rejects primary/current/unregistered,
relative/aliased, detached or locked targets; a busy managed launch is never
overridden or signalled. The parent uses the existing common-Git/admin-keyed
reservation file and keeps its descriptor through preflight, native hook,
foreground result observation and branch-outcome inspection. New attempt state
is retained atomically in the existing private common-Git evidence owner.

The removal mode requires the installed trusted checker's strict version-2
decision: exact integer schema, boolean eligibility, empty classified reasons,
same reservation UUID and exact state digest. Legacy/manual version-1 eligibility
cannot authorize this mode. Native Worktrunk alone may perform a qualified removal
with `--foreground --no-delete-branch`; this source never deletes a branch or
invokes raw worktree deletion. Membership/path and unchanged retained-branch tip
are observed before success can be reported. Unresolved attempts require bounded
fresh observation first, never blind replay; changed/malformed evidence retains
the original record and blocks. Observation-only reconciliation stops that
invocation, requiring another explicit action before a fresh attempt.

`workspace-remove-check --json` preserves legacy manual inspection for unrelated
cycles, including disabled/upload-only preservation settings and original age
holds. Explicit inherited-FD invocation or a correlated workflow-convergence cycle
selects version 2: `{schema_version:2, eligible:false, reasons:[...],
state_digest:SHA256_OR_NULL, reservation_id:UUID_OR_NULL}`. Descriptor validation
checks the existing namespace, owner, mode, inode, open-description lock and exact
target/branch/head/body. A descriptor, PID, environment value, digest or role label
is not actor authentication, consent or a permission grant.

Source guards check complete cycle correlation, unchanged birth consent, completed
state, backups, required gate/evidence lineage, standalone DVC obligations and
existing artifact/process refusal paths. A separate synthetic source oracle covers
ultimate-default/PR/commit obligations and synchronized-primary predicates; it is
not a fresh runtime producer or accepted CLI evidence input. Unknown ignored plans
or data remain undisposed, never filename-whitelisted. No global age-hold waiver
or historical cycle rewriting is introduced.

**Automatic retirement remains unavailable, not activated.** The actual strict
CLI always retains typed `ownership_unavailable`, `native_handoff_unavailable`,
`git_default_unavailable` and `native_removal_coordination_unavailable` blockers.
No argument, policy flag or synthetic observation removes them. Worktrunk 0.80.0
passed the disposable inherited-descriptor/held-lock probe, but this does not
qualify full coordination or conversation ownership. macOS rejected combining the
existing `flock` with the proposed POSIX lease. Post-confirmation intent rechecks
reject a known replacement removal holder; they are **not an atomic transition
fence**. Existing explicitly confirmed launch overrides remain supported, while
unparseable/removal intent blocks them. No sidecar lock or denied-route workaround
was added. Further source/runtime qualification is required before enabling any
automatic retirement; source delivery alone cannot supply it.

Validation uses only synthetic/disposable worktrees. Synthetic positive checker
fixtures qualify supervisor transport and native branch retention, not retirement
authority. An unavailable native process-visibility smoke is skipped only after
asserting refusal and target retention; other failures remain failures. Runtime
guards are unchanged by that availability-labelled fixture. Existing checkouts,
branches, live sessions, caches and data were not removed or migrated. Owner:
dotfiles maintainer. Recovery retains attempt/evidence state and observes native
membership before retry; activation, primary synchronization, current-conversation
handoff and separate branch disposition still need their own qualified authority.

## Affected-CI source inspection

`check pr-review --recommendations PRIVATE_FILE --ci-evidence PRIVATE_FILE`
adds non-authorizing inspection of the frozen schema-1 mapping and Check evidence
records. Generated birth-bound policy selects the exact committed mapping path.
Mapping and workflow definitions come from each recommendation's trusted base;
worktree edits cannot replace them. Branch mapping/definition changes block for
explicit review instead of self-exemption. Regular-file, byte-size, JSON/schema,
unique producer, graph/reference and path bounds apply. Git replace refs are
disabled; synthetic tested merges must have the native ordered `[base, head]`
parents. Private evidence is single-link mode 0600, at most 16 MiB/16,384 records;
committed inputs are at most 1 MiB each and 8 MiB aggregate per invocation.

Segment globs match both sides of renames/deletions; reverse dependency closure
terminates on cycles and unknown ownership selects broad authority. The reader
conservatively requires **all declared checks** because the frozen map does not
type configuration/toolchain impacts. No unrelated-pending exemption is enabled.
Missing checks and every non-success stay visible; duplicate/stale/forged/unbound
evidence rejects. Native producer authentication, run/job permission qualification,
fresh remote/base protection, live watch execution, durable repair accounting and
failure-waiver admission remain unavailable. All-green caller-supplied evidence
still exits blocked, without changing cycle gates or authorizing merge/repair.
The source fixtures qualify these refusal/inspection mechanisms, not activation.
No consumer mapping or CI implementation is added or refactored here.

## PR review source interface

`dbsctr-pr-review` owns generic intent-driven PR review, distinct from private
session review and specialized autonomous-improvement integration. The primary
inspects existing functionality, callers and shared ownership, then presents one
ordered exact-identity checkpoint. Mechanical repairs preserve settled intent;
material ambiguity returns to Discovery. Source consumers remain owned by their
repositories; no consumer-specific identities or CI implementation belong here.

`dbsctrctl check pr-review --recommendations PRIVATE_FILE` is a non-mutating
preflight over an array of the existing schema-1 Recommendation records. The
owned single-link mode-0600 file is bounded to 512 KiB and 1–32 unique ordered
PRs. Unknown fields/versions, duplicate keys, invalid refs, incompatible object
formats and changed batch identities reject. Batch SHA-256 covers canonical
UTF-8 JSON of the ordered records excluding `batch_digest` and `approval`.
This reader supports the policy-digest approval form only; manual chat checkpoints
remain primary-owned rather than an invented machine-authentication interface.

Generated private workflow policy is the sole selected policy source; exact
common-directory selection, validated-byte identity, disabled/ordinary defaults,
operator-only admin and target restrictions apply. New workflow-convergence
cycles capture a non-authorizing birth snapshot. Missing/unqualified activation
does not block source registration and yields no enabled snapshot; later policy
availability cannot silently upgrade that cycle. Record schemas and historical
authority stay unchanged. Policy/role/hash assertions are never native permission.

Optional `--prior-recommendations PRIVATE_PRIOR_FILE --merge-commit OID` validates
only a planned base rebind after the native ordered merge prefix, preserving
membership, heads and authority. `--merge-commit` alone checks exact ordered
parents and current cycle Gate Commit ancestry. Neither local objects nor a
passed structural check prove a fresh remote merge or close the native base race.
Old check evidence/waivers are not copied or accepted by this interface.

Every successful structural preflight still exits **blocked** until CI producer,
fresh remote default, permissions and native base-guard authority are qualified.
`--repair-check CHECK_ID` also blocks because durable CI fingerprint accounting
is unqualified; changed heads/restarts never reset permission to repair. Completed
records report `completed_unmerged` with no retirement authority, without rewriting
historical state. This source implements no PR mutator, automatic ready transition,
legacy policy import, dual-policy detector, watch daemon, failure waiver, cleanup
or host activation. Those unavailable paths must never be advertised as active.

Owner: dotfiles maintainer. Source authority: the frozen integration/CI contract;
private recommendations/policy feed the read-only check, while existing Cycle
Records retain lifecycle evidence. Requalify consumers after schema/native API
changes. Rollback retains records/work and restores prior source; disabling policy
cannot unmerge an already integrated PR. Native producer/base-guard qualification
and activation remain separate, with original failures preserved.

## Declared DVC preservation — source interface

`WORKFLOW-DVC-PRESERVATION` adds an explicit, opt-in path to the existing
`record-dvc-push` interface. Legacy `--head/--evidence` still records the operator's
upload assertion; that text is **not** verified preservation evidence.

A committed declaration has the exact shape
`{"schema_version":1,"targets":["result.txt.dvc"]}` (1–64 unique exact targets).
Initial support accepts only canonical single-output `.dvc` metadata with plain
relative paths, `hash: md5`, checksum and size; quoted/extended YAML, pipelines,
unknown fields or formats refuse rather than guess. Metadata bytes must match the
bound commit. File closure is one exact MD5 object; directory closure is unknown
and always retains work with `remote_directory_closure_unverified`.

```sh
# Read-only remote observation and private evidence recording, no upload:
dbsctrctl record-dvc-push --head COMMIT --evidence declared-scope \
  --declaration outputs.json --remote backup
# Add --upload only under unchanged, birth-bound standing upload consent.
```

Consent comes only from the activated generated workflow policy, snapshotted when
a new cycle starts. Old cycles and cycles born without consent cannot gain it
implicitly. Declaration bytes, targets, named remote and destination fingerprint
must match an exact approved upload entry. Source declarations never grant consent.
The private manifest binds common Git identity, HEAD, metadata/object scope,
runtime, policy, destination, observed upload outcome and fresh verification.
Attempts and uncertain outcomes remain in common-Git preservation evidence;
successful upload is not upgraded into a durability or payload-integrity claim.
An attempt is strictly fsynced before upload as `started`; the observed outcome is
persisted immediately before verification. Failed durability confirmation prevents
upload, and an interrupted transfer never remains labelled `not_run`. Policy bytes
are captured before validation and must remain identical afterward; filesystem
failures expose stable reason codes rather than private endpoint paths.

`worktree-dvc-setup --cache PATH` remains explicit and code-only. Activated policy
requires the full common-directory SHA-256 cache namespace. Cache aliases,
cross-filesystem selections, shared/writable mutable state, dirty or uniquely
uncached outputs and populated old-cache redirection refuse. A tiny disposable
native reflink probe has no copy/hardlink/symlink fallback; effective cache/type
are rechecked after configuration. `--check` verifies existing configuration
without writes or hydration. No cache or output migration is implicit.

The first qualified file-presence case is DVC **3.67.1**, dvc-data **3.18.3**, with
an owned local-directory remote. The older 3.18.2 source analysis is not presented
as installed runtime qualification. Other runtimes/backends refuse automation.
The destination digest is SHA-256 of canonical compact sorted-key JSON containing
`backend:"local"`, remote name, canonical path, device and inode; credentials are
excluded. Replacement or changed identity requires renewed consent. Native
`dvc status --cloud --json -r REMOTE TARGETS` supplies file-presence evidence only;
no guessed remote object paths or private DVC APIs implement verification.

Every new removal check revalidates applicable evidence and queries native file
presence again. Materialized directories or files without current bound remote
evidence retain work. This is the data predicate only: age, delivery, artifact,
process, handoff and native-removal orchestration remain governed separately.
No host activation, production upload, full pull, shared-cache GC or deletion is
performed by source delivery. Disposable fixtures use synthetic local remotes.

**WORKFLOW-SAFETY-INVENTORY source:** `dbsctrctl worktree-list` now takes the
bounded metadata path by default (`--metadata-only` is explicit equivalent).
Repeat `--repository ABSOLUTE_PRIMARY_PATH` to select scope; `--all` supplements
native membership from configured/retained roots, and `--cursor OPAQUE_TOKEN`
resumes a scoped page. Full reports live privately under the observing Git common
directory's `dbsctr/inventory/<report_id>.json`; stdout contains only opaque IDs,
counts and bounded state/reason codes. Unknown/unavailable evidence retains work;
metadata never asserts cleanup eligibility or verified removal. No size/DVC/data
scan or preservation check runs on this path. Installed deployment and all
cleanup/upload/merge activation remain unchanged; this is not completion of the
remaining workflow-convergence slices.

**Workflow-convergence Discovery:** finalized contracts cover
[bounded inventory and preservation](features/workflow-preservation-retirement.md),
[PR integration and affected CI](features/workflow-integration-ci.md), and
[rollback/regression feedback](features/workflow-regression-feedback.md).
The [Initiative](../../initiatives/dbsctr-workflow-convergence/README.md) owns
scope, source-only implementation order and activation conditions. These are
specifications, not implemented automation or completion evidence for old cycles.

**WORKTRUNK-NATIVE-WORKSPACES source implementation:** The shared CLI now implements
the [approved native-workspace contract](features/worktrunk-native-workspaces.md):
explicit-checkout registration, terminal or chat-approved Initiative confirmation, in-place
adoption, retained evidence and Worktrunk removal eligibility. Custom allocation,
transparent continuation and typed task controls are retired. The earlier protocol
sections below remain historical reference under that contract's supersession
boundary. Native identity-dependent automation is unavailable where its replacement
has not been qualified. This source implementation does not qualify live cutover.

**Status:** V3.40 ticket-blind lifecycle in progress; source-local cycle performance implemented
**Discovery readiness:** Complete
**Created:** 2026-07-11

## Overview

[Early delivery checks](features/early-delivery-checks.md) require the existing
publication authority before Discovery handoff, include downstream instruction
tests, and distinguish bounded editorial remediation from material readiness
changes. Full hosted pytest lanes use four bounded partitions with exact
collection/execution reconciliation and an always-run, fail-closed native required
check. Hosted lanes run on Linux runners with one qualified Worktrunk tool
version per lane; test outcomes, worker bounds and native merge protections
remain. Exact approval and provenance requirements remain unchanged.

[Execution evidence reuse](features/execution-evidence-reuse.md) defines the
local workflow: `dbsctrctl validate` can capture receipts on settled edits in
an enrolled active cycle without changing gates. At a checkpoint, use the
read-only `dbsctrctl evidence-plan --gate GATE`, then
`dbsctrctl reference-evidence GATE --of ID` for an admissible passing
execution that covers the gate's obligation (with `--path` for a receipt).
Use `dbsctrctl record-evidence` for remaining required work, including stale
work that must be rerun. A plan is not a gate decision; each gate retains its
own evidence and predecessor rules. If reuse is unavailable, use the existing
direct authority when permitted or report the capability gap.

Reuse does not change required advanced-base union validation, final-source
validation, or native hosted CI and merge protections. A private evidence export
is not forge proof; publication requires separate operator approval. This
contract does not establish installed qualification, live adoption, or savings.

Checkout-independent continuation and explicit unfinished-cycle release have
[approved corrective Discovery](../../initiatives/dbsctr-delivery-lifecycle/CHECKOUT-INDEPENDENT-CONTINUATION.md).
Its exact identity/protocol contract and approved repair-first ordering settle
core specification readiness; fresh launch feasibility and approval remain required.

DBSCTR V3 is a language-neutral software-engineering lifecycle with one shared
kernel and conforming runtime harness adapters.
It retains Domain, Behavior, Spec, Contract, Test-driven implementation, and
Refactor as its development kernel, then carries evidence through review,
release, deployment, operations, maintenance, and retirement when those gates
apply.

The public OpenCode entry points are `/discovery`, `/dbsctr`, and `/qa`.
OpenCode is the delivered first harness. The bounded
[Codex desktop continuation adapter](features/codex-continuation.md) supports
development toward one selected cycle in an existing desktop task; native writer
qualification and deployment remain required before use. This does not establish
general Codex CLI or multi-host parity. The selected desktop adapter has an
explicit operator-accepted collaboration-mode limitation: Plan prohibition is
instruction/operator-enforced, not independently inferred from permission mode.
The shared lifecycle remains harness-agnostic. Codex peers must implement
[`features/harness-adapters.md`](features/harness-adapters.md) before claiming
lifecycle parity. Harnesses use the same artifacts and contracts.
The approved staged evolution through V3.10 is recorded in [`ROADMAP.md`](ROADMAP.md).

### OpenCode Vertex activation compatibility

The lifecycle helper owns validation of exact primary activation read from the
OpenCode message database. The OpenCode control plane owns provider routing;
its committed Claude route is `google-vertex-anthropic`, migrated from Bedrock
in `e2c7b19`. Begin and attach must admit that route and preserve qualified model
IDs such as `claude-opus-5@default` without normalization. The precise contract
and regression scope are in [harness adapters](features/harness-adapters.md#vertex-activation-compatibility).

This repair changes identity validation only. It does not select a provider,
invoke a model, change permissions or worktree roots, migrate stored records,
or infer runtime identity. History, federation, inference-cost and benchmark
model-ID grammars are separate follow-up work; lifecycle acceptance does not
claim those analytical consumers are qualified for Vertex identifiers.

### V3.40 Authority Boundary

Discovery and DBSCTR use specifications, Initiative manifests when applicable,
private Cycle Records, configured validation, and changelogs. They never create,
read, update, validate, or require PM Kernel tickets. PM Kernel is a separate
reporting workflow activated only by direct `pmctl`, `/pm-kernel`, or
`/jira-ticket` invocation; its files cannot affect lifecycle readiness, gates,
receipts, audits, DKS, or autonomous R&D.

Opted-in [engineering ticket upkeep](features/engineering-ticket-upkeep.md)
projects Discovery-approved work into a native tracker without granting tracker
state authority over readiness, gates, receipts, or delivery. Its
[reconciliation contract](features/ticket-reconciliation.md) groups slices by
reportable outcome, supports standalone cycles, and preserves closed Stories
across sprints. The first delivery is an offline proposal, not a live sync.

Applicability plans are checkout-local inputs under Git-ignored
`.dbsctr/plans/`. Managed cycle state remains under the Git common directory at
`.git/dbsctr/` so worktrees share one safe lifecycle registry.

## Problem

DBSCTR2 provides a strong design-to-refactor workflow, but it does not model the
entire software lifecycle. It also treats configured QA tools as the available
evidence without distinguishing missing required capabilities, and its copied
domain modules mix general engineering outcomes with project-specific tools,
providers, budgets, and thresholds.

V1 is obsolete. V2 remains useful as source history but must not remain deployed
or exposed through public commands after V3 is available.

## Goals

- Make V3 the default lifecycle behind unversioned OpenCode skills and commands.
- Preserve one unversioned lifecycle across conforming OpenCode and Codex
  harnesses.
- Keep the core language-neutral and load language, framework, domain, and risk
  modules only when applicable.
- Add first-class Python and Security modules.
- Normalize Data, Cloud, ML/AI, and Analytics modules around outcomes and risk
  triggers rather than provider-specific mandates.
- Persist stable bounded-context defaults and per-cycle overrides in an
  Engineering Profile.
- Require every lifecycle gate to be passed, ruled out, deferred, or accepted as
  risk with explicit evidence.
- Let QA compare required capabilities with configured authorities without
  installing tools.
- Create coherent commits at sensible lifecycle gates and push once after the
  completed cycle passes all required evidence.
- Preserve source history for V2 without deploying it.

## Non-Goals

- Do not build an OpenCode plugin or independent workflow engine.
- Do not weaken OpenCode integration or lifecycle semantics for another harness.
- Do not prescribe one language, framework, CI provider, package manager,
  deployment platform, or observability backend.
- Do not require release, deployment, or operational gates when the Engineering
  Profile rules them out.
- Do not automatically install tools, publish artifacts, deploy systems, or
  perform other external writes.
- Do not select a new public brand during this implementation.

## Bounded Context

`dbsctr_v3_lifecycle` owns lifecycle discovery, development phases, gate
applicability, evidence continuity, module selection, QA capability coverage,
harness-adapter conformance, and V1/V2 migration.

Adjacent contexts:

- `quality_assurance`: executes configured authorities and reports capability
  gaps.
- `opencode_control_plane`: owns agents, permissions, providers, and command
  loading.
- `graph_aware_skill_routing`: supplies repository-routing hints.
- Project toolchains: own actual commands, baselines, suppressions, and policies.
- Release and deployment platforms: remain external systems requiring explicit
  authorization.

## Ubiquitous Language

| Term | Definition |
|---|---|
| DBSCTR V3 | The complete OpenCode-first lifecycle and its extension modules. |
| Development Kernel | Domain, Behavior, Spec, Contract, Test-driven implementation, and Refactor. |
| Engineering Profile | Stable bounded-context defaults plus current-cycle overrides that determine applicable modules, risks, and gates. |
| Lifecycle Cycle | One bounded change carried from discovery through every applicable completion gate. |
| Lifecycle Gate | A decision point with separate applicability, result, evidence, and optional exception. |
| Gate Ledger | Evidence table recording applicability, authority, result, owner, and expiry where relevant. |
| Capability Requirement | An outcome that needs evidence, independent of the tool used to prove it. |
| Capability Authority | The project-selected command or service whose result gates one concern. |
| Module | Progressive guidance loaded for an applicable language, framework, domain, or risk. |
| Normative Label | `REQUIRED`, `CONDITIONAL`, `PROJECT POLICY`, or `EXAMPLE`. |
| Risk Level | `routine`, `elevated`, or `critical`. |
| Delivery Intent | Local change, merge, release, or deployment. |
| Accepted Risk | A failed or unavailable requirement accepted with rationale, owner, and expiry. |
| OpenCode Adapter | Skills, commands, todos, agents, and permissions implementing the lifecycle in OpenCode. |
| Harness | Runtime that hosts DBSCTR interactions and supplies native identity, approval, history, health, and execution evidence. |
| Harness Adapter | Thin runtime translation into DBSCTR contracts without another lifecycle state machine. |
| Capability Availability | Explicit `available`, `unavailable`, `partial`, or `not_requested` status for one adapter capability. |
| V2 Archive | Source-only historical V2 skills that are excluded from deployment. |
| Gate Commit | Atomic commit containing one coherent gate increment; tiny adjacent gates may combine. |
| Protected Base Branch | Configured integration branch, default `main`, that cycle automation never updates directly. |
| Final Push | One push of completed cycle commits to the feature branch plus a verified draft pull request into the Protected Base Branch. |
| Push Readiness | Verified branch, upstream, clean worktree, passing evidence, and no unrelated pre-cycle commits included. |
| Cycle Record | Local operational state for one cycle, retained in the Git common directory and not treated as durable repository evidence. |
| Worktree Identity | Stable hash of repository history identity and branch, used to isolate a cycle's active pointer without encoding a machine path. |
| Delivery Target Lock | Nonblocking local lock serializing readiness checks and delivery to one upstream target. |
| Artifact Review | A recorded decision that README and CHANGELOG are accurate, including an explicit no-change reason where applicable. Legacy Cycle Records retain the serialized `BACKLOG` review key without reading a backlog or ticket file. |
| Gate Applicability | Whether a gate is `required` or `not_applicable`, with rationale. |
| Gate Result | `pending`, `passed`, `failed`, `unavailable`, or `not_run`; separate from applicability. |
| Gate Exception | A user-approved `deferred` or `accepted_risk` disposition with owner and review condition. |
| Method Revision | The lifecycle contract revision loaded by the active process. |
| Applicability Plan | Explicit JSON input declaring the Engineering Profile and applicability of every gate for a new cycle. |
| Cycle Record Schema | Integer version for the serialized Cycle Record shape, independent of Method Revision. |
| Fixed-Commit Inspection | Read-only access to repository objects after resolving one immutable commit identity. |
| Evidence Envelope | Sanitized metadata plus an optional hash-addressed local sidecar proving a gate result. |
| Product Intent | Conditional product-facing context held in `PRODUCT.md` and referenced by an Engineering Profile. |
| Review Run | One bounded analysis of unreviewed DBSCTR and adjacent OpenCode sessions. |
| Review Candidate | A session or correlated cycle eligible for a Review Run. |
| Incident Signal | One persisted failed OpenCode tool call in the DBSCTR review family that has not been promoted or dismissed. |
| Incident | One operator-defined operational case whose OpenCode fork preserves the investigation boundary. |
| Incident Evidence | Source-local bounded text and diagnostics retained only after deterministic credential redaction. |
| Incident Fork | A child OpenCode session registered as exactly one Incident and conventionally titled `INCIDENT: <summary>`. |
| Sanitized Review Report | Private structured findings that exclude raw transcripts, secrets, unsafe URLs, and machine paths. |
| Review Marker | Atomic local evidence that a Sanitized Review Report was persisted successfully. |
| Original Checkout Sync | Best-effort post-push synchronization result for the checkout that began an isolated cycle. |
| DVC-Relevant Change | A cycle commit changing DVC metadata or output identity. |
| Phase Span | Private metadata describing one lifecycle phase or operation's timing, dependencies, ownership, and result without retaining its payload. |
| Autonomous Interval | Complete helper-timestamped work or internal-wait time included in autonomous runtime. |
| Excluded Pause | Complete helper-timestamped `operator_wait` or `external_wait` time excluded from autonomous runtime. |
| Execution DAG | A primary-derived dependency graph whose independently owned ready nodes may execute concurrently after deterministic validation. Discovery's [delegation handoff](../../initiatives/native-slice-builders/BUILDER-HANDOFF.md) recommends owners and runnable groups; actual dispatch uses current native permissions and the existing admission policy. |
| Backlog Integrity Finding | A report-only fixed-commit finding that a lifecycle backlog violates the canonical Active or Completed table contract. |
| Operational Follow-up | Dated, owned work that remains Active until external time or evidence makes truthful completion possible. |
| Worktree Inventory | Read-only local report of DBSCTR-owned cycle worktrees, allocated bytes, lifecycle state, and cleanup blockers. |
| Cleanup Candidate | Completed DBSCTR-owned worktree that passes local retention, cleanliness, branch, and HEAD checks; cleanup still revalidates delivery containment. |
| Review Source | One authoritative local OpenCode database identified by a stable non-secret source ID and independent immutable scan envelope. |
| Federated Review Manifest | Ordered identity over every requested Review Source envelope and explicit availability result. |
| Implementation Handoff | Sanitized host-approved context that starts a separate target-runtime Lifecycle Cycle without sharing mutable cycle authority. |
| Normative Specification | A bounded-context README, Product Intent, feature/decision specification, or specification template that defines durable behavior or constraints; backlogs, changelogs, roadmaps, and machine plans are excluded. |
| Visual Concern | A boundary, interaction, state, data/trust flow, schema, dependency/deployment, or quantitative relationship that may need a diagram or chart. |
| Visual Evidence Plan | The specification section that records each Visual Concern as a required named visual or reasoned `not_applicable` decision. |
| Text Equivalent | Adjacent prose or tabular data that preserves every decision-relevant fact without relying on rendering, color, or spatial position. |
| Graphify Selection | Optional applicability-plan declaration binding one committed executable adapter and extractor version to a cycle. |
| Graphify Check | Disposable feature-cycle extraction whose private receipt binds the cycle HEAD, profile, adapter, manifest, outputs, and cache counters. |
| Graph Promotion | Integration-batch finalization that alone updates canonical `graphify-out/` and records a graph-only commit. |

## Domain Model

### Entities

- **Bounded Context:** owns stable Engineering Profile defaults and lifecycle
  artifacts.
- **Lifecycle Cycle:** owns current change scope, overrides, selected modules,
  and Gate Ledger.
- **Lifecycle Gate:** owns applicability, required evidence, status, and owner.
- **Capability Requirement:** owns one engineering outcome and selected
  authority.
- **Module:** owns progressive domain guidance and optional references.
- **QA Run:** executes authorities for an affected scope and Engineering Profile.
- **Evidence Envelope:** retains bounded, sanitized gate evidence without secret
  or environment-value capture.
- **Product Intent:** owns users, outcomes, journeys, constraints, accessibility,
  trust boundaries, compatibility, and retirement for product-facing contexts.

### Value Objects

- Risk Level
- Gate Status
- Delivery Intent
- Validation Evidence
- Accepted Risk Record
- Module Applicability
- Normative Label

### Domain Events

- `EngineeringProfileEstablished`
- `CycleOverridesRecorded`
- `ModuleSelected`
- `GateRequired`
- `GateRuledOut`
- `CapabilityGapFound`
- `GatePassed`
- `RiskAccepted`
- `ReleaseApproved`
- `DeploymentVerified`
- `LifecycleCompleted`
- `CycleStarted`
- `ArtifactReviewed`
- `GateEvaluated`
- `GateExceptionApproved`
- `RiskRaised`
- `GateApplicabilityTightened`
- `CommitResolved`
- `EvidenceRecorded`
- `EvidenceWithheld`
- `ProductIntentSelected`

### Sources And Sinks

Sources include user intent, project instructions, existing specifications,
ADRs, manifests, lockfiles, CI, task runners, code, tests, Graphify output, and
configured quality authorities.

Sinks include updated specifications, backlogs, changelogs, code, tests,
packages, release evidence, deployment plans, operational evidence, maintenance
records, and retirement decisions. External writes remain approval-gated.

### Federated Runtime Evidence

**Scenario: Preserve source-local database authority**
- Given host R&D requests host and configured federated workspace history
- When each available runtime scans its local OpenCode database
- Then each source emits an independent bounded sanitized envelope
- And no database file, transcript, path, secret, or mutable review ledger crosses
  the runtime boundary

**Scenario: Make incomplete federation explicit**
- Given a configured source cannot start, times out, changes identity, or emits
  malformed output
- When the host constructs the Federated Review Manifest
- Then that source is recorded unavailable with bounded diagnostics
- And the worker cannot claim that every configured lens covered full history

**Scenario: Hand off approved implementation**
- Given host Discovery is complete and the operator explicitly says proceed
- When the host creates an Implementation Handoff for its configured Build workspace
- Then the handoff contains sanitized intent, constraints, affected artifacts,
  validation, risk, and host claim identity
- And the host receives bounded Herdr launch acceptance rather than synchronous
  proof of cycle or draft-PR creation
- And the launched workspace agent is instructed to start a separate Lifecycle
  Cycle whose Cycle Record, worktree, gates, branch, and draft PR are
  authoritative only in that VM
- And answering Discovery without explicit proceed never creates the handoff

The Review Source envelope is schema version `1` and binds `source_id`, helper
method revision, exporter protocol revision, availability, snapshot, row
ceilings, database digest, exclusion digest, cursor, limit, continuation, and
sanitized candidates. The Federated Review Manifest hashes the ordered complete
source envelopes and requested filters. A continuation with a changed source
set or source identity fails rather than restarting that source silently.

The Implementation Handoff is schema version `1`, requires `proceed=true`, one
host worker/claim identity, target `personal`, bounded sanitized context,
declared repository-relative paths, risk, validation, and draft-PR delivery. The
typed boundary proves only accepted Herdr launch identity. The target agent is
responsible for creating a fresh cycle ID and recording the host claim only as
correlation; neither runtime may mutate the other's Cycle Record or private
ledger.

## Behavior Scenarios

### Feature: Visual Specification Evidence

**Scenario: Decide every visual concern explicitly**
- Given Discovery creates or materially updates a Normative Specification
- When architecture, behavior, and contracts become ready
- Then its Visual Evidence Plan classifies boundary, interaction, state,
  data/trust flow, schema, dependency/deployment, and quantitative concerns
- And each concern names a required visual type or a reasoned `not_applicable`
  decision

**Scenario: Keep an informative visual accessible and reviewable**
- Given a Visual Concern requires a Mermaid diagram
- When the Normative Specification is reviewed
- Then the diagram states one review question, scope, canonical source, owner,
  and change trigger
- And it includes `accTitle`, `accDescr`, meaningful directional labels, and an
  adjacent Text Equivalent without color-only meaning

**Scenario: Make quantitative evidence reproducible**
- Given a decision depends on a quantitative chart
- When the chart is added or updated
- Then an adjacent table provides the values, units, period, source, denominator,
  and uncertainty or assumptions
- And a single value or unsupported forecast remains prose or a table instead
  of becoming a decorative chart

**Scenario: Prevent stale visual evidence**
- Given a change alters a represented interface, state, relationship, trust
  boundary, deployment topology, or metric
- When the same change is reviewed
- Then its visual source and Text Equivalent change in the same pull request
- And non-trivial Mermaid is checked in the rendered GitHub pull request

### Feature: OpenCode Entry Points

**Scenario: Activate lifecycle work explicitly**
- Given native global instructions follow the
  [shared activation contract](../dotfiles_ai_distribution/features/global-agent-instructions.md)
- When a request could benefit from lifecycle orchestration
- Then the agent suggests DBSCTR and waits for the operator's decision
- And an explicit `/dbsctr` request activates the unversioned skill for the conversation
- And activated DBSCTR selects its applicable dependencies and specialists

**Scenario: Invoke public commands**
- Given the managed commands are deployed
- When the user invokes `/discovery`, `/dbsctr`, or `/qa`
- Then the command loads the matching unversioned skill
- And no public V1, V2, or V3-numbered lifecycle command is exposed

### Feature: Engineering Profile

**Scenario: Reuse bounded-context defaults**
- Given a bounded context has an Engineering Profile
- When a Lifecycle Cycle begins
- Then stable deliverable, runtime, ownership, compatibility, and data defaults
  are reused
- And only current-cycle risk, delivery, scope, or gate overrides are added

**Scenario: Scale obligations by risk**
- Given a change is classified as routine, elevated, or critical
- When applicable gates and modules are selected
- Then evidence requirements increase only for relevant impact and trust
  boundaries
- And routine work is not burdened with unrelated release or operational gates

### Feature: Development And Completion

**Scenario: Execute the development kernel**
- Given intent and the Engineering Profile are adequate
- When implementation begins
- Then Domain, Behavior, Spec, Contract, Test-driven implementation, and Refactor
  execute in order
- And each phase consumes the prior phase's artifacts

**Scenario: Evaluate the complete lifecycle**
- Given the Development Kernel is complete
- When DBSCTR evaluates review, release, deployment, operations, maintenance, and
  retirement
- Then every gate receives evidence and a Gate Status
- And no gate is skipped silently

**Scenario: Prevent unauthorized delivery**
- Given release, deployment, or another external write is required
- When the user has not explicitly authorized that action
- Then DBSCTR prepares and validates the plan without performing the write
- And reports the approval needed to continue

### Feature: Capability-Aware QA

**Scenario: Run configured authorities**
- Given a Lifecycle Cycle supplies affected scope and an Engineering Profile
- When QA runs in scoped mode
- Then it executes the project-selected authority for each applicable configured
  concern
- And it does not install an unconfigured tool

**Scenario: Expose missing required capability**
- Given an applicable Capability Requirement has no available authority or
  equivalent evidence
- When QA evaluates the Gate Ledger
- Then it records a capability gap rather than a pass
- And completion requires remediation, deferral, or an Accepted Risk

### Feature: Progressive Modules

**Scenario: Load Python guidance only for Python work**
- Given source, manifests, or the Engineering Profile identify Python
- When DBSCTR selects modules
- Then it loads the Python module
- And a non-Python cycle does not inherit Python-specific requirements

**Scenario: Add a future language or framework module**
- Given a new module follows the common applicability and normative contract
- When its trigger matches a Lifecycle Cycle
- Then DBSCTR can load it without changing the Development Kernel

**Scenario: Keep examples non-normative**
- Given a module references a tool, provider, threshold, or budget
- When no Project Policy makes that choice authoritative
- Then the guidance is labeled EXAMPLE
- And it cannot fail a lifecycle gate merely because another implementation was
  selected

### Feature: Version Migration

**Scenario: Replace V1 with V3**
- Given unversioned V1 source currently deploys as `discovery` and `dbsctr`
- When V3 is deployed
- Then those unversioned paths contain V3
- And no V1 workflow remains active

**Scenario: Preserve V2 as source history only**
- Given V2 source remains useful for reference
- When migration completes
- Then V2 is stored beneath the documentation archive
- And V2 skills and commands are absent from deployed OpenCode paths

### Feature: OpenCode-Native State

**Scenario: Hand planning to implementation**
- Given Plan is read-only
- When discovery or architecture reaches implementation readiness
- Then Plan returns a Build Handoff containing scope, constraints, artifacts,
  validation, risks, unresolved decisions, and recommended Build agent
- And Build verifies source freshness before writing

**Scenario: Commit sensible gate increments**
- Given a lifecycle phase or completion gate finishes
- And its evidence passes
- When its changes form a coherent reviewable increment
- Then the primary stages only intended files and creates a Gate Commit
- And tiny adjacent gates may share one commit instead of creating noise

**Scenario: Push the completed cycle**
- Given every required gate passes and all Gate Commits exist
- And the current branch and upstream were recorded at cycle start
- When the worktree is clean and the push contains no unrelated pre-cycle commits
- Then the primary pushes only the feature branch without another confirmation
- And verifies a draft pull request targets the Protected Base Branch

**Scenario: Reject direct protected-branch delivery**
- Given the recorded delivery branch is configured `main`
- When a non-PR Final Push or cycle setup requests direct delivery
- Then DBSCTR fails before push and leaves the remote protected branch unchanged

**Scenario: Retain a teammate feature-branch baseline**
- Given a dedicated clean worktree is already on a feature branch with commits
  ahead of configured `main`
- When the teammate starts a draft-PR cycle in that worktree
- Then DBSCTR records its current HEAD as baseline and accepts later Gate Commits
- And Final Push publishes the same feature branch into a draft PR against `main`

**Scenario: Stop an unsafe automatic push**
- Given Final Push would include unrelated pre-cycle commits, lacks an upstream,
  requires force, or follows a failed DVC push
- When DBSCTR evaluates Push Readiness
- Then it stops before Git push
- And reports the exact approval or remediation required

**Scenario: Keep active state out of stable specifications**
- Given a Lifecycle Cycle begins
- When DBSCTR records its Git baseline, current gate, and evidence
- Then it stores that operational state beneath `.git/dbsctr/`
- And durable specifications contain only stable context and completed evidence

**Scenario: Review lifecycle authority without PM duplication**
- Given a Lifecycle Cycle is active
- When its Artifact Review runs
- Then README and CHANGELOG are each marked reviewed
- And the private Cycle Record retains live execution state without a PM copy
- And README changes only when durable domain, behavior, interface, contract,
  profile, or validation truth changed

**Scenario: Evaluate a required gate**
- Given a Lifecycle Gate has `required` applicability
- When its selected evidence passes
- Then its Gate Result becomes `passed`
- And applicability remains separate from the result

**Scenario: Handle a gate exception**
- Given a required Lifecycle Gate cannot pass
- When DBSCTR proposes deferral or Accepted Risk
- Then completion remains blocked until the user approves the Gate Exception
- And the exception records rationale, owner, and expiry or review condition

**Scenario: Scale evidence without skipping the kernel**
- Given a Lifecycle Cycle is routine, elevated, or critical
- When DBSCTR plans its artifacts and evidence
- Then all Development Kernel concerns are considered in dependency order
- And adjacent concerns may be compressed when existing artifacts and focused
  evidence already cover the change

### Feature: V3.2 Protocol Correctness

**Scenario: Start from an explicit applicability plan**
- Given a committed Engineering Profile and a plan defining every gate
- When a new Lifecycle Cycle starts
- Then the Cycle Record stores Method Revision `3.2`, schema version `1`, and the
  profile Git blob identity
- And mandatory or delivery-required gates cannot be ruled out

**Scenario: Preserve a legacy active cycle**
- Given an active schema-less V3.1 Cycle Record
- When its gates, commits, or Final Push continue
- Then V3.1 transition rules remain available without implicit migration

**Scenario: Enforce dependency order without hiding failure**
- Given an earlier required gate is not disposed
- When a later gate attempts to pass
- Then the transition is rejected
- But a later failure or unavailable authority may be recorded immediately

**Scenario: Tighten cycle rigor**
- Given new evidence raises risk or makes a previously inapplicable gate required
- When the primary records the stricter plan
- Then risk and applicability tighten and dependent passed gates reopen
- And neither risk nor applicability can loosen within the active cycle

### Feature: Approved V3.7–V3.10 Evolution

**Scenario: Inspect one committed repository state**
- Given a caller supplies a Git reference and repository-relative scope
- When fixed-commit inspection begins
- Then the reference resolves once and all reads use that immutable object ID
- And dirty overlay, traversal, repository escape, mutation, and unbounded output
  are excluded or rejected explicitly

**Scenario: Retain evidence without retaining secrets**
- Given a project-selected authority produces gate evidence
- When DBSCTR records an Evidence Envelope
- Then it stores sanitized invocation metadata and hash-addressed local output
- And environment values, stdin, resolved `op://` values, secret-bearing URLs,
  and unclassifiable output are never persisted

**Scenario: Reconcile semantic claims without mutation**
- Given lifecycle claims and evidence exist at one resolved commit
- When a semantic reconciliation audit runs
- Then it classifies each material claim against source and project policy
- And every remediation requires a separately approved context-scoped cycle

**Scenario: Load Product Intent conditionally**
- Given an Engineering Profile identifies product-facing behavior
- When Discovery selects durable product artifacts
- Then the selected authoritative artifact records the applicable Product Intent
- And Discovery creates `PRODUCT.md` only when no existing artifact satisfies it
- And non-product work receives no synthetic Product Intent

**Scenario: Load Web/UI guidance conditionally**
- Given an Engineering Profile identifies browser UI or frontend component work
- When DBSCTR selects modules
- Then the Web/UI module applies with WCAG 2.2 AA by default
- And non-browser product work receives no UI gates

### Feature: V3.11 Observability Review And Delivery Hygiene

**Scenario: Review unreviewed lifecycle sessions**
- Given OpenCode retains DBSCTR, Discovery, QA, parent, child, fork, reviewer, and builder sessions locally
- When `/dbsctr-review` scans from V3.3 isolated-worktree adoption
- Then it prioritizes blocked, abandoned, dormant, and completed candidates in that order
- And it returns bounded scorecards, trends, attribution caveats, ranked findings, and separately approvable proposals

**Scenario: Persist only a completed sanitized review**
- Given a Review Run has exact candidate session and cycle identifiers
- When structured report validation and persistence succeed
- Then a private Review Marker records those identifiers atomically
- But denial, validation failure, or persistence failure leaves every candidate unreviewed

**Scenario: Keep review evidence private and non-authoritative**
- Given raw local transcripts may contain sensitive prompts, paths, commands, or tool output
- When a Review Run analyzes them
- Then no raw transcript payload, secret, email address, unsafe URL, or absolute machine path enters the Sanitized Review Report
- And proposals cannot modify lifecycle artifacts until the user approves a separate DBSCTR cycle

**Scenario: Synchronize the original checkout safely**
- Given Final Push has completed and verified the recorded upstream
- When the original checkout remains clean, on its recorded branch, tracks the same target, and can fast-forward
- Then DBSCTR fast-forwards it and records the outcome
- But a dirty, missing, changed, or diverged checkout remains untouched and receives a bounded remediation result

**Scenario: Require DVC evidence only for relevant changes**
- Given an isolated cycle belongs to a DVC repository
- When `begin` creates its worktree
- Then local-only DVC configuration points to the original repository cache
- And Final Push requires DVC status and separately approved push evidence only when cycle commits change DVC metadata or output identity

**Scenario: Avoid unconditional graph regeneration**
- Given Graphify is a routing hint
- When a lifecycle cycle changes source or artifacts
- Then Graphify is updated only when explicit Project Policy requires it

### Feature: V3.39 Fork-Defined Incident Capture

**Scenario: Gather failed calls without interrupting development**
- Given a persisted OpenCode tool part in the DBSCTR, Discovery, or QA session family has status `error` or `failed`
- When the private Incident inbox scans that family
- Then it returns one bounded redacted Incident Signal without writing review state
- And a later successful call to the same tool lowers that signal's priority without erasing it

**Scenario: Register one fork as one incident**
- Given the operator forks a DBSCTR-family session and invokes `/incident`
- When the operator confirms a kind, `INCIDENT:` title, summary, selected signals, and category diagnostics
- Then one private Incident is created for that fork and selected signals are promoted atomically
- But a root session, foreign message, duplicate fork, unsafe evidence, or malformed signal fails without a write

**Scenario: Route investigation without hijacking feature work**
- Given a registered Incident is open
- When the operator resumes its fork
- Then defects route to root-cause analysis, behavior gaps compare actual and desired behavior, and capability ideas route to Discovery
- And implementation begins only in one separately linked DBSCTR fix cycle

**Scenario: Resolve only verified activated fixes**
- Given an Incident links exactly one fix cycle
- When resolution is requested
- Then the helper requires one unambiguous completed Cycle Record whose required Deploy and Operate gates passed
- And explicit forget removes Incident Evidence while leaving the OpenCode fork untouched

**Scenario: Keep ordinary review and incident state separate**
- Given `/dbsctr-review` runs
- When it reads private observability
- Then it presents registered Incidents before unclaimed Incident Signals and existing session Review Candidates
- And completing an ordinary review page never closes, dismisses, or forgets an Incident

### Feature: V3.37 Graphify Orchestration

**Scenario: Check a selected graph without changing canonical output**
- Given an applicability plan selects a Graphify version
- When the active cycle runs `dbsctrctl graphify-check`
- Then the managed central adapter runs at the exact cycle HEAD in a disposable detached worktree
- And a private receipt binds the profile, central adapter digest, output manifest, file digests, and cache counters
- But `graphify-out/` in the cycle worktree remains unchanged

**Scenario: Keep central Graphify selection monotonic**
- Given a cycle has selected Graphify
- When an updated applicability plan removes or changes its version
- Then the update fails
- And an initially absent selection may be added only with a committed Engineering Profile change

**Scenario: Complete a selected cycle after a managed adapter upgrade**
- Given cycle start bound a managed adapter SHA-256
- And the deployed adapter later changes
- When the cycle checks its exact HEAD or its batch finalizes
- Then DBSCTR executes the private content-addressed snapshot matching the selection
- And the target repository still contains no committed adapter implementation

**Scenario: Keep adapter implementation out of target repositories**
- Given multiple projects select the same Graphify version
- When DBSCTR checks or finalizes their graphs
- Then one managed adapter owns runtime, path, cache, DVC, validation, and publication-safety mechanics
- And each project supplies only its committed source, local DVC configuration, and canonical graph artifacts
- But no target repository needs a Graphify adapter script or adapter tests

**Scenario: Restore a canonical graph without remote DVC access**
- Given a disposable worktree lacks its local DVC object
- And the primary worktree's canonical graph exactly matches the committed DVC size and MD5
- When the managed adapter prepares Graphify
- Then it copies that owner-controlled local graph before extraction
- But a missing or mismatched local graph fails before Graphify without DVC pull or network access

**Scenario: Promote one canonical integration graph**
- Given a batch contains completed sources with one identical Graphify selection
- When the integration owner finalizes the batch
- Then source admission closes before the adapter updates canonical `graphify-out/`
- And the graph report, manifest, receipt, and DVC metadata enter one graph-only commit
- And required DVC push evidence remains a separate approval-bound record before publication

**Scenario: Recover failed canonical finalization**
- Given canonical `graphify-out/` and the Git index are clean
- When Graphify, validation, DVC staging, or contamination checks fail
- Then DBSCTR restores the exact graph tree and index baseline
- And retry does not require a manual cleanup

**Scenario: Audit graph-only freshness**
- Given a canonical graph report names its source commit and has a valid receipt
- When fixed-commit audit examines later commits
- Then graph-only descendants and tree-neutral merges preserve freshness
- But source-changing descendants, invalid receipts, and unresolved commit identities fail freshness

### Feature: V3.18 Exact Runtime Correlation

**Scenario: Prefer the strongest unambiguous identity**
- Given retained Cycle Records share runtime, worktree, or source identities
- When a Review Run correlates a session family
- Then it evaluates exact session, unambiguous family, exact worktree, and unique source evidence in that order
- And it reports the selected correlation quality without multiplying ambiguous path matches

**Scenario: Correlate a complete session family**
- Given a cycle runtime starts a nested parent, child, reviewer, or builder session
- When any descendant enters a Review Run
- Then recursive family identity can correlate it to one unambiguous Cycle Record
- But an ambiguous family falls through to stronger exact-worktree evidence or remains unknown

**Scenario: Exclude the task-owning review family**
- Given OpenCode may execute a typed review tool in a child of the task-owning conversation
- When the adapter supplies the invoking session and message IDs
- Then review excludes its complete connected parent/child family before snapshot identity
- And no transcript, timing, path, or newest-session heuristic determines the owner

**Scenario: Attach a resumed Build runtime**
- Given a validated Build primary resumes an active cycle from any checkout
- When it invokes the authorized typed runtime attachment with that cycle's worktree
- Then the current opaque OpenCode session ID is added idempotently to that Cycle Record
- And subsequent cycle-scoped typed tools use that target for the current session
- But Plan, subagents, worktrees outside the configured DBSCTR registry, completed cycles, and malformed identities cannot attach

### Feature: V3.19 Private SQLite Improvement Ledger

**Scenario: Migrate retained review state atomically**
- Given validated private review markers, tombstones, history evidence, cohorts,
  and reports exist as legacy JSON
- When `dbsctrctl review-migrate` runs under the private review lock
- Then it creates a restrictive verified backup and imports every retained item
  in one SQLite transaction
- And SQLite becomes authoritative only after schema, count, digest, foreign-key,
  and integrity checks pass
- But malformed input or interruption leaves the legacy store authoritative and
  no partially authoritative ledger

**Scenario: Keep read-only review operations read-only**
- Given no authoritative ledger exists yet
- When an operational or historical scan runs
- Then it reads compatible legacy JSON without creating, migrating, or modifying
  private state
- And after migration it returns the same bounded JSON contract from SQLite

**Scenario: Complete one review transactionally**
- Given a review page still matches its immutable scan
- When completion archives evidence, records its sanitized report, and marks its
  sessions and cycles reviewed
- Then all ledger rows commit together or none of them do
- And findings, scorecards, trends, proposals, and caveats become queryable
  sanitized ledger entries without gaining remediation authority

**Scenario: Back up and restore the ledger safely**
- Given an authoritative ledger passes integrity and foreign-key checks
- When a backup or explicitly requested restore runs under the private lock
- Then SQLite's backup API produces or validates a restrictive consistent copy
- And restore replaces the ledger only after validation while retaining a
  rollback copy
- But a corrupt, incompatible, symlinked, or out-of-scope source fails closed

### Feature: V3.24 Critical-Path Profiling And Safe Concurrency

**Scenario: Explain interactive cycle wall time**
- Given an interactive DBSCTR cycle starts, completes, blocks, or is abandoned
- When lifecycle phases and supported operations execute
- Then private Phase Spans expose elapsed work, waits, overlap, and the critical
  path with explicit attribution availability
- And prompts, file contents, command arguments, URLs, credentials, and absolute
  machine paths are never retained

**Scenario: Execute proven-independent work concurrently**
- Given a routine or elevated cycle has ready operations with independent
  dependencies and non-overlapping ownership
- When the primary derives an Execution DAG and deterministic validation accepts it
- Then independent reads and profile-declared read-only QA may execute concurrently
- And dependent work waits for primary reconciliation and renewed validation

**Scenario: Fail safely when concurrency is uncertain**
- Given a cycle is critical or its dependencies, ownership, or graph validity are
  uncertain
- When execution is planned
- Then the affected work remains serial
- And a failed concurrent node records partial evidence and follows existing gate
  failure handling rather than being hidden by an automatic retry

**Scenario: Activate concurrency only after measured benefit**
- Given serial and concurrent modes run against the same repeatable fixture
- When concurrent execution is at least 10 percent faster by median wall time
  without more failed gates or remediation rounds
- Then qualifying routine and elevated operations may activate concurrent mode
- Otherwise the profiler ships while real-cycle phase concurrency remains disabled

### Feature: V3.40 Source-Local Cycle Performance

The [cycle and swarm telemetry contract](features/cycle-swarm-telemetry.md)
specifies explicit primary timing, reconciliation with automatic operations,
quality reasons and opt-in `cycle-performance --json --schema-version 2`.
The [V2 History contract](features/history-v2-projection.md) covers live
pages and prepared Incident and History summaries. These extensions await
implementation and installed qualification. Existing schema-1 consumers
keep their interface. A helper interval alone cannot establish coverage.

**Scenario: Separate autonomous and calendar time**
- Given retained completed Cycle Records and complete helper-timestamped Phase Spans
- When `cycle-performance` reads the source-local records and private phase ledger
- Then it reports separate integer-millisecond mean, nearest-rank p50, and p90 for
  autonomous interval unions and valid calendar elapsed intervals
- And it reports timing coverage plus gate-failure, gate-reopening, and remediation
  totals for the selected cohort

**Scenario: Exclude only explicit pauses**
- Given Phase Spans may classify `operator_wait` or `external_wait`
- When autonomous runtime is reduced
- Then those explicit pauses are excluded and every other operation remains an
  Autonomous Interval
- But unfinished, unavailable, or active-overlapping pause evidence makes the
  autonomous sample partial rather than guessed

**Scenario: Keep performance summaries private and read-only**
- Given current or compatible retained Cycle Records and optional private phase data
- When source-local performance is requested with optional context, risk, delivery,
  or method filters
- Then only bounded aggregate values are returned without cycle IDs, paths, detailed
  spans, captured command arguments beyond explicit report filters, URLs,
  credentials, or raw evidence
- And missing private state remains absent while existing records, review markers,
  cycle state, and optimization activation remain unchanged

### Feature: V3.25 Backlog Integrity (Historical, Superseded By PM Kernel)

**Scenario: Audit canonical lifecycle backlogs**
- Given a fixed Git commit contains one or more lifecycle artifact triplets
- When `dbsctr_audit` inventories their `BACKLOG.md` files
- Then every current context is checked against the canonical Active and Completed table contracts
- And malformed schemas, invalid Active statuses, duplicate IDs, and invalid completion evidence produce deterministic report-only findings

**Scenario: Keep historical completion out of executable work**
- Given an item has completed with dated commit evidence
- When its backlog is normalized
- Then it appears once in Completed and never remains in Active
- And an empty Active table remains valid

**Scenario: Retain time-bound work honestly**
- Given the first real DAI-004 effect cannot be observed before its 30-day window closes
- When current documentation debt is closed
- Then one distribution-owned Operational Follow-up remains Active until eligible evidence exists
- And DBSCTR cross-references rather than duplicates that work

**Scenario: Preserve report-only audit authority**
- Given backlog integrity findings exist
- When the fixed-commit audit reports them
- Then it does not rewrite artifacts, alter gates, or block lifecycle completion automatically
- And remediation still requires an explicit context-scoped DBSCTR cycle

## Provider-Native Harness Evolution

### Bounded And Adjacent Contexts

`dbsctr_v3_lifecycle` owns the provider-neutral lifecycle core, conditional
provider overlays, evidence semantics, and five-cycle qualification policy.
`opencode_control_plane` owns concrete models, agents, commands, permissions,
provider-local task routes, and telemetry adapters. `dotfiles_ai_distribution`
owns weekly scheduling, federated capture transport, private report persistence,
and operational deployment. DAI-011 establishes its federation reliability
baseline at `c24f7e5`; provider-native implementation must preserve it.

### Goals

- Keep one thin provider-neutral lifecycle core for domain contracts, risk,
  applicable gates, durable artifacts, executable evidence, approval boundaries,
  Git lifecycle, and completion conditions.
- Load current GPT-5.6 or Opus 5 guidance only for the selected provider route.
- Remove repeated verification, blanket reviewer delegation, duplicated routing
  prose, and routine diagnostic instrumentation that native models or OpenCode
  already provide.
- Preserve tests, security boundaries, data-loss handling, downstream checks,
  and artifact durability as observable evidence rather than review theatrics.
- Evaluate five comparable completed cycles with exact sanitized runtime identity
  and report recommendations without changing the harness automatically.

### Non-Goals

- No new orchestration framework, Bedrock reviewer, human-review workflow,
  cross-provider fallback, account telemetry, automatic prompt tuning, Worktrunk
  integration, or CLI-framework migration.
- No claim that Opus self-correction is independent review; independent review is
  simply not a universal lifecycle requirement for this coding harness.
- No implementation, deployment, model invocation, or telemetry migration in the
  documentation-only discovery cycle.

### Ubiquitous Language

| Term | Definition |
|---|---|
| Provider-Neutral Core | Lifecycle outcomes and safety contracts that apply regardless of model provider. |
| Provider Overlay | Conditional provider-specific execution guidance excluded from the other provider's context. |
| Native Self-Correction | A model's built-in correction behavior without repeated review or verifier instructions. |
| Integration Evidence | Observable tests, contracts, diff coherence, migration impact, and downstream results. |
| Exact Harness Identity | Allowlisted provider, model, agent, role, core revision, and provider-overlay revision. |
| Comparable Cycle | Completed cycle matching the versioned cohort rubric and carrying explicit availability/confounder metadata. |
| Report-Only Evaluation | Analysis that can recommend but cannot change prompts, models, agents, routing, or lifecycle policy. |

### Domain Model

- **Provider Overlay:** owns current guidance for exactly one provider family.
- **Exact Harness Identity:** identifies the provider, model, primary or child
  agent, role, core revision, and overlay revision used by one session.
- **Evaluation Cohort:** owns exactly five comparable completed cycles and their
  immutable rubric identity.
- **Evaluation Report:** owns evidence, availability, confounders, associations,
  and recommendations without implementation authority.
- **Operational Follow-up:** retains unavailable Opus live evidence until the
  configured account can execute the model.

Values are provider family, model ID, agent ID, role, revision digest, evidence
availability, cohort identity, and confounder classification. Events are
`ProviderRouteSelected`, `ProviderOverlayLoaded`, `HarnessIdentityObserved`,
`OpusVerificationDeferred`, `EvaluationCohortCompleted`, and
`HarnessChangeRecommended`.

Sources are OpenCode configuration/session metadata, Cycle Records, gate and
telemetry evidence, current provider documentation, and completed-cycle history.
Sinks are managed prompts/configuration, private sanitized telemetry, immutable
evaluation reports, active backlog work, and bounded operational follow-ups.

### Behavior Scenarios

**Scenario: Load only applicable provider guidance**
- Given a provider-affine Build primary starts DBSCTR
- When it loads lifecycle instructions
- Then it receives the provider-neutral core and only its selected provider overlay
- And no instruction or fallback introduces the other provider family

**Scenario: Avoid redundant Opus verification**
- Given Opus 5 performs work at any risk level
- When the harness requests implementation and validation
- Then the prompt relies on native self-correction and executable evidence
- And it does not request generic double-checking, re-verification, a verifier subagent, or human review

**Scenario: Preserve bounded OpenAI review**
- Given `build-gpt` receives an explicit review request or critical work
- When independent review is useful
- Then it may invoke `reviewer-openai` with a bounded read-only evidence brief
- And routine OpenAI work does not invoke the reviewer

**Scenario: Distinguish integration from repeated review**
- Given a primary receives delegated Builder output
- When it integrates that output
- Then it checks ownership, contract traceability, executable evidence, and diff coherence
- And that integration duty does not become a generic second self-review pass

**Scenario: Continue safely when Opus is unavailable**
- Given the configured Bedrock route cannot invoke Opus 5
- When provider-neutral and GPT-applicable validation passes
- Then the migration remains planned or delivered without restoring Opus 4.8 or crossing to OpenAI
- And live Opus verification remains an explicit bounded operational follow-up

**Scenario: Evaluate comparable cycles without automatic tuning**
- Given five comparable completed cycles have exact harness identity
- When the adaptive R&D worker evaluates them
- Then it reports outcomes, availability, population differences, and confounders
- And any recommended harness change requires a separately approved DBSCTR cycle

### Architecture And Data Flow

1. A provider-neutral or exact provider entry command selects one primary.
2. OpenCode enforces that primary's model and provider-local task allowlist.
3. DBSCTR loads the shared core and only the matching provider overlay.
4. The primary implements through provider-local tools and subagents, then
   produces integration evidence through project authorities.
5. Existing private telemetry extracts allowlisted exact harness identity and
   lifecycle outcomes without retaining content or account identity.
6. DAI-011's immutable per-source captures provide ordered pages without rescans;
   the adaptive R&D worker groups five comparable completed cycles and emits an
   immutable report-only evaluation at its next eligible weekly run.
7. A recommendation has no effect until the user approves a new DBSCTR cycle.

### Interfaces And Contracts

- `dot_agents/skills/dbsctr/SKILL.md` contains the smallest provider-neutral core;
  provider recommendations live in conditional `references/` documents.
- `/dbsctr` remains provider-neutral. `/dbsctr-gpt` and `/dbsctr-claude` bind the
  exact provider-affine primary and model through the OpenCode control plane.
- Generic Review/Integrate requires integration evidence. It does not require an
  independent reviewer, a human reviewer, or repeated self-review. A selected
  provider overlay or explicit project policy may add a reviewer without changing
  the core meaning of the gate.
- OpenAI review is available only through `reviewer-openai` under `build-gpt` for
  explicit or critical use. Opus 5 receives no reviewer route.
- Provider failure, missing access, or optimized-agent failure never changes
  provider family automatically.
- One retry on the active same-provider flagship remains valid after an optimized
  subagent failure; this is recovery within a billing route, not provider fallback.
- Telemetry records exact allowlisted harness identity, gate outcomes and
  reopenings, remediation rounds, tools/errors, delegation, elapsed time, tokens,
  and cost only where authoritative. Historical identities may be backfilled only
  from authoritative retained fields.
- Nested telemetry schema `2` adds bounded provider/model/agent ID sets,
  `session_relation` (`primary` or `child`), core and overlay revision sets,
  per-field availability, and existing aggregate metrics. It is independent of
  federation manifest schema `2`; helper, VM exporter, and typed-adapter exact-key
  validators change together. Legacy telemetry normalizes missing fields to
  explicit `unavailable` without inference.
- New cycles record a harness activation identity supplied by the loaded runtime,
  containing exact primary provider/model/agent and loaded core/overlay revisions.
  Begin or attach rejects disagreement among attached root sessions. On-disk
  state, timestamps, model-family inference, and deployment-history guesses are
  not activation evidence; unavailable historical identity remains unavailable.
- Telemetry never retains provider account, account/user role, email, client
  label, prompt, transcript content, command argument, credential, URL, or path.
- Five-cycle reports are immutable, versioned, association-only, and report-only.
  Opus 4.8-to-5 plus prompt changes are explicitly confounded.
- Exact identity extends the existing history telemetry envelope and DAI-011
  source captures. It does not alter schema-v2 source order, capture-bound
  continuation, source-local deadlines, four-worker concurrency, or 24-hour
  pruning of unreferenced transient captures.
- When five comparable cycles qualify, the worker atomically persists a sanitized
  five-member cohort and immutable report derived from captured pages. Replay
  uses that report rather than a live database or expired source capture; the
  worker does not rescan or resave namespaced VM cohorts into host history.
- One member is one completed DBSCTR cycle represented by structured `source_id`
  and `cycle_id`. Eligibility requires an exact root-session cycle correlation,
  exactly one primary provider/model/agent/core/overlay identity, same-provider
  children, and available required metrics. The first five unused eligible cycles
  for one exact harness identity are ordered by completion time then cycle ID.
- Report identity hashes rubric version, exact harness identity, and the ordered
  structured member list. A cycle appears in at most one report for that rubric
  and identity. Context, risk, delivery, and child-agent distributions are retained
  as confounders; mixed or unavailable identity is ineligible and reported.
- Rubric version `1` requires exact harness identity, exact root-cycle correlation,
  completion time, elapsed time, gate failure count, gate reopening count, and
  remediation-round count. Tool calls/errors, delegation, provider errors,
  approvals, retries, tokens, and cost are optional with explicit availability;
  missing optional metrics never silently become zero.
- `dotfiles_ai_distribution` persists the dedicated report and member projections
  atomically in its private ledger. It does not reuse host-only `history_reports`,
  accept colon-joined federated IDs, or require source captures for replay.
- The save boundary accepts only rubric identity plus bounded findings and
  recommendations plus the final manifest digest from the worker. It resolves a
  private terminal capture receipt and replays every referenced immutable source
  capture to terminal coverage, verifies ordered page/member/manifest digests,
  derives eligibility, members, confounders, and aggregates itself, then commits.
  Caller-supplied members, metrics, ordering, or aggregates are rejected.
- The adapter creates the transient receipt from the first schema-v2 manifest and
  completes it from immutable captures as pages are served or at save time. The
  receipt is distinct from continuation `source_state`, so terminal and
  single-page passes remain saveable when `source_state` is `null`; schema-v2
  federation responses do not change.
- Report identity excludes findings and recommendations and derives only from the
  rubric, harness identity, and canonical cohort. Under the private writer lock,
  a concurrent duplicate returns the existing report and never advances to a
  second cohort in that invocation.
- Each report stores every source `privacy_epoch_digest`, derived only from
  durable forget/tombstone state. The adapter requires capture-completion and
  pre-save epochs to agree. A later changed privacy digest
  conservatively removes every host report containing that source, its no-reuse
  membership rows, and affected backups before new evaluation. Explicit report
  forget provides immediate host-side deletion; ordinary propagation occurs at
  the next available federated maintenance pass.
- Report replay consults private source-verification state. A source that is
  unavailable or has not revalidated its privacy epoch within eight days
  quarantines every report containing that source. Replay fails closed until the
  same digest is revalidated or a changed digest transactionally deletes the
  report, membership/no-reuse rows, and affected backups.
- Capture `exclusion_digest` remains worker-specific self-exclusion identity and
  is never used as a privacy epoch or report-deletion signal.
- Five-cycle evaluation uses the deployed weekly adaptive worker and never changes
  cadence, halts the watchdog, or creates a second scheduler.
- Explicit phase spans and execution DAGs are diagnostic optimization tools, not
  mandatory evidence for ordinary cycles. Existing helper safety contracts remain
  authoritative when either tool is used.
- README and CHANGELOG remain universally reviewed; they change only when durable
  truth or completed evidence changes.

### Decisions And Risks

- **Authority:** Anthropic's Opus 5 prompting guide states that Opus verifies and
  corrects its work without prompting and warns against routine final verification,
  repeated double-checking, or subagents used only to verify the primary:
  <https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5>.
- **Authority:** OpenAI's latest-model guide recommends stating each instruction
  once, measuring required evidence and outcomes, and reserving more expensive
  reasoning or multi-agent workflows for work that benefits materially:
  <https://developers.openai.com/api/docs/guides/latest-model>.
- **Decision:** Keep custom `build-gpt` and `build-claude` primaries because
  OpenCode model selection does not change agent permissions or billing route.
- **Decision:** Use Opus 5 high and Sonnet 5 medium; retire Opus 4.8 without fallback.
- **Decision:** Keep `reviewer-openai` for explicit/critical OpenAI work only and
  add no Bedrock or human reviewer requirement.
- **Decision:** Add telemetry before prompt/model activation where sequencing
  permits, then evaluate fixed groups of five comparable cycles.
- **Decision:** Keep telemetry schema, federation schema, and immutable evaluation
  report schema separately versioned so one can evolve without invalidating the others.
- **Fact:** DAI-011 is deployed and pushed through `c24f7e5`; federation reads
  host and both VMs concurrently, captures each source once, and replays
  continuation pages without rescanning.
- **Risk:** Provider-native telemetry touches the same helper and adapters; an
  implementation that bypasses existing captures could regress DAI-011 reliability.
- **Risk:** AWS authentication does not prove model invocation access; unavailable
  Opus evidence must remain explicit.
- **Risk:** Simultaneous Opus version and prompt changes prevent causal attribution.
- **Non-goal:** The separate guest-to-host pull-request outcome bridge remains
  future scope.
- **Unresolved decisions:** None that materially change implementation.

### Gate Ledger - Provider-Native Harness Initiative

| Gate | Capability | Applicability | Candidate result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Core, overlay, identity, cohort, and report language | required | passed | Provider-native evolution specification | - | Primary |
| Behavior | Conditional guidance, evidence, fallback, and report-only scenarios | required | passed | Given/When/Then scenarios and focused tests | - | Primary |
| Spec | Interfaces, data flow, staged ownership, and backlog | required | passed | README and BACKLOG | - | Primary |
| Contract | Provider isolation, versioned identity, deterministic cohorts, privacy, and authority invariants | required | passed | 219 affected tests, one skipped | - | Primary |
| Test-driven implementation | Red/green prompt, identity, privacy, and cohort evidence | required | passed | Affected configured authorities | - | Primary |
| Refactor | Thin core and remove duplicated or routine guidance | required | passed | Prompt diff, compilation, and Bun build | - | Primary |
| Review/Integrate | Preserve DAI-011 and verify traceability/integration evidence | required | passed | Integrated diff, scoped QA, and final independent review with no findings | - | Primary |
| Release | Publish a versioned artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply managed lifecycle and OpenCode configuration | required | passed | Targeted chezmoi apply, source identity, idempotence, resolved config | - | Primary |
| Operate | Verify available providers, telemetry, and evaluation scheduling | required | passed | Fresh GPT activation; explicit Opus SSO follow-up without fallback | - | Primary |
| Maintain/Retire | Retire Opus 4.8 and evaluate five-cycle reports | required | passed | Opus 4.8 absent; first real report tracked after five eligible cycles | - | Primary |

## Engineering Profile

### Defaults

| Field | Value |
|---|---|
| Deliverable | OpenCode lifecycle skills, commands, routing, modules, and tests |
| Languages/frameworks | Language-neutral Markdown prompts; Python contract tests |
| Modules | Python, Security, Data, Cloud, ML/AI, Analytics, Web/UI |
| Runtime/platform support | OpenCode on the managed dotfiles environment; Python `>=3.12` test harness |
| Public compatibility | Unversioned `/discovery`, `/dbsctr`, and `/qa`; Method Revision `3.30`; V1 removed; V2 source archived |
| Trust/data classification | Local configuration and public methodology; no sensitive application data |
| Operational owner | Dotfiles owner maintains deployment and OpenCode compatibility |

### V3.37 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: adds executable adapter, private receipt, integration commit, and DVC evidence boundaries |
| Delivery intent | Draft pull request followed by managed local helper and skill deployment |
| Scope | Strict applicability plans, disposable Graphify checks, canonical batch finalization, receipts, freshness, tests, and guidance |
| Overrides | Reuse Git worktrees, batch locks, project DVC configuration, and DVC approval; no project adapter, daemon, second cache manager, or automatic publication |

### V3.37-F1 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: moves security-sensitive Graphify and local DVC execution into one managed cross-repository adapter |
| Delivery intent | Draft pull request followed by managed local helper and skill deployment |
| Scope | Central adapter identity, exact runtime, disposable checks, batch finalization, output safety, tests, and guidance |
| Overrides | Target repositories retain source, `.dvc/config`, and `graphify-out/` only; no repository adapter implementation |

### Provider-Native Harness Initiative Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes global lifecycle prompts, provider routing, exact private telemetry, and evaluation inputs |
| Delivery intent | Prepare contracts on integrated DAI-011 commit `c24f7e5`; later merge and deploy in serialized cycles after review |
| Scope | Exact identity telemetry, conditional GPT-5.6 and Opus 5 guidance, thin core, provider entry commands, and report-only five-cycle evaluation |
| Overrides | No cross-provider fallback, provider-account metadata, Bedrock/human reviewer, automatic tuning, or live Opus prerequisite for initial implementation |

### Approved V3.1 Evolution

| Field | Value |
|---|---|
| Risk | Elevated: changes global workflow routing and deployed skill behavior |
| Delivery intent | Local deployment through chezmoi; no publication or remote deployment |
| Scope | Lifecycle skills/modules, QA, commands, routing, archive, specs, tests, CI |
| Overrides | Preserve public commands; add local cycle state, deterministic checks, artifact review, and safe Git actions without a plugin |

### V3.2 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes serialized state and gate-transition contracts |
| Delivery intent | Deploy managed helper and skills locally after validation |
| Scope | Cycle schema, applicability plan, gate order, risk raising, compatibility, roadmap |
| Overrides | Preserve schema-less V3.1 completion; defer worktree registry and automation to V3.3/V3.4 |

### V3.6.2 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: authorization boundary controls Git fetch/branch/worktree creation and optional Herdr launch |
| Delivery intent | Merge; local managed-config deployment remains orchestrator-owned after validation |
| Scope | `dbsctr_begin` authorization, narrow destructive-command prompts, Cycle Record Method Revision, compatibility evidence |
| Overrides | Keep public commands and schema unchanged; no helper runs when OpenCode denies or cancels begin authorization |

### Approved V3.7–V3.10 Evolution

| Field | Value |
|---|---|
| Risk | Elevated: introduces repository-read and evidence trust boundaries |
| Delivery intent | Separate isolated merge/deploy cycles per milestone |
| Scope | Fixed-commit inspection, evidence envelopes, semantic reconciliation, conditional Product Intent and Web/UI guidance |
| Overrides | Preserve public commands and compatibility; keep Graphify and Herdr runtime hygiene in separate cycles |

### V3.7 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: adds a bounded repository-read trust boundary exposed to agents |
| Delivery intent | Merge and deploy the helper, skill, typed tool, and permission locally |
| Scope | Fixed-commit `read`, `tree`, `search`, and `object`; limits, compatibility, and runtime evidence |
| Overrides | Keep schema version 2 and public commands; exclude V3.8 evidence envelopes and runtime hygiene |

### V3.8 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: executes project authorities and retains local evidence near Cycle Records |
| Delivery intent | Merge and deploy helper, skill, permission, and conditional Python reference locally |
| Scope | Schema-3 Evidence Envelopes, conservative output retention, Gate Commit binding, and cleanup coupling |
| Overrides | No typed write tool; no canonical URL retention without future committed allowlist policy; exclude V3.9 semantics |

### V3.9 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: agent interpretation compares lifecycle claims with multiple authority levels |
| Delivery intent | Merge and deploy the semantic audit protocol and skill locally |
| Scope | Fixed-commit claim tracing, exact classifications, report schema, privacy, and remediation boundaries |
| Overrides | Reuse V3.7 inspection and V3.8 metadata; no new write tool, automatic remediation, or `/qa full` execution |

### V3.10 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes Discovery artifacts and global Web/UI accessibility guidance |
| Delivery intent | Merge and deploy Discovery/DBSCTR skills, Web/UI module, and references locally |
| Scope | Conditional Product Intent, WCAG 2.2 AA outcomes, non-normative tool examples, and project-local MCP boundary |
| Overrides | Preserve project authorities; no synthetic Product Intent, mandatory frontend dependency, or global MCP configuration |

### V3.11 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: reads private session evidence and changes global Git/DVC delivery behavior |
| Delivery intent | Deploy managed helper, skills, command, typed tools, and permissions locally after merge validation |
| Scope | Private lifecycle review, original-checkout synchronization, shared DVC cache, conditional DVC evidence, Graphify policy |
| Overrides | Reports are private and non-authoritative; no plugin, dependency, raw transcript persistence, automatic remediation, or unconditional graph update |

### V3.13 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes private review retention and candidate schema |
| Delivery intent | Deploy the managed helper and review skill locally after merge validation |
| Scope | Ninety-day detailed reports, durable reviewed tombstones, snapshot-stable pagination, page-local priority, and per-cycle states |
| Overrides | Cycle Records remain authoritative; dormancy is an attention flag; no global queue manifest or automatic Herdr cleanup |

### V3.14 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: records private runtime identifiers and changes session-to-cycle correlation |
| Delivery intent | Deploy the managed helper and OpenCode adapters locally after merge validation |
| Scope | Stable OpenCode tool-context identity, advisory Herdr launch metadata, and structured review correlation |
| Overrides | Cycle Records remain sole lifecycle authority; no transcript inference, Herdr gating, pane closure, or experimental OpenCode status dependency |

### V3.15 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes the final remote-delivery safety decision |
| Delivery intent | Deploy the managed helper locally after merge validation |
| Scope | Safe linear upstream reconciliation for recorded cycle commits |
| Overrides | Never rebase, cherry-pick, force-push, accept divergence, include unrecorded commits, or modify a dirty source checkout |

### V3.16 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: derives and durably retains private operational aggregates under standing local write authorization |
| Delivery intent | Deploy the managed helper, review skill, and OpenCode adapters locally after merge validation |
| Scope | Repeatable historical review, durable sanitized evidence, composable filters, fixed-cohort replay, and versioned rubric reports |
| Overrides | Preserve the unreviewed inbox and its tombstones; retain no prose, command arguments, paths, URLs, credentials, or raw events |

### Approved V3.17-V3.23 Evolution

| Field | Value |
|---|---|
| Risk | Elevated: changes private review identity, correlation, persistence, telemetry, and autonomous evaluation behavior |
| Delivery intent | Separate isolated deploy cycles with serialized helper ownership |
| Scope | Self-safe history, exact correlation, private SQLite improvement ledger, compact captures, structured telemetry, longitudinal benchmarks, and bounded creative daily review |
| Overrides | Review remains report-only; Cycle Records remain lifecycle authority; no raw session content, automatic remediation, manufactured finding, or mandatory external research service |

### V3.17 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes the immutable private-session snapshot boundary |
| Delivery intent | Deploy the managed helper and typed history adapter locally after merge validation |
| Scope | Exclude the invoking review session from live review cohorts while preserving external mutation detection |
| Overrides | Ordinary scans remain read-only; durable manifests and performance work remain in V3.19-V3.20 |

### V3.18 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes private session-to-cycle attribution and Cycle Record runtime identity |
| Delivery intent | Deploy the managed helper, DBSCTR skill, OpenCode adapter, and permissions locally after merge validation |
| Scope | Tiered correlation quality, recursive session families, and authorized resumed-runtime attachment |
| Overrides | Preserve Cycle Record authority and schema compatibility; no transcript inference, broad ambiguous path attribution, or automatic attachment outside validated Build primaries |

### V3.19 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: migrates retained private review state and changes its authoritative persistence engine |
| Delivery intent | Deploy the managed helper locally, migrate under lock, and verify the live private ledger |
| Scope | SQLite schema, one-way legacy JSON migration, stable JSON command responses, transactional review writes, backup, restore, and integrity operations |
| Overrides | SQLite is authoritative after verified migration; no dual writes, raw transcript retention, automatic remediation, read-triggered migration, or speculative benchmark schema |

### V3.23 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: adds durable autonomous-worker coordination and a new external draft-PR delivery path |
| Delivery intent | Merge and deploy the capability-first coordination and delivery kernel locally |
| Scope | Forward ledger migration, opportunity and scope claims, exact worker identity and recovery, branch-only Final Push, and draft-only PR evidence |
| Overrides | Analytics remain optional follow-up work; no automatic claim expiry, private provenance, merge, ready-for-review transition, release, or deployment authority |

### V3.23 Autonomous Improvement Contract

- Improvement opportunities are sanitized public-safe statements with a
  deterministic identity. Their source session, private project, path, and raw
  content are neither persisted in the opportunity nor returned to workers.
- One SQLite transaction atomically creates or acquires an opportunity claim.
  Active, Discovery-blocked, implementing, and draft-PR claims do not expire.
- Improvement schema v2 stores exactly one P0-P3 priority with every claimed
  opportunity; existing schema-v1 queued claims migrate conservatively to P2,
  workers already beyond `claimed` migrate to P1, and unclaimed reviewing
  workers retain no priority.
- Priority is immutable claim evidence in this slice. P0/P1 may advance into
  Discovery under the worker policy; P2/P3 remain claimed for report-only
  operator review and no queue reader receives lifecycle mutation authority.
- A worker records one exact OpenCode session and optional Herdr workspace, tab,
  and pane identity. Presentation metadata never replaces the ledger or Cycle
  Record as authority.
- Declared implementation ownership uses normalized repository-relative paths.
  Overlapping path prefixes conflict while either claim can still write.
- Recovery always resumes the same OpenCode session. Three failed attempts move
  the worker to blocked; only explicit retry or abandonment changes that state.
- Abandonment releases implementation ownership but retains the opportunity and
  outcome history so later workers can distinguish retry from a novel finding.
- `draft_pr` delivery records an existing base upstream and a new feature branch.
  Final Push verifies all normal gate/evidence conditions, pushes only the
  feature branch, creates a draft pull request, verifies draft state, and records
  its number and URL. It never updates the base branch or source checkout.
- A reused feature branch may have closed or merged historical PRs. Only open
  same-owner PRs participate in current delivery selection. No open match creates
  a new draft; multiple open matches still fail. A selected open PR must retain
  the exact owner, head, base and draft-state checks. Historical PRs remain intact.
- GitHub authentication is selected by configured non-secret account through a
  project-owned wrapper. Tokens are resolved just in time into a process-local
  environment and are never accepted as helper arguments or persisted evidence.
- Human merge or close is an observed terminal outcome, not an authority granted
  to DBSCTR. Pull-request comments and revisions are outside the first slice.

### V3.32 Protected Delivery Contract

- `main` is the default Protected Base Branch and may be overridden explicitly
  for repositories whose integration branch has another name.
- Non-PR cycle setup and Final Push reject a delivery branch equal to the
  Protected Base Branch. Existing historical records remain readable.
- `draft_pr` records the Protected Base Branch independently from the feature
  branch upstream, so an existing teammate feature branch may target `main`.
- Same-repository pull requests derive their head owner from the configured
  repository, while the separately configured GitHub account selects credentials.
- Ordinary draft-PR cycles do not require an autonomous improvement worker. When
  the exact runtime session belongs to one, verified delivery links its PR in the
  private worker ledger; an unrelated or absent worker leaves that ledger unchanged.
- A feature branch tracking the protected base is accepted only when its complete
  pre-cycle HEAD is already published under the same remote feature ref.
- `begin` continues to create an isolated `dbsctr/<context>/<cycle-id>` branch.
  `start` supports an already prepared dedicated clean feature worktree and
  treats its current HEAD, including existing commits, as the cycle baseline.
- Dirty worktrees fail closed with bounded path diagnostics; DBSCTR does not
  automatically stash, commit, discard, or adopt pre-cycle changes.
- Schema-less and older schema records without protected-base metadata retain
  their recorded legacy Final Push rules; the new guard is not inferred into them.
- If the Protected Base Branch advances, draft delivery requires exactly one
  first-parent reconciliation merge of its current head. Every required gate's
  current evidence must descend from that merge; stale evidence blocks delivery.
  The verified reconciliation merge is the only non-Gate Commit admitted between
  the cycle baseline and Final Push.

### V3.41 Deterministic Draft Delivery Contract

- `begin` normalizes `merge` to `draft_pr` only when the configured delivery
  branch is the declared Protected Base Branch. Other non-PR intents still fail
  before fetch or worktree creation; low-level `start` remains explicit.
- Draft begin derives the canonical `owner/repository` identity from the GitHub
  `origin`. Omitted or matching bare repository input is canonicalized; a
  mismatched full or bare identity fails before remote access.
- The configured upstream fetch and push URLs must identify that same repository
  and must not contain credentials. Authenticated network operations use its
  canonical GitHub HTTPS URL, so SSH agents and ambient credential helpers cannot
  select another account. URL rewriting fails closed; command-scoped credential
  and empty extra-header settings override ambient authentication configuration.
- Draft begin validates the explicit non-secret GitHub account before creating a
  worktree. It never infers an account from the active GitHub CLI identity.
- Draft begin and Final Push resolve that recorded account into a process-local
  credential environment for Git fetch, remote inspection, feature-branch push,
  and GitHub pull-request operations. They do not change the globally active
  account or persist, print, or place the token in an argument.
- Existing Cycle Records and low-level draft starts retain their recorded account
  and repository semantics without migration.

### V3.20-V3.22 Analytics Program Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes durable private evidence, attribution, and automated evaluation inputs |
| Delivery intent | Separate merge/deploy cycles with serialized helper ownership |
| Scope | Atomic multi-page captures, compact transport, structured telemetry, and longitudinal implementation effects |
| Overrides | Structured sanitized evidence only; explicit unavailable values; association rather than causality; cost remains report-only |

### V3.24 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes lifecycle execution order, private telemetry retention, and automatic task fanout |
| Delivery intent | Merge and deploy the managed helper, skills, and OpenCode adapters locally after validation |
| Scope | Interactive critical-path spans, compact reports, repeatable serial/concurrent benchmarks, validated phase DAGs, and safe activation |
| Overrides | Preserve every gate and primary reconciliation; critical cycles remain serial; no tracing backend, Prefect, hosted service, raw payload retention, or DBSCTR-specific concurrency cap |

### V3.25 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes fixed-commit audit output consumed by lifecycle agents and normalizes executable work across four bounded contexts |
| Delivery intent | One combined merge/deploy cycle for artifacts, helper behavior, tests, local deployment, and live verification |
| Scope | Canonical Active/Completed backlog structure, current backlog normalization, bounded draft-PR roadmap correction, additive audit findings, V3.17 restart verification, and the distribution-owned 30-day follow-up |
| Overrides | Audit remains report-only; inspect committed blobs only; no prose promise scanning, automatic remediation, gate blocking, correlation reason codes, or completion claim before the real observation matures |

### V3.27 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: permanently deletes selected private improvement history |
| Delivery intent | Merge and deploy the managed helper and OpenCode permission locally after validation |
| Scope | Exact-confirmation retirement of abandoned workers, stale lifecycle reconciliation, and authorized live cleanup |
| Overrides | Preserve all improvement functionality and merged history; blocked workers must use the existing abandon transition; retain DAI-004-F1 |

### V3.27 Abandoned-Worker Retirement Contract

- `dbsctrctl improvement-forget --worker-id ID --confirm ID` permanently removes
  exactly one `abandoned` worker and its cascading scope in the existing private
  ledger transaction and integrity boundary.
- The command rejects a missing worker, mismatched confirmation, and every state
  other than `abandoned`. Blocked workers must first use
  `improvement-recover --action abandon`; merged and closed outcome history is
  never eligible.
- Deleting an abandoned worker releases its deterministic opportunity identity
  for a future worker. Claim, review, recovery, draft-PR, scheduler, and benchmark
  behavior is otherwise unchanged.
- OpenCode asks before every shell form of the command. No typed agent tool or
  automatic pruning path is added.
- Live retirement requires an integrity-checked backup, exact selected-worker
  inventory, post-delete ledger integrity, and bounded verification. Terminal
  Herdr tabs remain separate presentation state and close only after exact manual
  identity verification.

### V3.27 Decision State

- **Decision:** Add the minimum one-worker explicit forget operation instead of
  direct SQLite deletion or broad retention policy.
- **Decision:** Retain merged worker history and DAI-004-F1; remove only records
  explicitly abandoned by the operator.
- **Non-goals:** Disabling improvement functionality, automatic expiry, deleting
  merged or closed outcomes, changing cadence, or pruning review history.
- **Unresolved decisions:** None that materially change V3.27 implementation.

## Gate Ledger — V3.27 Abandoned-Worker Retirement

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Abandoned Worker and explicit retirement language | required | passed | V3.27 specification | - | Primary |
| Behavior | Exact confirmed deletion and protected non-abandoned states | required | passed | Focused red/green fixtures | - | Primary |
| Spec | CLI, permission, live cleanup, and compatibility | required | passed | README and BACKLOG | - | Primary |
| Contract | Transaction, integrity, confirmation, and retention boundaries | required | passed | Helper contract tests | - | Primary |
| Test-driven implementation | Intended failures followed by focused passing fixtures | required | passed | 166 passed, 1 skipped | - | Primary |
| Refactor | One minimal command using the existing ledger write boundary | required | passed | Compilation and diff check | - | Primary |
| Review/Integrate | Data-loss safety and compatibility review | required | passed | Iterative reviewer-openai review; final no findings | - | Primary |
| Release | Publish a versioned external artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply managed helper, skill, and permission locally | required | passed | Targeted chezmoi apply, identity, and idempotence | - | Primary |
| Operate | Verify retained merged history and pending DAI follow-up | required | passed | Live status and fixed-commit audit | - | Primary |
| Maintain/Retire | Back up, abandon blocked worker, forget selected abandoned workers, and close exact terminal tab | required | passed | Four records retired; terminal workspace closed; temporary backup verified and removed | - | Primary |

### V3.26 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: batch maintenance removes retained worktrees and their generated DVC data and environments |
| Delivery intent | Merge and deploy the managed helper and DBSCTR skill locally after validation |
| Scope | Read-only worktree inventory, confirmation-gated completed-worktree cleanup, shared DVC cache, and APFS-efficient output links |
| Overrides | Preserve all existing cleanup safety checks and 24-hour retention; no background deletion, active/dirty cleanup, virtualenv sharing, direct OpenCode database pruning, or DVC output mutation |

### V3.26 Worktree Maintenance Contract

- `dbsctrctl worktree-list --json` reads Cycle Records in the current Git common
  directory and reports DBSCTR-owned worktree lifecycle state, allocated bytes,
  and local cleanup blockers without fetching, deleting, or changing records.
- A Cleanup Candidate is completed, DBSCTR-created, outside the current worktree,
  past the 24-hour retention window unless `--now` is selected, clean, on its
  recorded branch, and at its recorded final commit. Candidate status is advisory:
  cleanup still fetches and proves every recorded commit reached the unchanged
  delivery target before removal.
- `dbsctrctl cleanup --completed` processes completed DBSCTR-owned records in
  lexical cycle order and applies the existing cleanup contract independently to
  each. It never selects active, failed, low-level, or foreign worktrees. A failed
  candidate is reported while later candidates continue; any failure makes the
  batch command fail overall, so a partial cleanup is explicit and retryable.
- Cleanup remains an explicit destructive operation under the existing OpenCode
  confirmation rule. Final Push does not delete its current worktree, and no
  timer, daemon, login hook, or implicit expiry performs cleanup.
- `dbsctrctl begin` configures DVC worktrees with the source cache directory and
  local `cache.type = reflink,copy`. On supported same-volume APFS storage,
  checked-out outputs use copy-on-write reflinks; copy remains the safe fallback.
  Existing worktrees are not rewritten or relinked implicitly.
- DVC does not own `.venv` or arbitrary ignored outputs. Those remain per-worktree
  generated state and are reclaimed only when the worktree is explicitly cleaned.

### V3.26 Decision State

- **Facts:** DBSCTR worktrees currently account for about 71 GiB by `du`; one DVC
  repository accounts for about 66 GiB. Three early worktrees each retain roughly
  5.7 GiB of local DVC cache, 5.7 GiB of checked-out data, and 2.7 GiB of virtualenv.
- **Facts:** Current DVC 3.67.1 reports APFS workspace/cache support and reflink,
  hardlink, and symlink capability; newer DBSCTR worktrees use the source cache.
- **Decision:** Batch only completed DBSCTR-owned worktrees and retain the existing
  per-cycle safety checks rather than introducing a second deletion policy.
- **Decision:** Pin `reflink,copy`; do not use mutable shared hardlinks or shared
  virtualenvs.
- **Non-goals:** Automatic cleanup, direct OpenCode event deletion, database
  compaction, DVC garbage collection, and cleanup of active or dirty worktrees.
- **Unresolved decisions:** None that materially change V3.26 implementation.

### V3.31 Global Worktree Maintenance Override

- `dbsctrctl worktree-list --all --json` may run outside a Git checkout and
  inventories only canonical DBSCTR registry entries beneath
  `~/.local/state/dbsctr/worktrees` (or an explicit test root). It deduplicates
  Git common directories, derives each primary worktree from Git metadata, bounds
  traversal and output, and never follows a symlink outside the registry.
- `dbsctrctl cleanup --completed --all` applies `cleanup_cycle` independently to
  each discovered repository and completed record in deterministic order. One
  failure is reported without preventing later repositories, and any failure
  makes the aggregate command nonzero.
- Scheduled invocation is explicitly approved for DAI-016 only after 24-hour
  retention. It does not imply `--now`, weaken remote delivery containment, or
  permit active, dirty, drifted, failed, foreign, missing, current, or unverifiable
  worktree deletion.
- Host and each VM clean only their local registry. Cleanup emits bounded counts
  and logical-byte evidence; APFS clone accounting is advisory and free space is
  never a lifecycle admission gate.
- V3.31 supersedes only V3.26's prohibition on background deletion. Every V3.26
  identity, cleanliness, retention, branch, HEAD, remote, and delivery check
  remains authoritative.

### V3.35 Documentation Authority Reconciliation

- **Risk:** Elevated because operator guidance covers authentication, autonomous
  work, external identities, and protected delivery even though this cycle changes
  no executable behavior.
- **Scope:** Reconcile the root README, runbooks, templates, archives, and all five
  bounded-context artifact triplets against fixed commit evidence. Tests and
  executable source remain outside the audit scope.
- **Authority:** A context README owns durable domain, behavior, interface, and
  contract truth. Its BACKLOG owns current/completed work, its CHANGELOG owns
  completed cycle evidence, and the root README provides task-oriented navigation
  without replacing those authorities.
- **Status:** Exact context status names the latest delivered capability and any
  still-active follow-up. It must agree with the context BACKLOG and CHANGELOG at
  the same commit.
- **Archive:** Non-deployed V2 source and completed cycle-start plans live beneath
  an `_archive` directory, retain their content, and are clearly excluded from
  current operational guidance.
- **Audit boundary:** Fixed-commit lifecycle audits exclude dirty worktree overlays.
  A clean structural inventory proves artifact presence, not semantic consistency.

#### V3.35 Behaviors

- Given an operator opens the repository README, when choosing installation,
  migration, autonomous R&D, or Lima operation, then the document identifies the
  safe path and links the owning current specification.
- Given a bounded-context status or gate result, when BACKLOG or CHANGELOG records
  completion, then the README reports the same exact state rather than an older
  initiative or pending result.
- Given current Hermes scheduling and explicit P2/P3 promotion, when operator
  guidance describes autonomous work, then it does not direct users to retired
  launchd workers or claim that promotion is unavailable.
- Given historical V2 source or a completed start plan, when a reader encounters
  it, then its `_archive` location and archive index prevent it from appearing to
  be current executable guidance.
- Given archive paths move, when documentation and managed prompt references are
  reconciled, then no current reference points to the removed path. Reverting the
  move and those references together restores the prior layout without changing
  runtime state.

#### V3.35 Contracts

- The root README links all five bounded contexts and states that context READMEs,
  BACKLOGs, and CHANGELOGs are the durable authorities.
- Operational claims remain source-bound and preserve security boundaries: no
  credentials enter Git, explicit human approval remains required, and external
  identities require explicit retirement.
- Archive moves preserve file content and Git history. Current specs and routing
  references use `docs/_archive/`; completed plan files move only within their
  owning context.
- Current Discovery cycle-start and Build Handoff language names a version-neutral
  DBSCTR V3 applicability plan; historical minor-version records remain unchanged.
- This cycle has merge-only delivery. Release, live chezmoi deployment, and
  running-service operation are not applicable.

#### V3.35 Gate Ledger

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Documentation Authority, exact status, and Historical Source language | required | passed | V3.35 specification and fixed-commit audit | - | Primary |
| Behavior | Operator path, status coherence, Hermes, promotion, and archive scenarios | required | passed | Root README, runbooks, and affected assertions | - | Primary |
| Spec | Context ownership, archive layout, interfaces, and migration | required | passed | Normative specs and focused lifecycle contracts | - | Primary |
| Contract | Cross-context authority, trust, path freshness, and rollback invariants | required | passed | 74 affected tests and Markdown-link validation | - | Primary |
| Test-driven implementation | Old archive-path failure followed by affected and full pass | required | passed | 74 affected; 280 passed, 1 optional Lima skip repository-wide | - | Primary |
| Refactor | Remove stale status, launchd, promotion, version, and provenance wording | required | passed | Stale-term search and Git whitespace validation | - | Primary |
| Review/Integrate | Cross-context coherence and operator safety | required | passed | Independent fixed-commit review; one P2 Hermes wording finding remediated | - | Primary |
| Release | Publish a versioned artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply managed prompt/configuration changes | not_applicable | not_run | Merge-only delivery; no live chezmoi apply requested | - | User |
| Operate | Verify a running service | not_applicable | not_run | No running-service change | - | User |
| Maintain/Retire | Preserve history under `_archive` and current references | required | passed | Archive contract, plan JSON, and path checks | - | Primary |

#### V3.35-F1 Gate Ledger

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Version-neutral current lifecycle language | required | passed | V3.35 contract | - | Primary |
| Behavior | Discovery handoff reports DBSCTR V3 applicability | required | passed | Focused prompt assertion | - | Primary |
| Spec | Active prompt and bounded follow-up scope | required | passed | README and BACKLOG | - | Primary |
| Contract | No current `V3.2 applicability plan` phrase | required | passed | Regression assertion and stale-term search | - | Primary |
| Test-driven implementation | Deployed stale target failed before source correction | required | passed | Red deployed assertion; 30 focused tests passed | - | Primary |
| Refactor | One wording correction without new abstraction | required | passed | Diff and whitespace validation | - | Primary |
| Review/Integrate | Prompt, spec, and test coherence | required | passed | Affected review and QA | - | Primary |
| Release | Publish a versioned artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply corrected Discovery skill | required | passed | Targeted chezmoi apply and empty second dry-run | - | Primary |
| Operate | Activate and verify corrected prompt | required | passed | Restarted OpenCode, loaded skill, healthy Herdr attribution | - | Primary |
| Maintain/Retire | Prevent stale minor-version wording from returning | required | passed | Focused regression contract | - | Primary |

### V3.32 Concurrent Target Reconciliation

- **Risk:** Elevated because the helper prepares Git merges and exposes a new
  Build-only typed mutation boundary.
- **Scope:** `reconcile-target` preview/prepare, bounded JSON results, recorded
  first-parent lineage validation, typed OpenCode access, and conflict fixtures.
- **Non-goals:** Automatic conflict resolution, rebase, force push, automatic
  Gate Commit, automatic QA selection, cycle-long target locking, or source
  checkout mutation.
- **Behavior:** Preview fetches under the existing destination lock and reports
  `up_to_date`, `integrated`, or `diverged`. Prepare returns the same no-op states
  or leaves one no-commit merge as `prepared` or `conflicts` with sorted bounded
  paths. It refuses dirty worktrees, another Git operation, changed branch,
  upstream, or remote, non-descendant target history, absent recorded commits,
  and any unrecorded first-parent commit.
- **Authority:** Only native and provider-affine Build primaries may prepare.
  Plan and every subagent deny the typed tool. The Cycle Record remains unchanged
  until ordinary evidence and `gate-commit --gates review_integrate` record the
  merge.
- **Recovery:** A conflict remains ordinary Git merge state for the owning primary
  to resolve or explicitly abort. No helper command silently discards resolution
  work. Final Push still re-fetches and rejects a target that advanced again.

## Gate Ledger — V3.32 Concurrent Target Reconciliation

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Target Reconciliation, Recorded Lineage, and Prepared Merge language | required | passed | V3.32 specification; `eabcd06` | - | Primary |
| Behavior | Preview, prepare, conflict, repeated advance, and refusal scenarios | required | passed | Focused helper fixtures; 158 passed, 1 optional skip | - | Primary |
| Spec | CLI, JSON, typed tool, permissions, and recovery interfaces | required | passed | README, BACKLOG, and `8e20a16` | - | Primary |
| Contract | First-parent identity, clean state, target ancestry, bounded output, and role isolation | required | passed | Helper and control-plane tests | - | Primary |
| Test-driven implementation | Intended failures followed by focused passing fixtures | required | passed | 158 passed, 1 optional skip | - | Primary |
| Refactor | Shared delivery validation without duplicate state machine | required | passed | `8e20a16` and compilation evidence | - | Primary |
| Review/Integrate | Concurrent delivery safety and compatibility review | required | passed | Prepared conflict-free current-main reconciliation | - | Primary |
| Release | Publish a versioned external artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply managed helper or OpenCode configuration | not_applicable | not_run | No deployment requested | - | User |
| Operate | Verify a running service | not_applicable | not_run | No service changes | - | User |
| Maintain/Retire | Preserve old Cycle Records and manual merge compatibility | required | passed | Compatibility tests and lifecycle docs | - | Primary |

## Gate Ledger — V3.26 Worktree Maintenance

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Worktree Inventory and Cleanup Candidate language | required | passed | V3.26 specification | - | Primary |
| Behavior | Read-only inventory, batch cleanup, and DVC link behavior | required | passed | Focused red/green fixtures | - | Primary |
| Spec | CLI, output, ordering, and compatibility | required | passed | README and BACKLOG | - | Primary |
| Contract | Existing deletion checks, explicit confirmation, and partial-failure semantics | required | passed | Helper contract tests | - | Primary |
| Test-driven implementation | Intended failures followed by focused passing fixtures | required | passed | 164 passed, 1 skipped | - | Primary |
| Refactor | One shared cleanup implementation and minimal DVC configuration | required | passed | Compilation and diff check | - | Primary |
| Review/Integrate | Correctness, safety, and compatibility review | required | passed | Iterative reviewer-openai review; final no findings | - | Primary |
| Release | Publish a versioned external artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply managed helper and skill locally | required | passed | Targeted chezmoi apply, identity, and idempotence | - | Primary |
| Operate | Inventory live retained worktrees without mutation | required | passed | Deployed read-only inventory across repositories | - | Primary |
| Maintain/Retire | Batch old completed worktrees while retaining explicit approval | required | passed | 50 completed worktrees removed; guarded failures retained | - | Primary |

### V3.25 Backlog Integrity Contract (Historical)

This table contract was retired by PM Kernel. Canonical work now lives in
`docs/tickets/context=<context>/*.md`; migration provenance preserves every
historical table row and fixed-commit identity.

- Every current `docs/specs/*/BACKLOG.md` uses the canonical Active table columns
  `id`, `title`, `priority`, `status`, `depends_on`, `owns`, `reads`,
  `parallel_safe`, `reason`, `effort`, and `validation`. Active status is
  `pending`, `in_progress`, `blocked`, or `cancelled`; `done` is invalid.
- Canonical cells are plain pipe-free text; escaped pipes and code-span pipes are
  invalid rather than inputs to a general Markdown tokenizer.
- Every Completed table uses `id`, `outcome`, `completed`, and `commit`. The date
  is ISO `YYYY-MM-DD`, and commit evidence names at least one Git commit that is
  reachable from the audited commit. `completed` records the original outcome
  date; later artifact correction does not rewrite historical completion. Empty
  Active tables are valid.
- IDs are unique within each backlog and cannot appear in both Active and
  Completed.
- Backlog finding codes are `invalid_backlog_schema`, `invalid_active_status`,
  `duplicate_backlog_id`, `invalid_completed_date`, and
  `invalid_completed_commit`. Each has severity `medium` and fields `code`,
  `severity`, `context`, `path`, `section`, and one-based committed `line`;
  `item_id` is included only when the row supplies a non-empty ID. `section` is
  `active`, `completed`, or `document` for a schema-level finding.
- Findings remain deterministic: contexts and missing artifacts are emitted in
  lexical order, backlog rows in committed line order and then code order, and
  graph findings last. Malformed rows retain their committed line as identity
  rather than requiring a parseable ID.
- A duplicate ID produces one `duplicate_backlog_id` finding for every row that
  carries that ID, including its first occurrence. A missing Active or Completed
  heading produces one `invalid_backlog_schema` finding at document line one; a
  missing or incorrect table beneath an existing heading uses the heading or
  header line, and a malformed body row uses its own line. Each distinct schema
  violation emits once at that assigned line.
- `dbsctrctl audit --commit REF --json` reads each backlog from the once-resolved
  Git commit. Backlog findings are additive to its JSON response and do not alter
  existing inventory, graph, or dirty-overlay fields.
- The audit checks structured tables only. It does not infer obligations from
  arbitrary README or CHANGELOG prose. Material deferred work must therefore own
  an explicit Active row.
- Existing lifecycle audit authority is unchanged: findings are report-only and
  never mutate files, change gate state, or authorize delivery.
- The old roadmap statement that all pull-request delivery is deferred is marked
  superseded only for V3.23's bounded draft-only feature-branch flow. General PR
  comments, ready transitions, merge, release, and deployment remain deferred.
- V3.17 normal-session verification runs before V3.25 completion. A failure stops
  implementation for renewed Discovery rather than silently expanding privacy or
  correlation behavior.
- DAI-004-F1 owns the first real complete 30-day observation. It runs after the
  verified activation plus 30 days, not before 2026-08-18, and remains the only
  expected Active item after V3.25 closes.

### V3.25 Decision State

- **Facts:** All four current backlogs use the canonical structure; the
  fixed-commit audit checks triplet presence, backlog integrity, and graph
  freshness without reading replacement objects or the worktree overlay.
- **Decision:** Normalize all four current context backlogs rather than retain
  multiple legacy parsers.
- **Decision:** Close DAI-001 from its retained v0.1.0 and later operational
  evidence without changing its original completion date; retain the real 30-day
  observation as one distribution-owned row.
- **Non-goals:** Correlation reason codes, prose heuristics, automatic repair,
  lifecycle gate enforcement, and waiting until August to close V3.25.
- **Unresolved decisions:** None that materially change V3.25 implementation.

## Gate Ledger — V3.25 Completion

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Canonical backlog and Operational Follow-up language | required | passed | V3.25 specification | - | Primary |
| Behavior | Fixed-commit structural findings and honest follow-up behavior | required | passed | Red/green canonical, malformed, duplicate, replacement, and missing-section fixtures | - | Primary |
| Spec | Backlog schemas, audit JSON additions, and normalized artifacts | required | passed | README, four BACKLOGs, and ROADMAP | - | Primary |
| Contract | Commit reachability, uniqueness, read-only operation, and compatibility | required | passed | Helper contract tests and zero-finding fixed-commit audit | - | Primary |
| Test-driven implementation | Intended failures followed by focused passing fixtures | required | passed | 164 affected tests passed, 1 skipped | - | Primary |
| Refactor | Minimal parser integrated with existing fixed-commit inventory | required | passed | Python compilation, diff check, and replacement-safe Git reads | - | Primary |
| Review/Integrate | Independent correctness and compatibility review | required | passed | reviewer-openai final no findings | - | Primary |
| Release | Publish a versioned external artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply the managed helper locally | required | passed | Targeted chezmoi apply, identity, and idempotence | - | Primary |
| Operate | Run fixed-commit audit and V3.17 normal-session verification | required | passed | Deployed zero-finding audit and snapshot-stable typed continuation | - | Primary |
| Maintain/Retire | Remove legacy backlog layouts and retain the dated DAI follow-up | required | passed | Canonical four-context audit; DAI-004-F1 remains owned and dated | - | Primary |

### V3.20 Atomic Capture Contract

- A capture is one immutable logical manifest over every page selected from one
  fixed history snapshot. Saving, replaying, or deleting only part of a capture
  is invalid and fails closed.
- Capture identity binds the ordered member identities, fixed snapshot,
  filters, page coordinates, aggregate projection, and schema version. Replay
  returns that exact cohort after live or archive retention changes.
- Every page shares one snapshot and filter identity. A valid manifest starts at
  cursor zero, covers contiguous non-overlapping coordinates through terminal
  continuation, and contains unique ordered members; gaps, overlaps, duplicate
  members, mixed filters, and missing terminal evidence reject the whole capture.
- Compact transport returns a bounded aggregate summary by default. Member
  evidence is available only through explicit ordered pagination with the same
  immutable capture identity; no encoded all-member payload bypasses response
  bounds.
- The helper derives and stores the aggregate projection from the selected
  members in the same transaction as the manifest. Callers cannot supply an
  authoritative projection; replay recomputes and rejects any member/projection
  mismatch rather than trusting a self-consistent stale hash.
- Explicit forget or capture deletion removes dependent manifests and reports
  transactionally. Malformed, missing, reordered, or partially retained
  evidence never produces an approximate result.
- The validation authority covers at least 201 sessions, deterministic ordering,
  response bounds, aggregate/member mismatch, atomic deletion, replay, malformed
  state, and latency. The 201-session local fixture save and each bounded replay
  must complete within 30 seconds; this is a regression ceiling, not a production
  service-level objective.
- `dbsctrctl history-capture-save` accepts the existing sanitized history
  filters plus a page size, internally follows one fixed snapshot through its
  terminal continuation, and returns only a bounded summary and opaque capture
  ID. Callers never submit authoritative pages or aggregates.
- `dbsctrctl history-capture` returns that bounded summary by default. Supplying
  a cursor returns at most 100 ordered sanitized members and an optional next
  cursor. `dbsctrctl history-capture-delete` atomically removes the manifest and
  members.
- Capture tables are an additive, versioned private-ledger extension created on
  first save. Existing review/history JSON contracts, reviewed markers,
  migration, backup, restore, and explicit forget remain compatible; backup and
  restore preserve captures, while forget removes every dependent capture.

### V3.21 Structured Telemetry Contract

- Telemetry uses only schema-validated OpenCode data, Cycle Records, evidence
  envelopes, and the private improvement ledger. Transcript prose, command
  arguments, paths, URLs, credentials, and raw events remain forbidden.
- Capability presence is detected per source schema. Approval operations,
  retries, delegation, model family, stable error class, tokens, and cost expose
  an explicit availability and attribution status; missing authority is never
  inferred or converted to zero.
- Correlation quality remains part of every attributable metric. Ambiguous or
  unavailable correlation cannot become exact through aggregation.
- Stable error classes describe bounded operational outcomes without retaining
  private messages. Unknown future classes remain unavailable rather than being
  guessed from text.
- Authoritative cost is retained only as reportable telemetry. Missing or high
  cost does not halt workers or change cadence under this program.

### History And Incident Query Performance Contract

- Aggregate History selects and binds one immutable page before expensive metric
  or family reduction, bulk-reduces only that page, and returns no candidate,
  message, part, Signal, or cycle identifiers.
- Every metric carries available and unavailable denominators, integer-floor
  mean, and nearest-rank p50/p90. Singleton output is descriptive; comparative
  activation requires at least five complete comparable members.
- Incident summary mode returns only counts by allowlisted tool, sanitized failure
  class, and recovered state. It preserves `signal_overflow` and never estimates
  hidden frequency.
- Existing detailed modes, snapshots, filters, cursors, continuations, review
  state, Incident state, and privacy dispositions remain compatible.

### V3.39 Incident Contract

- Incident Signals are a separate read-only projection over persisted OpenCode
  tool parts in the existing DBSCTR review family. They do not alter V3.21
  telemetry, ordinary review pagination, reviewed markers, history, or federation.
- A stable signal identity binds source session, message, part, and tool-call
  identity. Signals are ordered unrecovered before recovered and then newest
  first. Promotion and privacy forget are private dispositions; neither mutates
  the OpenCode database. A scan returns at most 100 registered Incidents and 100
  Signals with explicit overflow indicators.
- `dbsctrctl incident-register` requires an existing child session and a message
  belonging to that session. One session can own exactly one Incident. Kind is
  `defect`, `friction`, `behavior_gap`, or `capability_idea`; title begins
  `INCIDENT:`; human fields and arrays are bounded.
- Incident Evidence is deterministically redacted before persistence and again
  before output. Known credentials, secret-bearing options, secret references,
  high-entropy values, and control characters never enter the ledger. Paths and
  ordinary diagnostic text may remain because the operator explicitly invoked
  the Incident workflow and approved provider use for this bounded evidence.
- Incident schema is an additive versioned extension to the existing owner-only
  SQLite review ledger. Read-only scans create no state. Registration, update,
  dismissal, and forget serialize under the existing private review lock and
  preserve ledger integrity on failure. Update and forget require an invoking
  message in the same child session that owns the Incident.
- Incident states are `open`, `investigating`, `fixing`, `resolved`, and
  `dismissed`. A fixing Incident has exactly one immutable cycle ID. Resolution
  requires one unambiguous canonical global Cycle Record with its complete gate
  set and matching evidence, in `completed` state, with every required gate
  disposed and required Deploy and Operate gates passed. Ordinary review
  completion has no Incident lifecycle authority.
- Incident forget deletes source-local payload and linked evidence while
  retaining an opaque suppression disposition so forgotten data is not
  re-derived or resurrected by backup restore. It does not delete or rewrite the
  OpenCode session.
- `/incident` owns operator confirmation, route selection, and category-specific
  diagnostics. It never implements a fix in the Incident fork. `/dbsctr-review`
  reports Incidents and Signals as separate leading sections, and any remediation
  remains one separately authorized DBSCTR cycle.
- Typed-tool and shell-pattern denials are control-plane policy, not OS privilege
  separation. Same-user agents with unrestricted shell remain trusted to respect
  declared ownership; stronger adversarial isolation requires a separate identity
  or separately held cryptographic authority.
- First-release non-goals are live event hooks, automatic forks, session-title
  mutation, cross-workspace raw evidence federation, model scanning of successful
  turns, and Incident-triggered autonomous remediation. Sanitized outcomes may
  inform later R&D only through a separately specified projection.

### V3.22 Longitudinal Effect Contract

- A benchmark binds a versioned metric definition, immutable capture inputs,
  one merged implementation event, its first verified deployment or activation,
  and 30-day baseline and observation windows around that effective event. An
  absent or ambiguous activation and an incomplete window report `insufficient`
  rather than treating inactive time as post-change evidence.
- Effect classifications are `improved`, `neutral`, `regressed`, or
  `insufficient`. They describe association only and always expose overlapping
  changes, unavailable metrics, population drift, and other detected
  confounders.
- Draft pull requests, unmerged commits, and local implementation attempts are
  not successful implementation events. Merge identity, effective activation,
  and observation windows remain immutable during replay.
- Benchmark replay is deterministic from retained sanitized evidence. Changed
  definitions require a new version and never rewrite prior classifications.
- `dbsctrctl benchmark-save` accepts one definition version, aggregate metric and
  direction, two immutable capture IDs, a verified merged-implementation identity,
  activation status and optional verified activation identity/time, a non-future
  evaluation cutoff, and bounded opaque confounders. A definition version fixes
  its metric and direction permanently. `dbsctrctl benchmark --benchmark-id ID`
  returns the exact retained report.
- Normal capture deletion is rejected while benchmark evidence references that
  capture. Explicit privacy forget removes dependent benchmarks before removing
  their captures; backup, restore, and semantic integrity include benchmark state.
- Program delivery completes when the capability is merged, deployed, and
  smoke-tested; the first real 30-day observation is a scheduled follow-up, not
  a blocked implementation gate.

### V3.24 Critical-Path And Execution Contract

- The profiler observes interactive DBSCTR runtime only. `/dbsctr-review` and
  autonomous-improvement worker performance are excluded from optimization scope.
- Explicit lifecycle markers produce Phase Spans with opaque identity, parent and dependency identity,
  phase or operation class, start/end timing, wait/active duration when available,
  result, attribution status, and repository-relative ownership paths.
- Phase Span start and finish shapes are validated before private-lock acquisition.
  Malformed markers fail without waiting for unrelated readers or mutating private
  state. The typed adapter bounds valid helper execution to 30 seconds, terminates
  the helper process group on timeout, and reports `command timed out` rather than
  waiting indefinitely behind private-ledger contention.
- OpenCode exposes no supported universal tool/subagent timing callback in the
  configured runtime. Unsupported automatic observations remain unavailable;
  message persistence times never substitute for operation boundaries.
- Detailed spans remain in the restrictive local private store for 90 days.
  They never retain prompts, responses, file contents, command arguments, URLs,
  credentials, environment values, or absolute machine paths. Structured review
  input receives path-free aggregates rather than detailed span records.
- Missing markers, process interruption, unsupported adapters, and abandoned or
  blocked cycles produce explicit partial or unavailable fields. The profiler
  never invents timing boundaries or reports incomplete evidence as a full
  critical path.
- End-of-cycle CLI output is compact and includes total wall time, critical-path
  time, principal waits, concurrent overlap, repeated work, and attribution
  caveats. No OTLP exporter, tracing backend, viewer, or hosted service is part of
  the first cycle.
- Baseline evidence combines retained historical aggregates, a synthetic same-task
  no-DBSCTR control, and a repeatable current-DBSCTR fixture. Activation uses at
  least five paired successful serial/concurrent fixture runs after warmup and
  requires a median wall-time reduction of at least 10 percent, unchanged required
  gates, and no increase in failed gates or remediation rounds.
- `benchmark` DAG mode is fixture-only. A qualifying paired benchmark is retained
  privately by Method Revision with exact committed fixture/blob identity, warmup
  count, per-pair status, equivalent required-gate digests, and remediation rounds;
  the helper executes the fixture and owns every timing and result rather than
  accepting caller-supplied measurements;
  real `concurrent` mode remains forced serial when that activation is missing,
  stale, unverified, or below threshold.
- The primary derives each Execution DAG from current artifacts and declares exact
  repository-relative ownership. The helper validates acyclicity, dependencies,
  ownership overlap, allowed operation classes, risk, and exactly one reconciliation
  node that depends on every worker. Only a Build primary may request authorization;
  uncertain or overlapping nodes serialize.
- Initial automatic concurrency is limited to independent reads and
  profile-declared read-only QA in routine and elevated cycles. Critical cycles
  remain serial. DBSCTR adds no fixed worker cap: all validated ready nodes may run,
  subject to existing OpenCode and operating-system limits.
- The primary alone reconciles concurrent outputs and reruns affected validation
  before dependent gates pass. It resubmits completed worker identities and may
  start the returned reconciliation node only after every dependency is complete.
  A node failure retains partial evidence and uses
  normal gate remediation; it is not silently retried serially. Serial execution
  remains the deterministic fallback before dispatch when validation cannot prove
  safety.

### V3.24 Decision State

- **Fact:** V3.21 telemetry provides aggregate availability and attribution but
  has no phase boundaries, overlap, wait, or critical-path evidence.
- **Fact:** The existing OpenCode task runtime already supports concurrent
  independent operations; no separate workflow engine is required for the first
  slice.
- **Fact:** The configured OpenCode adapter has no universal tool/subagent timing
  callback. V3.24 therefore uses helper-timestamped explicit markers and reports
  unsupported automatic observations as unavailable.
- **Accepted risk:** Detailed local spans retain repository-relative ownership
  paths for 90 days to validate collision safety; path-free aggregates are the
  only span-derived input to review history.
- **Accepted risk:** There is no DBSCTR-specific concurrency cap. Deterministic
  DAG validation limits dispatch to proven-independent ready nodes, while runtime
  and operating-system limits remain authoritative.
- **Unresolved decisions:** None that materially change V3.24 scope, safety,
  interfaces, delivery, or validation.

## Gate Ledger — V3.24 Completion

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Phase-span, critical-path, and Execution DAG language | required | passed | V3.24 specification | - | Primary |
| Behavior | Complete, partial, serial, concurrent, fallback, and activation scenarios | required | passed | V3.24 scenarios and regressions | - | Primary |
| Spec | Private span, CLI report, DAG, benchmark, and retention interfaces | required | passed | README, BACKLOG, helper, and typed adapters | - | Primary |
| Contract | Privacy, attribution, ordering, ownership, failure, and activation invariants | required | passed | V3.24 contract and focused tests | - | Primary |
| Test-driven implementation | Intended failures then focused passing fixtures | required | passed | 157 affected tests passed, 1 skipped | - | Primary |
| Refactor | Minimal dependency-free integration with existing runtime and ledger | required | passed | Compilation, diff checks, reviewer remediation | - | Primary |
| Review/Integrate | Independent safety, privacy, and concurrency review | required | passed | reviewer-openai final no findings | - | Primary |
| Release | Publish a versioned external artifact | not_applicable | not_run | No external release requested | - | User |
| Deploy | Apply managed helper, skills, and adapters locally | required | passed | Targeted chezmoi apply, identity, config, and idempotence checks | - | Primary |
| Operate | Verify profiler and qualifying/fallback execution in a fresh runtime | required | passed | Deployed profile smoke and helper-owned paired benchmark | - | Primary |
| Maintain/Retire | Preserve old records and prune detailed spans after 90 days | required | passed | Compatibility, retention, backup/restore, and cleanup tests | - | Primary |

## Gate Ledger — V3.1 Completion

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Bounded context and language | required | passed | V3.1 specification | - | Primary |
| Behavior | Observable lifecycle scenarios | required | passed | V3.1 scenarios | - | Primary |
| Spec | Interfaces and collision-safe backlog | required | passed | README and BACKLOG | - | Primary |
| Contract | Profile, gate, module, QA, migration invariants | required | passed | V3.1 contracts | - | Primary |
| Test-driven implementation | Failing then passing lifecycle contracts | required | passed | Intended failures; 206 tests | - | Primary |
| Refactor | No stale runtime surfaces or active docs | required | passed | Diff and artifact review | - | Primary |
| Review/Integrate | Integrated diff review | required | passed | Primary review; reviewer-openai no findings | - | Primary |
| Release | Publish a versioned external artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply managed skills and commands locally | required | passed | Chezmoi apply/status | - | Primary |
| Operate | Verify new OpenCode processes load V3.1 | required | passed | Live command and reviewer probes | - | Primary |
| Maintain/Retire | Keep V3.1 maintainable and compatible | required | passed | Compatibility and CI contracts | - | Primary |

## Gate Ledger — V3.2 Completion

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Planned lifecycle vocabulary and roadmap | required | passed | V3.2 specification and roadmap | - | Primary |
| Behavior | Planned, ordered, monotonic transitions | required | passed | V3.2 scenarios | - | Primary |
| Spec | Plan, CLI, schema, and compatibility interfaces | required | passed | README and BACKLOG | - | Primary |
| Contract | Applicability, order, risk, profile, legacy invariants | required | passed | V3.2 contracts | - | Primary |
| Test-driven implementation | Intended failures then passing transitions | required | passed | 23 helper tests; 214 total | - | Primary |
| Refactor | Review findings resolved minimally | required | passed | Profile, JSON, and object-format fixes | - | Primary |
| Review/Integrate | Integrated independent review | required | passed | reviewer-openai: No findings | - | Primary |
| Release | Publish external artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply managed helper and skills locally | required | passed | Chezmoi dry-run/apply | - | Primary |
| Operate | Verify fresh OpenCode processes | required | passed | DBSCTR and Discovery probes | - | Primary |
| Maintain/Retire | Preserve supported cycle compatibility | required | passed | V3.1 and unknown-schema tests | - | Primary |

## Architecture

```mermaid
flowchart TD
    accTitle: DBSCTR lifecycle architecture
    accDescr: OpenCode routes discovery, lifecycle execution, and quality checks through managed skills. Specifications and Git retain durable truth while the local cycle record retains active coordination state.
    U[User intent] -->|Clarify| D[Discovery skill]
    D -->|Persist durable context| S[Normative specifications]
    U -->|Deliver change| B[DBSCTR skill]
    S -->|Profile and behavior| B
    B -->|Select applicable guidance| M[Modules and references]
    B -->|Request scoped evidence| Q[QA skill]
    Q -->|Gate results| G[Gate Ledger]
    B -->|Record active coordination| C[Local Cycle Record]
    G -->|Authorize Gate Commits| R[Feature branch and Git]
    R -->|Draft pull request only| P[Protected base branch]
```

Skills own reasoning and orchestration. Thin commands expose stable entry points.
Project instructions and configured tools remain authoritative. A future harness
adapter must implement these contracts rather than copy OpenCode-specific prompt
mechanics.

**Text Equivalent:** User intent enters Discovery when durable context is
unclear and DBSCTR when delivery is ready. Discovery writes normative
specifications. DBSCTR selects modules, asks QA for evidence, and stores active
coordination only in the local Cycle Record. Passing Gate Ledger evidence permits
feature-branch Gate Commits and a draft pull request; Git remains integration
authority and automation never writes directly to the protected base branch.

```mermaid
sequenceDiagram
    accTitle: Fork-defined incident capture and repair
    accDescr: Persisted failed calls are discovered without writes. The operator forks a session, confirms one incident registration, investigates in that fork, and links one separate DBSCTR fix cycle. Resolution requires completed activation gates.
    participant F as Feature session
    participant O as Operator
    participant I as Incident fork
    participant L as Private ledger
    participant C as Fix cycle
    F-->>L: Persisted failed tool part
    O->>I: Fork session and invoke /incident
    I->>L: Register redacted evidence and diagnostics
    I->>I: RCA or behavior discovery
    I->>C: Link one separate DBSCTR cycle
    C-->>L: Completed deploy and operate evidence
    L-->>I: Resolve incident
```

**Text Equivalent:** OpenCode persistence supplies read-only failed-call signals.
The operator decides which case matters by forking the session and confirming one
Incident registration. The Incident fork owns investigation only. One separate
DBSCTR cycle owns implementation, and the Incident resolves only after its
completed Cycle Record proves every required Deploy and Operate gate passed.

```mermaid
stateDiagram-v2
    accTitle: Incident lifecycle
    accDescr: A registered incident starts open, may enter investigation and fixing, resolves only through verified cycle evidence, or is dismissed. Forget removes evidence independently of lifecycle state.
    [*] --> Open: register fork
    Open --> Investigating: begin RCA or discovery
    Investigating --> Open: defer
    Investigating --> Fixing: link fix cycle
    Open --> Dismissed: non-actionable
    Investigating --> Dismissed: non-actionable
    Fixing --> Resolved: verified activation
    Dismissed --> [*]
    Resolved --> [*]
```

**Text Equivalent:** Registration creates an Open Incident. Investigation may be
deferred back to Open, dismissed as non-actionable, or linked to one fix cycle as
Fixing. Only verified completed activation moves Fixing to Resolved. Forget is a
separate privacy action that removes evidence without deleting the OpenCode fork.

```mermaid
stateDiagram-v2
    accTitle: DBSCTR gate lifecycle
    accDescr: A required gate starts pending, may fail or become unavailable, passes only with evidence, and may reopen when applicability or profile truth tightens. Explicit user exceptions dispose only failed or unavailable evidence.
    [*] --> Pending
    Pending --> Passed: required evidence passes
    Pending --> Failed: authority fails
    Pending --> Unavailable: authority unavailable
    Failed --> Pending: remediation
    Unavailable --> Pending: capability restored
    Failed --> Exception: user-approved disposition
    Unavailable --> Exception: user-approved disposition
    Passed --> Pending: earlier gate or profile reopens
    Exception --> [*]
    Passed --> [*]
```

**Text Equivalent:** Required gates begin pending. Evidence can pass, fail, or be
unavailable. Remediation or restored capability returns a gate to pending; only
the user can dispose failed or unavailable evidence through an explicit
exception. Tightened applicability or profile truth can reopen a passed gate.

```mermaid
sequenceDiagram
    accTitle: Protected Final Push with target reconciliation
    accDescr: DBSCTR compares the feature branch with the protected target, prepares an explicit no-commit merge when the target advanced, requires union validation and a Review/Integrate Gate Commit, resolves the recorded GitHub account, then pushes only the feature branch and creates a draft pull request.
    participant P as Primary
    participant D as DBSCTR helper
    participant C as Credential store
    participant T as Protected target
    participant G as GitHub
    P->>D: Preview target reconciliation
    D->>T: Fetch and compare recorded target
    alt target diverged
        D-->>P: Report exact divergence
        P->>D: Prepare no-commit merge
        P->>P: Resolve explicit conflicts and run union validation
        P->>D: Record Review/Integrate Gate Commit
    else target integrated
        D-->>P: Confirm current target containment
    end
    P->>D: Request Final Push
    D->>D: Revalidate lineage, evidence, branch, and clean state
    D->>C: Resolve recorded GitHub account
    C-->>D: Return process-local token
    D->>G: Fetch, push feature branch, and create draft PR
```

**Text Equivalent:** The primary previews the protected target before delivery.
If it advanced, DBSCTR prepares only a no-commit merge; the primary resolves
explicit conflicts, reruns validation over both change sets, and records the
merge through Review/Integrate. Final Push revalidates lineage, evidence, branch,
and cleanliness, resolves the account recorded by the cycle without changing the
active global account, then uses that process-local credential to fetch, push
only the feature branch, and create a draft pull request. If the target is already
integrated, reconciliation makes no change.

## Visual Evidence

The [timing](features/cycle-swarm-telemetry.md#visual-evidence) and
[V2 History](features/history-v2-projection.md#visual-evidence) tables extend
the boundary, interaction, state, data/trust, schema and dependency evidence.
The linked contracts own their Text Equivalents and update triggers.

The [worker and proof table](#worker-files-and-publication-proof) and linked
contracts extend boundary, interaction, state, schema, data/trust and
dependency evidence. Counts describe limits; no performance claim is made.

The [ordinary launch record and transition tables](features/reviewed-ordinary-launch.md#visual-evidence)
extend the boundary, interaction, state, data/trust and schema evidence below.

| Concern | Decision | Review question | Canonical source | Owner/change trigger |
|---|---|---|---|---|
| Boundary | required: context flowchart | Where do intent, durable truth, evidence, active state, and integration authority live? | Architecture and adapter contracts in this README | Lifecycle owner; authority boundary changes |
| Interaction | required: incident-capture, protected-delivery, and graph-promotion sequences | How do operational evidence, fixes, and one canonical graph reach protected delivery? | Incident, Development Kernel, Final Push, and Graphify Orchestration contracts | Lifecycle owner; incident, gate, graph, or delivery ordering changes |
| State | required: gate and Incident state diagrams | Which gate and Incident transitions are legal? | Gate Ledger and Incident contracts | Lifecycle owner; gate or Incident transition changes |
| Data/trust | required: context flowchart, incident and protected-delivery sequences, and Text Equivalents | Which state or credential is public, source-local private, or external? | Incident, Artifact Lifecycle, Evidence, and Final Push contracts | Lifecycle owner; persistence or trust boundary changes |
| Schema | required: portable Cycle Record locator flowchart and [refresh history table](features/draft-merge-completion.md#consecutive-clean-base-updates) | How do moved records resolve and how do observations bind to frozen source? | Cycle Record Interface and verified merge contract | Lifecycle owner; locator or proof compatibility changes |
| Dependency/deployment | not_applicable: module and deployment dependencies are explicit in the context flowchart and Gate Ledger | - | Module and Completion Gate contracts | Lifecycle owner |
| Quantitative | not_applicable: no architectural decision in this specification depends on a comparative dataset | - | Engineering Profile and evidence records | Lifecycle owner; add a chart only with decision-grade data |

```mermaid
flowchart LR
    accTitle: Portable Cycle Record locator resolution
    accDescr: New schema-4 cycle records resolve a relative locator against either the current cycle worktree or the configured DBSCTR worktree registry. Existing schema-1 through schema-3 records continue resolving their stored absolute paths. Explicit conversion retains an exact schema-3 rollback record until rollback is used.
    R[Cycle Record] -->|Schema 4| L{Locator root}
    L -->|cycle_worktree| C[Current cycle worktree]
    L -->|dbsctr_worktrees| W[Configured worktree registry]
    R -->|Schemas 1 to 3| A[Stored absolute path]
    A -->|Explicit cycle-portabilize| B[Exact schema-3 rollback record]
    B -->|Write schema 4| L
    B -->|Explicit rollback| A
```

**Text Equivalent:** Schema-4 records contain a validated relative locator. A
low-level cycle resolves `.` against its current worktree; a DBSCTR-created cycle
resolves its path beneath `DBSCTR_WORKTREE_ROOT`. Traversal and registry escape
fail closed. Schemas 1 through 3 retain their absolute-path read behavior. The
explicit conversion command saves the exact schema-3 record before writing schema
4, and explicit rollback restores that record and its active pointer.

```mermaid
sequenceDiagram
    accTitle: Feature checks and canonical graph promotion
    accDescr: Selected feature cycles use one managed central Graphify adapter only in disposable worktrees and retain private receipts. Integration closes batch admission, uses the same adapter to update canonical graph artifacts once, records a graph-only commit, and requires separate DVC push evidence before publication when applicable.
    participant F as Feature cycle
    participant D as DBSCTR
    participant B as Integration batch
    participant V as DVC remote
    F->>D: graphify-check at exact HEAD
    D->>D: Disposable worktree and private receipt
    F-->>B: Completed source delivery
    B->>D: batch-finalize
    D->>B: Close admission and commit graphify-out only
    alt DVC metadata changed
        B->>V: Separately approved dvc push
        B->>D: Record evidence for graph commit
    end
    D-->>B: Publication readiness
```

**Text Equivalent:** A selected feature cycle runs the digest-bound managed
central adapter at the exact cycle HEAD in a disposable worktree and retains only private receipt
evidence. Completed sources enter an integration batch. Finalization closes source
admission, runs the same central adapter/version selection once against the integrated source tip, and
commits only canonical `graphify-out/` artifacts. If DVC metadata changed, an
operator separately approves `dvc push` and its evidence must match that graph
commit before batch publication.

Mermaid source and Text Equivalents are maintained with this README. The
`dbsctr_v3_lifecycle` owner reviews them whenever routing, gate state, persistence,
trust, or protected-delivery contracts change and checks non-trivial rendering in
the GitHub pull request.

V3.35 changes documentation authority and archive paths, not lifecycle topology,
gate state transitions, or protected-delivery ordering. The existing boundary,
state, trust, and interaction views therefore remain current; another diagram
would duplicate the contracts above rather than answer a new review question.

## Engineering Profile Shape

New or materially revised contexts store stable defaults in
`docs/specs/<context>/PROFILE.md`; the context README retains domain behavior,
Gate Ledgers, and cycle overrides. Existing README-bound profiles remain valid
until deliberate migration, and active Cycle Records continue using their
recorded profile path. The separate profile contains this compact shape:

```markdown
# <Context> Engineering Profile

### Defaults
| Field | Value |
|---|---|
| Deliverable | library, CLI, application, service, pipeline, ML system, IaC, docs/config |
| Languages/frameworks | project values |
| Modules | selected module names |
| Runtime/platform support | supported versions and environments |
| Public compatibility | API/schema/CLI/data compatibility policy |
| Trust/data classification | boundaries and sensitivity |
| Operational owner | accountable owner or not applicable |

```

## Module Layout

```text
dot_agents/skills/dbsctr/
  SKILL.md
  modules/
    python.md
    security.md
    data.md
    cloud.md
    ml.md
    analytics.md
    web.md
  references/
    data.md
    cloud.md
    ml.md
    analytics.md
    python.md
    semantic-audit.md
    web.md
```

Each module contains applicability, Engineering Profile extensions, vocabulary,
required outcomes, conditional controls, validation capabilities, and
delivery/operations/retirement obligations. References contain non-normative
tool and provider examples and load only when useful.

## Interfaces

| Interface | Purpose | Behaviors |
|---|---|---|
| `dot_agents/skills/discovery/SKILL.md` | V3 intent discovery and Engineering Profile creation | Engineering Profile, OpenCode-native state |
| `docs/initiatives/<slug>/MANIFEST.json` | Durable multi-context intent, coverage, dependencies, slices, and release groups | Initiative Discovery authority across compaction |
| `dbsctrctl initiative-check` / `initiative-receipt` | Validate total coverage and bind one ready slice to a canonical digest | Deterministic readiness; no transcript or runtime identity |
| `dbsctr_initiative_launch` | Exact approval and capability-probed Build fork/fallback | User-approved digest-bound promotion only |
| `dot_agents/skills/dbsctr/SKILL.md` | V3 development kernel and completion-gate orchestration | Development and completion, progressive modules |
| `dot_agents/skills/dbsctr/modules/*.md` | Language, domain, and risk extensions | Progressive modules |
| `dot_agents/skills/dbsctr/references/*.md` | Optional non-normative examples | Keep examples non-normative |
| `docs/specs/<context>/PRODUCT.md` | Conditional durable Product Intent | Product-facing users, outcomes, journeys, constraints, and obligations |
| `dot_agents/skills/qa/SKILL.md` | Scoped/full QA plus optional capability coverage | Capability-aware QA |
| `private_dot_config/opencode/commands/{discovery,dbsctr,qa}.md` | Stable public command surfaces | Public commands |
| `private_dot_config/opencode/commands/{dbsctr-gpt,dbsctr-claude}.md` | Exact provider-affine lifecycle entry | Atomically bind primary and model |
| `dot_agents/skills/dbsctr/references/{openai,anthropic}.md` | Conditional current provider guidance | Provider-native execution without core duplication |
| `dot_agents/skills/dbsctr-review/SKILL.md` | Private lifecycle observability review protocol | V3.11 review scenarios |
| `private_dot_config/opencode/commands/dbsctr-review.md` | Stable review command surface | V3.11 review scenarios |
| `dot_agents/skills/dbsctr-incident/SKILL.md` | Fork-defined Incident registration, diagnosis, routing, and closure protocol | V3.39 Incident scenarios |
| `private_dot_config/opencode/commands/incident.md` | Stable Incident command surface | V3.39 Incident scenarios |
| `private_dot_config/opencode/tools/dbsctr.ts` | Typed scan and completion adapters | Bounded read and permissioned private-state write |
| `dbsctr_phase_span` | Record helper-timestamped explicit span boundaries | Private detail plus path-free compact profile |
| `dbsctr_execution_dag` | Validate read/read-only-QA dependencies, ownership, risk, and activation | Concurrent authorization or deterministic serial fallback; no dispatch |
| `dbsctr_execution_benchmark` | Retain paired fixture timing and quality evidence | Method-bound activation only after the configured threshold passes |
| `dbsctrctl graphify-check` | Run a selected adapter in a disposable worktree and retain a private receipt | Feature-cycle graph evidence without canonical output mutation |
| `dbsctrctl batch-finalize` | Close source admission and commit canonical graph output once | Integration-owned Graph Promotion |
| `dbsctrctl batch-record-dvc-push` | Bind separately approved DVC evidence to the graph commit | Publication readiness for DVC-relevant promotion |
| `.chezmoitemplates/agent-activation.md` | Shared operator-controlled skill activation | Keep lifecycle methods with their skill owners |
| `docs/_archive/opencode/skills/v2/**` | Non-deployed V2 source history | Preserve V2 as source history only |
| `.chezmoiremove` | Remove deployed V2 skills and commands | Version migration |
| `tests/test_dbsctr_lifecycle.py` | Deterministic lifecycle and migration contracts | All static contracts |
| `.github/workflows/test.yml` | Run contract tests when lifecycle sources change | Integration validation |

## OpenCode Execution Interfaces

- `/discovery $ARGUMENTS` loads `discovery` and creates or updates the matching
  artifacts after no unresolved question can materially change implementation.
- `/dbsctr $ARGUMENTS` loads `dbsctr`, verifies the Engineering Profile, creates
  actionable todos, and evaluates completion gates. Cycle state and safe Git
  actions use `dbsctrctl`.
- `/qa $ARGUMENTS` loads `qa`; DBSCTR supplies affected scope and required
  capabilities, while an explicit user request may run a full audit.
- `/dbsctr-review $ARGUMENTS` loads `dbsctr-review`, inventories every unreviewed
  Incident and candidate, reports registered Incidents before unclaimed Signals
  and ranked findings, and marks exact candidates reviewed only after
  permission-gated sanitized report persistence succeeds.
- `/incident $ARGUMENTS` loads `dbsctr-incident`, requires the invoking session to
  be a fork, confirms bounded registration input, and routes investigation without
  implementing the fix in that fork.
- Plan remains read-only and produces a Build Handoff. Build verifies freshness,
  owns integration, and alone invokes safe Gate Commit or Final Push operations.

## Contracts And Invariants

### Engineering Profile Contract

- **Pre:** Discovery can name the bounded context or continues interviewing.
- **Pre:** Existing project instructions, specs, ADRs, manifests, CI, and
  configured validation have been inspected.
- **Post:** Defaults record deliverable, languages/frameworks, modules,
  runtime/platform support, compatibility, trust/data classification, and owner.
- **Post:** New or materially revised contexts store defaults in `PROFILE.md`;
  legacy and active cycles retain their recorded README path.
- **Post:** Current-cycle overrides record risk, delivery intent, affected scope,
  and only values that differ from defaults.
- **Invariant:** Missing information that changes gate applicability prevents a
  profile from being declared ready.
- **Invariant:** Stable defaults are updated once rather than copied into every
  cycle.

### Risk Contract

- `routine`: localized and reversible, with no material public compatibility,
  sensitive-data, production, security-boundary, money, or safety impact.
- `elevated`: affects a public interface, migration, external integration,
  production deployment, sensitive data, material performance/reliability, or a
  security boundary.
- `critical`: can cause irreversible loss, broad outage, regulated exposure,
  authentication/authorization failure, material financial impact, or safety
  harm.
- **Invariant:** Risk may be raised by new evidence but never lowered silently.
- **Invariant:** Critical work requires explicit rollback/recovery and executable
  evidence. Independent review applies only when selected provider guidance or
  explicit Project Policy requires it; the core does not invent a human reviewer.

### Gate Ledger Contract

- **Pre:** Every Development Kernel and completion gate is enumerated.
- **Post:** Each gate records capability, applicability, result, authority or
  evidence, and owner.
- Applicability is exactly `required` or `not_applicable`; the latter requires a
  reason tied to the Engineering Profile and has result `not_run`.
- Result is exactly `pending`, `passed`, `failed`, `unavailable`, or `not_run`.
- A Gate Exception is `deferred` or `accepted_risk` and requires explicit user
  approval, rationale, owner, and expiry or review condition.
- **Invariant:** A required gate with missing or failed evidence blocks lifecycle
  completion unless an approved Gate Exception disposes it.
- **Invariant:** No gate is omitted because its preferred tool is unavailable.
- A missing Capability Authority is represented as an `unavailable` Gate Result
  with evidence; `pending` never qualifies for a Gate Exception.

### Graphify Orchestration Contract

- Applicability plans allow exactly `profile`, `gates`, and optional `graphify`;
  Graphify requires exactly one bounded `version`. The helper binds it to the
  exact managed central adapter SHA-256 when the cycle starts and retains a
  private mode-`0700` content-addressed execution snapshot for upgrade-safe recovery.
- A selected cycle cannot remove or change Graphify. Adding a previously absent
  selection requires a committed Engineering Profile change.
- `graphify-check` executes without a shell in a disposable detached worktree at
  exact HEAD. Its private mode-`0600` receipt binds invocation, HEAD, profile and
  central adapter digest, report, manifest, output digests, and non-negative cache counters.
- Selecting a version authorizes the managed adapter for bounded local extraction,
  not publication. It strips secret-like environment names, supplies mode/version,
  validates local project and DVC boundaries, and is killed as a process group on
  timeout. It must not pull/push DVC, push Git, publish, call providers, or deploy.
- A missing worktree graph first uses offline DVC checkout. If its local object is
  unavailable, only an owner-controlled primary-worktree graph whose size and MD5
  exactly match the committed `graph.json.dvc` pointer may seed the disposable check.
- Target repositories provide committed source, local `.dvc/config`, and canonical
  `graphify-out/` only. Repository adapter paths and executable blobs are invalid;
  private lifecycle state may retain the selected central executable by digest.
- Final Push rejects selected cycles whose receipt is absent, altered, or stale.
- Batch schema `2` keeps schema `1` readable, requires identical source
  selections, and rejects new sources after finalization.
- Finalization snapshots canonical `graphify-out/` and the Git index before mutation;
  every failed update, validation, staging, or contamination check restores both.
- `batch-finalize` is the only lifecycle operation that updates canonical
  `graphify-out/`; its commit has the integrated source tip as sole parent and
  changes no path outside `graphify-out/`.
- DVC-relevant promotion requires separately approved push evidence bound to the
  current graph commit before `batch-publish`; planning or finalization does not
  authorize the external write.
- Fixed-commit audit verifies receipt and report identities. Freshness extends
  only through graph-only descendants and tree-neutral merges; source-changing
  descendants remain stale.

### Artifact Lifecycle Contract

- Every cycle has one BACKLOG item before implementation and updates its state as
  work progresses.
- README and CHANGELOG each receive an Artifact Review before completion.
- Cycle Record schema compatibility retains the internal `BACKLOG` artifact-review
  key until an explicit state migration; it is a no-file compatibility slot and
  does not authorize reading PM tickets or a deleted backlog table.
- Applicable Product Intent is reviewed when affected; it is not a fourth
  universal lifecycle artifact and does not alter the helper's fixed reviews.
- README changes only when durable truth changes; a no-change review is valid.
- Completed backlog work moves to a concise Completed section with date and commit.
- Every completed cycle receives one compact CHANGELOG entry with outcome,
  evidence, exceptions, commits, deployment, and intended Final Push target.
- The actual Final Push result is written to the local Cycle Record and final
  response because it cannot truthfully appear in a commit made before that push.
- Active Cycle Records stay beneath `.git/dbsctr/`. Schema-4 location fields are
  portable across configured registry moves, but Cycle Records are still local
  operational state rather than durable repository authority.

### Visual Specification Contract

- Normative Specifications are bounded-context READMEs, Product Intent,
  feature/decision specifications, and specification templates. BACKLOG,
  CHANGELOG, ROADMAP, and machine plan files are excluded.
- Every Normative Specification has a Visual Evidence Plan classifying boundary,
  interaction, state, data/trust, schema, dependency/deployment, and quantitative
  concerns as a required named type or reasoned `not_applicable`.
- A required visual answers one review question, names its scope, uses meaningful
  directional labels, and has an adjacent Text Equivalent.
- Mermaid source includes `accTitle` and `accDescr`; essential meaning never
  depends on rendering, spatial position, or color alone.
- A quantitative chart is required only when comparative data controls a
  decision. Its adjacent table records values, units, period, source,
  denominator, and uncertainty or assumptions.
- Every visual names canonical source, owner, and change trigger. Represented
  facts and visual evidence change in the same pull request.
- Non-trivial Mermaid is checked in the rendered GitHub pull request. Missing or
  broken rendering cannot be claimed as passing visual evidence.
- Decorative visuals, single-value charts, copied dependency graphs, and schema
  duplication are prohibited; reasoned `not_applicable` is preferred.

### Readiness And Scaling Contract

- Discovery is ready when no unresolved question can materially change scope,
  behavior, interfaces, safety, delivery, or validation; percentages are
  descriptive only.
- Routine work may compress adjacent phase artifacts when existing durable
  context plus focused regression evidence covers them.
- Elevated work records explicit behavior, contracts, compatibility/recovery,
  and structured gate evidence where applicable.
- Critical work additionally requires explicit threat, recovery, staged-delivery,
  and operational acceptance evidence. Provider overlays or Project Policy may
  add bounded independent review without making it universal.

### Development Kernel Contract

- Domain, Behavior, Spec, Contract, Test-driven implementation, and Refactor retain
  their dependency order for non-trivial behavior changes; validated independent
  operations within ready concerns may overlap without allowing a dependent gate
  to pass early.
- Tests or equivalent failing evidence precede implementation where a harness can
  express the behavior; exceptions are recorded rather than fabricated.
- Refactor begins only after affected behavior passes.
- Evidence checkpoints and coherent Gate Commits are mandatory when a gate
  changes files; gates with no changes create no commit.
- Direct and delegated changes receive final orchestrator review and affected-
  scope validation.

### Completion Gate Contract

- **Review/Integrate:** always evaluate diff coherence, scenario/contract
  traceability, migration impact, and configured CI requirements.
- **Release:** required only when producing or publishing a releasable artifact;
  records version, notes, compatibility, artifact identity, and approvals.
- **Deploy:** required only for delivery to an environment; records preview,
  migration order, health verification, rollback, and authorization.
- **Operate:** required for running systems; records ownership, health signals,
  logs/metrics/traces as applicable, alerts, incident path, and post-deploy check.
- **Maintain/Retire:** required for supported public or long-lived systems;
  records runtime/dependency EOL, vulnerability intake, deprecation, migration,
  retention, and decommission obligations.
- **Invariant:** planning a release or deployment does not authorize its external
  execution.

### QA Capability Contract

- **Pre:** QA receives mode, affected scope, configured Toolchain Profile, and
  optional Engineering Profile requirements.
- **Post:** Configured authorities run as today for V2-compatible calls without
  capability requirements.
- **Post:** V3 calls classify each applicable requirement as evidenced, missing,
  unavailable, failed, deferred, or accepted risk.
- **Invariant:** QA does not install tools or invent a pass from next-best
  evidence.
- **Invariant:** One project-selected authority gates each concern.
- **Invariant:** Unrelated pre-existing findings do not fail scoped work.

### Module Contract

- A module declares applicability triggers and Engineering Profile extensions.
- Normative guidance uses only REQUIRED, CONDITIONAL, PROJECT POLICY, or EXAMPLE.
- REQUIRED describes an outcome universal to the module's applicable context.
- CONDITIONAL names the exact risk or product-shape trigger.
- PROJECT POLICY cites the project artifact that makes a choice authoritative.
- EXAMPLE cannot gate a cycle.
- Provider/tool details and worked examples live in `references/` unless needed to
  state a concise interoperability contract.
- Numeric thresholds and budgets come from requirements, baselines, regulation,
  or ADRs; illustrative values remain examples.
- Future language/framework modules can extend phases and gates but cannot reorder
  or weaken the Development Kernel, safety boundaries, or evidence statuses.

### Python Module Contract

- Detect Python from the Engineering Profile, Python source, or standard project
  metadata; do not load it for unrelated repositories.
- Use project-selected tools first and prescribe no universal package manager,
  formatter, linter, test framework, or type checker.
- Cover runtime support, isolated/reproducible environments, dependency groups
  and lock authority, formatting/linting, typing, tests, security, packaging, CI,
  release, operations, and deprecation when applicable.
- Libraries use compatible runtime dependency ranges; applications may require
  exact deployment locks.
- Supported runtime claims are checked against CI evidence, including the oldest
  and newest supported stable Python where practical.
- Coverage is evidence, not a universal correctness threshold.

### Security Module Contract

- Baseline trust-boundary, secret, dependency, and unsafe-input considerations
  remain in the core.
- Load the Security module for elevated or critical security/data impact.
- Select controls by threat, impact, regulation, and project policy rather than a
  universal scanner list.
- Accepted security risk always has an owner and expiry/review condition.

### Migration Contract

- Unversioned `discovery` and `dbsctr` source paths become V3 in place.
- V1 content is removed with explicit user authorization.
- V2 source moves under `docs/_archive/opencode/skills/v2/`, which is already
  excluded from chezmoi deployment through the repository's `docs/` rule.
- Versioned command sources and deployed V2 skills/commands are removed.
- Public `/discovery`, `/dbsctr`, and `/qa` commands remain thin and inherit the
  selected primary.
- Active specs and tests describe V3; historical changelog evidence may retain
  versioned names when clearly historical.

### OpenCode Adapter Contract

- Global routing selects unversioned V3 skills by default.
- Discovery and DBSCTR use OpenCode todos for current state and specs/Git for
  durable state.
- Plan performs no writes and ends with a Build Handoff.
- Write subagents receive non-overlapping ownership and never stage, commit,
  deploy, publish, or write outside approved paths.
- The primary reviews every Builder patch and owns integration and validation.
- No plugin is introduced until measured workflow failures justify it.
- The loaded Method Revision and active cycle are reported at DBSCTR entry.
- Raw Git writes remain permission-gated; narrowly allowed `dbsctrctl` actions
  perform deterministic checks before commit or push.
- Global `dbsctr_begin` permission is `ask`; Plan and reviewer agents deny it and
  selected Build agents allow it. `dbsctr_status` and `dbsctr_audit` remain allowed
  read-only tools.
- `dbsctr_begin` calls OpenCode `context.ask` once before any `beginCycle` helper
  execution. Denial or cancellation performs no fetch, branch, worktree, Cycle
  Record, or Herdr launch. `launch` defaults to `false`.
- `dbsctrctl cleanup*` and destructive Herdr commands ask explicitly; normal
  `herdr agent start` remains unchanged.

### Cycle Record Interface

`dbsctrctl` stores JSON beneath `.git/dbsctr/` with `method_revision`, independent
`schema_version`, `cycle_id`, `context`, `risk`, `delivery_intent`, committed
Engineering Profile identity, applicability plan, Git baseline, current state,
gates, Evidence Envelopes, Artifact Reviews, and created commits. Commands are `begin`, `start`,
`status`, `audit`, `review-artifact`, `set-applicability`, `set-gate`,
user-confirmed `approve-exception`, `record-dvc-push`, `record-evidence`, `raise-risk`,
`update-plan`, `cycle-portabilize`, `check artifacts`, `gate-commit`, `final-push`, and `cleanup`.
`update-plan` rebinds a committed profile using an equal or stricter plan. It
may recover unrecorded first-parent commits only when each changes exactly that
Engineering Profile; every other unrecorded commit fails closed.
`gate-commit --gates ...` binds each commit to completed gates.

New cycles require `start --plan PATH`, where `-` reads JSON from stdin. The plan
names `docs/specs/<context>/README.md` and defines every gate as `required` or
reasoned `not_applicable`. The helper records the profile's committed Git blob.
Kernel gates and Review/Integrate are always required; release and deploy intents
require their matching completion gates.

For schema version `1`, a gate passes only after every predecessor is disposed.
Failures and unavailable authorities remain recordable out of order. Risk may
only rise through `raise-risk --plan`; its plan may tighten
`not_applicable` to `required` but cannot loosen applicability. Tightening or
reopening an earlier gate invalidates later passed gates. Schema-less V3.1 records
continue under legacy transitions and are never migrated implicitly.
Gate Commit and Final Push verify that the current profile blob still matches the
record; a committed profile change requires `update-plan` or `raise-risk` first.

Schema version `2`, shared by Method Revisions `3.3` through `3.7`, stores records beneath
`<git-common-dir>/dbsctr/cycles/`. Each worktree owns one pointer beneath
`worktrees/<worktree-id>/active`, so linked worktrees can run independent cycles
while cycle IDs remain globally unique. Records include worktree path, Git
directory, branch, base commit, creation authority, upstream, and lock identity.
schema-less/schema-1/schema-2 records remain readable without implicit rewriting.
Method Revision `3.8` creates schema version `3` records with an Evidence Envelope
collection; old records retain their original transition and evidence semantics.
Method Revisions through `3.28` retain their recorded schema-3 or schema-4
semantics. Method Revision `3.30` continues to create schema-version `5` records
and the helper uses one `CURRENT_METHOD_REVISION = "3.30"` constant. Older method
revisions remain readable; coordinator authority is separate private custody and
does not silently enroll historical records.

Schema version `4` removes persisted machine paths from new portable records.
DBSCTR-created worktrees store a traversal-safe path relative to
`DBSCTR_WORKTREE_ROOT`; low-level cycles store `.` relative to the current cycle
worktree. Worktree identity derives from repository history identity and branch,
Git administration paths are derived, source checkout identity resolves through
Git's primary worktree, and OpenCode runtime paths are relative to the cycle or
primary worktree. State roots resolve in order from explicit command input,
`DBSCTR_STATE_ROOT` or `DBSCTR_WORKTREE_ROOT`, `DOTFILES_AI_STATE_ROOT`, XDG state,
then native home-directory defaults. OpenCode data follows `XDG_DATA_HOME`.
Traversal, registry escape, and identity drift fail closed.

Schema version `5` adds `runtime.adapters` with strict harness, revision,
availability, opaque identity, and portable-locator validation. New records begin
with an empty adapter map. OpenCode attachment dual-writes an exact generic
adapter and the legacy `runtime.opencode` compatibility branch. Schemas 3 and 4
remain readable and `cycle-portabilize` remains schema 3 to schema 4 only. Native
Codex identity remains outside this lifecycle slice. New schema-5 Begin records
bind the canonical `primary_worktree` source locator to the initiating checkout's
stable repository-and-branch worktree identity, so a linked source checkout is
accepted while unrelated linked worktrees fail closed. Existing records without
that identity retain Git-primary-worktree resolution without implicit migration.

Schemas `1` through `3` remain readable without implicit rewriting.
`cycle-portabilize --cycle-id ID` converts only a named active schema-3 cycle
whose worktree is inside the configured registry and whose worktree, branch,
source, and runtime paths can be proven. It retains an exact local schema-3
rollback record. `--rollback` restores that record and its active pointer, then
consumes the rollback file. Arbitrary custom worktree roots continue creating
schema-3 records unless the root is explicitly configured, because an unnamed
root cannot be rebound safely after relocation.

Final Push acquires a nonblocking lock derived from push URL and upstream before
readiness evaluation and holds it through push verification and completion.
Contention fails without waiting or mutating cycle state. Completion removes only
the current worktree pointer and retains the completed common record.
Under that lock, Final Push refreshes the recorded feature and protected base
branches and rejects unsafe advancement before changing cycle state or pushing.
Reconciliation and renewed validation remain explicit; conflicts are never
resolved automatically.

`dbsctrctl reconcile-target` moves that explicit reconciliation into the helper.
Preview fetches and reports target state without changing the worktree. Prepare
requires a clean active cycle whose recorded Gate Commits and recovered
profile-only commits exactly form the first-parent lineage from its baseline,
then starts a no-commit merge of the
fetched target. It returns bounded repository-relative staged and conflict paths.
The primary resolves conflicts, reruns affected validation, and records the merge
through the normal Review/Integrate Gate Commit; the helper never chooses content
or bypasses evidence. Later Gate Commits remain deliverable only when the current
review point and all required evidence descend from the reconciliation merge.
Repeated target advancement may repeat this process.

Method Revision `3.4` adds `dbsctrctl begin` as the normal write-cycle entry.
It accepts the same context, risk, delivery intent, protected base branch, and
plan as `start`, refreshes the configured upstream, rejects unknown ahead commits, creates
`dbsctr/<context>/<cycle-id>` from that upstream beneath the DBSCTR state root,
sets the delivery upstream, starts the cycle, and returns a JSON OpenCode handoff.
Dirty source-worktree files are neither copied nor changed. `start` remains the
low-level command for an already prepared clean worktree.

`dbsctrctl cleanup --cycle-id ID` retains successful worktrees for 24 hours by
default. Cleanup must run from another worktree and requires a completed record,
a clean cycle worktree, and proof that every cycle commit is contained in the
delivery target. `--now` waives only the retention delay. Failed, active, dirty,
missing-target, or current worktrees are never removed.
For schema-3 and schema-4 cycles, cleanup parks evidence with retryable state, removes it, and
then removes the retained Cycle Record. Schema-less/schema-1/schema-2 cleanup
continues retaining records.

Method Revision `3.5` exposes typed OpenCode tools `dbsctr_status` and
`dbsctr_begin`. They invoke the dependency-free helper with an argument vector in
the active worktree; they do not implement lifecycle transitions independently.
`dbsctr_begin` returns the authoritative handoff and, when explicitly enabled in
a Herdr pane, asks Herdr to start OpenCode in the new cycle worktree. Cycle
creation remains successful and visible when optional Herdr launch fails.
Its description directs protected-base merge delivery to `draft_pr`; ordinary
typed begin preserves an optional explicit base while Initiative launch binds the
target repository's default branch. The helper remains authoritative for intent
normalization and canonical repository derivation.

Herdr is an execution/visibility plane only. It never approves gates, interprets
agent status as evidence, commits, pushes, or removes worktrees. Chezmoi manages
stable `~/.config/herdr/config.toml` preferences with pane history disabled.
Herdr owns its generated OpenCode integration, sockets, sessions, logs, plugin
registry, and worktrees; those runtime files are not templated by chezmoi.

Method Revision `3.6` adds a report-only Lifecycle Reconciliation Audit. The
typed `dbsctr_audit` tool or `dbsctrctl audit --commit REF --json` resolves one Git commit,
inventories bounded-context README/CHANGELOG pairs and canonical context tickets, checks
recorded Graphify freshness, and reports the current dirty overlay as excluded.
It reads committed blobs, never the overlay, and performs no mutation.

V3.25 extends that same report-only fixed-commit inventory with canonical backlog
structure findings for every discovered lifecycle context. It does not add a new
command, write path, semantic prose classifier, or completion gate.

After deterministic inventory, DBSCTR may trace artifact claims to authoritative
source and classify confirmed drift, stale evidence, missing artifacts, authority
conflicts, historical-but-unlabelled content, and unverified claims. This audit
does not duplicate `/qa`: QA executes configured quality authorities, while the
lifecycle audit reconciles specifications, profiles, backlogs, changelogs,
decisions, tests, and implementation claims. A request to update or reconcile
findings starts explicit context-scoped DBSCTR cycles; audit alone never rewrites
semantic truth, archives files, executes external systems, commits, or pushes.

Method Revision `3.7` adds `dbsctrctl inspect` and typed `dbsctr_inspect` as
read-only, argument-vector adapters over one resolved Git commit. Inspection
never reads worktree content, mutates Git state, follows filesystem symlinks, or
silently emits binary, oversized, traversal-selected, or unbounded content.

### V3.7 Fixed-Commit Inspection Contract

- `dbsctrctl inspect --commit REF --action ACTION --json` and typed
  `dbsctr_inspect` expose `read`, `tree`, `search`, and `object` actions.
- A supplied ref resolves once to one immutable object ID; every result reports
  that identity and reads Git objects rather than the filesystem overlay. Git
  replacement objects are disabled so mutable replacement refs cannot alter the
  content represented by the reported identity.
- Absolute paths, `..`, traversal, repository escape, invalid object types,
  shell interpolation, checkout, fetch, and index/worktree mutation are rejected.
- Search and output have caller limits and hard caps. Truncation is explicit and
  continuable; binary content is identified rather than emitted as unbounded text.
- Dirty overlay remains visible as excluded context and cannot affect a result.
  Both sides of a rename are counted; retained paths are capped at 100 and 64
  KiB with total and truncation metadata.
- Project Policy limits are: paths 4,096 bytes; queries 256 bytes; blobs 4 MiB;
  read pages 32 KiB by default and 64 KiB maximum; tree pages 50 entries by
  default and 100 maximum; search pages 25 matches by default and 100 maximum;
  excerpts 1 KiB by default and 2 KiB maximum; serialized responses 128 KiB.
- Continuations are byte offsets for reads and deterministic numeric cursors for
  tree/search pages. Binary reads return metadata without content; oversized
  reads are rejected before content retrieval; search treats its query literally
  and skips binary/oversized blobs.
- Text pages and excerpts preserve UTF-8 boundaries while enforcing byte limits;
  offsets inside a multibyte character are rejected. Git stdout is streamed and
  stderr is drained independently so bounded reads cannot deadlock on diagnostics.

Method Revision `3.8` adds
`dbsctrctl record-evidence GATE --authority NAME [--path FILE ...] -- PROGRAM ...`.
The command asks before nested authority execution. It executes an
argument vector without a shell, closes stdin, inherits but never serializes the
process environment, applies a 600-second default/hard timeout and 1
MiB raw-output cap, and terminates the whole process group on timeout or overflow.

### V3.8 Evidence Envelope Contract

- Cycle Records retain evidence metadata; sanitized large output resides in
  hash-addressed sidecars beneath
  `<git-common-dir>/dbsctr/evidence/<cycle-id>/<sha256>`.
- Metadata records evidence ID, cycle, gate, authority, sanitized argument
  vector, resolved HEAD, timestamps, result, digest when safe, observed byte
  count/lower-bound status, truncation, generated summary, an empty URL list, and
  explicit `sidecar`, `withheld`, or `no_content` disposition. URL retention waits
  for a future committed canonical allowlist policy.
- Evidence never records inherited environment, environment values, stdin, shell
  expansion results, resolved `op://` values, or secret-bearing URLs.
- Known secret forms are redacted before persistence. Summaries and URLs pass the
  same conservative classifier; URL userinfo, query, fragment, internal hosts,
  paths, account identifiers, and personal data are removed unless Project
  Policy explicitly marks a canonical value non-sensitive. Output that cannot be
  classified safely is withheld; only byte count, result, and withheld status
  remain because a raw digest can disclose low-entropy secrets by verification.
- Arbitrary UTF-8 is unclassified by default. Sidecars retain at most 256 KiB and
  only strict allowlisted evidence summaries such as `ok` or numeric test-result
  lines; everything else is withheld without a digest.
- Persisted invocation keeps a safe executable basename and option names while
  redacting positional values, scripts, paths, combined option values, short
  option payloads, URLs, and suspected credentials. Application secrets belong
  in the inherited environment supplied by the project-owned wrapper, never argv.
- Evidence is recorded under a per-cycle lock and binds explicit intended paths
  to their Git blob identities plus pre-commit HEAD. Gate Commit revalidates both
  worktree and staged-index identities before binding the evidence to its commit.
  Gates with no changed files require evidence at Final Push HEAD. Sidecar
  identity, owner, mode, size, and digest are revalidated before commit and push.
- New schema-3 gates reference stored Evidence IDs rather than arbitrary evidence
  text. Schema-less/schema-1/schema-2 records remain readable and completable.
- Evidence and completed Cycle Records share retention. Only explicit,
  permission-gated cleanup removes both; there is no automatic expiry.
- DBSCTR never retrieves project secrets. A project authority may use a
  project-owned 1Password wrapper. Conditional Python guidance may use committed
  `op://` templates, `op run`, grouped lazy Pydantic Settings, and `SecretStr`,
  unwrapping only at client trust boundaries. Tests use fake environment values,
  not real 1Password data. Required credential files use restrictive permissions,
  validation, cleanup, and documented residual exposure.
- Approved private local repositories may inform implementation research but are
  not public artifacts, distributable examples, or automatic project authority.

Method Revision `3.9` adds the semantic reconciliation protocol loaded by the
DBSCTR skill after deterministic `dbsctr_audit`. It uses `dbsctr_inspect` against
the already resolved commit and changes no helper transition or serialized
schema.

### V3.9 Semantic Reconciliation Contract

- Semantic reconciliation uses one V3.7-resolved commit and V3.8 metadata without
  exposing withheld content.
- Findings are confirmed drift, stale evidence, missing artifact, authority
  conflict, historical-but-unlabelled content, unverified claim, consistent, or
  out of scope.
- Every material claim receives one report-local ID, exact committed claim and
  evidence locations, authority level, relation, severity, confidence,
  rationale, uncertainty, and a separately approvable remediation-cycle scope.
- Classification uses deterministic precedence: out of scope, missing artifact,
  authority conflict, historical-but-unlabelled content, stale evidence,
  confirmed drift, consistent, then unverified claim. The first matching rule
  wins so classifications remain exclusive.
- Absence of contradiction is not consistency; missing proof is an unverified
  claim. Severity expresses impact independently from confidence.
- Source and project policy outrank graph inference and approved private local
  references. Uncertainty stays explicit.
- Authority order is explicit user intent and project policy/contracts/decisions;
  authoritative implementation/tests/schemas/manifests/configured CI; valid
  commit-bound Evidence Envelope metadata; lifecycle claims under review; then
  graph/private-reference hints. Equal-level unresolved disagreement is an
  authority conflict.
- Private local references require explicit authorization and a pinned commit.
  A separate helper inspection rooted in that repository uses bounded Git-object
  actions and excludes its overlay. Reports omit private machine paths and mark
  the reference `public=false` and `authoritative=false`; durable public artifacts
  do not copy private content.
- Reports identify mode, resolved commit, excluded overlay, contexts, counts by
  classification/severity, unchanged `inventory_findings`, complete semantic
  claim findings, and approved-reference metadata. Deterministic inventory
  findings remain separate from semantic ones.
- The audit remains report-only and distinct from `/qa full`. It never rewrites,
  changes status, commits, deploys, or cleans up; every remediation starts a
  separately approved context-scoped DBSCTR cycle.

Method Revision `3.10` adds conditional Product Intent discovery and Web/UI
module routing without changing Cycle Record schema or public commands.

### V3.10 Product Intent And Web/UI Contract

- Product-facing contexts may own `docs/specs/<context>/PRODUCT.md`, referenced
  by the Engineering Profile. It records users/stakeholders, problem and desired
  outcomes, non-goals, core journeys, success evidence, product constraints,
  accessibility, privacy/trust, compatibility, and retirement obligations.
- Product Intent stores durable outcomes rather than current cycle status,
  implementation design, or speculative feature lists. Existing authoritative
  product artifacts may satisfy the contract without duplication.
- Libraries, infrastructure, and internal tooling do not receive synthetic
  Product Intent unless their Engineering Profile establishes product-facing
  behavior.
- Browser UI, product-facing web flows, or frontend component work load the
  Web/UI module. WCAG 2.2 AA is the default accessibility target unless stronger
  Project Policy applies.
- Applicable evidence covers keyboard, focus, semantics, contrast, zoom/reflow,
  errors, and reduced motion. Visual evidence never replaces semantic or
  accessibility checks.
- Applicable WCAG 2.2 outcomes also include unobscured focus, non-drag
  alternatives, target sizing, consistent help, redundant-entry reduction, and
  accessible authentication. Automated tools alone never prove conformance.
- Existing project frameworks and authorities take precedence. Playwright and
  Flowbite Pro are non-normative references.
- MCP configuration is project-local and explicitly applicable; DBSCTR never
  creates or modifies user-global, machine-global, or unrelated-project MCP
  configuration. MCP output remains a hint verified against project source.

### Git Lifecycle Contract

- At cycle start, record HEAD, branch, upstream, worktree status, and any commits
  already ahead of upstream.
- After a gate or small adjacent gate group passes, inspect status/diff/log, run
  affected QA, stage only intended files, and create one coherent Gate Commit.
- Never commit secrets, unrelated changes, generated drift, or a knowingly
  failing required state.
- The primary alone stages, commits, and pushes; subagents never do.
- After all required gates pass, ensure the worktree is clean and perform one
  normal Final Push to the recorded upstream without another confirmation. The
  user's standing DBSCTR policy authorizes that normal push.
- Stop before push when there is no upstream, HEAD is detached, pre-cycle ahead
  commits would be included, force would be required, the destination changed,
  required evidence failed, or repository policy requires another approval.
- Never force-push automatically. If hooks reject a commit, fix the issue and
  create a new commit rather than bypassing hooks or amending published work.
- `begin` records the original checkout and, for DVC repositories, resolves the
  source checkout's effective cache before writing only local DVC configuration
  so the isolated worktree shares that cache.
- When cycle commits change `*.dvc`, `dvc.yaml`, `dvc.lock`, `.dvc/config`, or
  `.dvcignore`, separately approved `dvc push` must succeed before Final Push;
  unrelated changes in a DVC repository do not require DVC push evidence.
- After verified Final Push, a compatible clean original checkout is
  fast-forwarded. Dirty, missing, changed, or diverged checkouts are untouched;
  synchronization failure never falsifies a successful remote push.
- After push, verify the local branch is synchronized with its upstream and
  report commit IDs and push outcome.

### V3.11 Review Contract

- `dbsctrctl review-scan` opens the OpenCode SQLite database read-only, validates
  its required schema, and returns bounded pages of sanitized candidate metadata.
- Candidate correlation uses opaque IDs, parent/child relationships, timestamps,
  cycle identifiers, and existing worktree/Git-common identities. Raw transcript
  text and tool payloads are analyzed locally but never emitted or copied.
- Blocked candidates rank before abandoned, dormant, and completed candidates.
  Cost and token claims are omitted or qualified when attribution spans cycles.
- `dbsctrctl review-complete` accepts one bounded scan page whose exact IDs,
  digest, limit, and cursor still match a fresh read-only scan. Multi-page runs
  complete atomically per page after the full report exists. Completion rejects
  secrets, emails, URLs, machine paths, duplicate IDs, unknown fields, and
  oversized values.
- Completion serializes writers, uses restrictive permissions and atomic rename,
  and writes beneath `~/.local/state/dbsctr/reviews/`. Failed completion writes
  no report or marker. Reports have no automatic expiry.
- The read-only typed scan is allowed in Plan. The private operational-state
  completion tool asks explicitly; it grants no repository write authority.
- Review findings and proposals are non-authoritative. Repository remediation,
  backlog edits, status changes, commits, and deployment require a separately
  approved DBSCTR cycle.
- Graphify updates are Project Policy only; graph availability never implies an
  update obligation.

### V3.12 Review Correctness Contract

- The first review page captures an immutable millisecond cutoff. Every
  continuation and completion carries that cutoff. Sessions, child relations,
  and message parts created by the review itself cannot enter later pages;
  mutable pre-cutoff metadata that changes the selected page invalidates
  completion. Unrelated concurrent mutations outside that page do not prevent
  its exact revalidation and atomic persistence.
- A page digest binds the cutoff and complete ordered sanitized candidate
  metadata, including state, state source, timestamp, cycle correlation, and
  parent/child relationships. Completion rejects any changed candidate metadata.
- Cycle Records remain the only authority for `blocked`, `active`, `abandoned`,
  or `completed` lifecycle state. Session prose and tool text never infer state;
  candidates without authoritative evidence report `unknown` until a structured
  OpenCode status adapter exists.
- A required failed or unavailable gate is blocked unless its Gate Exception is
  valid and complete. Non-required gates do not block review state. Merely
  serializing an `exception` key does not dispose the failure.
- Snapshot validation rejects non-integer, future, negative, or otherwise
  malformed cutoffs. Required OpenCode timestamps are integer milliseconds or
  scanning fails closed. The database remains read-only throughout scan and
  completion revalidation.
- Completion acquires the private review lock before its fresh scan and holds it
  through persistence, so concurrent attempts cannot mark one page twice.

### V3.13 Review Queue And Retention Contract

- Detailed private reports are retained for 90 days. A restrictive
  `reviews/reviewed.json` index retains opaque reviewed session and cycle IDs with
  their review timestamps until an explicit forget command removes them.
- Candidate exclusion is evaluated as of the immutable scan cutoff. Later page
  completions therefore cannot shift offsets or invalidate another page, while
  completion still rejects IDs already reviewed at completion time under lock.
- The immutable snapshot also binds maximum SQLite session and part row IDs, so
  rows inserted after page one cannot enter later pages even when their wall-clock
  timestamp equals the millisecond cutoff.
- Reviewed candidates are removed before pagination. Each returned page is
  ordered by blocked, abandoned, seven-day dormant attention, completed, active,
  and unknown urgency; no persisted global queue manifest is created.
- Candidates expose every matched Cycle Record and its independent authoritative
  state. Source-checkout and cycle-worktree paths may correlate records, but no
  aggregate lifecycle state is invented when multiple cycles match.
- Review scorecards count independent Cycle Record states plus candidates with no
  matched record; their state totals need not equal the candidate count.
- `dormant` is a non-authoritative attention flag on an active cycle whose session
  has no session-part activity for seven days. It never replaces the Cycle Record
  state.
- A completion report is its single atomic review marker. Pruning migrates its
  opaque IDs into the compact tombstone index before deleting expired detail.
  Pruning and forgetting run under the private writer lock. Malformed tombstone
  state fails closed; expired malformed detailed reports are removed, while
  malformed retained reports block maintenance. Explicit forget records an opaque
  session-ID suppression without deleting the retained detailed report; a later
  successful review supersedes that suppression.
  Scans remain read-only.

### V3.14 Structured Runtime Correlation Contract

- Typed `dbsctr_begin` passes the current OpenCode session ID, directory, and
  worktree from stable tool context. The helper validates and stores them as
  private Cycle Record runtime metadata.
- Review correlation matches structured OpenCode session, parent, and child IDs
  before falling back to repository-root identity. Transcript prose and tool
  payloads never supply cycle identity or lifecycle state.
- Optional Herdr launch uses `--no-focus`. When Herdr returns structured v8
  metadata, the typed handoff returns its opaque terminal ID and optional
  OpenCode session ID as advisory metadata without another Cycle Record write.
  Missing or malformed metadata does not fail launch.
- Herdr and OpenCode runtime status never approve gates, determine completion,
  authorize cleanup, or close panes. Cycle Records remain the sole lifecycle
  authority and cleanup never terminates Herdr resources.

### V3.15 Linear Final Push Reconciliation Contract

- After fetching the recorded destination, an active cycle may reconcile an
  advanced upstream only when the old baseline is its ancestor, the upstream is
  an ancestor of cycle HEAD, and the ordered commits ahead of that upstream are
  exactly all recorded Gate Commits.
- Unrelated commits may exist between the old baseline and advanced upstream.
  Divergence, reordered Gate Commits, or any unrecorded commit still ahead of the
  upstream fails before baseline mutation or push. A `finalizing` retry with no
  ahead commits additionally requires the recorded commits as the remote
  lineage's ordered suffix.
- Profile identity, Evidence Envelopes, required gates, artifacts, remote
  identity, clean worktree, changed-path scope, and applicable DVC evidence are
  validated under the original baseline. Only then is the fetched upstream saved
  as the reconciled baseline and normal Final Push continues.
- DVC status is evaluated against cycle-changed `.dvc` or pipeline targets, so
  unrelated missing cache entries cannot block otherwise valid recorded DVC push
  evidence; a dirty or missing changed target still blocks.
- Reconciliation never changes the source checkout. Dirty, missing, changed, or
  diverged primary checkouts remain untouched by post-push synchronization.
- An explicit prepared reconciliation may be a recorded Review/Integrate Gate
  Commit when first-parent history exactly equals all recorded Gate Commits
  and Review/Integrate evidence is bound to that merge. The legacy unrecorded
  reconciliation form remains valid only when every required evidence point
  descends from the special merge.

### V3.16 Historical Review And Backtesting Contract

- `/dbsctr-review` without a history request remains the operational inbox and
  excludes reviewed tombstones. Historical mode is a separate read-only surface
  that includes reviewed candidates without changing inbox markers.
- Historical mode defaults to the latest 100 eligible sessions and supports
  snapshot-stable pagination plus composable time, Method Revision, cycle ID,
  lifecycle state, reviewed status, bounded-context, and project-digest filters.
  Every continuation binds the same database identity and row ceilings.
- Historical candidates contain only existing sanitized lifecycle metadata and
  allowlisted aggregates: completion, approval operation counts when
  attributable, tool and retry counts, elapsed time, delegation, authoritative
  token/cost totals when available, correlation quality, Method Revision,
  bounded context, and a project identity digest. Missing authority is explicit;
  no aggregate is inferred from prose.
- Successful operational completion archives the exact sanitized candidate
  evidence under the private review lock before source-session retention can
  remove it. A one-time backfill may archive still-available reviewed sessions.
  The archive never stores transcript prose, command arguments, tool payloads,
  machine paths, URLs, emails, credentials, or raw events.
- A historical report binds an immutable cohort manifest, query digest, named
  rubric and version, and rubric digest. Replaying that run selects the exact
  archived cohort even when the live database or tombstones later change.
  Historical reports and evidence remain until explicit forget.
- Given a history save carries a live snapshot identity, persistence revalidates
  and refreshes every cohort member from that snapshot even when older archived
  evidence exists. Reviewed markers remain unchanged and unavailable old metrics
  never override richer validated live evidence.
- A caller may add the history page's `limit` and `cursor` when its cohort is the
  complete returned page. The opaque query digest binds that page's sanitized
  evidence and source identities, so unrelated session changes do not block an
  unchanged continuation cohort while a changed selected member or missing
  unarchived member rejects the whole save. Reports without page identity retain
  strict whole-snapshot revalidation for compatibility.
- Historical report persistence is a schema-validated standing local write to
  the private review store. It cannot mutate repositories, Cycle Records, gates,
  operational review tombstones, or external systems. Builder agents remain
  denied this write.
- Explicit forget removes the selected session's durable historical evidence
  and invalidates or removes cohorts and reports that depend on it. Malformed
  private history state fails closed. Writes are restrictive, locked, atomic,
  and bounded; historical scans remain read-only.

### V3.17 Self-Safe Historical Snapshot Contract

- Typed operational and historical review calls pass their current OpenCode
  session ID as an excluded reviewer identity. The helper validates that opaque
  ID and excludes the caller plus descendants structurally present within the
  bounded live database snapshot before snapshot identity, pagination,
  aggregates, archive backfill, and cohort selection.
- Exclusion is explicit adapter context, never inferred from transcript prose,
  agent text, directory, timing, or a newest-session heuristic. Direct CLI calls
  without an excluded identity retain existing behavior.
- The excluded reviewer cannot enter a returned page or change its digest when
  OpenCode completes or updates the invoking tool part. Continuations and save
  revalidation still fail closed when any included candidate, relation, Cycle
  Record identity, or pre-snapshot qualifying part changes.
- Operational completion archives evidence from its already revalidated page;
  it does not perform a second equivalent full scan that can observe another
  mutable boundary.
- Excluded IDs are private transient inputs. They are never emitted, archived,
  persisted in reports, or treated as reviewed tombstones.
- Sanitized immutable replay remains available after source retention deletes a
  former descendant. An absent row cannot mutate the bounded live snapshot, and
  persisting ancestry solely for later suppression would violate the transient
  exclusion boundary.

### V3.18 Runtime Correlation And Attachment Contract

- Review correlation evaluates validated Cycle Record evidence by tier: an exact
  session ID, one unambiguous recursive family match, one exact cycle-worktree
  match, then one source-checkout match. A tier with multiple matches is
  ambiguous and cannot multiply lower-confidence attribution.
- Every candidate exposes `correlation_quality` as `exact`, `family`, `worktree`,
  `source`, `ambiguous`, or `unavailable`. Historical evidence preserves that
  bounded value without persisting new runtime or transcript content.
- Legacy Cycle Records without runtime metadata may use only an unambiguous
  worktree or source fallback. Existing schema-3 runtime metadata remains
  compatible and no Cycle Record migration is required.
- Reviewer exclusion treats the supplied invoking session as an entry point into
  its structurally connected parent/child family. This covers child-executed tool
  calls while keeping the excluded IDs transient and preserving fail-closed
  detection for every unrelated session family.
- The helper resolves the supplied structured message ID through OpenCode's
  read-only message-to-session relation and excludes both resolved families.
  Missing or malformed message identity fails closed; message IDs are never
  emitted or persisted.
- The first scan emits only a one-way digest of its excluded root. Continuations
  and completion carry that digest so separate tool invocations recover the same
  private family from the live database; the digest cannot become a reviewed ID,
  archive field, or Cycle Record identity.
- `dbsctrctl attach-runtime` accepts the current opaque OpenCode session ID and
  runtime paths from a validated Build primary controlling the active cycle.
  The typed adapter canonicalizes the separately supplied cycle worktree and
  requires an exact Git top-level beneath the configured DBSCTR registry before
  invoking the helper there. The helper serializes the Cycle Record update, is
  idempotent, rejects completed cycles, and does not persist an unrelated launch
  path, transcript, prompt, tool payload, credential, or external ID.
- The typed `dbsctr_attach` adapter requests its dedicated permission. Native
  Build primaries receive standing authorization; Plan and subagents remain
  denied. A successful attachment records one in-process target for that session;
  status, phase spans, execution validation/benchmarking, audit/inspection, and
  reconciliation use it while runtime health continues to describe the actual
  OpenCode launch context. Reading status never mutates runtime metadata.

### Sanitized Context Interval Contract

- Correlated Cycle Record summaries may expose bounded context plus millisecond
  `started_at` and nullable `ended_at` values. They never expose runtime paths,
  transcript content, tool payloads, or raw session identity outside the
  existing private candidate envelope.
- `started_at` derives only from a valid Cycle Record `created_at`. `ended_at`
  derives only from a valid completed `completed_at`; active and blocked cycles
  remain open. Abandoned and unknown cycles have no trustworthy allocation end.
- Multiple exact runtime matches remain `ambiguous` but retain their sanitized
  cycle summaries so timestamp consumers can distinguish non-overlapping context
  intervals. Lower-confidence ambiguous tiers remain empty and cannot multiply
  attribution.
- Existing persisted history without interval fields remains valid and is not
  migrated. Consumers treat missing or invalid interval authority as unavailable,
  never as a zero-length interval.

### V3.19 Private Ledger Contract

- The authoritative private store is `~/.local/state/dbsctr/reviews/ledger.sqlite3`.
  Its schema version is recorded transactionally and unknown future versions
  fail closed. The parent directory remains mode `0700`; the database, rollback
  journals, and backups remain mode `0600`. The current owner, exact modes,
  regular-file types, and non-symlink review and backup directories are checked
  before use.
- The normalized schema owns retained review reports and their session/cycle
  members, reviewed and forgotten tombstones, sanitized history evidence,
  immutable rubric reports and cohort members, and ordered sanitized ledger
  entries. Foreign keys are mandatory. Cycle Records remain separate lifecycle
  authority and no transcript, tool payload, command argument, path, URL, email,
  credential, or raw event enters the ledger.
- `review-migrate` validates the complete legacy JSON store before writing. It
  creates a consistent restrictive backup, imports in one `BEGIN IMMEDIATE`
  transaction, compares source and destination counts and content digests, runs
  `foreign_key_check` and `integrity_check`, and marks SQLite authoritative only
  in that commit. Repeated migration is idempotent. Legacy JSON is retained only
  as migration backup material and is never dual-written.
- Read-only scans and history queries never initialize or migrate state. Before
  migration they retain the V3.18 JSON reader; after migration they open SQLite
  read-only. Existing command and typed-adapter JSON schemas remain compatible.
  A fresh store with no legacy state may initialize SQLite on its first
  authorized write.
- Review completion, historical save, pruning, and forget hold the existing
  private writer lock and each mutate all related rows in one transaction.
  Validation and immutable-snapshot revalidation happen before commit; any
  exception rolls back every row.
- `review-backup` uses SQLite's backup API under the private lock, validates the
  result, and returns only a bounded backup name and digest. `review-restore`
  accepts only a regular non-symlink backup inside the private backup directory,
  validates permissions, supported schema, integrity, and foreign keys, creates
  a rollback backup, then atomically replaces the ledger under the lock. Restore
  carries forward current forget suppressions and removes their historical
  evidence from the restored copy. Explicit forget purges pre-forget backups and
  ignored legacy JSON through a same-filesystem quarantine restored on transaction
  failure. A committed pending-cleanup marker makes pre-commit orphan restoration
  and post-commit purge retry idempotent after process termination, so retained
  recovery material cannot resurrect forgotten evidence and failed forget cannot
  destroy recovery data. Restore is explicit maintenance and never runs during
  ordinary review.
- SQLite uses full synchronous commits, a bounded busy timeout, and rollback
  journaling beneath the existing process lock. Maintenance verifies schema,
  integrity, exact payload-to-member and payload-to-ledger-entry projections,
  backup retention, migration compatibility, and recoverability; malformed
  ledger or legacy state fails closed.

### DKS-003 Knowledge Export Contract

`dbsctrctl knowledge-export` is the lifecycle-owned, read-only bridge from
governed private state to a rebuildable knowledge projection. It emits a
canonical UTF-8 JSON Lines stream to stdout; it never accepts a destination path,
writes projection state, or changes reviewed/forgotten status. The consumer
closes stdin, captures stdout through a mode-`0600` bounded pipe or temporary
file, and removes any temporary bytes after one successful or failed import.

- The first record is a manifest with export schema, method revision, source
  availability, per-family snapshot/ceiling/cursor/database/exclusion digests,
  one unsigned 64-bit monotonic `privacy_sequence` plus opaque privacy digest,
  bounds, generated-at interval, and manifest digest. The private lifecycle
  ledger increments the sequence transactionally whenever an exported family
  adds or removes an expiry/tombstone; sequence exhaustion fails closed.
- Families are `cycle`, `gate_evidence`, `review`, `history_report`,
  `history_capture`, `telemetry`, `benchmark`, `execution`,
  `provider_evaluation`, and `improvement`. Each family owns its payload schema,
  stable record identity, immutable revision digest, retention state, and typed
  source citation. Unsupported capability is explicit and emits no inferred data.
- The exporter takes each family boundary under its owning read lock or immutable
  snapshot API. There is no false cross-database transaction: the manifest binds
  the ordered per-family boundaries and start/end interval. Mutation beyond a
  captured boundary is excluded; invalidated boundaries abort the export.
- Every page is bounded by the existing owning interface ceilings. The manifest
  declares page count and ordered page digests; a terminal digest covers all
  canonical records. Missing, duplicate, reordered, truncated, or over-limit
  pages invalidate the complete export.
- `dbsctrctl knowledge-privacy-status` returns only the current sequence and
  digest. A DKS query whose imported sequence differs fails closed; a greater
  sequence installs deny identities before content activation, while a lower
  sequence is rollback/corruption and rejects import. A privacy record precedes
  normal content records and contains only opaque stable identities,
  tombstone/expiry reason, authority subtype, sequence, and digest.
- Privacy ordering is `status A -> export A -> status A -> transactional deny
  commit A -> content reconcile -> activation -> status A`; a changed status at
  either check aborts or invalidates queries until rerun. Lifecycle operations
  that add or remove an exported expiry or tombstone take the dedicated knowledge
  privacy lock exclusively. `dbsctrctl knowledge-privacy-guard -- PROGRAM...`
  takes its shared counterpart within the caller's remaining deadline, verifies
  the imported sequence/digest, executes the query argument vector without a
  shell, and holds the lock through result completion. Unrelated review, History,
  Incident, and capture operations use only the ledger integrity lock and cannot
  delay the guard. A command requiring both locks uses one canonical order without
  upgrade. Thus a tombstone cannot race between status validation and cited text
  return without coupling retrieval to unrelated ledger work. The complete
  contract is in
  [`features/knowledge-query-privacy-isolation.md`](features/knowledge-query-privacy-isolation.md).
- Explicit forget takes precedence over archived/history membership. The export
  never re-emits forgotten text or a content digest that could verify a low-
  entropy secret.
- Retention is emitted by the owning subtype. Transient federated captures use
  their implemented 24-hour expiry; detailed operational reviews use their
  implemented 90-day expiry; ordinary history captures, historical reports and
  evidence, Cycle Records/evidence, provider reports, execution records, and
  improvement claims have no inferred age expiry and remain until the owner
  explicitly expires or forgets them.
- Payloads reuse existing sanitizers and explicit allowlists. Raw OpenCode rows,
  prompts, messages, tool payloads, command arguments, raw errors, credentials,
  URLs, email addresses, machine paths, and unsupported attribution are never
  exported. A family that cannot satisfy this contract reports unavailable.
- Deterministic replay at the same bound produces byte-identical records and
  terminal digest. Contract tests cover every family, unavailable capability,
  concurrent mutation, page corruption, bounds, sanitization, retention subtype,
  tombstone precedence, and forgotten-content non-resurrection.

This interface belongs to `dbsctr_v3_lifecycle`; consumers may validate and
project it but cannot reinterpret sanitization, retention, availability, or
privacy sequence/digest.

## Validation Strategy

| Concern | Authority | Scope | Availability | Baseline |
|---|---|---|---|---|
| Lifecycle contracts | `uv run --group test pytest tests/test_dbsctr_lifecycle.py -q` | V3 skills, modules, commands, routing, archive | Available and passing | No accepted failures |
| Existing control plane | `uv run --group test pytest tests/test_opencode_control_plane.py -q` | Commands, providers, permissions, skill deployment | Available | Passing before V3 |
| Markdown/patch integrity | `git diff --check` | Touched artifacts | Available | No errors |
| Chezmoi rendering | `chezmoi apply --dry-run --verbose` | Managed targets | Available | Must be idempotent after apply |
| Runtime deployment | Targeted `chezmoi apply` and deployed-path inspection | V3 skills, commands, routing, removals | Available; external publication not involved | Targets match source |
| OpenCode loading | `opencode debug config` and command/skill smoke scenarios | Resolved config and workflow behavior | Available; restart required | No V1/V2 runtime routes |
| Exact harness identity | Allowlisted provider/model/agent/session-relation/revisions, safe backfill, explicit availability, and privacy fixtures | Comparable provider-native evaluation inputs | Required on DAI-011 baseline `c24f7e5` | No account/user role, email, client label, prompt, transcript, URL, credential, or path retention |
| Provider-native prompts | Static prompt contracts and fresh provider-affine workflow probes | Lean provider overlays, review behavior, and no cross-provider fallback | Required after implementation | GPT live evidence required where applicable; unavailable Opus remains a bounded follow-up |
| Five-cycle evaluation | Immutable cohort replay under a versioned rubric | Tokens, cost, elapsed time, gates, remediation, delegation, and confounders | Required after five comparable cycles | Report-only; no automatic harness mutation or causal claim |
| Graph routing | Existing graph freshness check when present | Architecture routing | Conditional on explicit Project Policy | No repository graph is present |
| Historical review performance | Timed read-only `review-history --limit 1` against the live indexed database | Full candidate discovery and bounded output | Available; record session/part counts and elapsed time | No N+1 session/part queries; practical interactive latency |
| History/Incident aggregate performance | Page-first aggregate and summary fixtures plus bounded live smoke | Snapshot stability, bulk reduction, formulas, overflow, privacy, and detailed-mode compatibility | Required when query core changes | No per-candidate queries, private identities, false empty data, or inferred hidden frequency |
| Active-review isolation | Typed continuation/save fixture with the invoking tool part updated after page one | Caller exclusion and external-mutation rejection | Available | Self-mutation succeeds; included-candidate mutation fails closed |
| Critical-path profiler | Deterministic complete, partial, unavailable, retention, privacy, backup, and correlated-review fixtures | Span capture, attribution, reports, and 90-day pruning | Implemented in V3.24 | No payload or absolute-path retention; incomplete evidence stays explicit |
| Phase concurrency | At least five paired post-warmup serial/concurrent runs of one committed fixture | DAG validation, overlap safety, reconciliation, and activation | Implemented in V3.24; 737 ms serial and 214 ms concurrent medians | 70.96% lower median wall time with equivalent required gates and no additional remediation rounds |
| Backlog integrity | Fixed-commit canonical, malformed, duplicate, invalid-status, invalid-date, unreachable-commit, replacement-object, empty-Active, and dirty-overlay fixtures | Additive report-only audit findings across every lifecycle context | Implemented in V3.25; live audit returned zero findings | No overlay/replacement reads, mutation, prose inference, or automatic gate effect |
| V3.17 restart verification | Normal Build session continuation/save with caller self-mutation and included-candidate mutation | Caller exclusion remains safe after restart | Required by V3.25 Operate gate | Self-mutation succeeds; included-candidate mutation fails closed; failure returns to Discovery |
| Worktree maintenance | Synthetic linked-worktree inventory, retention, dirty/drift rejection, batch partial failure, and DVC command capture | Read-only reporting, destructive safeguards, compatibility, and APFS-efficient defaults | Required by V3.26 | No active/dirty/foreign removal; every deletion revalidates target containment |

Required smoke scenarios: routine Python library, elevated deployed service,
non-Python change, missing QA capability, read-only Plan handoff, explicit full
QA, and an unauthorized deployment that stops before external write.

## Naming Note

DBSCTR V3 remains the working name. `MethodWeave` and `RigorWeave` are candidate
future umbrella brands: MethodWeave emphasizes a connected engineering method;
RigorWeave emphasizes risk-scaled evidence and assurance. No command or artifact
depends on either candidate.

## Bounded reconciliation path admission

The lifecycle core owns reconciliation inventories and evidence-path admission.
An upstream template is provenance, not an assertion that its contents are safe.
This change permits no new secret-bearing file, content edit, or credential output.

Given a divergent recorded upstream with more than 512 changed paths, preparing
a merge returns every staged and conflicted path without truncation. Before Git
mutation, the union of both sides' changed paths is bounded to 8192 paths and
4096 UTF-8 bytes per path. An excessive inventory fails before starting the merge.
Inventories use NUL-delimited Git output, including unusual legal filenames.

Only the exact root `.env.template` may pass the existing secret-name guard, and
only when an active cycle's unchanged recorded upstream and remote identify an
accepted regular-file blob identical to both the index and working file. The
upstream must descend from the cycle baseline. If a merge is pending, its sole
parent must equal that upstream commit. In a follow-up cycle, the pending parent
may instead equal the recorded observed default that `reconcile-target --mode
prepare` merges; the template must then match the blob of either that default or
the recorded upstream. Any other pending parent is refused. A changed, untracked, symlinked, foreign,
or unverifiable template remains refused. All other secret-name refusals remain.

Validation covers a 513-file real merge, excessive inventory refusal before
mutation, exact template admission through evidence capture, altered index and
working bytes, missing provenance, symlink and other secret-name refusals.
No identity, writer lease, receipt, hook, or deployment pin semantics change.
Deployment must use reviewed merged bytes and the existing supported refresh
procedure; retained FnB merge state and historical evidence must survive.

### Reconciliation visual evidence

The following decision table is the state evidence for this bounded change.
Boundary, interaction and data/trust concerns are fully represented by its
ordered predicates; no additional diagram is required. Schema, deployment
topology and quantitative charts are not applicable to these path guards.

| Decision | Allowed result | Refusal result |
|---|---|---|
| Pre-merge union fits inventory bounds | Prepare merge and report all paths | Refuse before merge |
| Exact root template has recorded upstream provenance | Compare regular blob, index and working bytes | Keep secret-path refusal |
| All template bytes and pending parent match (follow-up: upstream, registered observed default, or its helper-prepared advanced default) | Admit path to ordinary evidence binding | Keep secret-path refusal |
| Any other secret filename | None | Keep existing refusal |

Text equivalent: inventory validation precedes mutation; template provenance
and byte equality precede ordinary evidence admission. No admission grants
identity or writer authority. Source and owner: lifecycle core path helpers;
update this table whenever their predicates change.

### Scheduler first-open serialization

Concurrent scheduler callers must acquire a SQLite write reservation before the
post-schema version read and initial metadata/singleton inserts. A second opener
waits and reads committed initialization instead of racing to insert the same key.
Existing schema migrations, malformed-state refusal, worker caps and reservation
cadence remain unchanged. The regression uses a competing database connection to
prove writer exclusion at the initial version read; the concurrent reservation
test continues to require exactly one reservation when only one slot remains.

## Optional advisory checkpoint producer

The [default-off checkpoint contract](../continuous_validation/SESSION-HOOKS.md)
selects successful durable Gate Commit as the sole automatic advisory trigger.
Optional enqueue happens after the lifecycle mutation guard is released. Missing
opt-in or enqueue failure cannot change the native commit, ledger result, stdout
or exit status. Status, evidence recording, set-gate and final delivery never
trigger execution. Only an explicitly running shared worker executes checks;
shadow evidence grants no lifecycle or delivery authority.

### Installed validation compatibility

The lifecycle helper preserves the managed `validation-checkpoint` and
`validation-opt-out` commands, `--validation-feedback-target` registration input,
new-task enrollment and successful Gate Commit routing. These optional commands
delegate to a separately managed continuous-validation component. Its current
installed implementation is an external compatibility dependency, not implicit
qualification of an unfinished producer branch or active executor readiness.

| Given | When | Required outcome |
|---|---|---|
| Policy is missing or disabled | Any optional managed action is considered | Return advisory disabled before owner imports, Git access or state writes |
| Enrollment is explicit-only | Automatic registration is considered | Preserve opt-out; do not import, inspect Git or enqueue work |
| A genuinely new native registration succeeds | Lifecycle mutation locks close | Attempt optional enrollment once; resume/preflight do not enroll |
| A durable Gate Commit succeeds | Lifecycle mutation locks close | Route a bounded managed checkpoint, preserving the legacy opt-in fallback |
| Optional enrollment or enqueue is unavailable | Formal operation finishes | Preserve its actual result, stdout and exit code; emit bounded diagnostics |
| Recovery, status, evidence, set-gate or final delivery runs | An advisory action could be inferred | Do not enroll, enqueue or execute checks |
| An enabled action resolves its owner | A source managed CLI exists | Select that source owner; otherwise select the declared installed owner |
| The selected owner is malformed, fails to import or conflicts with cached modules | Delegation is attempted | Report unavailable without switching owners or mutating formal gate results |

Owner selection requires the actual managed `continuous_validation/cli.py` file;
a directory containing older checkpoint code is insufficient. Resolve the
selected package once, require regular `__init__.py` and `cli.py` files before
import, validate cached/imported modules belong to it, and do not
fall back after selection. Keep legacy checkpoint routing and native offline
lineage admission intact. Retaining a disabled feature does not activate it.

| Boundary / direction | Contract and authority |
|---|---|
| Lifecycle registration or Gate Commit to optional producer | Only the post-lock event crosses the boundary; formal gates remain owned by lifecycle |
| Selected source or installed owner to managed API | The helper forwards typed action fields to the selected component; source identity conflicts remain unavailable |
| Accepted helper to managed generation | Owner-supported rendering binds exact retained component files and the accepted helper; actual generation verification checks readback |

The separate targeted rollout must preserve the exact retained component,
dependency files, other entrypoints, platform/state root, controller flag and
policy. Reconcile the helper's changed digest through the existing generation
renderer and managed template, including its derived generation identity; do not
edit a stored digest manually. A reviewed private component assembly may retain
existing external bytes for this bounded reconciliation. It does not authorize
producer-cycle mutation, broader installation, controller loading, policy
activation or live task execution. Retain separate source/installed preimages and
refuse drift; repeat the scoped managed diff and actual generation verification.
After any recovered record exists, rollback must retain compatible readers and
custody guards.

**Text Equivalent:** Optional validation remains a separate advisory owner.
Missing or disabled policy is inert. Only successful registration and durable
Gate Commit produce their declared events after formal locks close. Selection
binds one real managed owner, and its failures confer no gate or delivery power.
Managed rollout preserves the external component and uses its generation owner
to bind the accepted helper. Canonical source: the behavior and boundary tables
in this subsection. Dependency/deployment uses the generation handoff row.
Owner: lifecycle and continuous-validation maintainers.
Update trigger: command surface, enrollment, routing, owner, generation or rollout
compatibility changes. Boundary, interaction, state and data/trust concerns use
these tables; schema is unchanged and quantitative evidence is not applicable.

## Explicit historical lineage recovery

The [audited lineage recovery feature](features/lineage-recovery.md) specifies a
critical, digest-bound recovery transaction for omitted historical documentation
commits and exact accepted-base merges in registered schema-5 Initiative cycles.
It grants no gate credit and preserves normal delivery guards and private history.

## Durable integration coordination Discovery

The [runtime amendment](features/integration-runtime-adapters.md) consolidates the
remaining lifecycle/native/policy source and records authorized target rollout.
It adds ordered source projections, private obligations/outcomes, honest inherited
repair, guarded task refresh and terminal archival. Exact source Build approval,
merged-generation installation, credential delegation and live qualification remain
separate. No existing cycle is silently upgraded; Dagger retains its own owner.

The [integration coordinator](features/integration-coordinator.md) and
[Initiative amendment](../../initiatives/dbsctr-delivery-lifecycle/INTEGRATION-COORDINATOR.md)
define a proposed default-off durable per-target integration slot. The same
portable core serves enrolled repositories; current native CI triggers remain
authoritative and Dagger remains shadow-only. Existing recommendation schema 1,
blocked runtime checks and narrow local completion APIs retain their semantics.
New source, lifecycle hooks, distribution and live activation are separate slices;
no installed capability or unattended merge is claimed by this Discovery.

The [offline core source contract](features/integration-coordinator-core.md)
defines the first implemented foundation: immutable records, guarded transitions,
expected-head append input and bounded offline validation/status. Native adapters,
lifecycle hooks and runtime enrollment remain separate. Source JSON and fixture
receipts confer no native check, merge, completion or cleanup authority.

The [frozen batch claim](features/integration-coordinator.md#frozen-batch-claim)
specifies offline shared landing in the existing local batch owner. It fixes
membership before the first effect, reconciles each sealed result and tests
the next member against the actual landed tip. Its
[acceptance and ownership handoff](../../initiatives/dbsctr-delivery-lifecycle/INTEGRATION-COORDINATOR.md#offline-shared-landing)
keeps local custody separate from protected PR ordering and live CI production.

## Protected CI execution

The [protected CI feature](features/protected-ci.md) implements the
[protected-ci contract](../../initiatives/native-slice-builders/PROTECTED-CI.md):
shared exclusion at the existing reservation boundary for every eligible caller
and freeze claims, guarded refresh on the local Initiative route, the
refresh-only turn under an explicit policy/local-authority refresh right and
mandatory source-bound adoption, terminal fresh or failed maintenance results
archived on failure, draft/ready and final head/base/adoption revalidation
across the turn, and the typed exact-candidate CI consumer boundary.
Controlled transports only; enrollment, the producer
adapter, Dagger execution, a production freeze caller, durable execution-owner
storage and host activation remain separate. The landing and Dagger pins are
rechecked before Build and before merge.
