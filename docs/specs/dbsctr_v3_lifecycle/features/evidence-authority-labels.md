# Admit structured evidence authority labels

Owner: lifecycle maintainer. [Engineering Profile](../PROFILE.md).
Initiative: `lifecycle-tooling-reconciliation`, INT-003 (A3).
Critical risk: Python and Security. This slice changes what text may enter
approved plans and evidence custody.

| Input | Admission and custody |
|---|---|
| Authority label already admitted by the current validator | Preserve acceptance and exact bytes in approval comparisons and evidence. |
| Previously refused long human-readable label | Admit an ASCII label composed of at least two alphabetic-led, alphanumeric words separated by single hyphens or underscores, with each word at most 31 characters and the whole label at most 128 bytes. Do not canonicalize it. |
| Known secret pattern or opaque long token outside the structured form | Refuse before any capture or plan binding. Keep the existing secret-pattern check authoritative even when text matches the label grammar. |
| Invalid encoding, empty or oversized value, or a control character | Refuse with the applicable bounded rule. |

Apply one authority-label validator to both approved evidence declarations and
`record-evidence --authority`. Refusal diagnostics identify the rule and field,
without echoing the value. Leave free-text failure signatures, job names, argv,
output redaction and existing evidence untouched. A label is descriptive; it
does not authenticate the validator, grant permission or act as secret storage.

Use synthetic labels and synthetic credential-shaped strings. Test existing
labels, both long-label separators, exact policy/capture matching, size and
opaque-token boundaries, and prior secret-pattern refusals through the real
entry points. Check refusals leave the cycle unchanged and do not start the
authority. Update the helper benchmark pin and lifecycle changelog. Source-only
draft PR: kernel, Review/Integrate and Maintain/Retire apply; managed activation
is separate.

## Visual Evidence

Boundary, interaction, state and data/trust: the table covers admission and
the resulting custody boundary. Schema: unchanged. Dependency/deployment:
follows delivery of A5 on `main`; no deployment in this slice. Quantitative:
no measured claim.

**Text equivalent:** Previously accepted labels retain their meaning. Newly
admitted labels must match the structured form and pass existing secret
checks. Rejected values never enter evidence, and capture still requires exact
approval where a declaration exists. The table is canonical; the lifecycle
maintainer updates it when admission or custody changes.
