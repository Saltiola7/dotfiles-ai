# MANAGED-RELAY-HOST-001 — Select the local Linux relay

Direct reads and search use the [managed role and platform](../../../initiatives/native-slice-builders/MANAGED-RELAY-HOST.md)
together. The reader checks both again around service qualification and
preserves the existing project, assignment and send permission checks.

## Visual Evidence

| Local evidence | Reader or search result |
| --- | --- |
| Managed workstation on supported Omarchy or Arch Linux ARM | Use `omarchy`. |
| Managed remote user on RHEL 10 x86-64 | Use `rhel`. |
| Missing, conflicting or changed host evidence | Refuse the reader and report a gap in search. |
| Query for the other host only | Report a gap without looking up local credentials. |

**Text Equivalent.** A reader can represent only the verified local host.
An unavailable service leaves a gap even when the role matches.

**Quantitative evidence:** Gate Commit `8cab25b4` adds 87 regression cases.
All 390 affected cases passed on Python 3.14. Compilation and the pinned
`ty` check passed on the three changed files. No gate exception was used.

Delivery targets a draft PR to `main`. Installation and live checks remain
with the paired Linux rollout. For recovery, revert the reader and its tests
together through reviewed source. No service or permission change is needed.
