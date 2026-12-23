# DBSCTR V3 Lifecycle Engineering Profile

| Field | Default |
|---|---|
| Deliverable | Shared lifecycle skills, routing, modules, helpers, tests, and conforming runtime harness contracts |
| Owner | Dotfiles owner |
| Languages/frameworks | Language-neutral Markdown prompts; Python helpers and contract tests; TypeScript OpenCode adapters |
| Modules | Python, Shell, Mojo, Security, Data, Cloud, ML/AI, Analytics, Web/UI |
| Runtime/platform support | Delivered OpenCode harness and planned Codex peer on the managed dotfiles environment; CPython `3.14` (`>=3.14,<3.15`); Bun for OpenCode adapters |
| Compatibility | Unversioned lifecycle skills; current Method Revision `3.30` and record schema 5; schemas 3/4 remain readable without implicit migration; V1 removed; V2 source archived |
| Trust/data | Git specifications contain sanitized durable authority; transcripts, credentials, machine paths, and private runtime identity stay outside Git |
| Delivery | Feature branch and draft pull request; managed local deployment only after affected gates pass |
| Authorities | Affected `pytest`, Python compilation, Bun execution, rendered chezmoi configuration, Git fixed-commit inspection, and configured runtime smokes |

Existing active cycles remain bound to the profile path recorded in their Cycle
Record. New cycles use this file.

## Linux evidence checkout isolation

`record-evidence` checks `/usr/bin/bwrap` on the host before entering the
user namespace. The backend must be owned by host UID 0 and must not be
setuid, setgid, group-writable or other-writable. If its owner is unmapped
inside the namespace, Linux reports the configured overflow UID there.
An inside-namespace UID comparison cannot prove host ownership. See
[evidence host ownership](features/evidence-host-owner.md) for the
verification contract.

## Rebased delivery source slice

The [completion reconciliation extension](features/workflow-completion-reconciliation.md)
is also critical-risk Python/Security work. It adds a versioned private proof
reference without rewriting original registration, commits or failed evidence.
Existing historical schemas and delivery proofs retain their meanings; unsupported
writers must refuse new custody. Kernel, Review/Integrate and Maintain/Retire are
required for source; Release/Deploy/Operate remain source-only N/A. Installed
compatibility and first-consumer recovery belong to the separate rollout plan.

[Verified rebased delivery](features/rebased-delivery.md) is a critical-risk
Python/Security extension because its receipt participates in retirement
eligibility. The source slice preserves the six-phase workflow, historical
GitHub schemas 3/4/5 and version-1 exact-tree receipts while specifying an explicit
version-2 correspondence proof and private original-source retention. Native Git
and existing authenticated GitHub metadata are the proof authorities; a mapping
or final-tree resemblance alone is insufficient. Unsupported transformations
remain retained rather than partially attributed.

Kernel, Review/Integrate and Maintain/Retire gates apply. Release, Deploy and
Operate are not applicable to the source-only draft PR, with managed installation,
native-route qualification and consumer activation separately required. No new
runner, merge queue, repair transport or host policy is activated. The feature
owns canonical visual evidence and compatibility/retention obligations.

## Python typing policy slice

The [typing coverage feature](features/python-typing-coverage.md) is elevated risk:
shared instructions affect validation decisions. Its source slice changes existing
DBSCTR, Discovery and QA skill entrypoints and their contracts only. Project
profiles retain command, environment, scope and diagnostic authority. Tests and
notebooks are included when full coverage is selected; scope accounting, completed
analysis and diagnostic cleanliness remain independent outcomes.

Kernel, Review/Integrate and Maintain/Retire gates apply. Release, Deploy and
Operate are not applicable to this source-only draft PR: it publishes no package
and installs no instructions. Exact managed installation and consumer qualification
follow verified merged source through the existing distribution workflow. Preserve
unrelated installed specialist routing and files. Existing publication and skill
contract tests are the validation authority; no new skill or lifecycle schema.

## Bounded Forgejo local-only contract

The approved [local-only feature](features/forgejo-local-registration.md) extends
this context with typed Initiative manifest/receipt schema 2 and native Cycle
Record schema 6 for explicit Forgejo local-only registration. It preserves
existing GitHub schema 1/5 behavior and historical supported records. Controlled
read-only HTTPS Git fetches establish the selected comparison base; local
completion records exact validated source without network activity. Reviewed
manual delivery is a separate explicit Git operation. New local records confer
no push, draft, merge, release, deployment, publication or removal authority.
Remote Forgejo automation remains blocked under
[the complete feature](features/forgejo-support.md).

The support slice is critical risk, uses Python and Security modules, and retains
the existing public support-PR delivery path. Its source cycle marks Release,
Deploy and Operate not applicable with explicit source-only reasons; it neither
publishes an independent package nor installs or activates unmerged source.
Other gates remain required. Approved installation of the merged helper on the
current computer and bounded first-consumer qualification remain required in a
separate rollout plan before consumer use; they do not circularly block the
source cycle's Final Push. Credentials,
private origin/account selections and runtime evidence stay outside public Git.

## Offline shared landing

The [frozen batch claim](features/integration-coordinator.md#frozen-batch-claim)
is critical-risk Python and Security work in the existing local Git owner.
Use real disposable Git refs, isolated worktrees, injected evidence and
process interruption tests. Preserve unclaimed batch schemas 1/2, historical
Cycle Records and pending recovery; older readers must reject claimed state.
The [source plan](../../initiatives/dbsctr-delivery-lifecycle/SHARED-LANDING.plan.json)
requires the kernel, Review/Integrate and Maintain/Retire. It adds no public
command or service. Release, Deploy and Operate are inapplicable to that
draft. A live producer, cross-clone exclusion and native provider guards
need their own qualification before use.

## Visual Evidence

The local-only feature owns the canonical visual evidence and Text Equivalents:
Boundary is required as an ownership table; Interaction is required as an ordered
handoff table; State is required as a transition table; Data/trust is required as
a directional transfer table; Schema is required as a version/relationship table;
Dependency/deployment is required as a delivery dependency table. Quantitative is
not_applicable because this profile makes no measured comparison or threshold
claim. Canonical source and owner: the linked feature and lifecycle maintainer.
Update those tables with any represented contract change rather than duplicating
them here.
