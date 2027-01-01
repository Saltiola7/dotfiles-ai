# dotfiles-ai Distribution Changelog

## TICKET-GITHUB-ISSUES-001-BOOT1 — Pin the service upgrade fixture

The desktop and remote boot tests exercise OpenCode 2.6.5 to 2.6.6 so
a new minor release cannot change the compatibility test. Inside the
disposable home, the launcher adds the target to a bare upgrade and
delegates to the original launcher. The fixture restores it on success
or failure. The managed upgrade command and production safeguards stay
unchanged. Verify argument handling and restoration with pytest, then
check both hosted service profiles for retained terminal activity.

## OCIDLE-RETIRE-001 — Retire host idle-hold units and client watchdog from personal distribution

Retire host-specific VM idle-hold timers, the idle-hold OpenCode plugin, and
`opencode-client-watchdog.service` from `dotfiles-ai` so guest idle-shutdown
observation and client verification live exclusively in host/workspace
repositories while `dotfiles-ai` retains `opencode-shared.service`, its managed
launcher, `opencode-upgrade`, and internal read-only runtime helpers.

- Remove `private_dot_config/systemd/user/opencode-idle-hold.{service,timer}`,
  `private_dot_config/systemd/user/opencode-client-watchdog.service`,
  `dot_local/share/dotfiles-ai/opencode-idle-hold-tick.py`,
  `private_dot_config/dotfiles-ai/opencode-idle-hold/*`, and
  `tests/test_remote_idle_hold_plugin.py`.
- Update `run_after_install-04-remote-opencode-service.sh.tmpl` to disable/stop
  retired legacy units without restarting a healthy `opencode-shared.service`,
  update `private_dot_config/opencode/modify_private_opencode.json.tmpl` to
  strip legacy `~/.config/dotfiles-ai/opencode-idle-hold` entries while
  preserving external plugins, remove `.attach` receipt writes from
  `opencode-shared-client.py`, and clear `REMOTE_UNITS` in `opencode-upgrade.py`.
- Validation: red-first unit check (`ev-66dcd927...`), affected pytest suites
  (`test_remote_opencode_service.py`, `test_rhel_target.py`,
  `test_opencode_distribution.py`, `test_opencode_upgrade.py`,
  `test_remote_agent_hold.py`, `test_remote_agent_watchdog.py`,
  `test_ci_shard.py`, and publication hygiene), `ty check`, and `py_compile`.
  Intended Final Push target: `draft_pr` to `main`.

## LINUX-ROLLOUT-SOURCE-001 — Explicit project binding and scoped RHEL updates

Bind `swarm-home`, `/swarm`, and saved-permission relay routes (`GET /api/permission/saved?projectID=<project>` and `DELETE /api/permission/saved/{id}`) to an explicit validated `--project` selection with read-back verification of service identity, operator role, session project, and coordinator directory; preserve legacy records and other-project entries while failing closed without writes or replay on missing, malformed, or mismatched bindings.

Extend `dotfiles-ai-update` with `--scoped {preview,apply,rollback} --pin <40hex> --target <home-rel>... [--preimage <dir>]` verifying clean configured upstream `origin` `main`, isolated scratch `--persistent-state`/`--cache` previews that never create or mutate configured state databases, strict preimage and manifest validation before writes or rollback, empty second apply, and rollback refusal preserving intervening edits while leaving plain update and full rollback behavior unchanged.

Validate with affected pytest suites (`test_swarm_home.py`, `test_session_relay.py`, `test_rhel_target.py`, `test_launch_decision.py`, `test_portable_distribution.py`, `test_opencode_control_plane.py`, `test_dbsctr_lifecycle.py`, `test_handoff_relay.py`, `test_relay_view.py`, and cross-repo caller sweep), `py_compile`, `ty check`, `bash -n tests/rhel_target_smoke.sh`, and independent critical review; no gate exceptions and no live host deployment. Intended Final Push target is a `draft_pr` to `main`.

## PY314-ONLY-CI-001 — Single Python 3.14 policy and 15-worker LPT CI

Converge root `pyproject.toml` (`>=3.14,<3.15`), `uv.lock`, hosted workflows
(`.github/workflows/test.yml`, `.github/workflows/rhel-remote-user.yml`),
sharding/benchmark fixtures (`tests/ci_shard.py`,
`tests/benchmarks/fixtures/cli_workloads.json`), normative Engineering Profiles,
and RHEL 10 managed root CLI helpers (`install/rhel.py`,
`run_after_install-02-remote-tools.sh.tmpl`, root `dot_local/bin/executable_*`)
onto single supported CPython `3.14`, while keeping isolated optional tool locks
(`prefect-mcp`, `hermes`, `dagger_runtime`, retired `DKS`) with their existing
owners.

Run `test-early` (`shard 0`) in parallel with 15 method- and module-level
LPT-allocated pytest workers (`shards 1..15`, `HOSTED_PARTITIONS = 16`) within
the 20-runner public-repository concurrency ceiling, upgrade artifact actions to
Node 24 (`upload-artifact` v7.0.2, `download-artifact` v8.0.2), remove duplicate
`push: main` `test.yml` reruns and disabled `dbsctr-integration.yml`
`workflow_run` triggers, and retire the four compatibility `protected-partition`
jobs for operator-approved branch-protection cutover to `test (3.14)`.

Validate root `uv lock --check`, `ty check --python-version 3.14`, affected
pytest suites (`test_ci_shard.py`, `test_dbsctr_lifecycle.py`,
`test_dependency_lanes.py`, `test_integration_workflow.py`,
`test_python_performance.py`, `test_rhel_target.py`,
`test_remote_personalisation.py`, `test_remote_user_environment.py`,
`test_opencode_control_plane.py`, `test_portable_distribution.py`,
`test_dependency_maintenance.py`), and hosted PR execution on `main`. Roll back
by restoring the five branch-protection contexts together with the prior
workflow and allocation revisions.

## GH-CI-FAST-001 — Rebalance required GitHub validation

Run publication checks once per runtime, then distribute remaining pytest
identities across twelve hosted workers. Reconcile all execution evidence before
passing the five existing protected contexts. Retire the hosted shadow workflow,
move Semgrep to main pushes plus scheduled and manual runs, and remove disabled
integration polling. GitHub Default Setup retains CodeQL coverage of `main`.

Verify exact coverage, preserved failure behavior and workflow triggers with
the pytest contract suite and scoped typing; measure latency on hosted CI for
the draft PR to `main`. Restore the prior workflow and allocation together to
roll back. No host activation or GitHub settings change is required.

## LINUX-HISTORY-REFRESH-001 — Schedule History refresh on Linux

Add a default-off systemd user timer for the existing single-flight History
refresh. The Linux unit stays low priority and limits the entire run and
termination to the configured budget. Missing source authority fails closed;
failed preparation preserves the last valid projection.

Validate calendar rendering, disposable refresh and process fixtures, source
selection, and enablement and disablement against a fake user manager. For
rollback, disable only the managed timer, let any active run finish, and
restore the previous deployment without deleting index or review data.
Delivery is a draft PR to `main`; host enablement and live qualification
remain separate.

## OPENCODE-UPGRADE-001-CI1 — Repair reduced chezmoi fixtures

Include the desktop service selector in the privacy and tracker fixtures
that render `.chezmoiignore`. The repair leaves the runtime unchanged.
Validation: 136 affected tests passed and both fixture files passed `ty`.
Intended delivery: update draft PR #512 for fresh hosted checks.

## OPENCODE-UPGRADE-001 — Managed OpenCode upgrades with open terminals

`opencode-upgrade` checks user-systemd ownership, the stable loopback endpoint,
the attached terminals and service-wide activity before installing or
activating a native update. A healthy current version keeps its running
process. Managed Omarchy and Arch Linux ARM desktops use the native configured
or default port; RHEL retains its per-user port, timer and watchdog.

Validation: 642 affected tests passed; 9 platform-specific cases skipped.
Affected Python passed `ty`. Disposable ARM64 desktop and x86-64 RHEL systemd
fixtures retained both original conversation views through a restart and a
native 2.6.5-to-2.6.6 upgrade. Intended delivery is a draft PR to `main` with
verified merge; fleet activation and legacy migration have separate gates.

## OCIDLE-PROMPT-001 — Prompt-blocked OpenCode session idle classification

Sessions waiting solely on unanswered `permission` or `form` (`question`)
prompts stay listed in `/api/session/active` as `running`, previously renewing
enrolled `agent` keep-awake holds every minute indefinitely.

- Extend `dot_local/share/dotfiles-ai/remote-agent-hold.py` (`allowed_activity_route`,
  `session_activity`, `global_activity`) with bounded `^ses_[A-Za-z0-9]+$` routes
  (`/inbox`, `/permission`, `/form`, `/message?limit=1`), a 64-session active cap,
  `O(1)` busy short-circuits on non-empty inbox or empty blocker sets, and strict
  fail-safe `unknown` (`exit 75`) handling on HTTP/schema/size/deadline errors.
- Subscribe `private_dot_config/dotfiles-ai/opencode-idle-hold/index.ts` to
  `permission.asked`, `permission.replied`, `form.created`, `form.replied`, and
  `form.cancelled` so answering or cancelling a prompt re-samples immediately.
- Pin `remote-agent-hold.py` SHA-256 `c6d26df04ff08b89c370ce7f1c519a1e8d87a2a124903ddf2bdef6b1d4b62f39`
  in `tests/test_remote_agent_hold.py` and add native `opencode serve` parallel
  shell + permission and form proofs in `tests/remote_opencode_systemd/verify-user.py`.
- Validation: `pytest` (61 passed across `tests/test_remote_agent_hold.py` and
  publication hygiene), `ty` (zero diagnostics), isolated native `opencode v2.5.1`
  `verify_prompt_wait_idle` proof, plus hosted `test` (Bun plugin tests) and
  `remote-opencode-service` systemd CI. Deployment deferred until enrolled hosts
  qualify the new presenter digest alongside predecessors; intended Final Push
  target is draft PR to `Saltiola7/dotfiles-ai` `main`.

## RECOVERY-HELPER-RETIREMENT-001 — Native Herdr agent resume

Remove the legacy recovery helper, its owner script, and their dedicated tests
from the distribution. Existing RHEL exclusions are no longer needed. The
guarded OpenCode maintenance path and native Herdr agent resume remain in place.

## DAGGER-CI-CUTOVER-001 — Bootstrap the workstation's Dagger CI executor

Dagger-only CI needs an executor isolated from the developer account.
`ci-executor` and the frozen `dagger_runtime/{pyproject.toml,uv.lock}` inputs
are delivered on the Linux ARM64 workstation only. `ci-executor` reports
read-only by default (treating inaccessible CI-owned evidence as `unknown`),
never performs the owner's root steps, applies as `ci-executor` through
`sudo -n`, and verifies `--stop` independently of disk capacity while
permitting lingering OS services. Apply verifies the pinned Dagger CLI 0.21.10
(archive and binary SHA-256), frozen `dagger-io` 0.21.10 SDK, engine index and
`linux/arm64` manifest digests, generated Quadlet units and `default.target`
dependency (never `systemctl enable`), running container isolation, private
`AF_UNIX` socket and SDK probe, then atomically writes `last-success.json`
only under `ci-executor`. Initial provisioning verifies at least 40 GiB guest
disk growth (150 to >= 190 GiB), last-partition/filesystem extension and
40 GiB initial free space once; reapply budgets total CI usage within 25 GiB
plus an 8 GiB free floor and leaves unchanged state and receipt bytes untouched.

Source `42904c02`, amended authority `f3c99a89`, hardened implementation
`748f5e18`. Red tests failed before each fix; 49 bootstrap tests (isolated
chezmoi render without checkout access, Quadlet generator dry-run, `bash -n`
on printed commands, Podman's recorded digests and accepted state filters)
and the affected distribution, publication and instruction suites pass (`ty`
zero diagnostics).

The owner provisioned the workstation: a 200 GiB guest disk, the
`ci-executor` account with subordinate ranges and lingering. Live
qualification then exposed four installer defects that the fake host could
not show. Each was fixed with a failing test first (`4675ac88`, `d2de0dcc`,
`485ddcdc`, `858b09b3`):

- The CI phase inherited the owner's working directory, which the CI user
  could not read; it now starts from `/`.
- Podman records the pull reference's index digest as the image digest and
  lists the index and the `linux/arm64` manifest as repo digests.
- `podman ps` rejects the `restarting` state filter.
- Rootless Podman and the engine own parts of the CI home through subordinate
  IDs, so CI usage is measured inside the Podman user namespace.

On 2026-12-15 the real executor passed dedicated-user apply (`applied`,
832 MiB used), unchanged reapply (`already_current`, receipt untouched),
verified stop and restart (`applied`). Podman's generated unit waits out its
90-second network-online timeout on this host, where Omarchy masks the
wait-online services. Operational evidence stays private in the Cycle Record.
The owner's reboot on 2026-12-15 started the engine through the lingering
user manager about 90 seconds after boot, and a reapply then reported
`already_current` with the receipt's original verification time. Account
removal was rehearsed only up to the verified stop; it needs explicit owner
authorization. Amendment `500b813a` then rebound the slice's approved closure
to the Engineering Profile after #483 and #484 changed it; every required
gate was evidenced again under that authority. Target: draft PR to `main`.
## OMARCHY-OPENCODE-SERVICE-001 — Qualify desktop service startup

Project the existing OpenCode service on managed Omarchy desktops and verify
authenticated PID and version before releasing dependent start jobs. Preserve
an already compatible backend and retain remote enablement and idle policy.
Focused tests cover projection, saved-state routing, delayed readiness and
failure. A disposable systemd transaction exercised the installed native
binary. Intended delivery: draft PR to `main`; supervised live apply and cold
login follow the personal Herdr ordering change.
## GITHUB-PROTECTION-READER-001 — Wire the pilot's two service credentials

Source-only and inactive. The personal GitHub pilot is selected by a runtime
recipe of schema 7 whose `credentials` block names two operator-created encrypted
files by role. `initiative-auto start` and `resume` then compose one transient
user unit with `LoadCredentialEncrypted=github-writer:` and
`LoadCredentialEncrypted=github-verifier:`; no unit file is rendered and no
template changes. See
[custody](features/integration-coordinator-rollout.md#personal-github-pilot-custody).

Discovery import `1ba493af`, contracts `d12e926c`, implementation `3006ef25`.
Inert-sentinel tests, a real transient user unit with inert credentials, typing
parity and affected pytest. Source-only draft PR to `main` at its landing turn;
paired host installation, real credential provisioning, enrollment and the
pilot Start remain separate decisions. No Gate Exceptions.

Review correction: rollback is an explicit replacement with the prior valid
recipe, because the custody writer never replaces a differing private file and
a recipe that only drops `credentials` is refused (`361cddaa`, `ceae4efb`).

## ATLMCP-001 — Opt into Atlassian MCP v2 in OpenCode

Select the per-user remote in private TOML or during RHEL setup. Upgrade
plain v1 entries, hold conflicts and preserve private settings on opt-out.
See [migration and withdrawal](../../UPDATES.md#atlassian-mcp-for-opencode).

Discovery `2a96e7af`, implementation `67612bd9`, guidance `8d6dcf7f`.
Verified isolated apply, repeat and withdrawal, installer choices, native
v2.5.1 project selection, affected typing and publication checks. Source-only
draft PR to `main`; user setup and OAuth follow draft verification. No Gate
Exceptions.

## TICKET-DISTRIBUTION-001 — Opt Linux hosts into engineering ticket upkeep

Install the offline package and receipt reader together. A second opt-in
selects a verified private ACLI generation. Disabling retains code, tools
and pending work. See [setup](../../../README.md#offline-engineering-ticket-upkeep)
and [rollback](../../UPDATES.md#managed-acli-for-engineering-tickets).

Discovery `537becfe`, implementation `231275c6`, guidance `ed6b4712`.
Validation covered isolated apply, imports, reapply, opt-out, integrity,
races, interruption, upgrade and rollback, affected distribution and ticket
tests, scoped typing, shell syntax and publication checks. Source-only draft
PR to `main`; no deployment, tracker writes or Gate Exceptions.

## WORKER-POLICY-004 — Refresh PR #470 after #474 and #472

Gate Commit `8c22bcc5` reconciled `0a733b4b` with `main` at `09255100`.
The refresh to `98e526cc` preserves both distribution updates and the CLI
benchmark checksum. Validation covers Linux preferences, guarded ticket
updates, offline Vertex routing, rollback and merge completion. Source-only
update to PR #470 into `main`. No deployment or Gate Exceptions.

## WORKER-POLICY-003 — Reconcile the CLI benchmark after #471

Update the benchmark checksum for the CLI that combines the worker
policy readers from `1a608061` with the ticket preview hook from `73e77baf`.
Validation covers the benchmark smoke run, Linux preferences and rollback,
and ticket preview isolation. Source-only update to PR #470 into `main`.
No deployment or Gate Exceptions.

## WORKER-POLICY-002 — Reject malformed Linux profile flags

Validate all three profile `enabled` flags before selecting worker defaults.
If rendering names an invalid flag, use TOML `true` or `false` and preview
again. The renderer tests reject strings, integers and arrays, including
when a valid workstation would otherwise hide a second invalid flag.
Follow up `b3c429e6` on draft PR #470 into `main`. No deployment or Gate
Exceptions.

## WORKER-POLICY-001 — Set independent Linux Initiative preferences

New Omarchy and RHEL policies default to exact Discovery approval reuse,
YOLO continuation and Auto delivery. [Each setting](features/workflow-storage-policy.md#initiative-preferences)
can be disabled separately. Legacy policies keep their previous behavior.
Preferences cannot grant worker permission or enroll a merge target.

Discovery `1cbba9d2`, contracts `900a6c3e` and `3939005b`, implementation
`08124103`. Both example profiles passed isolated rendering, override and
reversal checks. Tests cover stale and swapped bindings, storage activation,
registration and delivery. Restore the matched readers and policy together
for rollback. Draft PR to `main` with verified merge required. No Gate
Exceptions. The paired rollout owns deployment after controller and
permission changes land.

## RHEL-OPENCODE-VERTEX-001 — Use the remote user's isolated Vertex login

The [RHEL route](features/rhel-target.md#opencode-int-086-int-094-int-107)
binds Gemini and Vertex Claude to the current isolated ADC. Machine settings
win per field. Re-render after a machine change. Only exact legacy entries
migrate; resolve conflicts before applying. Withdraw the registration before
retiring the package, or restore the matched package and config preimages.

Discovery import `6fe93c55`, profile checks `47591292`. Offline OpenCode
2.5.0 used ordinary ADC with the legacy filename. With the shared adapter,
retained and fresh sessions picked up replacements while tools, shell and
MCP kept their ordinary environment. Checks cover Bun refusal cases, idle
coexistence, migration and reversal. Draft PR to `main`; no deployment,
live inference or Gate Exceptions.

## OPENCODE-VERTEX-ISOLATION-002 — Clarify exact scope matching

Compare each returned OAuth scope by equality. Build the escaped duplicate
key fixture directly and verify that ordinary JSON parsing would hide it.
The Bun cases in `c217c6c8` cover a grant with multiple scopes and a
similar but distinct scope. Recheck the rendered route, rollback and
retained OpenCode 2.5.0 sessions offline. Target the existing draft PR
#468 at `f4f38677`; no deployment or Gate Exceptions.

## OPENCODE-VERTEX-ISOLATION-001 — Bind workstation Vertex requests to the isolated login

The [Linux workstation route](features/opencode-vertex-isolation.md) uses
OpenCode V2's native Gemini and Vertex Claude catalog. The local plugin
reads the isolated ADC on each request and refuses missing, changed or
rejected credentials. The modifier migrates matching legacy settings and
preserves independent providers and plugins. Disable the registration
before retiring the package; restore matched preimages for rollback.

Discovery `129fe7b5`, compatibility baseline `781d885e`. Offline checks cover
chezmoi migration and reversal, Bun request handling and OpenCode 2.5.0
retained sessions with synthetic token replies. Ordinary shell, tool and
MCP clients keep their Google environment. Draft PR to `main`; no live
provider requests, deployment or Gate Exceptions.

## GRAPHIFY-LINUX-001 — Linux Graphify bootstrap and repository runtime adapter

`run_onchange_after_install-graphify.sh.tmpl` and `.chezmoiignore` now include
the RHEL target (`remote_user_environment.enabled`) and Linux workstation
(`linux_workstation.enabled`) alongside macOS ARM64, isolating runtime checks
and OpenCode skill staging under `/usr/bin/bwrap` and preferring installed
Python 3.12–3.13 before 3.14 so prebuilt `tree-sitter` wheels resolve without a
compiler. `dbsctr-project-graphify` resolves repository-locked
`tools/graphify/uv.lock` offline in a private `UV_PROJECT_ENVIRONMENT` after
path safety checks, falls back to `PATH` `graphify` otherwise, and drops
retired `boto3` from its grammar import check.

Source `9995236e` / `2f93091b`. Red tests failed on excluded Linux targets,
missing `tools/graphify` sync and `boto3` rejection; 152 distribution, adapter,
RHEL target and publication tests plus isolated native `0.9.97` + OpenCode
skill discovery passed. No gate exceptions. Target: draft PR to `main`; live
`dotfiles-ai-update` rollout follows merge.

## OCIDLE-HEARTBEAT-001 — Sustain enrolled idle observation at zero loaded locations

OpenCode plugins run per loaded project location and idle locations are evicted
after about an hour, so a freshly started or evicted service published no
`idle-v1` marker (`locations=0`) and left enrolled hosts in `agent_unverified`.
`opencode-idle-hold.timer` and `opencode-idle-hold.service` (upheld by and bound
to `opencode-shared.service`) now run `opencode-idle-hold-tick.py` every minute
under `observer.lock`, logging only bounded state transitions and exiting `0` on
`unknown`. Foundation apply enables or disables the timer without restarting a
healthy `opencode-shared.service`, the plugin keeps process-wide coordination
alive across location eviction, and `remote-agent-hold.py` stays byte-identical
(`f5ac3546…`).

Source `0b6af6d5` / `7df22f24`. Red tests failed on missing timer/tick units and
plugin eviction teardown; smoke-lane suites pass without bun, bun plugin and
shard suites pass with it, and `ty` reports zero diagnostics. Target: draft PR
to `main`; Deploy and Operate are deferred to owner-approved apply and the
coordinator's two-user and natural-stop proof.

## COBS-FIXTURE-001 — Exercise checkout observation without host access

The inert Linux fixture uses a local Unix socket, a disposable linked Git
checkout and synthetic task/mount observations. It distinguishes busy from
unknown and admits idle only on complete evidence bound to the same target.
Coverage includes peer and target mismatch, checkout replacement, malformed or
stale replies, overload and a missing reader. Source-only draft PR to `main`;
no installed hook, host service, permission or cleanup changes. The native RHEL
visibility and confinement trial is separate. No gate exceptions.

## OCIDLE-LATENCY-002 — Run the plugin transition test where bun exists

Corrective follow-up to the PR for OCIDLE-LATENCY-001. The UBI smoke lane runs
`tests/test_remote_agent_hold.py` without bun, so the bun-based plugin
transition test failed there: 1 failed, 97 passed. That test now has its own
module. The full suite installs bun and still fails if it is missing; the
smoke lane no longer selects it. Behavior is unchanged. Locally the smoke-lane
set passes without bun, and the moved test passes with it. Target: the same
draft PR.

## OCIDLE-LATENCY-001 — Keep idle observations fast with many loaded locations

The native listener accepts a connection only after the client's first bytes.
Proving the peer before writing anything therefore cost about a second per
request, and an enrolled host's first natural idle window failed safe. The
presenter now writes only `GET ` before proving the peer, then sends path,
query and credentials. Each sample reports one bounded diagnostic line, and
the plugin logs unavailable, slow and restored transitions.

Source `eec118ef` / `b48a3b72`. A deferred-accept fixture with 50 locations
returned `unknown` before the fix and `idle` in 0.43 s after it. Tests cover
the byte order for accepted and refused peers, every reason class and the
plugin transitions. On the live service the same 9 requests took 0.045 s,
down from 9.214 s. Hosted proof adds 16 native locations and another Unix
user's listener. Target: a draft PR to `main`. Deploy applies only the
presenter and plugin for the operator, then needs one owner-scheduled
service restart. Operate is the coordinator's many-location and natural-stop
proof.

## OCIDLE-HEALTH-001 — Distinguish verified idle from a lost observer

An enrolled RHEL presenter can publish a fresh idle observation for the
current service generation. A failed read cannot renew it. Manual, sequence
and active-work holds stay numeric; idle and unknown do not touch a live
deadline. The extension is off by default.

Source `5ce25643` / `fb79f965`: isolated OpenCode 2.3.2 verified a quiet
shell, silent provider heartbeat, observation loss at injected expiry and
recovery after the turn ended. Tests cover process reuse, stale samples,
interrupted publication and concurrent writers. Target: draft PR to `main`.
Deploy and Operate are deferred for source publication. The operator verifies
the installed merged bytes, then proves renewal, expiry, reader recovery and
writer coexistence before host exclusions; see the [enrollment and rollback order](../../RHEL_INSTALL.md#idle-stop-integration).

## DEPENDENCY-LANE-AUDIT-001 — Document upgrades and report duplicate CI lanes

Add the canonical dependency-upgrade skill, update runbook, and report-only
dependency lane audit. The advisory workflow checks the declared full-suite
matrix without replacing or changing existing required validation. Local
qualification passed the 27 focused cases, four-event matrix audit, skill
validator, and byte-for-byte disposable chezmoi render. No exception or live
installation. Intended delivery is one draft PR into protected `main`.

## OCIDLE-RUNTIME-001 — Retain disconnected clients and protect active work

The RHEL shared service stages a stable per-user port without restarting a
healthy predecessor. Its watchdog reports a confirmed missing endpoint after ten
continuous minutes and leaves the client and its drafts with the owner. An
opt-in OpenCode plugin renews a ten-minute hold during work; the presenter
preserves concurrent manual and sequence deadlines.

Isolated tests cover socket and process identity, incomplete observations and
writer coexistence. A disposable systemd boot verified same-session reattachment,
a quiet shell, a silent provider wait across a heartbeat, and a client that stayed
alive after the retained report. Source targets `main` by draft PR. The managed
user install and site activation follow the [RHEL runbook](../../RHEL_INSTALL.md#idle-stop-integration).

## CI-REBALANCE-FOLLOWUP-001 — Reconcile the four-shard PR

Reconcile the published rebalance with protected main without changing its
five-file implementation. The four Python 3.14 shards and aggregate remain
required and the affected lane remains advisory. Local shard and advisory
qualification passed. Intended delivery is the existing feature PR, with fresh
native CI before merge and default-branch CI after landing. No exceptions,
installation, or service activation are part of this source cycle.

## COLD-WORKTREE-CACHE-001 — Bootstrap with a skipped directory pointer

`worktree-dvc-setup` can configure a reflink-only cache when DVC skips a
tracked directory pointer under an ignored parent. Bootstrap verifies
the pointer against Git and DVC's revision graph, accounts for every
declared output as absent, and rechecks before writing local configuration.
Real metadata changes, materialized outputs and inconclusive checks still
require explicit preservation. See the [cold-checkout contract](features/cold-checkout-pointer-discovery.md).

The source tests cover both the ordinary and ignored-parent checkouts.
RHEL acceptance repeats those cases and a real pointer deletion with the
installed `managed-dvc` and `worktree-dvc-setup` helpers (INT-020).

## CI-TOOLKIT-001 — CI triage and redesign guidance

Add portable GitHub Actions triage and CI redesign playbooks with cross-project
offline routing fixtures. Source delivery targets a protected PR to main.
Installation and live model selection are outside this delivery.

## OMARCHY-GUEST-DVC-001 — Managed DVC on Try Omarchy

The ARM64 Try Omarchy example opts into the existing locked DVC installer.
Existing private configs retain their previous selection. See the
[guest instructions](../../OMARCHY_TRY.md) for opt-in and rollback.

## RRW-007L-RHEL-TARGET — Generic RHEL target (2026-12-04)

Implements [features/rhel-target.md](features/rhel-target.md):
- **Install and update:** `install/rhel.py` checks host prerequisites before any write, places
  checksum-pinned chezmoi 2.69.4, clones the public source tracking `main`, writes the answers and
  applies. Revision-pinned installs convert in place. `dotfiles-ai-update` follows `main`, and
  `--rollback <full sha>` applies an earlier commit; both refuse local changes. Runbook:
  `docs/RHEL_INSTALL.md`; skill: `dotfiles-ai-install`.
- **Herdr:** stock Herdr 0.9.5 (the existing `linux_amd64_asset_*` pin) under the `herdr.service`
  user unit, with paced agent resume. `dotfiles-ai-herdr-cutover` moves an existing install, with
  `--rollback` and `--retire`.
- **Retired on the RHEL target:** the `remote-herdr` controller, `remote-herdr-core`/herdr-core,
  the custom `0.9.5+rrw.007k.1` build, the remote-herdr units, `remote-user-bootstrap`,
  `remote-user-foundation`, `remote-agent-readiness`, and their tests and CI workflows.
- **Shell:** `.bashrc`, `.bash_profile`, `.common_profile`, starship and atuin are no longer
  managed there; the `00-dotfiles-ai-env.sh` and `10-dotfiles-ai-worktrunk.sh` drop-ins carry
  tool paths and Worktrunk.
- **Features:** new `personal_ai` (Codex CLI and OpenAI defaults, off by default; without it
  the defaults are Vertex Claude). DKS, Hermes and the R&D worker are refused with a message
  naming INT-109.
- **OpenCode:** the built-in `google-vertex` provider uses `{env:GOOGLE_VERTEX_PROJECT}` and
  `{env:GOOGLE_VERTEX_LOCATION}` when the machine exports them, else the local answers;
  the live configuration drops `google-vertex-anthropic`.

Validation: `tests/test_rhel_target.py`, the UBI 10 `tests/rhel_target_smoke.sh` in the
`rhel-remote-user` workflow, and the owner's workspace cutover (76 of 76 exact sessions
resumed, no duplicates). The owner deferred the INT-100 restart proof and `--retire` to
post-delivery conditions.

## RRW-007L Discovery — Generic RHEL target (2026-12-03)

Discovery only, no implementation. [features/rhel-target.md](features/rhel-target.md)
specifies a generic RHEL 10 x86_64 target with no company values:
- **Install and update:** each user installs from `docs/RHEL_INSTALL.md` and updates with
  chezmoi tracking `main`.
- **Herdr:** stock Herdr runs under the `herdr.service` user unit (rrw-018 outcome "stock":
  four restart runs passed, ready in 1.7 s, and agents resumed with no client attached). The
  `remote-herdr` controller, `herdr-core`, the desktop runtime and the custom build retire there.
- **Shell:** shell files, prompt and atuin move to each user's personal dotfiles; dotfiles-ai
  adds only `~/.bashrc.d` drop-ins.
- **Optional features:** setup asks about each optional feature. DKS stays retired, and Hermes
  and the R&D worker stay refused until a follow-up systemd port (INT-109).
- **OpenCode:** the built-in `google-vertex` provider maps `GOOGLE_VERTEX_PROJECT` and
  `GOOGLE_VERTEX_LOCATION`, and `google-vertex-anthropic` is removed (hard switch).

Coordinator: `rhel-remote-workspace` INT-086, INT-088, INT-091 to INT-098, INT-100 and INT-102
to INT-109.

## HELD-TUI-REBUILD-002 — Diagnose same-OS restart qualification failures

PR qualification stopped at the existing same-OS restore check with exit
75 before reaching the held rebuild. Keep the native CLI, time budgets and
acceptance checks. On failure the disposable fixture now reports the
observed startup phase, endpoint, client proof or save state using fixed
labels and counts. It retains the failed result and does not replay startup.

## HELD-TUI-REBUILD-001 — Rebuild a held offline managed TUI

An explicit `remote-herdr rebuild-tui` preview binds an owner-reviewed
canonical layout to the retained held state. Apply archives the original
records and saved bytes, then uses the managed startup intent and verifies
the approved layout and exact live clients. An unproven offline start is
retained for inspection rather than repeated.

Disposable x86-64 qualification on source commit `009f0af0` passed
([run 46819589429](https://github.com/Saltiola7/dotfiles-ai/actions/runs/46819589429)).
It rebuilt a deliberately rewritten save with 50 exact clients, verified the
retained archive and left the shared backend running. The live workspace
rebuild still needs final catch-up, exact-plan approval and owner acceptance.
Source-only draft delivery; no shared workspace deployment.

## REMOTE-LIFECYCLE-PREREQ-002 — Base update after the lifecycle slice merged

The published head of this slice was prepared against `aafef267`. After the
lifecycle slice (#397) merged, `main` advanced to `497aa51b`. This follow-up
merges that `main` into the published branch through the helper's target
reconciliation. The two Initiative record files had changed on both sides;
they take the amended statements from `main`: present key-suffixed files stay
refused by suffix (INT-003) and content-based admission of present
key-suffixed files is a non-goal (INT-011). No file of this slice changes:
its eleven files are byte-identical to the published head, and the eight
paths the merge brings are byte-identical to `main`. Evidence: both slices'
sandbox-safe suites pass on the merged tree (346 tests); the merged tree is
red then green against the pre-slice helper for the lifecycle admission
fixtures. The hosted RHEL smoke of run 46566307026 still applies, because
every runtime file of this slice is unchanged. Deploy, Operate and
Maintain/Retire evidence remains disposable-hosted, not live. No gate
exception. Source-only draft PR update: no installation follows. Intended
Final Push: update draft pull request #398 into `main`.

## REMOTE-LIFECYCLE-PREREQ-001 — Own the managed DVC runtime on the remote profile

Lifecycle registration on the managed remote Linux profile requires the
managed DVC runtime, but its installer and lock rendered on macOS only, and
the installer stops without uv, which the remote tools hook installed only
with the optional Prefect feature. The managed remote profile now renders the
lock and installer, installs the pinned user-local uv regardless of the
Prefect option, and validates the uv pin in foundation integrity. The
installer allows Linux, names a missing system Python 3.12 to 3.14 interpreter
with a fixed diagnostic before any runtime write, and still refuses unsupported
platforms. Other platforms and the Linux workstation profile are unchanged;
lock contents, versions and every installer guard are preserved. The runbook
and README list the host prerequisites of lifecycle registration: bubblewrap
at `/usr/bin/bwrap`, a system Python 3.12 to 3.14 interpreter and package-index
reachability during foundation apply. Evidence: the disposable RHEL foundation
smoke on the exact Gate Commit tree installs the runtime natively with pinned
uv 0.13.6 and the system interpreter, proves `managed-dvc --check-runtime`,
repairs a tampered uv through retry, and shows that later applies with the
Prefect option on and off leave the lock and runtime generation unchanged
(hosted run 46566307026). Red-then-green fixtures cover the installer, hooks,
foundation and managed closure; the wider local selection passes. Deploy,
Operate and Maintain/Retire evidence is disposable-hosted, not live. No gate
exception. Source-only draft PR: rollout follows the existing foundation pin
route. Intended Final Push: draft pull request into `main`.

## Optional Forgejo installation profile

- Enroll one encrypted read-only credential for an explicit repository list.
  Preview and apply the profile locally; GitHub and legacy single-repo
  Forgejo setup remain unchanged.
- Verify full broker-backed preflight with SHA-1 and SHA-256 fixtures,
  including refusal of unlisted repositories without ref or cycle changes.
- Local source delivery only; host installation and credential enrollment
  use the separate administrator workflow.

## Forgejo comparison broker

- Add an opt-in, read-only Linux broker for Forgejo comparisons. A separate
  controller UID holds the token; DBSCTR approval and registration remain in
  the teammate's checkout.
- Validate socket activation, encrypted dummy credentials, HTTPS fetch,
  wrong-UID refusal, and credential replacement in a disposable systemd
  fixture with SHA-1 and SHA-256 repositories.
- Source delivery is a draft PR. Live installation and token enrollment are
  separate administrator operations.
## TUI restore after daily layout edits (RRW-007K)

- Adopt proven live edits and the TUI's own shutdown save. Restore later
  exact clients and retain intentional pane closures across boots.
- Pin the verified Herdr build for managed-remote Linux x86_64 only.
  Require the native final-save receipt for edited offline adoption and
  verify the exact snapshot digest at native cold start.
- Distinguish bounded contention with the background restore from an
  unknown lock holder. Keep the existing pacing and process-exit proof.
- Extend the disposable Linux native qualification to two edited boots
  and 50 unique clients. Fork A owns live host verification.
- Align foundation readiness with the managed Herdr pin. The disposable
  RHEL smoke passed apply, readiness, retry, and rollback.

## 2026-11-26 — Refresh Herdr build proof after CI recovery changes

- Requalify against current main without changing the producer recipe,
  pinned inputs, or native restore smoke test.

## 2026-11-26 — Refresh Herdr build qualification

- Reconcile the build-only draft with the published-draft finalization
  baseline without changing the producer recipe, pins, or smoke test.

## 2026-11-26 — Requalify the Herdr build proof on current main

- Reconcile the build-only draft with the draft-worker batch baseline.
  Preserve the producer source, pinned inputs and native smoke.

## 2026-11-26 — Refresh the Herdr build proof against main

- Reconcile the build-only draft with the Forgejo lifecycle baseline.
  Keep the pinned build inputs, binary comparison and smoke unchanged.

## 2026-11-26 — Check stable musl linkage before the Herdr build

- Invoke the pinned linker through a stable Rust option. Link and run a
  minimal static musl executable before either full build.

## 2026-11-26 — Resume pinned Zig downloads in Herdr proof CI

- Resume interrupted downloads within a fixed budget. Require exact size
  and SHA-256 before extracting the pinned toolchain.

## 2026-11-25 — Stage the RRW-007K Herdr build proof

- Add an isolated draft CI lane for two clean, pinned Linux x86_64 builds.
  Compare binary checksums and smoke-test the matched bytes. CI artifacts
  are temporary test evidence; no runtime pin, installer, or deployment
  changes.

## 2026-11-25 — Reconcile historical shadow source

- Reconcile PR #371 with the protected base, including the Initiative section
  authority update. Preserve the qualified checkout
  proof, partial-result reporting, and unchanged required CI.

## 2026-11-25 — Verify historical shadow source

- Recover the tested merge revision from the exact required run's qualified
  checkout steps and verify it against GitHub's Git objects and protected
  base. Match partial shadow artifacts on the tested revision and base.
- Keep missing or conflicting evidence unavailable. Required CI and Git-note
  publication are unchanged.

## 2026-11-25 — Retain partial shadow validation

- Keep the 15-minute shadow job limit. Reserve time for artifact upload and
  retain completed checks when the selected native checks exceed the execution
  budget. Report remaining native checks as `budget_exhausted`, not as passes.
- Required CI, selection, and Git-note publication are unchanged.

## 2026-11-25 — Provision shadow render tools

- Add the existing pinned Bun and checksum-verified chezmoi to the non-gating
  `affected` job so it can run the render and instruction checks. Required CI
  and comparison behavior are unchanged. Full hosted lane equivalence is not
  claimed.

## 2026-11-25 — Repair hosted shadow CI setup

- Keep the oversized-note fixture but give it a short pytest ID so required
  CI can collect it. Create the affected adapter's log directory before
  execution. No changes to required CI or note publication.

## 2026-11-25 — Hosted validation shadow (CVS-SHIFT-LEFT-003)

- Add a [report-only workflow](features/hosted-validation-shadow.md) for early
  affected validation and comparison of hypothetical reuse, timing and repeated
  execution. Required CI and merge rules are unchanged.
- Publishing an optional, untrusted validation note is an explicit owner-only
  action. Automatic comparison via `workflow_run` requires the workflow on the
  default branch. Source only; no live qualification or hosted savings claimed.
## 2026-11-24 — Worktrunk v0.83.0 on the workstation (`workstation-upgrade`)

- Initiative `worktrunk-upgrade`, slice `workstation-upgrade`, statements
  INT-001 to INT-015 and INT-019 to INT-021. Risk is elevated: installer
  ownership, activation identity and the CI matrix change together.
- The workstation installer pins v0.83.0 for aarch64 and x86_64 with the
  checksums upstream published for the Linux musl assets (INT-001, INT-003).
  The checksum-first download, the exact version assertion and the ownership
  rule are unchanged: an installed `wt` of another version is refused and
  never replaced (INT-005).
- Both version guards accept exactly `wt v0.83.0`, `wt v0.81.0` and
  `wt v0.80.0`. The remote-user foundation still requires v0.80.0 and the Mac
  runs v0.81.0, so neither older version is dropped (INT-004, INT-020).
- The CI Worktrunk axis moves from 0.81.0 to 0.83.0 and stays one axis, with
  the same published checksums per architecture. The portable verifier
  accepts the 0.83.0 lane; 0.80.0 and 0.81.0 stay accepted for hosts that
  still run them (INT-002, INT-012).
- A Linux workstation reaches the worktree policy without the remote-user
  flag. `.chezmoiignore` selects the policy document and the activation hook
  for either flag. With the default-home root the hook runs
  `workflow-policy initialize-default-home` as on a remote user environment,
  and the rule itself is unchanged: Linux, root exactly
  `HOME/.local/state/worktrees` on the home filesystem, no existing
  activation, never refreshed (INT-008, INT-009).
- Another root stays with its owner. The hook passes
  `--default-home-root-only`, a read-only classification of the validated
  policy: for another root, or a repository override outside it, the apply
  reads and changes no activation and is otherwise unaffected. The default
  path on another mount still refuses, and a failed verification on the
  default root is still reported with the activation kept. The hook text is
  byte-identical for a remote user environment.
- Both workstation example configurations declare `~/.local/state/worktrees`
  as the worktree root (INT-010). A declared root must exist to render and
  `~/.cache/dotfiles-ai/dvc` to activate, so `dotfiles-ai-omarchy-setup` now
  creates both when they are missing. It creates only missing directories and
  never another root, refuses a symbolic link or a foreign owner anywhere in
  either path before creating anything, and leaves an existing directory's
  mode alone.
- On a disposable home, a real explicit apply of the shipped configuration
  renders the document, creates one activation and changes neither on a
  second apply. With another root the apply succeeds and leaves a planted
  activation untouched; with the default path on another mount it refuses.
- The README platform statement now says what v0.83.0 does: 0.81.0 and later
  compute a custom destination after the pre-switch hook (INT-012).
- The upgrade is an owner-run procedure in a quiet window, ordered so that
  every step succeeds: verify all three rollback copies, set the old binary
  and activation aside, then apply once. The
  installer checks the checksum and the exact version, the guards change in
  the same apply, and its activation stage re-activates for v0.83.0
  (INT-005, INT-006, INT-007, INT-013). Any failed step restores the rollback
  set. New worktrees are refused from the removal to the end of the apply;
  existing ones stay reachable.
- Not in scope: macOS qualification, a second CI axis, the worktree layout,
  the naming policy, repository overrides and any Worktrunk agent plugin
  (INT-014, INT-015). The shared remote workspace and its pin are unchanged
  (INT-011).
- Source delivery: draft PR to `main`, then an owner-run deployment on the
  workstation. The hosted full suite on the exact head with the CI Worktrunk
  axis at v0.83.0 is the qualification evidence (INT-012).

## 2026-11-24 — Rollout scope: the Mac applies by direct apply only

- Clarifies INT-110 of `dbsctr-workflow-convergence` and
  [`features/operator-cli-rollout.md`](features/operator-cli-rollout.md).
  macOS is outside the qualified development and deployment scope; since the
  owner decision of 2026-11-24 the Mac keeps applying this source and receives
  the reviewed files through the owner's direct apply only, without CI or
  installed qualification.
- Documentation only: no rollout stage, admission or behavior changes.


## 2026-11-24 — Discovery decisions: Mac support level, RHEL lane image, Worktrunk upgrade

- Discovery only: no implementation, deployment or activation. Outcome: the
  `linux-ci-cutover`, `macos-workstation-retirement` and
  `fedora-parallels-workstation` Initiatives record delivered slices with
  their merge SHAs and the owner decisions of 2026-11-24, and the new
  `worktrunk-upgrade` Initiative carries its own contract.
- Mac: the machine keeps applying this source, is no longer a development
  host, is not tested in CI (accepted risk), loses no files in bulk, and may
  have merged worktrees removed from an owner-approved list. The retirement's
  teardown step is rejected.
- RHEL-family surface lane: UBI 10 is the only image; an aarch64 parity lane
  runs on the hosted arm64 runner and reports without blocking.
- Worktrunk: v0.83.0 for the workstation and CI, the remote-user foundation
  stays on v0.80.0, the version guards keep v0.81.0 for the Mac, and worktree
  policy becomes reachable for a Linux workstation without the remote-user
  flag.
- Evidence: PR #331 `0824bbe1` (matrix cutover and folded fixes), PR #328
  `5d8681b0` (retirement source), upstream's published v0.83.0 checksums, and
  `dbsctrctl initiative-check` on the four manifests. No Gate Exceptions.
- Intended Final Push target: a documentation-only pull request to `main`.

## 2026-11-24 — Compare TUI-reported and saved layouts at native precision (RRW-007G-R11)

- R10 live result: after a reboot, recover started the TUI on the plan-sized
  grid with all fifty exact clients and then refused at verification
  (`TUI restored layout differs`) after the readiness budget. Verification
  compared the live layout with the plan at 6-decimal rounding. The pinned TUI
  keeps ratios as 32-bit floats and prints the shortest decimal that reads
  back as that float, so a plan ratio of 0.58695651 is reported as 0.5869565:
  0.586957 against 0.586956 at six decimals, the same native float.
- Compare at 32-bit precision wherever a reported or saved TUI layout meets a
  canonical plan: verification, an ordinary boot's saved snapshot against the
  owned plan, the shutdown-save match and the boot snapshot-preservation check.
  R9 covered only the last two. The boot comparison matters for this rollout:
  with verification fixed alone, recovery completes and the next boot then
  refuses (`TUI boot snapshot differs from owned layout`) and leaves no TUI.
- Everything else stays exact: core documents, the TUI-source stop
  comparisons (both sides already carry the TUI's own values) and every
  non-ratio field. A ratio that differs by a single native float still refuses.
- Why tests missed it: no comparison had a test with a reproducing ratio, the
  fakes modelled the native value as the widened float (which rounds like the
  plan), and the boot comparison had no manifest in any test. New tests use the
  TUI's printed form, locked against tokens recorded from TUI 0.9.5.
- Qualification: the fixture plan carries 0.58695651 on three tabs. The
  suggested 0.5869565 does not reproduce the refusal because the TUI reports it
  unchanged, so a plan built on it would pass without this change. The fixture
  checks that meet the native form (capture fidelity for a TUI target and
  second-boot readiness) compare at native precision; core checks stay exact.
- Validated against the real TUI 0.9.5 with synthetic clients before
  publication: merged R10 refuses from the retained state; this change deployed
  in place completes recovery with the same fifty client processes and the same
  TUI process; two reboots bring back all fifty each time. No bootstrap, pin or
  input changes.


## 2026-11-24 — Initiative delivery preference

- Resolve new Initiative launches to Draft PR by default, with a private Auto
  preference and an explicit Draft PR override. Auto availability depends on
  qualified unattended continuation.
- Validate preference metadata separately from existing activation, release and
  enrollment identities. Recheck the selected mode before importing approved
  artifacts. Cover rendering, policy compatibility and exact launch in fixtures.
- Deliver the source through a draft feature PR to `main`. Managed activation
  belongs to a subsequent rollout.
- Refresh the benchmark fixture's helper checksum after partition 2 rejected
  the stale pin. The recorded help output still matches Python 3.12–3.15.

## 2026-11-23 — Repairable failed panes and plan-sized headless grid (RRW-007G-R10)

- Derive the headless TUI grid from the plan in the launcher (every pane keeps
  at least two usable cells after split rounding and borders, bounded
  240x80 to 1600x200) and pass it through a private copy of the managed
  config. A fixed grid was not enough: the reported nested 10%-of-10% pane
  still rounded to zero columns at 240 and only spawns from 480.
- Admit a spawn-failed pane as a deferred repairable pane: exact identity
  retained, its leftover agent view ignored, no process-proof query, excluded
  from client coverage, and its session required absent elsewhere. The
  deferred set now spans the whole inventory; it was reset per tab, which
  dropped a failed pane from an early tab and made readiness refuse forever.
- Skip processes with mixed kernel ownership in session discovery; a setuid
  process can never be a session client while PID proof paths stay exact.
- Follow-ups: correct the qualification fixture plan (fifty unique sessions,
  two-child splits) and lock it with a source test; name TUI refusals and
  their origin in the fixture tracer; widen the observational readiness budget
  for paced multi-session restores to 700 seconds as headroom. The earlier
  300-second timeouts were caused by the per-tab deferral reset, not by slow
  client startup.
- Validated against the real TUI 0.9.5 with synthetic clients: a launcher
  start spawns every pane and passes verification with fifty clients; a server
  already running on the old default grid with one failed pane and 49 live
  clients recovers with that pane deferred and no client disturbed.
  No bootstrap, pin or input changes.
## 2026-11-22 — Compare native split ratios at 32-bit precision (RRW-007G-R9)

- Round both sides to native f32 precision when matching a shutdown save or
  preserving a boot snapshot; every other check stays exact and a genuinely
  changed ratio still refuses. Qualify with uneven nested 64-bit ratios across
  the 50-session shutdown/reboot recovery and second-boot scenario.
  No bootstrap, pin or input changes.

## 2026-11-20 — Bind the R8 second-boot check to a fresh receipt

- Wait for a new completed TUI boot receipt with no pending mutation and the
  expected layout before observing live clients. Retain all native assertions.
  Fixture only; no production changes.

## 2026-11-20 — Correct R8 qualification fixture setup

- Install the managed shared client in the synthetic resume fixture.
- Reconcile the native TUI shutdown save through the existing guarded stop
  before staging the interrupted start. Require the intended checkpoint and
  retain both 50-session reboot checks. No production changes.

## 2026-11-20 — Keep shared-client startup within Herdr inventory limits

- Move existing OpenCode admission into a checked managed script instead of
  putting its source in process arguments. Retain the Herdr string limit,
  backend authentication, pacing and exact client exec.
- Exercise the rendered launch in Herdr's inventory validator and include
  the helper in both native Linux fixtures. No bootstrap, pin or input changes.

## 2026-11-20 — Diagnose the R8 native qualification refusal

- Report the original controller refusal during the disposable edited-document
  recovery check. Do not diagnose adopted bindings using pre-adoption journal
  keys. Keep the original checks, production behavior and bootstrap unchanged.
- For a generic native refusal, report only the installed source module, line,
  and allowlisted underlying exception category. Never publish native values.
- Distinguish shared layout failure helpers from the rejecting rule with an
  allowlisted source-literal rule and bounded module/line sequence.
- Reuse the same value-free origin reporting for direct fixture recovery
  failures, including explicit-stop shell restoration.

## 2026-11-20 — Staggered TUI startup and offline recovery (RRW-007G-R8)

- Pace controller-started Linux TUI clients without relaxing shared backend
  identity checks. Reconcile a narrowly matched offline shutdown save from
  retained switch intent and keep the original privately.
- Bound explicit recovery independently of per-call deadlines. Add real native
  50-session recovery and second-boot checks to the Linux qualification lane.
  No bootstrap, pin or setup inputs change; Fork A owns live rollout.

## 2026-11-19 — Observe completed in-place Herdr repairs (RRW-007G-R7)

- Reconcile exact live clients on their original owned bindings without
  replaying terminal or document effects. Keep version, ownership, duplicate,
  and closed-leaf guards.
- Qualify the mixed 54-repair receipt with a connected app-like observer;
  disconnect it before switching the 50 exact sessions to TUI. Final Push
  targets `main` by PR. No bootstrap, pin or input changes; Fork A owns rollout.

## 2026-11-19 — Legacy stop proof after PID reuse (RRW-007G-R6)

- Accept proven foreign PID ownership as exit evidence for owner-captured stop
  proofs without `boot_id`. Keep same-identity, ambiguous ownership and
  boot-bound refusals, along with existing signaling, CAS and version guards.
- Exercise retained-state recovery and the 50-session core-to-TUI switch on
  synthetic process and runtime boundaries. Final Push targets `main` by PR;
  Linux matrix and native runtime CI must pass before merge. No bootstrap,
  pin or input changes. Fork A owns live rollout and verification.

## 2026-11-18 — Completed unrecorded swap recovery (RRW-007G-R5)

- Classify admits a leaf standing on `repair['created']` (exact owned labels,
  desired program or an R4 retained shell) as a completed repair when the old
  repair terminal is finished or absent from inventory after a core restart;
  rebinding to any other terminal still refuses. The stopped-branch check,
  retained-source observation and pre-rebind stop guard tolerate a vanished old
  terminal only when valid inventory omits it and the recorded pids are absent.
- The repair apply loop completes an already-published swap observationally:
  it re-proves the replacement (labels, program, process identity, session
  coverage) and finishes the leaf rebind bookkeeping without replaying any
  terminal.run, terminal.kill or doc.set intent.
- Regression coverage: the swap-completes-without-receipt → core-restart →
  vanished/finished old terminal → app-like client connected scenario, and
  refusals for an unknown binding and a failed terminal lookup.
- Final Push target: draft PR against `main`. Linux matrix and native runtime
  CI qualify the candidate before separate merge approval. Bootstrap, pins
  and setup inputs are unchanged; live recovery remains with Fork A after merge.

## 2026-11-16 — Remote Vertex credential isolation (RRW-007J)

- On the remote workspace, `vertex-reauth` no longer touches the default ADC:
  the Vertex user credential lives in its own gcloud configuration directory
  (resolved from `opencode.vertex_credentials`, defaulting to
  `$HOME/.config/gcloud-vertex/application_default_credentials.json` on
  remote), 0700/0600-private, with the quota project pinned to
  `vertex_project` only on that credential. The rendered script refuses the
  default ADC path.
- OpenCode's Vertex provider reads the isolated credential via `keyFilename`
  whenever `vertex_project` is set (including `remote_user_environment` and
  the user's `opencode-shared.service`); `remote-agent-readiness` probes the
  same resolved path. A foundation apply never rewrites an existing default
  ADC. Render tests pin the isolated path in both renders, their agreement,
  and the absence of any default-ADC usage in the remote render.

## 2026-11-15 — OST-001 Omarchy security toolchain

- Add a default-off `blackarch.enabled` gate, a checksum-pinned BlackArch strap
  plus curated 19-package `run_onchange` installer (Arch-guarded, interactive
  sudo, version probes only), and the self-authored `attack-surface-probe` skill
  registered in security-toolkit routing/review outside the vendored lock.
- Validation: affected pytest suites and ty pass; skill validated by the original
  skill-creator validator; bash syntax checked on both render variants. No host
  enablement, installation, scan or deployment ran in-cycle; the pinned runtime
  keeps exclusive Semgrep CE/Gitleaks/OSV-Scanner ownership. Draft PR delivery;
  AUR additions and the validation drill remain operator actions.

## 2026-11-13 — Compatible coordinator source generation

- Extend only the existing delivery policy to schema 2 with a closed, default-off
  coordinator table. Keep schema-1 delivery, workspace and activation contracts.
- Deliver paired helper/package/entrypoint and managed lifecycle guidance in the
  shared runtime source slice. Source fixtures and publication checks pass; exact
  merged-generation installation and native enrollment remain separate rollout
  obligations. Preserve unrelated local edits and existing Dagger guidance.

## 2026-11-12 — Coordinator runtime and activation scope

- Consolidate compatible policy/installation source with lifecycle/native adapters;
  shared defaults remain off and existing schema-1 behavior remains unchanged.
- Record authorized target rollout, explicit credential delegation, protected
  default-branch workflow environment, native trigger qualification and reversible
  disable/recovery. No apply, secret copy, settings change or activation performed.

## 2026-11-11 — Reboot-interrupted repair (RRW-007G-R4)

- Correct INT-082 recovery when previously created replacements return as labelled
  plain shells. Journal a proven live-shell leaf hop, capture current source facts,
  reconcile cleanup and admit a fresh replacement-first generation. Preserve closed
  stopped leaves and interrupted idle/controller-stop checkpoints without replaying
  uncertain creation or editing published state. Retained large legacy state and
  completed-journal recovery remain covered.
- Private `retained_shell: true` intents distinguish shell-hop CAS/cleanup from
  active-client readiness. New PID proofs include validated Linux `boot_id` so
  PID/start-tick aliases across boots never confer old-process kill authority.
  Legacy forms remain readable; a matching boot-less live kill can independently
  admit a fresh R3 repair after whole-receipt backup, never a historical kill.
  Unsupported/ambiguous facts still refuse; older strict readers reject extended
  active forms. No new public inputs, bootstrap or binary pin changes.
- Initial Herdr source validation: 887 tests and 88 subtests; 38 stdlib qualification tests;
  affected Linux/Python 3.12 typing clean. Independent source/fixture reviews found
  no blocker. Native fixture adds app-observed core stop/start after interrupted
  and completed restore; source tests are not native execution, full VM reboot or
  Desktop GUI evidence. Existing actual fixture boot phases remain separate.
- Contract `d8f0709d`, initial runtime `0fd8bb8f`, legacy admission/native fixture
  `55761659`. Intended Final Push is draft branch
  `dbsctr/dotfiles_ai_distribution/RRW-007G-R4`, never main. Exact-head hosted
  native/full CI and completion results belong to the Cycle Record; final merge
  approval is separate. No live operations, timer changes, cleanup or waivers.
  Fork A owns pinning/live rollout. 007I remains preserved and paused. The separate
  lifecycle staged-deletion defect is not bundled into R4.
- Retain the first hosted native failure at the switch-to-TUI exit check, before
  new restart cases: fixture callers supplied rich session records to the strict
  PID-proof validator. Select complete original boot-bound client proofs before
  effects instead; do not relax production validation or omit client-exit checks.
  Fixture regressions cover missing/duplicate/malformed proof coverage. Fresh
  exact-head native/full CI remains required after this correction.
- The next native run passes retained R1/R2/R3 cases but stops before restart on
  live-inventory ownership. Source tracing identifies the fixture's original
  unlabelled import seed, which remained kept after its reference was replaced.
  Retire only that exact creation-proven seed after backup/document/process checks;
  account for every remaining live terminal against durable receipt/repair facts.
  Unknown live terminals still block fixture-wide stop; production rules unchanged.
- Operator-approved test-only CI correction: malformed activation reads may advance
  filesystem access time. Compare exact bytes/link target and all identity/write
  metadata, including nanosecond mtime/ctime, without treating atime as a write.
  Runtime activation/refusal behavior is unchanged; retained hosted failure remains
  evidence and fresh full CI is required. No validation bypass or waiver.

## 2026-11-11 — Qualify Linux native-artifact summaries

- Move only the `test` artifact-summary job to pinned `ubuntu-24.04`; keep native
  macOS workers, every runtime/Worktrunk lane, four partitions, action pins,
  permissions, check names, timeouts and the fail-closed verifier unchanged.
  Exercise the existing verifier suite on Linux before current native artifacts
  are accepted. Native Worktrunk integration fixtures remain on the workers.
- Local validation: an intended runner-policy regression fails before the fix;
  104 affected/publication cases pass with no skips. The changed test file passes
  configured ty and Python compilation. All eight retained PR #305 artifacts
  match native digests/source authority; the unchanged verifier preserves each
  lane's 7,049 tests, 41 skips and 232 passed subtests.
- Native baseline run `43040118499`: summaries wait 22m05s and 41m01s after the
  last worker, execute for 16/18 seconds and spend 3 seconds in verification.
  The final tail is 41m19s. This single observation is not a measured saving,
  configured account limit or comparable post-change result. Linux runtime
  qualification and current-head full CI remain required before merge.
- Cycle `CI-LINUX-SUMMARY-001` owns source-only draft delivery and actual native
  evidence. Design `9905f8e7`, implementation `dde7a79e`; remaining Gate Commits
  and Final Push are recorded privately. No gate exception, local deployment,
  queue policy, Dagger authority, partition or shared-helper change. Revert this
  bounded workflow/test slice to restore summary placement.

## 2026-11-11 — Coordinator rollout Discovery

- Specify default-off compatible installation, one policy owner, separately qualified hosted credentials, disable/recovery and the personal coordinated-delivery journey. No managed installation, enrollment or runtime activation is performed.

## 2026-11-11 — Preserve ASVS main during Python qualification

- Reconcile accepted ASVS documentation and source without changing the thirteen
  Python requirements, runtime ownership, deployed pins or support floor.
- Keep main's stronger Forgejo cleanup contract and its full transport tests,
  the observed Python 3.15 help oracle and the stderr producer lifetime repair.
- Source-contract and oldest/newest transport checks pass after reconciliation.
  Fresh combined-source hosted qualification remains required before protected
  merge of PR #276; execution and delivery outcomes remain in the Cycle Record.

## 2026-11-11 — Stabilize the stderr-limit qualification fixture

- Hold the fixture's producer alive after flushing its output so the log-bound
  check exercises termination of a live child instead of racing its natural exit.
- Retain the expected `log_limit` error, the on-disk byte limit and production
  cleanup behavior. Preserve the observed Python 3.14/3.15 CI failures; focused
  oldest/newest regressions and fresh hosted qualification remain required.

## 2026-11-10 — Preserve Herdr recovery during Python qualification

- Incorporate protected-main PR #303's app-connected Herdr recovery and its
  README addition while preserving all thirteen PY-08 requirements, runtime
  ownership, support floor and qualification targets.
- Retain upstream recovery code and tests exactly. Existing Herdr contract,
  runtime matrix and publication checks pass after reconciliation. The Python
  workflow, root metadata, frozen lock, helper and help oracles are unchanged
  by this merge; their earlier source results remain retained.
- Qualify the combined source through fresh oldest/newest affected regressions
  and exact-source hosted CI. The approved switch preserves obsolete results,
  uses normal PR supersession and ends only the obsolete owned manual matrix
  before requesting its replacement. Retry limits and required gates remain.
- Actual qualification, Gate Commits and delivery outcomes belong to the Cycle
  Record. Intended Final Push remains the recorded feature branch and draft
  PR #276, followed by ordinary protected merge. No runtime activation or gate
  exception is selected.

## 2026-11-11 — ASVS current-main refresh

- Reconcile accepted rebased-completion bookkeeping from main while preserving
  the reviewed ASVS/toolkit package and the imported lifecycle implementation.
  Add explicit non-null guards to two imported test helpers for type safety;
  report unavailable native process inspection after verifying safe retention.
- Combined ASVS and delivery regression checks validate the integration. No new
  deployment, dependency or gate exception. Follow-up `ASVS-INTEGRATE-002` targets
  the same feature branch and PR #305; native current-head CI and the final merge
  remain verified separately in private evidence.

## 2026-11-11 — ASVS PR base reconciliation

- Reconcile the accepted Herdr recovery changes from current main into the ASVS
  feature branch, retaining both documentation entries. ASVS/toolkit bundles and
  upstream Herdr implementation remain byte-identical to their reviewed sources.
- Combined validation: 850 tests and 68 subtests pass; one existing native
  capability test is skipped. Independent integration review found no blocker.
  No live Herdr rollout, dependency change, CI-policy change or gate exception.
  Follow-up cycle `ASVS-INTEGRATE-001` delivers through the same `feat/asvs-review`
  branch and PR #305; native current-base CI and final merge remain separately
  verified in private evidence.

## 2026-11-10 — Scoped ASVS review specialist

- Add the pinned, portable interactive `asvs-review` adaptation through the
  existing security-toolkit router. Keep one coordinator, current activation
  policy, selected chapter loading and explicit coverage limits; CI integration
  remains outside this delivery.
- Preserve all 345 official requirement IDs, levels and texts, correct stale
  upstream source links to the immutable OWASP release, and retain full MIT and
  CC-BY-SA terms. Complete resources and reversible patches join the existing
  source inventory. The entrypoint is 2,340 bytes; its lazy workflow is 9,101.
- Scoped validation: 125 tests pass and one existing native capability test is
  skipped; the new reference/resource tests and original creator validators pass.
  Independent static review and three synthetic review cases found no blocker;
  these are not production detection or compliance evidence. Managed shared-file
  deployment and actual delivery receipts belong to the private Cycle Record.
  Gate history starts `afec9f81`; intended Final Push is `feat/asvs-review` and a
  draft PR into protected `main`. No gate exceptions or new runtime dependencies.

## 2026-11-10 — App-connected restore ordering (RRW-007G-R3)

- Repair INT-082 under #524: new repairs create/verify a live client, CAS its owned
  leaf, then stop only the proven old shell. Publish per leaf and retain durable
  create/CAS/cleanup intents. Original ownership/process/exit, duplicate and shared
  backend guards remain; native address-only kills are not atomic conditional kills.
- Reconcile a gone legacy pending-run leaf only with no live or finished matching
  terminal/client; preserve closure and continue remaining repairs without replay.
  Reuse proven earlier unbound clients. Explicit selected-core `recover` dispatches
  native receipt recovery even with a complete switch journal, retaining its history.
- Private repair `source`/`create_id`, generation ownership labels and per-leaf
  CAS/rebound proofs prevent finished history from aliasing a new create. Legacy
  schema-1/2 receipts remain readable; unsupported extended active forms refuse on
  older adapters. Post-CAS raw document/version drift conservatively retains intent.
- Local affected validation: 924 tests and 68 subtests pass; affected Linux/Python
  3.12 typing and stdlib qualification checks pass. Independent source reviews found
  no remaining blocker. Native fixture adds a concurrent finish-event pane pruner,
  native canary, deterministic pre-kill oracle and installed-CLI retained mixed-state
  recovery. The ordering case instruments installed Native/Controller; later CLI
  calls prove uninstrumented idempotence. No actual Desktop GUI execution is claimed.
- Contract `1bc2e5af`, implementation `5645b0f3`, history guard `ba6b8fdb`, native
  fixture `30a5b01b`; intended Final Push is draft branch
  `dbsctr/dotfiles_ai_distribution/RRW-007G-R3`, never main. Exact-head native/full CI
  and completion evidence belong to the Cycle Record; merge needs separate approval.
  No new inputs, pin/bootstrap changes, live operations, timer changes or waivers.
  Fork A owns pins/live recovery; 007I work is preserved and paused until R3 delivery.

## 2026-11-10 — Reconcile Python qualification with current main

- Preserve the approved Python runtime qualification alongside current main's
  runtime-owner documentation, lifecycle commands, skill activation and remote
  runtime changes. All thirteen PY-08 requirements and the root support floor,
  PR/main selection and weekly/manual Python 3.15 target remain intact.
- The combined source passed 185 focused tests and 65 subtests on each of Python
  3.12 and 3.15. The remaining Codex lock fixture also passed on both runtimes
  after isolating its synthetic Git commit from host signing configuration.
  Retain the earlier timeout and environment failure as historical evidence.
- Preserve current-main Python 3.12–3.14 help oracles; observe the combined
  helper's actual Python 3.15 output before binding its oracle and helper hash.
  Existing deployed runtime pins remain owned by their respective installers.
- Fresh hosted qualification remains required before ordinary protected merge
  of PR #276. Candidate publication targets only the recorded feature branch;
  it is not Final Push, runtime deployment or a gate exception.

## 2026-11-09 — Remote profile follow-ups (RRW-007H)

- Add per-user `opencode.tab_bar_mode` for managed Mac/remote CLI `tabs.mode`:
  explicit auto/on/off owns only that key; empty preserves existing local tabs.
  Invalid mode/type or non-object managed tabs refuse without overwriting.
- New activation snapshots bind semantic policy, native version and filesystem
  identity. Legacy continuity requires one validated equivalent-policy preimage;
  source-only updates/rollbacks preserve activation bytes and inode. Real drift,
  unsafe files and unsupported schemas still refuse. Full policy provenance and
  integrity remain source-bound. Existing policy consumers accept the metadata
  without treating it as permission; the smoke no longer rewrites activation.
- Both wrapper branches stop parsing at a true `--` and skip automatic `--auto`
  injection, retaining option values, empty arguments and shared-service routing.
- Local affected validation: 606 tests and 3 subtests pass; 4 explicitly selected
  native-binary tests are skipped locally, not claimed passed. Helper/new tests
  are type-clean; existing CLI (91) and native V2 fixture (15) diagnostics are
  unchanged from the retained base. Independent source reviews found no blocker.
  Refresh the performance fixture's exact helper hash without changing workload
  or runtime/help expectations; benchmark smoke and performance regressions pass.
- Native/disposable qualification passed `532b4e1f`: RHEL source-only upgrade and
  rollback preserve activation, shared OpenCode boot succeeds, and Herdr recovery,
  adoption, held-turn transfer and both boot phases pass. Final-head full-suite
  and lifecycle evidence belong to the Cycle Record. Earlier failures remain
  retained; no live deployment, gate waiver or full-file typing pass is implied.
- Gate history begins `79f5d2d`; intended Final Push is
  `dbsctr/dotfiles_ai_distribution/RRW-007H` and a draft PR, never main. Bootstrap
  and pins unchanged. Fork A owns setup preference, pins and rollout; 007I editor
  recovery stays separate. Pre-support helper rollback still needs explicit review.
## 2026-11-10 — Desktop ownership and ID compatibility (RRW-007G-R2)

- Correct INT-082 ownership matching at every shared matcher and two raw-label
  guards: ignore app display metadata, compare the complete `remote-herdr-*`
  namespace exactly. Keep required owner/pane, session compatibility, malformed
  record refusal and duplicate-creation guards. Private receipts remain intact.
- Separate space, tab and all-tree-node ID namespaces. Permit app tab/root reuse
  and one-child rows, but still refuse missing/duplicate same-kind IDs across
  spaces/tabs, branch/leaf aliasing, duplicate terminal/session and unsafe bounds.
  Preserve raw documents and leaf-only CAS.
- Synthetic retained-journal recovery covers mixed live/repair clients and both
  R1 interruption points. Disposable native qualification adds actual public
  `terminal.label` effects and three fixture-authored app-shaped tabs, then uses
  installed `recover` against genuine controller-written `restore_pending`.
  Fixture documents do not claim actual Desktop UI producer execution.
- Local affected validation: 775 tests and 55 subtests pass; affected Linux/Python
  3.12 typing is clean. Independent source reviews found no blocker. Hosted/native
  and full-suite evidence belongs to the Cycle Record; no live recovery, hand-edited
  journals, timeout relaxation or gate exception is implied.
- Contract `b925d036`, implementation `13ae0c56`, fixture `579f1000`; intended Final
  Push is draft branch `dbsctr/dotfiles_ai_distribution/RRW-007G-R2`, never main.
  Separate exact-head merge approval is required. Bootstrap, binary pins, inputs
  and receipt/manifest schemas unchanged. Fork A owns pins/live recovery; 007H
  builds on this hotfix with fresh qualification, and 007I remains separate.

## 2026-11-09 — Pending kept-shell recovery (RRW-007G-R1)

- Repair INT-082 current-document kill reconciliation: ignore display-only churn,
  finish a proven original live-shell kill or observe its completed outcome without
  another kill. Preserve ownership, PID/start-time, actual argv/directory, native
  launch identity, exit, desired-session absence and raw-document/version guards.
  Identity/layout changes retain the intent and refuse with fixed field labels.
- New private kill intents optionally capture bounded identity facts; legacy
  intents remain readable under their original proofs without invented historical
  argv. No new CLI/configuration inputs, bootstrap change or binary pin change.
  Older adapters refuse unsupported extended intents; never hand-edit journals.
- Local affected validation: 719 tests and 55 subtests pass; affected Linux/Python
  3.12 typing is clean. Independent source reviews found no remaining blocker.
  Hosted fixtures exercise real native-kept shells, legacy pre-effect interruption
  and lost successful kill replies, then resume through the installed CLI while
  preserving backend identity, other clients and independent leaf-only expectations.
  Hosted/native/full-suite results remain separate Cycle Record evidence, not a
  live deployment claim. No gate exceptions or timeout relaxations.
- Gate history begins `4ecc381c`, implementation `a60663c4`, hosted fixture
  `60644736`; intended Final Push is the draft branch
  `dbsctr/dotfiles_ai_distribution/RRW-007G-R1`, never main. Merge needs separate
  exact-head approval. Fork A owns pins and live recovery; 007H reconciliation and
  007I editor recovery remain separate. Native kill is address-only; repeated
  observations narrow races but do not promise an atomic conditional kill.

## 2026-11-09 — Restore current desktop bindings (RRW-007G)

- Adopt the selected core's current document, retire closed/finished views and
  adopt later proven exact-session clients. Schema 2 separates stable leaf identity
  and observed labels from display positions; repair uses owned-leaf-only CAS and
  preserves opaque desktop metadata. Existing schema-1 migration recovery remains.
- Retain durable kill/create/CAS intent, private backups, actual argv/PID/start-time,
  directory and duplicate proofs. Completed controller stops retain their bindings;
  user closures do not. Presentation/status updates are not process identities.
- Normalize unnamed TUI views through persisted public IDs and nullable naming
  provenance without rewriting explicit names. Retry only complete read-only
  process inventories after transient disappearance, at most five seconds/26 attempts.
- Native qualification passed implementation head `46a7347e`, including retained
  recovery, held-turn transfer, desktop edits and closures, three later exact
  clients, same-journal completion, idempotence, restart/stop and both runtime boots.
  All 17 applicable checks passed that implementation head. Source regressions
  cover ownership/races, uncertain replies and multi-pane crash recovery;
  646 affected tests, 55 subtests and Linux/Python 3.12 typing pass. Final-head CI and
  lifecycle evidence belong to the Cycle Record; no failed evidence is waived.
- Edited legacy-v1 receipts with unresolved old mutation intents remain strict
  refusals. No new keys/inputs, bootstrap change, core pin change or live deployment.
  Fork A owns reviewed rollout/recovery. RRW-007H config/activation/wrapper fixes
  and RRW-007I editor recovery remain separate.
- Gate history starts at `24f87004`; intended Final Push targets
  `dbsctr/dotfiles_ai_distribution/RRW-007G` and draft PR #299, never main.

## 2026-11-08 — Recover retained plain-shell switches (RRW-007F-R1)

- Core 0.1.18 omits empty label values. Emit no shell session label and match its
  omitted/legacy-empty forms consistently across ownership and recovery checks.
  Exact owner/pane, agent session, program, directory and duplicate proofs remain.
- Source regression recovers a retained one-shell receipt with no manifest into
  64 panes (10 shells, 54 exact sessions), reusing that shell and creating only 63
  terminals. Legacy uncertain-create intents also reconcile without duplication.
  Native qualification now includes a shell pane and generates the old failure
  through controller writes before invoking the unmodified CLI's `recover`.
- Admit TUI's native argument-free `/bin/sh` default in capture/pre-stop proof.
  Command-bearing shells, flags, aliases and other executable paths still refuse;
  core shell policy stays unchanged.
- Native lifecycle qualification passed `dea82203`, including genuine retained
  shell recovery through the installed CLI, held-turn preservation, bidirectional
  switching, restart/explicit-stop recovery and both runtime boot phases. Final
  documentation-head qualification remains recorded in the Cycle Record; no
  failed or mixed-attempt CI evidence is waived.
- Scoped validation: 520 tests, 55 subtests and Linux/Python 3.12 typing pass.
  Exact-head hosted/native qualification and completion evidence belong to the
  Cycle Record; no live recovery or gate exception is claimed. Gate history starts
  at `c1da3b7b`; intended Final Push is
  `dbsctr/dotfiles_ai_distribution/RRW-007F-R1` and a draft PR, never main.
- Bootstrap and core 0.1.18 pin unchanged. Fork A retains pinning and live recovery.
  INT-082 daily-layout adoption, unnamed labels, diagnostics and editor repair
  remain separate follow-up work, not completed by this hotfix.

## 2026-11-08 — Selected remote Herdr runtime (RRW-007F)

- Add foundation-owned, archive/binary-verified core 0.1.18 installation and
  explicit core/TUI selection, selected-only boot restore and guarded switches.
  Private receipts preserve layout, exact sessions and interrupted work; unknown
  programs, unexplained target edits and unproven source exit block activation.
- All 19 hosted checks passed `24de7482`, including full-suite partitions,
  native bidirectional/held-turn transfer, interruption and core restart/stop
  recovery, both runtime boot phases, F01 boot and RHEL userland smoke. The
  kept-spawn wait covers the native 60-second backoff; TUI stop rechecks actual
  programs after durable intent. Final-head evidence stays in the Cycle Record.
- Gate history includes `d2d1be01` and `24de7482`. Intended Final Push targets
  `dbsctr/dotfiles_ai_distribution/RRW-007F`, draft PR #297, not main. No gate
  exception, bootstrap change or live deployment; Fork A retains desktop adoption,
  version coordination and combined rollout of 007B/007E/007F after approved merge.

## 2026-11-07 — Initial remote default activation (RRW-007E)

- Explicit remote apply initializes missing activation for the exact home-backed
  default with native bindings and private no-replace publication. Existing or
  stale activation is never refreshed. Preview/snapshot remain read-only.
- Race/private-file/binding regressions, native UBI apply/switch/reapply and
  separate lingering-user F01 boot proof pass the implementation head, along
  with all 18 hosted checks including eight full-suite partitions. Final-head
  requalification and actual Final Push remain recorded in the cycle.
- No new default setup flag, live rollout or bootstrap change. Existing/stale
  activation is never refreshed, including source-revision-only binding changes.

## 2026-11-06 — Remote shared-service boot startup (RRW-F01)

- Add a remote-only systemd user unit for foreground native shared OpenCode on
  loopback, enabled under default.target with bounded restart-on-failure.
- Preserve healthy managed or pre-existing native services during reapply.
  Host lingering stays with Fork A; native private state and wrapper version/
  authentication checks stay unchanged. Actual disposable boot proof and hosted
  results remain in the cycle; live rollout is separately approved.

## 2026-11-06 — Native mise lock bytes (RRW-F04)

- Match native mise's generated header and terminating-newline format without
  changing any Python pin or artifact identity. Native serialization no longer
  introduces known formatting-only drift against chezmoi's managed bytes.
- Add disposable non-forced chezmoi convergence regressions and explicit UBI
  native-lock/second-apply checks after enabled Prefect installation. No live
  lock reset, force-apply, provider access or bootstrap change is performed.

## 2026-11-06 — Repository Python version files (RRW-F05)

- Enable Python idiomatic version-file discovery in remote global mise settings.
  Repository `.python-version` selections override the global baseline in normal
  shells; mise still installs interpreters and uv never downloads them.
- Extend UBI qualification with a repository Python 3.14 selection and unchanged
  isolated foundation Python 3.13.18/lock. Global pins and project trust do not
  change. Delivered with RRW-F04; live rollout stays separately approved.

## 2026-11-06 — Remote Worktrunk policy (RRW-F03)

- Include private remote workflow-policy rendering from workspace data without
  managing activation. Recognize the exact Linux home worktree root and bind
  native findmnt identity; null UUID is permitted only for that owned-home root,
  never for configured external roots.
- Document separate owner snapshot review/0600 activation and add native UBI
  refusal/allocation/reapply qualification. Preserve hooks, namespace and existing
  work; no live activation, pane migration or bootstrap change is performed.

## 2026-11-06 — Shared remote mise toolchain (RRW-007C)

- Added remote-only global mise config/lock and pinned Python 3.13.18 when
  Prefect MCP is enabled, using the native mise owner with a reviewed artifact
  checksum. The host no longer provisions this optional interpreter.
- Put mise shims on shell/install/integrity paths without overriding repository
  Python selection. Keep the adapter's frozen uv lock and no-interpreter-download
  policy; disabling preserves installed interpreters and environments.
- Order locked mise installation after bootstrap tools and before Prefect;
  reapply uses native cached installs. Local and UBI evidence belongs to the
  cycle, not a claim of live RHEL acceptance or provider authentication.

## 2026-11-06 — Preserve Codex first-launch state (RRW-007A-R1)

- Preserve native `tui` and `notice` tables during verified Codex projection
  upgrades, including first-launch screen-reader detection. Version-2 private
  manifests separate managed-setting fingerprints from complete file digests;
  ambiguous legacy state and edits to owned settings still refuse.
- Keep exact config/manifest preimages, validate complete journal metadata before
  publication, and recover both legacy and new transactions. Existing explicit
  hooks-only reconciliation remains opt-in. Older projectors cannot consume the
  new manifest; backward migration needs separate review rather than reset.
- Added disposable legacy-upgrade, native-state, managed-edit, preimage and
  interrupted-recovery regressions, including UBI qualification. Actual gate and
  hosted results remain in the cycle; no owner config or live rollout is changed.

## 2026-11-05 — RRW-007A foundation personalisation

- Added pinned checksum-verified user-local mise and GitHub CLI, with installed
  binary integrity checks. Enabled Prefect MCP adds pinned uv; the host setup
  owner supplies Python 3.13 and the existing frozen/no-download runtime remains.
- Foundation apply/integrity use effective per-user data for supported opt-ins;
  remote source rendering rejects knowledge_store, Hermes and R&D enablement.
  Documented machine-readable supported flags and the exact setup TOML keys.
- Exposed the existing Worktrunk root setting without changing hashed layout or
  storage checks. Added shared Bash drop-ins and remote Herdr skill, native
  OpenCode integration and agent restore. No GUI applications or provider login.
- Local checks, UBI qualification and delivery identities belong to the cycle
  record; no live RHEL, owner-overlay or colleague acceptance is claimed here.

## 2026-11-04 — Global activation integration

- Reconciled the published activation change with the accepted RHEL runtime.
  Preserved both change histories and their owners; activation policy and review
  protections remain unchanged. Combined affected-scope evidence is retained in
  the successor integration Cycle Record. Intended Final Push updates the same
  feature branch and PR #286; local adoption follows the guarded main merge.

## 2026-11-04 — Shared global skill activation

- Replaced independent global prompts with one activation-policy template for
  OpenCode and Codex. Skills require conversation-scoped operator activation;
  Caveman Commit remains automatic. Activated DBSCTR owns specialist routing,
  Caveman/Ponytail guidance, lifecycle rules and private-evidence policy.
- Imported the selected canonical Caveman, Caveman Commit and Ponytail bundles
  with immutable provenance and original MIT licenses. Removed the managed
  Ponytail prompt injector while preserving unrelated plugin configuration.
- Source validation passed 259 affected tests with five opt-in native checks
  unselected. Changed typing checks pass; 22 diagnostics in two existing native
  fixtures match their unchanged baselines. Independent activation review passed after
  clarifying that skill activation grants no publication authority.
- Fresh Codex and OpenCode native processes discovered the five selected skills
  and loaded the same global policy. Loopback-only synthetic responses qualify
  discovery/loading, not universal model compliance or provider behavior.
- No Gate Exception or review-policy change. Gate Commit `b981e20f` implements
  the contract from `2bdf3347`. Intended Final Push is the recorded feature branch
  and draft PR into `main`; authorized local adoption follows merge with private
  preimages, native qualification and an idempotency check.

## 2026-11-04 — RRW-002R runtime reconciliation with accepted main

- Imported RRW-002's completed signed source unchanged as merge ancestry onto
  accepted main (external-merge completion, lineage recovery, partitioned CI and
  supervised CI repairs). The merge was conflict-free; no runtime behavior, test
  assertion or timeout changed.
- Requalified the RHEL runtime and portable-distribution checks on the combined
  tree. Native hosted CI on the reconciled head, including the UBI runtime smoke,
  supplies integration and deployment qualification; results belong to the cycle
  record.
- PR #279's compatibility job failed in the pre-existing, load-sensitive Herdr
  resume-spacing test, which this slice does not touch; that failure is retained,
  not waived. This delivery supersedes #279, which remains retained.
- RHEL-host, owner/colleague acceptance and INT-021's merged revision remain
  unclaimed until merge and a separately approved rollout.

## 2026-11-03 — RRW-002 portable RHEL successor source

- Replaced CentOS userland CI with UBI 10, removed remote-client alternate-host
  settings and Tailscale prerequisites, and kept remote Atuin local-only without
  enrolling its server. Unrelated macOS/Fedora behavior and private history/auth
  state retain their owners.
- Preserved the stronger PY-01 first-clone admission repair merged on `main`,
  including retry-safe cleanup and negative tests, while adding remote migration
  and preservation regressions. Gate Commits include `16bc409a`, `fe729a8a`, and
  reconciliation `76c8f631`.
- Native x86_64 UBI run `41705268407` passed 22 offline bootstrap checks and full
  install/readiness/reapply/retry/update/rollback smoke. Focused post-conflict
  bootstrap/publication checks passed (58); runtime/portable/instruction checks
  also passed. Earlier failed/unavailable attempts are retained, not waived.
- Operator-approved early qualification draft is PR #279, not Final Push or a
  live deployment. Full hosted CI and final cycle delivery remain separately
  recorded; RHEL-host, owner/colleague acceptance and INT-021's merged revision
  are not claimed. No Gate Exception or provider login was performed.

## 2026-11-03 — Preserve partitioned Python qualification

- Preserved merged-main lineage recovery and four-partition full-suite execution
  while admitting standard CPython 3.15 in both worker and aggregate matrices
  and the existing receipt identity boundary. Retained Python 3.14 PR/main,
  the Python 3.12 floor, frozen root/PATH interpreter checks and runtime pins.
- Reproduced the 3.15 identity rejection before correction. The focused runtime,
  partition, receipt and lifecycle checks passed 161 tests on each of Python
  3.12 and 3.15. Preserved upstream 3.12–3.14 help oracles and bound the 3.15
  oracle only after observing the combined helper's actual output.
- Fresh candidate qualification uses the repository's worker receipts and
  aggregates across all seven logical lanes. Hosted completion and ordinary
  protected merge remain pending; earlier source results remain historical.

## 2026-11-03 — Preserve external completion during runtime qualification

- Combined protected-main external-completion and lifecycle-validation changes
  with the bounded Forgejo cleanup. Preserved the Codex fixture correction,
  approved thirteen requirements, root metadata, support floor and runtime pins.
- Qualified the combined helper with actual CLI smoke/profile workloads on
  Python 3.12–3.15: 96 complete records and 64 profiles. Preserved upstream
  3.12–3.14 help oracles and observed the new 3.15.0 help output before updating
  its oracle. This establishes output compatibility, with no performance claim.
- Earlier hosted results remain historical evidence. Fresh kernel evidence and
  exact-source full hosted qualification remain required before ordinary guarded
  merge; no gate exception or live activation is introduced.

## 2026-11-03 — Keep Codex lock fixture contended

- Replaced the fixture's early parent-side lock release with ownership through
  the hook invocation and assertions, followed by guaranteed release and close.
  Production behavior, all five assertions and the parent-side 4.5-second bound
  remain unchanged.
- Reproduced the early-release counterexample with real hooks, clocks and locks
  on Python 3.12 and 3.15. After correction, all 33 Codex tests and the same
  controlled startup case passed on each runtime. This establishes a fixture
  correction, not the cause of a particular hosted timing overrun.
- Preserved runtime pins, protected-main inputs and qualified benchmark oracles.
  Fresh exact-source hosted matrix and PR qualification remain required before
  final delivery; no live activation or gate exception is introduced.

## 2026-11-03 — Bound Forgejo transport cleanup

- Preserved the existing sanitized transport error when an exited child is
  reaped and its original process group is confirmed absent. Cleanup now bounds
  reaping, attempts every owned stream close, and fails safely if group absence
  or resource cleanup cannot be established. Existing group termination after
  leader exit and credential isolation remain intact.
- Reproduced the real exited-child permission race on Python 3.15 and 3.12;
  retained intentional red evidence and passed all 26 transport tests and
  65 subtests on both runtimes. Added negative coverage for surviving or
  unverifiable groups, reap timeout and stream-close failure.
- Requalified the reviewed helper with actual CLI smoke/profile workloads on
  Python 3.12–3.15 before updating its benchmark digest: 96 complete records and
  64 profiles, with every prior help oracle unchanged. This is compatibility
  evidence, with no performance improvement claim. Fresh affected local gates
  and exact-source hosted qualification remain required before guarded merge.

## 2026-11-03 — Refresh reconciled runtime qualification

- Preserved the actual protected-main metadata, resolved test dependencies and
  benchmark helper identity while retaining the Python 3.15 help oracle. Root
  support remains Python 3.12+, and isolated runtime pins and owners are unchanged.
- Refreshed Initiative authority for the reconciled source without changing its
  thirteen requirements or gate applicability. Earlier failures, incomplete runs
  and preparation results remain historical evidence.
- Qualification uses fresh local oldest/newest regressions, publication checks,
  PM's selected three-file ty analysis and property tests. Exact-source full
  weekly/manual and PR jobs remain mandatory Review/Integrate authorities before
  ordinary guarded merge. This is source delivery, with no live installation,
  deployment, restart or gate exception.

## 2026-11-03 — Prepare post-PM Python qualification authority

- Reconciled the verified protected-main delivery of PY-01, PY-02 and PM policy
  boundaries. The actual merged root metadata and lock remain byte-for-byte
  unchanged; PY-08 consumes their selected test/checker inputs rather than
  restoring its historical dependency baseline.
- Clarified the existing qualification feature: PY-08 selects no checker or
  dependency migration, while PM's scoped ty and Hypothesis authorities remain
  binding. Earlier local results remain historical evidence. No new manifest
  requirement, runtime-floor change, isolated pin change or gate exception is
  introduced.
- Retained the updated benchmark helper digest together with the qualified
  Python 3.15 help oracle and every earlier fixture input. Current-source
  qualification still requires fresh authority, local gates and the full hosted
  matrix before final delivery; this preparation does not claim those outcomes.

## 2026-11-03 — Isolate synthetic fetch interpreter

- Removed an accidental host-interpreter permission dependency from synthetic
  Forgejo fetch tests. The fixture now validates an owned executable while the
  production owner/mode guard and real credential-child interpreter stay intact.
  Both injected failure branches must still reach the mocked fetch exactly once;
  a failed assertion includes the already-sanitized error category.
- Reproduced both failing subcases with an existing group-writable framework
  Python. After correction, all 22 transport tests passed on Python 3.12, both
  existing 3.13 environments and 3.15; the real unsafe-mode executable remains
  denied. Exact hosted runner permissions were not logged, so that local cause
  is a demonstrated fixture dependency rather than a proven hosted diagnosis.
- Preserved current main's sandbox deadline repair, opt-in performance tooling
  and remote-platform Discovery. Fresh combined-source hosted qualification
  remains required; previous failed CI evidence is retained.
- Qualified the new opt-in benchmark's help oracle on Python 3.15.0. Its exact
  output digest matches the retained 3.13/3.14 oracles; adding the observed entry
  preserves the smoke/profile assertions and all existing runtime entries.
- Historical local validation before PM reconciliation passed 325 tests and
  63 subtests, with one existing optional native skip. The approved authority refresh retains the
  merged documentation and all required gates; current-source hosted evidence
  is still required before qualification, completion and merge.

## 2026-11-02 — RRW-002 RHEL remote-user Discovery

- Defined the RHEL 10 x86_64 successor, IAP-only portable client, remote-only
  local Atuin history, UBI 10 disposable qualification and preservation contract.
  Existing macOS/Fedora Tailscale and sync behavior stays outside the migration.
- Kept immutable bootstrap interfaces, local-only authentication evidence and
  Yazi overlay ownership; linked the `rhel-remote-workspace` intent/slice IDs
  without importing private deployment identities into public documentation.
- This change is Discovery only. Source, workflows, local installations and
  remote homes remain unchanged. RHEL/UBI qualification, implementation, fresh
  coordinator receipt/preflight/approval and live user acceptance remain pending;
  no Gate Exception or completed rollout is claimed.
- Local Python 3.14 validation: existing remote runtime tests passed (37), and
  configured publication/instruction checks passed (93, one opt-in skip).
  Disposable fixture commits required a test-process-only signing override;
  repository commit signing remains enabled. These are source regressions,
  not UBI or RHEL operating evidence.

## 2026-11-01 — Python runtime policy and 3.15 CI candidate

- Added standard CPython 3.15 to weekly/manual full macOS validation. PR/main
  retain 3.14, the root floor remains 3.12, and every isolated runtime pin and
  installer owner stays unchanged. Root commands use the frozen lock and an
  explicit interpreter; root/child identity and lock evidence precede pytest.
- Replaced the removed module-loader API in the synthetic credential-child
  fixture while preserving isolation and secret-output assertions. Workflow
  regressions cover event-specific job sets and wrong/missing interpreters.
- Local source checks passed 94 tests with one optional native skip on both
  Python 3.12 and 3.15; all 22 transport tests passed on 3.15. Full exact-source
  hosted matrix and current PR checks remain required before Review/Integrate
  and completion; their actual results belong to the private Cycle Record.
- Real local runtime probes recorded Python 3.12.15 and 3.15.0 with matching
  PATH-selected children and one unchanged frozen-lock digest. These observed
  patch versions are evidence, not new deployment pins.
- Reconciled current main while retaining both changes’ documentation. Affected
  publication, lifecycle, transport, scheduler, JFrog and validation-storage tests
  pass on Python 3.15; hosted results remain bound to the exact tested revision.
- The canonical update runbook adds monthly owner review and urgent security
  intake, without a scheduler, automatic upgrade or live activation. No Gate
  Exception selected; the exact-approved sequence amendment preserves failures
  and permits candidate CI publication while Review/Integrate stays open.
- Gate Commits and actual push results remain in private cycle evidence. Intended
  Final Push: `feat/python-runtime-qualification`, draft PR into
  `Saltiola7/dotfiles-ai:main`. No installation, deployment or restart is selected.

## 2026-11-01 — Complete JFrog specialist setup

- Added all seven official Apache-2.0 skill roots at immutable revision
  `e555af53c3f5ead14fcafb009380e76d3ddf17d1`, with complete resources, exact
  original identities, license notices and reversible local adaptations.
- Compact native descriptions and the existing DBSCTR platform table select
  actual JFrog work. Full workflows stay lazy; configured Xray remains QA
  authority. Init retains manual invocation. Agent Guard guidance stays scoped
  to explicitly selected JFrog governance and native configuration owners.
- Corrected automatic login/install/config writes, generic MCP takeover,
  cached-package safety and version substitution, forced Kubernetes, scan
  bypass and hidden attestation failures in reachable guidance.
- Removed the optional credential-derived project-list cache after native
  CodeQL identified its fast password/token fingerprint. Compatibility cache
  exports now always miss/no-op; selected enumeration stays live. Three
  regressions fail against the original implementation and pass after repair;
  no scanner suppression, alert dismissal or gate exception is introduced.
  Recovery retains private preimages for comparison while keeping the cache off.
- Added default-off, missing-only JFrog CLI 2.129.0 installation with four
  reviewed asset hashes, isolated bounded version probes, atomic no-replace
  publication, existing-owner retention and cancellation/failure cleanup.
- 212 scoped tests pass with one opt-in native check skipped. Original creator,
  scoped pytest, provenance reconstruction, resource/import
  closure and script syntax are delivery authorities. Exact local skill/CLI
  deployment and native discovery evidence belong to `JFROG-SKILLS-001`;
  no live platform, plugin, hooks, authentication or MCP activation is implied.
  No gate exceptions are introduced. Final delivery targets a feature-branch
  draft PR and ordinary protected merge only after current-base CI passes.

## 2026-10-31 — Bounded sandbox command I/O (PY-05)

- Repaired blocked stdin by servicing input, stdout and stderr together under one
  monotonic execution deadline. Preserved the synchronous interface, caller
  deadlines, combined output bound, replacement decoding and safe error detail.
- Close owned pipes/selectors on success, partial acquisition, failure and
  interruption. Failed invocations attempt local process-group termination,
  direct-child fallback and reaping with one shared one-second cleanup allowance;
  original failure/interrupt remains primary. Remote guest effects stay uncertain
  for existing caller recovery, with no new retry or rollback authority.
- Retained the original failing watchdog regression and added real-pipe,
  partial-write, capacity, descendant, input-ownership, privacy and cleanup-fault
  coverage. Independent review hardened test-owned process cleanup as well.
- Existing native sandbox/caller and publication/instruction authorities provide
  scoped evidence. Exact interpreter versions, red/replacement checks and broad
  regression results remain in the private PY-05 Cycle Record; no typing/lint
  authority or new dependency was introduced.
- Source PR only; no managed apply, restart or live VM operation. No Gate
  Exceptions approved. Intended Final Push: recorded feature branch and draft PR
  into the protected base; actual outcome is recorded privately and reported
  separately. Live deployment/guest qualification remains separate work.

## 2026-10-31 — PY-06 refresh elapsed duration

- Corrected newly completed scheduler durations to whole monotonic elapsed
  seconds rounded down, including process launch, execution and timeout cleanup.
  Unix-millisecond timestamps, version-1 fields, counters, failure classes,
  single-flight behavior and lifecycle snapshot authority remain compatible.
- Added deterministic regression coverage for fractional boundaries, wall-clock
  changes, nonzero exit, spawn failure, timeout grace/escalation, interval
  boundaries, legacy-summary preservation and an actually running overlap.
  The original unit defect failed those regressions before the correction;
  failed and replacement evidence remains in the private Cycle Record.
- Validation: 109 scoped tests passed and one skipped on Python 3.13.16,
  including the configured publication and instruction authority.
- Scoped deployment applied only the managed wrapper, with scripts excluded;
  the second apply and destination verification passed. Installed bytes and mode
  match the tested source. The loaded job and saved summary bytes were unchanged;
  no real refresh was launched. A private preimage and isolated recovery fixture
  retain rollback evidence without restoring the old wrapper on the live host.
- Existing summaries remain verbatim until the next ordinary acquired run; their
  historical units cannot be established from version 1. A rollback accepts the
  same summary shape but resumes the old duration defect on subsequent runs.
- Method Revision 3.29; no Gate Exceptions. Gate Commits, scoped QA, deployment,
  operation and recovery evidence belong to the private PY-06 Cycle Record.
  Intended Final Push: feature branch and one draft PR into the configured
  `main`; actual push and pull-request results are recorded privately and
  reported separately.

## 2026-10-31 — Self-hosted Prefect inspection

- Added the complete official workflow skill as `prefect-operations`, with
  immutable origin, exact MIT notice and reversible self-hosted adaptations.
  DBSCTR's existing platform selection table owns its focused routing.
- Added an optional stdio adapter with twelve inspection tools, a pinned upstream
  factory, isolated frozen Python 3.13 runtime and hash-qualified build inputs.
  Patched compatible FastMCP/Logfire/OpenTelemetry dependencies replace advisory
  findings in the upstream lock; installed uv remains separately owned.
- Target selection and credentials stay private. Serving cannot resolve packages,
  inherit project dotenv settings, start an ephemeral API or expose experimental
  execution plans. Generation identity, dependency metadata, bounded subprocess
  lifetime, failure diagnostics and same-name client collisions are tested.
- OpenCode uses its existing native template/merger. Codex registration uses each
  independently bound native host; the managed CLI source remains hooks-only and
  keeps its existing explicit reconciliation protocol.
- Affected-scope validation: 245 tests and the original skill validator pass;
  one opt-in native check is skipped. OSV reports
  zero advisories for 149 resolved dependencies on the selected macOS ARM64 and
  Linux AMD64/ARM64 targets. Native deployment/protocol and protected CI evidence
  are recorded separately in the private `PREFECT-MCP-001` cycle. Installation,
  tool discovery, backend connectivity and workflow readiness are distinct claims.

## 2026-10-31 — PY-01 first-clone bootstrap repair

- Corrected absent-source admission with normal Git clone, exact detached commit
  selection and cleanup restricted to the newly reserved directory's verified
  identity. Existing dirty, legacy no-checkout, unsafe and wrong-origin sources
  remain preserved and refused.
- Reject annotated-tag object hashes before checkout/apply; full requested
  identity must identify the selected commit itself.
- Added real-Git offline failure/refusal/retry regressions and CentOS CI admission
  checks before the existing install/reapply smoke. Affected tests passed after
  reproducing both the first-clone and annotated-tag defects before their fixes.
  Full validation details remain in the private Cycle Record.
- Reused the existing Engineering Profile and Product Intent. No Gate Exceptions,
  runtime/dependency migration, live apply, service restart or remote rollout.
  The adjacent cross-revision retry-pin gap remains outside this bounded repair.
- Intended Final Push: feature branch and draft pull request into the configured
  protected base. The Cycle Record and final response record actual delivery.

## 2026-10-29 — Global Graphify source ownership

- Added one missing-only macOS ARM64 native uv recipe for Graphify 0.9.97 and
  its required extras. Healthy existing runtimes retain their owner/version;
  only the matching packaged OpenCode skill is refreshed from private sandboxed
  scratch, with prior skill preimages preserved outside discovery.
- Preserved adapter contracts while qualifying current cache generations,
  language-salted keys and native no-change provenance. Isolated Python imports,
  six-file publication, local-only DVC behavior and finalize rollback remain tested.
- Validation: 96 scoped tests passed, including genuine 0.9.97 adapter behavior,
  OpenCode 2.1.2 skill discovery, caller-module rejection, preserved-version
  fixtures and unchanged DKS pins. Native candidate parsing/import evidence also
  covers installed Python 3.13.1 and 3.14.9; no broader platform claim is made.
- The single update runbook covers actual uv ownership, preserved extras, active
  cycle pins and approved recovery. Direct requirements are not a full transitive
  hash lock. Host declaration removal and live activation remain separate slices.
- No live apply, upgrade, deletion, provider request or real-project graph rebuild.
  No Gate Exceptions approved. Gate Commits and retained failed/replacement evidence
  belong to the private `GRAPHIFY-GLOBAL-SOURCE` Cycle Record. Intended Final Push:
  feature branch and draft PR into `Saltiola7/dotfiles-ai:main`; actual delivery is
  recorded privately and reported separately.

## 2026-10-29 — Skill discovery and OSV data verification

- Verified all six installed shared skills with a fresh native catalog read and
  added bounded, pinned PyPI-only OSV cache provisioning and truthful snapshot
  status. npm remains unprovisioned pending a scope/size decision.
- Documented concrete deferred-source findings and remaining specialist gaps;
  setup validation does not claim repository audit coverage or subscriptions.


## 2026-10-28 — Portable security skills

- Added pinned Cloudflare, Trail of Bits variant methodology, Sentry CI/serialization review,
  and selected CodeGuard guidance, preserving licenses, source hashes and exact
  local patches. Added an offline integrity verifier and DBSCTR routing.
- Added explicit pinned local Semgrep CE/Gitleaks/OSV tool setup and safe version
  probes; subscription profiles remain disabled and OSV databases are pending.
- Scoped integrity/render/idempotency and instruction checks qualify setup;
  live installation, discovery and gate evidence remain in the private Cycle
  Record. Deferred unsafe/overlapping or runtime-dependent packs explicitly.
- Local branch delivery only for this request; no push, publication, repository
  audit, provider recovery or credential/permission changes.


## 2026-10-24 — Optional Cline Desktop, CLI and Vertex

- Added independent default-off Desktop and CLI installation switches. Homebrew
  owns the macOS `cline-app` cask; new npm CLI installations select 3.0.73.
  Reapply preserves existing installations and does not uninstall disabled tools.
- Added optional Vertex Claude launchers using the existing isolated ADC renewed
  by `vertex-reauth`. Sonnet 5.5 is the configurable default; a dedicated native
  profile and loopback Hub preserve default Cline state and keep credential
  environment changes local to the launched process. Native provider merges
  validate the reviewed schema and retain private preimages.
- Validation: 140 scoped tests passed on Python 3.14, including installer failure,
  flag/platform, schema, privacy, environment and reapply scenarios. Publication
  and runbook-link checks passed. Independent review found and resolved shared-Hub,
  path-override and native-schema issues. No Gate Exceptions were approved.
- Qualified one selected macOS installation: Desktop 0.0.48, npm CLI 3.0.73,
  native signature and Gatekeeper checks, valid existing ADC, exact-target apply,
  drift-free rendering, and a running isolated Hub with the expected credential
  path/profile/port. Default native state remained unchanged. Legacy package and
  local configuration preimages are retained privately. No paid inference request,
  default-profile migration, fleet activation or unrelated service restart ran.
- Gate Commits cover Domain, Behavior, Spec, Contract, implementation and
  Refactor; the private Cycle Record retains exact commits, failures, replacement
  evidence and deployment receipts. Intended Final Push: feature branch and draft
  pull request into the configured protected `main`; actual delivery belongs to
  that record and the final response.

## 2026-10-22 — JavaScript security dependency refresh

- Updated CI dependencies to Node 26.12.1, Bun 1.4.4 and the OpenCode 1.19.4
  compatibility fixture; checkout and setup actions use Node 24. Action runtimes
  remain runner-owned, independently of the Node test pin.
- Updated disabled Chrome DevTools MCP to 1.12.0; Playwright MCP remains 0.0.83.
  Native OpenCode installation and running-service updates remain separate.
- Validation: 96 affected tests passed, three optional checks skipped; host Bun
  1.4.4 passed its Homebrew test. Targeted configuration preview changes only the
  Chrome DevTools command. Actual deployment evidence is retained privately;
  no service restart or vendor-bundled Node replacement is included.

## 2026-10-22 — WORKTRUNK-081 source

- Added exact macOS 0.81.0 compatibility while retaining 0.80.0 and Linux's
  existing pin. Snapshots bind the observed native version; unsupported version
  diagnostics are bounded. Matching activation is still required after an update.
- Corrected detached-worktree pre-switch destination fallback for 0.81.0.
  Native template allocation remains default; custom paths require explicit
  operator handling and are excluded from automatic managed agent commands.
- Added native Homebrew pin verification, missing-prerequisite refusal and
  non-upgrading bundle reapply; updated the Worktrunk update/recovery runbook and
  checksum-pinned two-version CI coverage. Independent source review prompted the
  missing-prerequisite guard; follow-up review confirmed that correction.
- Validation includes failing-first platform/version fixtures, native policy and
  reservation tests on both versions, detached-navigation regression, isolated
  Homebrew command fixtures, and V2 native configuration parsing. Final scoped
  results, retained failed evidence and Gate Commits belong to the Cycle Record.
- No live Homebrew pin/apply, workflow reactivation, guest change, restart or
  production removal. Broader dependency inventory/skill and host activation
  remain separate slices. No Gate Exceptions approved. Intended delivery:
  feature branch and draft PR into `Saltiola7/dotfiles-ai:main`.

## 2026-10-22 — DEPENDENCY-MAINTENANCE source

- Added portable `dotfiles-ai-update` instructions and native UI metadata, using
  `docs/UPDATES.md` as the single owner/procedure inventory. Check requests remain
  read-only; explicit updates use existing installer owners and exact deployment
  approval. Source resolution supports invocation from another project.
- Reviewed declared manifests, installers, runtime/model locks, CI, plugins and
  optional services. Expanded missing MCP/SDK/model, PostgreSQL build, reranker
  lock, headless Codex and platform-prerequisite ownership. Documented interpreter
  selection, unlocked transitive inputs and host/guest pin distinctions.
- Bounded host version/health observations remain private. Unavailable guest,
  process-visibility, model and service checks are not reported as healthy. The
  separate Worktrunk source repair does not establish live activation here.
- Validation: original skill creator validator, isolated exact-bundle render and
  second apply, local-reference checks, publication/instruction checks and
  independent check/update scenario review. The Cycle Record owns final evidence,
  retained failures and Gate Commits. No Gate Exceptions approved.
- No live skill install, dependency update, authentication, restart or fleet
  operation. Intended delivery: feature branch and draft PR into
  `Saltiola7/dotfiles-ai:main`; installation remains separately approved.

## 2026-10-21 — Shared Leadership Reporting and Creator Discovery

- Added the reusable leadership accomplishment workflow and existing OpenAI
  metadata to the shared source tree. Private employer profiles are excluded;
  the workflow resolves an explicitly supplied or matching owner-only local
  profile instead of bundling private context.
- Updated the creator wrapper to resolve an existing original upstream creator
  when the current client catalog omits it. Authoring and validation remain
  upstream-owned; no system skill is copied or installed under a competing name.
- Added a thin native `/leadership-accomplishments` command that loads the shared
  skill and forwards the request. Native skill mentions and the `/skills` selector
  are separate from same-name slash-command discovery.
- Both bundles passed the upstream validator using an existing Python
  environment with PyYAML. Isolated and targeted host installation matched all
  four source files; a second exact-file apply left no diff. Independent scenario
  review found no material issues.
- Preserved the original runtime bundle and installed-wrapper preimage in
  private migration storage. The separate owner-only profile matched its original
  bytes. Native OpenCode inventory returned exactly one shared entry for each
  affected skill, without a service restart or model invocation.
- These are documentation, metadata and native command configuration changes.
  No authentication change, service restart, model invocation or unrelated
  installation was required.

## 2026-10-21 — CI runtime cadence

- Defined one full Python 3.14 macOS suite for PR/main feedback, retaining full
  Python 3.12/3.13/3.14 compatibility checks weekly and on manual dispatch.
- Bound obsolete-run cancellation to the same PR and preserved pinned tooling,
  early publication checks, native Swift and full pytest authorities. Documented
  the matching required-check migration with strict current-base protection.
- Modules: Python, Security, Cloud. No runtime support or dependency removal,
  no Gate Exception and no installed helper/service change. The private Cycle
  Record retains actual validation, commits and draft delivery; native exact-head
  CI and protection verification precede the user-authorized ordinary merge.

## 2026-10-21 — OPENCODE-SAFE-MAINTENANCE source

- Added explicit read-only maintenance preparation/status, durable private checkpoint
  generations and supported V2 route/tab/cache observation. Native update/restart
  commands remain unchanged; apply/recover refuse without qualified preservation.
- Schema-3 capture preserves uncertain mappings and duplicate session views; startup
  restore refuses uncertainty before probing or launching. Local plugin strings,
  wildcards and objects survive idempotent managed configuration rendering.
- Validation: 87 publication/instruction checks; full 320-case affected suite passed
  with two optional native-candidate checks skipped, including the 80-client pacing
  regression. Follow-up maintenance refinements passed 58 dedicated checks and the
  affected suite excluding unchanged pacing. Independent critical-risk review
  findings were repaired. These fixtures do not qualify live V2 activation.
- Modules: Python, Security, Cloud. No Gate Exceptions. No deployment, live restart,
  pane input, form/permission actions or database writes/copies. Retention bounds and
  future native activation qualification are documented in the feature contract.
- Implementation Gate Commit: `05f73e5`; documentation Gate Commit and exact final
  evidence remain in the Cycle Record. Intended Final Push: recorded feature branch
  and draft PR into `main`, with human review/merge required.

## 2026-10-20 — Shared Skills and Source Authoring

- Imported the existing `sprint-ticket-refinement` skill and OpenAI metadata
  unchanged into the source-owned shared user-skill tree, alongside the managed
  `jira-ticket` dependency. Workflow and approval boundaries are preserved.
- Completed the authorized targeted sprint-skill installation with exact
  source-byte comparison. Preserved the identical Desktop original outside
  discovery in private storage. No other skill, home, profile or launcher changed.
- Added `dotfiles-skill-creator`, a normally discoverable prompt-only wrapper
  routing portable skill authoring to the selected task checkout and shared
  installation target. It delegates mechanics to the built-in creator and
  preserves source ownership, complete resources, collision reconciliation,
  privacy, lifecycle and existing installation authority.
- Validation: the imported skill's built-in validation and isolated five-file
  render passed earlier. The new wrapper passed built-in validation; isolated
  explicit-source, script-excluded preview and two targeted applies across all
  three bundles matched seven source files, retained dependency references and
  left no diff. No broad tests were repeated for this wrapper-only addition.
- Earlier focused/adjacent checks yielded 85 passed and one failed legacy
  OpenCode command-resolution probe in synthetic HOME. The installed launcher
  could not locate native OpenCode there; sandbox execution may stop earlier at
  the centralized-state guard. This does not establish an imported-skill failure.
- Completed targeted wrapper installation with complete file-set and byte
  verification and an empty managed diff. Native managed CLI discovery returned
  one enabled entry each for the wrapper, sprint skill and `jira-ticket` without
  a model invocation. Desktop selector behavior was not independently exercised.
- Independent synthetic forward checks covered different runtime homes, selected
  task source versus configured primary, divergent edits, private examples and
  native-session handoff. Source is retained on a feature branch; no lifecycle
  registration, gate completion, remote publication, Jira or GitHub mutation is
  claimed.

## 2026-10-20 — MANAGED-DVC-GCS

- Added a distribution-owned DVC runtime with a resolved hash lock for DVC
  3.67.1, dvc-data 3.18.3 and dvc-gs 3.1.0. Setup, registration and preservation
  use its explicit entry point; unavailable commands remain distinct from dirty
  outputs, with bounded diagnostics and existing retention guards.
- Activated the exact approved four-file and single-installer plan on one macOS
  host. Installed hashes/modes, offline version/backend qualification, complete
  runtime generation, helper interfaces and synthetic code-only/reflink and
  modified-data preservation smokes passed. Recovery preimages and generations
  remain retained under the distribution update owner's documented procedure.
- Validation: 300 affected checks before final review, then 71 final native DVC
  checks and 126 distribution/lifecycle checks. Original red and environment
  failure evidence remains in the private Cycle Record. No Gate Exceptions.
- Native process inventory and optional workflow capture were unavailable in the
  synthetic installed fixture; preservation conservatively retained work. Offline
  GCS qualification establishes backend availability, not remote connectivity.
- Source Gate Commits: `29eac6e`, `4a7515d`; the Cycle Record owns completion and
  deployment receipts. Intended Final Push: recorded feature branch and draft PR
  into `main`.

## 2026-10-17 — WORKFLOW-HOST-ACTIVATION stage 1

- Qualified the explicitly approved coherent workflow/helper/guidance generation
  on one selected macOS host. Preserved preimages, applied only reviewed frozen
  bytes through hook-free native chezmoi, and installed the identity snapshot last.
- Retained the first partial apply and failed evidence. A disposable native fixture
  reproduced exact-file application with a missing new-skill parent; bounded
  recovery prepared only that parent and skipped already-completed targets.
  Reviewed backup coverage/hashes/modes bind to the unchanged approved plan.
- Installed bytes/modes, native policy health, unchanged source/root identity and
  preserved backups passed. Private Cycle Record owns actual runtime receipts,
  original failures, approval assertion and final gate results; no actor identity
  is inferred. No Gate Exceptions or broad platform/fleet claim.
- No Herdr update, restart, guest operation, worktree/branch removal, relocation,
  hydration, cache migration/GC, paid request or automatic merge/upload/feedback.
  Unsupported optional routes remain off. Intended Final Push: feature-branch
  completion evidence/draft PR into `Saltiola7/dotfiles-ai:main`.

## 2026-10-17 — WORKFLOW-MACOS-MOUNT-ROOT-REPAIR

- Activation preflight exposed `diskutil info` rejecting a nested root directory.
  Resolve its containing mount using native POSIX `df -P`, then retain UUID and
  exact mount-point qualification plus same-device rechecks. Malformed or
  disagreeing observations still refuse; Linux `findmnt` is unchanged.
- Validation: failing-first macOS regression, mount names with spaces, malformed
  and inconsistent observations, actual macOS nested-directory probe and affected
  native-policy/publication/instruction checks. Cycle Record owns final gates,
  review, original failure evidence and Gate Commit identities.
- No schema/contract change, dependency, Gate Exception, installed policy,
  hydration, migration, restart or source-repair activation. Intended Final Push:
  feature branch/draft PR into `Saltiola7/dotfiles-ai:main` before host planning resumes.

## 2026-10-16 — WORKFLOW-STORAGE-CONFIG source

- CI toolchain remediation: the failed Python matrix installed Worktrunk 0.76.0
  from Homebrew while native qualification requires 0.80.0. Explicitly approved
  workflow scope now pins official macOS 0.80.0 archives by architecture and
  SHA-256, checks the executable version and exports its CI-only path. Runtime
  version refusal is unchanged; no host dependency was installed or upgraded.
- Added shared schema-1 workspace policy validation and source-bound private
  rendering, centralized native Worktrunk templates and exact-repository roots,
  cache namespaces and naming overrides. Existing registered work stays reachable;
  invalid/missing activation, mount replacement and collisions block new allocation.
- Validation authorities: scoped distribution/remote-user/control-plane/lifecycle
  pytest, native disposable Worktrunk fixtures, publication checks, Python/TOML
  syntax and independent read-only review. Initial red evidence and corrected
  second-allocation, preservation-version and ancestor-permission findings remain
  in the cycle history. The Cycle Record owns final gate results and Gate Commit.
- Explicit scope amendment added one policy helper/shared template; chezmoi's
  private filename attribute provides mode-0600 JSON without changing its target.
  No Gate Exceptions, new dependencies, host apply/restart, root/cache migration,
  DVC hydration/upload, PR merge or production removal. Intended Final Push:
  normal feature branch and draft PR into `Saltiola7/dotfiles-ai:main`.
- Live activation, coherent rollback and filesystem qualification remain separately
  approved runtime work; read-only snapshot output never installs or activates it.

## Unreleased — workflow-convergence Discovery

- Specified portable central roots, native collision-refusing allocation,
  repository-specific cache/policy selection and guarded optional delivery.
- Updated Product Intent and source contracts only. No host apply, active-worktree
  relocation, cache migration, guest/remote operations or deletion occurred.

## 2026-10-15 — OPENCODE-READINESS-CI

- Repaired remote foundation's V1-only version check for native V2 updates without
  a fixed OpenCode pin. Malformed managed JSON remains structural damage; missing
  local authentication evidence remains `auth_pending`, not a broken installation.
- Default readiness uses existing local service metadata and file/environment
  presence only: no service startup, provider/model calls, token refresh or raw
  credential-file parsing. Synthetic probes cover unavailable/unsafe metadata;
  CentOS smoke verifies executable/config preservation across repeated apply.
- Reproduced native-version failures against the original PR helper; 248 affected
  local checks pass. Original failed hosted smoke is retained; replacement CI owns
  Linux runtime evidence and merge eligibility. Gate Commits: `9710d4c`, `cacc936`.
  No Gate Exceptions; no host/guest/remote deployment or restart. Intended delivery
  is a normal follow-up push to existing draft PR #213; merge requires passing CI.

## 2026-10-15 — OPENCODE-PLATFORM-PARITY source

- Extended existing native OpenCode bootstrap, manual-update routing and authenticated
  matching-service launch guard to supported Linux ARM64/AMD64 guest, remote-user
  and workstation roles. Preserved state boundaries, maintenance arguments and
  unsupported routes; no new updater, dependency or scheduler.
- Root sandbox guards preserve exact arguments. Legacy mutation, recovery and
  admission entrypoints refuse before guest boot or helper copying. OpenCode
  versions may differ without triggering unrelated Codex rollback; existing Codex
  checks and historical artifacts remain intact.
- Affected validation: 553 passed, one opt-in artifact smoke skipped, including
  the 80-client recovery stress check. Earlier red and timeout evidence retained.
  Publication/instruction checks passed; Dependabot alerts unavailable (disabled).
- Source Gate Commits: `454ba4c`, `ed3369e`. No Gate Exceptions. Release, Deploy
  and Operate are not applicable to this source-only slice. No live installation,
  apply, boot or restart; target activation still needs separate qualification.
  Intended delivery: normal feature-branch push and draft PR into `main`.

## 2026-10-08 — SSD-NATIVE-CODEX-HOST

- Activated native Codex CLI 0.161.0 on macOS ARM64 through managed bootstrap,
  launcher selection validation, disabled daemon scheduled updates and host
  fleet-mutation refusal. Deferred platforms keep their existing owner.
- Passed 135 scoped tests, with one opt-in skip; real managed-wrapper CLI update,
  separate isolated daemon update, authenticated live doctor, exact conversation
  recovery and two targeted reapplications. All 75 OpenCode mappings survived.
- Fixed an initial safe refusal of native-owned 0755 daemon directories; retained
  failure evidence and added a permissions regression. Configuration, credentials,
  GUI separation, legacy binaries, locks and archives remain preserved. No live
  dedicated daemon was running or upgraded. Native picker visibility is narrower
  than historical inventory; no universal session-recovery claim is made.
- Gate Commits `9e7d51a` and `e5f6db4`; no Gate Exceptions. Intended Final Push:
  cycle feature branch and draft PR into `main`; actual delivery lives in the
  private Cycle Record. Runtime updates are platform-local, and daemon upgrades
  require explicit coordination. The temporary recovery pane was closed after
  clean process exit, restoring the original layout.

## 2026-10-08 — SSD-NATIVE-OPENCODE-HOST

- Adopted native macOS ARM64 executable ownership, guarded missing-install
  bootstrap, platform-local maintenance forwarding and bootstrap-only apply.
  Removed competing Brewfile ownership; retained legacy artifacts and guest routes.
- Preserved deployed recovery safeguards in managed source. Added authenticated
  matching-version endpoint pinning to prevent automatic shared-service replacement;
  preserved stdin, explicit server/standalone modes and resume pacing.
- Scoped validation: 209 passed, 1 skipped across final focused runs, including
  the 80-client pacing check; 54 launcher checks passed with final stdin handling.
  An earlier pacing failure remains retained; its cause is not established.
- Isolated native update and cross-version TUI checks passed. Live 2.0.24 canary
  preserved exact session/terminal/metadata and server PID; two targeted launcher
  reapplications had no drift. Earlier unguarded startup replaced the service;
  all 75 conversations were recovered without database rollback. Failed attempts
  and private recovery evidence remain retained. No Gate Exceptions.
- Gate Commits include `bce7968`, `5e97095`, and `9966d88`. Intended delivery:
  feature branch and draft PR into `main`; actual Final Push remains in the Cycle
  Record. Codex, guests, Python activation and hibernation remain separate work.

## 2026-10-04 — OPENCODE-V2-SESSION-RECOVERY

- Fixed V2 restoration accepting stale legacy session identities. Recovery now
  selects by verified runtime, validates current native schema/conversion and
  matches directories before any pane launch. Unknown or mismatched state refuses.
- Read-only SQLite checks have bounded waits and progress deadlines. Version
  probing has bounded time/output and owned process-group cleanup. No native
  history write, provider change or continuation bridge was added.
- The selected native-recovery, session-recovery and launchagent suites passed,
  including positive/negative V2 restore fixtures and existing 80-session pacing.
  Earlier short execution timeouts were superseded by a complete bounded run;
  no tests or required checks were removed. Red/green evidence remains retained.
- Implementation Gate Commit `959aea6`. No Gate Exceptions. Intended delivery is
  the feature PR into main, with operator-approved merge after hosted checks.
  No production restart or live conversion. Desktop/fleet integration and exact
  conversation/provider resumption remain downstream obligations.
## 2026-10-03 — OPENCODE-V2-DISTRIBUTION

- Added explicit one-time V2 staging, maintenance activation and admission to the
  existing helper. Verified registry package identity, archive SHA-512 SRI and
  derived hashes without package hooks; bounded decompression and member parsing.
- Added real V2 generation locks, retained activation preimages and immutable
  admission-evidence references. Startup preserves native arguments and blocks
  tampering, missing admission and incomplete maintenance. V1 update/rollback
  paths hold or refuse V2 instead of rewriting or downgrading it.
- Passed 75 scoped distribution/rendering tests, including a real download and
  isolated stage of official macOS 2.0.22. Negative checks cover bad schemas,
  unsafe archives, stale activation preimages, interruption, missing/tampered
  evidence and binary changes. Existing V1 regression tests remain passing.
- Source Gate Commit: `c10abdc`. Gate Exceptions: none. Intended delivery is the
  cycle feature branch and reviewed PR into main, followed by the operator-approved
  merge when checks pass. The Cycle Record owns actual delivery evidence.
- No live installation, restart or conversion. Desktop, guest runtime checks,
  coherent recovery, exact conversation resume and live admission remain required.
  Registry signatures were not verified; no scanner-clean claim is made.

## 2026-10-03 — Native workspace source transition

- Declared Worktrunk, native Bash integration and the blocking managed-user removal
  hook. Linux installers use checksum-pinned 0.80.0 archives; lsof/xz prerequisites
  fail before service changes. Remote foundation readiness verifies Worktrunk.
- Added narrow DVC/bootstrap and foreground-launch helpers. Retired only named
  source-owned adapter executables/modules; private ledgers and archives are excluded.
- Updated native updater capability checks and CI prerequisites. V2 distribution
  surface conversion remains a separate slice; validator-5 is not V2 qualification.
- Passing evidence includes portable/Lima/remote-user rendering and regression,
  native Worktrunk/DVC checks, permission primitives and Python compilation.
  Gate Commit `b14db1e`; Gate Exceptions: none. Dependabot alerts remain unavailable.
- Source-only draft delivery into main. No production apply, service restart,
  data/cache consolidation or conversation migration was performed in this cycle.

## 2026-09-27 — HOST-RUNTIME-ROLLOUT

- Applied the approved Astra/Sol/Luna and Vertex Opus 5.5 routes, machine model
  overrides and qualified recovery helper/wrapper from merged source. Kept
  provider accounts, permissions, continuation adapters and central state intact.
- Verified the private full SQLite backup and preserved original Herdr state.
  A supervisor-controlled restart installed checksum-pinned Herdr 0.9.1/protocol
  22 without bypassing the old sender's handoff limit. Restored all 71 original
  in-Herdr conversations to matching panes/directories; retained 73 terminals and
  the same external maintenance conversation without duplication. Every restored
  OpenCode process held the central database, not the legacy store.
- Reinstated the existing managed Hermes service guard after native start
  regenerated its plist and caused EX_CONFIG. Verified the actual running gateway,
  Astra default, unchanged non-model profile data and healthy external state.
- Homebrew maintenance updated 79 formulae and eight casks, including the
  separate OpenCode/Codex copies; pkgconf's OS mismatch cleared. AnyDesk remains
  pending local administrator authorization. VM operations and coupled managed
  runtime updates remain explicitly deferred.
- Required scoped host checks passed. Private controller/preflight, negative
  drift refusal, atomic rollback, installed-byte and post-restart evidence are
  recorded by the cycle; raw inventories and backups remain private. Gate
  Exceptions: none. Intended Final Push is a normal feature branch and draft PR
  into main; actual push/merge results belong to the Cycle Record and delivery report.

## 2026-09-20 - Final Shell And Validator Convergence

- Preserved Lima's shell markers around the existing PATH block, preventing a
  duplicate boot-added block without changing commands or PATH entries. This
  incorporates the shell repair from PR #172 rather than merging its failed CI.
- CI exposed an existing macOS process-group cleanup race: output overflow was
  correctly rejected, but signalling an already-exited group could mask that
  validation error with PermissionError. Recheck child status before signalling;
  if group signalling is denied while the child remains alive, terminate the
  owned child and reap it. Output bounds, timeouts and failed validation stay intact.
- Deterministic red tests cover both exited and still-running cleanup paths and
  the missing shell markers. Runtime delivery and post-merge boot verification
  are recorded separately from the preserved failed CI run. Release is not
  applicable; no exception or protection bypass. Intended delivery is a normal
  feature-branch draft PR into main with fresh required CI.

## 2026-09-17 - DKS-Retired PM PostgreSQL Convergence

- Made the retired DKS master flag govern every DKS PostgreSQL integration site:
  sandbox validation and projection, shared container image selection and
  verifier hook, and the PM configure/enable hooks. With the master flag false,
  a leftover `knowledge_store.postgres_enabled` can no longer fail rendering,
  select the pgvector image, or invoke the DKS migrator; PM PostgreSQL renders
  and runs independently.
- Removed credential deletion from the PM hooks: the PM-only path no longer
  deletes the retained DKS Keychain item or installed references, matching the
  delivered retirement contract that Keychain/API-key material, database, logs,
  and caches remain intact until the separately approved state-retirement slice.
- Adopted the operator's Herdr `allow_nested = true` experimental setting into
  the managed template with its rendering test, replacing the uncommitted local
  edit.
- Red-first regressions cover both leftover-flag values: PM-only container
  image, no pgvector build/verify, no DKS migrator or credential operations, and
  shell syntax validation of both rendered hooks. All affected distribution,
  knowledge-store, Lima, and lifecycle suites pass (191 + 1 tests); Git
  whitespace validation is clean. Dependabot advisory input remains unavailable
  because repository alerts are disabled.
- Fixed unattended guest convergence: the clone-path guest `chezmoi apply`
  inside `sandbox-vm update` now runs with `--force`, matching the
  deployment-source path. A drifted managed guest file previously made the
  non-interactive apply abort on a missing TTY and blocked the PM configure
  hook; machine-local values remain preserved by the merge modifier, not the
  interactive prompt. Red-first regression covers the guest apply arguments.
- Deployment investigation also reproduced premature removal of Codex's native
  launch link. Retain it until child termination without holding the package lock
  across the session; a deterministic red regression and twenty consecutive native
  version invocations validate the repair without retries. VM command failures
  now include their exit status and a bounded managed-script name, never raw
  subprocess output. A successful manual guest apply after rollback does not
  prove the managed update passed; deployment results require actual exit status.
- Added a validated per-workspace `rnd_enabled` override after deployment exposed
  that the host's enabled Hermes setting would enable previously disabled guest
  automation. The operator selected disabled guest R&D while preserving host R&D,
  interactive tools and PM PostgreSQL. Existing configs without an override retain
  their prior inheritance; false overrides are not erased during guest refresh.
- Added explicit, backed-up reconciliation of an already-owned Codex config
  whose managed hooks still match source. Local preferences and unknown sections
  remain byte-identical; changed managed hooks, unrelated drift and unsafe paths
  stay blocked. Ordinary subsequent projection preserves those local settings.
- Corrected guest boot provisioning that rewrote updated machine configuration
  with its creation-time copy on every restart. That could undo PM enablement
  after a successful update and make a subsequent apply disable the service.
  Boot now creates missing config only; exact legacy writers migrate while the
  guest is stopped, before its first boot, with ambiguity and running-guest denial
  checks. Explicit updates still refresh managed settings. Restart regression
  tests preserve PM settings and original VM power state.
- Excluded native R&D LaunchAgents when Hermes is the selected backend, preventing
  repeated apply from recreating files the Hermes cutover intentionally removed.
- Verified candidate deployment and native completion on both guests, plus all
  43 core continuation/recovery checks on each. Standalone Bun adapter tests are
  unavailable on guests without the Bun CLI; host/CI adapter suites and actual
  installed OpenCode probes remain separate authorities. Failed attempts were
  retained, not relabelled as passes. PM restart now preserves its enabled config;
  guest R&D remains disabled and private config backups remain boundary-local.
- Interrupted launcher waits retain the launch link rather than assuming child
  termination. The source fix and regression preserve the old running inode.
- Implementation Gate Commit: `a9d3ae6`. Deploy and Operate evidence — full
  managed apply with service hooks on the host and both configured guests,
  preserving PM PostgreSQL availability and prior VM power states — is recorded
  in the Cycle Record before delivery. No database, credential, model, or private
  state is deleted. No Gate Exception; Release is not applicable.

## 2026-09-15 - Canonical Continuation Rollout

- Installed and verified the eleven continuation targets on the host and both
  configured managed guests, using scripts-excluded, source-bound deployment.
  Guest-local provider/model settings and unrelated configuration were preserved
  through a field-scoped continuation projection; machine TOML was not rewritten.
- Promoted the existing native probe to a managed asset and advanced semantic
  validation to revision 4. A managed continuation installation now requires
  real native hook/attachment qualification before future OpenCode activation.
  Prior release-lock revisions remain readable; no CLI version upgrade was needed.
- Installed-layout probes passed on all three boundaries: native attach/write/
  bash/preflight, exact-session resumption under a changed same-provider model,
  untouched canonical fixture files and denied reader writes. Probe inference was
  scripted loopback only; no production conversation or credential was copied.
- Two initial host attempts restored exact prior files after the new asset's
  missing parent directory blocked apply. A regression now covers creating only
  missing parents. Guest preview refused unrelated full-template changes before
  mutation; scoped projection preserved them. A cold guest probe timed out and
  passed on retry; the failed evidence remains retained rather than called a pass.
  Repeated cold-start investigation found native background dependency installation
  in fresh fixture homes. The probe now locks the actual copied SDK versions and
  enforces npm offline mode, removing network dependence without weakening its
  timeout or assertions. Validator revisions 1 through 3 remain readable.
- Guest deployment used credential-free direct Lima commands and commit-marked
  public archives. The initially running guest remains running and the initially
  stopped guest is stopped. Local private target backups and failed worktrees are
  retained for operator review. No broad apply or automatic OpenCode restart ran.
- Active native processes still need an operator-controlled reload of the exact
  conversation to expose the new tools. No real incident cycle was enrolled,
  force-rebound, advanced or declared repaired from fixture evidence. Cross-repo
  attachment remains excluded by the approved scope.
- Kernel implementation: `c64d5f8`; deployment corrections: `d96bc26`, `29ae3d0`,
  `55adf74`. Targeted pytest, byte/mode verification, idempotence, real rollback and
  native qualification are the authorities. No new dependency, Gate Exception or
  published release artifact. Final validation and delivery are recorded in the
  Cycle Record; intended Final Push is the feature branch and draft PR into main.

## 2026-09-06 - OpenCode Validator Output Capture

- Replaced pipe/selector capture in the rolling OpenCode semantic validator with
  bounded temporary-file spooling. The validator now drains complete large JSON
  on CentOS/QEMU while retaining the existing timeout and 20 MiB combined-output
  rejection.
- The integration defect was reproduced against the official candidate: a valid
  42 KiB `debug config` response truncated at exactly 8192 bytes and failed JSON
  parsing. Focused updater and remote-environment tests pass after repair.
- No active OpenCode binary, managed configuration, provider, model, or runtime
  state changes. Gate Exceptions: none. Release and Deploy: not applicable.
  Intended Final Push: feature-branch draft PR into protected main.

## 2026-09-06 - DKS Host Disable

- Added an always-run disabled-state convergence script that unloads four exact
  DKS LaunchAgents and removes only installed DKS executables, generated knowledge
  config, plists, and the generated OpenCode tool target. Ignored targets cannot
  remain active after apply. Linux excludes this macOS host-only run script so
  remote managed-target identity remains unchanged.
- `knowledge_store.enabled=true` now fails before apply pending a separately
  approved controlled environment. Cleanup remains off and reports only bounded
  residual classes; it never restarts DKS.
- Fake-host execution preserved logs and private keys for the dependent retirement
  receipt while removing exact runtime targets. Affected DKS, distribution,
  OpenCode, and lifecycle QA passed 201 tests. No database, model, corpus,
  credential, shared PM resource, or Git history is deleted in this slice.
- Deployment uses the already-false private master flag and applies only owned
  retirement behavior. Gate Exceptions: none. Release: not applicable. Intended
  Final Push: feature-branch draft PR into protected main.
## 2026-09-06 - OpenCode Rolling Stable Delivered

- Added official digest-verified stable assets, private host/guest release locks,
  semantic compatibility validation, all-target staging, lock-held managed launch,
  rollback/recovery, and post-commit retirement of legacy guest provisioning.
- Migrated host and both registered Fedora guests from the root-provisioned
  `1.18.25` binary to managed OpenCode `1.18.29`; both guests finished stopped.
- Corrected the observed legacy Fedora binary digest and advanced the validator to
  revision 2 with context-safe tool discovery and revision-1 lock revalidation;
  exact digest-first adoption preserves the standalone CentOS bootstrap pin.
- A full force apply with machine defaults was rejected as unsafe after it disabled
  the sandbox registry; the prior registry was restored and deployment used exact
  targeted applies. One transient post-update running state was restored, and a
  repeated idempotent fleet update preserved both guests stopped.
- Affected QA passed 215 tests. Gate Commits before completion: `c71b13b`,
  `1056e06`, `9fbedae`. Gate Exceptions: none. Release: not applicable. Intended
  Final Push: feature branch and draft pull request into protected `main`.
## 2026-09-06 - History Projection Refresh Schedule

- Added a default-off daily 04:30 Background LaunchAgent and owner-private
  single-flight wrapper for lifecycle-owned History projection refresh.
- The wrapper records only one atomic, bounded latest-run status; invalid state
  fails closed, timeouts terminate the refresh process group, and child output
  cannot enter scheduler logs.
- Focused distribution validation passed 78 tests. Local deployment loaded the
  exact job, completed a controlled refresh, and proved disablement preserves the
  scheduler state before restoring the enabled desired state.

## 2026-09-05 - OpenCode Guest Ownership Correction

- Reopened rolling readiness before source commit after Build verified Fedora
  still executes root-owned provisioned OpenCode rather than the assumed
  user-local path.
- Approved user-local migration with the exact root `1.18.25` binary retained as
  first-migration rollback authority; provisioning retirement follows fleet proof.

## 2026-09-05 - OpenCode Rolling Stable Readiness

- Reopened OpenCode distribution after host Homebrew advanced to `1.18.29` while
  source/guest parity remained `1.18.25`, breaking full AI apply.
- Specified official rolling assets, private fleet locks, semantic validation,
  all-target staging, next-launch activation, soft retention, and durable recovery.
- Marked one `opencode-rolling-stable` slice ready; no implementation or runtime
  mutation occurred.

## 2026-09-05 - Codex Rolling Stable Delivered

- Replaced Homebrew Codex runtime authority with official digest-verified stable
  archives and an owner-private platform/binary/fleet release lock.
- Added every-apply host/guest staging, semantic validation, next-launch atomic
  activation, durable commit/recovery, reverse rollback, soft retention for the
  previously verified fleet, and exact guest helper bootstrap.
- Migrated host and registered guests to Codex `0.153.4` without copying auth,
  reading session storage, restarting processes, or changing guest running state.
- Affected QA passed 153 tests. Gate Commits: `8135a3c`, `cbdc9ec`, `6b0439f`.
  Gate Exceptions: none. Release: not applicable. Intended Final Push: feature
  branch and draft pull request into protected `main`.

## 2026-09-05 - Rolling Authority Digest Correction

- Reopened rolling readiness after review found that one platform asset digest
  could not detect same-release mutation elsewhere in official metadata.
- Bound rejections to the canonical full candidate, made crash recovery validate
  fleet identity before idempotent all-target rollback, and limited lockless
  adoption to the known delivered Fedora aarch64 `0.151.0` binary.

## 2026-09-05 - Rolling Fleet Attestation Correction

- Reopened rolling readiness before Gate Commits because host health alone could
  not authorize soft retention while a registered guest was unavailable.
- Added private target count/set digest and a closed phase-driven activation
  journal. Soft retention now requires the current configuration to match the
  last fully verified fleet; recovery precedes metadata lookup.

## 2026-09-05 - Rolling Executable Digest Correction

- Reopened rolling readiness before source changes because official metadata
  hashes archives while the wrapper executes an extracted binary.
- Added exact platform and derived executable SHA-256 to each private active and
  previous lock generation; archive and binary digests cannot substitute.

## 2026-09-04 - Codex Rolling Stable Readiness

- Reopened delivered Codex distribution after the moving Homebrew cask deleted
  the wrapper's recorded `0.151.0` executable while installing `0.153.3`.
- Specified Codex-only latest-stable checks on every apply, official archive
  digests, private release lock, all-target staging, semantic validators,
  next-launch activation, soft update failure, and reverse rollback.
- Marked only `codex-rolling-stable` ready. Release reprobe, history adapter,
  workers, recovery, reducers, benchmarks, and federation remain dependency-gated.

## 2026-09-01 - Portable Rollout Runtime

- Added an owner- and symlink-safe bootstrap for one full public revision,
  checksum-pinned user-local chezmoi, structural foundation validation, and
  content-free `auth_pending`, `ready`, and `failed_retryable` refreshes without
  starting authentication.
- Required a usable configured root `mise.toml` before client mutation and proved
  repository-bound `mise run remote-dev -- iap` forwarding from another working
  directory. CentOS receives a regular gcloud launcher while existing Fedora
  symlink behavior remains unchanged.
- Affected validation passed 46 tests; CI-equivalent full validation passed 681
  tests, one expected skip, and 21 subtests. Shell/Python syntax, Git diff hygiene,
  and a disposable CentOS Stream 10 x86_64 bootstrap, retry, empty reapply,
  `auth_pending`, simulated `ready`, integrity failure, update, and rollback passed.
  Authentication, sessions, and history survived rollback; no live login, shared
  VM, cloud runtime, private endpoint, personal source, or production home was
  accessed. The named disposable Podman machine was removed.
- Gate Commits: `042cf96`, `d6388fe`, `b3ca452`, `86b81fd`, `c4052d3`, and
  `247982e`. Gate Exceptions: none. Release and DVC are not applicable. Intended
  Final Push: feature branch and draft pull request into protected `main`.

## 2026-09-01 - Portable Rollout Runtime Readiness

- Split public user bootstrap, content-free authentication-state refresh, and
  strict client preflight from the private two-user deployment slice.
- Required one immutable public revision, owned non-symlinked paths, structural
  failure as `failed_retryable`, incomplete login as `auth_pending`, complete
  probes as `ready`, and no automatic interactive authentication.
- Required a usable configured root `mise.toml`, cwd-independent task forwarding,
  disposable CentOS proof, and no shared-VM access. No runtime changed.

## 2026-09-01 - History Projection Refresh Schedule Readiness

- Specified an explicitly enabled daily 04:30 local, low-priority, single-flight
  LaunchAgent for lifecycle-owned History snapshot refresh.
- Refresh failure, overlap, timeout, sleep, restart, disablement, and rollback
  preserve the prior projection and expose only bounded content-free status.
- This Discovery change installs or loads no job; implementation and managed-host
  activation remain separately approval-gated after lifecycle refresh delivery.

## 2026-09-01 - Remote Agent Authentication

- Added a remote-only content-free agent readiness target and forced OpenCode,
  Codex, and Vertex runtime state into each invoking Unix user's home.
- Preserved credential-free render, installation, update, rollback, and shell
  startup; authentication remains an explicit per-user operation.

## 2026-08-31 - CentOS Remote User Foundation

- Added a default-off CentOS Stream 10 x86_64 user foundation with independently
  pinned OpenCode, Codex, Herdr, Atuin, Starship, 1Password CLI, Docker Compose,
  and Google Cloud CLI assets while preserving Fedora aarch64 defaults.
- Added an owner-private, lock-safe foundation state command with full-commit
  apply, same-revision retry, managed-target manifests, content-free status, and
  rollback that preserves credentials, sessions, history, and unrelated files.
- A disposable CentOS Stream 10 x86_64 container passed checksum verification,
  two empty-convergent applies, exact runtime versions, and sanitized status.
  Affected compatibility validation passed 158 tests; the repository-wide run
  passed 657 tests, one expected skip, and 21 subtests after removing inherited
  live DBSCTR state-root variables to match isolated CI execution.
- Gate Commits: `5732639`, `495ad76`, `305baed`, and `020a8e6`. Gate Exceptions:
  none. No live GCE user home, provider credential, tailnet policy, or service was
  changed. Intended Final Push: feature branch and draft pull request into
  protected `main`.

## 2026-08-31 - CentOS Remote Workspace Discovery

- Added the target contract for generic CentOS Stream 10 x86_64 user-local
  distribution, immutable-revision apply, sanitized bootstrap state,
  idempotency, and rollback.
- Kept macOS and Fedora aarch64 behavior unchanged and prohibited user, employer,
  client, project, machine, tailnet, endpoint, and credential identity in public
  source or rendered defaults.
- No package, target, service, user home, credential, or runtime changed.
  RWUE-001 remains digest- and approval-gated.

## 2026-08-29 - DAI-034 Portable Remote Workspace Client

- Added an opt-in machine-local remote-workspace profile, private environment
  rendering, and prerequisite doctor without embedding endpoint identity or
  credentials in public source.
- Added mise and Google Cloud CLI to the managed macOS packages while preserving
  repository-owned lifecycle tasks as the sole remote-operation interface.
- Full validation passed with `559 passed, 1 skipped`, plus Ruff, shell syntax,
  rendering checks, and Git diff hygiene. Gate Commit: `73f8ff1`; no live
  installation or network enrollment occurred. Intended delivery is the feature
  branch and draft pull request into protected `main`.

## 2026-08-30 - Managed Codex Distribution

- Installed the official Codex `0.151.0` Homebrew cask on the Apple Silicon host
  and the checksum-pinned aarch64 musl release in both registered Fedora guests.
- Added a dedicated CLI `CODEX_HOME`, PATH wrapper, digest-owned journaled
  projection, versioned runtime-selector schema, exact temporary-source guest
  deployment, package rollback, and reverse-order all-guest rollback without
  reading or changing authentication, sessions, logs, desktop state, or worker
  routing.
- A host target-mode preflight and the first broad guest apply failed closed;
  package and guest rollback completed before owner-approved directory hardening
  and Codex-only deployment remediation. Both guests retained their prior running
  state and clean canonical source checkout.
- Two hundred eight affected tests, Python compilation, rendered Bash/Chezmoi,
  Initiative validation, Git whitespace, official release metadata, controlled
  host/two-guest deployment, runtime smokes, and independent elevated-risk review
  passed. Gate Exceptions: none. Release is not applicable. Gate Commits:
  `38bd08eda526400884de3338f80c3757ebcbc85e`,
  `3d25ec089280bfcc8336a7ea23988964acd357a4`,
  `da8f306b1041dddd679a8da71b1ff4638f62996e`, and
  `4b131de9e2a6a48cf2574bbab1e9166d6c5db490`. Intended Final Push: feature
  branch and draft pull request into protected `main`.

## 2026-08-30 - Promoted Codex Distribution Readiness

- Recorded merged host-foundation delivery and promoted only
  `codex-distribution` to receipt-ready without changing package, configuration,
  guest, runtime, authentication, or deployment state.
- Retained Codex `0.151.0`, the Fedora aarch64 musl asset, and its digest as
  proposed implementation inputs subject to fresh Build verification. Exact
  version output remains a bounded deployment probe because upstream does not
  document its stdout shape.
- Identity, worker, history, recovery, federation, and final parity slices remain
  dependency-blocked pending fresh evidence from their predecessors.
- Initiative validation, 54 affected lifecycle and distribution tests, Python
  compilation, Git whitespace, official-source verification, and independent
  elevated-risk review passed. Gate Exceptions: none. Release, Deploy, and
  Operate are not applicable. Development Gate Commit:
  `d35d3ca7f966af70c908f2f49e33e605cd82d600`. Intended Final Push: feature
  branch and draft pull request into protected `main`.

## 2026-08-30 - Align Codex Managed Source Projection

- Aligned the captured distribution contract with the approved host-foundation
  source: project recursive `agents/**/*.toml` roles and carry the five identity
  hooks inline in `config.toml` rather than projecting a separate hook tree.
- No package, configuration, guest, runtime, authentication, or deployment state
  changed; `codex-distribution` remains captured behind host foundation.

## 2026-08-30 - Refined Codex Distribution Readiness

- Fixed distribution as the second of two sequential pull requests, responsible
  for exact host/guest installation, projection, wrapper activation, selector
  schema, all registered guest updates, and automatic future guest provisioning.
- Required existing guest-local login for authenticated probes and workers while
  prohibiting automatic login, shared API-key injection, and auth copying.
- The slice remains captured until `codex-host-foundation` is delivered. No
  package, guest, configuration, or runtime was changed in Discovery.

## 2026-08-29 - OpenCode 1.18.25 VM Parity

- Updated the checksum-pinned Linux arm64 OpenCode runtime from 1.18.23 to
  1.18.25 and routed every managed R&D worker launch and resume through the
  dedicated `build-rnd` primary.
- `sandbox-vm update-all` updated both configured workspaces. The host and both
  guests report exact 1.18.25 parity; the targeted scheduler and runtime files
  were deployed, and all 147 affected tests pass.
- An operator-approved schedule reset cleared the retained `malformed_state`,
  reservations, and launch backoff. Schema 3 health now reports no halt, no active
  attempt, and no launch backoff. Existing managed rollback restores each guest's
  prior runtime if a future ordered update fails.
- The deployed parity helper now accepts and returns the approved VM instance;
  both configured workspaces pass that instance-bound 1.18.25 parity check.
- Two pre-final-deployment launches could not resolve `build-rnd` and entered the
  bounded retry backoff. Current schema 3 health has no halt or active attempt,
  and a fresh OpenCode 1.18.25 process resolves `build-rnd` as a primary; the
  backoff remains intact rather than forcing another autonomous provider call.

## 2026-08-29 - Isolate Local Lifecycle And PM Artifacts

- Added managed global Git excludes for `.dbsctr/`, legacy plan JSON,
  `data/backlog/`, and `docs/tickets/`.
- Retired autonomous PM ticket discovery; PM now runs only by direct invocation.

## 2026-08-29 - Captured Codex CLI Distribution Contract

- Captured peer-runtime installation, a PATH-preferred `CODEX_HOME` wrapper,
  digest-owned configuration projection, macOS/Fedora package boundaries,
  explicit automation selection, and rollback without changing live systems.
- Kept desktop, host, and guest state and authentication separate and made the
  proposed release, asset, and checksum subject to fresh implementation proof.
- Initiative validation, 57 focused helper/lifecycle/distribution tests, Python
  compilation, Git whitespace, and independent elevated-risk review passed.
  Gate Exceptions: none. Release, Deploy, and Operate: not applicable. Gate
  Commit: the commit containing this entry.

## 2026-08-29 - DAI-035 R&D Launch Health

- Corrected the delivered launch-health ticket from the duplicate `DAI-032`
  identity to canonical `DAI-035`; historical branches, pull requests, and Gate
  Commit identities remain unchanged. Corrective Gate Commit: `d599d9e`.
- Cut machine-local review and backlog authority over to the moved public
  source, migrated retained scheduler state to schema 8, and added path-free
  health schema 3 with bounded 5-minute through 6-hour launch backoff.
- Preserved exact guarded Hermes gateway commands, launchd readiness, cadence,
  25 retained passes, and schema 7/8 autonomous readiness compatibility; also
  normalized the pre-existing canonical V3.37 ticket that blocked dispatch.
- Fifty-five affected R&D and PM tests, canonical tickets, rendered deployment,
  drift checks, schema migration, and guarded launchd health passed. The operator
  approved deferring pass 26 until the draft merges and the dirty configured
  source is reconciled. Gate Commits: `39cd463`, `12bf51e`; intended Final Push
  is the feature branch and draft pull request into protected `main`.

## 2026-08-28 - DAI-033-1 Host Container Runtime Retirement

- Made managed Fedora Lima workspaces with rootless Podman the only supported
  local container runtime and changed portable shell paths to derive from runtime
  `$HOME`.
- Removed host-runtime fallback guidance from current configuration, operations,
  behavior, and maintenance contracts while preserving historical records.
- Proved both guest Compose paths, zero active Camplan consumers, and healthy
  Atuin before disabling stale startup and permanently deleting the approved
  no-backup host runtime state.
- Removed the host Docker CLI, Compose, Buildx, and credential helper. Homebrew
  unexpectedly autoremoved Lima and `usage`; Lima was restored at 2.2.0 and
  `usage` at 6.5.0 before final managed-workspace and Atuin probes passed.
- Affected QA passed 78 tests, Ruff, ticket validation, Git whitespace checks,
  live runtime postconditions, and independent review. Gate Exceptions: none.
  Gate Commits: `9d7e750`, `97ca69f`, `564d033`, `d021521`, `cc37c05`,
  `205b620`, `0e8cfa3`, `80ccdd8`, `9feb34d`, `e00ad53`, `12742be`,
  `fe731c0`, `402a943`, `7dd64ed`, `1f5e038`. Intended Final Push: feature
  branch and draft pull request into protected `main`.

## 2026-08-28 - Initiative Runtime Distribution

- Added separate context profiles, managed Initiative control-plane deployment,
  and atomic release-matched Herdr skill installation from `herdr --skill`.
- Targeted Chezmoi deployment, exact source identity, idempotence, Herdr skill
  identity, and deployed helper/plugin smokes passed.

## 2026-08-27 - Portable OpenCode Package Ownership

- Made `dotfiles-ai` the sole OpenCode package owner through the official
  `anomalyco/tap/opencode` Homebrew formula and a hash-triggered, fail-loud
  chezmoi installer.
- Removed the duplicate personal Brewfile declaration in
  `Saltiola7/dotfiles#9` while retaining the existing native-binary wrapper,
  centralized state, and update authority.
- Validation: 17 portable-distribution tests, rendered Bash syntax, idempotent
  `brew bundle`, live OpenCode `1.18.23` checks, and the full suite of 486 tests
  pass. Gate Commits: `4efa7f2`, `90bcb95`. Gate Exceptions: none. Intended
  Final Push: feature branch and draft pull request into protected `main`.
## 2026-08-26 - DAI-031 R&D State Authority and Health

- Centralized scheduler state and receipt resolution without migrating or
  deleting the retained local shadow state, and added path-free schema 2 health
  reporting for authority, halt state, active attempts, and all six lenses.
- Kept registered parallel batches independent of the global review lock while
  retaining authoritative reconciliation for fresh, incomplete, and exhausted
  batches.
- Forty focused tests, rendering, deployment drift, live health, and independent
  review passed. Hermes completed all six lenses, increased retained passes from
  19 to 25, and reached `no_lens_due` with zero active attempts. Gate Exceptions:
  none. Gate Commits: `79ff5fe`, `0ab16f8`; intended Final Push is the feature
  branch and draft pull request into protected `main`.

## 2026-08-25 - DAI-030 Managed OpenCode Runtime Parity

- Centralized the reviewed OpenCode 1.18.23 Linux arm64 release and SHA-256,
  added idempotent existing-guest repair, exact parity checks, ordered all-guest
  runtime updates, and prior-state restoration without forcing unrelated guest
  dotfile changes.
- Made typed VM handoff fail before Herdr mutation on stale runtime parity and
  use the valid lowercase `dbsctr-handoff` agent while retaining hard-coded
  interactive Build authority.
- Deployed the targeted host files and checksum-pinned runtime to both configured
  guests. The guests and host report 1.18.23, both VMs returned running, both
  interactive Build parser smokes passed without inference, and targeted host
  drift is zero.
- All 97 affected tests, Python compilation, canonical ticket validation, Git
  whitespace validation, and independent review passed. Gate Exceptions: none.
  Gate Commits: `7960961`, `57b138c`. Intended Final Push: feature branch and
  draft pull request into protected `main`.

## 2026-08-25 - DAI-029 Lifecycle Artifact Reconciliation

- Reconciled five delivered OCP/OIC tickets with their committed completion
  evidence and retained an explicit missing-cost characterization as
  `unavailable`; runtime source and environments are unchanged.
- Retired clean empty AUTH-015 and DAI-022 cycle records. AUTH-014 remains
  unchanged in `finalizing` because typed retirement rejects that state, preserving
  the reproduced deadlock for the owning recovery cycle.
- All 160 focused `dbsctrctl` tests, zero-finding canonical ticket validation,
  lifecycle artifact checks, and Git whitespace validation passed. Gate
  Exceptions: none. Gate Commit: `d67435d`.

## 2026-08-23 - DAI-021-F2 Complete Six-Lens Discovery

- Replaced model-mediated history paging with deterministic source-local lens
  summaries over every immutable capture member, exact distributions, and at
  most 20 bounded evidence projections per source.
- Reused fresh query-compatible no-exclusion captures for 24 hours under the
  private writer lock, applied current worker-family exclusion at summary time,
  and bound the exact compact helper envelope through typed receipt validation.
- Deployed exact committed helpers to the host and both configured guests. The
  live scheduler completed all six lenses across all three sources, retained zero active
  attempts, and produced three distinct P1 performance-cost claims before a
  terminal no-yield pass; governance reviewed 540 attributed review sessions.
- Affected QA passed 289 tests with one optional skip before the digest repair,
  then 93 runtime/sandbox tests and exact raw-envelope security regressions.
  Independent review closed every finding. Gate Exceptions: none. Gate Commits:
  `cdcdfd2`, `5e39aca`, `e6d83c9`; intended Final Push is the feature branch and
  draft pull request into protected `main`.

## 2026-08-23 - DAI-021-F1 Restore Continuous Six-Lens R&D Dispatch

- Force-refreshed Hermes gateway definitions, pinned the launchd runtime to an
  internal macOS Python while retaining external state, removed external working
  directory and log dependencies, and required live launchd readiness before
  cron cutover.
- Serialized cron reconciliation, pruned duplicate and obsolete mode jobs,
  refreshed project-profile gateways, and retained exactly one refinement and
  one maintenance job.
- Normalized two malformed canonical tickets that blocked backlog projection.
  An isolated committed-source proof reclaimed six stale attempts, registered
  all six lens workers, and ended at `no_lens_due`; production projection remains
  fail-closed until these ticket fixes merge to protected `main`.
- Affected QA passes 102 tests, ticket validation, shell/Python syntax, and diff
  checks. Independent review found no high- or medium-severity issues; executable
  fake-launchctl coverage for project profiles remains a residual test gap.
- Post-reconciliation union QA passes 127 tests. Final Gate Commits include
  `c4a8f6c`, `57a51bd`, reconciliation commit `2e4ab64`, and reviewed union
  commit `163aada`.

## 2026-08-21 - Complete Guest Compose Tooling

- Added shared Fedora `make` provisioning and an exact idempotent
  `sandbox-vm install-make WORKSPACE` repair that restores each guest's prior
  lifecycle state and does not widen sudo authority. Both managed guests now
  report GNU Make 4.4.1, rootless Podman, and Docker Compose v2.40.3.
- Completed no-cache builds and five-service startup under serialized Podman and
  retained Colima. Postgres, Redis, Prefect, and Vite passed runtime probes; no
  enterprise container mapped the service-account token or ambient Vertex ADC.
- Preserved the original Postgres and Redis volume creation identities in both
  runtimes. Colima was stopped before both Podman guests were restored; the
  development stack and the personal Atuin health endpoint are active again.
- Repeated Django probes truthfully exposed an application-owned shared async
  Redis client defect. Colima also exposed the application's macOS GID 20 build
  collision; a process-local GID 1000 workaround proved fallback operation.
  Neither downstream defect changed dotfiles scope.
- Affected QA passed 106 tests; post-reconciliation union QA passed 319 tests
  with one optional Lima skip, plus Python compilation, diff checks, ticket
  validation, live runtime switching, and independent review. Gate Exceptions:
  none. Gate Commits: `74daa67`, `0597aea`, `c4b1bf3`; intended Final Push is the
  feature branch and draft pull request into protected `main`.

## 2026-08-19 - Pinned Local Embedding Service

- Added and deployed a default-off, loopback-only Qwen3 Embedding 8B service
  backed by exact read-only llama.cpp/model artifacts, private API access,
  semantic readiness, metrics, and launchd restart recovery. Fifty-three affected
  tests and independent post-deployment review passed; release is not applicable.

## 2026-08-18 - PM Kernel Projection Support

- Migrated distribution work records to canonical tickets, switched Hermes
  refinement to deployed `pmctl`, and added default-off PostgreSQL 19 rootless
  Podman configuration with schema-aware migration and health checks.

## 2026-08-16 - DAI-028 Lima Podman Development Runtime

- Made rootless Podman the managed runtime in both Lima workspaces, with pinned
  Docker Compose v2.40.3, a `docker` compatibility shim, enabled user sockets,
  1Password CLI 2.39.0, and Google Cloud SDK 580.0.0. Colima remains stopped as
  an explicit compatibility fallback.
- Forwarded the Keychain-backed service-account token only in workspace-shell
  memory. The replacement immutable account has `Automation` read access and
  operator-approved development-vault read/write access. Host and guest probes see
  both vaults; all 14 locally migrated development-project references resolve
  without exposing values. Their owning repository remains dirty and the migration
  is external drift pending separate delivery. Whole-template `op run` remains
  blocked by existing backlog `DBX-1`, because the configured Databricks item has
  not been provisioned.
- Authenticated guest-private Vertex ADC, pinned its configured quota project,
  proved token minting, and received `vertex-ok` from
  `google-vertex-anthropic/claude-opus-5@default`. The live guest provider object
  was reconciled without replacing other OpenCode settings; the managed template
  already owns the same object for source convergence.
- The enterprise Compose stack remains healthy after 42 hours with `db`, `redis`,
  `web`, `vite`, and `prefect` running. Containers receive neither the service
  token nor ambient Vertex ADC. OCP-35 and OCP-36 prerequisites merged through
  PRs #25 and #24 before DAI reconciliation. Implementation Gate Commits:
  `747f214`, `6797a49`, `990378e`, `c03ca4b`.
- Independent review added a fail-closed rootless check before update mutates a
  guest; an engine reporting `false` now aborts before config, Git, or chezmoi.
- PR #26 merged the reviewed source as `9056a17`; Python 3.12, 3.13, and 3.14 CI
  passed. Both guest source checkouts converged to that commit and retained
  rootless Podman, Compose v2.40.3, 1Password CLI 2.39.0, and the rendered Vertex
  provider. The development guest completed its
  managed update; the personal guest applied DAI targets but its full command
  later failed in an unrelated Hermes catalog hook whose configured backlog root
  is unavailable. Sixty focused closure tests pass.
- The private project's 14 reference changes resolve through the replacement
  service account but remain uncommitted external drift. Existing `DBX-1` still
  prevents whole-template `op run`; neither item is claimed as DAI source delivery.
- New shells use the replacement Keychain token. The prior automation-only service
  account remains active by operator decision to avoid interrupting in-flight
  cycles and shells; `DAI-028-AR2` requires revocation after their migration and
  prohibits expanding the old account's scope.

## 2026-08-12 - DAI-027 Forced Vertex ADC Renewal

- Passed gcloud's explicit default scopes in both hosted and browser modes, which
  disables its stale account-only cache shortcut while retaining positional
  account validation.
- Kept the dedicated Vertex `CLOUDSDK_CONFIG`, ambient override removal, quota
  project repair, and token proof unchanged; normal gcloud profiles remain outside
  the helper boundary.
- Twelve portability tests and independent review passed. Implementation Gate
  Commit: `e6d2da3`. Release is not applicable; intended Final Push is a feature
  branch and draft pull request into `main`.

## 2026-08-11 - DAI-026 Dual Vertex Reauthentication

- Added `vertex-reauth-browser` for automatic local-browser callback without code
  paste while retaining `vertex-reauth` as hosted code-entry fallback.
- Both commands share isolated ADC, positional account validation, canonical-path
  guard, quota-project repair, and token proof. Unknown modes, extra arguments,
  and flag-like configured accounts fail before gcloud runs.
- Twelve portability tests, rendered wrapper execution, shell syntax, and focused
  review passed. Implementation Gate Commit: `be0748d`. Release is not applicable;
  intended Final Push is a feature branch and draft pull request into `main`.

## 2026-08-11 - DAI-025 Hosted Vertex Reauthentication

- Replaced gcloud's localhost OAuth callback with hosted authorization-code entry,
  preventing stale browser tabs from consuming the callback before Google returns.
- Passed the configured account positionally so gcloud validates the returned
  identity, and rejected noncanonical ADC filenames that gcloud cannot renew.
- Preserved isolated `CLOUDSDK_CONFIG`, ambient credential removal, quota-project
  repair, and access-token proof. Focused rendering, isolation, blank-account,
  canonical-path, shell-syntax, and zero-drift deployment checks passed; 12
  portability tests passed. Deployed only the managed helper locally. Existing ADC
  remains expired until the operator completes hosted reauthentication.
- Implementation Gate Commit: `badf3fe`. Release is not applicable; intended Final
  Push is the feature branch and draft pull request into protected `main`.

## 2026-08-09 - DAI-024 Rootless Podman Atuin

- Added one default-empty machine-local Atuin workspace selector. The selected
  Fedora guest alone receives a private Lima `8889`-to-`8888` forward, pinned
  rootless Podman Quadlet, Linux-native named volume, and closed registration;
  project paths are not mounted into the container.
- Cold-exported the stopped Colima volume to a checksummed 8.7 MiB archive,
  restored it into Podman, corrected imported volume-root ownership, and moved
  the unchanged tailnet HTTPS endpoint to host loopback port `8889`. Host,
  selected-workspace, and client-workspace sync passed with 17,169 encrypted
  history records available to the converged clients; new registration is denied.
- Replaced the initial generated-autostart attempt with a sentinel-guarded
  `limactl --foreground` LaunchAgent because Lima's generated plist omits a
  non-default `LIMA_HOME`. Both Fedora workspaces now restart cleanly with one
  exact sudo grant for Lima's cidata parameter read while every general sudo
  command remains denied.
- Colima, Docker Compose, its stopped named volume, and the final cold archive
  remain rollback assets; the Colima LaunchAgent and VM are stopped. Validation:
  55 focused tests, Python/diff checks, both rendered Lima configurations,
  generated Quadlet units, pinned-image health, closed registration, three-client
  sync, both VM restart paths, external-home guarded startup, and stopped-Colima
  health passed. Implementation Gate Commit: `8e669d5`. Release is not applicable;
  intended Final Push is a feature branch and draft pull request to `main`.

## 2026-08-09 - DAI-023 Conditional Lima Home

- Added default-empty machine-local `lima_home`; absolute opt-in values propagate
  as `LIMA_HOME` to every controller-owned Lima operation while teammate defaults
  remain native.
- Added configured-workspace `start` and `stop` under the existing per-instance
  lifecycle lock. Status now reports allocation and free space from configured,
  inherited, or default effective Lima storage.
- Documented sparse migration and rollback. Deployed the Mac mini value to
  `/Volumes/ext/state/lima`; both configured instances passed live readiness and
  Atuin synchronization.
- Validation: 317 tests passed with one optional Lima skip; focused 51-test
  rendering/controller coverage and independent re-review passed. Gate Commits:
  `4a795ea`, `0ad4653`, `28ad56b`, `a01c4a1`.

Historical `Intended Final Push` values record the policy at the time. Current
delivery requires a feature branch and verified draft pull request into protected
`main`.

## 2026-07-31 - DAI-021 Continuous Per-Lens R&D

- Replaced the single global lens slot with six independent source-controlled
  slots. Five ordinary lenses exclude improvement-worker session families;
  `review_session_governance` alone reviews them and audits lens usefulness.
- Added durable per-pass page, source, selected-session, selected-review-session,
  excluded-review-session, and unattributed-session telemetry. Typed federation
  removes out-of-scope candidates before model access. Yield immediately reopens only its lens;
  no-yield retains daily-to-weekly-to-monthly backoff per lens.
- Hermes now fills every eligible lens every five minutes. Noncritical P1-P3
  claims may cross Discovery only with explicit autonomous readiness and no
  material uncertainty; P0 and critical or uncertain work block. Draft pull
  request remains the maximum delivery authority. Implementation, one controlled
  all-source lens pass, targeted deployment, and resumed scheduling completed.
- Autonomous/operator authorization is durable in the improvement ledger, and
  pass telemetry is accepted only from a private scope/manifest receipt derived
  by the typed adapter from the actual filtered pages. Autonomous readiness is
  canonical and bound to the exact worker, opportunity, noncritical risk, resolved
  questions, and that worker's immutable successful lens-pass manifest; replay,
  tampering, missing evidence, and critical risk fail closed.
- Scheduler schema 7 binds pending parallel-lens attempts and completed passes to the registered
  OpenCode session, preventing a reused worker ID from inheriting an earlier
  attempt. Existing improvement-ledger schema 3 now migrates to readiness schema
  4 before integrity validation.
- Added read-only `dbsctr-rnd health` output backed by bounded scheduler activity
  counters, so a completed Hermes cron invocation cannot hide repeated no-op,
  pre-launch-failure, or launch-failure outcomes. Health distinguishes its output
  envelope from scheduler-state schema 7 and reports all six configured lenses.
- Hermes configuration now writes `model.default` without replacing the
  provider-bearing model object and verifies both effective values before
  installing schedules.
- Managed OpenCode permissions expose only the DBSCTR worktree root, and typed
  reconciliation accepts an explicit same-repository linked worktree.

## 2026-07-31 - DAI-016-F1 Autonomous R&D Launch Repair

- Replaced plugin-loading OpenCode session discovery with the supported `--pure`
  metadata path, added bounded invalid-JSON diagnostics, and made every post-claim
  failure release scheduler ownership and terminate/reap its process group.
- Pinned the exact argparse-safe direct-launch and release commands in the Hermes
  supervisor skill. Added a rendered subprocess E2E covering reserve, discovery,
  live process registration, malformed output, setup failure, post-spawn failure,
  cleanup, and a real installed-OpenCode capability check.
- Split federated history bounds to 300 seconds for the 1.26-million-part host
  database and 120 seconds for workspaces. A controlled Hermes run registered
  worker `dbsctr-5b6f2dc3` and session `ses_049adff6dffeRK2xyOrMZGZMe4`, captured
  644 sessions across seven pages with all three sources available, saved a
  truthful insufficient provider evaluation, and persisted a P2 `yield` claim
  while retaining daily cadence. No Discovery or implementation started.
- Affected QA passed 29 R&D, 38 Lima, and 59 downstream tests; independent review
  found no remaining launch findings. Deployed `dbsctr-rnd`, `sandbox-vm`, and the
  active Hermes supervisor skill with empty second dry-runs. Gate Commits:
  `24d0fd0`, `9a251eb`, `4db52d4`. Gate Exceptions: none. Intended Final Push:
  feature branch and draft pull request into protected `main`.

### DAI-016-F2 CI Session-List Contract

- CI proved that OpenCode 1.18.10 returns successful empty stdout when no stored
  sessions exist. Session discovery now treats that response as an empty set while
  retaining fail-closed handling for non-empty malformed JSON. The subprocess E2E
  fixture distinguishes both contracts instead of relying on a populated local
  session database. The complete 29-test R&D suite passed locally, the corrected
  runner was deployed with an empty second dry-run, and Gate Commit `12d83c6`
   updates draft PR 13. Gate Exceptions: none.

### DAI-016-F3 Launch Cleanup Review

- Independent review found reservation-release failure could skip termination of
  an already-started unregistered worker. Failure cleanup now bounds process-group
  termination and reaping before independently releasing scheduler ownership,
  reports combined failures, and bounds blocked-state recording. Regression
  coverage proves cleanup still reaps the process when reservation release fails
  and kills descendants when the process-group leader has already exited.
- The subprocess fixture now emits actual zero-byte stdout for an empty OpenCode
  session inventory while retaining separate malformed non-empty JSON coverage.
- Focused QA passed 31 R&D tests and union affected QA passed 268 tests with one
  optional Lima skip. Final independent review found no remaining runtime defect;
  commits `5aa248a..857e7af`. Gate Exceptions: none.

## 2026-07-30 - V3.35 Documentation Reconciliation

- Made DAI-020, Hermes orchestration, explicit P2/P3 promotion, private history,
  and current protected delivery authoritative in the profile, Product Intent,
  root guide, and runbook. Archived the completed DAI-015 start plan without
  changing its content. No runtime configuration was applied.

## 2026-07-29 - DAI-020 Final Integration

- Added exact-SHA no-fast-forward integration on ephemeral `rnd/batch/<id>`
  branches, operator-confirmed draft-PR publication, atomic P2/P3 promotion, and
  `/dbsctr-integrate`. Enabled 10 MB Herdr pane history with owner-safe private
  daily snapshots and 30-day pruning. Full QA passed 269 tests with one optional
  Lima skip; primary security review tightened recorded-tip, source/base drift,
  and symlink checks. Independent review was unavailable because the reviewer
  sandbox could not read the isolated worktree. Implementation commit: `748265d`.
  Gate Exceptions: none. Intended Final Push: feature branch and draft pull
  request into `main`; local deployment follows verified merge.

## 2026-07-29 - DAI-019 Proposal Priority Governance

- Added migration-safe P0-P3 priority to durable improvement claims. P0/P1 may
  enter Discovery automatically, while P2/P3 remain queued or may be abandoned
  and are visible through the report-only `/dbsctr-backlog` skill. Legacy queued
  claims migrate to P2 and already-active claims to P1. Full QA passed 265 tests
  with one optional Lima skip; fixed-commit audit and independent review found no
  remaining issues. Commits: `3e293b8..3cb3e19`. Intended Final Push: feature
  branch and draft pull request into `main`.

## 2026-07-29 - DAI-018 Adaptive Lens Governance

- Added one recoverable capture-day owner and five fixed versioned R&D lenses.
  Three daily no-yield passes back off to weekly, four weekly passes back off to
  monthly, and a distinct claim or UTC-quarter rollover restores daily cadence
  without expiring claims. Schema-v1 scheduler data migrates to v3 while legacy
  effect analytics remain intact. Full QA passed 261 tests with one optional Lima
  skip; fixed-commit audit and independent review found no remaining issues.
  Commits: `83b0cd8..c834fd3`. Intended Final Push: feature branch and draft pull
  request into `main`.

## 2026-07-29 - DAI-017 CI Determinism

- Limited feature delivery to one pull-request matrix while retaining direct
  `main` push coverage, and increased the generated concurrency benchmark test
  signal to remain above its ten-percent activation threshold under runner
  contention. Independent review found no issues. Commits:
  `a4027d5..079276b`. Intended Final Push: existing feature branch and draft pull
  request into `main`.

## 2026-07-29 - DAI-017 CI Reliability Follow-up

- Preserved bounded-command failures across late macOS process cleanup races and
  made Final Push reuse only the exact same-repository draft PR despite fork
  branch-name collisions. Full QA passed 259 tests with one optional Lima skip;
  fixed-commit audit and independent review found no remaining issues. Commits:
  `6446290..c7d9981`. Intended Final Push: existing feature branch and draft pull
  request into `main`.

## 2026-07-29 - DAI-017 CI Portability

- Split deterministic rendering checks from external-tool integration checks,
  kept Lima validation capability-optional, and made pinned OpenCode parser
  validation required in CI. Full QA passed 258 tests with one Lima skip;
  fixed-commit audit and independent review found no remaining issues. Commits:
  `fc20e0f..ae54056`. Intended Final Push: existing feature branch and draft pull
  request into `main`.

## 2026-07-28 - DAI-017 PR-Only Protected Delivery

- Protected configured `main` from direct cycle delivery while retaining
  automatic Gate Commits on isolated or existing published teammate feature
  branches. Same-repository draft PR identity now separates repository ownership
  from the authenticated collaborator account.
- Protected-base advancement requires one exact reconciliation merge and fresh
  evidence for every required gate. Affected QA passed 189 tests with one existing
  skip; fixed-commit audit and independent review found no remaining issues.
  Commits: `706711d..b7dedfe`. Intended Final Push: feature branch and draft pull
  request into `main`.

## 2026-07-28 - DAI-016 Hermes-First Orchestration

- Installed checksum-pinned Hermes `0.19.0` with isolated authenticated host,
  personal, and client profiles; configured Codex `gpt-5.6-sol`, bounded canonical
  backlog roots, profile-local cron/Kanban state, and reservation-bound direct
  OpenCode Discovery launch without Herdr scheduling authority.
- Host and both guest gateways passed inference, restart, receipt, and active-job
  checks before native launchd retirement. Guarded global cleanup and shared DVC
  cache relinking reclaimed about 75 GiB while preserving dirty active work.
  Affected QA passed 193 tests with one existing skip. Commits:
  `269125b..dc6d284`. Intended Final Push: `origin/main`.

## 2026-07-27 - DAI-015 Native Tailnet Guest Access

- Added default-off Tailscale settings and stdin-only one-off enrollment without
  committed keys, tags, peer names, account identifiers, or secret references.
  Managed Fedora guests use checksum-pinned `1.98.9` static clients, private
  mode-`0700` state/runtime directories, and persistent rootless userspace
  services; guest `sudo`, root SSH, kernel TUN, routing, and DNS stay unchanged.
- Affected and full QA passed 239 tests with one unrelated skip. Both configured
  guests enrolled under separate private tags, remained online with active user
  services, accepted ordinary SSH and native Herdr `0.7.5` attach, and retained
  compatible persistent Herdr servers. Tailnet policy validation passed an
  owner-only grant plus a negative SSH assertion, with zero reusable auth keys.
  Intended Final Push: `origin/main`.

## 2026-07-26 - DAI-014 Direct Guest Herdr Entry

- Workspace shell aliases now launch guest Herdr when called without arguments;
  explicit commands and direct `sandbox-vm shell` behavior remain unchanged.
- Added checksum-pinned Bash preexec `0.6.0` so Atuin history hooks and Starship
  share one dispatcher. Affected QA passed 64 tests, and both configured guests
  loaded the Atuin widget, history hooks, and rendered Starship prompt in a PTY.
  Intended Final Push: `origin/main`.

## 2026-07-26 - DAI-013 Durable Guest Atuin

- Added checksum-pinned Atuin `18.17.1`, guest-only non-secret sync configuration,
  and interactive Bash initialization for every configured Lima workspace.
  Machine-local sync addresses flow through the existing workspace configuration;
  login, session, and encryption keys remain isolated inside each VM.
- Affected QA passed 64 tests plus Python, Bash, installer, JSON, and chezmoi
  validation. Both configured guests retained their existing authentication,
  completed a live sync, and loaded the Atuin search binding in a pseudo-terminal.
  Recreated guests require one explicit login. Intended Final Push: `origin/main`.

## 2026-07-26 - Provider-Native Evaluation Delivery

- Extended the existing weekly worker with a terminal schema-v2 receipt and one
  typed report save. Dedicated private tables atomically persist exactly five
  unused cycles, source/capture/page/member evidence, required and optional
  metrics, confounders, and sanitized recommendations.
- Added source-local privacy epochs, eight-day replay quarantine, changed-epoch
  and explicit-forget backup purge, semantic backup/restore validation, and
  capture-independent replay. The existing cadence and DAI-011 one-capture
  continuation path remain unchanged. The first real report is tracked as
  DAI-012-F1 until five eligible activated cycles exist. Independent review
  verified selective backup retention and bounded one-use receipts with no
  remaining material findings.

## 2026-07-26 - Provider-Native Evaluation Discovery

- Defined weekly helper-derived five-cycle evaluation, terminal capture receipts,
  dedicated atomic report persistence, loaded activation identity, deterministic
  membership, and privacy-epoch quarantine/forget behavior.
- Kept DAI-011 schema-v2 federation, one-scan continuations, concurrency, source
  deadlines, transient retention, and weekly cadence unchanged. Implementation
  and deployment remain pending. Intended Final Push: `origin/main`.

## 2026-07-26 - DAI-011 Federated R&D Reliability

- Replaced repeated live history scans with one private immutable capture per
  source and capture-backed continuation. Host and configured VM sources now run
  concurrently with configured ordering, per-source 120-second deadlines,
  aggregate output bounds, exact capture/query/database identity, active-worker
  exclusion, descriptor-safe VM lifecycle locks, and 24-hour transient retention.
- Removed the invalid 30-second aggregate typed timeout, normalized runtime-health
  tool output, independently verified configured source order, and canonicalized
  manifest identity through scalar page digests to avoid Python/JavaScript number
  serialization drift.
- The autonomous command now uses 100-item pages, treats its captures as pass
  evidence instead of resaving namespaced cohorts against a changing database,
  and may run only read-only `gh issue list` and `gh pr list` forms without an
  operator. All other GitHub operations remain confirmation-gated.
- Live deployment read the host and both configured workspaces through the
  installed typed adapter over 19 pages in 51.92 seconds. The final controlled worker
  completed five full capture pages, performed repository duplicate checks,
  claimed one sanitized proposal, and reached the required Discovery pause. Its
  worker record, isolated scheduler files, and presentation tab were explicitly
  cleaned afterward.
- The live gate also exposed an already hung launchd watchdog. Runner dependency
  commands now expire after 180 seconds; the operator approved restarting only
  that managed service, whose replacement exited zero, and manual reconciliation
  returned no events. Production cadence remains weekly and unhalted with its
  prior next-eligible timestamp. Release is not applicable. Gate Exceptions: none.
  Intended Final Push: `origin/main`.

## 2026-07-26 - DAI-010 Guest Terminal Parity

- Added Linux-only managed Bash startup and the personal Starship prompt while
  keeping host terminal targets under the personal chezmoi source. Starship
  `1.26.0` installs from a checksum-pinned archive with atomic replacement.
- Declared Catppuccin through OpenCode's supported `tui.json` configuration and
  propagated the visual theme to guest Herdr without mutating OpenCode runtime
  state or importing host credentials, Homebrew paths, or workstation-only plugins.
- Applied the exact committed tree to both configured guests. Chezmoi verify,
  Bash syntax, Starship config identity, version, and resolved OpenCode theme
  passed in each workspace; host verify and no-overlap checks passed.
- Validation: 214 passed, 1 skipped; rendering, shell syntax, checksum install,
  live host/guest apply, and independent review passed after hardening Linux
  ignore rules and atomic installation. Release is not applicable. Existing
  accepted risk `DAI-007-AR1` is unchanged. Intended Final Push: `origin/main`.

## 2026-07-25 - DAI-009 Dynamic Workspace Shell Aliases

- Added optional unique `shell_alias` values to version 3 workspace
  configuration. Invoking a configured alias follows the same validated path as
  `sandbox-vm shell WORKSPACE` and preserves command arguments.
- Added chezmoi reconciliation for machine-local alias symlinks. Apply refuses
  unmanaged collisions and removes only stale links still targeting the managed
  controller.
- Configured and applied two machine-local aliases. Both commands reached their
  configured guests, host chezmoi is drift-free, and workspace health passed.
- Validation: 212 passed, 1 skipped; Python compilation, rendered shell syntax,
  template rendering, sanitation, local apply, alias smoke tests, and direct
  security review passed. Release is not applicable. Existing accepted risk
  `DAI-007-AR1` is unchanged. Intended Final Push: `origin/main`.

## 2026-07-25 - DAI-008 Dynamic Workspaces

- Replaced fixed public sandbox identities with a version 2 machine-local list
  of arbitrary workspace names, instances, host-to-guest mappings, read/write
  modes, optional Git submodule protection, optional references, federation,
  and a configured Build destination.
- Replaced two duplicated Lima templates and shell wrappers with one generic
  renderer and bounded `sandbox-vm render|validate|shell|create|update`
  commands. Dynamic federation and typed handoff now validate configured source
  IDs rather than a fixed source count.
- Migrated this machine's untracked TOML without changing existing VM names or
  mounts. Full host apply succeeded, obsolete generated targets were retired,
  both configured templates passed bounded Lima validation, workspace health
  passed, and host `chezmoi status` is empty.
- Validation: 208 passed, 1 skipped; Python compilation, template rendering,
  sanitation, dry-run/apply, no-drift, and direct security review passed.
  Independent review was unavailable because its external-worktree policy
  denied access. Existing accepted risk `DAI-007-AR1` is unchanged. Release is
  not applicable. Intended Final Push: `origin/main`.

## 2026-07-24 - DAI-007 Lima Sandbox

- Added two isolated, locally named Fedora Lima runtimes, explicit host mounts,
  VM-local Herdr/OpenCode state, bounded updates, sparse allocation reporting,
  and protected submodule paths in one configured workspace.
- Added source-namespaced federated history with strict scalar schemas, filter-
  bound continuation identity, canonical manifest integrity, and bounded source
  availability. Host deployment and runtime probes remain active.
- Added VM lifecycle surfaces for the two configured instances while guest Herdr
  and OpenCode keep native names. Removed the inherited host-home mount and added a boot-time
  systemd verifier that reapplies protection before publishing readiness after
  live VZ validation exposed both defects.
- Live Fedora provisioning also proved Lima preserves the macOS account UID;
  guest identity now binds to the unique `.guest` home instead of assuming UID
  `>=1000`.
- Deployment: recreated the protected workspace from the corrected template and verified
  initial boot plus cold restart. Both declared roots remained writable, the
  inherited home mount was absent, every protected submodule and Git metadata
  overlay was read-only, sudo was non-executable, and OpenCode stayed gated on
  the boot verifier. Sparse host allocation was about 2.01 GB.
- Created the writable workspace and verified its single writable root, absent
  inherited home mount, non-executable sudo, isolated empty database, tools, and
  boot verifier before and after a cold restart. Sparse allocation was about
  2.01 GB; live three-source federation and stopped-workspace restoration passed.
- Kept the wrapped real executable basename as `opencode` so Herdr can detect,
  track, and restore auto-approved guest sessions.
- Final recreation verified Herdr detects wrapped OpenCode as canonical and
  reports it idle with `--auto`; after a cold restart Herdr restored the exact
  workspace, tab, and pane. Session-ID resume remains pending authenticated use
  because the smoke session never acquired an eligible OpenCode session ID.
- Workspace shell commands now default guest shells to portable `xterm-256color`
  instead of inheriting unavailable host-specific terminfo such as
  `xterm-kitty`; `LIMA_TERM` remains an explicit override.
- Final authenticated restart restored exact OpenCode session identity in its
  original workspace, tab, and pane with the canonical `opencode --auto`
  process. All three federated sources remained
  available. The operator explicitly accepted broader work-account credential
  scope as `DAI-007-AR1`, owned by the operator and reviewed by 2026-08-18 or
  before rotation; VM controls and provider repository authorization compensate
  until a repository-scoped credential is available.
- Final gates: immutable lifecycle audit and independent review found no issues;
  207 tests passed with 1 skipped; live sandbox health and maintenance contracts
  passed. Deployment credential scope remains failed with approved accepted risk
  `DAI-007-AR1`. Intended Final Push: `origin/main`.

## 2026-07-22 - DAI-006 Recovery Health

- Recovered large sessions with the proven prompt-free OpenCode mini interface,
  explicit project identity, no visible-history replay, a 120-second readiness
  window, and unchanged exact-pane/argv ambiguity rejection.
- Watchdog reconciliation now emits bounded JSON and exits nonzero for degraded
  events, including durable blocked workers that still have a visible Herdr
  agent. Healthy, recovered, and lock-contended runs remain zero.
- Validation: 14 R&D tests passed on Python 3.12, 3.13, and 3.14; rendered Python
  parsed, exact chezmoi verification passed, and independent review found no
  remaining issue. Gate Commits: `7606dac`, `c5a82e7`, `d567eb4`, `e3ab763`,
  `838a8ea`, `8fd16f0`. Gate Exceptions: none.
- Deployment: exact runner apply recovered worker `dbsctr-97efefcc` into stable
  single-pane `w7:t2M`; exact mini argv remained idle and a repeated watchdog
  returned no events. Launchd run 1122 exited zero. Weekly cadence remains
  unhalted with its next eligible tick on 2026-07-27. Release is not applicable.
  Intended Final Push: `origin/main`.
- Delivery correction: DAI-006B recomposed the reviewed final tree from the
  advanced `origin/main` after Final Push safely rejected an unrecorded upstream
  merge commit; no history was rewritten and no evidence guard was bypassed.
  Recomposed Gate Commit: `63a9c34`.

## 2026-07-19 - DAI-004 Adaptive Cadence

- Added bounded human/JSON analytics, authoritative failed outcomes, immutable
  merge references, exactly-once benchmark effect finalization, deterministic
  monthly cohorts, and one-step weekly, twice-weekly, and daily cadence decisions.
- Added a durable private scheduler SQLite ledger with semantic integrity,
  transactional spawn reservations, a hard three-worker cap, persistent
  three-failure/malformed-state halt, and history-preserving manual reset. The
  fixed daily launchd tick now evaluates cadence without rewriting TOML or jobs.
- Pending merges, incomplete/insufficient effects, and active work are reported
  but excluded from the denominator. Cost is reported when authoritative and
  never controls cadence or safety; ordinary workers remain draft-PR-only.
- Validation: 17 distribution tests and rendered compilation on Python 3.12,
  3.13, and 3.14 passed, covering concurrent admission, thresholds, retry
  history, halt/reset, malformed state, exact finalization, pending/incomplete
  exclusion, regression, and report-only cost. Independent review was unavailable
  because the reviewer could not access the isolated worktree; direct primary
  review hardened ownership, durability, event semantics, and worker identity.
  Gate Commit: `b0568dc`. Gate Exceptions: none. Deployment: exact runner apply;
  live analytics conservatively observed three historical failures, then explicit
  reset restored an unhalted weekly schedule while preserving those events. The
  first complete real 30-day effect remains scheduled. Intended Final Push:
  `origin/main`.

## 2026-07-19 - Adaptive Cadence Discovery

- Approved future CLI/JSON analytics and a private monthly cadence ladder with
  immutable outcome events, transactional three-worker admission, repeated-
  failure halt, manual reset, unchanged user TOML, and report-only cost.
- Validation: 52 affected tests, diff checks, and two independent review rounds.
  Contract Gate Commits: `dcea012`, `bacdaaa`, `7c336b0`, `a02bfce`. Gate
  Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-18 - DAI-005 Native OpenCode R&D Scheduling

- Replaced Hermes gateway, cron, supervisor skill, updater, and runtime ownership
  with an opt-in launchd spawner and watchdog around Herdr, OpenCode, and the
  existing DBSCTR ledger. Shared scheduling defaults remain disabled.
- Preserved fresh full-history workers, single-pane terminal ownership, explicit
  Discovery proceed, exact-session recovery, and human-merge-only draft PRs.
- Normalized custom Build IDs to lowercase filename-derived `build-gpt` and
  `build-claude`; model selection no longer masquerades as agent selection, and
  Claude delegation remains hard-limited to Bedrock Sonnet 5 subagents.
- Validation: 160 passed, 1 skipped; enabled/disabled rendering, plist parsing,
  real Herdr 0.7.3 nested responses, exact registration, fallback cleanup,
  recovery ambiguity, PR reconciliation, and independent review passed.
- Deployment: launchd loaded the 09:00 spawner and 300-second watchdog; worker
  `dbsctr-bdfc3d4d` registered in single-pane `w7:t1A`, began full-history
  review, and a repeated watchdog run was a no-op.
- Retirement: both Hermes cron jobs, gateway, Herdr integration, updater,
  executable, `~/.hermes`, and source-owned reconciliation state are absent.
  Gate Exceptions: none. Intended Final Push: `origin/main`.
- Delivery correction: DAI-005B recomposed the reviewed final tree from
  `origin/main` into one fully recorded Gate Commit after DAI-005 Final Push
  rejected unrecorded intermediate commits.

## 2026-07-18 - DAI-003G Full-History Improvement Lenses

- Changed autonomous R&D from one unreviewed page to every sanitized history
  continuation with no reviewed-status filter. Review markers remain available
  only as filters and are never changed by autonomous lens runs.
- Required a bounded running shortlist and a plain-language evidence, impact,
  interface, and non-goal summary before any claim or Discovery questions.
  Correlation remains supporting evidence rather than a standalone proposal.
- Refreshed validated live cohort evidence during history save while preserving
  archive-only members, so existing incomplete archives cannot erase richer live
  metrics and retained sessions remain replayable.
- Validation: 130 passed, 1 skipped; compilation, diff checks, mixed live/archive
  persistence, command rendering, independent review, targeted deployment, and
  live full-history worker startup passed.
- Deployment: managed helper and `/dbsctr-improve`; stale first-page Discovery
  worker abandoned and replaced by registered worker `dbsctr-4f6c2a91` in its own
  tab. Gate Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-18 - DAI-003F R&D Runtime Hardening

- Added one persistent single-pane Hermes console and one final single-pane tab
  per OpenCode worker. Argv-safe OpenCode starts in a disposable staging tab so
  Herdr's required split never remains in the operator layout.
- Added the managed user-local binary directory to launch and worker PATH, and
  accepted colon-form Herdr workspace, tab, and pane presentation IDs without
  widening worker, session, or cycle identifiers.
- Added exact resumed-process fallback reconciliation using recorded workspace,
  tab, pane, one-pane topology, physical cwd, and foreground argv.
- Validation: 116 passed, 1 skipped; rendering, Python compilation, diff checks,
  independent review, targeted deployment, quoted-command and real Herdr staging
  smokes, exact-session resume, and repeated watchdog checks passed.
- Deployment: helper, supervisor, watchdog, and LaunchAgent plist applied without
  restarting Herdr. Explicit worker PATH is active now; LaunchAgent PATH applies
  at the next normal Herdr restart. The worker reached private review, then a
  separate concurrent-database snapshot issue blocked persistence for follow-up.
- Gate Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-18 - DAI-003 Autonomous R&D Loop

- Replaced the fixed review session with one fresh native-Build OpenCode tab per
  daily run in a managed Herdr workspace, while preserving global private review
  and limiting public changes to this source.
- Added transactional non-expiring worker, opportunity, scope, recovery, and PR
  outcome state to the private SQLite ledger, with exact-session autoheal and
  explicit retry or abandonment after three failures.
- Added a five-minute zero-token watchdog gate, isolated GitHub degradation,
  capability-first Discovery workflow, branch-only `draft_pr` delivery, and
  Final-Push-only verified PR binding. Automatic merge, ready, release, and
  deployment remain impossible.
- Added README quickstart and the complete Hermes operator runbook.
- Validation: 157 passed, 1 skipped; render, shell, Python compile, resolved
  OpenCode config, draft-only local-remote fixture, independent review, targeted
  deployment, gateway, cron, Herdr, and empty-ledger health checks passed.
- Deployment: local managed targets; Hermes jobs `e4ccd3101611` and
  `e3290c4b76b8` active. Gate Exceptions: none. Intended Final Push:
  `origin/main`.

## 2026-07-17 - DAI-002 Hermes Supervisor PoC

- Added opt-in Hermes bootstrap, gateway supervision, Herdr integration, daily
  DBSCTR review scheduling, checked updates, and machine-local repository policy.
- Bound reviews to one dedicated native Build session and fail closed on
  ambiguous identity, custom primaries, unrelated permissions, or new authority.
- Added bounded `Allow once` handling for review persistence and compaction only
  after successful persistence.
- Added runtime self-repair when the Hermes launcher cannot report a version.
- Validation: 149 passed, 1 skipped; rendered shell and plist checks passed;
  managed dry-run reported no drift.
- Runtime smoke: cron execution `314956082b7d40f791a390fe2fe10d84`
  marked 3 sessions and 1 cycle reviewed, then compacted only the dedicated
  worker from 15.3K to 3.2K tokens.
- Gate Exceptions: none.

## 2026-07-13 — v0.1.0

- Added a standalone public chezmoi source for DBSCTR V3.10, OpenCode, and
  Herdr configuration.
- Added curated machine-local TOML overrides without committed account IDs,
  credentials, or paths.
- Added opt-in 1Password session integration and a credential-free macOS Aqua
  LaunchAgent.
- Added installation, preview, cutover, rollback, update, and retirement
  guidance.
- Validation: 92 passed, 1 skipped; JSON, shell, plist, public-safety, parity,
  and runtime checks passed.
- Independent review found no remaining cutover blocker.
- Deployment restored Herdr workspaces under `dev.dotfiles-ai.herdr-server` but
  required a visible server restart.
- Gate Exceptions: none.
- Intended Final Push: `origin/main`.

## 2026-11-18 — macOS workstation retirement

- Initiative: macos-workstation-retirement; 4 slices, one release group;
  DAI-035 delivers `retire-workstation-source`.
- lima subsystem (sandbox-vm, lima/ templates, sandbox.json, atuin-workspace
  agent + loader, sandbox data keys, aliases, LIMA_SANDBOX.md + README/UPDATES
  sections) deleted.
- All darwin LaunchAgents and loaders deleted, including the herdr-server
  LaunchAgent chain (plist, loader, responsibility supervisor builder and C
  source); configure-pm-postgres darwin path removed (linux quadlet path
  retained); pm-postgres-backup/baseline host scripts removed with it (backup
  gap accepted under INT-005); CV lima execution environment removed (engine
  subcommand dispatch, local_engine.py, engine/lima.yaml).
- Tests reconciled: test_lima_sandbox.py, test_continuous_validation_engine.py
  removed; retired-subject cases dropped and surviving contracts trimmed across
  herdr_launchagent, portable_distribution, dbsctr_knowledge_store, dbsctr_rnd,
  opencode_control_plane, history_projection_refresh, dbsctr_lifecycle.
- Verified survivors with live VM consumers: state-root-exec,
  install-dbsctr-embedding, enable-pm-postgres, enable-atuin-server,
  remote-* install scripts, herdr-server-owner + herdr-host build path
  (sealed-config owner_executable consumer), dagger _local_engine.
- Deployment: mini teardown (agents booted out, drift obsidian agents
  removed, dotfiles-ai config retired) + VM convergence on main.
- Validation: suite green; VM apply clean; both quadlets healthy.
- Gate Exceptions: pm-postgres backup gap accepted (INT-005; pm-kernel
  refactor session owns the follow-up).
- Intended Final Push: `origin/main`.
