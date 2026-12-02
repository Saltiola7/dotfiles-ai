# Managed Herdr recovery and maintenance

An unmanaged reconnect rewrote a managed TUI save while the managed server
was stopped. The retained final-save receipt does not match any available
snapshot. The pre-stop inventory proves session bindings at observation time
but does not describe the complete layout. The first slice therefore provides
an explicit rebuild rather than changing automatic restore.

| Slice | Risk | Readiness |
|---|---|---|
| Held TUI rebuild | Critical | Ready for source-cycle preflight |
| Managed reconnect and maintenance | Critical | After recovery; identify the installed bridge entry point and any binary delivery dependency |

Distribution owns source and disposable qualification. The workspace owner
and Fork A own the private plan, live approval, rollout and acceptance. One
writer proceeds in order because both slices touch managed TUI transitions.

## Held TUI rebuild

Use the current Mac layout for topology, with explicitly retained VM panes.
Keep one pane per exact session and leave a duplicate pane as a plain shell
at the same location. Keep owner-approved omissions explicit. Workspace
directories and shared-store session identities must be verified again after
the final catch-up, before requesting live approval.

Live acceptance expects **70 unique agent panes and 3 plain shells**. Of the
69 in-scope Mac agent panes, 47 hold pre-stop agents, 20 hold distinct
Mac-only agents, and two duplicate Mac-only panes become shells in place.
The three agents retained in their previous VM tabs bring the pre-stop
total to 50. One Mac-only agent is still due in the final catch-up. The
controller validates the approved plan's exact set, without hard-coded counts.

| State | Required outcome |
|---|---|
| Held offline state, completed TUI journal, valid private plan | Read-only preview binds the exact plan, retained state and approved selection. Report counts, not IDs or paths. |
| Missing session or directory, duplicate binding, changed plan or held state, or unproven process ownership | Refuse before layout mutation. |
| Exact approval and fresh proof of absence | Preserve original held artifacts, persist new managed startup intent, and launch through the managed unit. |
| Interrupted or ambiguous write or start | Keep recovery intent and originals; verify the observed effects before continuing. Never clear the old hold by editing records or restart an unknown process. |
| Candidate started | Verify managed ownership, approved topology and a unique exact client for every planned agent before reporting rebuilt. |

The table describes the ownership transition: only an independently approved
plan can authorize this new layout. Existing shutdown receipts authorize only
their matching saves. Expired, changed or incomplete evidence cannot authorize
a new start. Existing restore and switch semantics stay in effect.

Validate focused controller and native fixtures, plus a disposable Linux
managed-unit run for the held rebuild. The source PR does not authorize any
operation on the shared workspace. Fork A verifies the live counts and layout
before cutover continues.

## Reconnect prevention and maintenance

Make the managed default-session bridge attach-only and let `remote-herdr`
own the maintenance transition through systemd. Verify refusal without any
unmanaged start or save rewrite while the managed server is down, and normal
attach while it is up. Coordinate restore, verified shutdown, backend
readiness, and managed resume. The current runbook's pre-maintenance pause
remains the operator procedure pending qualification.
