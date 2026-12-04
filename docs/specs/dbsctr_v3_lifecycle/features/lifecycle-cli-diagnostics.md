# Make lifecycle CLI diagnostics actionable

Owner: lifecycle maintainer. [Engineering Profile](../PROFILE.md).
Initiative: `lifecycle-tooling-reconciliation`, INT-004 (A4).
Critical risk: Python and Security, because Begin handles exact launch authority.

| Boundary | Required behavior |
|---|---|
| `record-evidence --timeout` | Preserve inclusive integer bounds 1–600 and default 600. Show a compact range in help and reject invalid values without listing 600 choices or echoing supplied text. Invalid input must not launch evidence or mutate the cycle. |
| `begin` registration pins | Where the selected route requires an Initiative, plan, repository or launch pin, identify the missing or malformed option by name. Preserve distinct stale/mismatch refusals and existing exit status. Do not print rejected pin values or bypass exact approval. |
| `begin --json` | For supported successful registrations, stdout is one JSON result, preserving its existing schema; prompts and operator notices use stderr. The already-JSON preflight preserves exact plan shape, digest, and mutation behavior. Failure stays nonzero with diagnostics on stderr. Preserve existing invocation and output behavior without `--json`. |

First test timeout edges and bounded help, missing and malformed pins, and
successful and refused Begin routes through existing parser and registration
fixtures. Cover plain and Initiative Begin, preflight, exact approval,
follow-up, and local-only compatibility where the output crosses those routes.
Check no cycle or refs changed on rejected local input. Preserve runtime
toolchain authority, historical records, and approved output custody. Update the
helper benchmark pin and lifecycle changelog. Source-only draft; all kernel
gates, Review/Integrate and Maintain/Retire apply. No Release, Deploy or Operate.

## Visual Evidence

Boundary, interaction, state and data/trust: the table distinguishes parse,
approval and result output. Schema: reuse existing success and preflight
objects. Dependency/deployment: follows INT-006 on `main`; activation is
separate. Quantitative: no measured claim.

**Text equivalent:** Argument checks precede registration or evidence execution;
errors identify requirements without disclosing pins. JSON changes presentation,
while approval and preflight keep their existing meaning. This table is canonical;
the lifecycle maintainer updates it when output or admission changes.
