# Session relay

## Domain

An **exchange** belongs to one originating turn and task. A **request**
addresses one existing top-level session. A **return** is an explicit
response to that request, tied to the producer and current task revision.
The **digest** is the exchange's single consolidated notice to the origin.
All four are data. Even a quoted approval is neither permission nor a gate,
assignment, dependency release, review clearance or delivery receipt.

Lifecycle owns correlation and the private execution journal. OpenCode
owns session identity, permissions, the queue and message evidence. The
[worker controller](worker-continuation.md) owns assignment and initial
release; the [coordinator](integration-coordinator.md) owns target order.
The relay never creates sessions, registers work, updates a ref or asks
another relay to forward a prompt. The [routing contract](../../../initiatives/native-slice-builders/HANDOFF-RELAY.md)
defines the ordinary conversation and attention boundaries.

## Behavior

| Given | When | Then |
| --- | --- | --- |
| Two hosts, similar titles, a child and an unavailable service | The operator asks who is working | Rank exact matches, return coverage and gaps, and make no deliveries. A match alone proves no ownership. |
| A session working outside its opening directory | A verified assignment names a linked checkout | Join the registered checkout, committed intent, cycle and observed delivery separately. A stale or missing link cannot authorize a send. |
| One direct inquiry or a reviewed group | A recipient, purpose, scope, revision or budget changes | Require fresh authority. Plan, children, archived destinations and unverified senders cannot initiate effects. |
| A busy recipient, lost acknowledgement or two simultaneous resumes | The primary disconnects | Keep the pending request. Claim once, then inspect the exact native item. Never infer delivery from activity or resend on silence. |
| Two workers, a reviewer and a dependent | Progress, a question, unrelated turns and a stale review interleave | Keep each correlation separate. Surface outstanding decisions at the owner. Only independent delivery evidence can release the dependent. |
| A duplicate, conflicting or late result | The primary returns | Recover the first terminal result and identify disagreement or missing evidence. No second digest, approval or reply loop. |
| Expiry, revocation, changed service or missing permission | A tick finds prior effects | Reconcile observable facts independently. Hold new sends, including the return. Preserve private evidence. |

## Interfaces and trust

`dbsctrctl session-relay search` defaults to the authorized Omarchy and
RHEL readers. Narrow by topic or exact session, role, project or state;
include archives only on request. A service-local reader filters metadata
before export. Use a continuation cursor for more. A missing host, timeout,
malformed page or incomplete scan is a gap, never proof of no matches.
Carry gaps through the last page. Keep the same query, grant selector and
assignment across pages. Restart if the assigned service, writer or worker
recipe changes, or if membership changes while reading a split page.
The standalone CLI binds the local reader and
reports the other host as unavailable. The paired rollout supplies the
second authorized reader through the same read-only interface.
Only a separately permitted, narrowed query can request excerpts from user
text or completed answers. Never return reasoning, tool bodies or histories.

`session-relay task` reads the selected checkout; `status` reads an existing
exchange. Neither enrolls a project, opens a cycle or searches for grants.
The versioned task projection includes a source, revision, observation time
and freshness per group. Missing, stale and conflicting facts stay distinct.
Unbound checkout facts are leads, not session assignments. Inspect a known
grant only through its read-only status owner. Keep join keys, local paths,
raw Cycle Records, receipts and unfiltered provider data private.

For `task` or `search`, select either `--grant` (Initiative Auto) or
`--draft-grant` (draft batch) with the known grant digest. Match the private
Begin receipt's grant, activation, session, launch and cycle to the retained
assignment and the registered checkout before naming a worker. A mismatch
leaves the owner unknown. Search uses the launcher's writer fingerprint,
including its credential reader and, for a worker recipe, the recipe digest.
It checks the native session's role, checkout and top-level identity. Track
selected assignments across inventory pages before applying display filters.
If a selected worker is missing at the end, report a coverage gap.
The age of a previous successful CI read
cannot verify a newer stale, unavailable or untrusted observation.

For a draft exchange, `status EXCHANGE --draft GRANT SLICE` selects that
worker's existing journal. Pass the returned cursor unchanged to `--offset`
for the next status or preview page. Preview uses a numeric offset. Status
binds the cursor to the exchange, answer history and delivery state. If the
snapshot changes, restart without `--offset`, even if the counts look the
same. Status counts visible records (`total`)
separately from `recipients`. Until a result closes the request, each
question, blocker and finding remains visible in sequence order. Only
questions and blockers count toward `decisions`. When none of these records
exist, show the latest progress or the pending request.

`session-relay preview` describes an exchange without reserving it. The
native owner supplies the verified turn, service, role, provider, workspace,
subject and effect permission independently of text, CLI options and session
environment. One direct operator request covers one recipient. Broader
outreach needs one exact review of recipients, purpose, requested response,
data scope and maximum wakeups. Managed routes additionally require the
retained activation and its named scope. A legacy grant gains no route.
Use the same service step for authorized delivery and reconnect; never
translate a preview, digest, model response or command line into consent.

`session-relay send --to SESSION --request KEY --purpose NAME [--from SESSION]`
sends one message from standard input to one verified top-level session, and
only in Build after OpenCode's permission prompt. It refuses a fork, a busy
or queued recipient, a used request key, a saved allow for the command
itself, and a read-back that differs from what was posted. It posts once and
returns one receipt. Its metadata carries authority `none`. The sender is
caller-supplied and unauthenticated. The
[permission contract](../../../initiatives/native-slice-builders/WORKER-PERMISSION.md)
owns the rules; the [control-plane specification](../../opencode_control_plane/features/worker-permission.md)
states the implementation.

An operator answer of `always` is saved by the runtime for the whole
repository project, across its worktrees, as a command prefix: `dbsctrctl *`
for any `dbsctrctl` command. The helper treats a saved pattern as matching
when it covers the command. It lists saved permissions and removes one by ID
only through the two admitted routes,
`GET /api/permission/saved?projectID=<exact selected project>` and
`DELETE /api/permission/saved/{id}`, and does nothing else with them. The
selected project is bound explicitly: `--project` must be one token matching
`[A-Za-z0-9][A-Za-z0-9._-]{0,127}`. Missing `--project` is a usage refusal; a
malformed selection is held as `project_invalid`, and a mismatched or
ambiguous binding is held as `project_mismatch`, with zero permission writes,
deletes or replay. Before a permission decision, verify service identity,
operator role `swarm`, session `projectID` and coordinator directory. Legacy
records without `project` remain readable with `state_root` preserved. The
exact project-scoped service-local lookup identifies the selected owner's
project instead of a service default that may differ. Bare, extra-query,
duplicate-query, malformed-project and wrong-project `GET` requests, and every
other method or path, are refused as `Invalid` before any request. `Route`
fields remain unchanged for journal compatibility. An unresolvable or
mismatched project fails closed without reading or deleting another project's
entries. A dispatch command in supervised mode refuses while a saved allow
covers it. The end of a grant, seen by a dispatch, resume or status command,
removes every matching one and reports each outcome; a failure is reported
and never described as removed. Existing saved entries are preserved by
previews and verification.

## Visual Evidence

**What survives a disconnected conversation?** Lifecycle maintains this
table with the native and private journal contracts.

| Record or transition | Owner and required proof |
| --- | --- |
| Exchange → one request per destination | Bind version, originating turn, task, revision, scope digest, operation, origin and recipient roles and identities, parent correlation, evidence reference, sequence, expiry and payload digest. Reject unknown fields and versions. |
| Pending → claimed | Recheck the exact route, current subject, authority and availability. Persist the immutable native message ID before one queued prompt. A managed initial assignment uses its existing ID and writer. |
| Claimed → queued → consumed | Check explicit session and message IDs, user type, delivery, `payload.text` and metadata in the inbox. After departure require the exact session-scoped message GET, matching ID, top-level text and metadata. A conflicting session fails. A POST alone proves neither step. |
| Consumed → zero or more updates → one terminal | Require a completed, explicitly correlated producer response from its exact session at the right revision. Store evidence by reference. Coalesce progress, retain questions and blockers, and fence conflicting sequences or terminal outcomes transactionally. |
| Exchange → at most one digest | Summarize results and omissions privately, reserve and verify the origin delivery like a request. Reconnect reads current facts. Never answer an acknowledgement. |
| Ordinary send → one receipt | One verified top-level recipient, idle with an empty inbox, a never-used request key and no saved allow for the command in the explicitly bound project. One post, then an exact read-back of text and metadata. Creates no journal, grant or reservation. |

**Text Equivalent.** A private reservation precedes every managed send. An
ordinary send has none: the operator's answer to OpenCode's prompt is its
whole authority, and it carries none forward. Read native
pages newest first until the request or the previous scan boundary. Keep
candidate message IDs by the decoded JSON `request` field. An evidence
reference to another request cannot answer it. Verify exact replies oldest
first. An invalid timestamp holds that worker at the affected message.
Other workers can continue. A missing boundary or regressing sequence holds
the return. The first terminal result survives a later conflict.

Check the service identity before and after each GET. Verify the session
again after reading an inbox item, consumed message or answer page, even
if the page has no replies. If the service changes or the session moves,
keep the previous delivery state and checkpoint. Resume with the original
binding and message ID.

An unfinished reply holds its page even when a newer user turn is visible.
Only verify staged IDs once the scan reaches its boundary. A paused reader
cannot verify the first page of a newer, incomplete scan. Advance the
boundary to the leading completed message only after verifying the entire
range. Remember its ID, not unrelated text.

After a multi-page scan, interrupted verification or recovery of an older
journal without a checkpoint, `confirming` means the next tick must check
for newer messages before sending. An unchanged page cannot put verified
replies back into the queue.

Number each read per request before contacting the service. Only the latest
read may advance that request or set a readback hold. A sender can record
a delivery failure only in the state it reached. A delayed busy check
cannot put a hold on another sender's claim.

Before claiming the digest, verify each request as queued or consumed.
If a question arrives while another request is being sent, check that
message by ID. A reservation or successful POST alone is insufficient.
Wait for the latest scans of consumed requests to finish. A hold on **any**
recipient blocks both the claim and the final send. Other recipients'
replies and open decisions remain visible in `status`.

Check both ends after the availability lookup, before spending a wake.
Repeat those checks after the claim. For a digest, verify each contributing
producer and exact reply, and check the identities of outstanding peers.
Compare the verified summary with the journal and recheck permission at
each decision. The journal serializes these decisions; no transaction
spans a native call.

A concurrent read alone cannot cancel the return. A changed result or
conflict stops the send. If a hold clears before the claim, the next tick
can proceed. After a claim, recovery only inspects the reserved message,
even if the hold clears.
Replays cannot spend a wake twice. A return goes only to its original owner.

| Concern | Decision |
| --- | --- |
| Boundary | required: Domain ownership and interfaces |
| Interaction | required: transition table |
| State | required: transition table and recovery cases |
| Data/trust | required: source-local filtering and independent authority |
| Schema | required: exchange, request, return and digest cardinalities above |
| Dependency/deployment | required: [delivery order and Linux qualification](../../../initiatives/native-slice-builders/WORKER-EXECUTION.md#delivery-ownership-and-validation) |
| Quantitative | required: attention limits below |

## Limits and maintenance

| Surface | Maximum |
| --- | --- |
| One answer page, including omissions and cursor | Eight summaries, 4 KiB UTF-8, split at complete records |
| Permitted excerpts within that page | Two of 512 bytes each |
| One coordination round | One wake per approved recipient and one return, subject to the smaller reviewed budget |
| Search, routine progress, duplicate or acknowledgement | Zero unsolicited turns |

Report attempted wakes, observed consumption, suppressed repeats, bytes
and known usage separately. Unknown tokens are not zero. Keep finite scan
and time budgets local. Use existing controller boundaries, never model
polling. Check focused relay, Initiative, writer, registration, publication,
CLI and lifecycle tests plus Python compilation before publication.

This is additive private state in existing custody, not a Cycle Record
migration. On disable or rollback stop new effects, preserve unsettled
claims, decisions and evidence, and keep compatible observation available.
Retire a route only after its claims settle. Requalify after code, protocol
or service changes. The OpenCode slice owns native permission and command
activation. The paired Linux rollout owns deployed host bindings, live
cross-host evidence and recovery. Controlled transports prove source
behavior only.
