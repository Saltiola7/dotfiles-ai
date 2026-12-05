# Lifecycle tooling reconciliation

`dotfiles-ai` owns this Initiative and its [manifest](MANIFEST.json). The first
source slice repaired target reconciliation and DVC ownership together in
PR #403 (`8e53ab70`).
[declared evidence invocation](../../specs/dbsctr_v3_lifecycle/features/declared-evidence-invocation.md)
(INT-010) landed in PR #405 (`8b692cc4`).
[amendment evidence reuse](../../specs/dbsctr_v3_lifecycle/features/amendment-evidence-reuse.md)
(INT-006) landed in PR #408 (`a5a1e59f`).
[CLI diagnostics](../../specs/dbsctr_v3_lifecycle/features/lifecycle-cli-diagnostics.md)
(INT-004) landed in PR #409 (`fbf47e04`).
[draft merge guidance](../../specs/dbsctr_v3_lifecycle/features/draft-merge-guidance.md)
(INT-005) landed in PR #413 (`8de4b776`).
[evidence authority labels](../../specs/dbsctr_v3_lifecycle/features/evidence-authority-labels.md)
(INT-003) landed in PR #414 (`903167eb`).
[evidence platform diagnostic](../../specs/dbsctr_v3_lifecycle/features/evidence-platform-diagnostic.md)
(INT-011) landed in PR #415 (`062c9688`).
[recorded evidence invocation](../../specs/dbsctr_v3_lifecycle/features/recorded-evidence-invocation.md)
(INT-009) landed in PR #416 (`b46e2381`).
[evidence host ownership](../../specs/dbsctr_v3_lifecycle/features/evidence-host-owner.md)
(INT-002) landed in PR #418 (`43bd9b7a`). Next is
[evidence host observation](../../specs/dbsctr_v3_lifecycle/features/evidence-host-observation.md)
(INT-001). Use synthetic repositories and fixtures throughout. Runtime
records, client identities, consumer coordinates and operational logs
stay in private custody.

## RCA

Controller findings were checked against `dotfiles-ai` source at `e06bfde0`.
Local Git inspection of the reported large merge established that its entire
tree equaled the incoming parent
and that the completed source did not change DVC metadata relative to that
parent. Other runtime observations below are reported symptoms unless the
source establishes the mechanism. No production failure was replayed.

| ID | Finding and disposition |
|---|---|
| INT-001 | Unix sockets are intentionally denied by the evidence sandbox. Qualify a fresh, approved read-only observation bound to the actual target and gate. Reuse existing runtime bindings where they fit; a completion-time identity probe alone is not initial gate acceptance. Stale, wrong-target and unavailable observations do not pass. |
| INT-002 | The host launcher verifies ownership before entering the user namespace. Document its unmapped UID behavior; an inside-sandbox inequality check does not prove host-root ownership. |
| INT-003 | The nominal entropy check is a long-token regex that also rejects ordinary long authority labels. Use an explicit authority-label rule while preserving secret-pattern rejection; give a bounded rejecting rule without echoing the value. |
| INT-004 | Give `--timeout` a compact `1–600` range diagnostic and name the missing or malformed Begin pins. Initiative preflight already emits JSON; preserve it while making `begin --json` consistent on supported routes. |
| INT-005 | Draft delivery can complete at publication; enrolled `verified_merge` cycles instead await merge. Final Push should print the appropriate observation command with cycle and PR, and indicate where the operator supplies the actual merged head and merge object. Improve the no-active-cycle diagnostic. |
| INT-006 | Legacy amendments reset every required gate and unbound evidence has exact-HEAD limits. Policy-aware amendments already support selective reuse. A docs-only diff may still change acceptance. Test a truly editorial amendment and a semantic amendment separately. Retain only valid evidence over unchanged declared inputs and prerequisite closure, including runtime freshness where required. Give the supported `update-plan --plan <plan>` recovery for a changed committed profile. |
| INT-007 | Clean-worktree checks obscure interrupted reconciliation; Gate Commit and Final Push both demand full staged-path evidence. Bind the exact merge, prove upstream-only changes by Git, and require fresh review of the actual result. |
| INT-008 | Final Push uses the cycle-baseline diff for DVC, misattributing inherited pointers. Legacy evidence is free text; the declared route can verify files on a named remote without uploading, but completion still demands a push marker. Use merge attribution and verified file presence. Directory closure stays explicitly unverified. |
| INT-009 | Recording-time argv sanitization drops ordinary positional arguments. Preserve approved structural flags and repository-relative test selectors in new evidence; keep private paths, arbitrary shell bodies and secret arguments out of display and custody. Historical redaction is irreversible. |
| INT-010 | Approved plans already declare exact command and inputs; `evidence-plan` omits the invocation. Surface the approved invocation with appropriate privacy filtering. Test a disposable nested Python project whose environment and `--confcutdir` match its CI authority through the actual evidence entry point. |
| INT-011 | Evidence checkout isolation is Linux-only. Report unsupported platform early, without changing macOS `initiative-check`. |
| INT-012 | Cache bootstrap rejects every nonempty DVC `committed` result; `--check` only verifies configured state. Admit independently proven absent, never-hydrated tracked outputs on a clean fresh linked checkout; preserve refusals for present/modified data, unsafe names and ambiguous deletions. |
| INT-013 | A held TUI rebuild can show its desired layout while recovery remains pending. Exit 75 does not identify the failed check; an old held witness does not prove a final run comparison failed. Extend the disposable systemd fixture at the post-start, pre-observation boundary. Recover the proven same managed run once, with exact client ownership and no duplicate starts. Live recovery stays with its owner. |
| INT-014 | The managed `opencode --session ID` wrapper selects the authenticated shared-client helper; explicit `--server` bypasses it. Document the wrapper as the operator entry point. |
| INT-015 | Discovery writers intentionally lack shell; builder profiles permit some focused checks. Diagnose a permitted command denied by the effective native V2 builder policy before changing any grants. |
| INT-016 | `$USER` was reported absent. Trace the actual shell's parent between the managed TUI and shared OpenCode service; if confirmed, supply the NSS-resolved name at the owning launch boundary. |
| INT-017 | Company IaC already moved its bootstrap off the affected credential CLI. Vendor lookup behavior was not independently verified; no credential, workspace or vendor change is selected here. |
| INT-018 | Compare split `pane run` argument handling on the pinned and stock Herdr builds with disposable panes. Route to the custom-build owner or upstream according to reproduction. Split input should give a usage error. |
| INT-019 | `pane run` can type into a waiting agent. Route the shell-only option with INT-018; unknown or non-shell foreground must receive zero input. |

## Ownership and handoff

| Slice | Owner, writable scope and prerequisite |
|---|---|
| Reconciliation ownership | Lifecycle maintainer; `dbsctrctl`, matching lifecycle specs, focused reconciliation/DVC tests, helper digest pin and completion changelog. One Build writer owns A7 and A8 because Final Push and the evidence path share ownership proof. Ready for exact preflight. |
| Evidence usability | Lifecycle maintainer; same helper and related evidence/CLI contracts. First qualify declarations, then amendment reuse. Serialize with the first source slice. |
| Worktree bootstrap | Distribution maintainer; worktree helper, storage contract and its focused native tests. Independent of the controller proof. |
| Managed TUI recovery and client guidance | Distribution maintainer; existing remote-Herdr recovery Initiative, managed client runbook and synthetic systemd tests. Source diagnosis can start independently; live operation requires the runtime owner. |
| Agent environment and permissions | OpenCode control-plane/shared-service owners; start with bounded diagnostics. Vendor and upstream reports require separate review; no external filing is selected. |
| Herdr pane behavior | Managed build owner first, upstream only if stock reproduces. Neither a build change nor an external report is authorized by the first slice. |

**Text equivalent:** The lifecycle writer delivers one shared reconciliation and
DVC ownership fix before changing other paths in the same helper. Distribution
and OpenCode owners can diagnose their disjoint components independently.
Live recovery, installation and external reporting require their own approval.
Canonical source: this README and the manifest. Owner: lifecycle maintainer.
Update both when scope, ownership or dependencies change.

First slice authority: [reconciliation ownership contract](../../specs/dbsctr_v3_lifecycle/features/reconciliation-ownership.md),
existing [Engineering Profile](../../specs/dbsctr_v3_lifecycle/PROFILE.md) and
[Core source applicability plan](../dbsctr-workflow-convergence/CORE-SOURCE.plan.json).
Review the context README and CHANGELOG during the cycle. Validate publication
and instruction contracts on the exact Discovery import before launch. Native CI
qualifies the eventual source. Local Discovery artifacts do not require a separate
publication. Launch feasibility is established by native `begin --preflight`,
then registration needs explicit approval of the returned digest.

## Visual Evidence

Boundary and dependency: required; the ownership table and text equivalent
identify shared source and independently owned work. Interaction, state and
data/trust: required at the linked feature contract, where admission and evidence
are defined. Schema: no new Initiative schema. Quantitative: no performance or
savings claim.
