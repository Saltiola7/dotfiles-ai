# Single Python 3.14 policy and fast LPT-sharded GitHub CI

`PY314-ONLY-CI-001` · Distribution · elevated risk · [Engineering Profile](../PROFILE.md).
Distribution owns root Python runtime metadata, RHEL 10 helper interpreter binding,
GitHub Actions workflows, and deterministic shard allocation. Lifecycle and
adjacent contexts retain their domain contracts and isolated optional tool locks.

## Scope and boundaries

| Surface | Required contract |
|---|---|
| Single root Python `3.14` | Set root `pyproject.toml` `requires-python = ">=3.14,<3.15"` and refresh `uv.lock` metadata without adding dependencies. Collapse `.github/workflows/test.yml` (`pull_request`, `schedule`, `workflow_dispatch`), `.github/workflows/rhel-remote-user.yml`, `.github/ci/dependency-lanes.toml`, `.github/ci/test_dependency_lanes.py`, `tests/test_ci_shard.py`, `tests/test_dbsctr_lifecycle.py`, and `tests/benchmarks/fixtures/cli_workloads.json` `runtime_help` to CPython `3.14` only. Supersede the root multi-version `3.12`/`3.13`/`3.15` weekly matrix in `docs/specs/dotfiles_ai_distribution/features/python-runtime-qualification.md`, `docs/specs/dbsctr_v3_lifecycle/features/early-delivery-checks.md`, `docs/UPDATES.md`, `docs/RHEL_INSTALL.md`, `docs/OMARCHY_TRY.md`, and `README.md`. |
| RHEL 10 and Linux helper binding | Bind `install/rhel.py`, `tests/rhel_target_smoke.sh`, `tests/test_rhel_target.py`, and root managed `dot_local/bin/executable_*` Python CLI helpers to a `uv`-managed CPython `3.14` interpreter so RHEL 10 hosts whose `/usr/bin/python3` is `3.12` execute managed helpers under `3.14`. Keep isolated third-party locks (`prefect-mcp` `3.13`, optional `hermes` `3.13`, `dagger_runtime` `<3.15`, and retired `DKS` `3.12`) unchanged under their existing owners. |
| Parallel CI DAG and 20-job concurrency budget | In `.github/workflows/test.yml`, remove `needs: test-early` from `test-shard` so `Publication and instructions (3.14)` (`shard 0`) runs at `t=0` concurrently with `test-shard` while `test (3.14)` retains `needs: [test-early, test-shard]`. Scale `test-shard` to `shard: [1..15]` (`HOSTED_PARTITIONS = 16`) so `1` early job + `15` pytest workers + `1` `rhel-remote-user` job + `3` dynamic CodeQL jobs stay within the 20-runner public-repository concurrency limit without queueing. Upgrade artifact upload/download actions off deprecated Node 20 runtimes. |
| Method- and module-level LPT sharding | Extend `tests/ci_shard.py` and `tests/ci_shard_allocation.json` so `hosted` accepts explicit `tests/test_<module>.py::<node>` method/function pins (matching `nodeid.split("[", 1)[0]`) in addition to whole-module pins. Pack heavy modules and outlier test methods across shards `1..15` using Longest Processing Time (LPT) weights from complete hosted JUnit receipts instead of unweighted hash buckets. Preserve full pytest collection on every worker and fail-closed disjoint identity reconciliation in `tests/ci_shard.py verify`. |
| Redundant run retirement and branch-protection cutover | Remove `push: branches: [main]` from `.github/workflows/test.yml` (preserving `strict: true` PR checks against `main`, weekly/manual `3.14` runs, and `Semgrep` + `CodeQL` on `push: [main]`). Remove `workflow_run` from `.github/workflows/dbsctr-integration.yml` while `DBSCTR_COORDINATOR_ENABLED` is disabled, retaining `workflow_dispatch`. Remove the four compatibility `protected-partition` jobs (`Full suite (3.14, partition 0..3)`). Do not mutate GitHub branch protection before PR validation; at merge cutover under explicit operator authorization, switch `main` required status checks to `["test (3.14)"]` alone before merging. |

## Acceptance and rollback

- Verify root `uv lock --check`, `ty check --python-version 3.14` on changed Python,
  `tests/test_ci_shard.py`, `tests/test_dbsctr_lifecycle.py`, `.github/ci/test_dependency_lanes.py`,
  `tests/test_rhel_target.py`, and committed-source publication/privacy tests.
- Prove in `tests/test_ci_shard.py` that explicit method pins keep all parameterizations
  of a method together, reject unknown/malformed selectors or out-of-range shards,
  preserve `shard 0` early publication identities, and reconcile the exact collected
  test union across shards `0..15` without duplicates or omissions.
- Verify on the hosted PR attempt that all 16 pytest partitions (`0..15`),
  `test (3.14)`, `rhel-remote-user`, and `CodeQL` pass with `0` omitted tests,
  no Node 20 deprecation annotations from `upload-artifact`/`download-artifact`,
  and observed wall-time reduction against the `12m 29s` (`749s`) baseline.
- Preserve `INT-103` routing, agent, model, provider, and permission defaults.
  To roll back, restore the five branch-protection contexts together with the
  prior `test.yml` and `ci_shard.py` revision.

## Visual Evidence

| Concern | Plan |
|---|---|
| Boundary and dependency/deployment | Required: execution DAG and 20-runner concurrency table below, owned by Distribution. |
| Interaction and state | Captured in the scope and cutover rules above (`test (3.14)` requires all `0..15` shard receipts; branch-protection cutover occurs at merge time). |
| Data/trust and schema | Not applicable: no credentials, private telemetry, or persistent schemas change. |
| Quantitative | Required: measured baseline vs LPT-simulated shard balance table below. |

| Configuration | Concurrent PR jobs at `t=0` | Pytest workers | Max worker JUnit sum | PR critical-path wall | Duplicate `push: main` `test.yml` |
|---|---:|---:|---:|---:|---:|
| Post-`#521` baseline (`#523` run `51398030687`, measured) | `5` (`1` early + `1` RHEL + `3` CodeQL), then `12` | `12` (`shards 1..12`, hash-split on 2 modules) | `603.6s` (`615s` step) | `749s` (`12m 29s`) | `+108.1` runner-min (`18` jobs on identical `tree_sha`) |
| `PY314-ONLY-CI-001` target (LPT simulation on `#523` JUnit `5,766.6s` across `10,498` tests) | `20` (`1` early + `15` workers + `1` RHEL + `3` CodeQL) | `15` (`shards 1..15`, method+module LPT) | `384.5s` (`~399s` step incl. collection; assumption until hosted run) | `~463s` (`~7m 43s`, assumption until hosted run) | `0` runner-min (`Semgrep` + `CodeQL` remain on `main`) |

```mermaid
flowchart LR
    accTitle: Parallel 20-job PR validation and single required check
    accDescr: Pull request triggers early checks, fifteen LPT-balanced pytest workers, RHEL UBI10 smoke, and three CodeQL analyzers in parallel within twenty runners, reconciling into the single required test 3.14 check.
    PR["pull_request on CPython 3.14"] --> E["Shard 0: Publication and instructions (3.14)"]
    PR --> W["Shards 1..15: LPT-balanced Pytest workers (3.14)"]
    PR --> R["rhel-remote-user (UBI10 + uv Python 3.14)"]
    PR --> C["CodeQL (3 dynamic analyzers)"]
    E --> T["Required check: test (3.14) exact node-ID reconciliation"]
    W --> T
```

**Text Equivalent.** A pull request launches 20 concurrent Linux jobs at `t=0`:
`shard 0` early publication checks, `shards 1..15` LPT-allocated pytest workers,
`rhel-remote-user` on UBI10 with `uv`-managed Python `3.14`, and three CodeQL jobs.
`test (3.14)` downloads artifacts `0..15` and verifies exact disjoint coverage of
every collected test identity before reporting the single required `main` status
check. Measured baseline figures come from GitHub Actions run `51398030687`;
target timings are deterministic LPT projections over the same `10,498` test
durations and require hosted PR confirmation. Distribution updates this table and
diagram whenever worker count, concurrency budget, or required checks change.
