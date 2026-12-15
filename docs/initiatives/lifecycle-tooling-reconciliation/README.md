# Lifecycle tooling reconciliation

`dotfiles-ai` owns this Initiative and its [manifest](MANIFEST.json). The first
source slice repaired target reconciliation and DVC ownership together in
PR #403 (`8e53ab70`).
[declared evidence invocation](../../specs/dbsctr_v3_lifecycle/features/declared-evidence-invocation.md)
(INT-010) landed in PR #405 (`8b692cc4`).
[amendment evidence reuse](../../specs/dbsctr_v3_lifecycle/features/amendment-evidence-reuse.md)
(INT-006) landed in PR #408 (`a5a1e59f`).
[CLI diagnostics](../../specs/dbsctr_v3_lifecycle/features/lifecycle-cli-diagnostics.md)
(INT-004) landed in PR #409 (`fbf47e04`).
[draft merge guidance](../../specs/dbsctr_v3_lifecycle/features/draft-merge-guidance.md)
(INT-005) landed in PR #413 (`8de4b776`).
[evidence authority labels](../../specs/dbsctr_v3_lifecycle/features/evidence-authority-labels.md)
(INT-003) landed in PR #414 (`903167eb`).
[evidence platform diagnostic](../../specs/dbsctr_v3_lifecycle/features/evidence-platform-diagnostic.md)
(INT-011) landed in PR #415 (`062c9688`).
[recorded evidence invocation](../../specs/dbsctr_v3_lifecycle/features/recorded-evidence-invocation.md)
(INT-009) landed in PR #416 (`b46e2381`).
[evidence host ownership](../../specs/dbsctr_v3_lifecycle/features/evidence-host-owner.md)
(INT-002) landed in PR #418 (`43bd9b7a`).
[evidence host observation](../../specs/dbsctr_v3_lifecycle/features/evidence-host-observation.md)
(INT-001) landed in PR #426 (`390d2079`), completing all 11 controller
findings in ten source slices. The helper-only workstation rollout from
`6f8de852` passed nine installed-helper tests including the disposable
service restart. The installed RHEL helper also passed Deploy and Operate,
including a fresh completion check. The
[deployment handoff](#deployment-handoff-int-020) records the post-boot
controller evidence, installed DVC acceptance and partial Herdr restore
verification. The OpenCode findings are recorded below.
Use synthetic repositories and fixtures throughout. Runtime
records, client identities, consumer coordinates and operational logs
stay in private custody.

## RCA

Controller findings were checked against `dotfiles-ai` source at `e06bfde0`.
Local Git inspection of the reported large merge established that its entire
tree equaled the incoming parent
and that the completed source did not change DVC metadata relative to that
parent. Other runtime observations below are reported symptoms unless the
source establishes the mechanism. No production failure was replayed.

| ID | Finding and disposition |
|---|---|
| INT-001 | Unix sockets are intentionally denied by the evidence sandbox. Qualify a fresh, approved read-only observation bound to the actual target and gate. Reuse existing runtime bindings where they fit; a completion-time identity probe alone is not initial gate acceptance. Stale, wrong-target and unavailable observations do not pass. |
| INT-002 | The host launcher verifies ownership before entering the user namespace. Document its unmapped UID behavior; an inside-sandbox inequality check does not prove host-root ownership. |
| INT-003 | The nominal entropy check is a long-token regex that also rejects ordinary long authority labels. Use an explicit authority-label rule while preserving secret-pattern rejection; give a bounded rejecting rule without echoing the value. |
| INT-004 | Give `--timeout` a compact `1–600` range diagnostic and name the missing or malformed Begin pins. Initiative preflight already emits JSON; preserve it while making `begin --json` consistent on supported routes. |
| INT-005 | Draft delivery can complete at publication; enrolled `verified_merge` cycles instead await merge. Final Push should print the appropriate observation command with cycle and PR, and indicate where the operator supplies the actual merged head and merge object. Improve the no-active-cycle diagnostic. |
| INT-006 | Legacy amendments reset every required gate and unbound evidence has exact-HEAD limits. Policy-aware amendments already support selective reuse. A docs-only diff may still change acceptance. Test a truly editorial amendment and a semantic amendment separately. Retain only valid evidence over unchanged declared inputs and prerequisite closure, including runtime freshness where required. Give the supported `update-plan --plan <plan>` recovery for a changed committed profile. |
| INT-007 | Clean-worktree checks obscure interrupted reconciliation; Gate Commit and Final Push both demand full staged-path evidence. Bind the exact merge, prove upstream-only changes by Git, and require fresh review of the actual result. |
| INT-008 | Final Push uses the cycle-baseline diff for DVC, misattributing inherited pointers. Legacy evidence is free text; the declared route can verify files on a named remote without uploading, but completion still demands a push marker. Use merge attribution and verified file presence. Directory closure stays explicitly unverified. |
| INT-009 | Recording-time argv sanitization drops ordinary positional arguments. Preserve approved structural flags and repository-relative test selectors in new evidence; keep private paths, arbitrary shell bodies and secret arguments out of display and custody. Historical redaction is irreversible. |
| INT-010 | Approved plans already declare exact command and inputs; `evidence-plan` omits the invocation. Surface the approved invocation with appropriate privacy filtering. Test a disposable nested Python project whose environment and `--confcutdir` match its CI authority through the actual evidence entry point. |
| INT-011 | Evidence checkout isolation is Linux-only. Report unsupported platform early, without changing macOS `initiative-check`. |
| INT-012 | The original bootstrap refused a clean tracked pointer whose parent DVC ignored. The two helpers from #437 passed installed RHEL acceptance for this case; a real pointer deletion still refused before configuration or cache creation. |
| INT-013 | A held TUI rebuild can show its desired layout while recovery remains pending. Exit 75 did not identify the failed check. PR #411 retired that controller and fixture. Exact client restoration and zero duplicates now belong to the stock Herdr cutover; matching pane counts alone cannot establish either. |
| INT-014 | The managed `opencode --session ID` wrapper selects the authenticated shared-client helper; explicit `--server` bypasses it. Document the wrapper as the operator entry point. |
| INT-015 | The matched compound builder request included an approval-sensitive worktree creation and was denied before execution. The rejecting actor and exact subcommand are unknown. The owner closed the report and retained the existing permissions. |
| INT-016 | The historical shell printed the `${USER:-…}` fallback, establishing that `USER` was missing or empty. Current RHEL processes have the NSS account; both services started after the incident. The owner recorded the first historical omission as unknown and closed the investigation. |
| INT-017 | Company IaC already moved its bootstrap off the affected credential CLI. Vendor lookup behavior was not independently verified; no credential, workspace or vendor change is selected here. |
| INT-018 | Split `pane run` arguments were reported as a candidate usage error. The selected stock binary accepts and executes them under its documented variadic interface. Preserve that interface; shell-only input was proposed separately upstream. |
| INT-019 | `pane run` can type into a waiting agent. Route the shell-only option with INT-018; unknown or non-shell foreground must receive zero input. |

## Ownership and handoff

| Slice | Owner, writable scope and prerequisite |
|---|---|
| Reconciliation ownership | Lifecycle maintainer; A7 and A8 shipped together in #403 because Final Push and the evidence path share ownership proof. Directory object closure remains unverified. |
| Evidence usability | Lifecycle maintainer; the installed RHEL helper passed both approved gates and both fresh completion observations. A changed activation requires new evidence. |
| Worktree bootstrap | Distribution maintainer; the [cold-pointer contract](../../specs/dotfiles_ai_distribution/features/cold-checkout-pointer-discovery.md) and its [installed acceptance](#cold-dvc-bootstrap-qualification-int-012) are verified for the independently proven case. |
| Managed TUI recovery and client guidance | Distribution maintainer; #411 retired the old controller and its rebuild fixture on `main`. The [RHEL cutover contract](../../specs/dotfiles_ai_distribution/features/rhel-target.md#workspace-cutover-and-live-acceptance-int-100) owns retained journal state and verification. Its restore section already names the managed `opencode --session <id>` entry point; explicit `--server` uses the native route rather than this wrapper selection. The 255 distribution and shared-service tests passed; they do not establish a live cutover. |
| Agent environment and permissions | OpenCode control-plane/shared-service owners. #420 qualified exact helper base lookup with three native tests. The matched denial was a compound primary `build` request containing `wt switch --create`, Git fetch and cache setup; the native decision was `PermissionRejected` before shell execution. It was not a standalone base query or a Discovery writer call. The managed worktree rule asks for approval; the retained error does not identify who rejected the request or which subcommand prompted. See the [launch-boundary evidence](#opencode-shell-environment-baseline-int-016). |
| Herdr pane behavior | Herdr maintainer. Both behaviors reproduced on the Arch package and the checksum-verified upstream Linux x86_64 0.9.5 asset selected for RHEL. Upstream [#3260](https://github.com/herdrdev/herdr/issues/3260) confirms raw terminal input is intentional. The opt-in shell-only proposal is posted in [Herdr Ideas #6343](https://github.com/herdrdev/herdr/discussions/6343). |

### Cold DVC bootstrap qualification (INT-012)

Using the checked-in lock, a disposable managed test home qualified DVC
3.67.1, dvc-data 3.18.3 and dvc-gs 3.1.0 without network access. All 37
worktree setup tests passed, including native code-only bootstrap and
independent targeted reflink checkout. A separate clean linked checkout
with an absent nested directory output produced `not_in_cache` and
`uncommitted.deleted`; bootstrap succeeded without hydration. Staging a
new pointer relative to the linked checkout's `HEAD` added
`committed.added` and reproduced the refusal before configuration writes.
Native DVC computes `committed` by comparing `HEAD` with its current
metadata index. A new pointer present only in the working tree also
produced `committed.added` and was refused, even though the Git index
matched `HEAD`. Absence of a data file does not establish clean metadata,
and a clean staged diff alone does not establish a clean checkout.

A clean linked checkout was also tested at an older revision with a
different committed `dvc.lock` from the primary. Its one absent pipeline
output produced `not_in_cache` (1) and `uncommitted.deleted` (1).
Bootstrap and the subsequent `--check` passed, left the Git checkout
clean and did not hydrate the output. The revision difference alone did
not reproduce the report.

The original native status had one `committed.deleted` directory, two
`uncommitted.deleted` outputs and two `not_in_cache` outputs. The linked
checkout later had no staged, unstaged or untracked DVC metadata changes;
all three outputs were still absent. Its revision had advanced. The three
committed pointers had not changed between those revisions; this does
not recover the incident-time working tree or index. For the directory
in `committed.deleted`, the SCM backend regarded a pointer ancestor as
ignored when queried with a trailing slash, even though the pointer
itself was visible. Neither of the other pointers had that property.

A [three-output synthetic fixture](../../specs/dotfiles_ai_distribution/features/cold-checkout-pointer-discovery.md#synthetic-reproducer)
reproduced the same status on RHEL, with a freshly created, independently
verified clean checkout. Its control bootstrapped; the content-ignore
variant refused before writing local configuration. After [#437](https://github.com/Saltiola7/dotfiles-ai/pull/437)
merged, the owner deployed `managed-dvc` and `worktree-dvc-setup` together.
On RHEL, both the ordinary cold checkout and the ignored-parent checkout
bootstrapped, passed `--check`, selected only `reflink` and hydrated zero
outputs. A real pointer deletion in a third disposable checkout refused
before creating configuration or cache. The two-file managed diff was
empty afterward, and both rollback copies were verified. The incident
consumer checkout was not needed for these acceptance tests.

PR #425 added the optional managed DVC runtime to the Omarchy guest
distribution. It did not change `worktree-dvc-setup` or resolve the
reported bootstrap refusal.

### OpenCode shell environment baseline (INT-016)

A disposable local systemd user service and its non-login Bash child
both saw `$USER` matching the NSS account, even with `USER` and `LOGNAME`
removed from the invoking client environment. In the selected historical
native shell call, `USER` expanded to its fallback. The two selected
histories shared the same call IDs and results; they count as one
observation. On the selected RHEL host both exact pane Bash processes,
both foreground OpenCode clients, Herdr and the shared service currently
have `USER` set to the NSS account. The TUI client and the shared
service are separate launch paths. Both current service processes
started after the historical observation.

The same OpenCode release (2.3.2) and the rendered role configuration were
tested in two disposable homes with a loopback synthetic provider. When
the launcher supplied the NSS account, the OpenCode process, shell and
tool child all received it. When the launcher omitted `USER` and `LOGNAME`,
all three lacked `USER`. This reproduces inheritance; it does not identify
which historical launcher omitted the value. Both fixtures rejected the
worktree creation request without executing its stub. There is no evidence
here of a missing permission for a standalone read, or a reason to change
the live unit or grant the compound request.

The owner selected **record these findings** for both reports. The
matched denial and the historical fallback each count once. No further
lookup, permission grant or service change was selected.

### Deployment handoff (INT-020)

INT-020 is the delivery criterion for the original 19 findings, not a
twentieth incident. The three source owners remain in `dotfiles-ai`;
the workspace owner operates the live target. The owner selected their
RHEL workspace, `opencode-shared.service` and the `operate` gate for
the first live check. The reported DVC and OpenCode failures are on
that workspace too. Use the owner's existing IAP route or execute there
as the owning user. Keep the access profile, affected checkout/run and
online cycle reference private. This workstation has no such unit loaded.

**Controller.** The pre-shutdown cycle completed, and the [#435](https://github.com/Saltiola7/dotfiles-ai/pull/435)
landing receipt matched its original record with no outstanding conditions.
After the VM returned, the ordinary Deploy and Operate gates bound the
installed controller to the same target and its new activation. The
validator was denied Unix sockets. All ten required gates passed with no
exceptions; both fresh completion probes matched. The owner retained that
evidence when [#438](https://github.com/Saltiola7/dotfiles-ai/pull/438)
changed the controller checksum on `main`.

At the next read-only check, the installed `dbsctrctl`, `workflow-policy`
and `discovery_approval.py` already matched the managed source at
`0fa71bd3`. The scoped Chezmoi diff was empty and the approved service
activation still matched. No rollout was needed. Publishing the post-boot
qualification requires fresh gate evidence for these bytes; the original
probes and the completed pre-shutdown record are retained separately.

[#445](https://github.com/Saltiola7/dotfiles-ai/pull/445) (`6df22308`)
later landed `final-push --recover-published-runtime HEAD` for expired
runtime evidence on an unchanged activation. When RHEL was next checked
after a host restart and controller update, the prior finalizing cycle
correctly refused recovery, and the owner approved a preimage-backed
scoped Chezmoi update (`dbsctrctl` and `integration_coordinator`, zero
service restart) followed by a fresh online cycle. [#479](https://github.com/Saltiola7/dotfiles-ai/pull/479)
(`1ee3291b`, superseding `#443`) passed all ten required gates on current
`main` with no exceptions, two fresh completion observations matching the
unchanged activation, and all earlier records preserved.

**Herdr.** After the owner's stop/start, all 6 workspaces, 53 tabs and
80 panes matched the baseline. Each of the 77 exact native clients was
running once in its original foreground pane. All 27 saved split ratios
matched at the same positions; only 4 of the 53 complete saved layout
trees had identical digests. The older observation was held, so it
cannot identify a specific later-added pane, previously closed pane or
deliberate resize. The first full snapshot was observed about 16 minutes
38 seconds after service activation; the exact time to ready is unknown.
The owner recorded these gaps and retained the old binary, units and
saved state. Further interruption requires a maintenance window, and
retirement needs separate approval after restore verification.

| Item and authority | What can proceed | What counts as done |
|---|---|---|
| INT-001 — [lifecycle profile](../../specs/dbsctr_v3_lifecycle/PROFILE.md) and [host observation contract](../../specs/dbsctr_v3_lifecycle/features/evidence-host-observation.md) | On the selected host, verify the installed helper against the reviewed source. If it differs, preview the target's own managed update and retain its preimage before an approved apply. Bind the exact unit, validator authority and argv, inputs and freshness limit in the target's approved online gate. | The ordinary `record-evidence` path observes the same loaded, active invocation before and after the sandboxed validator, and completion freshly rechecks the binding. Use the target user's manager; the validator gets no socket. An inactive service, changed invocation, unavailable observation or expired evidence cannot pass. No live restart is needed to prove the negative case. Service readiness has its [own authority](../../specs/dotfiles_ai_distribution/features/remote-opencode-service.md). |
| INT-012 — [distribution storage contract](../../specs/dotfiles_ai_distribution/features/workflow-storage-policy.md) | Inspect the affected run with its owner. Record native version, status categories/counts, staged **and** working/untracked metadata differences from `HEAD`, and whether outputs exist. Prefer existing evidence; a fresh bootstrap changes local configuration. | If a clean absent-output case fails, reproduce it synthetically and qualify the smallest fix with the pinned runtime, bootstrap and `--check`; verify the installed helper preserves data on the selected target. If a preservation guard correctly refused, document which guard and why. Missing evidence leaves the incident open. |
| INT-013/014 — [RHEL rollout owner](../rhel-remote-workspace/RHEL-TARGET.md) | Reuse an owner-verified cutover receipt if it covers the intended workspace and installed revision. Otherwise the owner previews the [existing install and cutover](../../RHEL_INSTALL.md), confirms clients are paused and the retained binary, unit and saved layout are available for rollback, and approves the maintenance window. The managed resume entry point is already documented. | Verify graceful restore and the owner-approved VM restart: exact sessions restored once, later-added pane present, closed pane absent, resize preserved, no duplicates, time to ready. Publish only counts and outcomes. If the baseline is missing or restore fails, keep the held state and use the documented rollback with the owner. `--retire` is a separate destructive decision after verification. |
| INT-015/016 — [OpenCode profile](../../specs/opencode_control_plane/PROFILE.md) and [native helper permissions](../../specs/opencode_control_plane/features/native-helper-delegation.md) | Owner disposition recorded. The matched native denial, current RHEL process checks and disposable inheritance tests are summarized above. | Diagnostic handoff complete. The rejecting actor, prompting subcommand and first historical `USER` omission remain unknown. There is no deployment for these findings. |
| INT-017/018/019 — consumer and upstream | The credential-CLI change is outside this Initiative; its existing consumer mitigation stands. Split-argument behavior was characterized on stock Herdr. The shell-only request is filed. | The owner chose to roll out stock Herdr and track the flag independently. A future flag rollout needs an implementing upstream release, a reviewed distribution pin and installed-binary tests proving zero input on unknown and non-shell foregrounds. |

**Gates and order.** For the RHEL owner use the existing
[Deploy/Operate plan](../rhel-remote-workspace/RHEL-TARGET.plan.json)
and [distribution profile](../../specs/dotfiles_ai_distribution/PROFILE.md).
It requires the six kernel gates, Review/Integrate, Deploy, Operate and
Maintain/Retire; Release is not applicable because no package or image
is published. The controller's critical-risk source-only plan cannot
stand in for consumer evidence. A new permission or data-preservation
fix requires its own affected profile, plan, exact preflight and approval.

**Text equivalent:** One Discovery writer owns this manifest and handoff.
The distribution and OpenCode owners can inspect the reported failures
independently. Only the workspace owner applies or rolls back the live
install; serialize the cutover and any service restart before taking the
final A1 observation on that host. The lifecycle owner verifies the
private gate receipt. Do not start a second cutover cycle or repeat a
verified restart to manufacture evidence.

**Dedicated consumer qualification.** The owner selected a separate
online `dotfiles-ai` cycle on the RHEL host. Its completed record applies
to the activation it observed. A later restart requires a fresh capture
for the new activation under the approved Deploy and Operate declarations.
This cycle does not change the live service or grant access to its
manager socket. Risk remains critical (Python and Security).

Use the [consumer applicability plan](CONSUMER-OPERATE.plan.json) for
the source contract. Before preflight on the target, Build makes a
private mode-0600 copy in the task checkout's ignored `.dbsctr/plans/`.
Add the resolved installed helper and the system Python socket module
and native extension to the declared toolchain files. Use system Python
for the controller and validators. Only this materialized plan's digest
may be approved; private paths, host receipts and session details never
go into Git. Deploy verifies the installed bytes against the candidate
and its checksum pin. Operate requires actual `EPERM` on Unix socket
creation while the controller observes the approved service. Each
capture has a five-second probe timeout and a five-minute freshness
limit. Recheck at completion or recapture if expired.

### Herdr pane characterization (INT-018/019)

Tested the local `herdr` 0.9.5-1 package with a temporary home, separate
XDG directories, a dedicated `HERDR_SOCKET_PATH`, and restore disabled.
The server created one synthetic workspace; no existing pane or service
was contacted. A `pane run` invocation with separate `printf`, `%s` and
marker arguments returned exit 0 rather than a usage error. Then
`pane run` started `cat > receiver.out` in the synthetic pane.
`pane process-info` showed `cat`; another `pane run` returned exit 0
and the literal marker reached `receiver.out`. The isolated server was
stopped and the temporary files removed.

The split-argument behavior matches the current CLI's variadic help.
Requesting a usage error would change that interface. The non-shell
result demonstrates input delivery to a known non-shell foreground.
The proposed shell-only mode should send zero input for both a known
non-shell and an unverified foreground; this run did not characterize
the unverified case. The checksum-verified upstream asset reproduced both
behaviors, including actual shell execution of the split arguments. This
qualifies the artifact on the test host, not a live RHEL cutover.

**Upstream proposal: [Add an opt-in `--require-shell` flag to `pane run`](https://github.com/herdrdev/herdr/discussions/6343)**

On Linux x86_64 with upstream Herdr 0.9.5, I tested a disposable pane on
an isolated server. With `cat` in the foreground, a second `pane run`
returned success and delivered the marker to `cat`. As discussed in
[#3260](https://github.com/herdrdev/herdr/issues/3260), this is the
current raw-input contract.

Could `pane run` offer an opt-in `--require-shell` mode? It should check
the foreground at the point of input and write zero bytes if the
foreground is non-shell or cannot be established. Callers should get
a distinct refusal; success would still mean delivery rather than
proof that the shell executed the command. Keep the current variadic
arguments and raw-input behavior for unflagged callers.

**Text equivalent:** The lifecycle writer delivers one shared reconciliation and
DVC ownership fix before changing other paths in the same helper. Distribution
and OpenCode owners can diagnose their disjoint components independently.
Live recovery, installation and external reporting require their own approval.
Canonical source: this README and the manifest. Owner: lifecycle maintainer.
Update both when scope, ownership or dependencies change.

First slice authority: [reconciliation ownership contract](../../specs/dbsctr_v3_lifecycle/features/reconciliation-ownership.md),
existing [Engineering Profile](../../specs/dbsctr_v3_lifecycle/PROFILE.md) and
[Core source applicability plan](../dbsctr-workflow-convergence/CORE-SOURCE.plan.json).
Review the context README and CHANGELOG during the cycle. Validate publication
and instruction contracts on the exact Discovery import before launch. Native CI
qualifies the eventual source. Local Discovery artifacts do not require a separate
publication. Launch feasibility is established by native `begin --preflight`,
then registration needs explicit approval of the returned digest.

## Visual Evidence

Boundary and dependency: required; the ownership table and text equivalent
identify shared source and independently owned work. Interaction, state and
data/trust: required at the linked feature contract, where admission and evidence
are defined. Schema: no new Initiative schema. Quantitative: no performance or
savings claim.
