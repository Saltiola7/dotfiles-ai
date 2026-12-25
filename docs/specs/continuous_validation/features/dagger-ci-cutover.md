# Dagger CI: module, parity and publication

The [delivery DAG](../../../initiatives/dagger-ci-cutover/README.md#delivery-dag)
assigns three sequential draft PRs to continuous validation. **Foundation**
landed in #500. **Parity** has a separate gate plan and launch review.
**Publication** needs readiness review after Parity is delivered.
All three are elevated risk under the [Engineering Profile](../PROFILE.md).
Hosted requirements govern throughout. The runner owns execution, the
publisher owns CI statuses and Lifecycle owns independent verification.

Terms:

- **Check**: one native Dagger check function that takes no argument and validates the committed tree.
- **Shard**: one of the four suite partitions of the existing shard map.
- **Receipt**: the stored result of one check for one exact source identity.
- **Publisher**: the service that turns valid receipts into forge statuses.
- **Registered CI identity**: the only identity whose statuses count.
- **Selective suite**: the affected checks that gate a pull request.
- **Snapshot**: a committed tree exported from Git objects, with the manifest that digests it.
- **Staged workspace**: the module root plus one snapshot and its run record; the only input a check reads.

## Foundation

`dagger-ci-foundation` (INT-001, 008, 019, 020, 022, 025, 032, 033, 034).
The first demonstration is the existing Python 3.14 partition **0** on
native ARM64. Use the [managed executor](../../dotfiles_ai_distribution/features/ci-executor-bootstrap.md)
and one expensive admission. F1–F3 can be investigated independently.
Start the census early: its results determine what F1 needs to run F3.
Join them in the staged workspace and the executor-run command below.
Prepare the R and I contracts without issuing credentials or publishing
statuses.

### F1 — native checks and toolchain

- The module lives in `.github/ci/dagger/`: `dagger.json`, the module's own
  `pyproject.toml` and `uv.lock`, `src/dotfiles_ci/` and the workspace
  `.dagger/lock`. Its checks are `contracts`, `shard-0` to `shard-3`,
  `aggregate` and `full`; each takes no argument. `partition(shard)` is a
  plain function returning that partition's `manifest.json` and `junit.xml`.
  Test commands exist only in `src/dotfiles_ci/toolchain.py`, which imports
  no SDK, so the repository's own tests compare them with `test.yml`.
- Require managed CLI, Python SDK and engine `0.21.10`, verified platform
  and private socket before loading the module. Refuse a different ambient
  CLI. Use `dagger --lock=frozen check --list` to verify discovery and
  `dagger --lock=frozen check shard-0` for the first partition in the
  prepared workspace. Require an exact match, native `@check`, terminal
  evaluation and a verified result. An empty match, a built graph or a
  connection proves nothing. Preserve failures at the caller.
- Build from `registry.access.redhat.com/ubi10/ubi` resolved by digest for
  the selected platform. Freeze Dagger lookups and verify downloaded tool
  artifacts by platform-specific digest. Pin inputs outside Dagger lookup
  coverage separately, including package versions and dependency locks.
  Record the resolved inventory. Missing pins, unexpected architectures or
  lock misses fail before workload execution. Refresh pins only by review.
- Match [`test.yml`](../../../../.github/workflows/test.yml): standard stable
  CPython 3.14.10 for both parent and `python3`, uv 0.13.15, the frozen root
  test group, Node 26.12.1, Bun 1.4.4, chezmoi 2.74.1, Worktrunk 0.83.0,
  OpenCode 1.19.4 with its native test opt-in, Git 2.56.1, perl, patch, jq,
  Podman for its Quadlet generator, a machine ID, an ordinary lane user, shell,
  archive and process tools, and libseccomp. Verify actual binaries. No UBI 10
  repository ships bubblewrap, which the hosted runner gets from Ubuntu
  and this repository's evidence isolation needs at `/usr/bin/bwrap`, so
  the toolchain builds upstream 0.9.0 from its release tarball, non-setuid.
  UBI 10 ships Git 2.52.1; the Forgejo transport requires at least 2.56.0
  with `git credential capability` and the hosted image carries 2.56.1, so
  the toolchain builds that release into `/usr/local`, the first trusted
  path the transport reads, without its optional Rust parts. Git 3.0 makes
  Rust mandatory, which is a retirement signal for this build.
  Every archive is checked against a recorded SHA-256 before use: published
  checksum files for Node, Bun, chezmoi and Worktrunk, whose chezmoi amd64
  and both Worktrunk values equal the ones `test.yml` pins, and for
  bubblewrap and Git a digest recorded after the detached release signature
  verified. The Git signature covers the uncompressed tar, and its signer's
  key was read from two directories. Every `dnf` package name is checked
  against the repositories the pinned image enables. The module runtime's own uv is set to the same 0.13.15
  through `[tool.dagger]`, because the SDK's bundled 0.10.3 predates the
  module lock's revision (operator decision, 2026-12-15). Its build backend
  is constrained to `uv_build` 0.8.24, so no module load resolves from an
  open range. The SDK interpreter is independent of the selected test
  Python. The hosted empty pytest option/plugin environment is preserved.
  The isolation probe no longer runs in the build: as root in a filtered
  exec it was refused on the executor and said nothing about the lane. The
  lane's gate runs it as the lane user, in the lane's own exec, before the
  first test (see "What a container asks of the lane"). The dependency
  cache volume is mounted at `/opt/uv-cache` and named for the dependency
  step alone: under `/root` the lane user could not stat it, lsof warned,
  and the workspace removal checker refused its own inventory in the
  container.

### Interfaces delivered in Foundation

**Staged workspace.** The owner side composes a directory without `.git`:
the module files at its root, `source/` with the exported commit, and
`snapshot/snapshot.json` plus `snapshot/run.json`. The run record holds
`run_id`, `attempt` and the manifest digest. The module re-checks that digest
with its own `hashlib` before building anything.

**Executor-run command.**
`private_dot_config/dotfiles-ai/continuous_validation/ci_executor_run.py`
uses only the standard library.

```text
python3 -I <checkout>/private_dot_config/dotfiles-ai/continuous_validation/ci_executor_run.py \
  --run --checkout <clean checkout> --commit <commit> [--base <commit>] \
  --check <check> --run-id <digits> --attempt <digits> --output <new private directory>
```

- Owner side: the checkout must be exactly the requested commit, clean, with
  a GitHub origin; otherwise nothing else runs. The commit is exported with
  `ci_shard.py snapshot`. The module root is compared file by file with the
  commit. The archive's digest travels in the `sudo` argument vector, the
  archive on standard input.
- CI side, through `sudo -n -H -u ci-executor` with the installer's pattern:
  the user must be the CI user. The archive is verified and unpacked without
  links, parent paths or special files. One run is admitted at a time; a
  live holder makes it busy, a dead holder's lock is reclaimed. The free
  space must stay above the bootstrap floor. The CLI, SDK and engine must
  each report `0.21.10` on `linux/arm64` through the private socket. Every
  Dagger call uses `--lock=frozen`, because the CLI's default lock mode is
  `disabled` and it consults the lock only under an explicit mode; this
  command is therefore the only supported way to run these checks. The
  CLI lists checks by their workspace path, `dotfiles-ci:shard-0`; the
  check must appear in `check --list` exactly once and the run then targets
  the listed name. A run ends after six hours. The answer is one JSON
  line and, when the run completed, an evidence archive with the partition's
  files and the full logs: `ci-results/pytest-<python>-<worktrunk>-<shard>/`
  holding `junit.xml` and `manifest.json`, as the hosted workflow uploads
  them, and `logs/`. The pinned CLI writes a directory's contents into
  `--output` and adds no directory of its own (executor census, 2026-12-17),
  so the command names that directory itself. Nothing stays on the executor
  unless `--keep` is given.
- Exit status: `0` the check passed; `1` it did not pass, because it failed,
  its lane refused it or it was stopped and the stop was recorded, the
  record's `cancelled` saying which; `2` the owner side refused before any
  handoff.

**Refusals.** Each names one condition and stops the run.

| Stage | Reasons |
|---|---|
| Prove the checkout | `checkout_unreadable`, `commit_unresolved`, `checkout_head_differs`, `checkout_not_clean`, `origin_is_not_github`, `invalid_run_identity`, `output_exists` |
| Export and compose | `snapshot_failed`, `module_missing_from_commit`, `module_files_differ_from_commit`, `ci_credential_required`, `ci_sudo_refused`, `ci_phase_refused` |
| Accept the handoff | `not_ci_user`, `invalid_request`, `stage_id_reused`, `stage_digest_required`, `stage_digest_mismatch`, `stage_too_large`, `stage_destination_exists`, `unsafe_stage_path`, `unsafe_stage_member`, `stage_inventory_not_ordered`, `stage_layout_invalid`, `stage_contains_link`, `stage_contains_special_file` |
| Admit and prove the executor | `executor_busy`, `admission_unavailable`, `insufficient_free_space`, `engine_socket_missing`, `engine_socket_exposed`, `cli_identity_mismatch`, `cli_platform_mismatch`, `engine_identity_mismatch` |
| Run | `check_not_discovered`, `check_timed_out`, `evidence_too_large` |
| Stop a run | `cancelled`, `cancellation_unsettled` |

An explicit stop is `SIGTERM`, `SIGINT` or `SIGHUP` to the owner command. The
owner records the request, forwards it to the CI side and stays for its
answer, so the stop is recorded (`run-14`, 2026-12-17; until then the owner
died first and nothing was recorded); a second request keeps the signal's
default meaning. Each child of the CI side runs in its own process group,
so a stop terminates exactly that run,
waits until the group is gone and kills a child that ignores the request
after a twenty-second grace. The result records the signal, the cleanup
still runs, and the engine is never signalled. Holding admission also means
no other run is active, so stages left behind by killed runs are removed; a
stage the owner kept is marked and never swept.

`ci_shard.py snapshot` likewise refuses a non-GitHub-shaped repository name,
an unavailable Git object, a link or submodule, a non-UTF-8 path, an
unordered inventory and an existing output. `run` and `verify` with
`--snapshot` refuse a missing or mismatched trusted digest, a non-canonical
manifest, a malformed inventory, a source that lacks, adds or alters a file
or its executable bit, evidence written inside the source, and any file the
tests leave behind other than the caches the test frameworks write at the
project root: `__pycache__`, `.pytest_cache` and Hypothesis's `.hypothesis`.

**Build finding for Parity.** The approved Foundation text had the existing
runner control evaluation. That runner executes as the developer and cannot
reach the CI user's private socket, so Foundation delivers the executor-run
command with its own single admission instead. The repository adapter and
runner are unchanged in this slice. Routing checks through the runner as the
CI user, with interactive priority, is scheduling design and belongs to P3;
reconcile it in Discovery before Parity launches.

### F2 — capability and privilege census

Use the same tracked test-module inventory and actual collection as F3.
Include shared fixtures, subprocesses, opt-in installed tools and all
non-pytest steps in the [workflow inventory](../../../initiatives/dagger-ci-cutover/README.md#workflow-coverage-and-telemetry).
Map each trigger and matrix obligation to a native check or named hosted
role. Record every module, including ordinary ones, once with all its
requirements. Reconcile added, deleted, skipped and uncollected modules.

| Capability | Proof required on the target |
|---|---|
| Ordinary process or installed tool | Real binary, environment, invocation and outcome; no silent capability skip |
| Filesystem or process isolation | Real evidence-isolation tests, bubblewrap namespaces and seccomp behavior |
| Local sockets and services | Required Unix or loopback exchange and bounded shutdown |
| Container or nested runtime | Actual operation in the disposable workload; no borrowed host control socket |
| Service manager and cgroups | Real boot, lingering, restart and verification for the systemd smoke |
| Unknown or unsupported | Named gap, affected checks and owner; never classify as ordinary or passing |

Inspect the test and fixture paths, then exercise representative operations
unprivileged first. Record the failure, minimum extra capability, approved
execution class and observed result for each escalation. Use only trusted
owner material for local privileged qualification. A fork, other actor or
unverified origin cannot enter that lane. Keep rootless Podman; a demonstrated
gap and separate owner decision are prerequisites to rootful execution.
Preserve all obligations even when the gap affects only a later shard.

Store detailed results privately and report sanitized counts by class,
gaps and the proposed exception inventory. Feed H with concrete privilege
needs, isolation boundaries and unresolved exposures. An unresolved need
in partition 0 blocks Foundation; any unexplained loss blocks Parity.

#### Escalation records

One row per reviewed escalation. A check joins `PRIVILEGED_PARTITIONS` or
`PRIVILEGED_CHECKS` only through a row here, and the row is complete once
the run is observed. What the switch does, measured on the pinned engine
(2026-12-16): its mode lifts the engine's syscall filter, under which no id
can create a user namespace, root included; and it grants the whole
capability set, as ambient capabilities, to whichever id the engine starts.
The lane therefore enters as root and becomes the ordinary user itself,
clearing permitted, effective, ambient, inheritable and bounding capabilities
(owner decision of 2026-12-25: no passwordless sudo for the lane user), and its
gate refuses to run until the user holds none and the evidence sandbox
opens. A user that arrives with a capability cannot open the sandbox at all.
The results below are the real module in a real engine, the pinned image
under rootless Podman, at `545f2c11`, the final code head of this
slice, and the executor's own runs complete the rows.

| Partition | Failure observed unprivileged | Minimum extra capability | Approved execution class | Observed result |
|---|---|---|---|---|
| 0 | `run-04`, 2026-12-16: 73 tests passed, then `evidence isolation: checkout_isolation_unavailable`; no id can create a user namespace under the engine's filter. `run-06`, 2026-12-16: the same 73 and the same verdict for the opposite reason; started through the runtime's user switch, the user kept the engine's whole capability set and bwrap refused it. Static lower bound of tests that reach `record-evidence`, partitions 0 to 3: 44, 91, 230, 156. | `insecure_root_capabilities`, the SDK's only switch in 0.21.10: no finer set exists. Its mode lifts the filter and grants the whole capability set to the id the engine starts; the lane needs the first and undoes the second for its user before the first test | Owner material only, one qualification run; the engine stays rootless Podman. Owner decision of 2026-12-16 | As root, `run-05`: 408 tests passed, then a tool gap, Git (see F1), not a privilege gap. On the executor: `run-08` and `run-09` (at `ab583c7e`, attempts 1 and 2) 1,751 passed, 31 skipped, none failed, in 27m53s and 27m51s, the evidence exported; `run-13` (at `545f2c11`, attempt 4) 1,753 passed, 31 skipped, none failed, in 29m29s. The gate reported an ordinary user and an open sandbox at 0.1 s in every one. |
| 1 | Unprivileged, the evidence sandbox cannot mount `/proc`; 91 tests reach `record-evidence` (static lower bound). | The same switch, for the same reason | Owner material only; the tests run as the ordinary user; the engine stays rootless Podman. Owner decision of 2026-12-16 | Real lane in the engine, head `545f2c11`: 1,766 passed, 38 skipped, none failed, 17m20s. |
| 2 | The same failure; 230 tests reach `record-evidence`. | The same switch | The same class and decision. | Real lane in the engine, head `545f2c11`: 2,113 passed, 12 skipped, none failed, 12m57s. |
| 3 | The same failure; 156 tests reach `record-evidence`. | The same switch | The same class and decision. | Real lane in the engine, head `545f2c11`: 4,277 passed, 16 skipped, none failed, 15m01s. |
| 4 | Parity 8-shard method-split LPT rebalance (`shard-0..7`): tests reaching `record-evidence` require `bwrap --unshare-user` `/proc` mount, blocked under the unprivileged engine syscall filter. | The same switch | The same class and decision (owner 2026-12-24 Parity rebalance). | Qualified by `LANE_GATE` + `SANDBOX_GATE` before the first test and verified through `aggregate` / `full` receipt reconciliation. |
| 5 | The same failure across `record-evidence` tests assigned by the 8-shard method-split LPT map. | The same switch | The same class and decision (owner 2026-12-24 Parity rebalance). | Qualified by `LANE_GATE` + `SANDBOX_GATE` and verified through `aggregate` / `full`. |
| 6 | The same failure across `record-evidence` tests assigned by the 8-shard method-split LPT map. | The same switch | The same class and decision (owner 2026-12-24 Parity rebalance). | Qualified by `LANE_GATE` + `SANDBOX_GATE` and verified through `aggregate` / `full`. |
| 7 | The same failure across `record-evidence` tests assigned by the 8-shard method-split LPT map. | The same switch | The same class and decision (owner 2026-12-24 Parity rebalance). | Qualified by `LANE_GATE` + `SANDBOX_GATE` and verified through `aggregate` / `full`. |
| contracts | The set includes the evidence-isolation tests, which need the sandbox. | The same switch | The same class and decision. | On the executor, `run-10` (at `ab583c7e`): 102 passed, 1 skipped in 6.12s. Real lane in the engine, head `545f2c11`: 102 passed, 1 skipped in 7.23s. |
| lane-isolation | Must run in the same capability mode and lane entry as the partitions so it proves root uid mapping, mounts, devices, sockets, locked lane user, empty bounding set and evidence-sandbox entry under the `workstation` profile. | The same switch, for the same reason | Owner material only; root facts run before `LANE_ENTRY` and lane facts run as locked `runner` with empty bounding set and no sudo; engine stays rootless Podman. Owner decision of 2026-12-25. | Pending live run on the managed executor (`CI-LANE-ISOLATION-001`). |
| lane-isolation-hosted | Must run in the same capability mode and lane entry on the hosted advisory x86 lane (`dagger-x86-nightly.yml`), enforcing the `hosted` profile and recording workstation-only root facts for adjudication. | The same switch, for the same reason | Hosted advisory x86 lane only; lane facts run as locked `runner` with empty bounding set and no sudo. Owner decision of 2026-12-25. | Pending advisory hosted x86 run (`CI-LANE-ISOLATION-001`). |

### F3 — committed snapshot and shard contract

1. Resolve the requested commit and base to exact objects outside the
   container. Derive tree, ordered parents and the complete tracked inventory
   from the tested object. Capture bytes by object, independent of local
   edits, ignored files, working-tree filters and shadow snapshots. No `.git`,
   developer configuration, credentials or host paths enter the source.
2. Carry one versioned, bounded manifest alongside the source. Bind repository,
   commit, tree, base, parents, ordered relative paths, Git modes, byte
   lengths and content digests. Use deterministic encoding and SHA-256 for
   the manifest. The trusted caller supplies its expected digest separately.
   Reject duplicates, ambiguous paths, unsupported modes, absent or extra
   inputs, changed bytes and mismatched authority. Keep generated output
   outside the source inventory. Recheck identity after execution.
3. Give [`tests/ci_shard.py`](../../../../tests/ci_shard.py) an explicit
   snapshot mode for `run` and `verify`. Use the same verified inventory
   for tracked test discovery, and offer it to tests as
   `committed_paths`: the public-tree publication check in
   `tests/test_portable_distribution.py` and any test that asks what is
   committed read it. Preserve ordinary checkout
   validation by default; missing Git or malformed snapshot data cannot
   select a weaker path. Fixture-created Git repositories remain legitimate.
4. Preserve the existing partition map, `identity` fields, schema-2 manifest,
   JUnit and aggregate verifier. Match repository, commit, tree, run, attempt,
   Python, Worktrunk and all authority hashes to independent expectations.
   Bind module, lock and snapshot digests in outer evidence. Reconcile
   collection, selected node IDs, skips, subtests, worker exits and attempts;
   refuse duplicates, omissions and cross-run evidence. A partition result
   can never claim a full union.

### What a staged tree asks of the tests

**Build finding, 2026-12-15.** The whole suite was run on a staged tree
before the first engine run. Four tests asked the repository root for Git:
the lifecycle helper finds its root with `git rev-parse --show-toplevel`,
two tests asked whether documents are committed, and one validates citations
against repository history. The operator chose to keep the design
(INT-034): a staged source carries no Git metadata and the manifest
remains the record of what is committed. Three tests were adapted and one
skips in the staged lane.

- `ci_shard.committed_paths(root)` answers "what is committed": Git's index
  in a checkout, the verified manifest in a staged tree. The publication
  check and the two committed-document tests use it.
- A test that needs the helper's root passes it explicitly, as the
  production caller does.
- A test that needs repository history skips in the staged lane with a
  stated reason. That is a named census gap, not a pass: the hosted lane
  still runs it, and the cutover review decides whether the staged lane
  must cover it.

Tests that merely create their own repositories need nothing. Framework
caches written at the project root are not inputs: `__pycache__`,
`.pytest_cache` and Hypothesis's `.hypothesis`.

### What a container asks of the lane

**Build finding, 2026-12-16.** Three properties of a disposable runner are
invisible on a VM and structural in a container.

- The lane runs under `catatonit`, the UBI container init. As PID 1 a plain
  command never reaps exited children: in a local replica of the workload a
  partition accumulated about 4,100 zombies, all unreaped `git` and `bwrap`
  processes, until nothing could start. The init reaps them and forwards exit
  codes and signals. The lane command itself is unchanged.
- Test temporary files live on one cache volume per check, mounted at
  `/tmp` and emptied before and after the lane. The engine keeps every exec's
  filesystem as a layer: `run-05` left 3.4 GB there after 408 tests, and a
  partition in the replica 3.2 GB. The hosted runner discards its VM instead.
  The sweep before the lane carries the run's identity, so the engine never
  serves it from an earlier run's cache: a run that was stopped leaves its
  scratch behind.
- The container a lane returns is the lane's own, with the sweep after it.
  The evidence export reads the results from it (`run-07`, 2026-12-17: the
  sweep had been chained on the container from before the lane; the check
  passed and the export found nothing).
- The tests run as an ordinary user, `runner` (uid 1001, locked account, no
  passwordless sudo — owner decision of 2026-12-25: no test invokes sudo, and
  a test that needs root now fails where it runs instead of silently running
  as root). Root is kept for the toolchain, root isolation probes and the
  sweeps; as root, two tests of partition 3 never see the refusal they expect.
  **Finding, 2026-12-16 (`run-06`).** The lane exec carries the capability mode
  because its mode lifts the engine's syscall filter, under which no id can
  create a user namespace, so the evidence sandbox cannot mount `/proc`. The
  same mode grants the whole capability set to whichever id the engine starts:
  started through the runtime's user switch, `runner` reached the sandbox with
  every capability, and bwrap, not setuid, refused it. The exec starts as root
  and becomes the user itself, clearing permitted, effective, ambient,
  inheritable and bounding capabilities (`--bounding-set=-all`; the kernel
  resets the bounding set inside the child user namespace opened by the
  evidence sandbox, so emptying `CapBnd` removes the lane's path to root
  without blocking `bwrap`).
  A gate before the first test refuses the lane, naming the reason, if the
  user holds a capability in any set (including `CapBnd`) or the sandbox does
  not open; a passed gate prints both facts, so every check log carries the
  lane's state. The lane user owns a copy of the verified tree on the scratch
  volume, as the hosted runner owns its checkout: the lifecycle helper refuses
  an adapter or a runtime file owned by another user. The committed tree itself
  stays a read-only mount owned by root.
- The image gets a machine ID, as every real system has, because nine tests
  of partition 1 read it through evidence bindings; `jq`; and Podman, whose
  Quadlet generator one test of partition 1 dry-runs against the executor's
  own units. UBI keeps that generator under `/usr/libexec`; the toolchain
  links it at the hosted image's path, where the test looks for it.
- **Named gap, 2026-12-16, accepted by the owner.** Two tests of partition
  0, in `test_forgejo_consumer_service.py`, start a transient user service
  that holds decrypted credentials. They skip in the workload, because no
  user manager runs there. The lane once started one and got as far as a
  machine ID, a journal and the session bus, with `systemd-run --wait --pipe`
  running the unit; but the manager did not deliver the encrypted
  credentials into it, and the cause is not established. A half-opened
  session turns two skips into two failures. The hosted lane runs both; the
  Parity slice owns the cause and reviews it at its own census.

### Foundation acceptance and rollback

| Given | When | Required observation |
|---|---|---|
| Clean committed source, pinned executor | Run the publication, instruction and isolation contracts and real partition 0 | Verified nonempty selection, expected collection and outcomes, JUnit and manifest; actual native success |
| Isolated fixture commit with a deliberate defect in one selected test | Run the same check | Nonzero check and caller exit, correct failing node and diagnostic; no success |
| A fixture whose lane user arrives holding a capability, or whose evidence sandbox does not open | Run the same check | The lane refuses before its first test with a named reason and no test runs; the next lane runs unchanged |
| A live fixture run | Explicitly stop that run | Cancellation recorded, owned processes and transient resources settled before admission release, persistent engine and unrelated work intact |
| Identical source and toolchain | Repeat with a fresh attempt | Observe actual cached steps and verify the new result; never replay a previous attempt as new evidence |
| Tampered inventory, stale attempt, wrong pins or changed inputs | Qualify the result | Refusal or fresh execution as appropriate, never a cache-derived pass |
| Unknown completion or insufficient headroom | Request another run | Preserve the reservation or queue, reconcile before retry; interactive work has priority |

Use the [gate plan](../../../initiatives/dagger-ci-cutover/FOUNDATION.plan.json)
and [context ledger](../README.md#gate-ledger-and-delivery). Exercise both
checkout and snapshot paths, the shard verifier, adapter, runner, deployment
boundary and failure cases with affected tests. During Deploy and Operate
qualify the actual dedicated-user run, recovery and warm repeat. Record
wall times, cache observations, peak memory, storage and contention before
recommending concurrency or RAM changes. Disable the pilot by stopping new
admissions and settling owned work. Preserve private evidence and hosted CI;
engine stop, upgrade and disposal belong to the bootstrap owner.

## Parity

`dagger-ci-parity` (INT-002, 004, 006–008, 013, 014, 022, 028, 029, 031–033).
The [Parity gate plan](../../../initiatives/dagger-ci-cutover/PARITY.plan.json)
uses the continuous validation Engineering Profile, elevated risk and draft
PR delivery. Existing required checks remain authoritative. Parity qualifies
an advisory candidate policy; trusted publication and protection changes are
later slices, and scale-to-zero remote GKE engine offload is deferred
(INT-035). The check names below are module obligations, independent of the
eventual protected context names.

| Workstream | Deliverable and proof |
|---|---|
| P1 — complete coverage & 8-shard LPT concurrency | Run `shard-0` through `shard-7` (`shard-0`, `shard-1`, `shard-2`, `shard-3`, `shard-4`, `shard-5`, `shard-6`, `shard-7`), `aggregate`, `contracts`, `dependency-audit`, `lane-isolation` (`workstation` profile), `lane-isolation-hosted` (`hosted` advisory profile), `full` (includes `lane-isolation` alongside `contracts`, `dependency-audit` and `aggregate`) and `full-hosted` (uses `lane-isolation-hosted` for the hosted advisory x86 lane) through the actual engine on CPython `3.14` (#524/#525), plus `rhel-smoke` (`linux/amd64` UBI 10 + `uv` Python `3.14`). Weight `tests/ci_shard_allocation.json` across 8 method-split LPT partitions from complete same-attempt hosted JUnit receipts (`SPLIT_MODULES` method-level splitting matching `--hosted`, eliminating single-module stragglers) and run independent checks/partitions concurrently across disjoint per-check `/tmp` scratch `CacheVolume`s with fail-fast sibling cancellation. Stage `/tmp/source` and precompile Python bytecode (`compileall -q`) in one root `PREPARE` exec, keep `TMPDIR=/tmp` on the scratch volume, and leave `PYTHONPYCACHEPREFIX` unset so `continuous_validation.generation`'s `PYTHON*` import-environment boundary holds. Record the evidenced rootless-vs-privileged systemd PID-1 and `systemd-creds` boundary retaining `remote-opencode-service.yml` on hosted Actions, harden hosted workflow permissions/concurrency/timeouts/image pins (`gha-security-review`: zero external-attacker exploit findings), and reconcile exact collected and executed test node-ID union, outcomes and skips against hosted `test.yml`'s 16-partition (`0..15`) `3.14` union on the same tested tree. |
| P2 — affected selection | Expand [existing ownership](../../../../.github/validation-ownership.json) and [selector](shift-left-affected-validation.md) across `docs-governance`, `portable-skills`, `dagger-ci-module`, `opencode-control-plane`, `codex-control-plane`, `integration-coordinator` and `workstation-distribution` alongside `validation-adapter`, `lifecycle-helper` and `continuous-validation-runtime` using reverse-dependency verification so docs-only and focused domain commits run targeted checks in seconds without coverage loss. A local commit immediately requests its affected set (`trigger: commit`). Compare selections to P1 full results directly; `validation-shadow.yml` is retired (#521). `ALWAYS_BROAD` paths, unknown inputs, incomplete dependency coverage or misses fall back to broad validation. |
| P3 — scheduling & cgroup fairness | Route committed demand through the existing runner and dedicated CI user without granting developers the private engine socket. The runner and Foundation's executor command share one admission owner before either can start work, and `user-<ci-uid>.slice` cgroup fairness (`CPUWeight`, `IOWeight`, `MemoryHigh`, `MemoryMax`) bounds concurrent shard CPU/memory pressure without OOM or foreground lag. Equivalent commit, PR and session demand joins by exact candidate, check, validated inputs and lane. Queue different work; give interactive requests priority at admission, never by cancelling an admitted run. Committed CI is separate from edit supersession. Keep `test.yml` and companion workflows `cancel-in-progress: false` while preserving the single required `test (3.14)` context. Inside an unprivileged user namespace without uid-0 mapping (such as Lifecycle `record-evidence`), `runner.private_dir` permits the kernel overflow uid (`65534`) only on sticky (`01777`) or read-only mount ancestors (`/` and `/tmp`), keeping strict uid and mode checks on the private directory and every owned parent. Keep late results attached to the original attempt. |
| P4 — hosted execution | Qualify native Linux amd64 with independently verified image/tool digests and a frozen lock, then run the same module nightly and on manual dispatch on hosted x86 (`dagger-x86-nightly.yml`) as an advisory lane. Forks and other actors use hosted Dagger without local privilege or access to publisher or merge credentials. Retry invalid owner evidence locally first. If local execution is unavailable, settle its ownership before hosted takeover. Real failures remain failures. ARM64 cannot satisfy an amd64-pinned target. |
| P5 — matched measurements | Retire hosted shadow-workflow telemetry. Compare P1 and P2 on identical inputs using Dagger execution/reuse/resource receipts and `dbsctrctl cycle-performance` baselines. Include P3 waits, P4 fallback and the [telemetry contract](../../../initiatives/dagger-ci-cutover/README.md#workflow-coverage-and-telemetry). Preserve Unix OTLP handling. Keep raw measurements private; report counts, denominators, unavailable data and platform differences. |

Run a blocking full nightly on the current base. For waiting PRs missing
qualification, join or enqueue one full run per exact base and plan. A red
nightly blocks until a subsequent qualifying full success on the current
base. Test concurrent demands, base movement, restart, late results,
incomplete comparisons and hosted takeover. An advisory x86 result cannot
clear a blocking failure. Qualify this policy in shadow before enforcement.

### Foundation evidence and remaining qualification

- #500 delivered the Linux ARM64 module, staged snapshot and executor entry
  point. The ARM64 lanes collected 10,006 tests exactly once across the four
  shards on Foundation's final code revision: 9,909 passed and 97 skipped.
  This is prior evidence for sizing and inventory. A Parity result must
  qualify the actual Parity candidate. Preserve the hosted retry verifier's
  same-run attempt behavior from #499 alongside snapshot collection.
- **Evidenced systemd PID-1 & `systemd-creds` boundary (2026-12-24):**
  1. Hosted `test.yml` run `51490532832` independently skips the same two
     `test_forgejo_consumer_service.py` transient-user-service tests
     (`user-scoped credential encryption is unavailable on this host (exit 1)`),
     establishing exact skip parity on `3.14` without weakening service tests.
  2. `remote-opencode-service.yml` runs a standalone `docker run -d --privileged
     --cgroupns=private --tmpfs /run --tmpfs /run/lock ... /sbin/init` container
     and exercises `docker restart` across a live PID-1 systemd reboot. Rootless
     Podman's BuildKit `with_exec` model cannot host a rebootable `/sbin/init`
     container with writable cgroup controller delegation without rootful host
     privileges. Dagger therefore runs all non-boot service, drop-in, linger,
     hold and watchdog Python suites plus `rhel-smoke`, while
     `remote-opencode-service.yml` remains an explicit hosted x86 Actions check
     (INT-020, INT-026, INT-032). Keep the single history-dependent skip as the
     recorded INT-034 staged-snapshot census gap.
- **Bare-metal ARM64 workstation portability (2026-12-24):** `ci-executor`
  accepts verified `disk -> part (crypto_LUKS) -> crypt` root/home volumes
  (`>= 190 GiB`, full filesystem fill, `>= 40 GiB` free) and converts `lsblk`
  `START` offsets using 512-byte Linux sysfs sectors even on 4K-sector NVMe
  drives without emitting unsafe raw `parted` resize commands on encrypted
  layouts (`grow_encrypted_volume_first`). Executor pressure tests derive
  filesystem block headroom via `allocation_unit` for 16 KiB Apple Silicon
  kernel pages.
- Review the Foundation follow-ups at the evidence boundary: distinguish
  snapshot source validation from receipt-only verification, document typed
  refusals and hosted version ranges accurately, and exercise cancellation
  through evidence export, output privacy, missing export, bounded logs and
  stale admission recovery. A successful test process without valid evidence
  cannot qualify a run.

### Admission and nightly baseline

Start with **one expensive execution** at the host-wide admission `Budget`.
Inside an admitted `aggregate` or `full` execution, Dagger evaluates the 8
method-split LPT partitions (`shard-0..7`) and fast checks (`contracts`,
`dependency-audit`, `lane-isolation` in `full` and `lane-isolation-hosted` in
`full-hosted`) concurrently across disjoint per-check scratch
`CacheVolume`s (`dotfiles-ci-scratch-<platform>-<check>`) with fail-fast sibling
cancellation, bounded by the dedicated CI user's systemd slice (`CPUWeight`,
`IOWeight`, `MemoryHigh`, `MemoryMax`). Use **02:00–06:00 UTC** as the proposed
nightly window for launch review (`04:23 UTC` in `dagger-x86-nightly.yml`).
Queue work if the slot is occupied; a window boundary never stops an admitted
run. Report a missed window and reconcile outstanding base demand with the same
exact-base owner.

Before any engine-heavy qualification, measure free space on each affected
filesystem and total managed CI footprint, including images, cache, stages,
temporary outputs and retained evidence. Require a successful, complete
allocated-byte inventory in the executor's namespace (admitting verified live
rootless Podman `overlay` and `shm` submounts without hiding storage). Reject
apparent size, partial output even with a plausible total, unknown mounts and
failed walks. The engine's 16 GiB GC target covers only part of this budget.
Admit only with a measured or conservatively bounded peak across two distinct
storage tiers:

- **Persistent storage** (CI home and `/var/tmp`, with `TMPDIR=/var/tmp` in
  `ci_environment`, plus `/tmp` when backed by persistent disk): total CI use
  plus new growth stays at or below 25 GiB, and available space minus predicted
  growth stays at or above 8 GiB.
- **Tmpfs tiers** (`XDG_RUNTIME_DIR` `/run/user/<ci-uid>`, plus `/tmp` when
  mounted as RAM-backed `tmpfs`): available space stays at or above **512 MiB**
  on both sides of the storage walk with before/after growth sampled on
  `XDG_RUNTIME_DIR`, and stage archives, temporary outputs and image pulls stay
  on persistent storage (`TMPDIR=/var/tmp`).

Do not count on cache GC, presumed deletion or a warm cache. Unknown capacity
holds the job.

Foundation's individual measurements reached about 3 GiB peak CI memory;
they do not bound `aggregate`, `full` or simultaneous work. With one slot,
measure cold and warm work, internal fan-out, executor cgroup limits, guest
available memory, swap activity, disk peaks and interactive responsiveness.
Retain one expensive slot; once multi-slot capacity is measured within these
bounds and separately approved, fast non-partition checks (`contracts`,
`rhel-smoke`, `dependency-audit`) may run in a bounded side lane beside the
partition pool. Test coalescing, restart, unsettled takeover and arriving
interactive requests without assuming simultaneous expensive runs.

### Readiness review

The local launch scope is P1–P5 in one Build with one writer. Coverage,
hosted fallback and shared admission can be investigated independently,
but their evidence must join on the same source and matched workload inputs
before comparisons count. Reuse Foundation evidence for context and run
only outstanding obligations on the current candidate. Keep protected-lane
coordination separate from offline work; hosted dispatch, live changes and
publication require their own authorization. Publication consumes the
per-check inputs and immutable evidence for #453. Parity does not credit
an unproven reuse claim, a cache hit or an advisory result.

## Publication

`dagger-ci-publication` (INT-005, 011–013, 021, 029–031, 033). The
[Publication gate plan](../../../initiatives/dagger-ci-cutover/PUBLICATION.plan.json)
uses the continuous validation Engineering Profile, elevated risk and draft PR
delivery (`DAGGER-CI-CUTOVER-004`). Consumes the delivered three-record wire
schema in `private_dot_config/dotfiles-ai/continuous_validation/ci_decision_records.py`
(#530) and the delivered 8-shard/10-component Parity check inventory (#534) to
implement the pure-stdlib timer-driven status publisher in
`private_dot_config/dotfiles-ai/continuous_validation/ci_status_publisher.py`
with regression suite `tests/test_ci_status_publisher.py`.

**R — issue #453.** Keep these three records distinct:

| Record | Required binding |
|---|---|
| Immutable execution | Source, base, tested object/tree, check ID, validated input closure, selection and dependency rules, definition and plan digests, tool/image pins, executor trust, platform, producer, run/job/attempt, result and evidence digest |
| Equivalence proof | Original execution digest, current check and input digests, comparison policy and positive evidence for every required input, including relevant base content. Unknown equivalence requires execution. |
| Fresh decision | Repository, target ref, actual predecessor, head, tested object/tree, ordered parents, protected ticket and generation or claim digest/generation/position/landing ref, current policy and plan, current-base full success and exactly one verified success per obligation with its execution and any reuse proof |

Recompute selection and issue a new decision on each candidate change, even
at a fixed head. Test unrelated base movement with proven reuse and relevant
base movement with selective reruns. Refuse stale attempts, changed plans,
untrusted producers, missing inputs, incompatible platforms and partial
coverage. Never transfer an old decision, a Git note, a shadow observation
or a cache hit. Keep the decision digest so Lifecycle can verify it
independently. A PR decision cannot authorize a different local merge.

**I — CI identity.** Configure repository, owner actors, permitted execution
lanes and producer bindings. Prefer a GitHub App; an administrator-issued
credential must also prove enforceable producer binding. Forgejo's equivalent
is a dedicated scoped machine account. This Initiative enrolls Dotfiles AI
only. The CI user's timer-driven standard-library Python publisher alone
uses the status credential. The coordinator keeps its own merge credential.

Poll open PRs, resolve the actual candidate and current plan, join or run
only outstanding obligations and recheck freshness before publication.
If all qualify, publish without new check execution. Supersede stale green
even at a fixed head. Reconcile uncertain writes before retrying; suppress
only identical decisions already verified at the forge. Test duplicate
polls, publication failure and restart. Missing trusted publication blocks
qualification. Report zero-execution PRs and separate base work explicitly.

## Visual Evidence

| Concern | Decision | Question and source |
|---|---|---|
| Boundary | required: Initiative authority diagram | Which actor owns each credential? INT-010, 011, 021, 026 |
| Interaction | required: Initiative sequence | How does a commit satisfy PR demand? INT-004, 005 |
| State | required: transition table below | Which events release admission? F3, P3, P4 |
| Data/trust | required: Initiative authority diagram | What reaches tests and publication? F1–F3, I |
| Schema | required: R binding table | What changes on reuse? INT-005, 030 |
| Dependency/deployment | required: delivery DAG | Which inputs join at each PR? INT-033 |
| Quantitative | not_applicable: Foundation claims no speedup | P5 adds measured comparisons to the Initiative baseline |

| Current execution | Event | Next state |
|---|---|---|
| Queued | Budget and exclusive owner acquired | Running |
| Running | Equivalent request / different demand | Same run with another observer / separate queued work |
| Running | Exit, explicit stop or timeout | Settling |
| Settling | Completion uncertain | Held, still charged |
| Settling or held | Termination and cleanup verified | Terminal result for original attempt; release reservation |

**Text Equivalent:** One owner admits queued work. New demand joins or
waits. Exit alone does not release the slot; uncertain cleanup holds it
until reconciled. Only verified terminal evidence can enter R. One decision
can reference many immutable executions; reuse adds a proof per reused
check and never rewrites an execution.

The validation owner updates these tables on protocol or admission changes.
The Initiative owner maintains the [shared diagrams and text equivalents](../../../initiatives/dagger-ci-cutover/README.md#visual-evidence)
when authority, placement or dependencies change.
