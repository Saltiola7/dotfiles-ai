# Bytecode-cached lifecycle CLI import and fast test fixtures

`DBSCTRCTL-FAST-IMPORT-001` · Lifecycle · elevated risk · ready after `PY314-ONLY-CI-001`.
Use the [Lifecycle Engineering Profile](../PROFILE.md). Lifecycle owns the CLI
module split, benchmark digest pins, and test-fixture initialization; Distribution
retains CI runner image/cache wiring.

## Scope and boundaries

| Boundary | Candidate contract |
|---|---|
| Bytecode-cached CLI core | Move the implementation body of `dot_local/bin/executable_dbsctrctl` into a managed importable `.py` module under CPython `3.14` while keeping `dot_local/bin/executable_dbsctrctl` as the thin CLI entrypoint (`0700`). Preserve identical CLI arguments, exit codes, sandbox isolation, and `runpy`/import test compatibility so CPython reuses `__pycache__/*.pyc` instead of re-parsing ~37k lines on every subprocess spawn (`544.7 ms` cold script spawn measured down to `110.1 ms` cached import). |
| Digest and rollout integrity | Update `tests/benchmarks/fixtures/cli_workloads.json`, `tests/benchmarks/python_performance.py`, and continuous-validation helper digest checks to bind both the thin entrypoint and the imported core `.py` module so drift in either file fails closed. Update scoped `chezmoi` rollout documentation to install both targets atomically. |
| Fast disposable Git fixtures and runner tool cache | Replace repeated six-command `git init`/`config`/`add`/`commit` subprocess sequences in `DbsctrctlTest.setUp` and sibling harnesses with a session-cached template repository copied per test, preserving isolated `.git` inodes and hooks. Cache or prebake pinned `bwrap`, `chezmoi`, `wt`, and `opencode-ai` binaries in CI workers to remove repeated per-worker `apt-get` and global package installation latency. |

## Acceptance

- Prove identical CLI help, exit codes, sandboxed `record-evidence` isolation,
  and benchmark smoke execution across entrypoint and library module, with
  `cli_workloads.json` failing closed if either file mutates.
- Verify cold CLI subprocess startup reduction and hosted 15-worker pytest
  wall-time reduction toward `~4m` without reducing the reconciled test count
  or weakening `INT-103` routing neutrality.

## Visual Evidence

| Concern | Plan |
|---|---|
| Boundary and dependency/deployment | Covered by the scope table above (`executable_dbsctrctl` thin launcher -> managed `.py` core module -> digest-pinned benchmark/CI verifiers). |
| Interaction, state, data/trust, and schema | Not applicable: CLI protocol, Cycle Record schemas, and trust boundaries remain unchanged. |
| Quantitative | Required: measured microbenchmark baseline (`544.7 ms` raw script vs `110.1 ms` `.pyc`-backed module across 10 cold `--help` spawns on RHEL 10 x86_64; full-suite wall-time impact remains an assumption until hosted CI runs). |

**Text Equivalent.** Separating the extensionless launcher from an importable `.py`
module lets CPython cache compiled bytecode while dual-file SHA-256 pins preserve
integrity checks. Lifecycle updates this contract if entrypoint paths or digest
authorities change.
