# Bind evidence to a fresh systemd user-service observation

Owner: lifecycle maintainer. [Engineering Profile](../PROFILE.md).
Initiative: `lifecycle-tooling-reconciliation`, INT-001 (A1).
Critical risk: Python and Security. This slice adds a host-side read at an
evidence trust boundary.

An approved runtime gate may select one fixed read: prove an exact service
is active in the controller user's local systemd manager and identify
that activation. Approve the unit name and freshness bound in the gate's
runtime declaration. Reject aliases, patterns and non-service units. The
existing command-based runtime declaration keeps its current behavior.

| Step | Acceptance and custody |
|---|---|
| Admit | Require the exact approved gate, validator authority and argv. The new runtime declaration selects a controller-owned operation, never user-supplied host argv. Existing local-only runtime restrictions still apply. |
| Observe on the host | Call trusted `/usr/bin/systemctl` with `--user show` for the exact approved unit, using the local user manager and a fixed property list: `Id`, `LoadState`, `ActiveState`, `InvocationID`. Ignore caller bus overrides. Accept only the exact returned unit ID, loaded and active state, and one nonzero invocation ID. Bound execution and use fixed diagnostics. |
| Capture | Observe freshly around the sandboxed validation and require the same activation across both observations within the approved time bound. The controller combines the verified observation with the validator verdict. The validator receives neither host command access nor a daemon socket, and cannot supply its own identity for this mode. |
| Bind and reuse | Bind the verified identity to the existing cycle, gate, approved policy and input snapshot. At completion, use a fresh read of the same unit and require the saved identity and age to still qualify. Keep historical evidence and legacy runtime behavior readable. |
| Refuse | Wrong target, restart, stale evidence, malformed metadata, an unavailable manager or an unqualified validator cannot pass. Keep raw service metadata and private target selections out of diagnostics and public artifacts. |

Qualify one disposable Linux user service: its exact result passes; a wrong
unit, inactive or unavailable target, and activation change are refused.
Test initial Gate acceptance and completion separately. Retain the existing
socket denial and test that the sandbox cannot satisfy the host observation.
The native preflight observed the exact unit and active state, and verified
that a controlled restart changed its invocation ID. That read alone does
not qualify controller integration or application health.

Source-only draft PR. Update the helper benchmark pin and lifecycle
changelog. Managed installation and any live consumer qualification are
separate, and this slice starts or restarts only its own disposable fixture.

## Visual Evidence

The table is the canonical text equivalent for interaction, state, data
and trust boundaries. The approved declaration is the only schema
extension; historical evidence remains readable. No new deployed broker
or quantitative claim is selected. The lifecycle maintainer updates this
table when the observation contract changes.
