## 2026-12-25 — CI-LANE-ISOLATION-001: Dagger lane privilege hardening and lane-isolation proof

- Initiative `ci-lane-isolation`, slice `ci-lane-isolation` (`continuous_validation`, risk `elevated`, `INT-001`..`INT-005`; closes launch prerequisite **H** of the Dagger CI cutover).
- Hardened the Dagger lane privilege boundary in `.github/ci/dagger/src/dotfiles_ci/toolchain.py` (owner decision of 2026-12-25):
  - Removed `/etc/sudoers.d/runner` creation from `toolchain_script()`, locked the `runner` account with `usermod --lock runner`, and verified absence of `/etc/sudoers.d/runner` and locked shadow entry during image build and `lane_user_check()` (plus non-interactive `sudo -n true` refusal).
  - Extended `LANE_ENTRY` with `--bounding-set=-all` and `LANE_GATE` to require `CapBnd` = `0000000000000000` alongside `CapInh`, `CapPrm`, `CapEff` and `CapAmb` with the same exit-3 refusal shape.
  - Verified on host that `bwrap --unshare-user ...` still opens when all five capability sets including `CapBnd` are empty (`test_the_evidence_sandbox_opens_with_an_empty_bounding_set_here`).
- Added the `lane-isolation` (`workstation` profile) and `lane-isolation-hosted` (`hosted` advisory profile) no-argument privileged checks plus `lane-isolation-proof` export function and `full-hosted` in `.github/ci/dagger/src/dotfiles_ci/toolchain.py` and `.github/ci/dagger/src/dotfiles_ci/main.py`:
  - Pure bash proof script using only UBI tools (`bash`, `coreutils`, `awk`, `find`, `getent`, `rpm`) running root probes as container root before `LANE_ENTRY` and lane probes as `runner` after `LANE_GATE` and `SANDBOX_GATE`.
  - Establishes all 13 normative facts, including the `capability_gate_refuses_a_retained_capability` negative control (exit 3 on a status file holding `CapEff` or `CapBnd`), emits one canonical JSON record with a SHA-256 digest over canonical body bytes (names and counts only; no file contents, tokens, env values or host paths), and fails closed on any false or unestablishable required fact.
  - Wired `lane-isolation` into `full`, updated `PRIVILEGED_CHECKS` and `check_names()`, updated `private_dot_config/dotfiles-ai/continuous_validation/ci_executor_run.py` (`CHECKS`, `evidence_directory`, `export_limits`, `ci_run`, `complete_export`) to export `lane-isolation-proof.json`, and updated `.github/workflows/dagger-x86-nightly.yml` to invoke `full-hosted` by default.
- Follow-up after first live managed-executor run (`2026122501`/`2026122502`, head `2e950fa7`):
  - Admitted the Dagger/BuildKit engine's read-only `/.init` init-binary mount as its own named class (`engine_init`) in `mounts_are_the_staged_set` while still failing closed on writable `/.init` or any other unexpected target.
  - Emitted one bounded diagnostic line per fact (`lane-isolation fact <name> ok=<true|false> <detail>`) to stdout on every run, pass or fail, so all 13 facts are visible in a single run without exposing secrets or host paths.
  - Classified non-interactive `sudo` refusals that exit `1` with zero stdout and sudo-only stderr as settled refusals (`ci_credential_required`, `ci_sudo_refused`) in `ci_executor_run.py` so the shared admission slot is released normally, and surfaced `admission_completion_unknown` as non-secret `detail` on `executor_busy` when a prior unknown completion holds the slot.
- Updated Parity contract (`docs/specs/continuous_validation/features/dagger-ci-cutover.md`), `docs/specs/continuous_validation/README.md`, and `docs/initiatives/ci-lane-isolation/PRIVILEGE-HARDENING.md` (recording the first live-run observation and keeping the first passing managed-executor record pending).
- Validation: host pytest suites (`test_dagger_ci_module.py`, `test_ci_executor_run.py`, `test_ci_executor_bootstrap.py`, `test_continuous_validation_dotfiles_adapter.py`, `test_dotfiles_validation_adapter.py`, `test_public_tree_has_no_maintainer_identifiers`, `test_opencode_control_plane.py`, `test_dbsctr_lifecycle.py`), `ty check`, `bash -n`, and `unittest discover -s .github/ci` passed. Live `lane-isolation` and `full` runs on the managed executor remain pending for the operator and coordinator (`deploy`, `operate`, `maintain_retire`).
- Exceptions: none (`release` is `not_applicable`; `deploy`, `operate`, `maintain_retire` stay `pending` for the live executor run). Target: draft PR from `dbsctr/continuous_validation/CI-LANE-ISOLATION-001` to `main`.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | The lane privilege model table in [`features/dagger-ci-lane-isolation.md`](../features/dagger-ci-lane-isolation.md#lane-privilege-model) states which identity reaches what. |
| Interaction | `not_applicable` | One check writes one record; no sequence changes. |
| State | `not_applicable` | The record is immutable and carries a digest. |
| Data/trust | `required: table` | Each proof fact in [`features/dagger-ci-lane-isolation.md`](../features/dagger-ci-lane-isolation.md#isolation-proof) names the identity that establishes it. |
| Schema | `not_applicable` | One closed record; no wire format is shared until INT-005. |
| Dependency/deployment | `required: Initiative DAG` | H precedes the owner protection review and the cutover in the [delivery DAG](../../../initiatives/dagger-ci-cutover/README.md#delivery-dag). |
| Quantitative | `not_applicable` | The proof holds boolean facts; no measured comparison is claimed. |

**Text Equivalent:** Root inside the container maps to the executor's host identity alone, the locked lane user holds no capabilities in any set (including the bounding set) and cannot become root, the evidence sandbox still opens, and no credential, socket, device or foreign home is present.
