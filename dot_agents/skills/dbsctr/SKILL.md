---
name: dbsctr
description: Deliver behavior and downstream-visible changes through the DBSCTR V3 development kernel and every applicable review, release, deployment, operations, maintenance, and retirement gate.
---

# DBSCTR V3

## Outcome

Deliver the requested change through a language-neutral Development Kernel—
Domain, Behavior, Spec, Contract, Test-driven implementation, and Refactor—then
evaluate Review/Integrate, Release, Deploy, Operate, and Maintain/Retire. No gate
is skipped silently.

Use DBSCTR for behavior, domain, schema, API, service, pipeline, orchestration,
validation, contract, or downstream-visible changes. Skip trivial, formatting,
git-only, dependency-only, or non-behavioral configuration work unless invoked.

## Start

Invocation activates DBSCTR for the conversation, including its specialist router.
Load canonical `caveman` full and `ponytail` full once through native discovery or
the bundled resolver; reuse relevant loaded guidance. Missing canonical guidance
is `canonical_skill_unavailable`, not a successful load or permission to copy a
substitute. Skill activation does not grant external-action authority.

1. Read project instructions, matching specs/ADRs, configured validation, and
   relevant source. Reuse existing artifacts.
2. Check an existing Graphify graph before broad search; verify useful results
   against source and fall back when stale, weak, or irrelevant. Update it only
   when explicit project policy requires an update.
3. Verify the bounded-context Engineering Profile. Run `discovery` when an
   unresolved question can materially change scope, behavior, interfaces,
   safety, delivery, or validation.
4. Record current affected scope, risk, delivery intent, applicable modules, and
   required capabilities.
5. Report Method Revision `3.30` (older V3 records remain readable). Use
   `dbsctrctl status` in the explicit task checkout to resume its Cycle Record.
   Worktrunk owns task checkout creation and navigation. Codex CLI and Desktop
   may retain the current conversation while commands use the selected checkout's
   explicit working directory and file edits use absolute paths under it. Desktop
   attachment and conversation relocation are not lifecycle prerequisites. A shell
   directory change does not retarget a session or authenticate its identity.
   Existing native tool permissions still govern access; unavailable access is a
   capability gap, not permission to bypass it.
   For new work, create a JSON applicability plan under the checkout's ignored
   `.dbsctr/plans/`, bound to the committed Engineering Profile. Use
   `dbsctrctl begin --plan PATH` to register the prepared clean linked checkout;
   it does not allocate a worktree or switch branches. Primary checkouts are
   navigation contexts, not implementation targets. Legacy cycles require
   separately confirmed in-place adoption before mutation. Create actionable
   todos; adjacent kernel concerns may share one item when evidence is compact.

## Progressive Modules

For an Initiative, issue a fresh `dbsctrctl initiative-receipt` and run
`dbsctrctl begin` with its Initiative arguments and `--preflight`. This validates
the exact launch plan without registering a cycle or collecting consent. Present
that plan's scope, risk, target and launch digest, then ask for explicit chat
approval. A Build primary may run the exact command with
`--expected-launch-digest DIGEST --approval agent-confirmed` after the user
approves that plan. This is caller-reported consent, not authenticated identity.
The default terminal path still accepts `BEGIN CYCLE_ID LAUNCH_DIGEST` from the
operator. Never synthesize that input, create a pseudo-terminal, or treat general
continuation or shell permission as plan-specific approval. The CLI rechecks
authority before mutation; changed state requires fresh preflight and approval.
When an opted-in operator supplies the retained approval from the Discovery
scope review, use `--discovery-approval DIGEST` on both ordinary Begin preflight
and registration with the fresh `--expected-launch-digest`. A current-base
advance can reuse approval when the committed material and planned import
still match. A changed scope, unsupported launch or unavailable approval
returns to explicit review. Record the resulting derived approval and run the
existing lifecycle and delivery checks.

For a separately qualified `reviewed_launch` handoff, use the native owner
to present the complete selected graph once. On continue, resolve the exact
task-linked selection and generation; ask which selection only if ambiguous.
Use the private ordinary Begin consumer for eligible members. It can advance
a clean unregistered checkout once and obtain fresh exact proof. Respect
`waiting_base` until a later authorized turn and reconcile `uncertain` before
any retry. Approval has no time limit; recheck withdrawal, permission, policy,
dependencies and impact before effects. Until paired qualification, report
`review_unavailable` and offer exact review separately. Never translate a
message, form response or terminal digest into a verified decision.

Resume an already registered matching cycle without renewed registration consent.
Local same-repository Discovery does not need its own published upstream or
separate documentation PR for draft delivery.
For a corrective cycle on an existing published GitHub feature PR, use the
qualified `begin --follow-up-pr NUMBER` route with `--delivery-intent draft_pr`
and fresh exact Initiative preflight/approval. Before any approved document import,
the clean linked checkout must match that PR's native head and feature upstream.
Keep published prefix, approved import baseline and observed default separate.
Reconcile the accepted default through the helper; already-contained defaults need
no manufactured merge. Preserve the selected PR's draft/ready state and all prior
cycles, failures and evidence. Unqualified installed writers report a capability
gap; never substitute low-level `start`, reopen completed records or self-install
unmerged source. Feature push grants no native CI, merge, activation or cleanup
approval, and later normative changes still require supported exact amendment.
Within an Initiative, preserve Discovery's approved contracts, acceptance criteria
and scope. Material implementation findings reopen Discovery readiness before
those normative artifacts change.

Load only matching modules before Domain. Multiple modules may apply.

| Signal | Module |
|---|---|
| Python source, metadata, runtime, package, or service | `modules/python.md` |
| Changed shell execution semantics, scripts or shell-based automation | `modules/shell.md` |
| Actual Mojo source, interop, GPU work or selected Modular setup | `modules/mojo.md` |
| Elevated/critical security or sensitive-data impact | `modules/security.md` |
| Pipeline, ETL/ELT, stream, warehouse, lake, dataset | `modules/data.md` |
| Cloud, platform, IaC, network, deployment runtime | `modules/cloud.md` |
| Model, prompt, embedding, evaluation, ML/AI serving | `modules/ml.md` |
| Self-service analytics, semantic routing, governed answers | `modules/analytics.md` and, when data changes, `modules/data.md` |
| Browser UI, product-facing web flow, frontend component, rendered user document | `modules/web.md` |

If a named managed specialist is missing from discovery, use the
[bundled resolver](scripts/resolve_specialist.py) with existing Python, respecting
explicit disablement. A lexical lookup under a symlink registration is not proof
of absence.

Modules use REQUIRED, CONDITIONAL, PROJECT POLICY, and EXAMPLE. Optional
provider/tool patterns live in `references/` and never gate a cycle by
themselves. A future language/framework module may extend phases and gates but
cannot reorder or weaken core evidence and safety contracts.
Load `references/openai.md` only under `build-gpt` and
`references/anthropic.md` only under `build-claude`. Native or other primaries
receive neither overlay. Provider failure never changes provider family.
When Product Intent applies, read the Engineering Profile-selected artifact
(conventionally `docs/specs/<context>/PRODUCT.md`) before Domain and trace affected
journeys/outcomes through behavior, contracts, validation, and completion. Do not
invent that artifact for non-product work.

## Engineering Profile And Risk

Use bounded-context defaults and record only cycle overrides. Risk is:

- `routine`: localized and reversible without material public, production,
  sensitive-data, security-boundary, money, or safety impact
- `elevated`: public compatibility, migration, external integration, production,
  sensitive data, material reliability/performance, or security-boundary impact
- `critical`: irreversible loss, broad outage, regulated exposure,
  authentication/authorization failure, material financial impact, or safety harm

Risk may rise with new evidence and never falls silently.

## Python typing through the lifecycle

Use the project's checker commands, configuration and environment bindings. For an
explicitly selected ty migration, ty is the intended primary checker. Preserve an
existing checker such as mypy only under the project's temporary migration policy;
comparison details and retirement criteria stay project-owned. After acceptance,
remove temporary legacy-checker prompting in the separate retirement change.

Check affected type-bearing artifacts and dependencies when they change, and rerun
after fixes. Reuse evidence only while source, configuration, environment and
policy still match. Documentation-only phases explain why execution is not
applicable; phase labels alone do not require identical repeated scans.

| Phase | Python typing obligation |
|---|---|
| Domain | Establish scope and environments; check changed executable domain types |
| Behavior | Define typed boundaries and invalid-input scenarios; check changed executable examples |
| Spec | Check changed signatures, protocols, aliases and stubs; expose intentional incompleteness |
| Contract | Check boundary annotations and validators; preserve runtime validation scenarios |
| Test | Check implementation and tests in their owning environments; keep behavioral results distinct |
| Refactor | Recheck changed types and affected consumers while preserving contracts |
| Review/Integrate | Reconcile scope, environments, suppressions and CI; check the full approved population when full coverage is required |
| Maintain/Retire | Requalify checker/runtime/policy upgrades, admit new source and retire temporary migration guidance |

Full Python scope includes tests and notebooks, with every required environment;
QA reconciles independent inventory, completed analysis and diagnostic results.
For staged migrations, establish coverage and a conflict census before broad
refactoring. Setup success does not pass a required typing gate with failing
findings. Keep LLM repairs within approved behavior and scope; do not manufacture
green through exclusions, blanket ignores, unjustified Any/casts or disabled rules.

## Development Kernel

### Bounded validation remediation

Editorial corrections that preserve requirements, behavior, acceptance criteria,
risk and dependencies are validation remediation, not automatically new Discovery.
Keep them inside approved writable scope; otherwise obtain one explicit scope
amendment from the operator before editing. Preserve the original import and cycle
history; append the correction and preserve failed evidence. Material changes still
reopen readiness. Exact digest and renewed-approval rules remain in force whenever
the launch plan changes; an editorial label does not override them.

When shared instructions change, include tests that read each changed instruction file,
even across context directories. Use source search and the project's validation
mapping rather than only the feature's nearest test file. Run cheap publication
and instruction checks before expensive runtime checks. Record passing replacement
evidence in the existing cycle instead of leaving a stale red result after repair.

Consider phases in dependency order; each consumes the prior artifact. Iterate
back when examples or tests reveal a domain, behavior, interface, or contract
error. Routine work may compress adjacent artifacts when existing stable context
and focused evidence already cover them; no concern is skipped silently.
Read the relevant sections and reuse stable artifacts rather than reloading or
rewriting them for each small change. Artifact review does not require an edit.

### 1. Domain

Name bounded/adjacent contexts, ubiquitous language, entities, values, events,
owners, sources/sinks, trust boundaries, applicable modules, and affected
artifacts. Update the matching spec.

### 2. Behavior

Write implementation-free Given/When/Then scenarios using Domain terms. Cover
happy paths, edges, failures, recovery, compatibility, abuse cases when
applicable, and downstream-visible outcomes. Resolve consequential ambiguity.

### 3. Spec

Define concrete interfaces, signatures, commands, config/schema shapes, files,
examples, migrations, architecture decisions, and a dependency-aware backlog.
Map each interface to behavior and assign non-overlapping ownership.
For every Normative Specification created or materially changed, load
`references/spec-visuals.md`, add or refresh its Visual Evidence Plan, and
implement every required accessible visual without inventing decorative charts.

### 4. Contract

Define preconditions, postconditions, invariants, boundary validation, failure
semantics, compatibility, migration/rollback, security/reliability/observability
requirements, stale-artifact checks, and validation commands. Apply module
extensions.

### 5. Test-Driven Implementation

Create failing behavior or regression evidence before implementation when the
harness can express it. Confirm failure for the intended reason, implement the
minimum correct change, and obtain passing affected-scope evidence. Record why a
red check was impossible rather than fabricating one. Deploy and smoke-test
managed config or skills when applicable.

### 6. Refactor

With affected behavior passing, remove duplication and stale notes, simplify,
align names with Domain language, update specifications/changelog, and preserve
contracts and evidence. Finish with only intended worktree changes.

## Gate Ledger

Enumerate Development Kernel and completion gates with separate dimensions:

- Gate Applicability: `required` or `not_applicable` with reason
- Gate Result: `pending`, `passed`, `failed`, `unavailable`, or `not_run`
- Gate Exception: user-approved `deferred` or `accepted_risk` with rationale,
  owner, and expiry or review condition

Missing or failed required evidence blocks completion unless a Gate Exception is
explicitly approved. The agent may propose but never approve an exception. An
unavailable preferred tool creates a capability gap, not a pass.

For new schema-versioned cycles, a gate passes only after every predecessor is
disposed. Record a failure or unavailable authority immediately even when an
earlier gate is open. New evidence may tighten applicability from
`not_applicable` to `required` and reopen dependent passed gates; applicability
and risk never loosen silently. Use `dbsctrctl update-plan --plan PATH` after a
committed Engineering Profile change and `dbsctrctl raise-risk --plan PATH` when
risk rises. Gate Commit and Final Push reject stale profile identity. Schema-less
V3.1 records continue under their legacy transition rules.

## Artifact Lifecycle

Every cycle reviews README and CHANGELOG. README holds stable truth and
changes only when durable domain, behavior, interface, contract, Engineering
Profile, or validation truth changes. The private Cycle Record owns live execution
state and evidence. CHANGELOG gets one compact entry
at completion with outcome, validation, exceptions, commits, deployment, and
intended Final Push target. The Cycle Record and final response capture the
actual push result. Record each review with `dbsctrctl review-artifact`; validate with
`dbsctrctl check artifacts`. New Cycle Record state uses the Git common directory;
completed records remain there while each worktree has one active pointer.
Multiple sessions may resume one cycle, but one primary owns integration.
Delivery to the same upstream is serialized by the helper's target lock.
`begin` refuses dirty initial state and unknown ahead commits without changing
files or refs. Use native Worktrunk inventory and navigation. Removal requires
operator authorization and its blocking managed user pre-remove hook:
`dbsctrctl workspace-remove-check --json`. Retain successful cycles for at least
24 hours; failed gates, unknown delivery, dirty/private data or unavailable
process evidence block removal. Never bypass hooks, force removal, delete branches
automatically or garbage-collect shared caches. DBSCTR cleanup is retired.

For `review-artifact CHANGELOG --result changed --reason REASON --path PATH`,
select `docs/specs/<context>/CHANGELOG.md` or the cycle's own
`docs/specs/<context>/changelog.d/<cycle_id>.md`. Keep the selected regular
file in the Gate Commit and final diff. A sibling's entry or an incoming
change alone cannot satisfy review. Parallel workers should claim separate
fragments. Leave existing shared history in place.

Keep operational evidence private in the existing common-Git-directory store or
verified ignored/external scratch storage. Keep credentials, transcripts, private
URLs, environment values and machine paths out of shared Git evidence; publish
checked summaries and relevant reproducible tests. Gitignore is not redaction or
model/service disclosure approval. Preserve existing output filtering and use the
repository's publication authority rather than creating another evidence store.

DVC worktrees start code-only. Explicit `worktree-dvc-setup --cache PATH` selects
the repository-scoped external cache and reflink-only mode; `--check` verifies
configuration without hydration. Materialize only requested native DVC targets.
No copy fallback, full pull, shared mutable `.dvc` state or ignored-data copying.
Conflicting configuration/private cache data needs separately approved migration.

Invoke `dbsctrctl` through native shell permissions. Custom tool catalogs,
transparent routing and attach/bind/handover controls are retired. Native actor,
message and call identity remains unavailable unless independently verified;
arguments/environment never authenticate an actor. Plan and subagents retain
native write restrictions. Initiative registration requires the operator handoff
above; there is no custom child-session launcher. Herdr is presentation only.
`agent-worktree -- opencode|codex ...` provides optional foreground launch-only
busy coordination. Direct launches, in-UI switches and background jobs bypass it;
it is not a security boundary. Only an operator may confirm its busy override.

When the applicability plan contains `graphify`, run `dbsctrctl graphify-check`
after the final affected source change and before Final Push. The helper runs the
digest-bound managed central adapter in a disposable detached worktree and retains
private receipt evidence; feature cycles never update canonical `graphify-out/`.
Version changes require a new cycle selection and Engineering Profile change.
Selection authorizes bounded local execution only; the adapter never pulls or
pushes DVC, pushes Git, publishes, calls providers, or deploys. Target repositories
provide source, local DVC configuration, and canonical graph artifacts, not adapter code.
Private lifecycle state retains the digest-selected central executable so active
cycles and batches survive a later managed adapter upgrade.

For explicitly enrolled `ordinary`/`admin` source publication, use the coordinator
reference above: publish the qualified owned linear source and let its delivery
owner refresh the final base. Do not manufacture a local default-merge wrapper.
Source checks do not claim current-default validation; fresh native candidate CI
remains required before merge. Other delivery routes retain reconciliation below.

Before final artifact closure on those other routes, use `dbsctrctl reconcile-target --mode preview --json`
when the recorded
upstream may have advanced. If it reports `diverged`, prepare the no-commit merge,
resolve only explicit conflict paths, rerun the union affected validation, and
record every staged path through the Review/Integrate Gate Commit. The helper
never resolves conflicts, selects QA, rebases Gate Commits, or mutates the source
checkout. Repeat if Final Push detects another advance.

## Lifecycle Reconciliation Audit

When the user asks for a DBSCTR project/codebase audit, default to report-only.
Use `dbsctrctl audit --commit HEAD --json` to pin committed
scope, inventory lifecycle triplets, expose excluded dirty overlay, and check
Graphify freshness. Then verify material claims against authoritative source and
classify confirmed drift, stale evidence, missing artifacts, authority conflicts,
historical content, and unverified claims. Do not treat graph inference as source.
Use `dbsctrctl inspect` for bounded `read`, `tree`, `search`, and `object`
access to that resolved commit; never substitute filesystem reads that include
the dirty overlay.
For semantic reconciliation, load `references/semantic-audit.md`, keep the audit
on the resolved commit, apply its authority order and exact classifications, and
return its report shape. Evidence Envelope metadata may support a trace, but
withheld content remains unavailable. Private local references require explicit
authorization, a pinned commit, and non-public/non-authoritative treatment.

Keep this distinct from `/qa full`: lifecycle audit reconciles artifacts and
traceability; QA runs configured quality authorities. Do not write, archive,
execute external systems, or change statuses during report-only audit. When the
user explicitly approves remediation, turn verified findings into collision-safe
context batches and start each approved isolated DBSCTR cycle separately. Never infer
product/domain truth merely to make documents agree.

## Completion Gates

### Review/Integrate

For an explicitly enrolled task under the qualified coordinator protocol, load
`references/integration-coordinator.md`. Its shared delivery owner governs admission,
repair and verified rebase completion. Enrollment is default-off and does not adopt
existing cycles. Ordinary review and source-only delivery remain available without it.

For generic pull-request review, use `dbsctr-pr-review`: inspect settled intent,
existing functionality/callers and shared ownership, then recommend the minimum
ordered batch and obtain its checkpoint before authorized mutation. Batch/policy
routes bind exact head/base; the single-PR route below has its own consent boundary.
Its operator-approved single-PR route permits ordinary native GitHub merges after
actual applicable gates, authenticated CI and strict current-base protections pass.
Consent binds exact head and target; observed base is evidence, not immutable
consent. A human GUI click is not required. Preserve documented scope exemptions
without inventing cycle passes; diagnostic automation limits do not forbid this route.
This does not broaden improvement-batch admission or activate automatic merges;
unavailable native CI/base guards retain work as `completed_unmerged`.

Always evaluate diff coherence, behavior/interface/contract/test traceability,
migration impact, direct downstreams, configured CI, and final orchestrator
integration. Provider overlays or explicit Project Policy may add bounded review;
the core does not require repeated self-review or a human reviewer.

For report-only shadow CI, verify the run, revision and artifact first.
`budget_exhausted` alone means incomplete coverage (exit 2). Keep finished
results and give unfinished checks zero credit for execution or reuse. Do
not rerun the suite, request repair or reopen gates on that signal alone.
A completed failure takes precedence (exit 1): hold affected work for its
owner. Missing or mismatched provenance makes the comparison unavailable
even if the report job succeeded. Check required CI independently on the
current base; missing, stale or failed checks block integration. Shadow
results confer no merge authority.

### Release

Apply when producing or publishing a releasable artifact. Record version,
release notes, compatibility/migration, artifact identity, approvals, and
applicable provenance. Planning does not authorize publication.

### Deploy

Apply when changing an environment. Record preview/plan, ordering, migrations,
health evidence, rollback/recovery, owner, and approval. Never perform an
external deployment without explicit authorization.

### Operate

Apply to running systems. Record ownership, health/readiness, applicable logs,
metrics/traces, alerts, incident path, capacity/cost signals, and post-deploy
verification.

### Maintain/Retire

Apply to public or long-lived systems. Record runtime/dependency EOL,
vulnerability intake, support/deprecation, migration, retention, ownership
transfer, access removal, and decommission evidence.

## QA

At evidence checkpoints, call `qa` in scoped mode with touched files, imports,
manifests, packages, tests, specs, downstream contracts, and Engineering Profile
Capability Requirements. Use project-selected authorities; do not install tools.
Unrelated pre-existing findings do not fail scoped work. Explicit full audits
remain user-requested.

QA returns a human summary plus structured Gate Result evidence for each
applicable Capability Requirement.

## Delegation And OpenCode

Load relevant skill guidance once; avoid phase-by-phase prompt injection or
copied skill bodies. Re-read and validate current committed Initiative authority
after compaction; use its manifest with `dbsctrctl initiative-check --manifest`
and obtain a fresh `initiative-receipt --manifest` before launch. Missing, invalid
or stale authority blocks readiness. Preserve opaque native state;
tool/delegation budgets never waive gates, privacy,
evidence or exact approvals; report unavailable capability rather than invent it.

DBSCTR retains the current primary and may delegate bounded helpers under native
permissions. Helpers never register or own independent DBSCTR slices, stage,
commit, push, deploy or declare gates passed. Independent slice orchestration is
deferred. Give explicit ownership and off-limits paths; serialize overlap. The
primary reconciles results, reviews, validates and owns lifecycle state/delivery.
Preserve Build-Claude's Vertex-only and Build-GPT's OpenAI-only helper routes;
native controls use model-inheriting helpers. No automatic cross-provider fallback.
Do not infer authority from skill name, model, tab label or unavailable tool.

Consume Discovery's [delegation handoff](references/delegation-handoff.md)
by default. Recheck runnable tasks against the actual checkout, permissions
and cycle bounds. Give each helper its owned paths, inputs, test authority
and return condition. Use the existing dependency and CI evidence rather
than asking the operator to distribute the work or repeating a qualified test.

For the managed draft-only batch route, Build prepares each slice's checkout
and runs `draft-worker-batch preview`. Present that single review and carry
its claims, timestamps and exact batch approval into `draft-worker-batch
accept`. Use `draft-worker-batch build --grant GRANT` to advance or resume
the same batch. Report each session ID next to its slice. Registration is
performed by the runtime; do not collect another `begin` approval from each
worker. If the preview has changed, show the material change before
collecting consent. A session opened by `Continue the approved DBSCTR
Initiative activation <id>` runs `dbsctrctl status` and
`dbsctrctl draft-worker-batch scope`, then follows this skill for that
slice alone.

Plan is read-only and ends with a Build Handoff. Build verifies source and
artifact freshness before writing. Request the mode change in the same conversation,
not another checkout/session as a workaround. Todos hold current state; specs and
Git are durable authority. File access never overrides lifecycle authorization.

### Primary model continuity

If the primary model changes or its binding cannot be verified, apply existing
model, provider, variant, original-session and role constraints to the affected
actions and their dependencies. Hold a mismatched or unverifiable model-bound
step and work that depends on it. Continue independently authorized work only
after checking prerequisites, permissions, ownership and unresolved effects
that could affect that work.

Keep session and worker settings, approvals, claims and existing grants
unchanged. No fallback, replay, new authority or automatic switch. Keep exact
batch and worker bindings and operator proof requirements. When the required
binding is restored, revalidate identity and current state, then resume from
verified evidence in place.

Report the precise blocked action, what is still proceeding, any decision needed
and the next step. If nothing eligible remains, say so.

## Critical-Path Profiling And Safe Concurrency

On a supporting helper with activated cycle telemetry, the primary marks its
activity before work or a pause with
`dbsctrctl phase-span --cycle-id ID --sequence N --from STATE --to STATE --json`.
Use `implementation` for local work, `remote_proof` for enrolled proof, and
`delivery` for publication and accounting. Mark `operator_wait` before seeking
approval and `external_wait` only for a separate required decision. Resume into
the actual work state; ordinary tool and CI waits remain work. Confirm continuous
registration handoff with sequence 1 from `implementation` to `implementation`;
when continuity is uncertain, use `unknown`. Replay only the last identical
marker. Seal from `delivery` to `completed` after the authoritative completion
or separately approved receipt. Missing timing cannot block accounting; never
repeat a lifecycle action to recover a timing sample.

When diagnosing cycle wall time, a validated Build primary may bracket material
lifecycle work with `dbsctrctl phase-span` start and finish events. Declare only opaque span
identity, phase/operation class, dependencies, repository-relative ownership,
attribution, and final result. The helper owns timestamps and returns a path-free
compact profile. Unsupported automatic tool or subagent timing remains
`unavailable`; never infer a full critical path from message persistence times.

When benchmarking or authorizing non-obvious concurrency, submit the complete
candidate graph, completed-node set, and exactly one reconciliation node to
`dbsctrctl execution-dag`. The reconciliation node depends directly or transitively
on every worker. The helper validates operation classes, dependencies, cycles,
risk, and ownership overlap. The helper does not dispatch
work: the primary runs only returned ready nodes with permitted parallel tool
calls or bounded helpers, records finish spans, then
resubmits completed worker IDs. Only the
returned reconciliation node may integrate results and rerun affected validation
before dependent gates pass. A failed node follows normal gate
remediation and is never hidden by an automatic serial retry.

`benchmark` mode authorizes only the repeatable fixture. Real `concurrent` mode
remains forced serial until `dbsctrctl execution-benchmark` records at least
five successful post-warmup pairs bound to one committed fixture/blob, equivalent
required-gate digests, at least 10 percent lower median wall time, and no added
remediation rounds. The helper executes and times the committed fixture; callers
never submit benchmark durations or outcomes. Critical cycles,
uncertain dependencies, and overlapping independent ownership always remain
serial. DBSCTR adds no separate worker cap after independence is proven.

## Evidence And Git

At cycle start, use Worktrunk to create isolation, then register the explicit
checkout with `dbsctrctl begin --plan PATH` to record
schema version, committed Engineering Profile identity, explicit gate
applicability, HEAD, branch, upstream, worktree status, pre-cycle ahead commits,
Method Revision, gates, and Artifact Reviews. Use low-level `start` only for an
already prepared clean worktree. This baseline defines which commits the cycle
owns and whether an automatic Final Push can be safe.

Evidence checkpoints and coherent Gate Commits are mandatory when a gate changes
files. On a qualified helper, `dbsctrctl validate` can run affected checks on
settled edits in an active cycle with an enabled validation enrollment. It
records execution receipts without changing gates. A receipt, a plan, or a
successful exploratory run is not a gate pass.

1. Inspect status, diff, and recent log. Plan the exact outputs, including
   documentation. Use `dbsctrctl evidence-plan --gate GATE`
   at the checkpoint to identify reusable executions and missing, stale, or
   unavailable work. The plan is read-only and does not check predecessor order.
2. Work in predecessor order. Reference only a passing execution that the
   helper admits for the current scope and authority and that covers the gate's actual
   obligation: `dbsctrctl reference-evidence GATE --of ID [--path FILE ...]`.
   Supply `--path` when referencing a receipt. Each gate keeps its own evidence
   decision; do not pass another gate's evidence ID to `set-gate`. Reconcile
   affected-scope QA against the required work, and use `dbsctrctl record-evidence`
   to run and capture only what an admissible reference does not cover, including
   stale work that needs replacement. If reuse is unavailable, use the existing
   direct authority when permitted; report unresolved capability gaps without
   lowering the obligation. Affected evidence does not replace required
   current-base union validation, final-source validation, or native CI.
3. Stage only intended files; never stage secrets, unrelated drift, or known
   failing required work. Stage for a Gate Commit only after its gate or small
   adjacent gate group passes.
4. Use `dbsctrctl gate-commit --gates ... --paths ...` for each coherent
   change. Group adjacent gates only if each decision covers the same exact
   output set at this HEAD. Split different sets. Verify staged and committed
   paths, modes, blobs, commit ID and remaining edits. Never create an empty
   commit or attach evidence retroactively. Use `caveman-commit` for message
   formatting, preserving required repository metadata and trailers.
5. After the last Gate Commit, including changelog and reconciliation, read
   `dbsctrctl status --json` once. In predecessor order, follow each gate's
   current evidence ID to its commit or capture HEAD. Keep valid commit
   bindings and policy-retained evidence. Finish outstanding no-file gates
   here. Refresh an earlier unbound prerequisite only if stale. Prefer an
   admissible reference, then run only missing authorities. Check final-source
   requirements before Final Push.
   If inputs change or a failure supersedes evidence, stop, preserve attempts
   and reassess affected gates and dependents. Reconciliation still needs
   fresh review and union checks. Never loop on Final Push.

For schema-3 cycles, execute a project-selected authority through
`dbsctrctl record-evidence GATE --authority NAME [--path FILE ...] -- PROGRAM ...`.
This nested authority execution is permission-gated. The helper runs
an argument vector without a shell, stores only conservative metadata and safe
allowlisted output, withholds everything outside its retain list and records
which rule withheld it, and binds passing evidence
to the exact validated path/blob set and its Gate Commit. Do not place secrets in command arguments merely because the
record sanitizes them; use the project-owned secret wrapper and inherited process
environment. `--path` names outputs. Equal trees alone cannot establish
equivalent inputs. Across HEADs a direct execution needs a retained binding
under the applicable declaration; a snapshot receipt needs the owner's
current scope check. Respect `evidence_head_advanced` and
`uncommitted gate evidence HEAD is stale`.

On Linux the authority runs in the sandbox of the evidence checkout isolation
contract (`docs/specs/dbsctr_v3_lifecycle/features/evidence-checkout-isolation.md`):
a read-only host view, no network and writable scratch only under `TMPDIR`, and
ignored files such as `.venv` are not in the candidate. Select the approved
installed program by absolute path. For Python verify the supported version,
`sys.prefix` and installed test dependencies against the project lock. Keep
the virtual environment's own `bin/python` launcher even if it links to a
base interpreter. Never search neighboring checkouts, activate, copy, sync
or install an environment, add live import paths or grant writable host
access. Report missing capabilities, including `program_unavailable` and
isolation refusals, without substituting another interpreter.

Source validators and inheriting children default to `PYTHONDONTWRITEBYTECODE=1`
only when unset and undeclared. Preserve explicit values (including empty),
declared absence and runtime environments. For `-I` or `-E`, include `-B`
when defining the command; never rewrite approved argv. Use
`-m pytest -p no:cacheprovider` or `ruff --no-cache` and direct disposable
output to private `TMPDIR`. Keep `uv run`, `pre-commit` and other managers
that download packages or write a home cache out of evidence. A zero exit
cannot excuse candidate changes or source drift.

### Validate the settled tree once

When the approved plan declares `tree_proof`, keep focused TDD and all
declared local checks in that sandbox with the 600-second maximum. After the
last Gate Commit, including reconciliation and documentation, have the
consumer owner reuse or run one remote GKE Dagger validation for the settled
tree and `check_plan_digest`. Leave in-flight work with its owner. Run
`dbsctrctl record-tree-proof --json` before Final Push. Require verified
`tested_tree_sha` equal to `HEAD^{tree}`, `overall_ok` true, and successful
tests, coverage, typing and every additional check. This command only reads
the verifier. A missing, stale or failed result holds publication. Retain
attempts and recheck changed inputs. Keep credentials out of local checks.
Proof confers no gate, protected merge, deployment or activation authority.

Reuse only a current, complete result bound to the same repository, settled
tree, approved profile and plan, producer, runtime, and toolchain. A receipt
check does not rerun the suite.
If matching proof is missing, leave any in-flight run with its owner. The producer
owns any new run. A changed tree or material binding requires fresh proof and
fresh affected checks; do not substitute a heavy local run for unavailable
remote evidence. Unenrolled cycles keep their configured validation route.

For failed remote, PR, or Merge Queue checks, retain the failure and authenticate
the exact tested candidate and producer before diagnosing it. For a qualified
mechanical remedy, follow `dbsctr-pr-review`'s supervised `ci-repair` procedure:
require exact `repair_digest` approval for each attempt before reserving or
editing. The durable limit is three attempts per problem across heads and
restarts.
Recheck affected gates, eligible proof, and required native CI after the repair.
Stop on green, uncertain diagnosis or unsafe remedy, material scope change,
expired approval, missing authority, lost custody, or exhausted budget.
Unattended repair remains deferred.

### Publish the validated source

The primary alone stages, commits, and pushes. If hooks reject a commit, fix the
issue and create a new commit; never bypass hooks or rewrite published history.

After all required gates pass and the operator's goal or approved delivery plan
authorizes publication, perform one Final Push with `dbsctrctl final-push`
without another confirmation when the worktree is clean and only cycle-owned
commits are ahead. The authorized delivery scope covers only the recorded
feature-branch push and verified draft pull request into the protected base
branch; direct cycle delivery to `main` is prohibited. Verify synchronization and
report pushed commit IDs plus the draft pull-request URL. Draft delivery leaves
the recorded original checkout untouched.

If the operator already merged a GitHub PR externally, use
`dbsctrctl complete-external --pr-number NUMBER --expected-head OID --expected-merge OID`
after the existing completion gates pass. `--preview` verifies without completing;
`--cycle-id ID` verifies/retries an already externally completed record. The helper
checks authenticated PR identity and exact-tree delivery, including a squash,
while retaining source/evidence and granting no cleanup authority. For a
qualified individual-commit rebase, explicitly select `--proof rebased_commits`.
That source capability preserves original evidence, verifies landed changes and
their native introducing PR, and retains source objects under a private evidence
ref. Changed hashes alone do not reopen development gates. Unsupported/missing
correspondence retains work; cleanup separately rechecks mapping, source custody
and every existing non-history guard. Managed capability qualification is required
before consumer use. Never rerun Final Push to recreate an already merged PR or
hand-edit its cycle to completed.

Stop before push when HEAD is detached, no upstream exists, the destination
changed, pre-cycle ahead commits would be included, required evidence failed,
force would be needed, or repository policy requires another approval.
Never force-push automatically.
The separately enrolled coordinator may refresh only a task branch whose immutable
grant permits it, with retained source commits and an exact old-head lease. This
does not authorize an agent to force-push or rewrite default/control refs.

For a DVC-relevant cycle changing `*.dvc`, `dvc.yaml`, `dvc.lock`, `.dvc/config`,
or `.dvcignore`, run `dvc status`, couple changed outputs with their metadata,
and obtain separate approval for `dvc push`. After it succeeds, use
`dbsctrctl record-dvc-push` to bind its evidence to current HEAD. An unrelated
cycle in a DVC repository needs neither DVC execution nor push evidence. Never
hide the DVC external write inside standing Git-push authorization.

## Final Response

Lead with outcome. Include applicable modules and gates, validation evidence,
changed files, residual risks, blockers, accepted risks, deployment/restart
requirements, Gate Commits, and Final Push outcome. Stop for unresolved context, failed required
evidence, unsafe ownership overlap, or destructive, irreversible, external,
costly, or materially expanded action requiring approval.
