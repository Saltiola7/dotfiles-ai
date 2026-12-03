# Preview a gate's declared test invocation

Owner: lifecycle maintainer. [Engineering Profile](../PROFILE.md).
Initiative: `lifecycle-tooling-reconciliation`, INT-010 (A10). Critical risk:
Python and Security, because the display crosses the private plan boundary.
The reconciliation dependency landed in PR #403 (`8e53ab70`). Amendment reuse
(INT-006), historical argv retention (INT-009), and runtime observations
(INT-001) remain separate work.

## Behavior and contract

| Input and boundary | Required result |
|---|---|
| `evidence-plan --gate GATE`, with an effective approved declaration | Include a bounded structured `invocation` projection under that gate, in JSON and the existing human report. Preserve current result, obligation and reuse fields. Do not run the declaration or resolve runtime probes. |
| A known Python/pytest invocation with public structure | Show the safe executable basename, interpreter switches, `-m pytest`, supported pytest switches, and canonical repository-relative pytest selectors or `--confcutdir` values proven to be public tracked inputs. Handle split and `=` option forms. Preserve argument boundaries and visibly mark redactions. |
| Unknown argument role, shell or inline code, absolute or private path, credential-shaped text, control characters or arbitrary flag/value | Withhold the unsafe token, or the invocation when safe roles are ambiguous or the output bound cannot be maintained. No environment values, full host paths or private policy data. Never present a projection with redactions as directly runnable. |
| No approved declaration | Preserve the existing undeclared result without fabricating an invocation from historical evidence or CLI arguments. |
| Amended declaration | Project the effective approved declaration. Leave previous envelopes and approval digests intact. |

The projection is advisory. `record-evidence` still admits the exact approved
authority and argv, validates the complete declared inputs independently of
`--path`, and captures through the same isolated checkout. Display never grants
execution or reuse credit and never weakens normalization or secret checks.
Use v1 policy with no record-schema change. Source-only draft PR: Domain
through Refactor, Review/Integrate and Maintain/Retire are required; Release,
Deploy and Operate do not apply.

## Validation and handoff

Use `tests/test_completion_binding_cli.py` for a synthetic nested Python project.
Write its pytest configuration, tests and `conftest.py` into a disposable Git
fixture. Parent `conftest.py` must fail if loaded. Use the same literal Python
interpreter/pytest invocation, project configuration, `--confcutdir` and
selected environment in direct CI-style execution and sandboxed capture.
Use a preselected interpreter with pytest; do not install or resolve packages
inside the sandbox. Disable bytecode/cache writes in the candidate or route
generated output to approved scratch. Prove the exact command and complete
inputs bind a passing execution, and an argv mismatch grants no binding.
Add display checks for undeclared/current effective policy, ordinary public
selectors, path and secret redaction, inline code and bounded output. Preserve
existing isolation, completion binding and evidence-reuse tests. Update the
helper benchmark pin and the lifecycle changelog.

After merge, INT-006 uses this calibrated declaration to exercise genuinely
editorial versus semantic authority amendments. The editorial fixture must
keep command, inputs, prerequisites and semantic revision unchanged; the
semantic or input-changing fixture must reopen the affected closure. Check
existing owner commands before changing reuse or profile diagnostics.

## Visual Evidence

Boundary, interaction, state and data/trust: required, covered by the contract
table and its text equivalent below. Schema: no new persistent entities.
Dependency/deployment: the Validation and handoff section records the serial
source dependency; no runtime activation. Quantitative: no measured claim.

**Text equivalent:** The existing policy, selected by approved launch or
amendment, supplies the current invocation. `evidence-plan` returns a bounded
display and withholds unsafe or ambiguous argument data. Undeclared gates show
no invocation. `record-evidence` independently checks and runs exact approved
inputs in isolation. This contract and its table are canonical; the lifecycle
maintainer updates them when display admission or capture boundaries change.
