# CI-TOOLKIT-EXPANSION-001 — Add CI toolkit playbooks

Add internal playbooks for CI/CD latency, flake and critical-path evidence, and
for deterministic gates and bounded repair on agent-authored changes. Retain
existing routes, full-gate fallback and project-owned approval boundaries.
Offline routing cases cover both playbooks, mixed requests, untrusted logs and
application-only telemetry.

Implementation: `b42a40fa`. Delivery: draft PR to `main`. This source change
publishes no package, installs no host files and runs no service.

## Visual Evidence

See the [CI toolkit routing table](../features/ci-toolkit-expansion.md#visual-evidence).
**Text Equivalent.** CI observability and agent-facing scaffold design have
separate playbooks. Existing triage and redesign routes remain available.
Quantitative: not applicable; no performance result is claimed.
