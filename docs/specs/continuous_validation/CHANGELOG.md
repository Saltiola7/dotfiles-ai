# Continuous Validation Changelog

## 2026-12-24 — DAGGER-CI-CUTOVER-003: parity 8-shard LPT concurrency, full ownership, storage preflight and amd64 CI mirror

Initiative `dagger-ci-cutover`, slice `dagger-ci-parity`. Reconciled with
`main` through #521 (`validation-shadow.yml` retired) and #524–#527 (single
CPython `3.14` policy, 16-shard hosted method-split LPT and single required
`test (3.14)` check):

- **Dagger 8-shard method-split LPT & bytecode precompile:** scales baseline
  sharding to `PARTITIONS = 8` (`shard-0..7`, `PRIVILEGED_PARTITIONS = range(8)`)
  with method-level splitting of `HOSTED_SPLIT_MODULES` and non-function fixture
  enforcement in both baseline and hosted lanes, rebalanced from hosted JUnit
  receipts (`~493.4s` hosted-equivalent per bin, preserving `"hosted"` intact).
  `PREPARE` precompiles Python bytecode (`compileall -q` scoped to
  `dot_local/share/dotfiles-ai/dbsctrctl_core.py`, `tests`, and `.github`,
  avoiding `__pycache__` inside chezmoi-managed `private_dot_config/` or
  `dot_agents/`) before `chown -R runner:runner` while keeping
  `PYTHONPYCACHEPREFIX` unset for `continuous_validation.generation` import
  isolation. `aggregate` and `full`
  execute `contracts`, `dependency-audit` and `shard-0..7` concurrently across
  disjoint scratch cache volumes with fail-fast sibling cancellation; `ci_executor_run.py`
  and `dagger-x86-nightly.yml` admit `shard-0..7`. Records the evidenced
  rootless-vs-privileged systemd PID-1 and `systemd-creds` boundary retaining
  `remote-opencode-service.yml` on hosted Actions, and hardens `test.yml` with
  `persist-credentials: false` and dual-arch (`x86_64`/`aarch64`) `chezmoi`
  checksum verification.
- **Full-repository affected ownership (>95%) & commit scheduling:** expands
  `.github/validation-ownership.json` and `.github/continuous_validation.py`
  across 10 components (`validation-adapter`, `lifecycle-helper`,
  `continuous-validation-runtime`, `dagger-ci-module`, `docs-governance`,
  `portable-skills`, `opencode-control-plane`, `codex-control-plane`,
  `integration-coordinator`, `workstation-distribution`) with targeted checks
  (`dotfiles.docs`, `dotfiles.skills`, `dotfiles.dagger_ci`, `dotfiles.opencode`,
  `dotfiles.codex`, `dotfiles.coordinator`, `dotfiles.distribution`) covering
  >95% of tracked paths (mapping `harness-history-source.schemas.json` to
  `lifecycle-helper`) while preserving `ALWAYS_BROAD` and unowned broad fallback.
  The runner and adapter keep the closed `commit` trigger, deterministic request
  joining, interactive admission priority and `cancel-in-progress: false`.
- **Shared admission, storage & sandbox boundaries:** `ci_executor_run.py`
  acquires one expensive slot from the runner's host-wide `Budget` before
  staging, enforces complete allocated-byte accounting within the 25 GiB CI
  budget and 8 GiB persistent free floor alongside a separate 512 MiB
  `XDG_RUNTIME_DIR` and RAM-backed `/tmp` tmpfs floor with growth sampling,
  accepts bare-metal ARM64 LUKS volumes and 16 KiB page headroom, and
  `runner.trusted_parent` / `checkpoints._safe_parents` admit kernel
  overflow-uid (`65534`) sticky or read-only mount ancestors inside
  unprivileged user namespaces without uid-0 mapping.
- Validation: `test_ci_shard.py`, `test_dagger_ci_module.py`,
  `test_ci_executor_run.py`, `test_ci_executor_bootstrap.py`,
  `test_continuous_validation*.py`, `test_dotfiles_validation_adapter.py`,
  `test_dbsctr_lifecycle.py`, `test_portable_distribution.py` and `ty check`
  passed. Target: draft PR to `main`.

## 2026-12-17 — CV-ROUTING-001: portable validation target routing and cross-architecture guard

- Added `continuous_validation/target_routing.py` and `continuous-validation resolve-target` supporting `[data.dotfiles_ai.validation]` (`schema_version = 1`, `default_target = "auto" | "local-podman" | "vm-podman" | "remote-gke"`, rootless `podman.sock` discovery, and per-repository `target` / `required_arch` / `adapter_command` overrides).
- Enforces architecture parity (`validation_target_arch_mismatch`): never silently substitutes `arm64` local container execution for an `amd64`-pinned repository contract, routing `auto` to `vm-podman` on warm `amd64` hosts for `selected` checks and `remote-gke` from `arm64` workstations or `full` runs while keeping personal/neutral repositories on local rootless Podman.
- Declared `[data.dotfiles_ai.validation]` defaults in `config.omarchy.example.toml`, `config.omarchy-try.example.toml`, `config.remote-user.example.toml`, and `config.example.toml`.
- Validation: `tests/test_continuous_validation_target_routing.py`, `tests/test_omarchy_try_distribution.py`, `tests/test_remote_worktree_activation.py`, and `tests/test_portable_distribution.py` passed. Target: draft PR to `main`.

## 2026-12-15 — DAGGER-CI-CUTOVER-002: native Dagger checks and a committed-tree snapshot

Initiative `dagger-ci-cutover`, slice `dagger-ci-foundation`. The repository
now owns one Dagger module, [`.github/ci/dagger`](../../.github/ci/dagger/dagger.json),
with the checks `contracts`, `shard-0` to `shard-3`, `aggregate` and `full`.
Its workspace lock pins UBI 10 and uv 0.13.15 by digest, and every Dagger call
runs `--lock=frozen`. `tests/ci_shard.py` gained a `snapshot` mode: a committed
tree exported from Git objects with a manifest that the shard runner and the
publication check verify before and after the tests, with no Git checkout. The
hosted invocation and the receipt schema are unchanged.
`continuous_validation/ci_executor_run.py` stages that workspace and runs one
check on the managed executor as the CI user: it proves the checkout, admits
one run at a time, requires the pinned CLI, SDK and engine, settles an explicit
stop and returns the partition's evidence. It installs nothing.

- Build finding: the repository adapter and runner are unchanged, because the
  runner executes as the developer and cannot reach the CI user's private
  socket. Their handoff to the executor is Parity's scheduling work.
- Build finding, staged sources: run on a staged tree, four tests asked the
  repository root for Git. The owner kept the design that a staged source
  carries no Git metadata (INT-034): `ci_shard.committed_paths` answers what
  is committed from Git or from the manifest, three tests use it or pass an
  explicit root, and one history-dependent test skips in the staged lane as a
  named census gap.
- Build finding, executor: in the first run of a partition on the real
  executor the toolchain was built (bubblewrap 0.9.0, OpenCode 1.19.4,
  CPython 3.14.10) and the lane then exited before any test, because the
  dependency layer read this module's own `pyproject.toml` and `uv.lock`,
  which define no test group. It now reads the committed tree's two files,
  and a test drives the staging code. The same run showed that bubblewrap
  cannot create a user namespace in the executor's container; the toolchain
  records that for the capability census. No partition was privileged in it.
- Privilege decision, 2026-12-16: `run-04` passed 73 tests in the real
  container and then stopped at a test that needs the evidence sandbox,
  which the unprivileged workload cannot provide; a static lower bound
  finds such tests in all four partitions. The owner approved partition 0
  with root capabilities for one qualification run, the engine staying
  rootless. The record is the escalation table under F2 of the contract.
  A second executor run with that capability passed 408 tests, the
  evidence-sandbox tests among them.
- Toolchain finding, executor: that run then stopped at the Forgejo
  transport's Git requirement, version 2.56.0 or newer with
  `git credential capability`. UBI 10 ships 2.52.1 and the hosted image
  carries 2.56.1, so the toolchain now builds Git 2.56.1 from its signed
  release into `/usr/local`, without its optional Rust parts.
- Build finding, container runtime: the engine kept 3.4 GB of test
  temporary files after that run, and a local replica of the workload
  filled its process slots with about 4,100 unreaped `git` and `bwrap`
  children. The lane now runs under `catatonit` and keeps its scratch on
  a cache volume per check, emptied before and after.
- Replica census of partition 0 after those fixes: 1,748 passed, 3 failed
  and 31 skipped of 1,782 in 15 minutes. The failures were a missing
  `patch` and a missing `perl`, which a helper's timeout wrapper needs;
  two of the skips were tests that start transient user services. The
  toolchain now carries perl and patch, and a privileged lane opens a
  user manager first. A second census of the partition passed 1,751 with
  no failure and 31 skips. Two of those skips are a named gap: tests that
  start a transient user service holding decrypted credentials. With a
  machine ID, a journal and the session bus the unit runs, but the manager
  does not deliver its credentials there, so the entry stops at the user
  manager and the contract records the gap. The owner accepted it for
  Foundation on 2026-12-16; the Parity slice owns the cause.
- Build finding, executor command: its cache observation had counted nothing
  in every run, because the pinned CLI prints step lines in another form than
  the one the command read. It now counts the lines the CLI prints. The sweep
  before a lane carries its run identity, so the engine never serves it from
  an earlier run.
- Census of the four partitions in a local replica of the workload:
  partition 2 passed as it was. Partitions 1 and 3 showed what the image
  lacked: a machine ID, read by nine tests through evidence bindings; `jq`;
  Podman for its Quadlet generator; and an ordinary user to run the tests
  as, because as root two tests never see the refusal they expect. The
  toolchain now provides them, the lane runs its tests as `runner` as on the
  hosted image, and the user manager is gone, since it never delivered
  credentials. Root remains for the toolchain and the sweeps. The lane user
  owns a copy of the verified tree, because the lifecycle helper refuses an
  adapter or a runtime file owned by another user; one test in each of
  partitions 0 and 1 showed it.
- Privilege decision, 2026-12-16, second: the owner approved the same
  capability for partitions 1, 2, 3 and the `contracts` check, each on the
  census. The tests always run as the ordinary user; the capability is on
  the exec only. The rows are in the escalation table under F2.
- Census of the four partitions and the contracts set in a replica of the
  workload, in the final shape and as the ordinary user: partition 0
  1,751 passed and 31 skipped, partition 1 1,760 and 38, partition 2 2,113
  and 12, partition 3 4,277 and 16, none failed; contracts 102 passed and
  1 skipped. The 97 skips are the host's 95 and the two of the accepted
  gap. Partition 0 took 28 minutes there against 16 as root; the cause is
  being measured before the executor runs.
- Executor finding, `run-06`, 2026-12-16: the first run in the final shape
  with the capability passed 73 tests and stopped at the first test that
  opens the evidence sandbox. Reproduced with the real module in a real
  engine, the pinned image under rootless Podman: the lane had started
  `runner` through the runtime's user switch; the switch's mode grants the
  whole capability set to whichever id the engine starts; and bwrap, not
  setuid, refuses a user that arrives with a capability. The lane had never
  been what the two privilege decisions above describe: its tests held every
  capability. The local replica had hidden it, because its own `su` dropped
  them. The lane exec now starts as root and becomes the user itself,
  clearing permitted, effective, ambient and inheritable capabilities and
  keeping the bounding set for the user's sudo. A gate before the first test
  refuses the lane, naming the reason, if the user holds a capability or the
  sandbox does not open, and prints both facts when it passes. The build's
  own probe is gone: as root in a filtered exec it was refused on the
  executor and said nothing about the lane.
- Correction to the two privilege decisions: the tests did not always run as
  the ordinary user, and the capability is not what lets the sandbox create
  its namespaces. The switch lifts the engine's syscall filter, under which
  no id can create one; that is what the lane needs from it. The owner
  reviews the corrected escalation rows with this slice's amendment.
- Engine finding, dependency cache: the first engine census had one test
  of partition 2 skip where it passes on the host (2,112 passed, 13
  skipped). lsof warns about a mounted file system it cannot stat, and the
  workspace removal checker then refuses to trust its inventory inside a
  container, by design. The module's dependency cache volume sat under
  `/root`, which the lane user cannot search, and stays mounted in every
  later exec; the hosted runner mounts nothing there. The cache now sits at
  `/opt/uv-cache` and is named for the dependency step alone, so the lane's
  own uv keeps its default cache.
- Census of the real module in a real engine, the pinned image under
  rootless Podman: partition 0 1,751 passed and 31 skipped in 27m33s,
  partition 1 1,763 passed and 38 skipped in 16m38s, partition 2 2,113
  passed and 12 skipped in 14m08s, partition 3 4,277 passed and 16 skipped
  in 16m13s; contracts 102 passed and 1 skipped. None failed. Partitions 0,
  1 and 3 were measured at `211ea2f2`, partition 2 and the contracts set at
  `25529700`; for partitions 0, 1 and 3 the two heads differ only in the
  path of the dependency cache mount and an environment variable on the
  dependency step. The replica census above is superseded. The slowdown of
  the ordinary user against root is measured and not isolated: fourfold on
  six sandbox-heavy tests, with CPU, file I/O, interpreter and sandbox start
  and process count ruled out; Parity owns it.
- Rehearsed in the same engine at `25529700`: a run stopped with SIGINT 8%
  into its tests ends within a second and leaves no container; the defect
  fixture run right after it passes its gate and fails on its one node; and
  a fixture whose entry leaves the inheritable capabilities in place is
  refused before any test, `lane refused: the lane user holds
  CapInh=...`, the check exiting 3.
- Executor finding, `run-07`, 2026-12-17: the check passed on the executor
  (1,751 passed, 31 skipped, 31m34s) and the evidence export found no
  results. The sweep after the lane had been chained on the container from
  before the lane, and that earlier container was what the lane returned.
  The sweep is now chained on the lane's own container; the module's
  stand-in remembers lineage and a test pins the chain the export reads
  from. No export had run on a real engine before, and the local replica
  collected its results through its own volume.
- Executor finding, evidence directory: the pinned CLI writes a directory's
  contents into `--output` and adds no directory of its own, so the
  executor's `ci-results` alone would have placed a partition's evidence
  one level above the directory the hosted workflow uploads and the shard
  verifier reads. The executor now names it with the lane's Python and
  Worktrunk pins, and a test ties that name to the module's for every
  partition; the executor test's stand-in for the CLI had modelled a
  directory the CLI never writes.
- Executor finding, explicit stop: under Ctrl-C the owner command died
  with a KeyboardInterrupt before the CI side's answer arrived, so a stop
  was never recorded. Found by simulation before the first live stop: the
  real owner code against a stand-in for `sudo`, signalled as a terminal
  signals a foreground job. The owner now forwards the first request, stays
  for the answer and writes the record; a second request keeps the signal's
  default. A test sends a real signal while the owner waits.
- Closing census at `545f2c11`, the final code head, in the same engine:
  partition 1 1,766 passed and 38 skipped in 17m20s, partition 2 2,113
  passed and 12 skipped in 12m57s, partition 3 4,277 passed and 16 skipped
  in 15m01s, none failed; contracts 102 passed and 1 skipped in 7.23s.
  Partition 0 on this head is the executor's own `run-13`.
- Reconciliation with main at cc3afea4 (2026-12-17), in the lifecycle's
  merge commit: one conflict, this changelog, with main's CV-ROUTING-001
  section above this slice's; three files were changed by both sides, each
  exactly the base minus what either side removed plus what either side
  added. Two findings for the later slices. CV-ROUTING-001 refuses to
  substitute `arm64` container execution for an `amd64`-pinned validation
  target (`validation_target_arch_mismatch`); this module is qualified for
  `linux/arm64` only and refuses other platforms, so Parity's scheduling
  must route through that guard. CI-SUMMARY-RERUN-001 lets the hosted
  summary accept receipts from earlier attempts of the same run; it lands
  after this slice and merges cleanly, and the Dagger `aggregate` runs its
  four partitions under one identity, so it needs nothing from that rule.
- Validation: 82 new collected tests at the first delivery, eight more
  during the executor runs (10,006 collected at `545f2c11`); the affected
  suites pass, including the
  publication and instruction contracts. The owner and CI sides are joined in
  one test through the exact `sudo` argument vector. `ty` is clean for every
  new Python file. The module type-checks and registers its seven checks under
  the real `dagger-io` 0.21.10. The whole suite was run on a staged tree on
  the workstation, with the pinned Python, Node, Bun, chezmoi, Worktrunk
  and OpenCode and the host's other tools: 9,897 passed, 95 skipped and one
  failure that is specific to that host (a system `uv` under `/usr/bin`).
  The toolchain script was executed on the same host with package
  installation skipped and its paths remapped.
- Deployment and operation, 2026-12-17, by the owner on the executor:
  `run-08`, `shard-0`, 1,751 passed and 31 skipped in 27m53s with its
  evidence exported; `run-09`, the same commit as a fresh attempt, the same
  result in 27m51s, the toolchain and dependencies reused, 139 MiB of
  storage growth; `run-10`, `contracts`, 102 passed and 1 skipped; `run-11`,
  a deliberate defect named with its diagnostic; `run-12`, a lane refused
  before its first test; `run-13`, `shard-0` at `545f2c11`, 1,753 passed and
  31 skipped in 29m29s; `run-14`, a live run stopped with one Ctrl-C, the
  stop recorded after 61.6 s and nothing left running. The executor's slice
  peaked at 2.6 GiB; 1.4 GiB of host memory was available at the lowest.
- Target: draft PR to `main`.

## 2026-12-11 — CV-OTLP-UNIX-001: translate client OTLP unix socket for otel-go gRPC

- Fixed `_telemetry_environment()` in `continuous_validation/dagger_backend.py`
  so a declared `unix:///path` `telemetry_endpoint` is exported to Dagger's
  `otel-go` gRPC exporters as `http://unix:/path` (avoiding `dns resolver:
  missing address` and the 300 s session shutdown hang when flushing traces and
  metrics) and sets `OTEL_PYTHON_TRACER_PROVIDER=default_tracer_provider` so
  the Python SDK's HTTP-only exporter stays inert on Unix sockets.
- Validation: `tests/test_continuous_validation_dagger.py` passes (71 tests);
  Ruff clean; no release artifact (consumers re-provision from merged `main`).
- Target: draft PR to `main`.

## 2026-12-04 — CVTP-VMRUN-001: VM-resident runner mode on main

Initiative `ci-vm-throughput` (coordinated by the consuming repository), slice
`vm-runner-mainline`. The VM-resident runner mode (INT-096..100: generations,
the remote engine with the vm-local owner, run authorization, the VM run root)
and the stall-bound remote execution (INT-092..095), delivered earlier only as
an unpublished branch (2026-11-12..19), are ported onto main as one change with
their tests. Conflicts with main's selection pinning are resolved in main's
favour (`prepare_selection`, which now passes the enrollment to manifest
validation, and the separate selection-change check) while keeping the run
binding of every cycle check. The Mac-bridge carrier stays: it shares the remote
engine protocol and is not separable without a redesign; it is unused. The
branch's `lint` dependency group is dropped (the lockfile has no entry for it).
Tests whose fakes replaced `cycle_open` accept the binding keyword. No release;
the consumer provisions its CI account from main.

## 2026-12-04 — CVTP-RUNNER-002: base update for the runner follow-up

Follow-up cycle on the same pull request: merge `main` so the required
up-to-date check allows merging. No runner change. The test gate carries an
accepted risk (the evidence sandbox cannot run the incoming socket and
ownership tests); the required hosted checks decide. Operate stays deferred to
the consumer's `ci-green-verdict`.

## 2026-12-03 — CVTP-RUNNER-001: tracked env templates and declared client telemetry

Initiative `ci-vm-throughput` (coordinated by the consuming repository), slice
`runner-template-and-client-telemetry`. Snapshot capture now
admits a `.env.<suffix>` file only when an adapter names it as an exact input
pattern and the path is tracked (`template_not_tracked` otherwise); plain
`.env`, glob matches and negated names stay excluded. The Dagger backend sets
the client OTLP exporter variables only from a declared `telemetry_endpoint`
unix socket and still strips inherited values. No release; the consuming CI
account is re-provisioned by the consumer's `ci-green-verdict` slice.

## 2026-11-25 — HERDR-QUAD-CV-REFRESH-001: Refresh the worker draft

Reconcile draft #377 with the protected base containing #375 and #376.
Revalidate the existing identity regression alongside the incoming worker
tests. No runtime change or deployment is part of this refresh.

## 2026-11-25 — HERDR-QUAD-CV-001: JUnit case-order identity regression

Add a regression for two completed JUnit fixtures containing the same cases in
different orders yielding the same test-identity digest. Test-only scope; no
runtime, outcome or reuse-authority changes.

## 2026-11-24 — Shift-left affected validation: selection by changed path

Make the repository's affected selection real. The adapter now selects checks
through one ownership table bound to its digest: a change to an owned path runs
the owning checks and their consumers, while an unmapped path, a workflow or
action definition, a lockfile, the project manifest or shared test
infrastructure selects the broad set. The first table,
`.github/validation-ownership.json`, maps the validation adapter and its two
test modules to the new `dotfiles.adapter` check. The adapter describes
Linux-native lanes, drops the retired Swift check, refuses a check outside the
derived selection with `selection_mismatch`, and adds `plan` and `run` commands
that need only a clean checkout, Python and uv.

The closed protocol gains the `affected` trigger, an optional selection `basis`
and named `checks` on an affected request. A managed owner module,
`continuous_validation/cli.py`, answers the lifecycle's `validate` and
`applicability` actions for the one enrollment bound to a task: `validate` runs
the affected selection through the ordinary request owner, and `applicability`
follows captured content, so a commit that changes no content leaves a snapshot
current. Actions the owner does not implement return `owner_action_unsupported`
and keep the lifecycle's existing checkpoint route.

Validation on Python 3.14: 668 affected continuous-validation, lifecycle
compatibility, publication and instruction tests pass with one skip, and every
changed Python file compiles. Typing of the adapter and runner reports the same
diagnostics as the base. A full local suite run passed 7,945 tests with five
failures: one lifecycle test that now runs the helper as installed so its tiny
owner is selected again, and four that fail identically on the base commit (the
installed `opencode` CLI and a local-data render). Deploy and Operate are
deferred by an operator-approved exception: the runner generation is not
installed on the development host and self-installing unmerged source is not
authorized. Nothing is installed or activated. The Discovery import is
`5252a102`; gate identities remain in the private Cycle Record. Intended draft
delivery: `dbsctr/continuous_validation/CVS-SHIFT-LEFT-001`; never main.
## 2026-11-13 — CVS-RUNTIME-009: poll-interval regression

Independent review noted that the end-of-check poll interval change had no dedicated regression. Fake-clock
tests now drive the real parent `cancel` callback through a request: a slow successful status never produces
back-to-back polls (next poll at least 5 s after the previous one finished), a not-open answer cancels at that
poll and stays cancelled with no further status call, and a fast status never polls earlier than the interval.
Test-only: the package tree and therefore the generation id are unchanged.

## 2026-11-13 — CVS-RUNTIME-009: enrolled-task status bound

`cycle_open` (the check that an enrolled task is still open) ran `dbsctrctl status` under a fixed 5 s
bound. On the SEO host cycle that command measures 7.1–7.4 s (one retained amendment, large document
closure; the same command takes 0.7 s in this repository), so enrollment failed with `enrolled_task_closed`
and a long run would have been cancelled at its first periodic poll. The bound is now a named constant of 60 s;
exceeding it, a failing command, another cycle or a closed state still answer *not open* (fail closed). The
periodic poll interval is measured from the end of the previous check so a slow status never triggers
back-to-back checks. A new generation id follows from this source change.

## 2026-11-12 — CVS-RUNTIME-009: target-scoped admission and isolated generation

Adopt the reviewed remote-engine bridge source and tests with their original
authorship, then add the two shared prerequisites a consumer's bounded remote
qualification needs. Admission entries carry a `target`: an unknown completion
refuses only requests for its own target (or all targets while it has none, a
legacy entry), is always retained and stays charged against the unchanged running
and expensive limits, and slot cleanup removes only its own entry without probing
others. A legacy entry gains a target only through the explicit
`admission-annotate` command (exact token, target and approval phrase, prior-bytes
receipt, readback, schema version unchanged). `admission_target` is a new optional
private enrollment field defaulting to `local`.

`generation-install`, `generation-verify` and `generation-retire` manage private
digest-named generations: the complete package in a copied Python 3.14
environment with a hash-pinned dependency set and a receipt of file, environment
and `pyvenv.cfg` hashes, interpreter and entrypoints. The id derives from inputs
only. Remote execution now requires an isolated parent running from a generation,
an enrolled interpreter that imports the same generation (isolated probe compared
with the receipt), no `PYTHON*` import variable, and starts the remote adapter
child isolated. Existing local enrollments are unchanged; the global install is
never written.

Validation: 609 continuous-validation tests pass on Python 3.14 (542 before the
change, including the adopted bridge's), and the new admission, generation and
remote-runner tests also pass on Python 3.12. Mutations of retention, charging,
cleanup, the receipt comparison, the isolation checks and the child `-I` flag each
fail a test. The runner keeps the same eleven pre-existing typing diagnostics as
the protected base; new module and tests are clean. Generations were built with
the real locked dependency set in a private state root. No live state, admission
index, global install, host or provider was touched. Deploy and Operate evidence,
including the one exact-approval annotation, remains separate.

## 2026-11-12 — CVS-RUNTIME-009 repair: guarded annotation, restore and scratch envelope

Review of the live packet found three source gaps. `admission-annotate` now requires the
reviewed raw-index SHA-256 and checks it inside the index lock before any write. A new
`admission-restore` returns the index to a receipt's exact prior bytes only under the same lock
and only while the current bytes still equal the receipt's post-image. `generation-install`,
`-verify` and `-retire` take `--scratch DIR` and give every child `TMPDIR` in that private
directory, including Git children. Retire keeps the persistent per-id build-lock file by design. Restore reads only retained
receipts of the state root and refuses forged or drifted ones; receipts are never silently replaced. The package tree and
generation id change; no live state, admission index, global install or host was touched.

## 2026-11-12 — Remote runtime isolation (Discovery)

Specify target-scoped admission and a private isolated shared-package generation
(INT-084..091) so a consumer's bounded remote qualification is not blocked by one
unresolved earlier completion or by an unqualified installed package. Unknown
entries stay charged and are never cleared; a legacy entry gains a target only
through one exact-approval annotation. The slice starts from the protected base,
adopts the reviewed bridge source with attribution after registration and changes
no global install. Discovery only: no source, live state, host or provider change.

## 2026-11-11 — CVS-REMOTE-006: native remote engine guard

Add the optional parent-owned permission and lifetime guard around the existing
local adapter and native Dagger RPC. Closed private receipts and a pinned installed
consumer helper bind the selected repository, engine URI, runtime and original
budget. Keep control metadata out of repository adapter input. Reject forged
parent runtime evidence, changed helper/socket identity and incompatible limits.
Ordinary checks retain their one-hour limit; qualified remote checks can reserve
bounded work and cleanup within a maximum 7,500-second execution window.

Partial opening, cancellation and lost forwarding still request exact cleanup.
Confirm native terminal proof and close every owned local helper before releasing
admission; preserve private evidence and retain unknown admission otherwise.
Never re-signal retired helper processes or remove another owner's endpoint.
Only per-execution remote measurements leave comparison identity; stable engine
pins remain inputs. Shadow stays default-off, with no automatic installation,
VM startup, provider call or gate authority.

Validation: 641 affected tests pass with one optional native-client skip on each
of Python 3.12 and 3.14, including 53 new guard/integration regressions. New module
and test typing passes without suppressions; the runner retains the same eleven
pre-existing diagnostics as the protected base. Publication, compilation, diff
and changed-file secret checks pass. Python, Security and Cloud/platform apply;
no Gate Exception is selected. Source delivery targets draft branch
`dbsctr/continuous_validation/CVS-REMOTE-006` into `main`; actual commit/push
identities remain in the Cycle Record. Consumer installation, live IAP/relay,
hard quotas/resources, host expiry/idle-stop, full graph and exact-session feedback
qualification remain separate activation obligations. Preserve the original
budget and retained cleanup identity when disabling; revoke installed access only
after owned work is terminal, under the consumer's maintenance/retirement policy.

## 2026-11-10 — Deterministic capacity-admission regression

Repair the capacity test's shared 100 ms deadline: a delayed preparation-journal
write could defer the whole request before selection, producing a request-level
`admission_deferred` instead of exercising the selected expensive check. A private
150 ms write-delay reproduction produces the original failure and passes after
the test repair. Keep the configured preparation deadline and advance a scoped
virtual clock only while the expensive admission slot waits under pressure.

Retain real admission/reservation code and every assertion: one deferred observation
consumes the final slot, executes nothing, and the following request refuses at
capacity. Assert both cheap and expensive admission occurred and the virtual
deadline expired. No production timeout, runtime, schema, dependency or admission
policy changes; canonical domain/contract/visuals remain unchanged.

All 489 continuous-validation tests pass on the existing local Python 3.14
environment. Affected typing retains ten pre-existing test-fixture assignment
diagnostics; compare exact diagnostics against the base rather than suppressing
them. Hosted checks and delivery identities remain in the Cycle Record. Intended
draft delivery: `dbsctr/continuous_validation/RRW-R3-CI-ADMISSION`; never main.
This separately scoped test fix does not waive R3 CI or authorize its merge,
another workflow rerun, installation or live recovery.

## 2026-11-01 — CVS-STORAGE-005-BASE: current-base reconciliation

Integrate protected main `adc34a17` after its independently reviewed JFrog skill
delivery advanced the base during storage CI. Incoming files do not overlap the
storage implementation or contracts. Preserve the same bounded replay, whole
selection admission, crash retention and explicit recovery decisions.

The combined storage, JFrog, platform/Python specialist, distribution and
instruction scope passes 681 tests with one opt-in skip on each of Python 3.12
and 3.14. All seven inherited bundles pass the original creator validator;
resource syntax and provenance checks pass. Existing isolated installation
remains byte-identical to its qualified six-file closure; no additional apply,
JFrog activation or shared-controller write is required.

Python and Security remain applicable; no Gate Exception is approved. Retain
prior gate, runtime and superseded-base CI evidence. Recovery and support
obligations below remain unchanged. Integration Gate Commit and new CI identities
belong to the private follow-up Cycle Record. Delivery intent remains branch
`fix/python-validation-storage` and existing PR #274 into `main`, followed by the
approved ordinary merge only after fresh current-base CI and native protections.

## 2026-11-01 — CVS-STORAGE-005-LOCK: concurrent observation writes

Complete the same bounded-storage repair before merging its existing PR. Serialize
the initial observation inventory and final feedback replacement with publication
and admission, so live atomic-write temporaries cannot cause a false corrupt-store
refusal. Feedback delivery and subprocess work remain outside the short lock.

Two real-process paused-write regressions fail before the fix and pass afterward;
489 affected tests pass on each of Python 3.12 and 3.14. Publication/instruction
checks and fresh isolated private installation qualification pass. Synthetic
enrollments are disabled, both qualification runs are retained, and the newer
shared controller and policy remain unchanged. Python and Security apply; no Gate
Exception. Existing owner, compatibility and explicit recovery obligations below
remain. Gate commits include `9034c9c7` and `624018ef`; final identities stay in the
private follow-up Cycle Record. Delivery intent remains
`fix/python-validation-storage` as the existing draft PR into `main`, then the
approved ordinary merge after fresh CI and native protections pass.

## 2026-11-01 — CVS-STORAGE-005: bounded replay and atomic capacity

Bound private writes before replacement and store completed request journals as
validated, ordered observation references. Preserve public version-1 results and
readable legacy journals. Oversized legacy journals require explicit recovery;
missing, changed or unsafe evidence never authorizes automatic re-execution.

Reserve the whole selected observation demand before generation publication or
check execution. Count retained observations and unmaterialized reservations
together; preserve uncertain crash charges and existing evidence. Capacity refusal
leaves admitted work current. Feedback and optional diagnostics cannot replace a
valid retained result with an unpersisted result or erase a structured refusal.

Validation includes red/green regressions, 487 affected tests on each of Python
3.12 and 3.14, and publication/instruction checks. A scoped isolated private
installation passed aggregate replay above 8 MiB, capacity refusal through CLI,
watcher and checkpoint paths, real last-slot contention, reserved/started crash
retention and disabled rollback. The newer shared controller and policy remained
unchanged. Synthetic enrollments were disabled and private evidence retained.

Modules are Python and Security; no Gate Exception is approved. The existing
maintainer owns runtime requalification, retained evidence and explicit recovery.
Recovery tooling, automatic disposal, old-binary downgrade conversion and a full
typing migration remain outside this slice; no performance improvement is claimed.
Implementation Gate Commit is `24edc4db`; final gate, installation and CI identities
remain in the private Cycle Record. Delivery intent is branch
`fix/python-validation-storage` as a draft PR into `main`, followed by the
operator-approved ordinary merge after verified CI and native protections.

## 2026-10-30 — CVS-PRAGENT-003: private Vertex review capability

Add original PR-Agent as an independently default-off, controller-owned expensive
check for checkpoint/manual requests. Construct bounded patches from immutable
captured inputs, including dirty changes and literal Git filenames. Preserve
repository test adapters, affected selection and shared admission. Uncertain
termination stays charged; no automatic replay or provider fallback is added.

Use the digest-pinned upstream image through the existing isolated Dagger worker.
Validate explicit private Vertex configuration and authorized-user ADC custody;
interactive renewal remains the foreground Mac `vertex-reauth` owner's job.
Credential and source disclosure require separately activated real inference.
Installation and synthetic qualification read no real ADC and call no paid model.

Validate private Markdown/JSON artifacts and bind typed completion references to
their hashes and coverage. Separately opted-in Codex/OpenCode CLI feedback reuses
existing exact-session and freshness checks. Findings remain untrusted advisory
data and cannot pass tests, formal gates or delivery checks. Preserve legacy
failure feedback and reject stale, substituted or malformed artifacts.

Validation includes red/green boundary regressions, 542 passing affected tests
with one skip on each of Python 3.12 and 3.14, publication checks, private
default-off installation and real Linux ARM Dagger help/synthetic output checks.
Native completion qualification uses isolated synthetic recipients; exact
results, versions, failed attempts and cleanup remain private. These checks do
not establish real Vertex availability, model quality, full CI parity, AMD64,
GCP or a measured speedup.

Modules are Python, Security, ML/AI and existing local Cloud controls. No Gate
Exception is approved. Pin changes require regression and runtime requalification;
disable enrollment before stopping owned work, retain private reports/journals,
and keep credential revocation and data disposal with their existing owners.
Contract Gate Commit is `9406f45`; final commits and installation identities stay
in the Cycle Record. Delivery intent is branch
`dbsctr/continuous_validation/CVS-PRAGENT-003` as a draft PR into `main`.

## 2026-10-29 — Bounded native command cleanup

Keep native feedback cleanup fail closed when process-group signalling raises
`OSError`: still attempt bounded child reaping and report termination uncertainty
as `native_termination_unconfirmed`. Confirmed cleanup preserves the original
command failure. Qualification stays unavailable before send; journaled uncertain
sends stay unknown without automatic replay.

Deterministic process/signal stubs reproduce four original cleanup failures; all
eight cleanup cases and 101 focused feedback, identity and activation tests pass.
This is source error-path evidence; exact CI and delivery outcomes remain in the
private Cycle Record. No installed runtime activation, native-session qualification,
provider, permission or replay-policy change is included.

## 2026-10-28 — CVS-HOOKS-002: checkpoint and exact-session shadow feedback

Add separately opted-in post-success Gate Commit events, private bounded queue
draining and current-source checks outside the lifecycle mutation guard. Disabled
or unenrolled worktrees create no optional activity. Explicit workers and watchers
share the existing admission budget; uncertain sends and checkpoint attempts are
not replayed automatically.

Emit complete typed pytest identity receipts, preserving passing and skipped
cases and hashing unsafe parameter identities. Reject malformed XML, ambiguous
mapping, duplicate identities, capacity overflow and invalid cached receipts.
Legacy observations stay readable without qualifying identity parity. Preserve
failed-case subsets separately from complete comparison identities.

Support typed Codex and OpenCode CLI targets through their existing native
session owners. Recheck source, open task, enrollment, transport and runtime
immediately before queued delivery. Codex runtime qualification uses narrow local
version IPC without provider calls. Bound messages and journals retain acceptance
separately from observed native acknowledgment. No session creation, permission
bypass, replacement service or gate acceptance is introduced.

Validation includes red/green identity, adapter, cache, queue, native-runtime and
optional-hook regressions; supported Python runtimes; instruction/publication
checks; and bounded synthetic native CLI qualification. A two-repository ARM
pilot exercised automatic checkpoint production, complete receipts and exact
native acknowledgments. Heavy work stopped at the deadline; a private reporting
failure and its bounded recovery remain explicit. This is component and advisory
pilot evidence, not full repository CI, a speedup, native amd64 parity or production
agent repair qualification.

Modules are Python, Security, ML/AI for diagnostic agent input and existing local
Cloud controls. Source remains default-off. No Gate Exception is approved; GCP,
forge replacement, authoritative evidence reuse and activation for others remain
separate decisions. The owner retains exact-version requalification, private
retention and explicit enrollment/worker stop policies. Gate commits include
`7238e4e` and `82b7ae4`; delivery intent is
`dbsctr/continuous_validation/CVS-HOOKS-002` as a draft PR into `main`. Final
commits, private runtime identities and push results remain in the Cycle Record.

## 2026-10-24 — CVS-001: default-off local advisory shadow

- Add Python enrollment, debounced edit watching, explicit checkpoint requests,
  immutable filtered Git snapshots, shared host admission, cancellation, bounded
  observations, comparison, status and stop controls. Captured source remains
  immutable while declared generated outputs stay outside its input closure.
- Add repository-owned native macOS checks and a locked Python Dagger backend.
  Optional explicit setup owns one mountless 2-CPU/4-GiB/40-GiB Lima worker,
  checksum-pinned CLI, digest-pinned images and isolated SDK. Host environments,
  registry/Cloud credentials, SSH agents and external telemetry are excluded.
  Only the policy-bound uv package cache persists between workload invocations.
- Add separately enabled exact-session Codex CLI feedback with current-source and
  open-task checks, bounded diagnostics and stable failure deduplication. Open
  interactive CLI 0.163.0 active delivery and idle wake passed synthetic fixtures;
  closed batch execution and Desktop feedback remain unqualified.
- Validation includes red/green behavior regressions, affected native authorities,
  Python 3.12 checks, real Linux ARM Dagger execution, native Swift
  compilation, owned in-engine cancellation and default-off managed installation.
  Local Mermaid syntax/readability passed; live runtime details remain private.
  This is scoped evidence, not a whole-repository CI or performance claim.
- Reject malformed or duplicate telemetry comparisons and keep crashed running
  admissions charged until owned execution completion is established. Focused
  regressions cover both running and queued abrupt controller exits.
- Modules: Python, Security and Cloud for the optional local runtime. Existing
  forge checks, formal gates, promotion and release authority remain unchanged.
  GCP, native amd64 qualification and authoritative evidence reuse are deferred
  scope; no Gate Exception is approved. Support follows the documented pin,
  requalification, bounded retention and explicit stop/disposal policies.
- Gate commits: `5704508` (runtime profile), `f18b928` (protocol), `1f74617`
  (implementation). Delivery intent is branch
  `dbsctr/continuous_validation/CVS-001` and a draft PR into `main`; the private
  Cycle Record and completion report retain final commit and delivery identity.
