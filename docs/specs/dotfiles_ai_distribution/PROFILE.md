# dotfiles-ai Distribution Engineering Profile

| Field | Default |
|---|---|
| Deliverable | Public standalone chezmoi source for DBSCTR, OpenCode, Codex CLI, Herdr, and opt-in Hermes R&D orchestration |
| Owner | Project maintainers |
| Languages/frameworks | Go templates, TOML, JSON, Markdown, Python, Bash, launchd plist, and TypeScript/Bun for OpenCode server plugins |
| Modules | Python, Security, Cloud |
| Runtime/platform support | Try Omarchy VM (Arch Linux aarch64 workstation, the sole workstation target since the 2026-11-18 retirement); the generic RHEL target for any RHEL 10 x86_64 machine ([features/rhel-target.md](features/rhel-target.md), RRW-007L; qualification pending); optional default-off Omarchy security-toolchain profile. Apple macOS remains an apply target but is neither a development host nor tested in CI (owner decision 2026-11-24); Fedora Lima guests retired 2026-11-18; chezmoi; OpenCode; Codex CLI; Herdr; launchd/systemd user services; root CPython `3.14` (`>=3.14,<3.15`) tests and managed CLI helpers |
| Compatibility | Stable local TOML keys and managed state boundaries; OpenCode-default automation; sanitized defaults; qualified native platform-local installer ownership with compatibility and recovery checks |
| Trust/data | Public configuration; credentials and machine identifiers remain local |
| Delivery | Feature branch and draft pull request; managed local deployment only after affected gates pass |
| Authorities | Rendered chezmoi output, shell syntax, checksums, `pytest`, launchd validation, and configured runtime smokes |
| Product Intent | `docs/specs/dotfiles_ai_distribution/PRODUCT.md` |

The [desktop OpenCode service](features/remote-opencode-service.md#omarchy-desktop-startup)
also covers managed native Omarchy Linux workstations on x86-64 and ARM64.
The [managed upgrade contract](features/opencode-managed-upgrades.md) extends
this service and its guarded launcher to managed Arch Linux ARM workstations
on ARM64. Other workstation features retain their own platform selections.

For these Linux service changes, use the root frozen test group and its
`ty==0.0.95` (`uv run --frozen --group test ty check` with affected paths),
root project configuration and supported Python floor. Check owned Python
helpers, scripts, tests and fixtures, including new and rendered Python.
Record the interpreter, analyzed paths, omissions and diagnostics separately
in private gate evidence. Require complete affected analysis and clean results
without new exclusions or suppressions. Qualify rendered units, native updates
and retained clients in disposable systemd environments. Keep per-machine
operation and recovery evidence separate from source qualification.

Historical RWUE-001 is elevated risk because it adds a standalone Linux platform,
shell startup, executable installers, user-service recovery, and rollback contracts.
It must preserve all existing macOS and Fedora aarch64 rendering and deployment
behavior.

The context README remains authoritative for distribution behavior and historical
cycle overrides. New cycles use this file as their Engineering Profile.

`features/native-platform-updates.md` defines approved successor update ownership.
Existing lock-gated deployments remain until qualified transition; this profile
revision does not change recorded authority of an already registered cycle.

## OpenCode Vertex routing

The [request contract](features/opencode-vertex-isolation.md) governs
per-user credential isolation. The [RHEL target](features/rhel-target.md)
owns remote-user selection and machine settings. Use the existing Bun and
native OpenCode V2 fixture authorities in addition to rendering and `pytest`.
Qualify the selected binary offline; a render or container smoke cannot prove
the behavior of an installed shared service. Keep credential files, private
answers, endpoints from live sessions and service state outside public evidence.
Requalify on runtime or provider API changes. Withdraw the owned registration
before retiring its package. See the [source handoff](../../initiatives/opencode-vertex-isolation/README.md#rhel-source-handoff)
for scope, gate applicability and downstream acceptance.

## Python runtime review and single-Python 3.14 policy

[Single Python 3.14 and fast CI](features/py314-only-fast-ci.md) supersedes the
multi-version root CI matrix in [Python runtime qualification](features/python-runtime-qualification.md):
root metadata, hosted CI (`pull_request`, `schedule`, `workflow_dispatch`),
sharding/benchmark fixtures, and RHEL 10 managed CLI helpers converge on
standard CPython `3.14` (`>=3.14,<3.15`). Monthly owner review and urgent
security intake through `docs/UPDATES.md` remain active, and isolated optional
tool locks (`prefect-mcp`, `hermes`, `dagger_runtime`, and retired `DKS`) keep
their own pinned runtimes and owners.

The `PY314-ONLY-CI-001` cycle is elevated risk, uses Python and Security, and
delivers repository Python `3.14`, RHEL helper-binding, and hosted CI sharding
source changes. Kernel, Review/Integrate and Maintain/Retire gates are required;
Release, Deploy and Operate are not applicable to source preparation, while
`main` branch-protection cutover to `test (3.14)` occurs at explicit operator
merge cutover.

## RRW-002 Approved Successor Discovery

Initiative `rhel-remote-workspace`, slice `rrw-002-rhel-user-runtime`, planned
cycle `RRW-002` (not registered), replaces only the standalone CentOS Stream 10
x86_64 target with RHEL 10 x86_64. This is approved successor Discovery, not implementation,
deployment, or release qualification evidence. Historical RWUE acceptance remains
evidence for its original platform. Readiness, gate applicability, and results
remain pending coordinator authority and primary verification; the primary must
supply the full public merged runtime SHA for downstream handoff.

- Risk remains elevated. Tools stay user-local; optional UBI10 Toolbx adds no new
  containerized toolchain or installation owner.
- The remote client is IAP-only, with no Tailscale requirement; successor source
  must remove remote-client keys `tailscale_host` and `REMOTE_DEV_TAILSCALE_HOST`.
  Unrelated macOS and Fedora Lima Tailscale behavior remains unchanged.
- Remote Atuin is local-only and preserves existing history. Each Unix user owns
  authentication; no owner or peer credentials are copied. Both users are
  supported targets, but colleague readiness is unverified until independently
  exercised.
- CI uses `registry.access.redhat.com/ubi10/ubi` for userland smoke, not proof of
  a full RHEL VM, SELinux, rootless Podman, systemd user services, or IAP.
- Bootstrap root-cause diagnostics preserve safe output without asserting an
  unverified cause. Staging, OpenShell, MarimoHub, and infrastructure stay out of
  scope. Delivery uses normal PR approval without admin bypass; private rollout
  remains separate from local disposable proof.

## OST-001 Omarchy Security Toolchain

OST-001 adds a default-off Arch (Omarchy) capability gate, a hash-pinned
BlackArch bootstrap plus curated package installer, and the self-authored
`attack-surface-probe` skill. Risk stays elevated: the pinned strap script and
BlackArch repository gain system package ownership on the opting-in host, and a
new persistent instruction-supply-chain skill enters the shared catalog.
`features/omarchy-security-toolchain.md` owns the normative contract, sourcing
evidence and exclusion boundaries (pinned runtime scanners are never shadowed).
No environment changes inside the cycle; host enablement and the validation
drill are separate operator actions.

## Discovery decisions of 2026-11-24

These overrides record decisions only. They authorize no implementation,
deployment or activation.

- **Mac support level.** The Mac keeps applying this source and keeps its
  configuration, is no longer a development host, and is not tested in CI.
  Defects there are found through the owner's direct apply; the owner previews
  each apply delta read-only first. This is an accepted risk of the
  [macOS workstation retirement](../../initiatives/macos-workstation-retirement/README.md),
  whose teardown step is withdrawn.
- **RHEL-family surface lane** (`rhel-surface-lanes`, elevated, delivery
  intent merge). UBI 10 is the only lane image. An aarch64 parity lane runs on
  the hosted arm64 runner and reports without blocking until the owner
  promotes it. Kernel, Review/Integrate and Maintain/Retire are required;
  Release, Deploy and Operate are not applicable because the slice changes
  CI only and activates nothing. The contract is
  [`features/rhel-surface-lanes.md`](features/rhel-surface-lanes.md).
- **Worktrunk upgrade** (`workstation-upgrade`, elevated, delivery intent
  merge and then an owner-run deployment). Worktrunk v0.83.0 is pinned on the
  Linux workstation and in CI; the remote-user foundation keeps v0.80.0. The
  worktree policy becomes reachable for a Linux workstation without the
  remote-user flag. Kernel, Review/Integrate, Deploy, Operate and
  Maintain/Retire are required; Release is not applicable. The contract is
  [`features/worktrunk-upgrade.md`](features/worktrunk-upgrade.md).

## LINUX-WORKER-ROLLOUT cycle overrides

Risk is `critical`: the rollout changes active host configuration,
permissions, agent routes, relay behavior and Herdr homes on the Omarchy
workstation and the RHEL workspace. Scope is the paired activation of the
already merged worker generation, plus its contract and runbook. It adds no
new runtime feature, updater, enrollment, credential or merge path. The ready
`linux-rollout-source` prerequisite source slice owns the three source fixes
(explicit `--project` helper/relay selection, scoped RHEL updater and
preview-safe Omarchy state-database guard) and is disjoint from
`executable_dbsctrctl`; D8 is preserved.

Delivery intent is merge for the contract and runbook, with Deploy and Operate
evidence from host activation. Domain, Behavior, Spec, Contract,
Test-driven implementation, Refactor, Review/Integrate, Deploy, Operate and
Maintain/Retire are required. Release is not applicable: both targets consume
the same reviewed default-branch revision directly through their managed update
owners.

The rollout delivers and applies one exact merged revision: L1–L4 on Omarchy
first, then L5–L8 on RHEL only after restored RHEL IAP SSH authentication and
Omarchy verification, through their managed update owners. It preserves local
edits, sessions, worktrees, private preimages and evidence, and never restarts
the system or the running OpenCode service. Installed bytes, rendered policy,
helper and CLI identity, and active behavior are verified separately. OpenCode
agent, permission and command changes that load at service start are recorded
installed but inactive until the next legitimate service start. Auto and
protected delivery stay disabled; draft delivery is the default acceptance
route. Under #524 the single required PR check is `test (3.14)` app `15368`;
tested-tree/race-proof accounting replaces redundant post-merge full-suite
reruns. The contract is
[`LINUX-WORKER-ROLLOUT.md`](../../initiatives/native-slice-builders/LINUX-WORKER-ROLLOUT.md).

## Visual Evidence

The linked distribution feature and rollout contracts own the canonical
diagrams and acceptance tables. This profile records the cycle overrides and
their evidence plan without duplicating those canonical views.

| Concern | Decision and review question |
| --- | --- |
| Boundary | required: the LINUX-WORKER-ROLLOUT ownership and Parts tables show which Distribution, OpenCode and Codex surfaces change and which remain outside; `linux-rollout-source` is explicitly separate. |
| Interaction | required: the rollout Behavior/acceptance table and source-slice contract show the ordered preview, apply, activation and rollback handoffs. |
| State | required: installed-but-inactive versus active and rollback transitions are preserved in the linked rollout contract. |
| Data/trust | required: private preimages, exact revision binding, and no credential or enrollment transfer are stated in the rollout contract and Risks. |
| Schema | not_applicable: existing policy, journal, receipt and configuration schemas retain their owners; this profile changes only cycle overrides. |
| Dependency/deployment | required: `linux-rollout-source` → Omarchy L1–L4 → RHEL L5–L8 after IAP auth restoration is the deployment sequence. |
| Quantitative | not_applicable: no measured speedup or throughput claim is made. |

**Text Equivalent.** The profile preserves Distribution ownership and the
paired rollout outcomes. The linked rollout contract holds the boundary,
interaction, state, data/trust and deployment tables; the only new source
prerequisite is the disjoint `linux-rollout-source` slice. Distribution
maintains this plan with the rollout contract when profile overrides,
ownership, dependency order or safety evidence change.
