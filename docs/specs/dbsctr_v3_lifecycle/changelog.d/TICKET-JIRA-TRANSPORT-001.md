## TICKET-JIRA-TRANSPORT-001 — Supervise one Jira REST v3 transition

The managed tracker now provides a one-shot transport for the
[guarded writer](TICKET-JIRA-WRITER-001.md). The service owner controls
both the private registration and the short-lived credential. No hook,
timer, unit, token, or production grant ships with this change.

## Visual Evidence

| Input or interruption | Required observation |
| --- | --- |
| Read permit, correct actor and site, two identical visible inventories without a marker | `gap_observed`; zero transitions |
| Missing permission, expiry, wrong creator, conflicting marker or inventory drift | Hold without dispatch |
| One registered synthetic Story, Ready to In Progress | Commit intent, send one transition, discard the reply and report pending |
| Restart with the same journal and proof of the exact effect | Verify attribution, preserved content and state; replay returns unchanged |
| Lost request, contradictory history, revocation or outage | Preserve the journal; never infer permission to resend |

**Text equivalent:** A read permit cannot authorize a transition. Only
the registered synthetic mapping can reach the existing writer. The
service makes no content edits and cannot close a Story.

**Quantitative limits:** At most one transition POST per dedicated
journal. Two scans of up to 50 pages of 100 Stories share one deadline.
Each transport call has a 30-second default and a 60-second maximum.
The isolated HTTPS process bounds response bodies to 1 MiB. Redirects,
proxy discovery and automatic retries are disabled. A local timeout
cannot establish whether the remote side applied a request.

### Operator qualification

1. Apply the reviewed tracker package on Omarchy or RHEL. Keep automatic
   synchronization disabled. Run the transport and guarded writer tests
   against the installed modules in a disposable home first. Verify the
   installed source, user service isolation and the operator's project
   visibility independently. Two identical scans prove only what this
   actor can see.
2. Use an owner-controlled one-shot systemd user service named
   `dbsctr-jira-pilot.service`, with restart disabled, private data outside
   Git, no shell interpolation and no repository code on the import path.
   Provide two read-only credentials via `LoadCredentialEncrypted=`:
   `jira-scope` and `jira-pilot`. Use the trusted installed interpreter
   in isolated mode with bytecode writes disabled. Add only the installed
   package parent to the import path and invoke
   `engineering_ticket_upkeep.jira_pilot.run()` once. Retain only its
   bounded result. Never log arguments containing credential material,
   remote responses, exceptions with locals or credential contents.
3. `jira-scope` is JSON with `target` and `registration`. The target
   contains `cloud` (canonical cloud UUID), `site` (HTTPS origin),
   `actor` (account ID), `project` and `story_type` (decimal ID strings),
   and a fresh `marker` starting with `dbsctr-pilot-`. Start with null
   registration. Compute `jira_pilot.scope_digest(raw_scope_bytes)`
   privately for the exact scope. The separate `jira-pilot` JSON contains
   only integer `schema_version` 1, that `binding` digest, `expires_at`
   (Unix seconds, within one hour and beyond the request deadline), and
   `token` (operator-provisioned OAuth bearer). The service reads only
   its fixed credential directory. Begin with read access to the site,
   current account and visible Stories. Verify effective permissions;
   never extract an existing CLI or connector session.
4. Require `gap_observed` and independent approval of the disposable
   identity before creation. Reserve the marker privately before any
   external create call. Under supervision create at most one Story as
   the same actor, title `[TEST] ` followed by the marker, with exactly
   that marker and `synthetic-test` as labels. Verify unique readback
   and prepare the approved Ready state. The service cannot create it.
5. Pre-create a dedicated empty mode 0600 journal in an owner-only
   directory outside the checkout. Replace null registration with the
   operator's approved synthetic standalone record: `worktree` (canonical
   path), `head` (exact committed consumer revision), `journal` (canonical
   path), `key`, `id`, `transition`, `workflow` (ordered Ready, In Progress,
   In Review and shared Closed IDs), and `resolutions` (ordered Done and
   Won't Do IDs). Use decimal strings for IDs. Recompute the binding on
   that host. Grant only required reads and the supervised transition.
   The identity, committed declaration, marker, mapping, journal inode
   and actor must match. The API gateway is fixed to `api.atlassian.com`.
6. Run once for dispatch and separately for recovery and replay. Confirm
   the private receipt and native history independently. An unchanged
   state alone supplies no proof. No server-side atomic revision check
   is claimed. If uncertain, stop and retain all evidence. Only after
   proof may the operator close the disposable control separately.
   Revoke the credentials and leave the service inactive. For rollback
   restore the prior reviewed package with writes off, preserving the
   journal and private registration. Never replace a missing journal to
   retry. Actual host, live transport and real delivery evidence remain
   separate from controlled tests.
