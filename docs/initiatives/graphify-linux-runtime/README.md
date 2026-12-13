# Linux Graphify Bootstrap and Repository Runtime Adapter

Status: ready (`MANIFEST.json`). Home repository: `Saltiola7/dotfiles-ai`. Context:
`dotfiles_ai_distribution` ([PROFILE.md](../../specs/dotfiles_ai_distribution/PROFILE.md),
[PRODUCT.md](../../specs/dotfiles_ai_distribution/PRODUCT.md)). Method: DBSCTR V3 `3.30`.
Risk: elevated.

## Scope and decisions

1. **Default-on Linux targets (`INT-001`–`INT-003`):** `run_onchange_after_install-graphify.sh.tmpl`
   and `.chezmoiignore` include the RHEL target (`linux` with `remote_user_environment.enabled`)
   and Linux workstation (`linux` with `linux_workstation.enabled`) alongside macOS ARM64,
   while excluding `headless_server`, Intel macOS and unselected bare Linux. Linux private
   scratch probes and OpenCode skill staging run under root-owned non-setuid `/usr/bin/bwrap`
   with network and filesystem write isolation (`--ro-bind / /` plus `--bind <scratch> <scratch>`).
   Interpreter selection prefers installed `>=3.12,<3.14` before falling back to `>=3.12,<3.15`
   so prebuilt `tree-sitter` wheels resolve without a C compiler where Python 3.12/3.13 exists.
2. **Repository runtime resolution in `dbsctr-project-graphify` (`INT-004`–`INT-006`):**
   After validating `--output-dir` and `graphify-out`, when `tools/graphify/uv.lock` exists
   at the repository root, the adapter validates `tools/graphify`, runs
   `uv sync --frozen --offline --no-python-downloads --project <repo>/tools/graphify` into a
   private temporary `UV_PROJECT_ENVIRONMENT` removed on exit, and executes that environment's
   `graphify` and `python`. Repositories without `tools/graphify/uv.lock` keep `PATH`
   `graphify`. The runtime-addition import check requires `tree_sitter_hcl`,
   `tree_sitter_language_pack` and `tree_sitter_sql` without `boto3`.
3. **Validation (`INT-007`–`INT-009`):** `tests/test_graphify_installation.py` runs on Linux
   hosts with working `bwrap` namespaces, `tests/test_dbsctr_project_graphify.py` covers
   `tools/graphify` sync, path-safety refusal and `boto3`-free runtimes, and
   `tests/rhel_target_smoke.sh`'s container-only `bwrap` stand-in forwards past `--` when
   unprivileged UBI 10 lacks user namespaces.

## Delegation handoff

| Slice / task | Owner | Target & writable paths | Prerequisite | Validation authority |
|---|---|---|---|---|
| `linux-runtime-source` (`GRAPHIFY-LINUX-001`) | Single Build writer (`dotfiles_ai_distribution`) | `.chezmoiignore`, `run_onchange_after_install-graphify.sh.tmpl`, `dot_local/bin/executable_dbsctr-project-graphify`, `tests/test_graphify_installation.py`, `tests/test_dbsctr_project_graphify.py`, `tests/test_rhel_target.py`, `tests/rhel_target_smoke.sh`, docs closure + `CHANGELOG.md` | Fresh receipt, preflight and launch approval | `pytest` on `test_graphify_installation.py`, `test_dbsctr_project_graphify.py`, `test_rhel_target.py`, `test_dependency_maintenance.py`, `test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers`, `bash -n`, hosted CI |

One writer owns the slice because the installer, `.chezmoiignore` and RHEL target tests share rendered inventory assertions. Downstream consumer repositories wait for merged `main` and `dotfiles-ai-update`.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary | not_applicable: covered by `features/graphify-ownership.md` |
| Interaction | not_applicable: synchronous local hook and adapter execution |
| State | not_applicable: single ready slice |
| Data/trust | not_applicable: covered by `features/graphify-ownership.md` |
| Schema | not_applicable: existing manifest, receipt and adapter schemas unchanged |
| Dependency/deployment | required: runtime resolution and platform table below |
| Quantitative | not_applicable: no benchmark or performance claim |

Review question: how do platforms and target repositories select their Graphify runtime and isolation backend? Scope: `install-graphify.sh` and `dbsctr-project-graphify`. Canonical source: `features/graphify-ownership.md`. Owner: distribution maintainers; update when target platforms or adapter lookup rules change.

| Caller / platform | Condition | Selected runtime & isolation |
|---|---|---|
| `install-graphify.sh` on macOS ARM64 | `darwin/arm64`, `not headless_server` | Global `uv` tool (`0.9.97` if absent), `/usr/bin/sandbox-exec` scratch skill install |
| `install-graphify.sh` on RHEL / Linux workstation | `linux`, `remote_user_environment` or `linux_workstation`, `not headless_server` | Global `uv` tool (`0.9.97` if absent, Python 3.12–3.13 preferred), `/usr/bin/bwrap` scratch skill install |
| `dbsctr-project-graphify` with `tools/graphify/uv.lock` | Validated repo `tools/graphify` | Private `UV_PROJECT_ENVIRONMENT` offline sync of `tools/graphify`, tree-sitter import check |
| `dbsctr-project-graphify` without `tools/graphify/uv.lock` | No repo `tools/graphify/uv.lock` | `PATH` `graphify` matching `DBSCTR_GRAPHIFY_VERSION`, tree-sitter import check |

**Text Equivalent:** macOS ARM64 uses `/usr/bin/sandbox-exec` and supported Linux targets (RHEL and Linux workstation, excluding headless) use `/usr/bin/bwrap` to verify the global `uv` Graphify runtime and stage its matching OpenCode skill. `dbsctr-project-graphify` syncs a repository's locked `tools/graphify` offline into private temporary storage when `tools/graphify/uv.lock` exists and falls back to `PATH` `graphify` otherwise, checking the three tree-sitter grammar packages in both modes.
