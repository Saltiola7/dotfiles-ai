# OpenCode Control Plane

[Completion journey](features/workflow-completion-journey.md) specifies structural
preflight before progress claims, classified recovery and independent delivery,
completion and cleanup reporting. This Discovery depends on lifecycle proof;
source and installed native capability remain separate qualification boundaries.

The existing `build-gpt` and `build-claude` source prompts consume the lifecycle's
`completion_preview` schema 1 with verified pins, classified stage results and
original evidence identities. Unknown versions or denied capabilities do not
become successful completion; a passing preview is not persisted completion.
`tests/test_completion_journey.py` checks both instruction bodies and exercises
the existing public CLI with synthetic native transport, including multi-PR
preview, completion, idempotent retry and offline historical proof. These checks
do not measure model quality or qualify installed primary behavior. No new parser,
adapter, service, provider or permission rule is added; managed deployment follows
verified merged source under separate approval.

**RRW-002 successor Discovery:** Initiative `rhel-remote-workspace`, slice
`rrw-002-rhel-user-runtime`, approves RHEL 10 x86_64 as the standalone remote
successor. Implementation, deployment, release qualification, and readiness are
not established; coordinator authority and primary verification remain pending.
Existing completion statements and RWUE evidence below retain their original
cycle/platform scope and do not qualify RHEL.

## Retirement recovery Discovery

[Supported retirement journey](features/cycle-retirement-journey.md) specifies
exact chat/terminal consent, record closure independent of idle MCP consumers,
native same-conversation handoff and separately approved archival/removal. Runtime
shutdown behavior requires installed qualification; session movement alone never
proves MCP consumers exited. Source/activation remain pending under the existing
workflow-convergence Initiative.

## Offline compression evaluation source

`WORKFLOW-COMPRESSION-EVALUATION` embeds the version-1 public/synthetic fixture
and local schema/quality oracle in `tests/test_opencode_control_plane.py`; no
installed filter, provider adapter, CLI, registry or default is added. Its ten
synthetic cases cover buried warnings, late errors, expired exceptions, secrets,
mechanical/material conflicts, hidden dependencies, stale checks, exact approval
and compaction recovery. Fixture identity binds canonical UTF-8 bytes, rubric and
the approved source baseline; evaluation identity also binds exact oracle and
normative-contract content. Unknown schemas, changed identities, malformed
records, duplicate replays, missing facts or unsupported stacking refuse.

Run the existing test entry point with an approved interpreter:

```sh
python -m pytest tests/test_opencode_control_plane.py -k compression -q
```

The offline baseline performs three deterministic replays per case, comparing
exact expected fact lines rather than evidence labels. It uses fixed rubric gate
labels, not independent model reasoning or observed provider quality. Baseline
release redacts only synthetic credentials; raw fixture inputs remain unchanged
and reachable with the same source permissions. Protected synthetic authority and
opaque-state cases bypass transform callbacks; negative-test callbacks are local
oracle fault injections, not implementations or evaluations of RTK/trim1.

No authorized installed candidate route is selected here. RTK/trim1 availability
records retain all 30 expected attempts per arm as unavailable; this is not proof
the binaries are absent on a host. No candidate quality comparison, active-hook
coverage or bypass qualification is claimed. Only a complete three-replay case
with every exact fact, unchanged rubric outcome and zero leaks passes local
quality; partial/unavailable results cannot qualify. Baseline quality alone is
not candidate or activation approval. Usage, cache and cost remain unavailable;
no token, latency, billing or savings figure is inferred from bytes or fixtures.

Existing private lifecycle evidence retains logical Evaluation reports and
validation, without a separate store. Owner: dotfiles maintainer. Source/rubric
drift requires a fresh baseline; later installed-route evaluation needs its own
source/runtime pins, permission-respecting raw recovery and explicit activation
approval. Rollback keeps optional filters off and retains evidence; it never
transforms native state, weakens gates or manufactures unavailable capability.

**Workflow-convergence Discovery:** [native handoff](features/workflow-native-handoff.md)
and [agent guidance](features/workflow-agent-guidance.md) define same-conversation
return to primary, canonical Caveman/Ponytail ownership, minimal provider deltas
and default-off compression evaluation. Source implementation, native history
qualification and any activation remain separate; no service restart, model-route
change or new Incident authority is implied. Scope and order are in the
[Initiative](../../initiatives/dbsctr-workflow-convergence/README.md).

**Shared activation policy:** the [distribution contract](../dotfiles_ai_distribution/features/global-agent-instructions.md)
supersedes the prior global handoff protocol and AGENTS-owned engineering and
communication defaults. Globals contain activation policy only. Discovery and
DBSCTR own their methods; activated DBSCTR selects Caveman and Ponytail once.
Native workspace preservation, permissions and configured helper routes remain
with their existing owners. The historical workflow-convergence specifications
retain their evidence without making a session-move protocol mandatory.

**NATIVE-HELPER-DELEGATION:** The [native helper contract](features/native-helper-delegation.md)
supersedes blanket Task denial and historical model tables below. Primaries may
delegate bounded helpers; Plan remains read-only, Discovery writers are docs-only,
and Build owns QA, lifecycle state and delivery. Independent slice orchestration
is deferred. Fixed Build-Claude/Build-GPT defaults and helper allowlists preserve
Vertex/OpenAI routing under the operator's no-manual-cross-provider-override usage.
Native controls inherit the selected model. Reviewer configuration is retained.

**HANDOFF-RELAY:** The [`/handoff-relay` contract](features/handoff-relay.md)
ships one managed skill and one thin command. They read session and task facts
through the existing relay and preview one scoped question without sending. The
[relay contract](../../initiatives/native-slice-builders/HANDOFF-RELAY.md)
stays canonical; `worker-permission` owns sending and ordinary routing, and no
permission changes here.

**WORKER-PERMISSION:** The [worker permission specification](features/worker-permission.md)
sets the commands that create worker sessions, and the ordinary send, to `ask` in every
Build-family agent, and lets Plan run the three read-only relay lookups. The helper command
`dbsctrctl session-relay send` delivers one scoped message to one verified session
after OpenCode's prompt. A remembered allow ends with its grant, and supervised mode
refuses while one covers a dispatch command. The live prompt is exercised by the paired
Linux rollout, not in source.

**SWARM-PRIMARY:** The [Swarm primary specification](features/swarm-primary.md)
adds a selectable `swarm` primary with Plan's shell rules and document edits; a relay
send, a dispatch, a registration and `opencode run` are refused in any form. Plan and
`swarm` use GPT-6.3 Astra Max. Every Build-family agent asks before `opencode run`. In
Plan and `swarm` an allow starts at the command, so a command that carries its
text is refused or asked and a read run by path is no longer allowed. The
Build family's helper allows and the global scan allows follow the same rule,
so a carried verb no longer overrides an ask or a deny there. Plan and `swarm` refuse every redirection. The legacy
`discovery-coordinator` profile leaves managed source; an installed copy stays until
the paired Linux rollout removes it. `/swarm` opens one coordinator per host on explicit
use, reads its binding back, reuses a live coordinator, and holds with
`coordinator_missing` when the recorded coordinator is no longer live; the
[recovery-helper retirement amendment](../../initiatives/swarm-home-helper-retirement/SWARM-HOME-HELPER-RETIREMENT.md)
removes owner-backed reattachment. A real home on either host is exercised by
the rollout, not in source.

**COMMAND-PREFIX-GUARD:** The [command prefix guard specification](features/command-prefix-guard.md)
gives every rule that starts at the command and asks a wildcard-led ask twin
at the head of the global block, ahead of every refuse rule (71 new twins; the
six asks that already had a wildcard ask rule on `main` keep it where `main`
has it), so a prefix takes the command's verdict and never turns a refusal
into a prompt or admits a carrier. Every rule
that refuses is followed directly by its own wildcard-led twin: in the global
block (38), in `general` (5) and in each builder markdown agent (55 each).
A command run after assignments, a wrapper program or a chain of them, with
its words copied inside `bash -c "…"`, or by a path-qualified command word
takes the command's own verdict or a stricter one in the Build family,
`general` and the builders. `plan` and `swarm` blocks and every verdict are
unchanged; the helper agents likewise. No existing stock case and no plain
form changes verdict. A quoted command word stays allowed in the Build
family; a refuse stays refused; in `general` and the builders a read quoting
`git ` is refused. The rules take effect at the next service start.

**SSD-OPENCODE-PREFERENCES-1 completion evidence:** Managed native `cli.json`
binds Tab/Shift+Tab to forward/reverse agent cycling. Chrome DevTools 1.10.1 and
Playwright MCP 0.0.83 are declared disabled under `mcp.servers`, available through
`/mcps`. Targeted host deployment preserved unrelated preferences, servers and the
Herdr plugin. Operator confirmed both agent keys and slash-command autocomplete.
Native status showed both browser MCPs disabled; isolated startup tests verified
that disabled transports were not launched. See the
[approved behavior contract](features/manual-browser-and-agent-keys.md).

Maintenance owner is the dotfiles owner. Package/OpenCode upgrades require renewed
rendering, preservation, malformed-input, disabled-startup and UI checks. Browser
connection failures remain visible in `/mcps`; connect only when requested. Chrome
usage-statistics and CrUX uploads are disabled in the qualified declaration.
Rollback uses the retained pre-apply configuration and prior managed declarations,
preserving unrelated local settings and sessions. No state archive or conversation
is a retirement target. The broader native updater and hibernation work retain
separate ownership; this slice does not qualify them.

**OPENCODE-V2-CONTROL-PLANE source evidence:** The
[one-time transition contract](features/opencode-v2-transition.md) is implemented
in source. The configuration modifier preserves ordered managed permission maps
and unrelated local fields; malformed input leaves the original untouched. Native
`cli.json` receives the configured theme with dark mode, retaining unrelated
preferences and native keybindings. Legacy `tui.json` remains for the transition.

Ponytail is pinned to the V2-capable 4.10.3 release. Its package entrypoint,
instructions, skills and commands were exercised with the checksum-bound 2.0.22
binary. The unsupported Initiative injection hook is retired; native global
instructions require fresh Git authority after compaction and immediately before
launch, while the CLI independently enforces receipt and operator confirmation.
The retained citation helper has bounded projection tests; an enabled native DKS
transport is not qualified by this slice. Managed-disabled DKS remains disabled.

Exact-candidate tests use isolated roots, a loopback synthetic provider and local
MCP stand-ins. They cover all managed role identities and declared provider routes,
Plan/Build write and shell boundaries, compound shell denial, force-removal denial,
Scout-only Context7 and cancelled Build 1Password approval through native Code Mode.
This establishes control-plane source behavior, not real-provider entitlement,
human approval UI, visual theme acceptance, Desktop/guest qualification or rollout.
Use `OPENCODE_V2_BINARY` and `OPENCODE_PONYTAIL_PACKAGE` to select the separately
verified application artifacts for `tests/test_opencode_v2_control_plane.py`;
the suite never installs packages. `OPENCODE_NATIVE_CORE` retains the earlier
2.0.21 policy/scanner regression against both raw and actually projected config.
Missing native selections are explicit skips, not qualification evidence.

**WORKTRUNK-NATIVE-WORKSPACES source implementation:** The
[approved native-workspace delta](features/native-workspaces.md) is implemented
through native role permissions and the shared lifecycle CLI. The custom DBSCTR
catalog/continuation modules and their deployment probe are retired; Initiative
context injection and citation-only retrieval remain independently tested.
Earlier typed-routing sections below are historical reference. Stock 2.0.21
migration/scanner/permission primitives have bounded positive and negative tests;
this does not qualify deployed V2 configuration, approval UI or fleet rollout.

**GPT6-MODEL-ROUTING implementation evidence:** Managed source implements the
[approved GPT-6/Opus 5.5 routing table](../../initiatives/gpt6-herdr-recovery/model-routing.md).
That table supersedes the older model selections retained in the historical
cycle sections below. Source regression checks pass; installed rollout and
running-session restart remain held by the operator.

**Status:** OCP-30 delivered to Git without live apply; OCP-27/OCP-28 provider-native harness deployed
**Discovery readiness:** Complete
**Provider-native harness:** Delivered; GPT activation passed and unavailable Opus 5 invocation remains a provider-local follow-up

## Engineering Profile

The [native DBSCTR runtime adapter](features/native-cycle-runtime-attribution.md)
is an opt-in Linux remote-user plugin. It contributes private phase observations
from the authenticated OpenCode service without changing primary declarations
or any agent, model, routing, or permission default.

The [checkout-independent continuation correction](../../initiatives/dbsctr-delivery-lifecycle/CHECKOUT-INDEPENDENT-CONTINUATION.md)
owns pending typed release, reachable diagnostics and authoritative routing work.
The [adapter specification](features/checkout-independent-continuation.md) is ready
against the merged core. Implementation, native qualification and installed rollout
remain separate; a restart cannot expose controls that have not been deployed.

### Ordinary Session Foundation

Ordinary `/discovery` and `/dbsctr` retain their primary and may use bounded native
helpers under role-appropriate allowlists. Plan remains read-only, including its
children, and requests Build mode in the same conversation for writes. Discovery
permits research and docs-only helpers. No helper owns an independent cycle.
Model selection and skill loading do not grant another agent's authority.

The three subprocess runners and Initiative plugin share `resolveCommand`.
Existing PATH resolution of bare `dbsctrctl` is preserved; if missing, use the
verified user-local executable with a child-only managed dependency PATH. Other
commands and absolute paths are unchanged. An absent/non-executable helper gives
an actionable error; execution errors never trigger a retry through another path.
The plugin reports unavailable anchors without inventing readiness. No native
cwd, session record, worktree registry or Cycle Record schema changes here.

This slice does not repair cross-repository attachment, migrate worktrees, or
enable automatic merge. The approved source contract is bound to the cycle's
`same-session-cycle-execution` receipt. Validation covers minimal PATH, all runners,
plugin failure, role retention, replaced Task allowlists and early child rejection.

### Defaults

| Field | Value |
|---|---|
| Deliverable | Managed OpenCode providers, agents, commands, permissions, skills, and routing |
| Languages/frameworks | JSON/JSONC configuration, Markdown agent prompts, Python contract tests |
| Modules | ML/AI |
| Runtime/platform support | OpenCode on the managed macOS host and managed Fedora 44 Lima guests; intended RHEL 10 x86_64 remote successor with release qualification pending; Python `>=3.12` tests |
| Public compatibility | Preserve native Plan-to-Build and provider-affine Build workflows; retire provider entries that current authentication cannot use |
| Trust/data classification | Local configuration and public provider metadata; credentials remain outside the repository |
| Operational owner | Dotfiles owner maintains deployment and OpenCode compatibility |

### RRW-002 RHEL Successor Override — Discovery Only

| Field | Value |
|---|---|
| Risk | Elevated: independent authenticated OpenCode state for users of a shared remote host |
| Delivery intent | Normal PR approval without admin bypass; disposable UBI10 userland proof, with actual RHEL qualification and private rollout separate |
| Scope | RHEL 10 x86_64 user-local OpenCode install/configuration, credential-free render/startup, and content-free per-user readiness |
| Overrides | Both users are supported targets; no owner/peer credential copying; colleague readiness is unverified until independently exercised |

Given either remote user has a valid shared foundation, when OpenCode renders or
starts, it requires no login. Each user explicitly authenticates into their own
stores; readiness retains only the safe local-evidence contract in the
[distribution runtime specification](../dotfiles_ai_distribution/features/remote-user-rollout-runtime.md),
not proof of online credential validity. User-local tools remain native; optional
UBI10 Toolbx introduces no new containerized toolchain.

Given CI uses `registry.access.redhat.com/ubi10/ubi`, a successful smoke is only
userland evidence, not full RHEL VM, SELinux, rootless Podman, systemd, or IAP
qualification. The standalone remote client is IAP-only without a Tailscale
requirement; unrelated macOS/Fedora Lima Tailscale paths remain unchanged.
RRW-002 gate applicability/results remain pending. Existing provider-routing
visuals retain their bounded scope; no provider or delegation topology changes.

### Historical RWUE-002 Initiative Override

The predecessor contract below retains its CentOS scope, not RHEL acceptance.

| Field | Value |
|---|---|
| Risk | Elevated: adds independent authenticated OpenCode state to multiple users on a shared remote host |
| Delivery intent | Draft pull request; disposable CentOS proof followed by separately approved two-user deployment |
| Scope | CentOS x86_64 rendering, user-local OpenCode install/configuration, OpenAI and Vertex login readiness, and sanitized provider probes |
| Overrides | Never copy host or peer credentials; rendering and shell startup remain credential-free; each Unix user owns isolated config, data, cache, and authentication |

Given a foundation-ready remote user, OpenCode resolves the managed control plane
without requiring authentication during render or startup. The user then
authenticates OpenAI and Vertex independently. Provider probes may report only
provider class and success/failure; account, project, token, endpoint, session,
prompt, and response data remain private. Another user's state is never read,
copied, mounted, or used as fallback.

### OCP-16 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: adds an external documentation boundary and changes typed cycle-begin authorization |
| Delivery intent | Deploy managed OpenCode configuration, Scout permissions, lifecycle routing, and tests locally |
| Scope | Scout-only Context7 with optional environment credential; standing authorization for validated typed begin in Build |
| Overrides | Plan remains read-only; Context7 is non-authoritative and optional; destructive and external writes remain permission-gated |

### OCP-19 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: grants a native-Build workflow bounded claim and draft-PR delivery interfaces |
| Delivery intent | Deploy the managed worker command, typed coordination adapters, and narrow permissions locally |
| Scope | Global review, holistic research, atomic claim, Discovery pause, explicit proceed, isolated DBSCTR cycle, and draft PR |
| Overrides | Only `chezmoi-dotfiles-ai` is writable; private provenance is withheld; no automatic merge, release, deployment, or Discovery answer |

### OCP-26 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: makes auto-approval durable inside client VMs and exposes bounded remote-history adapters |
| Delivery intent | Deploy Linux-compatible OpenCode configuration and VM-only policies with host behavior unchanged |
| Scope | VM config rendering, always-auto restored sessions, VM Herdr integration, local history export, and configured-workspace handoff |
| Overrides | OS controls and repository-scoped credentials remain authoritative; no per-subagent remote executor is claimed |

### Provider-Native Harness Initiative Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes global model selection, agent prompts, provider routing, and private evaluation identity |
| Delivery intent | Delivered and deployed managed provider-affine OpenCode configuration on integrated DAI-011 commit `c24f7e5` |
| Scope | Exact provider entry commands, Opus 5 high, provider-native prompts, strict provider affinity, exact telemetry identity, and report-only five-cycle evaluation |
| Overrides | OpenAI and Bedrock billing routes never mix automatically; no account, role, email, or client label enters telemetry; unavailable Opus inference becomes an operational follow-up rather than fallback |

### OCP-32 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes durable-state locations and lifecycle record compatibility |
| Delivery intent | Draft pull request without live state migration or managed deployment |
| Scope | Optional centralized state root, LaunchAgent environments, Herdr worktrees, OpenCode permissions, and DBSCTR schema-4 portability |
| Overrides | Empty configuration preserves native defaults; existing SQLite stores retain their formats; live relocation requires a separately validated cutover and rollback |

### OCP-33 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes managed model routing for global title generation and read-only OpenAI exploration |
| Delivery intent | Merge source through a pull request without applying managed configuration |
| Scope | Route `small_model` and `explore-openai` to GPT-5.6 Luna while retaining Terra for Scout and Builder and Sol for primary review |
| Overrides | Luna remains bounded to disposable titles and read-only source discovery; primary verification and same-provider failure recovery remain authoritative |

### OCP-35 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: restarts interactive agents from durable external state |
| Delivery intent | Deploy exact-session recovery to the managed Herdr server |
| Scope | Persisted active-session manifest, exact wrapper launch, duplicate prevention, and fail-closed startup recovery |
| Overrides | Existing panes and sessions remain authoritative; recovery never creates substitute sessions or reconstructs layouts |

### OCP-36 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: exposes 1Password Environment operations to host OpenCode through the desktop application's approval boundary |
| Delivery intent | Deploy the official host-local 1Password MCP configuration and deliver a draft pull request |
| Scope | Absolute executable selection, macOS-only rendering, Environment capability boundary, focused tests, resolved configuration, fresh MCP connection, and restart guidance |
| Overrides | The MCP never manages Password Manager vaults/items or service-account access, never returns Environment secret values, and does not replace existing `op` CLI workflows |

### OCP-37 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: priority processing changes latency and doubles published OpenAI token rates |
| Delivery intent | Deploy managed Fast model routing and deliver a draft pull request |
| Scope | Route OpenAI Plan, Build, Reviewer, Explore, Scout, Builder, explicit GPT entry, and disposable small-model work to GPT-5.6 Fast counterparts |
| Overrides | Existing Sol/Luna/Terra role allocation, reasoning effort, provider affinity, and fallback boundaries remain unchanged |

### OCP-38 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: migrates private OpenCode history across an identity and VM boundary |
| Delivery intent | Rehearse on disposable snapshots, deploy one validated pruned database to a client guest, and deliver a draft pull request |
| Scope | Consistent SQLite backup, exact project selection, path rebasing, credential scrubbing, relationship validation, guest rollback, and direct Tailscale Herdr access |
| Overrides | The host database remains read-only; the replaceable guest database is backed up before cutover; unrelated projects, credentials, and sessions never enter the guest |

### OCP-39 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: changes the inherited environment of a persistent Herdr server and every child pane |
| Delivery intent | Deploy scoped centralized-state routing without restarting active Herdr panes, then deliver a draft pull request |
| Scope | Remove generic XDG paths from the Herdr LaunchAgent while preserving explicit state roots and OpenCode wrapper routing |
| Overrides | Existing panes remain active; the managed plist takes effect at the next natural server start; no data moves or permissions change |

### OCP-40 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: unrestricted coordinator Bash can mutate local or external systems and bypass the structured `docs/**` edit boundary |
| Delivery intent | Deploy the managed Discovery coordinator permission and deliver a draft pull request |
| Scope | Interactive local CLI, API, notebook-kernel, and private-system investigation during single-context and Initiative Discovery |
| Overrides | Native CLI/API access is preferred over browser automation; source edits remain out of role, and external, destructive, costly, or irreversible actions still require explicit user confirmation |

### OCP-43 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Routine: changes only reversible managed compaction retention |
| Delivery intent | Merge source through a pull request without applying managed configuration |
| Scope | Preserve 65,536 recent tokens verbatim after automatic compaction |
| Overrides | Optimize the global budget for the normal Sol route; keep OpenCode trigger, pruning, and turn defaults |

### OCP-45 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: longer active Sol context can materially increase latency and token cost |
| Delivery intent | Deliver a draft pull request, merge after explicit approval, then apply and verify the managed OpenCode target |
| Scope | Correct base and Fast GPT-5.6 Sol metadata to the provider's 1,050,000 context, 922,000 input, and 128,000 output limits |
| Overrides | Preserve the 65,536-token recent tail and inherit OpenCode's automatic trigger, 20,000-token safety reserve, pruning, and turn defaults |

### OCP-49 Cycle Overrides

| Field | Value |
|---|---|
| Risk | Elevated: nondeterministic Herdr focus can place an implementation session in an unrelated project workspace |
| Delivery intent | Deploy the corrected managed launcher, verify cross-focus workspace affinity, and deliver a draft pull request |
| Scope | Shared ordinary and Initiative DBSCTR launch placement, fork fallback, fail-closed caller identity, focused regressions, and isolated live smoke |
| Overrides | Create a new tab in the live coordinator workspace; never use UI focus as fallback; do not move or close existing misplaced sessions |

## Overview

### Primary External Access

The dotfiles owner permits primary agents to access OS-accessible local paths
without an OpenCode external-directory allowlist. Installed skill references must
remain readable after loading a skill, independent of configured repository
references or state roots. This is an elevated-risk permission policy change:
filesystem location is no longer an OpenCode security boundary for primaries.
OS permissions and VM isolation remain authoritative. Tool-specific approvals,
Plan edit denial, explicit Builder external-directory denial, privacy rules, and
DBSCTR execution and delivery checks remain unchanged. Permission to read does
not authorize disclosure of credentials or private evidence to hosted providers.

- Given an installed skill has a nested reference outside the checkout, when a
  primary reads it, no global external-directory deny overrides skill access.
- Given an existing managed configuration contains the previous global deny,
  when chezmoi applies the new template, that managed field becomes `allow` and
  unrelated machine-local values remain preserved.
- Given Plan or a bounded Builder is selected, when it requests an operation,
  its separate edit, tool, and explicit external-directory restrictions still
  apply. Filesystem access never authorizes a lifecycle launch.

The global `permission.external_directory` value is `allow`; Build and Build-RND
need no generated path exceptions. References remain discovery metadata, not an
access allowlist. Explicit machine-local agent overrides are not silently removed;
inspect resolved permissions if access still differs. No model, provider, package,
or credential changes are part of this policy.

Deployment applies only the managed OpenCode JSON target after rendered-config
and modifier checks. Existing processes retain loaded permissions until restart.
Operate evidence requires a legitimate nested skill-reference read in a restarted
runtime. Rollback restores the previous managed template and reapplies it, then
restarts OpenCode; it deletes no skill or user data. Re-evaluate this policy when
agent trust, tool permissions, or host/VM isolation changes.

Validation uses control-plane rendering and modifier fixtures, Plan/Builder and
sensitive-operation regression tests, managed-target verification, and the live
reference read. The current cycle requires all kernel gates, Review/Integrate,
Deploy, Operate, and Maintain/Retire; Release is not applicable because no versioned
artifact is published. Bootstrap deployment preceded normal gate closure at the
operator's request; evidence must retain that chronology rather than backdate gates.

The OpenCode control plane owns global providers, agents, commands, permissions,
skills, and Graphify routing. It keeps OpenAI and Amazon Bedrock workflows
provider-affine while removing unused Claude Code, Meridian, Headroom, and OMO
surfaces.

For this initiative, `dbsctr_v3_lifecycle` owns shared lifecycle and evaluation
semantics, while `dotfiles_ai_distribution` owns federated capture transport,
weekly scheduling, private report persistence, and operational deployment.

## Visual Evidence

| Concern | Decision | Review question | Canonical source | Owner/change trigger |
|---|---|---|---|---|
| Boundary | required: provider-affine control flowchart | Which surfaces own routing, permissions, lifecycle, and provider selection? | Overview and Contracts | Control-plane owner; ownership or permission changes |
| Interaction | required: provider-affine control flowchart | How do Plan, Build, and bounded subagents hand work off? | Plan and Build behavior | Control-plane owner; handoff or delegation changes |
| State | required: optional centralized-state flowchart and lifecycle Incident state diagram | Which durable paths and private Incident states change, and what remains native by default? | OCP-32 behavior and V3.39 lifecycle contracts | Control-plane owner; state-root or Incident persistence changes |
| Data/trust | required: provider-affine control flowchart and lifecycle Incident sequence | Where are local, redacted model-visible, external, and provider boundaries enforced? | Permission, provider-affinity, and V3.39 Incident contracts | Control-plane owner; trust boundary changes |
| Schema | not_applicable: JSON configuration and typed adapter schemas remain authoritative | - | Managed configuration and tests | Control-plane owner |
| Dependency/deployment | required: provider-affine control flowchart | Which managed surfaces are loaded into OpenCode? | Engineering Profile and File contracts | Control-plane owner; loaded surface changes |
| Quantitative | not_applicable: evaluation metrics are persisted evidence, but this specification makes no comparative decision from a current dataset | - | Evaluation contracts | Control-plane owner |

V3.35 corrects delivered status and evidence wording without changing provider
routing, trust boundaries, or control-plane topology. The existing view and Text
Equivalent remain current.

```mermaid
flowchart TD
    accTitle: OpenCode provider-affine control plane
    accDescr: Primaries retain lifecycle ownership and delegate bounded helpers under native role and provider allowlists. Plan children are read-only. Discovery children research or write docs. Build integrates and validates helper results. Independent slice orchestration is deferred.
    U[User or thin command] -->|Select workflow| P{Primary agent}
    P -->|Native Plan| N[Read-only planning]
    N -->|Build handoff| B[Native Build]
    P -->|Scheduled R&D only| BR[build-rnd primary]
    P -->|OpenAI entry| G[build-gpt]
    P -->|Vertex Claude entry| C[build-claude]
    P -->|Explicit agent selection only| D[Discovery Coordinator]
    D -->|Interactive investigation| LCLI[Local CLI, APIs, and notebook kernels]
    D -->|Structured edits| Q[Durable docs artifacts]
    D -->|Selected model| DH[Research and docs-only helpers]
    N -->|Selected model| RH[Read-only Explore and Scout]
    N --> S
    B --> S[Shared DBSCTR, Discovery, and QA skills]
    B -->|Selected model| H[Native inherited helpers]
    BR --> H
    G -->|OpenAI only| GH[Sol, Terra and retained reviewer]
    C -->|Vertex Claude only| CH[Sonnet 5.5 helpers]
    G --> S
    C --> S
    S --> T[Primary-owned lifecycle CLI]
    T -->|Local validated effects| W[Worktree and private local state]
    T -->|Permission required| E[External or destructive boundary]
    B -->|Desktop approval required| M[Official 1Password Environment MCP]
```

**Text Equivalent:** Ordinary commands retain the selected primary; Discovery
does not select the coordinator. Plan is read-only and requests Build mode in the
same conversation; its helpers are also read-only. Native Build and Build-R&D use
model-inheriting helpers; Build-GPT uses OpenAI helpers and Build-Claude uses
Vertex Sonnet 5.5 helpers. Discovery delegates research and docs-only artifacts.
Independent slice orchestration is deferred. The primary alone owns CLI lifecycle
state, integration and delivery; retired custom launchers remain unavailable.
The Discovery Coordinator may investigate through unrestricted
local Bash using native CLIs, APIs, and notebook kernels, writes durable artifacts
through a `docs/**`-scoped structured edit tool, and uses Scout only for privacy-safe
public facts. Governed private result bodies remain local; only locally filtered,
privacy-safe metadata enters model context. Unrestricted Discovery Bash can reach
the external boundary under prompt and standing policy rather than OpenCode command
matching. Provider-affine Build agents retain their selected providers and own
implementation and review directly. All primaries load shared lifecycle skills
and typed local adapters. Only the explicitly selected coordinator may request a
child Initiative launch; Build uses same-session Begin. Plan and subagents must
hand off denied mutations. Validated local effects may reach the worktree or private local
state; external or destructive effects remain
permission-gated for Build and confirmation-gated by policy for unrestricted
Discovery Bash. An operator-confirmed Incident fork may send only bounded,
credential-redacted Incident Evidence through typed adapters to the active model
and private local state. Host Build may request official 1Password Environment
operations, but the desktop app retains approval and the MCP never returns secret
values or manages Password Manager vaults. The control-plane owner updates this view when routing,
delegation, loaded skills, adapters, permissions, or provider boundaries change.

```mermaid
flowchart LR
    accTitle: Optional centralized durable state
    accDescr: An empty state-root setting keeps native OpenCode, DBSCTR, and Herdr locations. A configured root scopes XDG data and state paths to OpenCode and lifecycle workers, while Herdr receives only explicit component roots and its worktree location. An explicitly supplied non-empty DBSCTR worktree root overrides the wrapper's centralized default. Configuration and credentials remain local.
    C[Machine-local chezmoi data] -->|root empty| N[Native platform defaults]
    C -->|root configured| R[Central durable state root]
    R -->|XDG data and state| O[OpenCode durable state]
    R -->|DBSCTR root and registry| D[DBSCTR durable state]
    E[Explicit non-empty DBSCTR worktree root] -->|Overrides wrapper default| D
    R -->|worktree directory| H[Herdr worktrees]
    L[Local machine] -->|remain local| K[Config, credentials, caches, sockets, locks, and temporary files]
```

**Text Equivalent:** With no configured root, every component keeps its native
location. With a root, OpenCode and lifecycle workers receive XDG and DBSCTR
locations. Herdr receives explicit component roots and its worktree directory,
but not generic XDG paths that would redirect unrelated pane tools. A non-empty
explicit `DBSCTR_WORKTREE_ROOT` overrides only the OpenCode wrapper's centralized
worktree default. Filesystem
permission is independent of state-root configuration. Configuration, credentials, caches,
sockets, locks, and temporary files remain local. This repository change does not
move live data or restart a running OpenCode process.

```mermaid
flowchart LR
    accTitle: Client OpenCode history migration
    accDescr: A read-only host database is copied to a disposable snapshot. Only exact selected client projects and their complete session records remain. Known host paths are rebased to guest mounts, global credentials are removed, and integrity checks gate replacement of the backed-up guest database.
    H[Read-only host database] -->|SQLite backup API| S[Disposable snapshot]
    S -->|Exact project allowlist| P[Selected client projects and sessions]
    P -->|Rebase known prefixes| R[Guest repository and worktree paths]
    R -->|Scrub host-global identity| V[Validated migration candidate]
    V -->|Integrity and relationship checks| G[Backed-up client guest database]
    G -->|Failure| B[Restore guest backup]
```

**Text Equivalent:** The source OpenCode database is opened read-only and copied
with SQLite's backup API so committed WAL data is included. The disposable copy
keeps exactly the configured client projects, their complete session-related rows,
and matching event streams. It rebases only declared host path prefixes, removes
host-global credentials and unrelated event streams, then requires SQLite and
semantic relationship checks before replacing a separately backed-up client guest
database. Any failed guest smoke check restores that backup.

## Goals

- Keep native Plan and Build, plus provider-affine `build-gpt` and `build-claude`.
- Keep direct Bedrock Claude and raw LM Studio models.
- Make workflow commands inherit the selected primary agent.
- Allow local Build commands by default while gating external or destructive writes.
- Keep retained Builder definitions bounded, without making them available to ordinary primaries.
- Install only OpenCode-compatible skills, once.
- Preserve Graphify CLI, skill, graph, hooks, and health-gated query-first routing.
- Remove Claude Code, Meridian, Headroom, OMO, and their runtime state completely.
- Bind provider-specific DBSCTR entry commands to both the intended primary and
  exact model instead of relying on model selection to change the active agent.
- Optimize each primary for its provider's current prompting guidance without
  weakening executable validation or provider isolation.
- Use Luna for low-impact, high-volume OpenAI work without weakening source
  verification, implementation, or review tiers.
- Expose official 1Password Environment workflows on the managed macOS host while
  retaining desktop approval and secret non-disclosure.

## Non-goals

- No new orchestration framework, review agent, custom MCP server, or benchmark suite.
- No Graphify package changes.
- No removal of Bedrock Claude or raw LM Studio.
- No changes to V1 `dbsctr` or `discovery`.
- No Bedrock reviewer, cross-provider fallback, human-review workflow, automatic
  prompt tuning, or provider-account telemetry.

## Ubiquitous Language

| Term | Meaning |
|---|---|
| Control Plane | Managed OpenCode config, agents, commands, permissions, skills, and routing. |
| Provider Affinity | Delegation remains inside the active primary's provider family. |
| Local Build Command | In-worktree command without external, destructive, deploy, publish, or Git-write effects. |
| Runtime Residue | Unmanaged config, package, service, authentication, cache, or backup from a removed integration. |
| Graph Health Gate | Freshness and relevance check before trusting a Graphify query. |
| Provider Entry Command | Command that atomically selects a provider-affine primary and its exact model. |
| Provider Overlay | Conditional prompt guidance loaded only for the selected provider family. |
| Integration Evidence | Tests, contracts, diff coherence, and downstream checks; not a generic request for the model to review itself again. |
| Evaluation Cohort | Five comparable completed cycles evaluated under one versioned rubric without automatic remediation authority. |
| Scoped Runtime Environment | Component-specific state variables exported only to the runtime that owns their paths, rather than inherited by every child process. |
| Discovery Coordinator | User-facing primary that investigates and coordinates Discovery, persists durable `docs/**` artifacts, and requests exact approval before launching a ready slice. |

## Behavior

### Provider-neutral commands

Given any selected primary, when `/dbsctr`, `/discovery`, or `/qa` runs, then
the command uses that primary without an agent or subtask override.

### Plan and Build permissions

Given a Plan primary, edits are denied and Bash requires approval. Given a Build
primary, local commands run by default while known external, destructive,
deployment, publishing, and Git-write commands require approval.

### Interactive Discovery permissions

Given the Discovery Coordinator needs live local or private-system evidence, when
it investigates a bounded question, then unrestricted Bash is available for the
native CLI, API, or notebook-kernel path. It does not use browser automation as a
shell proxy when a direct interface exists. Its structured edit permission remains
limited to `docs/**`, but Bash is not a filesystem or side-effect sandbox; external,
destructive, costly, irreversible, and material scope-expansion actions retain the
user-confirmation boundary. Governed private result bodies remain local and only
locally filtered, privacy-safe metadata or bounded typed-adapter output may enter
hosted-model context.

### Scoped centralized state

Given a machine configures a centralized state root, when launchd starts Herdr,
then the server and its panes receive explicit DBSCTR, Hermes, and state-root
variables but no generic XDG data or state home. When the managed OpenCode wrapper
or a lifecycle worker starts, it still receives the configured XDG paths. An
active Herdr server remains undisturbed and adopts the corrected environment at
its next natural start.

Given an explicit non-empty `DBSCTR_WORKTREE_ROOT` at OpenCode launch, the wrapper
passes it as one literal value, even with spaces or shell metacharacters. Given an
absent or empty value and centralized state, it supplies the configured worktree
default. Without centralized state it preserves native routing. XDG data, DBSCTR
state, identity, startup guards, managed executable selection and arguments are
unchanged. Render with chezmoi and execute against an inert capture endpoint to
verify these boundaries before a targeted apply; never deploy from stale source.

### Bounded Jira reads

Given a user explicitly supplies a Jira key or URL, the global and native Plan
Bash maps allow direct ACLI account-status, work-item view, and comment-list
reads. Broader JQL research remains ask-gated and denies pagination, browser, and
filter forms. Other direct ACLI commands, absolute paths, common wrappers,
and shell chaining or redirection remain denied. Writing behavior and consent are
owned by `writing_skills`; this control plane owns only the coarse permission
boundary.

### Native Plan-to-Build handoff

Given native Plan completes planning, its built-in exit path targets the native
`build` agent. Native Build therefore remains enabled. `build-gpt` and
`build-claude` are lowercase filename-derived custom-primary IDs selected through
the agent control or exact `--agent` value; changing only the model does not
change the active agent.

### Bounded Builder

Given an allowlisted provider-local Builder, it may edit owned in-worktree files and
run focused checks, but cannot use external directories, delegate, write Git
state, deploy, publish, or perform external writes.

### Provider affinity

Build-Claude and Build-GPT delegate only to their fixed-provider helper allowlists.
Native Plan defaults to GPT-6.3 Astra Max; native Build and its top-level workers
default to GPT-6.2 Sol Medium. Build-Claude defaults to Vertex Opus 5.5 High;
its top-level workers explicitly select Vertex Sonnet 5.5 Medium at launch.
No fallback crosses providers silently. Defaults do not lock a manually changed
session model; the operator retains the configured fixed-primary provider.

### Exact provider entry

Given the user invokes `/dbsctr-gpt`, when OpenCode starts the workflow, then it
selects `build-gpt` with `openai/gpt-6.1-sol-fast`. Given the user invokes
`/dbsctr-claude`, then it selects `build-claude` with
`google-vertex/claude-opus-5-5@default` at high reasoning effort. The
existing provider-neutral `/dbsctr` command continues to inherit the selected
primary.

### Provider-native review behavior

Primaries retain review ownership and executable evidence. Existing reviewer
configuration remains; no new mandatory delegation is added. A required independent review not available within this authority is
a capability blocker, never permission to delegate or waive the gate silently.

### No cross-client fallback

Given a provider model, credential, or optimized subagent is unavailable, when a
workflow cannot use its selected route, then it reports unavailability and never
switches between OpenAI and Bedrock automatically. Opus 5 configuration may be
delivered before live account access is available; the missing live inference is
tracked as a bounded operational follow-up and does not restore Opus 4.8.

### Exact private evaluation identity

Given sanitized lifecycle telemetry is available, when provider-native effects
are evaluated, then it records allowlisted provider, model, agent,
`session_relation`, core revision, provider-overlay revision, gate outcomes,
remediation, tools, elapsed time, tokens, and cost. It never records an AWS
account, account/user role, email, client label, prompt, transcript content,
credential, URL, or path.

Exact telemetry is a separately versioned nested envelope, not federation schema
version `2`. Telemetry schema `2` adds bounded provider/model/agent ID sets,
`session_relation` (`primary` or `child`), core and overlay revisions, per-field
availability, and existing aggregate metrics. Legacy telemetry remains readable
with every unavailable field explicit. The helper, VM exporter, and typed adapter
validate the same exact schema before federation transports it unchanged.

For new cycles, the loaded OpenCode runtime supplies one immutable harness
activation identity containing exact primary agent/model/provider and the
core/overlay revisions it loaded. Validated begin or attach records that identity;
an on-disk digest observed after process start is not runtime evidence. Every
attached root session must agree. Missing, conflicting, unmanaged, or historical
identity without authoritative retained evidence remains `unavailable`; timestamp
or deployment-history guesses are forbidden.

Given five comparable completed cycles are available, when the R&D worker runs,
then it produces a report-only evaluation and labels simultaneous model and
prompt changes as confounded. Any prompt, model, agent, or routing change starts
a separately approved DBSCTR cycle.

The evaluator extends DAI-011's deployed federation contract rather than creating
another scan path: each source is captured once, pages replay by immutable
`capture_id`, source capture remains concurrent and manifest-ordered, and
an eligible evaluation atomically persists its own sanitized five-member cohort
and report before unreferenced transient captures expire. Evaluation runs at the
next eligible weekly worker execution without changing or halting its cadence.

The typed adapter privately records a transient terminal capture receipt keyed by
the existing manifest digest. It contains ordered source/capture/query/exclusion
identity, a distinct source-local `privacy_epoch_digest`, and page/member digests,
completes missing pages from immutable captures, and supports single-page passes
where continuation `source_state` is `null`. Federation manifest schema `2` and
its pagination response remain unchanged. Capture `exclusion_digest` continues to
bind worker self-exclusion and is never interpreted as privacy-forget state.

One report member is one completed DBSCTR cycle, represented as structured
`source_id` plus `cycle_id`, never a colon-joined host identifier. Eligibility
requires one exact root-session cycle correlation, one primary provider/model/
agent/core/overlay identity, same-provider children, and complete required
metrics. The first five unused eligible cycles for one exact harness identity are
ordered by completion time then cycle ID. Risk, context, and delivery distributions
are report confounders rather than nondeterministic selection rules.

### ChatGPT OAuth model exposure

Given OpenAI uses ChatGPT OAuth, only models and reasoning-effort variants
supported by that route are exposed. Native Plan and `build-gpt` use base
GPT-5.6 Sol with medium effort by default, while the user may select another
supported effort variant. No agent or provider override claims unavailable Pro
reasoning mode. The ChatGPT OAuth backend rejects base Sol requests containing
`reasoning.mode: "pro"` with `unsupported_value`.

Given managed defaults are rendered, `small_model` resolves to GPT-5.6 Luna for
automatic title generation. This setting does not claim to route compaction,
summary generation, implementation, or review through Luna.

### Managed compaction retention

Given managed defaults are rendered, automatic compaction preserves up to
65,536 tokens from the most recent turns verbatim. OpenCode continues to own the
automatic trigger, safety reserve, pruning, and turn-count defaults. Older
conversation content remains summary-backed, so durable specifications and cycle
evidence remain authoritative for requirements and raw evidence outside the
recent tail.

Given either `openai/gpt-5.6-sol` or `openai/gpt-5.6-sol-fast` is resolved, its
managed provider metadata reports a 1,050,000-token context window partitioned
into at most 922,000 input tokens and 128,000 output tokens. With OpenCode
1.18.25's inherited 20,000-token reserve, automatic compaction begins at roughly
902,000 input tokens instead of the stale roughly 252,000-token threshold. The
Fast identity continues to select priority processing; model routing and
reasoning effort do not change.

Given provider metadata later becomes authoritative at or above these limits,
the managed override may be retired after rendered and resolved configuration
prove that removing it preserves the same limits. If the provider lowers a
limit, managed metadata must be corrected before use rather than allowing
requests beyond the supported boundary.

Given `build-gpt` delegates bounded source discovery, `explore-openai` uses
GPT-5.6 Luna with low reasoning effort and remains read-only. Scout and Builder
continue to use GPT-5.6 Terra with medium effort, and Reviewer continues to use
GPT-5.6 Sol with medium effort. The primary verifies source-backed exploration
results and retries a failed optimized route once on its active OpenAI flagship;
no failure changes provider family.

The accepted baseline is the prior Terra route with identical Explore prompt and
permissions. Contract tests must prove that only the model identity changes.
Current provider metadata prices Luna at one tenth of Terra's input, cached-input,
and output token rates; no latency or quality improvement is claimed without
separate measured evidence. Reassess the route when OAuth entitlement changes,
the model is deprecated, or observed retries materially offset the cost benefit.

### Removed integrations

Given deployment completes, Claude Code, Meridian, Headroom, OMO, their wrappers,
providers, services, packages, skills, authentication, state, backups, and
historical project documentation are absent. Bedrock Claude remains available.

### Graphify preservation

Given an existing graph, architecture work checks graph freshness and relevance,
queries it when useful, verifies findings against source, and falls back to
source search when stale or weak. Full Graphify creation, update, query, and Git
hook behavior remains available without a duplicate project plugin.

### Private DBSCTR review

Given `/dbsctr-review` runs under any selected primary, it loads the unversioned
review skill and uses a read-only typed scan. Persisting the sanitized private
report asks through a separate typed completion permission. The completion tool
writes only DBSCTR operational review state and grants no repository mutation.

Given a review spans pages, when the first page captures a snapshot, then typed
continuations and completion preserve that snapshot and reject changed sanitized
candidate metadata. Session prose without structured lifecycle authority reports
`unknown` rather than a guessed terminal state.

Given detailed reports exceed 90 days, completion or explicit maintenance prunes
them while compact private reviewed-ID tombstones preserve review progress.
Candidates expose independent Cycle Record states and page-local urgency without
inventing an aggregate state.

Given `/incident` runs in an OpenCode fork, it loads the unversioned Incident
skill and uses a read-only typed scan before asking separately to register or
update private Incident state. Registration requires the invoking child session,
bounded credential-redacted evidence, and operator-confirmed classification.
The typed write grants no repository mutation or automatic remediation.

Given `/dbsctr-review` scans the operational inbox, it presents registered
Incidents and unclaimed automatic Signals before ordinary Review Candidates.
Incident lifecycle writes remain separate from ordinary review completion and
remain denied to Plan and subagents.

### Autonomous R&D worker

Given a fresh scheduled `build-rnd` primary session, when its managed worker command
runs, then it applies exactly one assigned lens to all eligible global sanitized
review evidence, compares it with the
private improvement ledger, this repository's specs/source/tests and GitHub
state, and authoritative external documentation through Scout when useful.

Given a defensible distinct opportunity, when the worker claims it atomically,
then it records lens telemetry and runs Discovery in the same session. Explicit
autonomous readiness may durably authorize noncritical P1-P3 work only when no
material question remains; exact operator confirmation is recorded separately.
P0, critical, and uncertain work waits for the operator.

Given autonomous readiness or explicit proceed and completed Discovery, when the worker begins DBSCTR,
then it edits only the helper-owned isolated worktree for this source and may use
the typed claim and draft-PR delivery interfaces. Builder and read-only subagents
remain denied those writes.

Given any agent other than `build-rnd`, when it considers a VM implementation
handoff, then `dbsctr_vm_handoff` is denied rather than probed. The tool is only
the final approved step of `/dbsctr-improve`; it is not a dry run, capability
probe, Initiative launcher, or ordinary host Build operation.

Given no distinct finding under the assigned lens, then the worker records
no-yield and its exact telemetry. Typed federation removes review-worker session
families before returning ordinary-lens pages; only `review_session_governance`
receives attributed review sessions, and legacy unattributed sessions fail
closed into neither scope. No lens manufactures a proposal merely to finish a run.

Given typed cycle begin runs, stable OpenCode tool context records the initiating
session and worktree in the Cycle Record. Optional Herdr launch metadata remains
advisory, uses no-focus launch, and never changes lifecycle state or cleanup.

Given an approved Build implementation is handed to a managed VM, the adapter
uses the lowercase Herdr agent identity `dbsctr-handoff` and the managed
OpenCode `run --agent build --interactive` contract. The Build authority remains
hard-coded rather than caller-controlled, and handoff requires the distribution
context's exact host/guest OpenCode version parity.

Given `build-rnd` requests that handoff, before permission or VM access the
adapter requires `DBSCTR_RND_WORKER_ID` to equal the requested worker, reads one
authoritative worker from the ledger, and requires the invoking session,
Discovery state, operator or autonomous authorization, Discovery report, exact
declared paths, and autonomous readiness risk to match. Missing, placeholder,
stale, or mismatched evidence fails without running parity or Herdr. Approval is
bound to the resolved workspace and VM instance; after approval the adapter
rereads the worker ledger, runs parity in one process bound to that approved
instance, and rereads the ledger again immediately before any `limactl` call.

Given a Build session remains rooted in the source checkout, typed reconciliation
may name an isolated linked worktree. The adapter canonicalizes both paths and
requires an exact Git top-level beneath the managed DBSCTR worktree root and the
same Git common directory before invoking the lifecycle helper; outside-root and
foreign repositories fail before reconciliation.

Given `/dbsctr-review` is asked to inspect history, a separate read-only typed
tool includes reviewed candidates through bounded composable filters and fixed
cohort replay. A schema-validated history-save tool has standing authority only
for sanitized private reports and cohort manifests; it never changes operational
review markers or repository state and remains denied to Builder subagents.
The save tool optionally forwards the source history page's `limit` and `cursor`
so complete-page cohorts can use source-bound exact-member revalidation; callers
that omit them retain strict whole-snapshot validation.

### Runtime Health And Compact Analytics Interfaces

OCP-17 runtime health and OCP-18 compact analytics are current after deployment.
The typed adapters preserve the helper's authoritative history, telemetry, and
benchmark contracts.

Given a validated Build primary attaches its current runtime to an active cycle,
the typed control plane accepts an explicit cycle worktree, canonicalizes it
beneath `DBSCTR_WORKTREE_ROOT`, and keeps it as that session's cycle-tool target.
The helper persists only validated runtime identity; an unrelated OpenCode launch
path is not added to the Cycle Record. Subsequent cycle-scoped typed operations
route to the target without requiring an OpenCode relaunch. Herdr health remains
advisory metadata for the actual launch context and is one of `healthy`,
`missing`, `ambiguous`, or `unavailable`; malformed Herdr output fails closed and
never changes a Cycle Record, gate result, or improvement state.

Runtime attachment requires structured message identity that resolves through
the authoritative OpenCode database to a parentless primary session and exactly
matches the supplied session ID. The attachment command accepts no database
override. Child Builder sessions fail at the helper boundary even if a shell
wrapper bypasses textual command matching; supplying a primary message can only
idempotently attach that primary.

`dbsctr_runtime_health` invokes only structured `herdr pane current`. Outside a
Herdr runtime or when the command is unavailable it returns `unavailable`; a
valid absent pane returns `missing`; malformed output or mismatched OpenCode
session/worktree identity returns `ambiguous`; and an exact current pane returns
`healthy` with bounded presentation IDs and normalized agent status. It emits no
path, command error, or private content and performs no write. The Herdr probe
has a two-second timeout and 64 KiB output cap, and compares canonical existing
worktree paths so equivalent macOS/symlink spellings do not create false health.
The probe runs in its own process group so timeout terminates descendants that
retain output pipes.

Given a caller requests compact history or benchmark evidence after the matching
helper interface is finalized and deployed, typed adapters
expose bounded capture summary, ordered member drill-down, exact replay, telemetry
availability, and versioned benchmark results from finalized helper JSON
contracts. Schemas reject unknown arguments, invalid cursors, oversized requests,
and malformed helper output. No adapter returns an unbounded member collection.
The read-only tools are `dbsctr_history_capture`, `dbsctr_history_telemetry`, and
`dbsctr_benchmark`. They execute argument vectors without a shell, cap combined
helper output at 256 KiB with a 30-second timeout, reject unsafe path/URL content,
and validate the returned contract before exposure. Legacy history without a
telemetry envelope is normalized only to explicit `unavailable` fields; adapters
never infer a value or classification.

Read-only classification permits the lifecycle helper to create an owner-private
transient aggregate capture as a derived cache. The helper owns its lock, atomic
publication, exact source/query binding, 24-hour retention, privacy invalidation,
and expired unreferenced cleanup. A failed create leaves no capture. This cache
cannot change review markers, Incidents, cycles, gates, claims, or canonical
source state and therefore does not grant a private-state mutation permission.

Plan, Reviewer, Explore, Scout, and Builder agents cannot attach runtimes or
write analytics state. Read-only analytics access and permissioned private-state
writes remain separate tools. OpenCode adapters never duplicate helper lifecycle,
capture, attribution, or benchmark state machines.

### Scout-only current documentation

Given a Scout-class subagent needs current dependency documentation, when it
uses Context7, then OpenCode connects to the managed remote MCP endpoint and
exposes only `context7_*` tools to Scout-class agents. Primary, Builder,
Reviewer, and Explore agents cannot use those tools.

Given `CONTEXT7_API_KEY` is non-empty, Context7 requests use it through runtime
environment substitution. Given it is absent, Context7 remains usable through
its anonymous service and no credential is required. The key is never stored in
Git, rendered source, agent prompts, logs, or tool arguments.

Context7 results are research hints. Scout verifies material claims against
project source or authoritative upstream documentation and reports uncertainty.

### Approved 1Password Environment operations

Given OpenCode runs on the managed macOS host and the official desktop MCP is
enabled, when the primary Build agent invokes a `1password_*` Environment tool,
then OpenCode asks for tool permission, starts exactly
`/usr/local/bin/1password-mcp`, and the 1Password desktop app owns authentication,
Environment selection, approval, and lock expiry. All other agents inherit a
global deny for these tools.

Given the same source renders in a Fedora Lima guest, when OpenCode loads its
configuration, then no 1Password MCP entry exists because the desktop application
and its local authorization boundary are absent.

Given an agent needs Password Manager vault items, service-account access grants,
or plaintext Environment values, when it considers this MCP, then it reports the
capability mismatch and uses a separately approved `op` CLI or operator workflow.
The MCP never claims to retrieve Environment secret values.

### Standing typed cycle begin

Given Build invokes `dbsctr_begin` with an applicability plan, when OpenCode
dispatches the typed tool, then it runs without another permission prompt. The
helper still validates the committed profile, upstream, worktree safety, ahead
commits, plan, risk, and arguments before creating local cycle state.

Plan continues to deny `dbsctr_begin` and returns a Build Handoff. Direct
destructive operations, external writes, deployment, DVC push, and non-DBSCTR
Git push retain their existing permission boundaries. Ordinary typed Begin rejects
`launch=true` before side effects; the selected coordinator owns child launch.

Given an approved coordinator Initiative launch is invoked from a Herdr-managed
OpenCode pane, when the shared launcher creates its Build tab, then it resolves
the live caller pane and creates one new tab explicitly in that pane's workspace.
Herdr UI focus never selects the destination. Missing or mismatched caller
workspace identity fails before a tab can be retained; existing sessions are not
moved or closed automatically.

### Initiative slice launch

Given an Initiative slice has a fresh readiness receipt and exact approval, when
the Discovery Coordinator invokes `dbsctr_initiative_launch`, then OpenCode asks
for the digest-bound launch and creates the isolated child Build in the same Herdr
workspace. Native and provider-affine Build agents, Plan, and all subagents deny
the child launcher. They never probe it or substitute `dbsctr_vm_handoff`, which
remains a distinct sanitized VM implementation workflow.

Given a primary Build invokes `dbsctr_begin` with an explicit
Initiative manifest, slice, and `proceed=true`, then the adapter executes the same
fresh receipt, exact approval, repository, plan-digest, ownership, and mutation
checks, attaches the current runtime, and creates no Herdr child. For a
cross-repository slice, the nested Initiative input names separate coordinator
and context-home checkouts; the relative manifest resolves only in the
coordinator, while the plan and cycle resolve only in the context home. Both
origins and every approval-bound input are checked again after approval. Omitting
the checkout fields preserves same-repository behavior. Ordinary `dbsctr_begin`
remains prompt-free, and Plan and subagents continue to deny it.

Given the primary orchestrator operates on a helper-created isolated worktree,
OpenCode allows external-directory access beneath the native worktree root and,
when configured, the exact centralized state root. Provider-specific Build
primaries inherit those generated global paths rather than replacing them with a
native-only rule. Plan and every subagent retain their existing restrictions;
Builder agents remain confined to the worktree where they were launched.

Given a Build primary deploys the standalone AI dotfiles source, it may read and
edit only the machine-local `~/.config/dotfiles-ai/**` config and persistent
state directory outside the worktree. Plan and subagents remain denied, and no
personal chezmoi, credential, or arbitrary external path is exposed.

Given a workspace mount declares non-empty reference metadata, when chezmoi
renders OpenCode configuration, then it exposes the host or guest path under the
configured reference name. A mount without reference metadata is omitted. The
absolute path never enters shared defaults or generated documentation.

### Sandboxed Client Runtime

Given OpenCode runs inside a managed client VM, its VM profile auto-approves
every permission not explicitly denied, uses only VM-local configuration,
credentials, plugins, MCP state, and session database, and cannot access the
host OpenCode database or unmounted host paths.

Given Herdr restores a VM pane after restart, OpenCode resumes the exact session
under the same always-auto VM policy even though Herdr's native resume argv omits
the original `--auto` flag. Host OpenCode permissions remain unchanged.

Given the managed host Herdr server restarts, when a persisted active-session
manifest names an existing empty pane, existing directory, and exact session in
the configured OpenCode database, then recovery launches
`~/.local/bin/opencode --session SESSION` in that pane. Sessions already running
are skipped. Missing state, invalid manifest entries, missing directories,
unknown sessions, occupied panes, launch failures, or identity mismatches are
reported and never create substitute sessions. Herdr's persisted layout remains
authoritative; recovery does not create, close, or rearrange panes.
While Herdr runs, its owner snapshots exact foreground OpenCode pane, directory,
and session argv atomically once per minute. A restart therefore restores the
latest observed active set, including sessions opened after deployment.

Native Task subagents remain child sessions in their owning OpenCode server and
filesystem. The control plane does not claim per-subagent VM isolation; host and
VM OpenCode servers are separate runtimes.

Given an operator migrates host OpenCode history into a replaceable managed guest,
when the migration candidate is built, then the host database is opened read-only
and SQLite creates a consistent backup at a new path. The candidate keeps only
the exact declared project roots and their complete session graph, rewrites only
declared path prefixes, retains event streams whose aggregate is a retained
session, and removes host-global account and credential rows.

Given a project root is absent or duplicated, a required table or column is
unknown, an output already exists, a path remains under a declared old prefix,
or a retained session has a dangling parent, workspace, message, part, or event
relationship, when migration runs, then it fails without changing the source or
guest database and reports only bounded counts and field names.

Given the disposable candidate passes validation, when guest cutover occurs,
then the guest OpenCode and Herdr writers are stopped, its existing database is
backed up, the candidate is installed with owner-only permissions, and a fresh
guest process lists representative root and child sessions. Failed startup,
integrity, count, path, or resume checks restore the guest backup.

Given the client VM is running and Tailscale SSH is available, when a remote operator
attaches, then `herdr --remote HOST` connects directly to the guest Herdr server;
an intermediate host Herdr session and shell alias are not required for that path.

Given host R&D requests VM history, a VM-local adapter scans only its local
database and returns one size- and time-bounded sanitized source envelope. The
host adapter accepts only configured instance IDs and fixed commands, namespaces
opaque identities by source, and rejects raw paths, URLs, transcript content,
unknown schema fields, changed continuation identity, and oversized output.
Independent source captures run concurrently with at most four workers and remain
ordered in the manifest. The typed aggregate call has no wall-clock timeout;
each source exporter retains its own 120-second deadline and the aggregate output
remains bounded. Every continuation is served from the source's immutable private
capture instead of rescanning its live OpenCode database.
The typed adapter independently reads the managed sandbox configuration and
rejects changed source membership or order. Federated reads explicitly create
private transient captures; unreferenced captures expire after 24 hours.

Given an approved and ledger-validated host handoff, the configured Build workspace OpenCode receives only the sanitized
context and approval identity plus instructions to start a distinct VM-owned
DBSCTR draft-PR cycle. The typed call returns only bounded Herdr launch
acceptance and presentation identity; cycle and draft-PR progress remain
guest-authoritative and are observed separately. It never attaches a VM runtime
to the host cycle or shares a Cycle Record across machines.

Given Hermes starts an R&D worker, OpenCode launches directly in the profile's
declared repository and returns one native session ID before improvement
registration. Herdr workspace, tab, and pane IDs are optional presentation fields,
not registration preconditions. A gateway restart re-reads the DBSCTR worker and
exact OpenCode session before any `opencode -s SESSION` recovery; an existing,
duplicate, missing, or ambiguous session blocks rather than starting substitute
work. Hermes may deliver the session ID for manual attachment but may not send a
Discovery answer, `proceed`, permission selection, merge, release, or deployment
instruction. Host, client, and personal OpenCode runtimes retain separate databases,
credentials, permissions, and Cycle Records.

The typed read interface is `dbsctr_review_federated`; it accepts the existing
history filters plus cursor and limit and returns the validated federated source
manifest schema version `2`. Continuation state binds its capture ID and normalized filter query, and the typed
boundary recomputes the manifest digest and correlates each state with its source
page. The separate read-only `dbsctr_lens_summary` interface asks every configured
source to inspect one complete immutable capture under a versioned lens and exact
review-session scope. It returns complete fixed distributions and at most 20
deterministic evidence projections per source, recomputes the terminal manifest
and telemetry, and writes a private lens receipt only for all-source success.
The existing provider-affine control flow remains current because this adds a
validated local adapter without changing provider routing. The typed write interface is `dbsctr_vm_handoff`; it accepts one
schema-versioned sanitized approved report and asks before launching the VM
session. Only the dedicated `build-rnd` primary exposes it under `ask`; ordinary
Build, provider-affine primaries, Plan, Discovery, and every subagent deny it.

## Contracts

- Host restart recovery reads only schema-versioned entries containing exact
  `pane_id`, `directory`, and `session_id` values. It validates session identity
  against the configured SQLite database and invokes the absolute managed
  OpenCode wrapper so external XDG state does not depend on pane `PATH`.
- Recovery accepts only canonical Herdr pane and OpenCode session identifiers,
  shell-quotes the validated wrapper argv, bounds Herdr API calls, and replaces
  captures atomically.
- VM handoff authorization is fail-closed before permission and VM access: the
  environment worker, request worker, ledger worker/session/state/authorization,
  persisted Discovery report, exact scope paths, and autonomous readiness risk
  must agree. Shape-valid placeholders carry no authority.
- The Herdr LaunchAgent must not export `XDG_DATA_HOME` or `XDG_STATE_HOME`.
  It retains `DOTFILES_AI_STATE_ROOT`, explicit DBSCTR paths, and `HERMES_HOME`;
  the OpenCode wrapper and scoped lifecycle LaunchAgents remain the owners of
  centralized XDG paths.
- Applying a changed Herdr plist while a server is active must not restart or
  boot out the server. The corrected environment becomes effective at the next
  natural login, reboot, or otherwise operator-approved server replacement.

- `$schema` remains `https://opencode.ai/config.json` and rendered config passes
  the current schema/runtime parser.
- `compaction.preserve_recent_tokens` is `65536`; `auto`, `prune`, `tail_turns`,
  and `reserved` remain omitted so OpenCode defaults govern them.
- Base and Fast GPT-5.6 Sol resolve to context `1050000`, input `922000`, and
  output `128000`; current inherited reserve behavior yields an approximately
  `902000`-token automatic compaction threshold.
- Direct provider `anthropic` is denied; `amazon-bedrock` is not.
- Raw `lmstudio` remains configured; `headroom` and `headroom-lmstudio` do not.
- Native Plan remains the startup default and native Build stays enabled as the
  built-in Plan exit target.
- `gpt-5.6-sol-pro`, `Plan-GPT-Pro`, `Plan-GPT-Pro-Max`, and `Build-GPT-Pro`
  are absent while ChatGPT OAuth excludes Pro reasoning mode.
- Native Plan and `build-gpt` resolve to `openai/gpt-5.6-sol-fast` with `medium`
  as their default effort; OpenAI Explore uses Luna Fast low, while Scout and
  Builder use Terra Fast medium. Fast model identities select OpenAI priority
  processing; they do not replace reasoning-effort variants.
- `build-claude` resolves to `amazon-bedrock/global.anthropic.claude-opus-5`
  with high reasoning effort; Bedrock optimized subagents remain on Sonnet 5
  medium. Opus 4.8 is retired rather than retained as fallback.
- `/dbsctr-gpt` and `/dbsctr-claude` bind exact primary and model identities;
  `/dbsctr` remains provider-neutral.
- Primaries delegate only to role-appropriate allowlisted helpers. Plan cannot
  launch writing helpers; Discovery writers are docs-only. Review is primary-owned.
- An unavailable assigned helper/model is reported without automatic provider
  or flagship substitution.
- Provider telemetry uses exact allowlisted runtime identity without provider
  account or billing-client metadata.
- Provider-neutral commands contain no fixed `agent` field. `/dbsctr-gpt` fixes
  `agent: build-gpt` and `model: openai/gpt-5.6-sol-fast`; `/dbsctr-claude` fixes
  `agent: build-claude` and
  `model: amazon-bedrock/global.anthropic.claude-opus-5`.
- `/dbsctr-review` contains no fixed agent field and loads its exact skill.
- `/incident` contains no fixed agent field and loads `dbsctr-incident`.
- `dbsctr_review` is read-only and allowed; `dbsctr_review_complete` asks before
  writing private operational state and remains denied to Builder subagents.
- `dbsctr_incident_scan` is read-only and allowed. `dbsctr_incident_register`,
  `dbsctr_incident_update`, and `dbsctr_incident_forget` ask before changing the
  private ledger and remain denied to Plan and subagents.
- `dbsctr_review_history` is read-only and allowed. `dbsctr_review_history_save`
  is allowed only for validated private history reports and remains denied to
  Builder subagents.
- `dbsctr_begin` is allowed for Build without an internal approval callback;
  Plan denies it, and the helper remains the authoritative safety boundary.
- Global external-directory access is allowed so primaries can use installed
  skills, worktrees, and machine-local configuration without path allowlist drift.
  Plan edit denial and explicit Builder external-directory denial remain separate
  controls; OS access does not authorize external disclosure or lifecycle mutation.
- `dotfiles_ai.state.root` is optional and empty by default. When set, managed
  LaunchAgents receive `DOTFILES_AI_STATE_ROOT`, XDG data/state homes, the DBSCTR
  state/worktree roots, and existing DBSCTR R&D file locations beneath that root.
  Herdr receives `<root>/herdr/worktrees`; native paths remain unchanged when the
  setting is absent or empty.
- A configured centralized root changes storage locations, not OpenCode
  external-directory permission. Native and centralized state are equally
  accessible subject to OS permissions and explicit agent restrictions.
- Existing OpenCode, DBSCTR review, and R&D SQLite stores remain SQLite. This
  change introduces no database engine. OCP-38 permits only a read-only SQLite
  backup into a new disposable file and requires a fresh guest OpenCode process
  after validated cutover.
- The migration tool accepts one source and new output file plus exact
  `HOST=GUEST` project mappings and optional declared path-prefix mappings. It
  refuses symlinks, an existing output, an unsupported schema, missing or
  duplicate projects, and any source/output identity collision.
- Project deletion must cascade through every declared project/session foreign
  key. Event sequences have no session foreign key, so the tool separately keeps
  only aggregates belonging to retained sessions. It rejects dangling
  `session.parent_id`, `session.workspace_id`, and `part.session_id` semantics
  that SQLite cannot enforce.
- `account`, `account_state`, `control_account`, and `credential` are always empty
  in the candidate. Migration and schema records remain intact. Raw transcript,
  title, event, token, path, credential, and URL values never enter logs or Git.
- Every declared old path prefix is absent from `project.worktree`,
  `project_directory.directory`, and `session.directory` after rebasing. Unknown
  historical paths remain explicit validation failures when covered by a
  declared prefix; content inside opaque JSON payloads is reported only as a
  count and is not rewritten speculatively.
- Live cutover is a separate reversible deployment step. It requires source and
  candidate digests, a guest backup, owner-only database permissions, exact
  selected-project and session counts, and post-start smoke evidence. The source
  database is never deleted or modified.
- Workspace mounts may declare optional reference names and descriptions. A
  declared reference renders its host path on macOS and guest path in the owning
  VM; mounts without reference metadata are not advertised to OpenCode.
- Configured references advertise supporting repositories without defining a
  filesystem allowlist. The managed global `external_directory: allow` avoids
  overriding OpenCode-generated skill access with a later broad deny.
- Context7 is a managed remote MCP server. Its tools are globally disabled and
  enabled only for Scout-class agents. Its API key is optional and environment-
  backed when available.
- The `1password` MCP is local and macOS-only. Its command is the absolute array
  `["/usr/local/bin/1password-mcp"]`, preventing a same-named third-party PATH
  executable from shadowing the desktop launcher selected by 1Password setup. The
  desktop app must have Labs MCP Server and MCP client integration enabled.
- Official 1Password MCP capability is limited to Environments: authenticate,
  create/rename/list Environments, list/append variables, and manage local env-file
  mappings. It neither returns secret values nor creates, copies, or grants access
  to Password Manager vaults/items. Existing Keychain service-token and `op run`
  contracts remain separate.
- ACLI permissions allow direct auth-status, work-item view, and comment-list
  reads; bounded JQL search asks, and unbounded/browser/filter forms are denied.
  Prompt contracts further restrict fields, limits, consent, and privacy.
- Skill names visible to OpenCode are unique.
- Unversioned lifecycle commands load DBSCTR V3; V1 is removed and V2 source is
  archived outside deployed skill paths.
- Runtime cleanup is irreversible and was explicitly approved.

### Initiative Discovery Orchestration

`/discovery` runs serially in the current primary without an agent or subtask
override. Only explicit agent selection activates the coordinator, which retains
unrestricted Bash and a `docs/**`-scoped structured edit tool. The coordinator prefers native CLI, API,
and notebook-kernel interfaces over browser automation, while user confirmation
remains required for external, destructive, costly, irreversible, or materially
expanded effects. It keeps governed private result bodies local and admits only
locally filtered, privacy-safe evidence to model context. A global OpenCode plugin reads
repository-relative Initiative manifests, invokes deterministic validation, and
injects only the durable path, digest, state, and ready-slice IDs into normal and
pre-compaction context. Invalid manifests block readiness rather than falling
back to compressed prose.

`dbsctr_initiative_launch` and explicit Initiative mode on `dbsctr_begin` validate
a fresh readiness receipt before requesting approval bound to
`initiative:slice:digest`. Only the coordinator launcher asks Herdr 0.8.2 to create a background tab
and starts a named OpenCode agent in its root pane. The adapter capability-probes
OpenCode `--fork`; supported parents fork into the target worktree, while older
clients start fresh. Both paths start with bounded receipt-free shell arguments,
then submit the same content-free cycle instruction through the confirmed agent.
An optional validated Initiative source checkout resolves cross-worktree relative
manifests. Failed attempts without an agent close only their launcher-owned tab;
only a confirmed agent may remain pending. Herdr identities remain private
advisory correlation only. The complete behavior and failure contract is in
[`features/initiative-launch-atomicity.md`](features/initiative-launch-atomicity.md).

The Discovery Coordinator asks for child Initiative launch. Primary `build`,
`build-gpt`, and `build-claude` ask only for same-session Initiative Begin. Plan
and every subagent deny both paths. Tool absence is an authorization boundary,
not a capability probe, and `dbsctr_vm_handoff` is not a fallback or alias.

### DKS query availability

`dks_context` is one optional accelerator for broad questions in a configured
project. Exact-path, fixed-commit, unconfigured-project, and stale-revision work
proceeds directly to authoritative source inspection. One attempt shares one
five-second monotonic deadline across routing, subprocess, privacy, lock,
embedding, database, and ranking work. Valid project- and revision-compatible
citation metadata is returned as explicitly untrusted `availability=available`
data. Recognized operational failure and timeout return sanitized typed
unavailability without citations, raw output, paths, process or lock identities,
or source content, then source inspection continues without automatic DKS retry.
Malformed or incompatible successful output remains a fail-closed contract error.

Automatic DKS routing remains enabled only while current paired fixed-source
evidence shows no correctness regression or added tool errors, p95 below five
seconds, and at least ten percent lower median completion time than direct source
inspection. Failure disables automatic routing without retiring the projection or
manual CLI. The complete contracts are in
[`features/dks-query-recovery.md`](features/dks-query-recovery.md) and
[`features/dks-routing-value-gate.md`](features/dks-routing-value-gate.md).

### History and Incident query availability

OpenCode validates aggregate, summary, and detailed lifecycle responses as
separate schemas. Bounded subprocess timeout becomes typed unavailability after
process-group cleanup, never an empty cohort or zero count. Aggregate and summary
results exclude private candidate, Signal, cycle, and snapshot identity from
hosted subagent prompts. Invalid successful or cross-mode output fails closed.
Lifecycle status `75` with empty stdout and stderr exactly
`source_index_unavailable\n` is a retryable local source-unavailable condition;
no other output receives that classification. Index generation, coverage, source,
privacy, path, and row identities never enter the model-visible envelope.
Ready aggregate and summary subprocesses consume the lifecycle-owned body-free
schema-version-3 snapshot. Asynchronous refresh and freshness status remain
separate operational work; a model-visible request never scans source payload
columns or synchronously repairs projection state.

## Validation Strategy

| Authority | Scope | Command | Availability |
|---|---|---|---|
| OpenCode parser | Resolved config and agents | `opencode debug config` | Required |
| JSON parser | Source/rendered config | `jq empty` | Required |
| Focused tests | Control-plane invariants | `pytest tests/test_opencode_control_plane.py` | Required |
| Chezmoi | Deployment and removals | dry-run, apply, status | Required |
| Graphify | Skill, hooks, query | version, hook status, targeted query | Required |
| Package/service inventory | Removed runtime | npm, pipx, launchctl, path checks | Required |
| MCP runtime | Context7 connection and role isolation; host-only official 1Password connection, absolute executable, Environment boundary, and guest absence | `opencode mcp list`, rendered host/guest config, plus fresh probes | Required |
| Typed begin | Prompt-free Build dispatch, helper-worktree access, and denied Plan dispatch | Focused tool/config tests plus fresh Build probe | Required |
| ACLI boundary | Key-scoped read allowlist, ask-gated JQL, Plan parity, wrapper/mutation denial, and bounded prompt contract | Writing and control-plane tests plus rendered config | Required when changed |
| Provider entry | Exact command, primary, model, effort, same-provider retry, unsupported-model failure, and provider-local task permissions | Focused config tests plus fresh GPT probe | Required after implementation |
| Opus availability | Exact Opus 5 request through the configured Bedrock route | Live smoke when account access permits | Follow-up when unavailable; no fallback |
| Evaluation identity | Privacy-safe exact identity, historical backfill, cohort replay, and report-only authority | Focused helper and adapter fixtures | Required after DAI-011 reconciliation |
| Runtime activation | Loaded identity survives fresh/restarted sessions and rejects on-disk/runtime drift or attached-root disagreement | Fresh process and stale-process fixtures | Required after implementation |
| Initiative context | Normal turns and compaction receive a freshly validated Git anchor; stale readiness cannot launch; the coordinator has interactive Bash without broader structured edits | Agent permission, plugin, helper, fork/fallback, typed-approval fixtures, and fresh shell smoke | Required when Initiative orchestration changes |
| DKS query availability | Available citations, typed operational unavailability, timeout cleanup, and malformed-success rejection | Focused Bun-backed control-plane fixtures plus live scheduled-reconcile smoke | Required when DKS tool behavior changes |
| DKS routing value | Paired fixed-source DKS-assisted versus direct inspection, exact identity, sanitized metrics, thresholds, and fail-closed disablement | Deterministic harness fixtures plus at least five real post-warmup pairs | Required before automatic DKS routing activation |
| History/Incident query availability | Mode-specific aggregate, summary, and detailed validation; timeout cleanup; unavailable-without-result; hosted privacy | Focused Bun-backed process fixtures plus fresh local smoke | Required when History/Incident adapters change |
| Centralized state | Native-default and configured-root rendering, plist validity, exact permissions, schema-4 relocation, schema-3 compatibility, and explicit rollback | Focused Herdr, control-plane, and `dbsctrctl` tests | Required before migration |
| Client history migration | Read-only consistent copy, exact selection, path rebasing, identity scrubbing, event retention, semantic relationship checks, and rollback | Focused migration tests, disposable live-data rehearsal, SQLite checks, and guest smoke | Required for OCP-38 |

## Risks

- Bash patterns are guardrails, not an OS sandbox.
- Discovery Coordinator Bash is unrestricted and can bypass its structured
  `docs/**` edit boundary. Its role prompt and the standing confirmation policy,
  not OpenCode command matching, guard source, external, destructive, costly, and
  irreversible effects.
- A same-user host agent may request 1Password Environment mutations. The desktop
  app's explicit approval and lock state remain the authorization boundary; review
  prompts before approving writes and disable the MCP integration to revoke access.
- ACLI allow patterns cannot validate every flag or same-user shell indirection;
  direct read-only skill commands and least-privileged Jira credentials remain
  necessary controls.
- Runtime deletion cannot be rolled back without reinstalling removed tools.
- Removing the duplicate Graphify project integration must not remove its global
  skill, graph, or hooks.
- OpenCode provider behavior may change across upgrades; focused contract tests
  prevent unsupported aliases from silently returning.
- VM auto approval magnifies every mounted path and credential. OS mount policy,
  denied sudo, and credential scope are required controls rather than Bash
  permission patterns.
- Multi-source review availability depends on Lima and compatible helper/schema
  revisions. Missing sources are explicit and never silently omitted.
- Typed handoff asks for approval and common raw Lima command forms are denied to
  OpenCode Bash, but same-user command policies are guardrails rather than an OS
  authorization boundary. The VM filesystem boundary remains the security
  control against host access.
- A copied OpenCode database can contain private transcripts, paths, tokens, and
  credentials. OCP-38 keeps migration files private, emits only aggregate counts,
  scrubs global identity rows, and never persists migrated data in Git.
- OpenCode's schema and event projection can change between versions. Migration
  fails on an unsupported shape and must be rehearsed with the source version
  before a newer guest process is allowed to migrate a separate copy.
- OpenCode cannot retarget native `plan_exit` to a custom primary; `build-gpt`
  and `build-claude` therefore require exact manual agent selection and a new
  message. Changing only the model leaves native Plan active.
- Context7 is externally operated and may be unavailable, rate-limited, stale,
  or incomplete; Scout reports degradation and falls back to authoritative
  sources without blocking unrelated work.
- DAI-011 is integrated at `c24f7e5`. Provider-native telemetry must extend its
  schema-v2 manifest, immutable source captures, no-rescan continuations,
  four-worker source bound, per-exporter deadlines, and 24-hour unreferenced
  capture retention without introducing another federation path.
- Opus 4.8-to-5 migration and prompt changes are confounded in early cohorts;
  reports must not attribute causality to either change alone.
- AWS authentication can succeed while model-list permission is denied. Live
  invocation availability remains separate evidence and never authorizes
  cross-provider fallback.

## Gate Ledger - Provider-Native Harness Initiative

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Domain | Provider-affine harness and evaluation language | required | passed | This bounded-context specification | - | Primary |
| Behavior | Exact routing, provider-native review, isolation, and unavailable-model behavior | required | passed | Given/When/Then scenarios and focused tests | - | Primary |
| Spec | Commands, models, prompts, telemetry, cohorts, and staged ownership | required | passed | README and BACKLOG | - | Primary |
| Contract | Identity, privacy, fallback, compatibility, and authority invariants | required | passed | 219 affected tests, one skipped | - | Primary |
| Test-driven implementation | Red/green provider, prompt, telemetry, and privacy evidence | required | passed | Helper, sandbox, lifecycle, runner, and control-plane tests | - | Primary |
| Refactor | Thin shared core and conditional provider overlays | required | passed | Diff, compilation, and externalized Bun build | - | Primary |
| Review/Integrate | Preserve DAI-011 and verify evidence without routine re-review prompts | required | passed | Integrated diff, affected QA, and final independent review with no findings | - | Primary |
| Release | Publish a versioned artifact | not_applicable | not_run | No release requested | - | User |
| Deploy | Apply managed OpenCode configuration | required | passed | Targeted chezmoi apply, empty second dry-run, source identity, resolved config | - | Primary |
| Operate | Verify routing, telemetry, and available live providers | required | passed | Fresh GPT activation passed; Opus SSO adapter follow-up recorded without fallback | - | Primary |
| Maintain/Retire | Retire Opus 4.8 and review five-cycle reports | required | passed | Opus 4.8 absent; first real report tracked after five eligible cycles | - | Primary |

## Optional continuous-validation feedback

The [typed CLI feedback contract](../continuous_validation/SESSION-HOOKS.md) uses
existing-session lookup and native queued input through the existing managed
service-registration/credential owner. Dispatch never starts or replaces a service
or creates a missing session. Exact target, installed version, freshness, active
queue delivery and idle wake require qualification. Task checkout and native
session location remain separate bindings; caller identity remains unavailable
without independent proof. The feature is default-off and grants no new native
permission, provider, model or lifecycle authority.

The independently opted-in [PR-Agent review contract](../continuous_validation/PR-AGENT.md)
adds a typed advisory completion reference for a successfully executed review.
Only a controller-validated private artifact locator and complete/partial
disposition may enter the existing queue; raw model findings remain untrusted
private artifacts. A model finding is not a failed test or formal gate result.
Existing service ownership, exact-target, intent-journal, freshness and runtime
qualification guards remain required. PR-Agent uses Vertex directly; this
extension does not run OpenCode inside the review worker or turn its session API
into a model proxy.
