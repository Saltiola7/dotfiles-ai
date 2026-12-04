# Qualify selective evidence reuse after an amendment

Owner: lifecycle maintainer. [Engineering Profile](../PROFILE.md).
Initiative: `lifecycle-tooling-reconciliation`, INT-006 (A6). Critical risk:
Python and Security. Reuse [trusted evidence bindings](workflow-evidence-bindings.md)
and the established `initiative-amend` v3 approval route. The declared
invocation dependency landed in PR #405 (`8b692cc4`).

| Given | Required result |
|---|---|
| An approved editorial amendment changes authority prose only, preserves the semantic revision and dependency closure, and leaves the declared command, inputs, toolchain, environment and applicable runtime freshness equivalent | Retain the original passing evidence identity for each independently proven unaffected gate. Exercise a real changed committed authority artifact; an identical receipt or policy-only no-op is insufficient. |
| An approved amendment changes acceptance or a prerequisite, or changes a declared input despite using only documentation paths | Reopen the affected gates and their required dependants; keep qualifying unrelated evidence where the policy permits. Retain old execution custody without credit for reopened gates. |
| Evidence lacks a complete declared scope, equivalence cannot be established, or runtime evidence is stale | Preserve existing conservative revalidation. Legacy amendment/reset and record formats keep their existing semantics. |
| The committed Engineering Profile differs from the bound profile | State `dbsctrctl update-plan --plan <plan>` as the supported applicability rebind. Keep the existing `initiative-amend` approval requirement for changes to evidence policy. Do not auto-rebind, downgrade risk or waive any gate. |

Test both amendment journeys through real preflight, approval and application
in `tests/test_completion_binding_cli.py` with synthetic authority and declared
inputs. Prove the unaffected evidence ID and original envelope survive while
changed obligations require fresh evidence; exercise runtime freshness and legacy
refusal using existing regressions. Add a stale-profile CLI regression through
the normal update-plan route. Change the reuse algorithm only if those tests
prove a contract mismatch. Update the benchmark helper digest and lifecycle
changelog if the helper changes. No consumer data or deployment is selected.

The source-only draft requires the six kernel gates, Review/Integrate and
Maintain/Retire. Release, Deploy and Operate are not applicable.

## Visual Evidence

Boundary, interaction, state and data/trust: required, covered by the table
and text equivalent. Schema: no new persistent entities. Dependency/deployment:
the source dependency is named above; activation is separate. Quantitative:
no performance or savings claim.

**Text equivalent:** Approved amendment authority sets the current obligation;
the existing recorded execution earns retained credit only if the current
obligation and all relevant execution inputs still match. Changed or uncertain
work revalidates. A changed profile requires an explicit plan update, and
evidence policy changes remain separately approved. This contract and the
trusted evidence bindings are canonical; the lifecycle maintainer updates
them when applicability, approval or custody changes.
