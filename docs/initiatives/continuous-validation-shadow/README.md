# Opt-in continuous validation shadow

Status: source implementation and bounded local qualification; activation and
performance results remain separately evidenced. The lima-backed local
execution environment retired on 2026-11-18 with the macOS workstation
([macos-workstation-retirement](../macos-workstation-retirement/README.md));
the feature's VM-native chapter on the Try Omarchy VM is the follow-on. Amended
2026-11-15 for stall-bound remote execution (INT-092..095) and 2026-11-17 for a
VM-resident runner (INT-096..100), landed on main on 2026-12-04 (consumer
Initiative `ci-vm-throughput`, slice `vm-runner-mainline`). This document does not publish
live lifecycle gate state.

## Purpose

Reduce the delay between an agent's relevant edit and useful validation feedback without exhausting the developer machine. Reuse Python pipeline logic across local and later remote execution. The first delivery is an explicitly enrolled, advisory local experiment.

## Approved ownership

The operator approved the ownership map before context discovery. The continuous_validation context owns the new shared executor, scheduling, immutable snapshots, resource budget, telemetry and default-off enrollment. Existing DBSCTR lifecycle and Codex control-plane contexts retain checkpoint policy, formal gate admission, native session semantics and supported harness interfaces. Distribution retains installation and configuration ownership. Each consumer repository owns its commands, affected selection, coverage, runtime and infrastructure contracts.

The initial source slice implements the new context through additive interfaces. Changes to an existing context's authority must reopen that context's discovery rather than being hidden inside the executor. Consumer adapters are separate same-repository deliveries. A coordinator receipt is not cross-repository document-import authority.

## Decisions

- The feature is disabled by default. Enrollment is explicit for one DBSCTR worktree and task, not automatically inherited by other worktrees or users.
- Both participating repositories share one local compute budget. Foreground responsiveness has priority over background throughput.
- Stable file changes request bounded affected checks; explicit checkpoint requests
  make expensive validation eligible. Automatic lifecycle hooks remain outside
  this slice.
- Python owns pipelines and orchestration. Dagger executes Linux lanes; required native host checks retain their own backend.
- Current failures return to their exact originating Codex CLI primary session at a safe boundary. In-scope remediation is permitted.
- An idle session may be awakened only while its enrolled task remains open and a supported, fixture-qualified exact-session route exists.
- Targets, detailed cadence and later evidence reuse are decisions made from measurements.
- Remote compute is a follow-on experiment. Existing CI remains the enforcement and production-eligibility authority.

## Delivery boundary

The local-shadow slice includes the standalone runner, versioned repository check contract, default-off controls, snapshot and scheduling behavior, telemetry, Codex CLI transport qualification and one repository's generic adapter examples. Consumer-specific check definitions are delivered in their owning repositories without publishing private context here.

Runtime acceptance requires actual source-snapshot isolation, shared-budget execution and same-session feedback evidence. Optional local setup owns a dedicated 2-CPU/4-GiB/40-GiB ARM64 Lima worker with no host mounts or SSH-agent forwarding; it does not provision GCP. Mocked transport tests alone do not qualify an installed CLI. A synthetic open interactive Codex CLI 0.163.0 fixture exercised active delivery and idle wake; closed noninteractive execution remains unqualified. Queue acceptance remains distinct from observed consumption. Unavailable Dagger or wake behavior is an explicit capability gap, never a pass. Feature activation may remain unavailable until these checks succeed; installing source does not enable it.

## Candidate artifacts and validation

The normative contract and Engineering Profile are in docs/specs/continuous_validation/. BUILD.plan.json records required kernel, integration, deployment, operation and maintenance gates; it does not register a cycle.

Validation covers default-off absence of background/network/session actions; enrollment isolation; dirty-snapshot identity and source races; conservative affected selection; coalescing and cancellation; platform-specific execution; resource caps and backpressure; current versus stale failures; duplicate and wrong-session refusal; opt-out; bounded telemetry and retention; active, idle and ended-session behavior. Configured publication and instruction authorities evaluate the exact staged candidate artifact set before receipt or publication.

## Native launch feasibility

Worktrunk owns isolated task checkouts. Shared lifecycle registration supports
explicit validated checkout operations from Codex CLI and Desktop without
requiring conversation relocation or Desktop attachment. Commands use the
selected checkout explicitly and native tool permissions remain authoritative.
An exact caller-supplied session UUID does not authenticate actor identity or
establish native session association. No workspace move or identity is fabricated.

Source implementation uses the registered lifecycle authority. Current cycle
registration, gate results, exact runtime identities and qualification artifacts
remain private. The source [runbook](../../specs/continuous_validation/README.md#local-pilot-runbook)
covers read-only engine planning, explicit optional setup, per-worktree enrollment,
bounded watching, explicit checkpoints, observation comparison, and separate
enrollment/VM stop controls. There is no automatic lifecycle hook or always-on
service. The [Engineering Profile](../../specs/continuous_validation/PROFILE.md#local-runtime-platform-contract)
records local resource ownership, drift checks, network boundaries, recovery,
maintenance pins and authorized disposal.

## Deferred work

Controlled remote execution was deferred from the local source slice. The
separately bounded `remote-ci-bridge` extension below now selects its generic
contract. Other remote targets, provisioning and scaling remain deferred, as
does authoritative local-evidence admission. None is represented as delivered.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary | not_applicable: the ownership table and canonical context specification own executable-system boundaries |
| Interaction | not_applicable: the canonical context specification owns request, execution and feedback sequences |
| State | not_applicable: the manifest is the authoritative slice-state inventory |
| Data/trust | not_applicable: the canonical context specification owns snapshot, result and session trust boundaries |
| Schema | not_applicable: the manifest and versioned context contract define canonical fields without duplicate diagrams |
| Dependency/deployment | required: the canonical profile and source runbook identify the optional dedicated VM, private socket, pins, rollout, and separate stop/disposal boundaries |
| Quantitative | not_applicable: no pilot measurements exist; comparisons are experiment designs, not measured charts |

## Build handoff

Scope: additive default-off local shadow. Risk: elevated because project code executes and diagnostics can cause agent work. Modules: Python, Security, and Cloud for the optional local runtime bootstrap; remote compute remains deferred. Owner: repository operator. Delivery: draft pull request, with bounded local runtime qualification required for activation. The registered Build primary owns current evidence and delivery decisions. Helpers may own disjoint artifacts, never independent lifecycle state or integration.

## Checkpoint and CLI feedback follow-up

The `checkpoint-cli-feedback` slice extends this Initiative with post-Gate-Commit
private enqueue, complete bounded pytest identity evidence, and typed existing
Codex/OpenCode CLI feedback. The existing ownership map remains authoritative: the
lifecycle owns successful durable events, the shared runner owns admission and
freshness, and native control planes own transport. See the normative
[follow-up contract](../../specs/continuous_validation/SESSION-HOOKS.md) and its
explicit default-off activation and bounded qualification requirements. This is
source readiness, not a claim that hooks or current native transports are active.

## Optional Vertex review follow-up

The `vertex-pr-agent-review` slice adds an independently default-off PR-Agent
review at opted-in checkpoints or manual requests, using the same immutable
snapshot and shared local admission authority. The controller owns this generic
diagnostic capability; repository test adapters remain unchanged. The
[review contract](../../specs/continuous_validation/PR-AGENT.md) defines pinned
image execution, private advisory artifacts, explicit Vertex configuration and
existing-session completion references.

Interactive authentication stays with the existing isolated credential owner
on the operator's Mac. The native Vertex route explicitly transfers an
authorized-user ADC as an ephemeral Dagger secret to the pinned review process;
it does not mount the host credential directory or claim token-only isolation.
Authentication renewal never starts from a background review. OpenCode receives
bounded private review references through its qualified existing-session route;
using OpenCode as an inference proxy is deferred.

This source/install slice includes bounded offline and synthetic-provider
qualification. It makes no live provider call, private-source disclosure,
metered-model-quality claim, remote-compute rollout or global activation.
Configuration and interactive authentication must be established before a later
explicit real-provider qualification. Existing CI and formal gate authority
remain unchanged.

## Bounded storage repair follow-up

The `bounded-storage` slice repairs Python audit findings PY-03/PY-04 in the
existing `continuous_validation` context. The [storage contract](../../specs/continuous_validation/STORAGE.md)
defines bounded reference journals, query-only replay, whole-selection capacity
reservation, generation ordering and preserved legacy evidence. INT-032 through
INT-042 cover this repair without changing the approved context ownership map.
The committed [applicability plan](STORAGE.plan.json) supplies the same required
Python/Security development, deployment, operation and maintenance gates.

The implementation prerequisite is the already merged local-shadow source; no
unimplemented predecessor delivery is introduced. Private runtime activation is
not a launch prerequisite or a claim made by a ready slice. Discovery authority
stays on its local branch and is imported into one implementation PR through the
existing receipt/preflight route. Targeted private deployment and merge require
the selected checks and native protections; preflight never registers a cycle or
implements the repair. Oversized-journal recovery tools, compact public responses
and adjacent store-count admission remain outside this slice.

## Trusted native remote bridge extension

The operator approved the existing owner split: continuous validation owns
shared execution, snapshots, scheduling, telemetry, the default-off flag and
checkpoint/feedback integration; consumers retain checks and infrastructure.
Existing lifecycle, native control planes and distribution keep their adjacent
responsibilities. Concrete endpoints, identities and resource values stay in
the consumer repository.

[remote-ci-bridge](../../specs/continuous_validation/features/remote-ci-bridge.md)
and [REMOTE-BRIDGE.plan.json](REMOTE-BRIDGE.plan.json) define an elevated-risk,
source-only delivery. Reuse the merged local runner, pinned Python Dagger SDK,
immutable snapshots, observations, storage and qualified CLI feedback. Earlier
unmerged worker code is candidate reuse, not a prerequisite or activation grant.
New requirement IDs preserve allocations held by retained earlier work.

The selected transport is native Dagger RPC. Lightweight Python control stays
local; containers execute on the consumer VM. The non-login CI account owns an
ephemeral private Unix relay to the administrator-managed privileged engine.
The admitted human's existing IAP SSH route forwards a private local Unix socket
to that relay. Native Dagger handles source sync, execution, logs and exports;
there is no custom bulk protocol, remote SDK client, job broker or second
scheduler. Temporary engine API capability is explicitly accepted for trusted
operator-enrolled code; it is not check-only RBAC or hostile-code isolation.

Only small host lifecycle controls remain: qualify the existing profile, grant
a bounded execution lease, report status and stop exact owned engine/relay state.
Independent deadlines and existing hard quotas remain consumer-owned. Missing
support refuses execution; ordinary checks never enable quotas, change host
configuration, start a stopped VM or discover another endpoint. An unknown
cleanup result keeps admission charged. Review the trust decision before
expanding submitters or automatic PR execution.

Source readiness is separate from runtime activation. A later explicitly
approved pilot must qualify the actual account/socket/IAP path, all write-path
quotas, aggregate resource enforcement, independent expiry, quiet-job idle
coordination, native affected/full execution and promised exact-session feedback.
Matched comparison preserves existing required CI and formal gate authority.
No measured speedup, installed capability or runtime gate pass is claimed here.

Publication/instruction checks cover the complete indexed candidate closure.
Build obtains a fresh receipt and exact digest-bound preflight in its explicit
clean task checkout before registration; launch feasibility is unverified until
then. Discovery starts no worker, registers no cycle and authorizes no rollout.

## Remote runtime isolation extension

[remote-ci-runtime-isolation](../../specs/continuous_validation/features/remote-ci-runtime-isolation.md)
and [REMOTE-RUNTIME.plan.json](REMOTE-RUNTIME.plan.json) define the shared-owner
prerequisites a consumer's bounded remote qualification needs: target-scoped
admission that keeps an unresolved earlier completion fail-closed and charged, and
a private digest-named generation of the shared package that parent and adapter
child provably import. Neither requires merging the unmerged bridge draft or
resuming hosted CI. The slice starts from the protected base and, after
registration, adopts the reviewed bridge source with original authorship through
Gate Commits; the draft stays separately owned and its later reconciliation is
open work. Requirement IDs 084-091 continue after the earlier retained allocations.

The slice carries bridge adoption itself, so it does not wait for that slice's delivery; it starts no remote work, touches no
consumer host, makes no global rollout and calls no provider. The live state
changes it eventually needs, one isolated generation install and one exact-approval
annotation of the operator's admission entry, are Deploy/Operate evidence with
their own approvals, not part of source readiness. Publication and instruction
checks cover the complete indexed closure; Build obtains a fresh receipt and exact
digest-bound preflight in a clean checkout at the protected base before
registration.

## 2026-11-15 amendment: stall-bound remote execution (INT-092..095)

**Decision (the operator).** For the SEO remote target, the bridge's 7,200-second per-request work cap, its 7,500-second total and the original-window rule are removed. A versioned stall-based execution bound replaces them, matching the SEO host's 20-minute watchdog. INT-092 supersedes INT-088's exclusion only for this time bound.

**Owner.** The `remote-ci-runtime-isolation` slice, cycle CVS-RUNTIME-009, consistent with INT-091. It also rebuilds and qualifies the isolated generation, keeping the previous one as history (INT-094).

**Dependency.** The SEO repository's host amendment INT-050..060 must ship the matching host contract. A mismatched receipt or host version refuses.

**Risk (INT-095).** The completed bridge cycle's draft PR keeps the earlier contract and must be reconciled before any merge or publication.

**Holds are unchanged.** Default-off; no push, PR, hosted CI or publication; no global installation change; HP's unknown entry stays charged.

## 2026-11-17 amendment: VM-resident runner (INT-096..100)

**Decision (the operator).** For the SEO remote target, add a VM-resident execution mode in which the Python runner executes on the remote VM (`seo-remote-dev`) as the enrolled operator account. A run then depends on neither the Mac, nor the IAP bridge, nor a per-call gcloud or ssh process. Observed 2026-11-15..17: a long run was killed when the laptop-side process died, the shared runner cancelled a run when a slow cycle-status poll failed, the fixed 30-second per-call bridge deadline failed under load or after an access-grant expiry, and a lease left by a dead client never reached the stall bound (host-side fix already made). The Mac-bridge mode stays supported and unchanged. The VM-resident mode is selected only by an explicit, versioned owner kind in the activation receipt and enrollment; a mismatched kind or version refuses and never falls back to the bridge (INT-096). A VM-local owner implements the existing owner contract through the installed host control helper (INT-097). Execution is detached and survivable, with exactly one run per target (INT-098). Authority comes from a bounded run authorization issued from the cycle's checkout, source arrives as a verified bundle, and evidence returns by explicit operator pull (INT-099).

**Owner.** The `remote-ci-runtime-isolation` slice, cycle CVS-RUNTIME-009, consistent with INT-091 and INT-092..095. The host stall watchdog stays the sole execution bound.

**Dependency.** None new on the host; the SEO host helper is unchanged. A receipt, host or runner of a mismatched owner kind or version refuses.

**Risk (INT-100).** The foundation's boot/convergence tooling and the CI installer both install the host idle-stop agent file. A convergence run overwrites the CI-installed copy, and the host control helper then refuses every call as installation-changed, which a consumer sees only as an unavailable bridge. The VM-local owner surfaces that code distinctly. The durable fix is an operator-applied infrastructure change outside this slice. Non-goals: no change to the host helper, quotas, engine cache policy or egress policy; no cloud resource; no scheduling or auto-start of suites; no replacement of hosted CI as enforcement authority; no VM-side DBSCTR cycle store.

**Holds are unchanged.** Default-off; no push, PR, hosted CI or publication; no global installation change; HP's unknown entry stays charged.

**Interface pinned and confirmed (2026-11-17).** The SEO-side interface is confirmed as the binding contract and pinned in the feature spec: owner kind `vm-local-v1` (field `owner_kind`, absent = bridge), `run-authorization.json` (0600) with `schema_version`, `cycle_id`, `enrollment_digest`, `snapshot_id`, `request_id` and absolute-UTC `expires_at`, a verified git bundle delivered with its object-id file, run directory `/home/<operator>/.local/state/seo-ci-run/<request_id>/`, and a `seo-ci-run-<request_id>` user unit. The first Build cycle implements the whole amendment (INT-096..100) in one cycle; the real-host qualification run stays separate Deploy/Operate evidence with its own approval.
