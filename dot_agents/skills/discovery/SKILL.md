---
name: discovery
description: Discover and persist a DBSCTR-ready bounded context or multi-context Initiative, profiles, behaviors, contracts, risks, and validation strategy.
---

# Discovery — DBSCTR V3

## Outcome

Reach implementation readiness for one bounded context or an Initiative delivery
slice, then persist the authoritative specifications so DBSCTR can proceed
without repeating discovery.

Discovery retains the current primary and may delegate bounded helpers under
native permissions. Helpers research or write explicitly owned docs artifacts;
they never implement source or own independent DBSCTR slices. Loading this skill
never selects another agent or grants its permissions.

Readiness means no unresolved question can materially change scope, behavior,
interfaces, safety, delivery, or validation. Skip the interview when existing
artifacts satisfy that test. Do not use for tiny unrelated changes.

## Initiative Triage

Route broad input into Initiative Discovery when it spans multiple bounded
contexts or repositories, needs independent delivery slices or release groups,
or cannot be made compaction-safe in one context artifact. Otherwise retain the
single-context workflow.

For an Initiative, the current coordinator repository owns
`docs/initiatives/<slug>/README.md` and `MANIFEST.json`. Assign every material
requirement, constraint, decision, risk, idea, and non-goal a stable `INT-NNN`
ID. Record its kind, disposition, and artifact or slice coverage; never copy raw
transcripts, credentials, URLs, machine paths, or transient Herdr identities.
Propose one home repository and dependencies for each bounded context, then get
user approval for the complete context map before starting Context Discovery
lanes. No material statement may remain uncovered unless explicitly deferred or
rejected.

Include a [delegation handoff](../dbsctr/references/delegation-handoff.md)
by default. Show which tasks can run now, which must wait, and the reason
for each dependency. Recommend bounded helpers or separate sessions when
ownership and capabilities permit them. For one writer, explain briefly
why the work stays together. The operator need not request delegation.

For a managed draft-only worker batch, delegate the claims document to the
discovery writer as the delegation handoff's draft-only section describes:
per slice the prepared `cycle_id`, `risk`, `write_set`, `shared_resources`
and worker route. Build prepares the checkouts and
presents one `draft-worker-batch preview` covering the selected dependency
graph, worker routes, checkout claims, projected documents and shared
resources, with the expiry and exact batch approval digest. Apply the
individual registration procedure below only to work outside this batch.
A Plan session must stay within its native permissions.

Choose `CLAIMS.json` or committed `docs/initiatives/<slug>/claims/<slice_id>.json`
files containing one claim value each. Keep one owner per file and shared
resource. A worker may import only its own declared claim. Prefer disjoint
`docs/specs/<context>/changelog.d/<cycle_id>.md` entries for concurrent work;
each has the same contents and review requirements as the shared changelog.

For an independently enrolled remote validation profile, bind `tree_proof`
with `schema_version: 1`, `authority_id` and `check_plan_digest` in the
applicability plan. Assign focused local evidence and the remote tests,
coverage and typing scopes explicitly. Verify the consumer owns the producer,
verifier and policy before enrollment. Retain all existing local obligations
unless a reviewed policy change replaces them.

Within an Initiative, each slice's `execution_owner` is `discovery` or `build`;
only Build-owned slices issue launch receipts. Discovery owns approved normative
contracts, acceptance criteria, dependencies and scope. A material implementation
finding returns `readiness_reopened` to Discovery before those artifacts change;
Build records completion evidence after implementation. Reviewer helpers report
gaps read-only and whole-cycle QA remains with the primary.

Run project-selected publication checks before receipt, preflight, or push.
Validate the exact candidate artifact set, including documents carried by import
closure, against the repository's existing privacy and public-content authority.
Include new files in that authority's input; for a Git-index inventory, stage only
the intended additions before checking so untracked artifacts cannot be missed.
Reuse that authority; do not invent a second denylist. A manifest/provenance check
does not establish publication safety. Missing or failing required checks block
publication readiness and must name the failing authority and affected files.

Use `dbsctrctl initiative-check --manifest PATH --json` after every material
manifest change. A slice is ready only when it has stable requirements,
dependencies, and artifacts. Immediately before
promotion, use `dbsctrctl initiative-receipt --manifest PATH --slice ID --json`.
A changed manifest digest invalidates earlier readiness. Before asking the operator
to approve registration, a Build primary invokes `dbsctrctl begin` with explicit
Initiative arguments and `--preflight` in the selected explicit task checkout.
Worktrunk creates that checkout; lifecycle registration never allocates it.
Codex CLI and Desktop can keep the current conversation while targeting that
checkout through explicit command working directories and absolute file paths.
Desktop attachment and conversation relocation are not readiness prerequisites;
this targeting does not establish native session location or identity.
Preflight checks real feasibility without collecting approval or creating a cycle.
Specification readiness alone is not launch readiness. Resolve
reported blockers first; never ask for a preliminary Discovery publication merely
because its local branch has no upstream. Same-repository draft delivery carries
approved documentation into one implementation PR. Plan reports launch feasibility
as unverified until Build can perform this check; it does not probe denied tools.
Require explicit approval for that digest-bound slice. Present the preflight
scope, risk, target and launch digest and ask for chat approval. After approval,
Build may run the exact registration command with `--expected-launch-digest`
and `--approval agent-confirmed`; provenance is a caller assertion, not verified
operator identity. The default interactive terminal path remains available:
the operator enters `BEGIN CYCLE_ID LAUNCH_DIGEST` in their own terminal.
The CLI rechecks authority before registering; changed state requires renewed
approval. Agents must not synthesize terminal consent or create a pseudo-terminal.
General continuation and native shell permission are not plan-specific approval.

For an opted-in user, eligible ordinary local and Draft PR slices can use a
retained exact Discovery approval. Build prepares `begin --preflight
--review-discovery` for each selected scope. Review the bounded set with
`dbsctrctl discovery-approval --preflight --launch-preview FILE`, repeating
`--launch-preview` for each slice. The operator confirms the reviewed
`--expected-scope-digest` once in their own terminal and retains the returned
approval digest. Each covered slice uses that digest with `begin
--discovery-approval` and a freshly validated launch. If authority is missing
or the material scope changes, use the current explicit approval procedure.
Existing gates and separate hosted delivery permissions apply.

For the separately qualified `reviewed_launch` route hand Build one closed
selection of named launches, with dependencies, targets, checkout identities,
risks, plans, claims, limits and stop rules. Show all members and the permission
to advance only clean unregistered checkouts in one native review. Keep the
verified choice linked to the originating task; continue by that selection,
never by searching for any usable approval. No terminal accounting or elapsed
approval deadline. Until native proof and the installed consumer qualify
together, report `review_unavailable`; offer exact review separately.

The custom child-session launcher is retired. Continue the registered cycle with
its explicit checkout as the operation target; do not infer that changing shell
cwd retargets a session. If native tools cannot access it, retain work and report
the capability gap rather than manufacturing an attachment or identity.
Plan records a handoff and never implements. Ordinary begin, compressed prose,
and Herdr state are never readiness authority. Discovery continues for unfinished
slices serially in the primary. Independent slice orchestration is deferred;
bounded helper delegation does not register or launch another cycle.

## Native checkout reuse

An eligible clean linked checkout may be reused; Discovery-to-Build is not a phase boundary
requiring another environment or data copy. Current registration requires
`HEAD == approved remote base` before import. Preserve unmerged Discovery authority;
when that prevents reuse, prepare one code-only Build checkout through Worktrunk at
the freshly fetched approved base and set its intended upstream. Import the
complete changed-document closure through the existing Initiative route after
fresh receipt/preflight and exact approval. Never reset authority, publish docs
prematurely, invent resume semantics or claim a shell directory change retargets
the conversation. Preserve native permission and workspace boundaries.

## Retrieve

1. Read project instructions and matching specs, ADRs, manifests, lockfiles, CI,
   task runners, configured validation, and relevant source.
2. If `graphify-out/graph.json` exists, check its recorded commit, run one
   targeted query, and verify useful claims against source. Fall back immediately
   when the graph is stale, weak, or irrelevant.
3. Record configured quality commands, authorities, baselines, suppressions,
   unavailable checks, and capability gaps. Do not install or prescribe tools.
4. Update an existing bounded context instead of creating a duplicate.

Search again only for a missing owner, interface, flow, term, artifact,
authority, or downstream contract.

## Engineering Profile

For new or materially revised contexts, persist stable defaults in
`docs/specs/<context>/PROFILE.md`. Existing README-based profiles remain valid
until that context is deliberately migrated. Persist:

- deliverable kind and accountable owner
- languages, frameworks, and applicable modules
- supported runtimes, platforms, and environments
- public API, CLI, schema, configuration, and data compatibility commitments
- trust boundaries and sensitive-data classification
- release, deployment, operational, maintenance, and retirement obligations
- project-selected quality and security authorities

For the current cycle, record only overrides:

- affected scope and downstreams
- risk: `routine`, `elevated`, or `critical`
- delivery intent: local, merge, release, or deploy
- changed profile values and candidate Gate Statuses

Before Build starts a new DBSCTR V3 cycle, produce an artifact-ready applicability
plan naming the committed Engineering Profile and every gate. Kernel gates and
Review/Integrate are required; each `not_applicable` completion gate has a reason
tied to the Engineering Profile. Build persists this JSON under the checkout's
Git-ignored `.dbsctr/plans/` directory and passes it to
`dbsctrctl start --plan PATH`; Discovery does not parse Markdown
at runtime or fabricate a profile identity.

Risk guidance:

- `routine`: localized, reversible, and no material public, production,
  sensitive-data, security-boundary, money, or safety impact
- `elevated`: public compatibility, migration, external integration, production,
  sensitive data, material reliability/performance, or security-boundary impact
- `critical`: irreversible loss, broad outage, regulated exposure,
  authentication/authorization failure, material financial impact, or safety harm

Risk may rise with evidence but never falls silently.

## Python typing contract

When Python typing is relevant, the project profile records checker command,
version, configuration and authority; supported targets, environments and
dependencies; source ownership; evidence location; and acceptance criteria.
Honor an explicitly selected ty migration without changing unrelated projects'
tool choices. Record temporary compatibility checks and retirement criteria in
the consumer profile; keep detailed checker comparisons out of the shared kernel.

For selected 100% coverage, define an independent inventory of all owned Python,
including production code, tests, fixtures, scripts, notebooks and relevant new
files. Inventory generated, vendored, archived and reference artifacts explicitly;
ownership and approved scope govern disposition, not diagnostic volume. Exclusions
need authority and rationale and never count as checked. Bind each artifact to
every required environment, including nested projects and notebook metadata.

Define evidence for completed analysis separately from diagnostic cleanliness and
Any/unknown or suppression exposure. Notebook checking needs supported analysis or
verified cell-to-source mapping and producer/consumer type flow; unsupported
inputs remain gaps. Type checking does not authorize notebook execution.

For staged migration, establish coverage and a conflict census before broad
refactoring. Specify separate setup and remediation acceptance: complete analysis
may retain failing diagnostics, while a required typing gate still needs its own
passing evidence or an explicit lifecycle exception. Missing scope, environment
or acceptance decisions prevent readiness; planned capability work stays visible.

## Interview

For each round:

1. State readiness and the largest material uncertainty.
2. Ask 3–5 questions whose answers can change scope, risk, behavior, interfaces,
   delivery, or validation.
3. Prefer concrete options when known; use open questions for motives,
   tradeoffs, and risk tolerance.
4. Update the working summary and challenge consequential vagueness.
5. Stop when no unresolved question can materially change implementation choices.

Cover only what applies: problem and success; stakeholders and downstreams;
goals and non-goals; bounded and adjacent contexts; domain terms and events;
workflows and integrations; compatibility and migration; security/privacy;
failure, recovery, rollback, observability, operations, maintenance, retirement;
validation; delivery intent; and parallel ownership.

## Artifacts

Every cycle reviews README and CHANGELOG. `README.md` contains stable
bounded-context truth and changes only when durable domain, behavior, interface,
contract, profile, or validation truth changes. It contains:

- overview, problem, goals, and non-goals
- Engineering Profile defaults and current-cycle overrides
- ubiquitous language, entities, values, events, sources, and sinks
- implementation-free Given/When/Then behavior
- architecture/data flow and concrete interfaces
- contracts, risks, Gate Ledger, and validation strategy
- facts, assumptions, accepted risks, and unresolved decisions

When creating or materially updating a Normative Specification, load
`../dbsctr/references/spec-visuals.md`. Its Visual Evidence Plan must decide each
concern explicitly, include accessible Text Equivalents for required visuals,
and reject decorative or unsupported quantitative charts.

### Conditional Product Intent

When the Engineering Profile establishes product-facing behavior, first select
and reference the existing authoritative Product Intent artifact. Only create or
update `docs/specs/<context>/PRODUCT.md` when no existing artifact satisfies the
contract. Product Intent contains durable users/stakeholders, problem and desired
outcomes, non-goals, core journeys, success evidence, product constraints,
accessibility expectations, privacy/trust boundaries, compatibility, and
retirement obligations.

Do not create synthetic Product Intent for libraries, infrastructure, or internal
tools unless their profile establishes intentional user journeys. Product Intent
holds durable outcomes, not current cycle status, implementation design, or a
feature wish list. Never duplicate an existing authoritative product artifact.

The Gate Ledger enumerates Development Kernel and completion gates. Each has
separate Gate Applicability (`required` or reasoned `not_applicable`), Gate
Result, and optional user-approved Gate Exception (`deferred` or
`accepted_risk` with rationale, owner, and expiry/review condition).

Discovery never creates, reads, updates, or requires PM Kernel tickets. A direct
operator invocation of `pmctl`, `/pm-kernel`, or `/jira-ticket` is a separate
reporting workflow and cannot become lifecycle authority.

`CHANGELOG.md` records one compact entry per completed cycle with outcome,
evidence, Gate Exceptions, commits, deployment, and intended Final Push target.
The Cycle Record and final response record the actual push result. Keep facts,
assumptions, non-goals, and open risks distinct. Active Cycle Records live under
`.git/dbsctr/`; specifications and Git remain durable authority.

## OpenCode Execution

Use todos for current interview/artifact state and specs/Git for durable state.
Primaries may delegate bounded helpers under actual native permissions: Explore
for local evidence, Scout for bounded privacy-safe external facts, and a matching
discovery-writer for explicitly owned docs artifacts. Plan permits only read-only
research. Preserve Build-Claude's Vertex-only and Build-GPT's OpenAI-only routes;
native Plan/Build and Discovery-Coordinator helpers inherit the selected model.
Never send governed private content. The primary verifies artifacts and owns
readiness; helpers never register or own independent slices. Log routes and do
not infer authority from skill invocation, model choice or tab label.

Follow [Primary model continuity](../dbsctr/SKILL.md#primary-model-continuity).
Keep the original Discovery conversation and its restrictions.

Plan is read-only. When writes are unavailable, return artifact-ready decisions
and a Build Handoff without claiming files changed. Build verifies freshness
before persisting them. Request a Plan-to-Build mode change in the same conversation
when needed; do not prescribe another checkout or session as a permission workaround.

## Handoff

Report bounded context, readiness, Engineering Profile, applicable modules and
gates, the DBSCTR V3 applicability plan, remaining risks, next DBSCTR task, and
parallel-safe ownership. End a
read-only plan with a Build Handoff containing scope, constraints, affected
artifacts, validation, risks, unresolved decisions, and recommended Build agent.

Stop and ask when the bounded context is unknown, two interpretations change the
solution, destructive/external action lacks approval, or ownership overlaps
cannot be serialized.
