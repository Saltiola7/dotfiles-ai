## TICKET-JIRA-WRITER-001 — Recover a guarded Jira transition

The installed `Coordinator.sync_stories` accepts `JiraWriter` for one
mapped, open Story. The trusted owner supplies fresh facts, grants,
an approved transition route and a qualified authenticated transport.
Leave synchronization disabled without these inputs. The adapter accepts
only status changes between approved open states. The planner receives
no editable content. Closure, comments, creation and planning stay outside
this grant.

## Visual Evidence

| Condition | Expected result |
| --- | --- |
| Incomplete coverage, wrong actor, extra required fields or stale revision | No POST |
| Two workers share one journal | Only the reservation winner can send |
| Crash before dispatch or uncertain response | Retain intent, reconcile without sending |
| One matching latest event across all pages, same actor, status pair and preserved title and ADF | Verify receipt and replay with zero writes |
| Changed document, competing edit, missing attribution or revoked grant | Keep the unresolved claim |

**Quantitative acceptance criteria:** With two workers sharing one journal,
one approved transition produces at most one POST. Recovery and replay
produce zero additional POSTs and zero changes to the title or description.

**Text equivalent:** The existing private SQLite journal retains the attempt
and a digest of the route, status, timestamp and content. Jira history
metadata echoes the attempt and prior timestamp. Recompute the digest
using fresh content. The timestamp is not an atomic server precondition.

**Deployment and operations:** Run `tests/test_engineering_ticket_jira_writer.py`
and the distribution tests in disposable Omarchy and RHEL profiles.
Check that the trusted transport enforces its specified deadline (at most
60 seconds), refuses redirects and retries, and reports complete coverage.
The adapter reads at most 100 history pages of 50 entries. A transport
failure or partial history cannot release an uncertain claim. Controlled
tests supply no production credential or live transport qualification.
For rollback disable dispatch, preserve the journal and restore the
previous package together. Reconcile any outstanding attempt before
allowing another writer.
