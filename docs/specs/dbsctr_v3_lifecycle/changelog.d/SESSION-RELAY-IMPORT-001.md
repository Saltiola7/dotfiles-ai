# SESSION-RELAY-IMPORT-001 — Load the managed session-relay sender

Initialize the managed coordinator before importing `relay_cli` on `session-relay
send`. A missing owner produces the existing send-unavailable diagnostic; a
structured relay refusal retains its reason. Python's ambient import path and
relay permission checks are unchanged.

Isolated CLI regressions cover checkout and installed layouts and a missing
owner. A dispatch test checks the structured refusal, and the CLI workload
fixture pins the updated core. Implementation: `7bd93572`.

Delivery: draft PR to `main`. Release, Deploy and Operate do not apply to
this source cycle. Managed installation and host verification follow separate
operator approval after merge.

## Visual Evidence

See the [send owner and diagnostic table](../features/session-relay-send-owner.md#visual-evidence).
**Text Equivalent.** Send loads the managed coordinator before dispatch.
Unavailable owners and structured relay refusals have distinct diagnostics.
Quantitative: not applicable; no performance claim.
