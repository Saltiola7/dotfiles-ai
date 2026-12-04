# Diagnose unsupported evidence capture platforms

Owner: lifecycle maintainer. [Engineering Profile](../PROFILE.md).
Initiative: `lifecycle-tooling-reconciliation`, INT-011 (A11).
Critical risk: Python and Security; this changes admission to evidence capture.

The checkout isolation backend is Linux-only. Today the platform check
happens after sandbox scratch allocation, and capture can record an
unavailable observation even though the host was unsupported from the start.

| Condition | Required behavior |
|---|---|
| Valid `record-evidence` invocation on macOS or another non-Linux platform | Exit unsuccessfully with a bounded diagnostic naming `record-evidence` and the Linux requirement. No stdout, cycle lookup or mutation, scratch allocation, validator invocation, or evidence output. This applies inside and outside a checkout. |
| `record-evidence` on Linux | Preserve admission, evidence custody and the existing diagnosis when the backend is unavailable or untrusted. |
| `initiative-check` on macOS or Linux | Preserve read-only manifest validation and its existing output. |

Use a simulated macOS platform at the actual CLI dispatch entry point, with
synthetic state and a valid manifest. Verify the diagnostic is produced
before dispatch reads a cycle or starts a command, and verify
`initiative-check` still succeeds. Run the Linux evidence regressions and
update the CLI benchmark helper pin and lifecycle changelog. Source-only
draft PR; no managed activation or live runtime change.

## Visual Evidence

The table is the canonical text equivalent for the CLI interaction, state
and trust boundary. The lifecycle maintainer updates it when admission
changes. Schema, dependencies, deployment and quantitative claims are
unchanged; there is no graphical interface.
