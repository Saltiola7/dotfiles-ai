## 2026-12-25 — CI-LANE-ISOLATION-001R: Hosted-runner userns precondition for empty-CapBnd sandbox test

- Corrective cycle `CI-LANE-ISOLATION-001R` on published draft PR #540 (`continuous_validation`, initiative `ci-lane-isolation`, risk `elevated`).
- Root cause on GitHub-hosted `ubuntu-24.04` (`test.yml` run `51844189013`, job `Pytest (3.14, worker 5)`): Ubuntu 24.04 restricts unprivileged user namespaces for unconfined binaries (the workflow enables only Ubuntu's confined profile, which covers `bwrap`), so `test_the_evidence_sandbox_opens_with_an_empty_bounding_set_here` failed with `unshare: write failed /proc/self/uid_map: Operation not permitted`.
- Test-only fix in `tests/test_dagger_ci_module.py` (`cac164adc7da8a8fc473bce0eafbab58bb55cfa6`, no product or workflow changes):
  - Added `_require_unprivileged_userns()` probing `unshare -U --map-current-user -- true` first: skips with an explicit reason stating unprivileged user namespaces are restricted on the host (and verified in the Dagger lane and by `lane-isolation`) only when `unshare` is absent or stderr reports `Operation not permitted` or `Permission denied`; fails via `pytest.fail` on any other probe error; and executes all existing assertions unchanged when the precondition holds.
  - Added `test_unprivileged_userns_precondition_classification` covering absent, denied, granted, and unrelated-error cases.
- Validation:
  - Host: `702 passed, 1 skipped` across 11 pytest suites (both real `bwrap` tests and the precondition classification test passed on host), `ty check`, `bash -n`, and `unittest discover -s .github/ci` (`12 passed`) passed.
  - Managed executor (`0.21.10`, `linux/arm64`, commit `cac164adc7da8a8fc473bce0eafbab58bb55cfa6`, 2026-12-25): run `2026122507` (`lane-isolation`, 11.3 s) passed with 13/13 facts ok and digest `cc2f6100d70dbe56c6c1592de8f693abbc50af3a604b9ce98c00eafe47b3de92`; run `2026122508` (`full`, 1002.6 s) passed with 13/13 facts ok inside `full` and `11,229 passed, 94 skipped, 0 failed` (the empty-bounding-set test executed and passed in the lane without skipping).
- Exceptions: none (`release` is `not_applicable`; `deploy`, `operate`, and `maintain_retire` passed from the managed-executor evidence at `cac164ad`). Target: draft PR #540 from `dbsctr/continuous_validation/CI-LANE-ISOLATION-001` to `main`.

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | The lane privilege model table in [`features/dagger-ci-lane-isolation.md`](../features/dagger-ci-lane-isolation.md#lane-privilege-model) is unchanged by this test-only corrective cycle. |
| Interaction | `not_applicable` | Test precondition probe only; no protocol or interaction sequence changed. |
| State | `not_applicable` | No record or runtime state transitions changed. |
| Data/trust | `required: table` | Each proof fact in [`features/dagger-ci-lane-isolation.md`](../features/dagger-ci-lane-isolation.md#isolation-proof) is unchanged and re-verified on the managed executor. |
| Schema | `not_applicable` | No schema or wire format changed. |
| Dependency/deployment | `required: Initiative DAG` | H precedes the owner protection review and cutover in the [delivery DAG](../../../initiatives/dagger-ci-cutover/README.md#delivery-dag). |
| Quantitative | `not_applicable` | No measured performance comparison is claimed. |

**Text Equivalent:** The empty-bounding-set evidence-sandbox test now verifies unprivileged user-namespace support before running, skipping explicitly only where the host restricts `unshare` (while still executing and passing in the Dagger UBI lane and verified by `lane-isolation`), and failing on any other probe error.
