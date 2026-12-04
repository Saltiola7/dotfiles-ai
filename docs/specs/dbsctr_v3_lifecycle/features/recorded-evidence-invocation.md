# Retain approved structural argv in new evidence

Owner: lifecycle maintainer. [Engineering Profile](../PROFILE.md).
Initiative: `lifecycle-tooling-reconciliation`, INT-009 (A9).
Critical risk: Python and Security; this changes the persisted projection
of evidence invocations.

`evidence-plan` already projects approved pytest invocations. The
recording path uses a separate generic sanitizer, which loses module
and test selectors even when the declared invocation matched exactly.
Reuse the existing projection and its committed-input checks.

| Capture input | Persisted evidence argv |
|---|---|
| Exact approved authority and argv; supported pytest roles with repository-relative, committed selectors inside declared input scope | Retain the same safe structural elements as the plan preview, bound to the commit being captured. |
| Exact approval with inline code, private paths, unknown roles, parameter values or unproven selectors | Keep the preview's redaction. Fall back to the generic sanitized projection if the projected argv is empty, oversized or cannot be proven against the captured commit. |
| Undeclared invocation or authority/argv mismatch | Keep generic sanitization and the existing admission result; never borrow the declaration's display. |
| Historical evidence, reuse records and bindings | Keep existing bytes and equality rules. Redacted values are not recoverable. |

Preserve envelope shape, argv population and serialized size bounds. Do
not change subprocess argv, invocation digests, output handling or access
to evidence. Test the persisted envelope in the existing synthetic nested
pytest fixture, including attached and separate options. Cover mismatch,
redaction, historical immutability, and fallback at the serialized bound.
Update the CLI helper pin and lifecycle changelog. Source-only draft PR;
managed activation is separate.

## Visual Evidence

The table is the canonical text equivalent for command admission,
projection and custody. The owner updates it when those rules change.
No schema change, deployment or quantitative claim is selected.
