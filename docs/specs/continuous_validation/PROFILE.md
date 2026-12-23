# Continuous Validation Engineering Profile

| Field | Default |
|---|---|
| Deliverable | Portable Python runner, versioned repository adapter and repository-owned Dagger checks for advisory development feedback and staged CI qualification |
| Accountable owner | Dotfiles owner; repository maintainers own check definitions and validation authorities |
| Languages/frameworks | CPython `3.14` (`>=3.14,<3.15`) for root runner/tests (isolated `dagger_runtime` retains `>=3.12,<3.15`), Python Dagger SDK and native checks, native subprocess backend for host checks, JSON requests/results/events |
| Applicable modules | Python, Security and Cloud/platform for the executor; Shell when changing shell semantics |
| Runtime/platform support | Native ARM64 Linux workstation VM with rootless Podman for Dotfiles AI CI. Hosted Linux amd64 and other targets require independent qualification. Consumer-owned remote execution has its own contract below. |
| Compatibility | Versioned closed runner/adapter protocol; explicit snapshot/check/lane identities; preserve repository-owned test, affected-selection, coverage, and vulnerability authorities |
| Configuration | Default-off feature flag plus private per-worktree enrollment; distribution owns concrete settings, managed installation, and service configuration |
| Trust/data | Check definitions execute repository code only after enrollment. Source snapshots, logs, credentials, absolute paths, runtime/session identities, and observation storage remain private. Published documents and summaries are generic and sanitized |
| Agent boundary | Optional exact-session feedback through the owning control-plane adapter; check output is untrusted diagnostic data; native permissions and approvals remain authoritative |
| Gate boundary | Shadow observations stay advisory. Hosted requirements govern the pilot. Only the approved cutover admits independently verified CI decisions; the runner never owns Gate Ledger mutation, branch protection or merge authority |
| Release | Initial source slice creates no independently published package or image; later releasable artifacts require the Release gate |
| Deployment | Source/draft delivery and targeted optional setup are separate; explicit setup owns pinned local runtime resources, and per-worktree enrollment remains default-off |
| Operations | One host-wide admission budget, interactive priority, measured CPU and memory pressure, bounded private storage, explicit stop and recovery; new demand never interrupts committed CI |
| Maintenance/retirement | Exact supported-version pins and capability reprobes, dependency/EOL intake through existing owners, safe disable/uninstall, and explicit private evidence retention/removal policy |
| Quality/security authorities | Repository-selected affected pytest, Python compilation, publication/instruction checks, declared coverage and vulnerability authorities, plus real Dagger/native/feedback runtime smokes for activation |
| Product Intent | Internal developer infrastructure; no separate product-facing document required for the initial slice |

The current slice is elevated risk because it runs repository-defined checks and
may submit diagnostic input to an existing agent session. The runner owns neither
DBSCTR lifecycle semantics nor native session transport nor managed installation.
Those integrations remain with their existing contexts.

Version pins must identify the Python runtime, runner, adapter, Dagger CLI, engine,
SDK, selected images/tools, and session transport capabilities. A documented CLI
surface is not end-to-end activation evidence. Missing or incompatible components
report unavailable; ordinary checks never install or upgrade components, and
explicit setup uses reviewed pins. Beta-feature assumptions are not permitted.

## Local Runtime Platform Contract

| Concern | Current authority and boundary |
|---|---|
| Purpose and owner | Distribution owns the [managed executor](../dotfiles_ai_distribution/features/ci-executor-bootstrap.md). Continuous validation owns admission, snapshots, checks and evidence. The operator controls activation, recovery and disposal. |
| Topology | The dedicated non-login CI user owns the rootless Podman engine, private Unix socket, named cache volume and receipts. Lingering and generated systemd user units start the engine. The engine's privileged container does not authorize every workload to run privileged. |
| Declarative input and state | [Installer inventory](../../UPDATES.md), managed installer, frozen SDK project and lock, generated Quadlet definitions and CI-private last-success receipt. The module's workspace lock pins UBI 10 by digest per platform. |
| Plan and drift | `ci-executor` reports readiness without mutation. Unknown or mismatched pins, owner, platform, storage, socket or runtime prevent execution. Only explicit `ci-executor --apply` provisions or restores the engine. |
| Identity and secrets | No developer home, SSH agent, host control socket, implicit credentials or publisher/merge credentials in tests. Only verified owner PRs may run privileged locally. Forks and other actors use hosted Dagger. A session identifier alone proves no actor association. |
| Network | Private engine socket, no public listener. Account for outbound dependency resolution. Test code has no direct publisher or coordinator access. |
| Resource and cost bound | Start with one expensive execution, preserve foreground responsiveness and measure under the existing VM allocation. Enforce the bootstrap's 25 GiB total CI budget plus 8 GiB free floor independently of cache GC. Unknown capacity blocks growth. |
| Resilience and recovery | Keep unfinished or uncertain work charged to admission until reconciled. Never replace a running check with a newer request. Keep disposable cache distinct from private journals and receipts. |
| Rollout and health | Explicit opt-in for the shadow. CI qualification requires observed check execution and teardown on the pinned executor. Engine availability alone proves neither workload parity nor foreground responsiveness. |
| Rollback and retirement | Stop new admissions, settle work and disable enrollment. Use `ci-executor --stop` for verified engine shutdown even under disk pressure. Preserve private state until separately authorized disposal. Only the owner changes required checks. |
| Supply chain and maintenance | Dagger CLI/engine/Python SDK `0.21.10`, verified binaries, image digests, frozen runtime and workload dependencies. Reconcile all affected pins and repeat actual apply, capability and affected check qualification on each supported platform before accepting drift. |

### Dotfiles AI CI qualification

The [Dagger CI contract](features/dagger-ci-cutover.md) applies to committed
work on this executor. The Lima path retired with the macOS workstation.
The separate remote bridge and review extensions below grant no access to
the CI identity. Rootful operation needs an evidenced parity gap and a
separate owner decision. Keep raw logs and private measurements out of Git.

Use the root test group's locked `ty` (`0.0.95`) for changed Python and
affected callers/tests: `uv run --frozen --group test ty check <paths>`
with the owning project configuration and target interpreter. Bind SDK
and module code to their own frozen environments with `--python`; the
managed SDK uses Python `>=3.12,<3.15` independently of the workload matrix.
Require successful analysis and passing diagnostics for affected scope.
Record paths, environments, limitations and results in private cycle evidence.
Check the publication and instruction contracts, affected pytest suites and
actual native execution separately. No repository-wide coverage claim follows.

Codex CLI 0.163.0 active delivery and idle wake were exercised in a synthetic open
interactive fixture using exact computed nonces. Closed noninteractive execution
accepted queue input without consumption and is not qualified. Enrollment may
copy a strict operator-supplied qualification receipt, but the dispatcher still
checks version and freshness and never infers ordinary consumption from queue
acceptance. Desktop checkout work is supported independently of Desktop feedback.

The initial local-shadow activation did not include automatic lifecycle
checkpoint hooks. The follow-up below adds explicit per-task checkpoint
enrollment; installation still starts no login service or forever watcher. GCP topology, networking, spend and authoritative evidence
reuse require separately bounded delivery decisions. Current gate results and
runtime identities remain in private lifecycle/qualification evidence.

## Visual Evidence

The [context specification](README.md#visual-evidence) owns canonical visuals and
Text Equivalents. Boundary, Interaction, State, Data/trust, Schema, and
Dependency/deployment are required and represented there through an ownership
flowchart and contract tables. Quantitative is not_applicable because this profile
makes no measured performance claim. The context owner updates those representations
when profile boundaries, identity, feedback, platform, or activation contracts change.

## Checkpoint and CLI feedback follow-up

[SESSION-HOOKS.md](SESSION-HOOKS.md) selects Python, Security and ML/AI for typed
native agent feedback, plus the existing local-runtime Cloud controls for the
bounded pilot. The lifecycle owns post-success event production outside its
mutation guard; the executor owns private queue draining and freshness; native
control planes own existing-session lookup and delivery. Explicit enrollment
selects checkpoint and feedback capabilities independently. Installation remains
default-off, with no automatic worker/service start. Complete-identity receipts
are required for new parity qualification; older observations stay readable and
unqualified for that claim. Native credentials, transcripts and consumer identities
remain private; no paid provider evaluation is introduced.

## Optional Vertex review follow-up

[PR-AGENT.md](PR-AGENT.md) adds a separately default-off, controller-owned
advisory review capability. Python, Security, ML/AI and the existing local-runtime
Cloud controls apply. A pinned PR-Agent image reviews a bounded immutable patch
inside the existing local Dagger worker. Repository test adapters, selectors,
coverage and formal gates retain their existing authority.

Vertex uses the existing isolated credential owner and interactive authentication
on the operator's Mac. An explicitly selected authorized-user ADC may be passed
to the pinned review process as an ephemeral Dagger secret. This transfers a
refresh-capable credential into the isolated worker for that execution; it is not
a token-only or Mac-exclusive credential guarantee. No host credential directory,
implicit credential discovery or unattended interactive login is permitted.
Provider project, location, model and disclosure scope must be configured
explicitly before inference. The ordinary disabled path performs no credential
lookup, installation or provider call.

The source/install slice permits private runtime installation and bounded
offline or synthetic-provider qualification. It performs no live Vertex
inference, private-source upload or GCP provisioning. Real provider evaluation,
model quality and metered cost remain separately qualified activation concerns.
Existing exact-session transports may deliver explicitly opted-in advisory
completion references; successful review findings never become failed tests or
formal gate evidence. Local OpenCode is a feedback client, not an inference
proxy in this slice.

## Bounded storage repair

[STORAGE.md](STORAGE.md) defines the PY-03/PY-04 follow-up within this context:
readable bounded private journals, atomic observation-capacity reservation and
preserved request replay. Python and Security apply; runtime/provider topology,
dependency pins and feedback authority remain unchanged. The private format change
requires old writers to stop and makes enabled in-place downgrade unsupported.
Private deployment, operation and rollback qualification remain required before
delivery; Discovery documents do not establish those results.

## Bounded remote CI bridge extension

[remote-ci-bridge.md](features/remote-ci-bridge.md) defines an elevated-risk,
source-only extension using Python, Security and Cloud/platform guidance. Shared
code reuses the current runner, explicit default-off worktree enrollment,
repository adapter, checkpoint, observation, feedback and storage contracts. It
does not require the larger unmerged worker implementation or introduce a second
scheduler, policy service or gate ledger.

Use native Dagger `0.21.10` synchronization and execution/export RPC through a
private Unix socket forwarded over consumer-owned IAP SSH to an ephemeral
nonlogin CI-user relay. Python/SDK orchestration, snapshots, adapters and feedback
remain local; Linux containers run remotely. The selected operator explicitly
receives temporary full engine API capability for trusted jobs, not fixed-check
RBAC or hostile-code isolation. No engine-group membership, general Podman
permission, public TCP endpoint, new job codec, broker or remote SDK client is
introduced. Rootless engine operation is not assumed for this pin.

Keep the existing `dagger` backend, adapter/result schemas and private
`adapter_config.dagger.engine` Unix URI. A small `remote_engine` carrier pins one
prepared consumer control helper and an activation receipt for the repository,
route, runtime, resources and original budget, not a per-edit check allowlist.
One outer shared-runner guard owns the lease/forward around the ordinary local
adapter execute process; child SDK code opens neither another guard nor a lease.
The parent binds source/check/request identities to that lease as local evidence,
not native server attestation or a new child environment API. Descriptor
configuration is fixed before selection and excludes control/ephemeral metadata;
the verified per-pilot Unix URI is never rewritten at execution. Ordinary local checks
retain their 3,600-second ceiling; only an exact qualified remote-engine check
may use up to 7,500 seconds total, including at most 7,200 work and 300 cleanup,
within its original pilot window. Full-graph lane/partition receipts remain
external declared artifacts rather than a flattened single pytest identity.

The consumer owns installed controls, verified hard aggregate CPU/memory and
existing-disk quota, one initial admitted execution lease, original host
boot/monotonic budget and idle-stop. Quota is checked before allocation; no quota
enablement, new disk, remount, restart or VM autostart occurs implicitly. Host
expiry survives SSH loss. Each check stops its exact engine/relay and proves
unit/container/cgroup termination before releasing admission; unknown completion
retains it. Quota-bounded cache may persist across engine stops. No sample or
reconnect renews the original budget. Native RPC is not source/clock attestation.
Stable runtime endpoint/installation/runtime/profile/owner pins remain comparison
inputs; only per-execution remote metadata joins the existing measurement
projection. The bridge reuses legacy Gate Commit/manual events. Purpose-aware CLI
presence is not qualification of its absent managed owner or authority to import
the larger worker stack; narrow purpose projection is a separate consumer concern.

No concrete endpoint, cloud resource, account, resource size or runtime receipt
is published here. Consumer profile and actual enforcement evidence are required
before activation. Deployment and operation are outside the source-only slice,
not passed or waived; a separate approved activation must qualify them, including
rollback, bounded cleanup, disablement and recovery. Maintain/Retire remains
applicable to the shared source and its compatibility/retirement contract.
Existing local behavior and formal gate authority remain unchanged. Feedback
still requires its independent exact-session qualification; compute readiness
cannot establish delivery or consumption.

## Target-scoped admission and isolated generation

[remote-ci-runtime-isolation.md](features/remote-ci-runtime-isolation.md) defines an
elevated-risk extension using Python, Security and local-runtime guidance. Shared
admission gains a closed target field; unknown completion refuses only its own
target but stays charged against the unchanged limits, and a legacy entry with no
target keeps refusing everything until one exact-approval annotation names it.
Entries are never cleared or inferred terminal. A private digest-named generation
carries the complete package, an isolated Python 3.14 environment and a receipt of
hashes, interpreter and entrypoints; parent and adapter child must prove the same
import before execution, and the global install is never modified. Release is not
applicable; Deploy and Operate are required for the isolated install and the one
live annotation. The source line starts from the protected base and adopts the
reviewed bridge source with attribution after registration.
