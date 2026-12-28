# Paired Linux worker rollout

**L1 evidence collection only.** L2 requires verified delivery of
`linux-rollout-source` and `managed-run` (#454); L3 also requires `swarm-view`.
The #509 pin is for scope review and isolated
Omarchy rehearsal only. Owner: dotfiles-ai Distribution with the OpenCode and
DBSCTR Lifecycle owners. Profile:
`../../specs/dotfiles_ai_distribution/PROFILE.md`. Risk: `critical`: the
rollout changes active host configuration, permissions, agent routes, relay
behavior and Herdr homes on the Omarchy workstation and RHEL workspace. A
wrong revision, an apply over local edits, an accidental enrollment or an
unobserved service state can disrupt sessions or grant unintended authority.
The rollout installs the already merged worker generation; it adds no new
runtime feature, enrollment, credential or merge path. L1–L4 run on Omarchy;
L5–L8 require fresh RHEL access and verified Omarchy results. IAP SSH
worked again on 2026-12-26. The CLI and updater differed from the prior
inventory. Recheck both against the reviewed pin before use. SSH reachability
does not establish OpenCode permissions or authorize an apply.

## Decisions

The first deployment and rollback approvals covered the canary only. The
active cycle adopted the #507 amendment. This proposal preserves that
record. The new baseline has a pending source verification. A future
deployment needs a fresh pin, amendment, rehearsal,
independent review, paired previews and preimages, and separate approval.

| # | Decision |
| --- | --- |
| D1 | Retain `1ffc0a81` (#524) and `1b384d7c` (#509) as historical baselines. Resolve [source correspondence](#prerequisite-source-slice) and verify [managed worker admission](#native-worker-admission) before L2. Include `swarm-view` by L3 and repeat affected 9A–9B checks on any changed pin. Bind one exact merged revision for both hosts. Recheck protected `main` before Build, each apply and merge. Stop on movement. |
| D2 | Capture both previews and preimages before either apply. Verify Omarchy first (L1–L4). Renew RHEL IAP SSH, scope and drift checks before the RHEL apply (L5–L8). Stop on failure, access gap or drift. Both hosts receive the same reviewed revision through their existing managed update owners. |
| D3 | After separate deployment approval, install without restarting the system or the running OpenCode service. Verify installed bytes, rendered policy, helper and CLI identity, and active behavior that needs no service start. Record OpenCode agent, permission and command changes as installed but inactive until the next legitimate service start; verify them then. Deploy evidence is recorded at installation; Operate evidence for those surfaces is recorded only after the active observation. The slice is not delivered until both are recorded. |
| D4 | Do not enable Auto or protected-delivery enrollment, credentials or merge authority. `.github/dbsctr-integration.json` stays disabled. Draft delivery is the default acceptance route; protected delivery requires separate approval and enrollment. |
| D5 | Preserve local edits, sessions, worktrees, private preimages and evidence. Preview exact rendered deltas, refuse unrelated drift, retain the previous coherent generation, and roll back only through the managed update owners without replacing new edits. On a partial failure stop new launches and retain evidence. |
| D6 | Qualify with operator-selected production work through ordinary Plan and Build: at least two distinct workers, exclusive checkouts, matching cycles, one terminal result per dispatch and verified delivery. Independently observe recovery after conversation closure without replay, the relay and moving-base cases. Verify first open and exact live reuse on each host with explicit project selection, plus a controlled `coordinator_missing` hold (exit 3). Open a home only when the running service serves the reviewed `swarm` agent and selected project; otherwise record it held or inactive. |
| D7 | One production primary owns the rollout, its documents, dispatch and deployment. A separate assessor reviews overlap, isolated identity, one terminal outcome per dispatch and separately observed recovery, restart and upgrade evidence. The assessor does not dispatch or edit shared production paths. |
| D8 | The rollout changes documentation, activation evidence, the runbook and their tests only. Any missing runtime or updater change returns to its source owner before deployment. No new runtime feature, updater, enrollment, credential or merge path is added. The three known prerequisites live in the separate `linux-rollout-source` slice, not this cycle. |

## Prerequisite source slice

**#533 merged at `476e47e1`; completion is pending.** The published
`8b59efdd` was followed by smoke-test correction `0bbe4916`, then base
merge `f6145306`. The retained observation reports
`head_changed_beyond_base_refresh`. Preserve the original publication,
correction and observation. Require supported [delivery correspondence](../../specs/dbsctr_v3_lifecycle/features/draft-merge-completion.md#refresh-and-follow-up-segments)
before L2; hold if the recorded follow-up is missing. Do not register the
same work again, reconstruct a receipt or count ancestry as completion.
The [source owner](LINUX-ROLLOUT-SOURCE.md) supplied three controls under D8:

1. explicit `--project` selection and readback in `swarm-home` and the
   project-bound saved-permission helper, preserving saved permissions and
   verifiable active admission without relying on a service's different
   default project;
2. scoped RHEL `dotfiles-ai-update` support for the reviewed target set with
   preview, apply and rollback, keeping the plain update and rollback modes;
3. a preview-safe state-database guard on Omarchy: preview and preimage
   checks use an isolated explicit state path and create no database or other
   unlisted file outside the preview.

The slice's [contract and write set](LINUX-ROLLOUT-SOURCE.md) exclude
`executable_dbsctrctl`, the coordinator merge/accounting path and their shared
fixtures. Verified source delivery
and fresh pin precede L2–L8; this rollout retains only documentation,
activation evidence, runbook and test changes.

### D8 source review

The [coordinating primary](COMPLETION-DAG.md#coordinator-and-owner-map)
owns this separate, read-only L1 assessment (INT-079, INT-081). Use the
existing owners' evidence and return one bounded proposal or an explicit
hold for each gap. Keep the original rollout and #533 records intact.

| Finding | Review with the source owner | Stop condition |
| --- | --- | --- |
| Omarchy ARM reports `archarm` on `aarch64`. The relay compares the raw OS ID with `omarchy` and `rhel`. | OpenCode: establish how the local reader and search can verify the managed role consistently and reject unsupported or ambiguous hosts. Preserve project, consent and permission checks. | `relay_host_unavailable` remains a gap. No runtime alias or host change is approved. |
| A scoped RHEL update can stop after target and state changes but before recording `after` and `state_after`. | Distribution: identify a supported restoration procedure for both preimages. Require isolated partial-failure and intervening-edit proof before relying on rollback. | Without proof, retain the prior generation and all evidence and block live use. Never infer a missing postimage or overwrite a later edit. |
| #533 lacks a verified link for the correction after the frozen head. | Lifecycle: look for the original authorized follow-up and validate the full chain under the [delivery contract](../../specs/dbsctr_v3_lifecycle/features/draft-merge-completion.md#refresh-and-follow-up-segments). | If unavailable, keep delivery pending and L2 blocked. No reconstruction, replacement cycle or replay. |

**Text Equivalent.** The primary can assess all three gaps alongside A4.
Completing the assessment leaves any unresolved prerequisite in force.
Runtime and updater fixes require separate source scope and approval.
Keep Codex targets and projection scripts excluded, preserve human edits
and verify that the exclusion is safe before rehearsal.

## Source change after the canary

The following changes landed in order on protected `main`:

1. [Swarm home correction](../swarm-home-helper-retirement/SWARM-HOME-HELPER-RETIREMENT.md)
   (#505, `b2ce06d0f3ecda1255afde6824eef8d7f3393dcc`) removed the
   dependency on the recovery owner. Swarm can open a home, reuse its exact
   live coordinator or hold.
2. [Recovery helper retirement](../gpt6-herdr-recovery/recovery.md)
   (#507, `387cf171953dbbf3f5b5aa47da8dd3ae72167c32`) merged reviewed head
   `2c4e78f3fb19890bf1297383c18ab1c864913062` into `main` at the revision
   from #505. The merge tree matches the reviewed head. The source no longer
   manages `herdr-opencode-restore` or `herdr-server-owner`. Leave any installed
   copies untouched, including during rollback. Cleanup requires its own
   inventory and operator approval.
3. [Idle classification](../../specs/dotfiles_ai_distribution/features/remote-agent-idle.md)
   (#508, `9fe72df8`) changed the idle-hold plugin and presenter. Both
   are outside the scoped targets. Check that each rendered configuration
   still works with its existing plugin and presenter. Hold an incompatible
   host for its owner. Keep the idle, retirement and rollout changelog entries.
4. [Review proof](../../specs/opencode_control_plane/features/review-proof.md)
   (#509, D1) adds `review_proof.py` inside the coordinator directory.
   Include it in preview, preimage, mode and rollback checks, including an
   absent destination. With no qualified native decision owner, the resolver
   returns `unavailable` and the new launch route must hold with
   `review_unavailable`. A2 is deferred in this round; a message or form
   answer cannot supply that proof. Existing explicit launch procedures
   retain their limits and do not block `managed-run`.
5. [Ordinary merge accounting and single-check CI](README.md#linux-delivery-order)
   includes #511 (`9c0c08c4`, delivered ordinary launch) and #524
   (`1ffc0a81`, single Python 3.14 policy and single required `test (3.14)`
   app `15368`). `push: [main]` test workflow and the four legacy partition
   contexts were retired. `target-turn` supplies the ordinary merge commit
   `[base, head]`, provider base-race refusal, cross-clone freeze/turn
   exclusion and tested-tree/race-proof accounting without redundant
   post-merge full-suite rerun. Recheck these exact invariants on a new pin.

## Native worker admission

**INT-065 · Why is this generation blocked?** At #542,
`ManagedInitiativeRuntime.require_worker_selection` in
`dot_local/share/dotfiles-ai/dbsctrctl_core.py` refuses more than one selected worker.
`DraftWorkerRuntime` inherits that check. `tests/test_draft_batch_enroll.py`
requires refusal before reservation and preserves readback. A native shell
prompt, a successful exchange between existing sessions or a passing
controller fixture cannot meet D6.

The [moving-base owner](../dbsctr-moving-base/README.md#ownership-and-delivery-order)
owns #454 through `managed-run`. `ordinary-launch` is delivered and
`target-turn` merged in #542; `review-proof` is deferred with `review_unavailable`
and is not a prerequisite. `managed-run` depends only on `target-turn`.
Require evidence of sequential supervised execution and terminal-consented
multi-worker `BEGIN`, `discovery-approval` and `draft-worker-batch`, refusal
without mutation where unauthorized, disjoint claims, bounded concurrent
work, recovery without a second dispatch and missing-coordinator exit 3.
Preserve serial behavior until qualified. Never split a selection into
competing grants to avoid the guard.

Require `linux-rollout-source` delivery and a new pin before live
installation. The distribution owner may continue L1 scope work on Omarchy and
isolated preparation. Repeat 9A–9C on the new pin. Recheck IAP SSH access
before L5 and preserve prior inventory and custody. Installed overlap and recovery still require their own
observations after activation. The [later moving-base qualification](../dbsctr-moving-base/QUALIFICATION.md)
can use matching evidence; its installed result is not a source prerequisite.
The rollout retains draft acceptance and does not enable protected delivery.

## Canary outcome and recovery limits

On 2026-12-19 both roles were previewed and preimaged. The Omarchy preview
listed 1,696 paths and RHEL 1,603, including directory modes and scripts.
Only Omarchy received an apply. A clean checkout protected private source
edits but did not limit destination changes. After Graphify and Herdr ran,
`project-codex.sh` stopped in `codex-project:95`: the observed `config.toml`
digest differed and its managed fields did not match the accepted baseline.
The differing fields and origin of the edit remain unknown. Preserve the guard.

Recovery restored 20 files, removed eight new files and the generated Graphify
skill, then corrected 1,657 modes. All 1,287 file hashes and all 1,678 path
modes matched the manifest. Policy pointed to `91c17640`, distinct from the
old source checkout `fa3f0ca7`. Herdr reported integration v13 current;
prior integration bytes, native Graphify tool state and chezmoi state were
not proven restored. The home-directory scan did not cover external tool
storage. Keep the original preimages and recovery report private.

Later the managed unit exited with status 143. Its automatic start was
skipped because another compatible service was detected. A serving process
was observed under the Herdr unit. Neither process identity nor a web page
establishes the loaded configuration, session continuity or cause of exit.
No deployment or active acceptance credit follows from this transition.

After an operator-initiated restart, the Omarchy listener and service main
process matched. The coordinator and four selected peers retained their
identities. The served Plan default still differed from the reviewed route,
the Swarm agent and command were absent and the coordinator package was
incomplete. Recheck the serving process, service-local API, installed files,
effective permissions (including saved allows), model variants, commands and
session bindings together on each host. An existing session's explicit
model selection cannot establish the default. RHEL still needs its own proof.
Retain the Round 2 IAP SSH failure (exit 255) alongside the later successful
readback. Reconcile drift and independently verify the serving instance.

## Scoped retry implementation

The retry applies only the selected targets. Both Linux roles use the
same rehearsal source at `1b384d7c`. A clean detached worktree supplies
the source and each host's existing private `chezmoi.toml` remains the
configuration. `linux-rollout-source` supplies explicit project selection
for `swarm-home`, scoped RHEL `dotfiles-ai-update` operations and the
preview-safe state-database guard; the plain full update wrappers and
existing saved permissions are preserved. The rollout cycle itself makes no
runtime or updater change (D8).

| Target relative to `$HOME` | Kind / mode | Source and boundary |
| --- | --- | --- |
| `.agents/skills/dbsctr/references/delegation-handoff.md` | file `644` | Updated delegation reference from #490/#496. |
| `.agents/skills/handoff-relay` | directory `755` | Explicit directory target from #490; contains `SKILL.md` `644`. |
| `.config/dotfiles-ai/integration_coordinator` | directory `755` | All 38 managed Python files at D1, including `review_proof.py`, mode `644`. Re-enumerate on a new pin. Preserve unmanaged descendants. |
| `.config/dotfiles-ai/workflow-policy.json` | file `600` | Rendered policy generation, including Linux worker preferences from #470. |
| `.local/bin/dbsctrctl` | executable `755` | Lifecycle wrapper; verify together with its split core from #525. |
| `.local/share/dotfiles-ai/dbsctrctl_core.py` | file `644` | Verify the matching core, enclosing directories and installed import path. Hold a mixed generation. |
| `.local/bin/dotfiles-ai-update` | RHEL executable `755` | Verify the existing RHEL updater and its bootstrap provenance before preview. A needed updater replacement requires its own approved scope. Omarchy uses its managed chezmoi owner. |
| `.local/bin/workflow-policy` | executable `755` | Policy reader from #470. |
| `.local/bin/swarm-home` | executable `755` | One-home helper from #501 with the #505 missing-coordinator hold. |
| `.config/opencode/opencode.json` | file `600` | Rendered OpenCode configuration from #496/#501/#503. |
| `.config/opencode/agents/build-gpt.md` | file `644` | Build route and permissions from the merged slices. |
| `.config/opencode/agents/builder-openai.md` | file `644` | OpenAI builder permissions. |
| `.config/opencode/commands/handoff-relay.md` | file `644` | Handoff command from #490. |
| `.config/opencode/commands/swarm.md` | file `644` | Command from #501. Its older status wording predates #505. Verify the helper result against the behavior table below. |
| `.config/opencode/agents/build-claude.md` | file `644`, conditional | Included only when the host's rendered `managed` set contains it (Vertex configured). |
| `.config/opencode/agents/builder-vertex.md` | file `644`, conditional | Included only when the host's rendered `managed` set contains it (Vertex configured). |

The exact runbook procedure is in
[`docs/RHEL_INSTALL.md`](../../RHEL_INSTALL.md#scoped-linux-worker-rollout-retry)
and applies to both targets. It creates a clean pinned worktree, selects the
managed targets and optional Vertex files, checks target types, previews with
`chezmoi diff --exclude scripts --recursive` without `--parent-dirs`, captures
a private target preimage (including absent paths and modes), and applies with
an explicit `umask 022`. It then performs a second empty apply and validates
exact modes and content. Scripts, Codex projection, Graphify, unrelated
installers, ordinary full update scripts and other managed targets are out of
scope. Never use `--force`; a drift refusal or unexpected path stops the wave.

The legacy `.config/opencode/agents/discovery-coordinator.md` is not removed
automatically. After verifying no live session binds it, the runbook removes
that single file and records the outcome; its separate preimage restores it
on rollback. Config-dependent OpenCode surfaces still wait for the next
legitimate service start.

### Isolated rehearsal evidence

These results apply to #504 only. Repeat the rehearsal at D1 before review.

In disposable homes, baseline `98e526cc` was applied and updated to
`89842205` for the Omarchy role (linux arm64 workstation) and the RHEL role
(linux amd64 remote user), with and without Vertex configured. The selected
target set was 12 paths without Vertex and 14 with Vertex; preview and actual
apply matched exactly (28 and 30 changed entries including directories).
The second apply was empty, rollback matched baseline exactly, and an
unmanaged file inside `integration_coordinator` was preserved.

The rehearsal also established required safeguards:

- Apply with an explicit `umask 022`; an apply under `umask 077` changed
  modes (57/59 on second apply, 66/69 fresh), so the runbook sets the umask
  explicitly and verifies exact modes.
- Do not use `--parent-dirs`; it can prompt on or change pre-existing parent
  modes. The managed `handoff-relay` directory is listed explicitly instead.
- Precheck target types. Chezmoi replaced a directory at a managed file target
  during rehearsal; the runbook refuses a directory or special file where a
  file is expected before any write.
- Drift refusal is not atomic: a synthetic edit to `build-gpt.md` was
  preserved and returned nonzero, but 20 targets (21 with Vertex) had applied
  before the abort. Capture the complete private preimage first and restore it
  or reconcile with the owner; never replay prompt answers or force the apply.
- The rehearsal exercised absent new targets, modes, restrictive umask,
  second apply, partial failure and an intervening edit. It did not establish
  installed production behavior on either host.

## Remediation DAG and backlog

These are checkpoints within the existing slice, not new cycles or grants.
The three 9A investigations can inform each other without host writes.

| Wave | Depends on | Owner and exit evidence |
| --- | --- | --- |
| 9A scope (INT-060) | Canary findings | Distribution maps each worker dependency to a rendered destination, mode, source and managed owner on both roles. Account for parent directories, hooks and generated outputs. Prove a pinned preview and matching scoped apply are supported, including on RHEL. |
| 9A runtime (INT-061) | Service transition | OpenCode owner verifies the serving instance, effective routes, permissions and session continuity through supported read-only interfaces. Hold on ambiguous ownership. |
| 9A drift (INT-062) | Projection refusal | Codex owner compares managed fields privately. Exclude projection, Graphify, unrelated installers and update scripts only with proof of independence. If required, resolve through the respective owner before rehearsal. |
| 9B rehearsal (INT-063) | L1 decisions, verified `managed-run` and `linux-rollout-source`, fresh pin and renewed 9A | Distribution proves the proposed target list and rollback in isolation for both roles. Unsupported scoping returns to the updater owner. |
| 9C review (INT-064–065) | L2 plus verified `swarm-view` on the same merged generation | Repeat 9A–9B if the pin changed. Reconcile changed authority with the active cycle, obtain operator acceptance and independent exact-head review before live work. |
| 10–11 canary and second host | 9C and fresh paired previews, preimages and deployment approval | Verify Omarchy first. Any drift or failure stops the wave before RHEL. |
| 12–14 qualification and delivery | Both installations | Observe effective activation on both hosts, then production acceptance, independent review and verified merge under separate authorities. |

Repeat 9A–9C for D1. Verify RHEL owner support for the scoped operation,
runtime identity and Codex drift before treating 9A as complete. For 9B
use disposable homes, isolated tool and chezmoi state, inert transports and
synthetic edits. Capture existence (including absent paths), type, owner,
mode, bytes or link target and generated state without recursively archiving
unrelated trees. Compare actual writes with the preview. Exercise a second
apply, restrictive umask, partial failure and an intervening edit. Require
an empty second delta, exact managed restoration, and refusal to overwrite
the new edit. The previous partial-apply test did not prove that rollback
preserves later edits inside managed directories. Block live use of recursive
removal until the owner demonstrates safe restoration, including new and
unmanaged entries. Never replay positional prompt answers or force an apply.

For 9C retain the original `3569d158` approval history, `2ccfa8cc` Build
snapshot and all subsequent gate evidence. The #507 amendment reset the ten
required gates to pending. Preserve the earlier failures and reassess coverage
against the new generation, including Bun cases. Reconcile README, CHANGELOG
and BACKLOG reviews in Build. Recheck the live base, pins, enrollment, manifest
and changed evidence before requesting new authority. Import the complete
approved document set and verify a matching Gate Commit before advancing.
Never reuse the first deployment approval.

## Original Discovery observations

On `main` at `89842205`, after #504:

- **All eight source slices are merged.** `worker-policy` (#470), `worker-continuation`
  (#475), `session-relay` (#482), `handoff-relay` (#490), `worker-permission`
  (#496), `swarm-primary` (#501), `command-prefix-guard` (#503) and
  `protected-ci` (#504) are on `main`. The protected-ci post-delivery receipt
  observed its merge as `unchanged_head`; this promote commit marks it
  `delivered`.
- **Source coverage, not installed qualification.** The rollout consumes the merged
  coordinator, relay, policy, permission, agent, command and Herdr-home
  surfaces. The exact deployment dependencies remain to be verified.
- **Before the canary**, the Omarchy
  OpenCode service entered the current activation on 2026-12-15, and its managed
  configuration predates #501, #503 and #504. `swarm-home` is not installed and
  no Swarm home state exists there. The RHEL host was not inspected in
  Discovery; Build preflight must inventory its source, service activation,
  local edits, sessions, worktrees and Herdr state before any apply.
- **Configuration loads at service start.** Agent rules, permissions, model
  routes and command files take effect at the next OpenCode service start. The
  no-restart rule therefore creates a mixed installed/active state that the
  rollout must report, not hide.
- **Managed update owners exist.** RHEL uses `dotfiles-ai-update`; Omarchy uses
  its existing managed source and chezmoi update path. Neither is replaced.
- **Worktrunk computes the checkout path.** The Build checkout is created with
  `wt switch --create <branch> --base origin/main` and no `--path`. The managed
  path template owns the destination. The permission policy asks for `wt *` and
  denies `--path`, `--config`, `--no-hooks`, `--force` and `--clobber` overrides,
  so a denied path override is not a Worktrunk failure and must not be bypassed
  with an arbitrary destination.
- **Enrollment stays off.** `.github/dbsctr-integration.json` is disabled in the
  reviewed source. Installing the relay, permissions or protected-ci coordinator
  does not activate protected delivery.
- **Herdr homes.** The original contract assumed a recovery owner. The
  [current Swarm specification](../../specs/opencode_control_plane/features/swarm-primary.md)
  and the cases below supersede that assumption.

## Interfaces

- **Exact revision binding.** The rollout binds the full source commit, the
  rendered policy `source_commit` and `policy_digest`, installed file
  checksums and modes, helper and CLI identity, and the host role. A host whose
  source, policy or installed bytes differ from the pinned generation is not
  verified.
- **Managed update owner.** Each host previews the exact rendered delta, applies
  through its existing owner, and can roll back to the previous coherent
  generation. Verify source and destination drift separately before writing;
  do not assume an updater enforces both. Bind the reviewed preview to the
  full revision, explicit targets, rendered bytes, modes and preimages.
  RHEL preview can fetch the remote tip. Its apply-time snapshot alone
  cannot prove agreement with the earlier preview. Recompare before apply,
  including updater identity, and stop on any mismatch. The rollout never
  forces an apply.
- **Activation receipt.** A private receipt records the host role, revision,
  preimage digests, installed bytes and modes, active and inactive surfaces,
  verification commands and results, and operator feedback. It stays outside
  Git and carries no credential, session content or machine identifier.
- **OpenCode service state.** The rollout records the service activation time
  and the loaded configuration generation separately from installed bytes. A
  service that predates the configuration leaves the config-dependent surfaces
  inactive until the next legitimate start.
- **Herdr home.** `swarm-home open` binds one coordinator to the service,
  operator, role, pane and directory. Read the binding back before reporting
  `opened` or `reused`. A lost acknowledgement can recover the same named
  launch. An ambiguous binding or unavailable service holds the home. Native
  Herdr resume is independent of this command.
- **Delivery.** Draft delivery is the default acceptance route. Protected
  delivery remains disabled until a separate enrollment and approval; the
  rollout does not create a merge right or a second dispatcher.

## Behavior

| Given | When | Then |
| --- | --- | --- |
| Both hosts and the pinned revision | The wave starts | Capture both previews and preimages through the managed owners with isolated preview state. Apply and verify Omarchy first. Recheck RHEL IAP access, drift and pin before RHEL. A failed Omarchy verification stops the wave. |
| A host has local source changes, unrelated drift or a conflicting managed target | Preview or apply runs | Refuse and change nothing; name the drift and its owner. Never force an apply or replace a local edit. |
| The previous coherent generation and private preimages | Apply begins | Retain them until the new generation is verified; record their digests in the activation receipt. |
| Installed bytes, modes, rendered policy, helper and CLI identity | Apply finishes | Verify each against the pinned revision. A mismatch is a failed Deploy, not a partial success. |
| OpenCode configuration that loads at service start | The service predates the configuration | Record it installed but inactive. Do not restart the service or claim active behavior. |
| The next legitimate service start | The service loads the reviewed configuration | Verify the active agent rules, permissions, routes and commands; record Operate evidence for those surfaces. |
| A request to enable Auto or protected delivery | The rollout is active | Refuse it as outside scope; keep `.github/dbsctr-integration.json` disabled and report the missing enrollment. Draft delivery still works. |
| Operator-selected production work | Ordinary Plan and Build run with at least two workers | Admit disjoint claims only; give each worker an exclusive checkout and matching cycle; return one terminal result per dispatch; verify the delivery. |
| The initiating conversation closes | A later continue or wakeup runs | Recover the original workers and cycles without replay; surface unresolved decisions once; independently observe the recovery. |
| Relay and moving-base cases | Two separately started owners and a managed worker target one branch | Preserve one final candidate per target, fresh checks for the actual tested object, and only owner-scoped updates. No manual forwarding or CI retry. |
| No home or record and the reviewed `swarm` agent is served | The operator explicitly requests `/swarm` with explicit `--project` | Open one home and one coordinator, verify the binding including project ID and directory, and report `opened`. Installation alone never opens a home. |
| A recorded home with its exact live coordinator | The operator requests `/swarm` again | Verify the same binding and report `reused` without a new launch, prompt or focus change. |
| A verified home and pane with a recorded session that is no longer live | `swarm-home open` checks the pane | Return `status: held`, `reason: coordinator_missing`, exit 3. Preserve the record and pane. No input, replacement or recovery-owner call. Reuse only if that exact session becomes live and verifies again. |
| The service lacks the reviewed agent, or the binding is ambiguous | The rollout checks readiness | Report held or inactive and leave acceptance pending. Never borrow an identity from the other host. |
| A partial failure after one host is applied | Verification fails | Stop new launches, retain evidence and the prior generation, and recover through the managed update owner without replacing new edits. |
| Disable or rollback | The operator requests it | Stop new sends and authorized maintenance through their owners, preserve open effects and pending decisions, retain read-only recovery, and restore the prior coherent generation. |
| The system or the running OpenCode service | Any rollout step | Neither is restarted. A change that needs a restart is reported installed but inactive. |

## Parts

| Part | Change |
| --- | --- |
| `docs/initiatives/native-slice-builders/LINUX-WORKER-ROLLOUT.md` | This contract: decisions, activation boundary, acceptance, rollback and evidence. |
| `docs/initiatives/native-slice-builders/LINUX-ROLLOUT-SOURCE.md` | Merged prerequisite source awaiting delivery correspondence: explicit project selection, scoped RHEL updater, preview-safe state database and disjoint write set. |
| `docs/RHEL_INSTALL.md` | Scoped retry runbook under update and rollback: pinned clean worktree, exact targets, explicit project selection, isolated preview state, complete preimage, apply with explicit umask, verification, legacy retirement and rollback. |
| `docs/specs/dotfiles_ai_distribution/PROFILE.md` | Current-cycle overrides: critical risk, Omarchy-first L1–L4, RHEL-gated L5–L8 after IAP restoration, Deploy and Operate required, no restart, preservation and activation evidence. |
| `docs/specs/dotfiles_ai_distribution/PRODUCT.md` | The paired rollout outcome: one reviewed revision on both hosts, Omarchy first and RHEL gated on restored IAP auth, installed and active behavior verified separately, local work preserved, managed rollback. |
| `docs/initiatives/native-slice-builders/README.md` | Delivery table and text equivalent: prerequisite `linux-rollout-source` verification pending, rollout blocked, activation boundary stated. |
| `docs/initiatives/native-slice-builders/WORKER-EXECUTION.md` | Ownership table and acceptance reference for the prerequisite source slice and paired rollout. |
| `docs/initiatives/native-slice-builders/MANIFEST.json` | Rollout decisions, slice state and contract artifacts. |
| Host activation surfaces, not edited here | Managed update owners, chezmoi templates, OpenCode agents, permissions, commands and model routes, `swarm-home`, `workflow-policy`, the integration coordinator, relay modules and `dbsctrctl` (the three known fixes are in the separate `linux-rollout-source` slice). |
| Private evidence, not in Git | Source and configuration preimages, activation receipts, host observations, operator feedback, recovery and delivery evidence. |

## Validation

- **Authority.** `initiative-check` and `initiative-receipt` on the exact
  manifest; `linux-rollout-source` receipt and delivery precede L2–L8;
  repository publication and instruction checks; affected `pytest`
  selections for the activated surfaces; rendered chezmoi and native OpenCode
  checks where selected; host preflight, preview, apply and verification
  evidence. Planned gates are domain, behavior, spec, contract,
  test_driven_implementation, refactor, review_integrate, deploy, operate and
  maintain_retire. Release is not applicable because both targets consume the
  same reviewed default-branch revision directly through their managed update
  owners.
- **Pass when:**
  1. `linux-rollout-source` is verified and the source prerequisite
     is pinned with `managed-run` and `swarm-view`. Both hosts receive the same newly pinned
     revision; `main` was rechecked before Build, each apply and merge. L1–L4
     pass on Omarchy; L5–L8 require fresh RHEL IAP SSH access.
  2. Installed bytes, modes, rendered policy, helper and CLI identity match the
     pinned generation on each verified host; preimages and the previous
     coherent generation are retained.
  3. The rollout induced no system or OpenCode restart. Investigate any
     independent transition before proceeding. Config-dependent surfaces
     are reported installed but inactive until the next legitimate start, and
     active evidence is recorded then.
  4. Auto and protected delivery stay disabled; draft delivery works; no
     credential, enrollment or merge right was created.
  5. Operator-selected production work ran through ordinary Plan and Build
     with at least two workers, exclusive checkouts, matching cycles, one
     terminal result per dispatch and verified delivery, qualifying sequential
     supervised and terminal-consented multi-worker `BEGIN`,
     `discovery-approval` and `draft-worker-batch` modes.
  6. Recovery after conversation closure was independently observed without
     replay; [managed relay](SESSION-COORDINATION.md#direct-and-managed-messages)
     and moving-base cases passed. Verify `opened` with explicit `--project`
     and `reused` for the exact live coordinator on each verified host.
     Exercise `coordinator_missing` (exit 3) and subsequent exact-session
     reuse in isolation with `tests/test_swarm_home.py`. Preserve production
     sessions. A held live home leaves acceptance pending.
  7. A partial failure stops new launches, retains evidence and recovers the
     prior coherent generation without replacing new edits.
  8. An independent session reviewed the exact head and found no source
     blocker.
- **Local retry evidence.** `docs/RHEL_INSTALL.md` defines the exact scoped
  target set and runbook; the isolated Omarchy/RHEL rehearsals above cover
  preview parity, second apply, modes, absent targets, drift refusal, partial
  failure and preimage rollback. Live runtime identity, Codex drift, host
  previews and production acceptance remain pending.
- **Pins.** Recheck the remote `main` tip against the selected pin, the
  ancestry of `linux-rollout-source`, all eight source merges, #505, #507,
  #508, #509, #511 and #524 (`1ffc0a81`), the delivery of the required
  admission change before live use, and the disabled
  `.github/dbsctr-integration.json` before Build, each apply and merge.
  A moved base or changed enrollment returns here for reconciliation.
- **Not proven here.** Active OpenCode configuration before the next legitimate
  service start; RHEL L5–L8 installation while IAP auth is offline; protected
  delivery enrollment; Dagger producer execution; cross-host provider proof;
  any restart, upgrade or reboot that the rollout does not perform.

## Risks

| Risk | Handling |
| --- | --- |
| A mixed installed and active state is reported as active | Record service activation time and loaded generation separately; name each inactive surface; verify at the next legitimate start before claiming Operate. |
| An apply overwrites local edits or unrelated drift | Preview exact deltas including the isolated preview state path, refuse drift, retain preimages and the prior generation, never force an apply, and reconcile with the owner. |
| A preview or helper creates state outside the selection | Use `linux-rollout-source` explicit project selection and scoped updater support, capture preimages before writes, and refuse a preview that creates a state database or unlisted path. |
| A partial failure leaves one host moved | Stop new launches, retain evidence, recover the prior coherent generation through the managed owner, and do not start RHEL after an Omarchy failure or while RHEL IAP auth is offline. |
| The pinned revision is stale or a host drifts | Bind the full commit and policy digest; recheck `main` before Build and merge; refuse a host whose source or bytes differ. |
| A restrictive umask or parent-directory flag changes unrelated modes | Run the scoped apply with explicit `umask 022` and no `--parent-dirs`; include the managed `handoff-relay` directory explicitly; verify exact modes. |
| A drift prompt leaves earlier targets applied | Capture the complete private preimage before writing; stop on any refusal and restore the preimage or reconcile with the owner; never replay prompt answers or force the apply. |
| A managed file target is a directory or special file | Refuse before apply; preserve the existing path for its owner rather than letting chezmoi replace it. |
| The rollout enables Auto or protected delivery by accident | Keep enrollment disabled; refuse the request as out of scope; draft delivery remains the default; protected delivery needs separate approval. |
| A second Swarm coordinator or a borrowed identity | Open once, read back the binding and reuse only the exact live session. Hold on a gap; never start a replacement. |
| A Worktrunk path override is denied and read as a Worktrunk failure | Create the Build checkout without `--path`; let the managed path template compute it; keep `--config`, `--no-hooks`, `--force` and `--clobber` denied; ask for `wt *` as the policy requires. |
| A restart is used to make activation look complete | Neither the system nor the running OpenCode service is restarted; report installed but inactive and leave the active checkpoint open. |
| Acceptance overclaims recovery or delivery | Use real operator work, an independent assessor, one terminal result per dispatch, no replay, and verified delivery evidence. |
| Private evidence leaks host or session detail | Keep preimages, receipts and observations private; publish only roles, revisions, digests and bounded results. |

## Delegation handoff

One production primary owns the rollout and its host state. A second writer
would race the same preimages, managed targets and activation receipts. An
independent assessor reviews read-only. Lifecycle retains #542 and A4.
Distribution retains #533 and the existing rollout. Serialize shared
documentation and fixtures.

| Task | Can start | Why |
| --- | --- | --- |
| `linux-rollout-source` | #533 merged, proof pending | Resolve the retained observation with the source owner. No new dispatch. |
| `target-turn` | #542 merged at `36059ab4` | Lifecycle verifies delivery before A4. |
| `linux-worker-rollout` | Existing cycle retained; L1 Omarchy discovery only; L2–L8 blocked | L2 requires L1, A4 and verified #533 delivery. L3 adds A5. Renew 9A–9C, paired previews, preimages and approval on the final pin. Verify Omarchy before RHEL. |
| `managed-run` | After verified `target-turn` | Qualifies sequential supervised and terminal-consented multi-worker batch modes; A2 deferred; disjoint claims, recovery and exit 3. |
| Independent assessment | With Build | Reviews overlap, identity, terminal outcomes and recovery evidence without dispatch or edits. |
| A missing runtime or updater change | Before deployment | Returns to its source owner (`linux-rollout-source` or later slice); the rollout does not add it (D8). |
| Dagger `dagger-ci-parity` and `dagger-ci-status-consumption` | Independently | Owns producer execution; shares no rollout write set. Preserve V1 legacy record; #524 satisfies V1 for V5. |
| Remembered-allows permission cycle | Independently | Recorded follow-up; shares no path. |

## Ledger

All eight sources merged through #504 (`89842205`, `unchanged_head`).
The original import marked `protected-ci` delivered and the rollout ready.
The active cycle retains the #504 retry (`4ef7b1ed`) and reconciled Build
commit `2f50159d`. The adopted #507 Discovery revision `e2d105d6` has no
matching authority checkpoint. Keep that history and all original evidence.
Round 2 added the `linux-rollout-source` prerequisite under D8, recorded
`ordinary-launch` delivered (#511 at `9c0c08c4`), deferred A2
(`review_unavailable`) and accepted #524 (`1ffc0a81`) for V1. The source
and access updates above grant no replacement receipt, registration, L5–L8
work or deployment. The release group remains in planning.

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | required: the Interfaces and Parts tables | Which hosts, owners and surfaces change, and which stay outside? |
| Interaction | required: the flow below and the Behavior table | How does the paired wave move from preview to verified activation without a restart? |
| State | required: the Behavior rows for preview, apply, installed/inactive, active, failure and rollback | What are the legal transitions and evidence for each host? |
| Data/trust | required: the exact revision binding, activation receipt and Risks table | What is public, what stays private, and what is unknown? |
| Schema | required: the receipt fields and policy binding in Interfaces | What persistent evidence changes, and what does it bind? |
| Dependency/deployment | required: the Prerequisite source slice, Delegation handoff and Validation pins | What waits for the rollout, and where does activation remain? |
| Quantitative | not_applicable: no throughput or speedup claim | - |

```mermaid
flowchart TD
    accTitle: One paired Linux rollout without a service restart
    accDescr: Resolve source correspondence and verify managed-run before L2. Include swarm-view before L3. Preview both targets and capture preimages before either apply. Verify Omarchy first, then recheck RHEL access and drift. Verify installed and active behavior separately without restarting services. Exercise draft delivery with Auto and protected delivery disabled.
    S[L1 inventory and verified source correspondence] --> M[Verify managed-run before L2]
    M --> P[Include swarm-view by L3 and renew checks on final pin]
    P --> B[Rehearse rollback and review amendment]
    B --> V[Preview both hosts and capture preimages with isolated state DB]
    V --> O[Approved Omarchy apply L1-L4 through managed owner]
    O --> Q{Omarchy verification}
    Q -->|fail| X[Stop before RHEL; retain evidence and prior generation]
    Q -->|pass| G{RHEL access current and preview unchanged?}
    G -->|no| H[Hold L5-L8; preserve historical evidence]
    G -->|yes| R[Apply RHEL L5-L8 through managed owner]
    R --> T{RHEL installation verified?}
    T -->|no| F[Stop and recover through owners]
    T -->|yes| U[Verify both active generations after legitimate starts]
    U --> W[Operator work: two workers, one result per dispatch, verified delivery]
    W --> Y[Independent recovery, relay and moving-base observation]
    Y --> Z[Deploy and Operate evidence recorded; enrollment stays off]
```

**Text Equivalent.** Verify #533 and `managed-run` before L2. Include
`swarm-view` by L3; A2 is deferred. Recheck the pin before Build, each
apply and merge. Preview and preimage both hosts with isolated state.
Apply and verify Omarchy first. Recheck RHEL IAP SSH and drift before
L5–L8, then apply and verify the same revision on
RHEL. Verify installed bytes, rendered policy, helper and CLI identity on each
host. Record OpenCode agent, permission and command changes as installed
but inactive until the next legitimate service start, and verify them then;
never restart the system or the running OpenCode service. Keep Auto and
protected delivery disabled, use draft delivery and real operator work for
acceptance, independently observe recovery without replay, exercise the relay,
moving-base, project-selected Swarm-home and missing-coordinator exit 3 cases,
and retain preimages for managed rollback. Owner: dotfiles-ai Distribution
maintainer with the OpenCode and Lifecycle owners. Change trigger: a change
in the pinned revision, prerequisite source slice, managed update owner,
activation boundary, acceptance evidence or rollback contract.
