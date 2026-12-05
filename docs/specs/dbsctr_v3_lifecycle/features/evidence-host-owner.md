# Verify evidence backend ownership on the host

Owner: lifecycle maintainer. [Engineering Profile](../PROFILE.md).
Initiative: `lifecycle-tooling-reconciliation`, INT-002 (A2).

On Linux, the host launcher checks `/usr/bin/bwrap` before creating
the evidence namespace. It requires host UID 0 and rejects setuid,
setgid, group-writable and other-writable mode bits. Keep these checks
and the launcher behavior unchanged.

| Observation | Meaning |
|---|---|
| Host-side backend ownership check passes | The observed owner is host UID 0 and the mode meets the existing launcher check. |
| The backend owner appears as the overflow UID inside capture | The owner is outside the namespace's UID map. This observation alone cannot establish host ownership, and the overflow UID need not be 65534. |
| Host-side stat is unavailable or does not meet the check | The existing isolation setup refuses the backend. An inside-namespace observation cannot override that result. |

Document this distinction in the lifecycle profile where evidence
isolation is described. Verify the existing Linux launcher against a
synthetic stat fixture and a disposable namespace observation. The
fixture should cover trusted ownership, wrong ownership and rejected
mode bits; the namespace observation should compare the visible owner
with the configured overflow UID and avoid assuming a numeric UID.
No helper, binding schema, host-probe capability, deployment or live
state change is in scope. INT-001 retains ownership of fresh, target-bound
host observations.

## Visual Evidence

The table is the canonical text equivalent for the two observation
points and their trust boundaries. Update it if the launcher contract
changes. There is no interface, schema or deployment change and no
quantitative claim.
