# Integration runtime adapters

Discovery amendment to [integration coordination](integration-coordinator.md).
Owner: lifecycle maintainer, with distribution and native CI owners at their
existing boundaries. Critical risk; the existing Engineering Profile and
Python, Security and Cloud modules apply. This contract prepares one cohesive
shared-source slice. Installation and repository activation follow merged source
and actual target qualification; this document establishes neither.

For `target-turn`, the [reconciliation contracts](#target-turn-reconciliation-contracts)
below are the normative Given/When/Then requirements for this slice. They state
required behavior, not a gap report. In particular, the shared freeze claim API
remains API-only with no production freeze caller in this tree (separate slice),
and ordinary local `final-push` of an unenrolled cycle is exempt from shared
exclusion with local-only custody, as decided in [Cross-clone turn, freeze,
publication and repair
serialization](#cross-clone-turn-freeze-publication-and-repair-serialization).

## Outcome and ownership

Keep independent PRs, concurrent coding and all individual phase commits. One
durable coordinator per enrolled repository holds the final-candidate slot across
base refresh, existing native CI and verified ordinary merge-commit delivery. The original task
retains delivery and repair responsibility until the target contains its change.
Queued work can progress independently of its computer. Code repair waits for
the original task to resume; no new agent or conversation is launched.

| Owner | Interface and boundary |
|---|---|
| Lifecycle producer | Validate private records, gates, ownership and custody; produce public-safe source descriptors and private delivery obligations |
| Shared core | Closed schemas, FIFO, revisions, reservations, shared ref exclusion claims, generation fencing, archive and complete append construction |
| Native adapter | Authenticate admission, observe policy/checks/security, retain source, refresh enrolled heads, merge and reconcile native outcomes |
| Distribution | One compatible installed generation and existing repository-policy owner; explicit credential and target enrollment |
| Consumer CI | Existing workflows, conditional checks, production eligibility and producer definitions |
| Dagger owner | Separately enrolled shadow observations; no execution, reuse, admission or merge authority from this change |

The shared source slice includes lifecycle, native and policy interfaces together
because their version bindings must agree. It does not change existing expensive
CI triggers, runner matrices, typing obligations or production promotion. This is
coordination first, not a runner-capacity or test-result-reuse change.

Cross-clone and cross-host serialization of turn refresh/merge, freeze,
publication and repair uses only the remote control-branch exclusion ledger
over the existing expected-head compare-and-swap append path. Each persisted
claim binds one owner digest, exact repository and sorted unique full
`refs/heads/...` refs. Local markers remain intra-clone only and never establish
exclusive ownership across clones or hosts. No new queue, global lock or
elapsed-time release is introduced.

## Versioned source, refresh and local outcomes

SourceSeries v1 and offline readers remain supported. Add closed v2 records for
ordered source entries and native refresh correspondence; never reinterpret v1
phase IDs as current rebased IDs. The producer derives the complete owned source
interval from validated private records, actual Git objects and the published PR.
Entries distinguish recorded phases, approved Discovery imports and authorized
control wrappers, including entries between phases. Every required import is
accounted for even when its recorded gate list is empty. Missing, duplicated,
reordered or unexplained work refuses admission.

A native projection binds immutable original entries to the actual current PR
head and ordered refreshed entries. Candidate v2 binds that projection as well
as original source, exact base/head/tested object, tree, plan, policy and generation.
Original source and original gate evidence never change. A later repair produces
a new immutable revision under the same obligation. Historical original-to-source,
source-to-refreshed and refreshed-to-landed mappings remain individually verifiable.
An unsupported merge, empty/dropped commit or ambiguous replay blocks delivery;
tree equality alone cannot compensate for a missing phase.

Distinguish a stable opaque `obligation_handle` from a unique `ticket_handle` for
each immutable source revision. Replacements receive new ticket handles; no handle
is reused for changed source. A bounded obligation index holds its current pointer
and cumulative counters; immutable revisions/archive links retain history, read
with bounded pagination rather than an ever-growing index array. Supersession CAS checks the expected
current ticket and reserves exactly one successor/repair owner before adding the
replacement at queue tail. Duplicate retries return that successor; stale requests
cannot create competing successors or reset accounting. Archived ticket paths use
their unique ticket handles. Status by original obligation resolves the latest
revision and all retained historical outcomes without confusing superseded work
with delivered work.

Private versioned DeliveryObligation, IntegrationGrant, ChildAuthorization and
DeliveryOutcome records extend existing lifecycle custody, not a second lifecycle
kernel. They bind the exact schema-5 record, source/evidence digests, original task,
scope/risk/target, allowed operations, source revisions and cumulative repair facts.
They contain private task mappings; public metadata uses opaque handles and
bounded digests only. Native requester attestation is an explicit trust policy:
the enrolled requester reports private validation truthfully. Hashes bind content;
they do not independently prove gate execution or human identity. This release
does not require a new signing infrastructure.

A completed source-delivery Cycle Record remains immutable. `accept-outcome`
validates native merge proof, original record binding and original-object custody,
then writes a separate outcome through the supported lifecycle API. It neither
reopens the parent nor fabricates a legacy external-completion receipt. Extend
the existing preservation/retirement verifier to consume this qualified outcome;
receipt arrival alone never authorizes branch/worktree deletion. Local status
distinguishes source-cycle completion, remote delivery pending, post-merge result,
receipt acceptance and separately guarded retirement.

## Inherited routine repair

Reuse fresh Initiative follow-up preflight, published-prefix ownership, locks and
pending gates. A qualified repair child belongs to the original delivery obligation
and owns only new work after the observed published prefix. It does not rewrite
the parent or carry passing checks across changed inputs.

Keep Cycle Record schema 5 and existing nested approval schema 1. Add only the
closed nested approval variant below, validated through controlled private grant
and ChildAuthorization custody on record reads and registration:

| Field | Required value |
|---|---|
| schema_version | integer 2 |
| method | integration_grant |
| launch_digest | exact fresh child launch digest |
| authorization_digest | immutable ChildAuthorization digest |
| authorized_at | UTC derivation timestamp; never described as fresh human confirmation |

The child authorization binds parent grant/obligation, current native source/base,
profile/plan, exact launch and mechanical scope assessment. Live use also checks
current enrollment and revocation. Historical provenance is validated against its
stored authority, not an unrelated current profile. Old helpers reject this new
variant instead of ignoring it. Other approval modes retain their existing meaning.

Routine corrections within approved intent inherit the grant. Material behavior,
scope, risk or authority changes require the operator for that task. Diagnostics
are untrusted data, never new instructions. Preserve cumulative failures/progress
across children and revisions; waiting is not repair. Do not rerun unchanged
failures without a concrete correction. Base movement, a clean refresh,
evidence readback or observing an in-progress run spends no repair. The
single-repair ceiling is enforced by one shared-ledger repair reservation per
delivery obligation, counted once across retries, revisions, clones, hosts and
restarts; an explicitly reviewed zero is honored and permits no repair
reservation. The reservation is
keyed to the delivery obligation and immutable authorization digest, is
idempotent for that same authorization and refuses a competing owner or any
attempt beyond the ceiling. An unchanged failure with no permitted correction
becomes an explicit blocker. The separately scoped legacy supervised `ci-repair`
local per-fingerprint ledger keeps its own local route but is not cross-clone
authority and cannot authorize or account for a protected delivery repair.

## Durable state, retention and revision lifecycle

Use the existing repository-local control branch, with one unique orphan genesis,
pinned root and current native no-force/no-delete enforcement for every admitted
writer. Never initialize missing state while handling a normal command. Unknown
schema, root/policy drift, malformed data or unavailable enforcement refuses safely.
All ledger paths remain bounded closed data; no source files or executable config
are loaded from the control branch.
Activation also requires native update restrictions: every actual control-ref
updater must be an enrolled trusted mutator or qualified same-slot recovery
identity. Ordinary repository write permission is insufficient. Keep that update
restriction separate from independently nonbypassable no-force/no-delete rules;
an update exception must not authorize custody destruction. Enumerate effective
writers and rule bypasses, and prove denied ordinary-writer append as well as
allowed worker append. If the provider cannot enforce this boundary, activation
remains unavailable; a JSON admission attestation is not a substitute.

For source retention, amend append semantics to permit parents consisting of the
exact observed control tip first, followed by bounded deduplicated same-repository
source heads. Derive the tree solely from that control tree plus the validated
ledger write set. Never merge source trees. Each retained source must not contain
the unique control genesis in its ancestry. This exclusion prevents a competing
control tip from becoming an ancestor through a source parent. With protected
non-force updates, a stale append therefore cannot fast-forward over a winner.
The existing single-parent expected-head append remains valid for ordinary data
transitions. The extra-parent path requires explicit native Git Data commit/ref
qualification; GraphQL createCommitOnBranch cannot express those parents. A
control-ref linear-history requirement makes this mode unavailable; do not waive
it or silently switch to unprotected refs. Native adversarial qualification must
demonstrate this ancestry/CAS property before enabling refresh.

This retains original objects without accumulating per-task retention branches
or tags. The control branch is append-only custody, not a development integration
branch. Its first-parent history owns the ledger; source parents preserve objects.

| State/event | Guard and result |
|---|---|
| Requested source | Durable private retry outbox; no queued acknowledgement before authenticated hosted admission CAS |
| Admitted/FIFO | One immutable revision and sequence; only one active candidate per target |
| Source refresh | Retain original objects and reserve exact task/head/base before calling native REBASE |
| Refresh uncertain | Retain slot/reservation; inspect native result and worker custody before any successor mutation |
| Refresh proved | Bind projection and new generation; invalidate prior candidate CI |
| Failed candidate | Retain failure; repair-pending original task; release only with no unresolved mutator |
| Repair completed | Supersede old revision with a qualified replacement at queue tail; preserve same obligation and cumulative accounting |
| Native delivery | Durable ordered correspondence and native outcome; release slot while local acceptance/post-merge checks remain distinct |
| Shared exclusion claim | Persisted in the remote control-branch ledger through the existing expected-head compare-and-swap append after enrollment, policy, native-guard and full-ref validation; owner digest binds role, subject, enrollment, policy and (for authority-bound claims) grant/authorization authority digest, while repair claims bind role, repair identity, enrollment and policy with no authority digest; one owner per ref domain; same owner/refs idempotent; refuses overlap with any claim or reserved/uncertain effect; unavailable/ambiguous/credential loss holds without local fallback (D1, D7) |
| Shared exclusion release | Owner-only and bound to the same owner identity—authority binding for authority-bound owners or repair principal for repair claims—plus exact refs; idempotent after absence; a definite pre-effect refusal releases the claim; refused for a non-owner or unsettled/uncertain effect; elapsed time never releases a claim (D7, D8) |
| Freeze serialization | The shared freeze claim API requires every frozen member full ref plus the landing full ref before exposing local markers or a checkpoint and release only after the generation closes and effects settle; this tree contains no production freeze caller (separate slice), and the API alone is not production wiring (D1) |
| Turn reservation | Every refresh or merge reservation carries the complete sorted unique full `{head_ref, base_ref}` ref pair and requires an open tracked turn bound to the current base and head; principal, first-confirmation reuse, `owner_changed` replacement, hold, rechecks and closure follow [Tracked turn](#tracked-turn-and-524-accounting). Empty, omitted or unknown ref domains hold; overlap with freeze, publication or repair is refused in either order (D1, D9) |
| Turn records | Never pruned and all loaded every tick; the 4,128-record `invalid_population` bound and per-tick/append reads follow [Tracked turn](#tracked-turn-and-524-accounting) (D9) |
| Publication/repair serialization | Target-turn enrolled publication claims the exact feature ref through the enrolled ledger client before push, creation or ready transition on the `final-push`, managed `ready()` and gateway `submit` routes; target-turn repair claims the repair ref before its reservation or effect through admitted transition kinds. The claim is acquired before the first effect and held until release or settlement, not re-read from the ledger before each effect; immediately before each native mutation the publication re-checks the applicable initiative authority fence and, where the record carries a tree proof, re-runs the tree proof. A definite pre-effect refusal releases the claim and an uncertain effect retains it (D1, D2, D8); publication invocation reuse and approval-change stopping, and repair claim owner/keep/release rules with no read-only reconciliation, follow [Cross-clone serialization](#cross-clone-turn-freeze-publication-and-repair-serialization). Ordinary local `final-push` of an unenrolled cycle is exempt from shared exclusion ([definition](#cross-clone-turn-freeze-publication-and-repair-serialization)), keeps local-only custody, needs no new credential and is a known threat-model gap. `command_batch_publish` pushes and creates its draft PR outside shared exclusion after its batch claim is settled; that pre-existing batch flow is outside this slice's claim coverage |
| Single-repair ceiling | One shared-ledger repair reservation per delivery obligation and authorization across retries, revisions, clones and hosts, with the obligation ceiling derived from the reviewed grant repair limit; explicit zero honored and refused; clean refresh/readback spends none; local `ci-repair` consults the bound ceiling, refuses the PR whose outbox packet is unreadable, and refuses every repair when an unreadable packet's PR cannot be determined; its per-fingerprint ledger is not cross-clone authority (D10) |
| Terminal archival | Atomically move delivered/rejected/superseded ticket bytes to immutable handle-keyed archive and free working capacity once; completion rows follow the completion-capacity rule below |

Archival is independent of an offline owner's acknowledgement. Lookup checks both
working and archive state at one pinned control tip, preserving deduplication and
late reconciliation. Never age-evict queued, repair-pending or unknown-outcome work.
Archive transitions derive exact additions/deletions and decrement only working
retention. Protected Git history, original objects, outcomes and deduplication
remain retained. The existing working-ticket bound and 4096-delivery accounting stay
distinct. Provider storage is finite; exhaustion reports backpressure without
deleting evidence or silently reinitializing state.

Completion rows are append-only in the target record under its 64 KiB canonical
record limit (at most 256 rows; the byte limit binds first, about 185 per
target): given that record at completion capacity, when recording push checks or
completion runs, then refuse with `completion_capacity`, hold and report that
ticket with that reason, write no receipt or archive, submit no second merge,
continue every other ticket, rows are never pruned and failure records stay
durable. Given no remaining target-record space, when the next admission runs,
then refuse with `record_size_limit`; no capacity hold applies to that refusal in
this slice.

A loaded view carries at most 32 archive records (`MAX_ARCHIVE_CONTEXT`);
production reads load archive records only for handles a caller requests and for
obligations whose current ticket is not live, so the bound is not reached through
the lifecycle. Apart from completion rows and the 4,128 turn-record abort at
[Tracked turn](#tracked-turn-and-524-accounting), nothing else bounds a target ledger.

## Authenticated admission and public-safe requests

The local producer validates source and custody and records a bounded private
retry outbox before dispatch. Dispatch acceptance is not admission. Only the
trusted hosted worker writes the control ledger through this protocol; the local
submitter never writes arbitrary ledger paths. A trusted default-branch dispatch
binds native event sender, repository, exact handle/source digest and enrolled
requester attestation. The hosted adapter checks the current PR/head and policy,
then atomically records the request and authenticated admission in one replay-
validated CAS transition. Its retained admission attestation binds native run,
actor, exact descriptor and trusted worker source. No intermediate unauthenticated
request can be adopted by a later worker guessing lost dispatch inputs. Native
identity is verified through the platform event/run and configured trusted workflow,
not Git author text, a JSON actor field, author association, a label or a content
hash. A replaced/lost dispatch cannot lose an admitted ticket. The client reports
unadmitted/pending honestly and retains retry state until durable admission.

Workflow completion callbacks and scheduled rescans advance admitted work and
recover uncertain outcomes. An unadmitted outbox remains pending until the client
can retry; its status never claims unattended queued delivery. Ledger writers are
trusted mutators under enrolled policy; a compromised admitted writer is not
made harmless by a JSON admission digest. Descriptors and receipts contain no transcripts,
private paths, credentials, consumer identifiers or raw logs in public storage.
Only enrolled requesters may attest the private validation facts. Changing source,
policy or requester binding requires fresh admission, not a stale payload replay.
The complete UTF-8 dispatch envelope is at most 48 KiB, additionally below native
input limits. Oversized source refuses before dispatch without truncation; no
unreviewed object-store or comment transport is introduced. Normal offline core
record bounds remain unchanged unless explicitly versioned by this runtime.

## Native worker and mutation guards

Trusted short-lived hosted jobs use reviewed default-branch workflow/adapter code
and the exact compatible shared source pin. Consumers pin the same implementation;
they supply data and producer bindings, not a fork of the state machine. Use only
managed hosted runners, explicit minimal permissions and fully pinned external
actions/reusable workflows. No PR/control-branch code, arbitrary module, artifact
script, cache executable, shell fragment or untrusted URL is executed with merge
credentials. Treat bounded artifact JSON as data and verify its native producer,
run, attempt, event and candidate identity before using it.

Use workflow_dispatch, configured workflow_run wakeups and bounded scheduled
recovery. GitHub concurrency may serialize invocations but never owns the durable
queue/slot; cancel-in-progress is false and lost pending wakeups are recoverable.
Every native side effect has a durable reservation bound to run/attempt/invocation
before the call. Clock expiry is not proof of quiescence. Reconcile actual request,
run termination and native object/ref state before retry or operator takeover.

| Native boundary | Required behavior |
|---|---|
| Refresh | updatePullRequestBranch with explicit REBASE and exact observed PR-head guard; no implicit merge update |
| Refresh base race | API has no expected-base guard; reobserve native base/ancestry and projection, then qualify actual candidate afresh |
| Refresh scope | Explicitly enrolled same-repository task refs only; exclude actual default, literal main/master and control refs |
| Required checks | Discover complete effective policy; bind App/provider, configured workflow/job, event, tested object, head/base and current attempt |
| Conditional CI | Respect native selected/none applicability; a skipped required obligation is never inferred green |
| Native security | Require actual current configured analysis categories/receipts; green scanner workflow alone is insufficient |
| Merge | Ordinary merge commit (`merge_method: "merge"`) with ordered `[base, head]` parents; the provider refuses a concurrent base movement at submission and exact-head/base guards cannot be bypassed; preflight reads repository merge settings and HTTP 405, a disabled merge method or post-submission queue refusal is a definite no-effect refusal; preflight refuses `native_merge_queue_unsupported` only when active rulesets or the branch rules endpoint expose a `merge_queue` rule (classic branch protection and repository settings expose no merge-queue field, so a requirement hidden there is caught only by definite post-submission queue refusal) and `native_push_checks_unenrolled` when the enrolled plan has no push producer; required ordinary-merge checks are derived from observed native protection and matched to enrolled `pull_request` producers with no hard-coded check name or app ID (`native_required_producer_not_enrolled` or `native_ordinary_merge_required_check_unsupported` otherwise); new enrollments and deliveries are merge-only (D3, D5, D6) |
| Completion proof | Accept `tree(merge_commit) == tree(tested_pr)` with provider base-race refusal and configured main push checks; the controller durably records tested OID/tree/parents before merge, proves the landed merge commit without relying on the post-merge test-merge ref, and after delivery recording observes configured main push checks, records the push-check result, writes the completion receipt only on observed success and archives the terminal ticket last. Order, observation window and terminal failed-check behavior are in [completion accounting](#tracked-turn-and-524-accounting); managed-route behavior is in [native worker and mutation guards](#native-worker-and-mutation-guards); push-check classification follows [protected-ci behavior](protected-ci.md#behavior); coordinator completion records require 64-hex `observation_digest` and `outcome_digest` and proof `coordinated_outcome`; completion rows follow [completion capacity](#durable-state-retention-and-revision-lifecycle); archives follow [archive bound](#durable-state-retention-and-revision-lifecycle) (D3, D4) |
| Managed local delivery route | After a verified merge is recorded by the coordinator, the managed local Initiative route reports `admitted` with `native_push_checks_pending` until configured main push checks are observed; its tick keeps running so only the coordinator's `complete_delivery` observes and records the completion row, and the service report carries the waiting reason that tick itself reports because the evidence reader alone cannot see a tick that has not run. Observed success leads to completion. A failed required push check gives `blocked` with `native_push_checks_failed` on every resume; the ledger records the failure once and archives the ticket. If the grant is lost between merge and completion, the report is `blocked` with `initiative_grant_revoked` or `initiative_grant_inactive`; the protected tick does not run, so no completion row is written, the delivery stays `DELIVERED`, the cycle record stays `awaiting_merge` and the journal stays `admitted`. A `DELIVERED` ticket cannot issue a second merge. On managed `ready()` and gateway `submit`, the ready transition is issued before ledger admission; if admission is refused for `working_capacity` (256 queued or 4,095 live tickets), the pull request is left ready and the refusal is reported (pre-existing). Declared limit: the managed journal has no terminal failed state in this slice, so the execution stays `admitted` and is reported `blocked` |
| Review exception | Exact enrolled repository/identity mode; retain independent nonbypassable CI/security/freshness rules |
| Unknown refresh/merge | Read-only native reconciliation first; no blind retry, timeout takeover or guessed receipt |

Only guarded refresh of explicitly enrolled task branches is authorized by the
operator's standing boundary. Native rebase is still a history rewrite: preserve
original objects first and refuse changed heads. If a Git-level repair later needs
force-with-lease, it must use the exact enrolled ref and observed old OID; no new
expectation is substituted automatically. The default/control refs are never
force updated or deleted. Conflicts and unsupported preservation return to the
original task rather than being hidden by automatic conflict resolution.

## Cross-clone turn, freeze, publication and repair serialization

The remote control-branch exclusion ledger, persisted over the existing
expected-head compare-and-swap append path, is the sole cross-clone and
cross-host authority. A claim and its release are validated under current
enrollment, policy, native-guard, expected-head and before-image guards before
the single append transition. Owner digests bind role, immutable subject, enrollment and policy; authority-bound claims also bind the grant or authorization authority digest that created the claim, while repair claims are principal-bound over role, repair identity, enrollment digest and policy digest with no per-invocation receipt or authority digest (D7). Same owner and exact sorted unique repository refs is idempotent; a different ref set for that owner conflicts; a different owner with any overlapping ref conflicts. A release requires the same owner identity—the same authority binding for an authority-bound owner or the same repair principal for a repair claim—with exact owner/ref identity, and releasing an absent claim is an idempotent no-op. A definite pre-effect refusal releases only that owner's
claim; an uncertain or unsettled effect retains it (D8). This
binding does not cryptographically distinguish competing clones of one
operator that share the same credentials, custody and authority digest; those
clones still arbitrate only through the single expected-head compare-and-swap
winner. Unavailable, unexpected, ambiguous or credential-lost outcomes fail
closed: they neither fabricate nor release a claim and never fall back to a
local marker. No elapsed time releases a claim. Local markers remain
intra-clone only. No new queue, server-side registry or global lock is added.

Every refresh or merge reservation carries the complete sorted unique full ref
pair `{head_ref, base_ref}`. The tracked turn's owner is a stable coordinator
principal binding role, ticket handle, enrollment digest and policy digest,
excluding the per-invocation receipt. A turn is confirmed when the first refresh
or merge reservation is requested; an open, unexpired turn matching generation,
ref pair, head and base is reused on later ticks with no ledger append, while
base movement or expiry closes the prior turn and requires a fresh turn, and a
turn under another principal is closed as `owner_changed` and replaced. The
confirmation binds the turn to the current base and head, adds freshness and a
bounded 90-minute hold permitting at most one renewal, not operator consent,
and grants no write. Reservations compare the turn principal, and each native
mutation rechecks at the current ledger tip that the turn is open and unexpired
with matching generation, refs, expected head and base (D9). An empty, omitted
or unknown reservation ref set is unknown
visibility and holds; it is never treated as disjoint. A claim and a reservation
overlap in either order is refused, including while either side is uncertain;
only provably disjoint full ref sets may proceed in both orders. A separately
implemented production freeze caller claims every frozen member full ref and the
landing full ref before exposing local markers or a checkpoint, and releases only
after that generation closes and all effects settle; this tree contains only the
shared claim API and no production freeze caller (separate slice). The API-only
batch freeze rollback swallows a failed release; that path has no production
caller in this slice. For
`target-turn`, enrolled local publication through `final-push`, managed `ready()`
and gateway `submit` claims the exact feature ref through the enrolled
`LocalClient`/`GitHub` ledger client before push, creation or ready transition;
repair claims the exact repair ref through an admitted transition kind before its
reservation or effect. The publication claim is acquired before the first effect
and held until release or settlement; it is not re-read from the ledger before
each effect. Immediately before each native mutation the publication re-checks
the initiative authority fence applicable to managed or draft-batch publication
(retained activation, delivered writer release, current grant operation and
worker lineage; ordinary non-managed publication has no managed fence) and,
where the record carries a tree proof, re-runs the tree proof. Task reservations
and turn state are rechecked at the native fence. A definite pre-effect refusal
releases the matching claim and an uncertain effect retains it
(D1, D2, D8, D9). Publication claims use a receipt derived from the frozen
approval, so the next invocation of the same publication is the same owner and
reclaims a kept claim; if the approval changes between an interrupted invocation
and the retry, the retry stops before any ledger call, refused at the retained
`prepared` step, and the kept claim under the old approval is released only by an
invocation holding the old record. `command_batch_publish` pushes and creates its
draft PR outside shared exclusion after its batch claim is settled; that
pre-existing batch flow is outside this slice's claim coverage. Repair-ref claims
belong to a stable principal over role, the repair's identity, enrollment digest
and policy digest, with no per-run receipt; a later dispatch of the same repair
has the same owner and reuses a kept row without an append, and the claimed ref
is bound in the claim row. A failed dispatch releases the claim when the repair
is already persisted, on an authoritative provider answer
(`native_source_changed`, `dispatch_source_changed`) or validated binding (`native_pr_repository_unbound`,
`native_pr_target_unbound`, `native_merge_unbound`, `native_pr_base_moved`), and
on any `Conflict` or `Invalid` whose reason is not one of the named undecodable
codes (`native_json_invalid`, `native_response_limit`, `native_duplicate_key`,
`native_nonfinite_number`, `native_object_invalid`, `native_population_invalid`,
`native_text_invalid`, `native_integer_invalid`, `native_oid_invalid`,
`native_digest_invalid`, `native_encoding_invalid`, `native_blob_invalid`,
`native_time_invalid`, `invalid_branch`); it keeps the claim on a lost answer
(`Ambiguous`), a failed read (any other `Unavailable`, including
`native_read_unavailable`), or an undecodable answer. Two known consequences:
`native_pr_target_unbound` is also raised for an undecodable fact, so an
undecodable answer of that shape releases; `native_repository_changed` is final
for the enrollment but is kept as a failed read. The surfaced refusal is the
same in every case, and any failed release is raised and chained to the
admission error. Declared limit: repair claims have no read-only reconciliation;
a kept repair claim ends only by a later dispatch of the same repair. Both claim
owners embed the enrollment digest, which covers the policy digest and the
native guard digest; the policy digest covers the check plan, workflow blob,
shared source pin and requester ids. Declared limit: if the enrollment, the
coordinator workflow, a pin, the check plan or protection settings change
between a kept claim and the next dispatch or retry, the later invocation is a
different owner and does not release the kept claim. Every reservation on that
pull request's ref pair is refused, and while a ticket for it is active the
refusal ends the tick before queue work. No reconciled-custody mechanism exists
in this slice. On managed `ready()`,
the current grant is rechecked before `before_issue` marks the effect issued; on
managed `ready()` and gateway `submit`, the ready transition is issued before
ledger admission, so a subsequent `working_capacity` refusal (256 queued or
4,095 live tickets) leaves the pull request ready and reports the refusal.

The hosted bridge prints a `blocked` report with detail
`hosted_authority_or_state_unavailable` for every refusal class, including a
stranded claim.

Ordinary local `final-push` of an unenrolled cycle is exempt from shared
exclusion by the operator's decision. A cycle is unenrolled when it has no
initiative birth link; a cycle without a birth link in an enrolled repository
publishes with local-only custody and no shared claim. It writes no shared
ledger claim, needs no new credential and is explicitly not protected by shared
exclusion; this is a known gap in the threat model, not a supported
shared-exclusion route. The shared exclusion ledger protects only enrolled
coordinator tasks (refresh and merge reservations and repair-ref claims),
enrolled publication through the enrolled ledger client, and the shared freeze
claim API. A claim-only publication credential for unenrolled local publication
is a later qualification under the GitHub pilot G2, outside A3, and is not
required by this contract.

| Given | When | Then |
|---|---|---|
| Enrollment, policy, native guard, expected head and before-images are validated | A claim or release is submitted | One expected-head CAS append records the transition; a stale tip, policy drift, credential loss or ambiguous response refuses or holds without a second path |
| Same owner repeats a claim with identical repository and sorted full refs | Retry after an uncertain response | Read back the pinned ledger; return the same claim only when exact, otherwise hold; never create a duplicate owner entry |
| A non-owner releases a claim, or the same owner changes its refs | Release or claim request | Owner-only release refuses a non-owner without mutation; changed refs for an existing owner conflict; absent owner release is idempotent |
| Two clones attempt duplicate freeze/turn claims, or freeze against refresh, publication or repair | Any of the four duplicate freeze/turn orderings, or either order of an overlapping pair | Exactly one expected-head CAS winner or provably disjoint full refs; the loser is refused and exposes no local marker, checkpoint or native effect; no duplicate claim is accepted |
| A turn refresh or merge reservation is constructed | Reservation requested | It carries sorted full `{head_ref, base_ref}` and an open turn per [Tracked turn and #524 accounting](#tracked-turn-and-524-accounting); missing, empty or unknown visibility holds; overlap with any claim or reservation is refused in both orders; each native mutation rechecks the open unexpired turn at the current ledger tip and reservations compare the turn principal |
| A production freeze caller starts a generation | Before exposing local markers or checkpoint | A separate production freeze caller (not present in this tree) uses the shared claim API for all frozen member refs plus landing ref; partial failure rolls back or reconciles without exposure; release only after closed/settled generation |
| Target-turn enrolled publication or repair starts a native or source effect | Push, create, ready transition, repair reservation or repair effect | For an enrolled repository, claim the exact feature ref before push/create/ready on `final-push`, managed `ready()` and gateway `submit`, or the repair ref before reservation/effect, through the shared ledger using admitted transition kinds and the enrolled ledger client; the publication claim is held from before the first effect until release or settlement and is not re-read from the ledger before each effect; before each effect the publication re-checks its applicable initiative authority fence (managed or draft-batch: retained activation, delivered writer release, current grant operation and worker lineage; ordinary non-managed has no managed fence) and re-runs any required tree proof; unavailable, conflicting or credential-lost state holds before the effect; a definite pre-effect refusal releases the claim; an uncertain effect retains it; `command_batch_publish` pushes and creates its draft PR outside shared exclusion after its batch claim settles, as pre-existing batch flow outside this slice's coverage |
| An ordinary local `final-push` publishes for an unenrolled cycle ([definition](#cross-clone-turn-freeze-publication-and-repair-serialization)) | It uses local publication custody | It keeps local-only custody, writes no shared ledger claim and needs no new credential; it is explicitly not protected by shared exclusion as a known threat-model gap; any claim-only publication credential remains a later GitHub pilot G2 qualification outside A3 |
| A confirmed failure repeats across retries, revisions, clones or restart | Repair reservation requested | At most the shared single repair ceiling derived from the reviewed grant repair limit and keyed to delivery obligation and authorization; same authorization is idempotent; competing owner or second repair refused; explicit reviewed zero refuses all; clean refresh, evidence readback and observed in-progress runs spend none; local per-fingerprint `ci-repair` accounting consults the bound ceiling and is not authority |
| A tracked turn is prepared for refresh or merge | First or later reservation requested, hold runs, base moves, renewal is requested or an effect is unsettled | Follow [Tracked turn and #524 accounting](#tracked-turn-and-524-accounting): stable coordinator principal owner, first-confirmation reuse without ledger append, base-movement/expiry fresh turn, `owner_changed` replacement, one-renewal 90-minute hold, reservation/native rechecks, `turn_ci` only on first CI observation with normal refresh/merge flow showing `refreshing` then `landed` or `hold released`, expired/refused closure and never-extended expiry, and all-loaded turn records with one API blob per historical turn on a cold adapter aborting `invalid_population` at 4,128 per target |

### Tracked turn and #524 accounting

The tracked turn owner is a stable coordinator principal binding role, ticket
handle, enrollment digest and policy digest, excluding the per-invocation
receipt. A turn is confirmed when the first refresh or merge reservation is
requested; an open, unexpired turn matching generation, ref pair, head and base
is reused on later ticks with no ledger append, while base movement changes the
ticket generation and expires/closes the prior turn, requiring a fresh turn, and
a turn under another principal is closed as `owner_changed` and replaced.
Confirmation binds the current base and head, adds freshness and a bounded
90-minute hold with at most one renewal, not operator consent, and grants no
write. Reservation compares the turn principal and requires an open turn in
`refreshing` or `CI running` state with matching handle, generation, sorted full
ref pair, head and current base; each native mutation rechecks at the current
ledger tip that the turn is open and unexpired with matching reservation
generation, refs, expected head and base. Missing, closed, expired, mismatched
or base-moved turns refuse before the reservation or native call. A refused
reservation closes its turn; the turn closes after every terminal outcome; no
elapsed time grants a write or releases an unresolved reservation. An expired
or invalidated turn is closed and never extended or reset. Confirmation enters
`refreshing`; `turn_ci` appends only on a turn's first CI observation to enter
`CI running` with the exact head and run ID, and a later run ID for the same
turn is not announced. The normal refresh and merge flow does not reach that
observation: the refresh path closes the turn before CI runs on the new head,
and the merge turn is confirmed only after qualification succeeds. The tracker
therefore shows `refreshing` while a turn is held, then `landed` with the
verified merge commit or `hold released` once all effects are settled. Turn
records are never pruned and all are loaded on every tick; at 4,128 records per
target the tick aborts with `invalid_population`. Each cold adapter reads one
API blob per historical turn; each tick lists the closed turn directory and
reads one record per historical ticket, and each append re-reads one
before-image per turn. Every turn transition is replayed deterministically by the
ledger replay path and loadable after restart without extending expiry.
Required ordinary-merge checks are derived from current native protection and
matched to enrolled `pull_request` producers with no hard-coded check name or
app ID; the current required check and its producer come from that observed
policy, while retired legacy partition contexts and the retired main push test
workflow stay retired. Completion accounting accepts `tree(merge_commit) ==
tree(tested_pr)` with ordered `[base, head]` parents, provider base-race refusal
and observed configured main push checks from enrolled plan producers whose
event is `push` (default-setup code-scanning results are not observed), without
a redundant post-merge full-suite rerun for that same tested tree; it does not
rely on the provider test-merge ref remaining available after merge. After
delivery recording, completion observes those configured main push checks,
records the push-check result, writes the immutable completion receipt only on
observed success, and archives the terminal ticket last.

Each tick observes at most 16 delivered-but-unrecorded tickets, most recently
delivered first by recorded sequence, before any queue work and without spending
a scan iteration; an older pending delivery is not re-observed that tick, is
still reported pending at idle, and re-enters the window as newer deliveries
complete; in a tick whose budget is already spent, a ticket merged during that
scan is reported pending without being observed and is first in the next tick's
window, and a delivery outside the window is reported pending for that tick even
if its last observation was a hold. Pending or held tickets are skipped for
progression and reported at idle or in the scan that merged them while every
other ticket continues; hosted scan reports `delivered` with detail
`native_push_checks_pending`, while gateway reports status `pending` with detail
`native_push_checks_pending` (its status word is the gateway output contract).
A held delivery with no completion row uses one observation slot on every tick
and never leaves the window; sixteen such held deliveries keep every older
delivery out of observation while they remain held.

Push-check hold, pending, definite-failure and held classifications before and
inside the producer loop, including zero-push-producer refusal with no digest
over zero checks, are specified in [protected-ci behavior](protected-ci.md#behavior).
A failed required push check is terminal for that ticket: its reason is hashed
into `failure_digest`, durable failure evidence is recorded once, the report
carries the constant `native_push_checks_failed` once (not every idle tick), and
it writes no successful completion receipt, retries no automatic success, issues
no second merge, is never selected again for progression, never blocks other
tickets, and reconciles through the existing archive route retaining the failure
record.
Coordinator-route completion records require 64-hex `observation_digest` and
`outcome_digest` and proof `coordinated_outcome`, otherwise they are refused on
read. Completion capacity and next-admission refusal are specified under
[Durable state](#durable-state-retention-and-revision-lifecycle).

## Target-turn reconciliation contracts

These rows are normative Given/When/Then requirements for `target-turn`. None
of these rows authorizes enrollment, activation or a new credential boundary.

| # | Given | When | Then |
|---|---|---|---|
| D1 | An enrolled repository has a remote control-branch exclusion ledger, its expected head and a qualified credential and ledger port for the owner. | A task refresh or merge reserves a native effect, a repair claims its repair ref, an enrolled local `final-push` publishes a draft or ready PR, a managed `ready()` or gateway `submit` runs, or a separately implemented freeze caller claims a batch. | Each enrolled effect writes one shared-ledger transition through the existing expected-head CAS before the effect: task reservations carry sorted unique full `{head_ref, base_ref}` and are validated before every native call and the final fence; repair claims the exact repair ref before its reservation or effect under the stable repair principal with the ref bound in the claim row, reusing a kept row on the same repair without append; a failed dispatch releases when the repair is already persisted or on an authoritative provider answer or validated binding, and on any `Conflict` or `Invalid` whose reason is not one of the named undecodable codes, keeps on a lost answer, failed read or undecodable answer, raises any failed release chained to the admission error, and has no read-only reconciliation so a kept claim ends only by a later dispatch of the same repair ([claim rules](#cross-clone-turn-freeze-publication-and-repair-serialization)); enrolled local publication through `final-push`, managed `ready()` and gateway `submit` claims the exact feature ref through the enrolled `LocalClient`/`GitHub` ledger client before push, PR creation or ready transition; the publication claim is acquired before the first effect and held until release or settlement, not re-read from the ledger before each effect; immediately before each native effect publication re-checks its applicable initiative authority fence (managed or draft-batch: retained activation, delivered writer release, current grant operation and worker lineage; ordinary non-managed has no managed fence) and re-runs any required tree proof; on managed `ready()`, the current grant is rechecked before the effect is marked issued; freeze uses only the shared claim API and this tree has no production freeze caller (separate slice). Ledger unavailable, ambiguous, incomplete visibility, ownership conflict or credential loss fails closed with no claim fabrication, no local-marker fallback and no native effect; an uncertain effect retains its claim. Ordinary local `final-push` of an unenrolled cycle is exempt ([definition](#cross-clone-turn-freeze-publication-and-repair-serialization)): it keeps local-only custody, writes no shared claim, needs no new credential and is a known threat-model gap; a claim-only publication credential is a later GitHub pilot G2 qualification outside A3. `command_batch_publish` pushes and creates its draft PR outside shared exclusion after its batch claim is settled; that pre-existing batch flow is outside this slice's claim coverage. |
| D2 | Local managed Initiative execution requires `initiative_local` and supplies `initiative_guard`; hosted execution uses `GitHub.initiative_transition` when the guard is present. | A control-append transition or native guard call is submitted for a target-turn action. | `initiative_transition` admits exactly 28 action kinds: `admit`, `claim`, `bind_projection`, `bind_candidate`, `invalidate`, `failure`, `park_queued`, `reserve_native`, `uncertain`, `no_effect`, `native_rejected`, `no_effect_reprepare`, `projection`, `delivery`, `freshness`, `maintenance_failed`, `maintenance_rejected`, `archive`, `claim_exclusion`, `release_exclusion`, `push_checks`, `completion`, `repair_owner`, `supersede`, `turn_confirm`, `turn_ci`, `turn_renew` and `turn_close`, and refuses every other kind before append. The local fence admits exactly operations `admit`, `advance`, `refresh` and `merge`, each with exact ticket, obligation and reservation binding: `admit` and `advance` bind the expected ticket and obligation with no reservation; `refresh` and `merge` bind the matching non-null reservation, reservation kind, exact subject and approved grant operation right, with configured policy `refresh_right` and local `OperatorAuthority.refresh_right` also required for refresh; `claim_exclusion` and `release_exclusion` bind the enrolled repository, sorted unique full refs, matching owner/ref identity and the exact admitted ticket/obligation or publication owner; `push_checks` and `completion` bind the delivered ticket handle, delivery digest and observed push-check digest, with completion allowed only after the recorded push-check digest; `repair_owner` binds the current repair-pending predecessor, obligation, authorization digest and grant-derived ceiling; `supersede` binds the same predecessor and obligation, exact inherited fields and admission; `turn_confirm`, `turn_ci`, `turn_renew` and `turn_close` bind the ticket handle and exact tracked turn before-image, with close also binding its settled outcome reason. Refresh-only rules and the `delivery` refusal remain, and missing, stale or mismatched bindings are refused. |
| D3 | A qualified merge is verified and delivery is recorded; configured main push checks are defined in the enrolled check plan. | Completion accounting runs, a required main push check is pending or failed, the enrolled plan has no push producer, a ticket is held, or a later tick observes a delivered ticket with unresolved completion. | The real `GitHub` adapter implements `observe_push_checks` on the exact merge commit and `record_completion` for the immutable local outcome/completion receipt. Completion follows the order, observation window and terminal failed-check rules in [Tracked turn and #524 accounting](#tracked-turn-and-524-accounting), managed-route rules in [Native worker and mutation guards](#native-worker-and-mutation-guards); push-check classification and zero-push-producer refusal follow [protected-ci behavior](protected-ci.md#behavior); coordinator-route completion records require 64-hex `observation_digest` and `outcome_digest` and proof `coordinated_outcome`, otherwise refused on read; completion rows follow [completion capacity](#durable-state-retention-and-revision-lifecycle). A failed required push check is terminal for that ticket: its reason is hashed into `failure_digest` bound to the delivery and merge commit, durable failure evidence is recorded once, the report carries the constant `native_push_checks_failed` once, it writes no successful completion receipt, never retries as success or issues a second merge, is never selected again for progression, and never blocks other tickets; reconcile through the existing archive route retaining the failure record. |
| D4 | Before merge, the controller durably records the candidate's tested OID, tested tree, ordered tested parents, base, head, plan and policy in the ledger; after merge the provider may delete the test-merge ref. | Local outcome acceptance, coordinator reconciliation or completion proof runs after the merge. | Verify the landed merge commit from fetched projection/source objects: ordered parents equal `(candidate.base, candidate.head)`, `tree(merge_commit)` equals the recorded candidate tree, and source mapping, ancestry and introduction hold. Production does not fetch or require `candidate.tested_oid` after merge; if the tested object is already locally present, optionally cross-check its exact OID, tree and parents and refuse any contradiction. Historical single-parent rebase decoding remains readable for prior records only. |
| D5 | A qualified merge candidate is evaluated or a native merge request is submitted. | Preflight reads repository merge settings and observed protection policy, the provider returns HTTP 405, the merge method is disabled, a merge-queue requirement is exposed, or reconciliation runs after a definite refusal. | Preflight reads the repository merge settings and fails closed before submission when merge-commit merging is disabled, absent or inconsistent with enrollment. Required ordinary-merge checks are the current observed native protection checks, each matched to an enrolled `pull_request` producer in the plan; no check name or app ID is hard-coded (`native_required_producer_not_enrolled` when the plan has no pull-request producer, `native_ordinary_merge_required_check_unsupported` when a required check lacks one). Preflight refuses `native_merge_queue_unsupported` only when active rulesets or the branch rules endpoint expose a `merge_queue` rule; classic branch protection and repository settings responses expose no merge-queue field, so a requirement hidden there is caught only by a definite post-submission queue refusal. Native merge rejection maps HTTP 401, 403, 404, 405, 409 and 422, a disabled merge method, and a post-submission queue refusal (`native_merge_queued`) to definite no-effect `NativeRejection` with retained receipt and no retry; the controller report preserves the rejection reason. Reconciliation has a `NoEffect` path for a reservation with a recorded definite no-effect refusal or other authoritative proof that the mutation was not applied; mere silence, timeout or an open unmerged PR without such proof stays `Ambiguous`. |
| D6 | A new coordinator enrollment or new delivery is created; historical rebase-decoded records may be read. | Enrollment validation, delivery planning or new merge proof runs. | New enrollments and deliveries are merge-only: the workflow-policy coordinator consent schema still parses an omitted or `rebase` strategy, and every consumer fails closed: `LocalClient` refuses a missing or non-merge strategy with `local_coordinator_not_enrolled`, and publication resolution refuses non-merge with `integration_publication_strategy_not_merge`; delivery planning emits merge, never rebase; a new delivery refuses `rebase` merge method and single-parent rebase shape. An enabled enrollment resolved from a selected policy snapshot that lacks `policy_digest` or `enrollment_digest` is malformed and refuses with `integration_publication_enrollment_digest_missing`, never treated as unenrolled; historical single-parent rebase decoding remains available only for already recorded deliveries and never accepts a new delivery. |
| D7 | An exclusion claim is created or released by a freeze, turn, publication or repair owner. | Claim creation is authorized, or a later release is attempted. | The owner digest binds role and immutable subject plus enrollment and policy; authority-bound claims (freeze, publication and a turn-role claim through the shared claim API, which no production code creates) also bind the grant or authorization authority digest; the tracked turn principal binds no authority digest, while repair claims are principal-bound over role, repair identity, enrollment digest and policy digest with no per-invocation receipt or authority digest. A release requires the same owner identity—same authority binding for an authority-bound owner or same repair principal for a repair claim—plus owner/ref identity. A different enrollment, policy, grant or authority digest changes the owner and cannot release a kept claim. No reconciled-custody mechanism exists in this slice. Authority binding is not proof of distinct human operators: competing clones of one operator sharing credentials and authority digest remain indistinguishable to the ledger and contend only through the expected-head CAS. |
| D8 | A producer has acquired a shared exclusion claim and then encounters refusal, failure or uncertainty. | The effect is definitely refused before any native or source mutation, its outcome is uncertain or unsettled, a release retry meets a moved control tip, or a retained publication step's effect is observed complete. | A definite pre-effect refusal releases only the matching owner's claim idempotently so a corrected request is not stranded; missing owner, mismatched refs or non-owner refusals perform no mutation. An uncertain, ambiguous, lost-acknowledgement or unsettled effect retains the claim; claim and release retry a bounded number of times after another writer moves the control tip; for publication and repair claims, a failed release is surfaced as an error and never swallowed, while the API-only batch freeze rollback swallows a failed release and has no production caller in this slice. A retained claim for a publication whose push, creation or ready effect is observed complete is released through the production settle route so a finished publication does not keep its feature ref held; a publication's next invocation reclaims a kept claim under the same frozen-approval receipt, while an approval change stops the retry before any ledger call at the retained `prepared` step and leaves the old approval's kept claim to an invocation holding the old record. Repair-ref claims release when the repair is already persisted, on an authoritative provider answer or validated binding, and on any `Conflict` or `Invalid` whose reason is not a named undecodable code (so `native_pr_target_unbound` raised for an undecodable fact releases), keep the claim on a lost answer, failed read or named undecodable reason (including `native_repository_changed` kept as a failed read despite being final for enrollment), raise a failed release chained to the admission error, and have no read-only reconciliation: a kept repair claim ends only by a later dispatch of the same repair ([claim rules](#cross-clone-turn-freeze-publication-and-repair-serialization)). No elapsed time, expiry, competing clone or local marker releases a claim automatically. |
| D9 | A refresh or merge reservation is requested with a tracked turn and the current observed head and base. | The first or a later reservation, renewal, base refresh, closure, replay or restart runs. | Follow [Tracked turn and #524 accounting](#tracked-turn-and-524-accounting): stable coordinator principal owner (role/ticket/enrollment/policy; no invocation receipt), first-confirmation reuse with no ledger append for an open/unexpired/matching turn, base-movement/expiry fresh turn, `owner_changed` replacement, one-renewal 90-minute hold, reservation and native rechecks, refused/expired turn closure, `turn_ci` only on a turn's first CI observation (normal refresh/merge flow shows `refreshing` then `landed` or `hold released`), settled closure, turn records never pruned and all loaded every tick with one API blob per historical turn on a cold adapter (aborting `invalid_population` at 4,128 per target with per-tick reads and append before-images), and deterministic replay without expiry extension. |
| D10 | A reviewed grant carries `repair_limit` 0 or 1 and an obligation is created or repaired. | An obligation ceiling is derived, a repair reservation is requested, or local `ci-repair` reserves an attempt for an enrolled obligation. | The obligation `repair_ceiling` is derived from the exact grant `repair_limit`, not a default 1 when the grant says 0; historical records without a derived ceiling retain their decoded compatibility value. `reserve_repair` uses that ceiling and cannot override it upward; explicit zero refuses every repair reservation and supersession. Local `ci-repair` consults the bound obligation/grant ceiling when the PR belongs to an enrolled obligation and refuses when zero or already spent; its local per-fingerprint ledger remains local accounting and never authorizes or accounts for a protected coordinator repair. `ci-repair` fails for the PR whose outbox packet is unreadable; when an unreadable packet's PR cannot be determined, it refuses every repair (`integration_enrolled_obligation_unavailable`). |
| D11 | Target-turn source tests exercise ledger entry points, guards, merge, completion, repair ceiling, tracked turn and publication/repair paths. | Tests are written or existing weak tests are revised. | Tests construct the production `GitHub` adapter and production construction sites (client configuration, native client context, controller/hosted and local Initiative paths and local publication path) with controlled transports and Git fixtures; fake adapters may remain only for seams with no production implementation and may not substitute for guard, credential, ledger or construction-site coverage. Refusal tests assert the exact guard or conflict/unavailable reason and assert zero effects, not merely that some exception was raised; fake-only seams and bare raise assertions are replaced. |
| D12 | The repository's `ty` check runs with identical command and search paths at the base and at the candidate HEAD over changed source and test files. | New or changed target-turn files are checked. | There are zero new `ty` diagnostics for changed files relative to the base under normalized multiset comparison; no suppression, weaker configuration or omitted path hides diagnostics. |

The rows above define the required production behavior.

Managed local delivery after a verified merge follows D3: after delivery is
recorded the managed local route reports `admitted` with
`native_push_checks_pending` until configured main push checks are observed; its
tick keeps running so only the coordinator's `complete_delivery` observes and
records the completion row, and the service report carries the waiting reason
that tick itself reports because the evidence reader alone cannot see a tick
that has not run. Observed success leads to completion. A failed required push
check gives `blocked` with `native_push_checks_failed` on every resume; the
ledger records the failure once and archives the ticket. If the grant is lost
between merge and completion, the report is `blocked` with
`initiative_grant_revoked` or `initiative_grant_inactive`; the protected tick
does not run, so no completion row is written, the delivery stays `DELIVERED`,
the cycle record stays `awaiting_merge` and the journal stays `admitted`. A
`DELIVERED` ticket cannot issue a second merge. Gateway `reconcile` returns
status `pending` with detail `native_push_checks_pending` and unchanged records
in that window, and its status word is the gateway output contract. On managed
`ready()` and gateway `submit`, the ready transition is issued before ledger
admission; if admission is refused for `working_capacity` (256 queued or 4,095
live tickets), the pull request is left ready and the refusal is reported
(pre-existing). Declared limit: the managed journal has no terminal failed state
in this slice, so the execution stays `admitted` and is reported `blocked`.

## Policy, installation and enrollment

Extend the existing exact-repository delivery table with explicit schema 2;
schema 1 retains unchanged behavior. Add a closed coordinator configuration
binding enabled/default-off state, merge strategy with ordinary `[base, head]`
parents, target/control refs, reviewed
remote policy/root/source pin and guarded-refresh permission. Preserve draft PR,
ready PR, ordinary merge and exact-repository review-exception modes. No global
automatic enablement, environment override or implicit migration. New cycles may
inherit personal enrollment; existing PRs require explicit source-bound adoption.

The new delivery schema retains schema-1 fields and adds only `coordinator`.
That closed nested table has the following fields; absence means disabled:

| Field | Binding |
|---|---|
| schema_version | integer 1 for this nested table |
| enabled | boolean, default false |
| protocol_version | integer 2; incompatible helpers refuse |
| strategy | Workflow-policy coordinator consent schema parses omitted or `rebase`; every consumer fails closed: `LocalClient` refuses missing/non-merge (`local_coordinator_not_enrolled`) and publication resolution refuses non-merge (`integration_publication_strategy_not_merge`); only ordinary merge commit with ordered `[base, head]` parents is accepted (D6) |
| remote_repository | exact native owner/name, matched to the selected remote |
| target_ref | one exact refs/heads target listed in delivery.targets and equal to the native default |
| control_ref | distinct exact refs/heads control branch |
| policy_path | exact committed regular JSON data path, with the existing safe-path rules |
| policy_digest | SHA-256 of the reviewed remote enrollment/check policy |
| guarded_refresh | boolean, default false; enrolled task refs and exact old-head guard remain mandatory |

Given an enabled enrollment whose selected policy snapshot lacks `policy_digest`
or `enrollment_digest`, when publication enrollment is resolved, then refuse with
`integration_publication_enrollment_digest_missing`; never treat that cycle as
unenrolled. Given a strategy other than `merge`, then refuse with
`integration_publication_strategy_not_merge`.

The remote policy is closed/versioned data containing repository/default/control
and orphan-root bindings, compatible shared source pin, allowed native requester
and mutator identities, permitted events/workflow identity, check/security producer
configuration and finite operational bounds. Root/identity/credential enrollment
values are target-owned rollout artifacts, not portable source defaults. The new
runtime uses core record version 2; existing v1 offline records remain readable
and never acquire live authority. There is no silent live-ledger migration.

The thin CLI retains offline validate/status behavior. Explicit live commands are
`submit --cycle-id`, `adopt --cycle-id --pr`, `status --remote --cycle-id`,
`reconcile --cycle-id`, trusted-host `advance`, and `operator-resume --handle
--expected-generation`. Source comes from validated private custody, not a supplied
manifest file. `reconcile` may accept a proved outcome but cannot remove work.
Repair preflight derives a ChildAuthorization; existing `dbsctrctl begin` receives
an explicit `--integration-authorization DIGEST` and exact fresh launch digest.
That mode is mutually exclusive with fresh human-confirmation claims. It performs
the same feasibility, follow-up ownership, current-policy and grant-scope checks.
The skill waits on the delivery obligation after source publication and uses this
qualified repair path on failure. Resume/status picks up that obligation even
after the parent source cycle is completed. It never enables the Dagger/shadow
feedback channel or assumes an unavailable agent can execute repairs.

Keep one generated private workflow-policy owner and one compatible installed
generation for helper, package, entrypoint and guidance. Render from a clean
reviewed generation and preview/apply only owned targets; preserve unrelated local
edits and existing Dagger guidance. Update the lifecycle method revision/help and
capability qualification together when the new path is delivered.

Each repository owns its native check/trigger adapter and reviewed enrollment
data. Credentials are a separate explicit runtime boundary: prefer a least-scope
supported credential and dedicated protected environment allowing only the exact
default branch. Environment ref restrictions do not isolate a particular workflow
or job: permitted-ref workflow authors remain trusted credential principals.
Reviewed coordinator code verifies exact workflow/job/source/run identity; stronger
job-only isolation is not claimed. Never copy local credentials automatically or
reuse a production-promotion key. An installation token does not inherit a human
review exception; qualify the actual delegated identity. Source refresh must cause
unattended native PR CI and genuine merge pushes must cause existing post-merge
CI. PR #524 (`1ffc0a81`) removed the `push: [main]` test workflow, so main push
checks are the configured dependency/analysis/security workflows; merge
completion uses tested-tree + provider race proof rather than a redundant
full-suite rerun. GITHUB_TOKEN event behavior is not assumed to satisfy these
requirements.

If hosted exception identity is unavailable, preserve awaiting-operator in the
same slot/protocol. `operator-resume` uses fresh guards after hosted custody is
resolved. Assisted recovery remains available without new organization approval,
but cannot be reported as unattended/offline activation. A credential value or
identity not yet enrolled is an explicit activation blocker, not a reason to
weaken policy.

## Personal GitHub protection reader

Discovery proposal, INT-033–035, approved for the explicitly enrolled local
`Saltiola7/dotfiles-ai` pilot. The controller owns two distinct transports.
The PR/merge writer has no Administration permission. The verifier has
repository Administration **read** only, plus unavoidable metadata reads.
Distribution owns [credential delivery](../../dotfiles_ai_distribution/features/integration-coordinator-rollout.md#personal-github-pilot-custody).
Keep existing hosted and Forgejo paths separate. Interfaces, scenarios and
failure contracts live in [the reader feature](github-protection-reader.md).

| Step | Evidence required before proceeding |
|---|---|
| Bind | Resolve each identity independently with `GET /user`. Match both numeric user IDs to the enrolled merge actor and check the exact repository ID, owner/name, default `main`, distinct control ref and policy revision. Require operator-confirmed repository and permission grants. A denied writer request alone cannot establish scope. |
| Read | Only the verifier reads `GET /repos/{repository}/branches/{branch}/protection` for the two enrolled branch names and `GET /repos/{repository}/code-scanning/default-setup`. Construct paths from enrollment, encode each branch as one segment and reject other routes, methods, hosts and redirects. Never retry a writer operation with the verifier. |
| Evaluate | Combine those responses with current effective branch rules, bypass actors, control writers and existing CodeQL requirements. Require strict current-base checks and administrator enforcement on main, applicable reviews, and enforced control restrictions excluding force pushes and deletion. No weakening of other requirements. |
| Act or hold | At Start, admission, refresh and merge, repeat the reads before the effect under the existing reservation. Compare normalized `native_guard_digest` with the enrolled value. Bind the decision to current policy, actor, refs, predecessor and exact candidate; invalidate on any change. Native protection still arbitrates the final race. |

Required ordinary-merge checks are the current observed native protection checks,
each matched to an enrolled `pull_request` producer; no check name or app ID is
hard-coded, and the repository's current required check and app producer come
from that observed policy together with the enrolled workflow and current
run/attempt.
The four retired `Full suite (3.14, partition N)` contexts and the `push:
[main]` test workflow are not restored. Accept completion accounting only when
`tree(merge_commit) == tree(tested_pr)` from the durably recorded pre-merge
candidate facts and landed merge commit, the provider refused any concurrent
base movement at submission, and the real adapter observes the configured main
push checks on the merge commit; post-merge proof does not depend on the
provider test-merge ref, pending observation is revisited and a failed check
writes no successful receipt (D3, D4). No redundant post-merge full-suite rerun
is required for that same tested tree.
A matching guard digest is not a CI result. Keep the current required producer
until a separately approved cutover.

Verify writer refusal against a known protected branch at qualification
and guard checks. Unexpected success, an ambiguous denial, incomplete
pagination, rate limits, missing or expired identities, unavailable policy
or drift hold the operation. A 403 or 404 must never silently remove a
requirement. Accept an optional absent CodeQL setup only with authoritative
absence and policy allowing it. Require fresh proof after recovery;
reconcile an uncertain effect before retry. Retain only sanitized reason,
observation time, IDs and digests in existing evidence. No reusable grant
or new persistent credential schema follows from a successful read.

Build determination. The verifier serves the whole policy read set, because
effective rules, bypass actors and control writers are administration reads
too; the writer makes none of them. The refusal route is the default branch's
classic protection when the verifier reads it, otherwise the repository
ruleset listing, which must also succeed before a verifier 404 is believed as
absence. The pilot is selected only by runtime recipe schema 7.

## Qualification and reversible rollout

The shared source Build delivers code, default-off workflow, synthetic fixtures,
policy support and operator documentation to a draft PR. Release is not applicable
to that source slice; Deploy/Operate apply to later managed/hosted rollout and to
the activation-enabled consumer plan. Rollout records exact source/installed pins,
repository/default/control/root, requester/mutator identities, native rule IDs,
workflow/environment policy and secret reference without its value.

Require actual target evidence before activation: denied and allowed requester;
stale head/base refusal; concurrent append and retained-source ancestry attack;
refresh preservation and native PR CI; exact check/attempt/security coverage;
ordinary or review-exception merge without CI waiver; genuine post-merge native
trigger; sleeping-origin delivery; duplicate/lost wakeups; uncertain mutation
reconciliation; original-task repair pickup; archive lookup; disable/recovery.
Safe synthetic source tests are necessary and do not establish these live claims.

Source acceptance for `target-turn` also requires the D11 test construction and
D12 typing bar. Tests for the contracts use the production `GitHub` adapter and
production construction sites with controlled transports, assert the exact
refusal reason and zero effects, and cover both overlap orders, a port claim
raising before effect, the missing test-merge object after merge, HTTP 405 and
disabled merge settings, rebase refusal for new enrollment, owner-authority
binding, pre-effect release, tracked-turn reservation/recheck/replay and
grant-derived repair ceiling, plus the target-record completion capacity, managed
delivery route after verified merge, hosted-scan transient/definite reporting,
claim release retry/settle, malformed enrollment, merge-queue exposures,
derived required checks and repair outbox lookup limits described above. Compare `ty` at base and candidate HEAD with the same command
and paths: `ty check --output-format concise --extra-search-path
private_dot_config/dotfiles-ai --extra-search-path tests --extra-search-path
dot_local/share/dotfiles-ai --extra-search-path .` over the changed source and
test files; normalized multiset comparison permits zero new diagnostics for
changed files and no suppression or weaker configuration.

Disable stops admission/new mutations while preserving accepted work, source and
uncertain reservations. Reconcile uncertainty before surrendering custody. Revoke
credential delegation through its owner; retain compatible readers, ledger and
private obligations. Rollback must not apply a stale canonical generation, erase
history or strand nested approval/outcome records. No automatic cleanup is added.
Report admission wait, base invalidations, native CI queue/setup/execution, merge,
post-merge result and local acceptance separately; unavailable timing stays unknown.

## Acceptance and visual evidence

| Case | Required result |
|---|---|
| New source contains interleaved import/wrapper/repair | Complete ordered source and correspondence; original phase evidence unchanged |
| Forged JSON, requester, run or stale source | No admission or native mutation |
| Twelve admitted tasks | Durable FIFO and one final slot; independent coding/CI continue |
| Repaired or refreshed revision | Old facts retained; fresh qualification; no budget/ownership reset |
| Inherited child | Fresh exact launch and pending gates; truthful integration_grant provenance; immutable parent |
| Legacy completed source record | Separate verified outcome and custody; no opaque record edit |
| Stale retention append or source containing control genesis | Native non-force refusal; no lost ledger update |
| Two clones race duplicate freeze/turn claims or freeze against refresh, publication or repair in both orders | One shared-ledger expected-head CAS winner or provably disjoint full refs; duplicate freeze/turn claims in all four orderings refused; owner-only/idempotent claim and release; unavailable, ambiguous, credential-loss or unknown/empty visibility holds; local markers remain intra-clone only |
| Target-turn enrolled publication and repair entry points (and a separately implemented freeze caller; no production freeze caller in this tree) | Enrolled local `final-push`, managed `ready()` and gateway `submit` claim the feature ref through the enrolled ledger client before push/create/ready; repair claims repair ref through admitted transition kinds before reservation/effect; the publication claim is acquired before the first effect and held until release/settlement, not re-read from the ledger per effect; before each native effect publication re-checks its applicable initiative authority fence (managed or draft-batch: retained activation, delivered writer release, current grant operation and worker lineage; ordinary non-managed no managed fence) and re-runs any required tree proof; owner identity binds authority for authority-bound claims and the stable repair principal for repair claims so releases require the same owner identity; claim/release retry after control-tip movement and failed release is surfaced; a retained claim whose effect is observed complete releases through the production settle route; definite pre-effect refusal releases claim and uncertain effect retains it; no elapsed-time release; freeze API remains API-only. `command_batch_publish` pushes and creates its draft PR outside shared exclusion after its batch claim settles, as pre-existing batch flow outside this slice's coverage. Ordinary local `final-push` of an unenrolled cycle ([definition](#cross-clone-turn-freeze-publication-and-repair-serialization)) is exempt, keeps local-only custody, needs no new credential and is a known threat-model gap; claim-only publication credential remains later GitHub pilot G2 qualification outside A3 |
| Confirmed failure repeats across retries, revisions, clones or restart | Shared-ledger single repair reservation keyed to delivery obligation/authorization with ceiling derived from grant `repair_limit`; explicit zero honored and refused; idempotent retry and competing owner refused; clean refresh/readback spends none; local per-fingerprint `ci-repair` consults the bound ceiling and is not cross-clone authority; `ci-repair` fails for the PR whose outbox packet is unreadable and refuses every repair when an unreadable packet's PR cannot be determined (`integration_enrolled_obligation_unavailable`); repair claim rules and limit follow [Cross-clone serialization](#cross-clone-turn-freeze-publication-and-repair-serialization) |
| Tracked turn with base movement, refusal, hold renewal and effect uncertainty | Tracked turn behavior follows [Tracked turn and #524 accounting](#tracked-turn-and-524-accounting): principal (role, ticket, enrollment digest, policy digest; no invocation receipt), first-confirmation reuse with no ledger append, base-movement/expiry fresh turn, `owner_changed` replacement, one-renewal 90-minute hold, reservation/native rechecks, closure, `turn_ci` only on first CI observation with normal refresh/merge flow showing `refreshing` then `landed` or `hold released`, deterministic replay, one API blob per historical turn on a cold adapter and the 4,128-record `invalid_population` bound; strict current-base and administrator enforcement and required checks derived from observed protection matched to enrolled `pull_request` producers hold |
| Native merge refusal, merge queue and enrollment boundary | Repository merge settings read in preflight and disabled merge method fails closed before call; active rulesets or branch rules exposing a `merge_queue` rule refuse preflight with `native_merge_queue_unsupported` while classic protection and settings expose no queue field, so hidden requirement is caught only by definite post-submission queue refusal (`native_merge_queued`); required checks derive from observed native protection matched to enrolled `pull_request` producers with no fixed check name or app ID; a plan with no pull producer refuses `native_required_producer_not_enrolled` and unproduced required check refuses `native_ordinary_merge_required_check_unsupported`; HTTP 405, disabled method, other definite refusals and post-submission queue refusal are no-effect, do not retry, and controller report keeps the rejection reason; reconcile returns `NoEffect` for recorded no-effect proof and otherwise stays ambiguous; new enrollment/delivery is explicit merge-only and refuses rebase while historical rebase decoding stays readable; enabled enrollment missing `policy_digest` or `enrollment_digest` refuses `integration_publication_enrollment_digest_missing`, non-merge strategy refuses `integration_publication_strategy_not_merge` |
| Post-merge completion accounting | Order: delivery recording → observation of configured main push checks → push-check result → immutable completion receipt on observed success → archive terminal ticket last. Observation window and terminal failed-check behavior follow [Tracked turn and #524 accounting](#tracked-turn-and-524-accounting); managed-route completion states follow [Coordinator completion rules](integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion); push-check classification follows [protected-ci behavior](protected-ci.md#behavior); coordinator-route completion records require 64-hex `observation_digest` and `outcome_digest` and proof `coordinated_outcome`; completion rows follow [completion capacity](#durable-state-retention-and-revision-lifecycle). |
| Target-turn source verification | Production `GitHub` and production construction sites used in tests; refusals assert exact guard/reason and zero effects; `ty` comparison at base and candidate HEAD over changed source/test files has zero new diagnostics and no suppression |
| Changed task head or missing original source | No refresh; no default/control rewrite |
| Lost callback/unknown native effect | Durable reservation and read-only reconciliation, no duplicate mutator |
| Beyond working-ticket lifetime count | Terminal archive permits continued work and same-handle offline lookup; archive bound follows [Durable state](#durable-state-retention-and-revision-lifecycle) and completion capacity follows [completion capacity](#durable-state-retention-and-revision-lifecycle), with turn-record growth bounded at [Tracked turn](#tracked-turn-and-524-accounting) |
| Repairs with archived predecessors | Original obligation resolves latest ticket and all outcomes; duplicate/stale replacement or child authorization creates no competing successor/repair owner, and the shared ceiling is not reset by archive or clone |
| Missing category/App/attempt/current base | No merge even in review-exception mode |
| Offline origin | Admitted green work may merge; repairs and local acceptance remain for original task |
| Disabled or missing credential/enrollment | No implicit enablement; same-slot assisted path remains honest |
| Existing CI, ty and shadow validation | Obligations/triggers/owners unchanged; no Dagger startup or result reuse |

## Visual Evidence

| Concern | Decision and review question |
|---|---|
| Boundary | required: ownership table; who validates source and who may mutate native state? |
| Interaction | required: state/event and native-boundary tables; does retention precede exact-head refresh? |
| State | required: durable-state transition table; what retains ownership during uncertainty? |
| Data/trust | required: admission, native-boundary and serialization tables; which facts authenticate an attestation, and which remote ledger owns a cross-clone claim? |
| Schema | required: versioned source/approval/outcome and shared exclusion-claim tables; how do immutable parent, new child and owner-keyed sorted full refs relate? |
| Dependency/deployment | required: source-to-install-to-enrollment sequence; when is actual hosted capability proved? |
| Quantitative | not_applicable: no measured throughput claim; finite bounds, one-repair ceiling and 90-minute hold are safety invariants |

**Text Equivalent:** The private lifecycle validates source and attests through an
enrolled native requester. One shared core admits and coordinates immutable source
revisions. Protected control history retains source before exact-head task refresh;
fresh native CI and nonbypassable freshness permit ordinary merge-commit delivery
with ordered `[base, head]` parents and provider base-race refusal. Required ordinary-merge checks derive from observed native protection matched to enrolled
`pull_request` producers; `tree(merge_commit) == tree(tested_pr)` closes tested-tree
accounting without a redundant full-suite rerun, with tested facts recorded before
merge and landed proof verified after merge without requiring the test-merge ref.
Completion order, observation window, terminal failed-check behavior and managed
route states follow [Tracked turn and #524 accounting](#tracked-turn-and-524-accounting)
and [Native worker and mutation guards](#native-worker-and-mutation-guards);
push-check classification follows [protected-ci behavior](protected-ci.md#behavior);
completion rows follow [completion capacity](#durable-state-retention-and-revision-lifecycle)
and archive records follow [archive bound](#durable-state-retention-and-revision-lifecycle).
Cross-clone serialization, claim scope, repair-ref claims and tracked turns follow
[Cross-clone serialization](#cross-clone-turn-freeze-publication-and-repair-serialization)
and [Tracked turn and #524 accounting](#tracked-turn-and-524-accounting).
Reviewed source precedes compatible installation, credential qualification and
target activation. Canonical source: this amendment and linked
lifecycle/distribution contracts. Owners: lifecycle, distribution and native CI
maintainers. Update tables/text together when interfaces, authority, versions,
custody, transitions or rollout dependencies change.
