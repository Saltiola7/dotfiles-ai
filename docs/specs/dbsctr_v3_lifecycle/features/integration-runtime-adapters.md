# Integration runtime adapters

Discovery amendment to [integration coordination](integration-coordinator.md).
Owner: lifecycle maintainer, with distribution and native CI owners at their
existing boundaries. Critical risk; the existing Engineering Profile and
Python, Security and Cloud modules apply. This contract prepares one cohesive
shared-source slice. Installation and repository activation follow merged source
and actual target qualification; this document establishes neither.

For `target-turn`, the [reconciliation contracts](#target-turn-reconciliation-contracts)
below are normative requirements. Where the current source has not wired an
entry point or guard, they state the required behavior and the recorded
current-source gap; they do not claim existing production capability. In
particular, this tree has no production freeze caller (separate slice), and
ordinary local `final-push` of an unenrolled cycle is exempt from shared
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
| Shared exclusion claim | Persisted in the remote control-branch ledger through the existing expected-head compare-and-swap append after enrollment, policy, native-guard and full-ref validation; the owner digest binds the enrollment and grant authority digest; one owner per ref domain; same owner/refs idempotent; refuses overlap with any claim or reserved/uncertain effect; unavailable/ambiguous/credential loss holds without local fallback (D1, D7) |
| Shared exclusion release | Owner-only and bound to the same enrollment/grant authority digest; idempotent after absence; a definite pre-effect refusal releases the claim; refused for a non-owner or unsettled/uncertain effect; elapsed time never releases a claim (D7, D8) |
| Freeze serialization | The shared freeze claim API requires every frozen member full ref plus the landing full ref before exposing local markers or a checkpoint and release only after the generation closes and effects settle; this tree contains no production freeze caller (separate slice), and the API alone is not production wiring (D1) |
| Turn reservation | Every refresh or merge reservation carries the complete sorted unique full `{head_ref, base_ref}` ref pair, requires an open confirmed tracked turn bound to the current base and head, and holds on empty, omitted or unknown visibility; any overlap with freeze, publication or repair is refused in either order (D1, D9) |
| Publication/repair serialization | Target-turn enrolled publication claims the feature ref before push, creation or ready transition through the enrolled ledger client; target-turn repair claims the repair ref before its reservation or effect through admitted transition kinds; a definite pre-effect refusal releases the claim and an uncertain effect retains its claim until reconciled (D1, D2, D8). Ordinary local `final-push` of an unenrolled cycle is exempt from shared exclusion, keeps local-only custody, needs no new credential and is a known threat-model gap |
| Single-repair ceiling | One shared-ledger repair reservation per delivery obligation and authorization across retries, revisions, clones and hosts, with the obligation ceiling derived from the reviewed grant repair limit; explicit zero honored and refused; clean refresh/readback spends none; local `ci-repair` consults the bound ceiling and its per-fingerprint ledger is not cross-clone authority (D10) |
| Terminal archival | Atomically move delivered/rejected/superseded ticket bytes to immutable handle-keyed archive and free working capacity once |

Archival is independent of an offline owner's acknowledgement. Lookup checks both
working and archive state at one pinned control tip, preserving deduplication and
late reconciliation. Never age-evict queued, repair-pending or unknown-outcome work.
Archive transitions derive exact additions/deletions and decrement only working
retention. Protected Git history, original objects, outcomes and deduplication
remain retained. The existing working-ticket bound must not become a lifetime
4096-delivery limit. Provider storage is finite; exhaustion reports backpressure
without deleting evidence or silently reinitializing state.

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
| Merge | Ordinary merge commit (`merge_method: "merge"`) with ordered `[base, head]` parents; the provider refuses a concurrent base movement at submission and exact-head/base guards cannot be bypassed; preflight reads repository merge settings and HTTP 405 or a disabled merge method is a definite no-effect refusal; new enrollments and deliveries are merge-only (D5, D6) |
| Completion proof | Accept `tree(merge_commit) == tree(tested_pr)` with provider base-race refusal and configured main push checks; the controller durably records tested OID/tree/parents before merge, proves the landed merge commit after merge, optionally cross-checks the tested object only when locally present, never relies on the post-merge test-merge ref, observes configured main push checks through the real adapter, and revisits pending completion; failed observed push checks never produce a successful completion receipt (D3, D4) |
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
the single append transition. The owner digest binds the enrolled repository
and the enrollment, policy and grant/authorization authority digest that
created the claim (D7). Same owner and exact sorted unique repository refs is
idempotent; a different ref set for that owner conflicts; a different owner
with any overlapping ref conflicts. Only the matching owner with the same
authority binding may release its claim, and releasing an absent claim is an
idempotent no-op. A definite pre-effect refusal releases only that owner's
claim; an uncertain or unsettled effect retains it until reconciled (D8). This
binding does not cryptographically distinguish competing clones of one
operator that share the same credentials, custody and authority digest; those
clones still arbitrate only through the single expected-head compare-and-swap
winner. Unavailable, unexpected, ambiguous or credential-lost outcomes fail
closed: they neither fabricate nor release a claim and never fall back to a
local marker. No elapsed time releases a claim. Local markers remain
intra-clone only. No new queue, server-side registry or global lock is added.

Every turn refresh or merge reservation carries the complete sorted unique full
ref pair `{head_ref, base_ref}` and requires an open confirmed tracked turn
bound to the current base and head (D9). An empty, omitted or unknown
reservation ref set is unknown visibility and holds; it is never treated as
disjoint. A claim and a reservation overlap in either order is refused,
including while either side is uncertain; only provably disjoint full ref sets
may proceed in both orders. A separately implemented production freeze caller
claims every frozen member full ref and the landing full ref before exposing
local markers or a checkpoint, and releases only after that generation closes
and all effects settle; this tree contains only the shared claim API and no
production freeze caller (separate slice). For `target-turn`, enrolled local
publication through `final-push` and `FeaturePublication` claims the exact
feature ref through the enrolled `LocalClient`/`GitHub` ledger client before
push, creation or ready transition; repair claims the exact repair ref through
an admitted transition kind before its reservation or effect. Claims and
reservations are revalidated immediately before each native effect; a definite
pre-effect refusal releases the claim and an uncertain effect retains its claim
until reconciled (D1, D2, D8).

Ordinary local `final-push` of an unenrolled cycle (a cycle whose repository has
no coordinator enrollment, policy, control-branch exclusion ledger or enrolled
ledger client) is exempt from shared exclusion by the operator's decision. It
keeps local-only custody, writes no shared ledger claim, needs no new
credential and is explicitly not protected by shared exclusion; this is a
known gap in the threat model, not a supported shared-exclusion route. The
shared exclusion ledger protects only enrolled coordinator tasks (refresh and
merge reservations and repair-ref claims), enrolled publication through the
enrolled ledger client, and the shared freeze claim API. A claim-only
publication credential for unenrolled local publication is a later
qualification under the GitHub pilot G2, outside A3, and is not required by
this contract.

| Given | When | Then |
|---|---|---|
| Enrollment, policy, native guard, expected head and before-images are validated | A claim or release is submitted | One expected-head CAS append records the transition; a stale tip, policy drift, credential loss or ambiguous response refuses or holds without a second path |
| Same owner repeats a claim with identical repository and sorted full refs | Retry after an uncertain response | Read back the pinned ledger; return the same claim only when exact, otherwise hold; never create a duplicate owner entry |
| A non-owner releases a claim, or the same owner changes its refs | Release or claim request | Owner-only release refuses a non-owner without mutation; changed refs for an existing owner conflict; absent owner release is idempotent |
| Two clones attempt duplicate freeze/turn claims, or freeze against refresh, publication or repair | Any of the four duplicate freeze/turn orderings, or either order of an overlapping pair | Exactly one expected-head CAS winner or provably disjoint full refs; the loser is refused and exposes no local marker, checkpoint or native effect; no duplicate claim is accepted |
| A turn refresh or merge reservation is constructed | Reservation requested | It must carry sorted full `{head_ref, base_ref}`; missing, empty or unknown visibility holds; overlap with any claim or reservation is refused in both orders |
| A production freeze caller starts a generation | Before exposing local markers or checkpoint | A separate production freeze caller (not present in this tree) uses the shared claim API for all frozen member refs plus landing ref; partial failure rolls back or reconciles without exposure; release only after closed/settled generation |
| Target-turn enrolled publication or repair starts a native or source effect | Push, create, ready transition, repair reservation or repair effect | For an enrolled repository, claim the exact feature or repair ref first through the shared ledger using admitted transition kinds and the enrolled ledger client; unavailable, conflicting or credential-lost state holds before the effect; a definite pre-effect refusal releases the claim; an uncertain effect retains its claim |
| An ordinary local `final-push` publishes for an unenrolled cycle | It uses local publication custody | It keeps local-only custody, writes no shared ledger claim and needs no new credential; it is explicitly not protected by shared exclusion as a known threat-model gap; any claim-only publication credential remains a later GitHub pilot G2 qualification outside A3 |
| A confirmed failure repeats across retries, revisions, clones or restart | Repair reservation requested | At most the shared single repair ceiling derived from the reviewed grant repair limit and keyed to delivery obligation and authorization; same authorization is idempotent; competing owner or second repair refused; explicit reviewed zero refuses all; clean refresh, evidence readback and observed in-progress runs spend none; local per-fingerprint `ci-repair` accounting consults the bound ceiling and is not authority |
| A tracked turn is confirmed before refresh | Hold runs, base moves, renewal is requested or an effect is unsettled | A hold lasts 90 minutes with at most one renewal, is enforced at every refresh/merge reservation against the current base and supports ledger replay; base movement requires a fresh confirmed turn; `refreshing` precedes a CI-triggering push, `CI running` carries exact head and run ID, and closure is `landed` with verified merge commit or `hold released` only after effects settle; an expired hold is not revived or renewed; expiry never releases an unresolved effect |

### Tracked turn and #524 accounting

A confirmed tracker turn precedes refresh and is enforced at every refresh or
merge reservation. The reservation requires an open turn in `refreshing` or
`CI running` state whose handle, generation, owner, sorted full ref pair, head
and base exactly match the ticket and current observed base; missing, closed,
expired, mismatched or base-moved turns refuse before the reservation or native
call. A hold lasts 90 minutes and permits at most one renewal; no elapsed time
grants a write, revives an expired hold or releases an unresolved reservation.
`refresh_tracked_turn_base` may not reset expiry or renewals in place: base
movement invalidates the old turn and requires a fresh confirmation and fresh
turn before a new reservation. Announce `refreshing` before a CI-triggering
push, then announce `CI running` with the exact head and run ID once that native
run is observed. Close with `landed` and the verified merge commit, or `hold
released` once all effects are settled. The turn never grants a write and
preserves strict current-base checks and administrator enforcement. Turn
records use a bounded closed ledger path and every turn transition is
replayed deterministically by the ledger replay path and loadable after
restart without extending expiry. After #524 the required PR check is the
single `test (3.14)` from app 15368, replacing the four legacy partition
contexts (five required checks to one); the retired partitions and main push
test workflow stay retired. Completion accounting accepts
`tree(merge_commit) == tree(tested_pr)` with ordered `[base, head]` parents,
provider base-race refusal and observed configured main push checks, without a
redundant post-merge full-suite rerun for that same tested tree; it does not
rely on the provider test-merge ref remaining available after merge.

## Target-turn reconciliation contracts

These rows are normative Given/When/Then requirements for `target-turn`. They
are implementation requirements, not a claim that the current source already
wires every entry point; the current-source gaps follow the table and must
close before acceptance. None of these rows authorizes enrollment, activation
or a new credential boundary.

| # | Given | When | Then |
|---|---|---|---|
| D1 | An enrolled repository has a remote control-branch exclusion ledger, its expected head and a qualified credential and ledger port for the owner. | A task refresh or merge reserves a native effect, a repair claims its repair ref, an enrolled local `final-push` publishes a draft or ready PR, or a separately implemented freeze caller claims a batch. | Each enrolled effect writes one shared-ledger transition through the existing expected-head CAS before the effect: task reservations carry sorted unique full `{head_ref, base_ref}` and are validated before every native call and the final fence; repair claims the exact repair ref before its reservation or effect; enrolled local publication uses the enrolled `LocalClient`/`GitHub` ledger client to claim the exact feature ref before push, PR creation or ready transition; freeze uses only the shared claim API and this tree has no production freeze caller (separate slice). Ledger unavailable, ambiguous, incomplete visibility, ownership conflict or credential loss fails closed with no claim fabrication, no local-marker fallback and no native effect; an uncertain effect retains its claim. Ordinary local `final-push` of an unenrolled cycle is exempt: it keeps local-only custody, writes no shared claim, needs no new credential and is a known threat-model gap; a claim-only publication credential is a later GitHub pilot G2 qualification outside A3. |
| D2 | Local managed Initiative execution requires `initiative_local` and supplies `initiative_guard`; hosted execution uses `GitHub.initiative_transition` when the guard is present. | A control-append transition or native guard call is submitted for a target-turn action. | `initiative_transition` admits exactly action kinds `admit`, `claim`, `bind_projection`, `bind_candidate`, `invalidate`, `failure`, `park_queued`, `reserve_native`, `uncertain`, `no_effect`, `native_rejected`, `no_effect_reprepare`, `projection`, `delivery`, `freshness`, `maintenance_failed`, `maintenance_rejected`, `archive`, `claim_exclusion`, `release_exclusion`, `push_checks`, `completion`, `repair_owner` and `supersede`, and refuses every other kind before append. The local fence admits exactly operations `admit`, `advance`, `refresh` and `merge`, each with exact ticket, obligation and reservation binding: `admit` and `advance` bind the expected ticket and obligation with no reservation; `refresh` and `merge` bind the matching non-null reservation, reservation kind, exact subject and approved grant operation right, with configured policy `refresh_right` and local `OperatorAuthority.refresh_right` also required for refresh; `claim_exclusion` and `release_exclusion` bind the enrolled repository, sorted unique full refs, matching owner/ref identity and the exact admitted ticket/obligation or publication owner; `push_checks` and `completion` bind the delivered ticket handle, delivery digest and observed push-check digest, with completion allowed only after the recorded push-check digest; `repair_owner` binds the current repair-pending predecessor, obligation, authorization digest and grant-derived ceiling; `supersede` binds the same predecessor and obligation, exact inherited fields and admission. Refresh-only rules and the `delivery` refusal remain, and missing, stale or mismatched bindings are refused. |
| D3 | A qualified merge is verified and delivery is recorded; configured main push checks are defined in the enrolled check plan. | Completion accounting runs, a required main push check is pending or failed, or a later tick observes a delivered ticket with unresolved completion. | The real `GitHub` adapter implements `observe_push_checks` for the configured main push checks on the exact merge commit and `record_completion` for the immutable local outcome/completion receipt. `validate_merge_completion` accepts the coordinator route only with an observed push-check digest bound to the delivery and merge commit, not a null observation digest. A delivered ticket with pending push checks is revisited by later ticks instead of returning early at the terminal state; `initiative_tick` must not short-circuit pending completion. A completed failed required push check records durable failure evidence bound to the delivery, writes no completion receipt, reports failure and is not retried as success; original-task or operator reconciliation is required, and no second merge is issued. |
| D4 | Before merge, the controller durably records the candidate's tested OID, tested tree, ordered tested parents, base, head, plan and policy in the ledger; after merge the provider may delete the test-merge ref. | Local outcome acceptance, coordinator reconciliation or completion proof runs after the merge. | Verify the landed merge commit from fetched projection/source objects: ordered parents equal `(candidate.base, candidate.head)`, `tree(merge_commit)` equals the recorded candidate tree, and source mapping, ancestry and introduction hold. Production does not fetch or require `candidate.tested_oid` after merge; if the tested object is already locally present, optionally cross-check its exact OID, tree and parents and refuse any contradiction. Historical single-parent rebase decoding remains readable for prior records only. |
| D5 | A qualified merge candidate is evaluated or a native merge request is submitted. | Preflight reads repository merge settings, the provider returns HTTP 405, the merge method is disabled, or reconciliation runs after a definite refusal. | Preflight reads the repository merge settings and fails closed before submission when merge-commit merging is disabled, absent or inconsistent with enrollment; native merge rejection maps HTTP 401, 403, 404, 405, 409 and 422, and a disabled merge method, to definite no-effect `NativeRejection` with retained receipt and no retry. Reconciliation has a `NoEffect` path for a reservation with a recorded definite no-effect refusal or other authoritative proof that the mutation was not applied; mere silence, timeout or an open unmerged PR without such proof stays `Ambiguous`. |
| D6 | A new coordinator enrollment or new delivery is created; historical rebase-decoded records may be read. | Enrollment validation, delivery planning or new merge proof runs. | New enrollments and deliveries are merge-only: `LocalClient` requires explicit `strategy: "merge"` and refuses absent or `rebase`/other strategy before dispatch; delivery planning emits merge, never rebase; a new delivery refuses `rebase` merge method and single-parent rebase shape. Historical single-parent rebase decoding remains available only for already recorded deliveries and never accepts a new delivery. |
| D7 | An exclusion claim is created or released by a freeze, turn, publication or repair owner. | Claim creation is authorized, or a later release is attempted. | The owner digest binds the owner role and immutable subject plus the enrollment, policy and grant or authorization authority digest that created the claim; releases require the same authority binding and owner/ref identity. A different enrollment, policy, grant or authority digest cannot take over or release the claim; explicit reconciled custody is required. This is authority binding, not proof of distinct human operators: competing clones of one operator sharing credentials and authority digest remain indistinguishable to the ledger and contend only through the expected-head CAS. |
| D8 | A producer has acquired a shared exclusion claim and then encounters refusal, failure or uncertainty. | The effect is definitely refused before any native or source mutation, or its outcome is uncertain or unsettled. | A definite pre-effect refusal releases only the matching owner's claim idempotently so a corrected request is not stranded; missing owner, mismatched refs or non-owner refusals perform no mutation. An uncertain, ambiguous, lost-acknowledgement or unsettled effect retains the claim until read-only reconciliation proves absence or settlement. No elapsed time, expiry, competing clone or local marker releases a claim automatically. |
| D9 | A refresh or merge reservation is requested with a confirmed tracked turn and the current observed head and base. | The reservation, renewal, base refresh, closure, replay or restart runs. | The reservation requires an open turn in `refreshing` or `CI running` state bound to the exact repository, sorted full ref pair, head, current base, ticket and generation; missing, closed, expired, mismatched or base-moved turns refuse before the reservation and native call. A 90-minute hold permits at most one renewal; base movement requires invalidating the old turn and obtaining a fresh confirmation and fresh turn rather than resetting expiry in place; an expired hold is refused by renewal and is not revived without fresh confirmation. `refreshing` precedes a CI-triggering push, `CI running` stores the exact head and run ID, and closure is `landed` with verified merge commit or `hold released` only when effects settle. Turn records use a bounded closed ledger path, every turn transition has a deterministic ledger replay action and `load_snapshot` accepts that closed path; restart replays the exact state without extending expiry. |
| D10 | A reviewed grant carries `repair_limit` 0 or 1 and an obligation is created or repaired. | An obligation ceiling is derived, a repair reservation is requested, or local `ci-repair` reserves an attempt for an enrolled obligation. | The obligation `repair_ceiling` is derived from the exact grant `repair_limit`, not a default 1 when the grant says 0; historical records without a derived ceiling retain their decoded compatibility value. `reserve_repair` uses that ceiling and cannot override it upward; explicit zero refuses every repair reservation and supersession. Local `ci-repair` consults the bound obligation/grant ceiling when the PR belongs to an enrolled obligation and refuses when zero or already spent; its local per-fingerprint ledger remains local accounting and never authorizes or accounts for a protected coordinator repair. |
| D11 | Target-turn source tests exercise ledger entry points, guards, merge, completion, repair ceiling, tracked turn and publication/repair paths. | Tests are written or existing weak tests are revised. | Tests construct the production `GitHub` adapter and production construction sites (client configuration, native client context, controller/hosted and local Initiative paths and local publication path) with controlled transports and Git fixtures; fake adapters may remain only for seams with no production implementation and may not substitute for guard, credential, ledger or construction-site coverage. Refusal tests assert the exact guard or conflict/unavailable reason and assert zero effects, not merely that some exception was raised; fake-only seams and bare raise assertions are replaced. |
| D12 | The repository's `ty` check runs with identical command and search paths at the base and at the candidate HEAD over changed source and test files. | New or changed target-turn files are checked. | There are zero new `ty` diagnostics for changed files relative to the base under normalized multiset comparison; no suppression, weaker configuration or omitted path hides diagnostics, and the diagnostics introduced by this slice must be removed or fixed. |

Current-source gaps at this reconciliation, which the contract requires closing:
the enrolled production `final-push`/`FeaturePublication` path does not yet
receive the enrolled shared-ledger client (ordinary unenrolled `final-push` is
exempt by decision with local-only custody and a known gap, so its absent
client is not a target-turn defect) and the freeze API has no production
caller; the local and hosted guard allowlists omit the new kinds; the real
`GitHub` adapter lacks
`observe_push_checks` and `record_completion`, coordinator completion requires a
null observation digest and `initiative_tick` returns early for terminal
tickets; local completion requires the tested object while the provider may
delete the test-merge ref; HTTP 405 maps to `Ambiguous`, preflight lacks
repository merge-settings observation and `reconcile` lacks `NoEffect`; local
enrollment still selects rebase and delivery planning still advertises rebase;
owner digests are caller-chosen and unbound to authority; definite pre-effect
refusals retain claims without a production release route; `TrackedTurn` has no
production caller, ledger path or replay kind and base refresh resets expiry;
the obligation ceiling is not derived from the grant and local `ci-repair`
ignores an explicit zero; several tests use fake seams or assert only that an
exception occurred; and the slice introduces 18 new `ty` diagnostics. These are
recorded gaps, not accepted production behavior.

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
| strategy | explicit merge only; ordinary merge commit with ordered `[base, head]` parents; absent, `rebase` or other values are refused for new enrollment and new delivery (D6) |
| remote_repository | exact native owner/name, matched to the selected remote |
| target_ref | one exact refs/heads target listed in delivery.targets and equal to the native default |
| control_ref | distinct exact refs/heads control branch |
| policy_path | exact committed regular JSON data path, with the existing safe-path rules |
| policy_digest | SHA-256 of the reviewed remote enrollment/check policy |
| guarded_refresh | boolean, default false; enrolled task refs and exact old-head guard remain mandatory |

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

Require the single `test (3.14)` check from GitHub Actions (app 15368),
the enrolled workflow and current run/attempt after PR #524 (`1ffc0a81`).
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
binding, pre-effect release, tracked-turn reservation/replay and grant-derived
repair ceiling. Compare `ty` at base and candidate HEAD with the same command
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
| Target-turn enrolled publication and repair entry points (and a separately implemented freeze caller; no production freeze caller in this tree) | Enrolled local `final-push` publication claims feature ref through the enrolled ledger client before push/create/ready; repair claims repair ref through admitted transition kinds before reservation/effect; owner digest binds enrollment/grant authority so releases require same binding; definite pre-effect refusal releases claim and uncertain effect retains it; no elapsed-time release; freeze API remains API-only. Ordinary local `final-push` of an unenrolled cycle is exempt, keeps local-only custody, needs no new credential and is a known threat-model gap; claim-only publication credential remains later GitHub pilot G2 qualification outside A3 |
| Confirmed failure repeats across retries, revisions, clones or restart | Shared-ledger single repair reservation keyed to delivery obligation/authorization with ceiling derived from grant `repair_limit`; explicit zero honored and refused; idempotent retry and competing owner refused; clean refresh/readback spends none; local per-fingerprint `ci-repair` consults the bound ceiling and is not cross-clone authority |
| Tracked turn with base movement, hold renewal and effect uncertainty | Enforced at every refresh/merge reservation against matching open turn and current base/head; 90-minute hold with at most one renewal; base movement requires fresh confirmation/turn rather than resetting expiry; expired hold not revived; replayable ledger path and transitions; `refreshing` then `CI running` with head and run ID, closing `landed` with verified merge commit or `hold released` after settlement; strict current base, administrator enforcement and single `test (3.14)` app 15368 after #524 preserved |
| Native merge refusal and enrollment boundary | Repository merge settings read in preflight and disabled merge method fails closed before call; HTTP 405 and other definite refusals are no-effect and do not retry; reconcile returns `NoEffect` for recorded no-effect proof and otherwise stays ambiguous; new enrollment/delivery is explicit merge-only and refuses rebase while historical rebase decoding stays readable |
| Post-merge completion accounting | Real `GitHub` observes configured main push checks on the merge commit and writes completion receipt; pending checks are revisited by later ticks; failed required push check records durable failure with no successful receipt and no automatic success retry; `validate_merge_completion` coordinator route requires observed push-check proof; tested-tree proof uses durable candidate facts and landed merge commit, not the post-merge test-merge ref |
| Target-turn source verification | Production `GitHub` and production construction sites used in tests; refusals assert exact guard/reason and zero effects; `ty` comparison at base and candidate HEAD over changed source/test files has zero new diagnostics and no suppression |
| Changed task head or missing original source | No refresh; no default/control rewrite |
| Lost callback/unknown native effect | Durable reservation and read-only reconciliation, no duplicate mutator |
| Beyond working-ticket lifetime count | Terminal archive permits continued work and same-handle offline lookup |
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
with ordered `[base, head]` parents and provider base-race refusal. After #524 the
single required `test (3.14)` app `15368` result and `tree(merge_commit) ==
tree(tested_pr)` close tested-tree accounting without a redundant full-suite rerun;
the controller records the tested facts before merge, proves the landed merge
commit after merge without requiring the provider test-merge ref, and accepts
coordinator completion only with observed configured main push checks. Preflight
reads merge settings and fails closed on a disabled method or HTTP 405; reconcile
has a no-effect path only for definite proof. New enrollment and delivery are
merge-only with historical rebase decoding preserved. Cross-clone and cross-host
serialization uses only the remote control-branch exclusion ledger over the
existing expected-head compare-and-swap append path. The owner digest binds the
enrollment and grant authority; definite pre-effect refusal releases the claim
and uncertainty retains it, without elapsed-time release. Every turn refresh or
merge reservation names the sorted full pair `{head_ref, base_ref}` and requires
a matching open tracked turn bound to the current base and head. The shared freeze
claim API (with no production freeze caller in this tree) claims all frozen member
refs plus the landing ref before local markers or checkpoint; the target-turn
publication entry point claims its feature ref through real client credentials
before push/create/ready, and repair claims its repair ref through admitted
transition kinds before reservation or effect. Overlapping claims and reservations
are refused in both orders; unavailable, ambiguous, credential-loss or
unknown/empty visibility holds; local markers remain intra-clone only and no new
queue or global lock is added. One shared repair reservation per delivery
obligation derives its ceiling from the grant repair limit across retries and
clones, honors and refuses explicit zero, and spends nothing on clean refresh or
evidence readback; local `ci-repair` consults that ceiling but its
per-fingerprint ledger is not cross-clone authority. A tracked turn lasts 90
minutes with at most one renewal, is enforced at reservations and replay, renews
only before expiry, requires a fresh confirmed turn on base movement, announces
`refreshing` before a CI-triggering push and `CI running` with exact head and
run ID, and closes `landed` with the verified merge commit or `hold released`
only after effects settle; strict current-base checks, administrator enforcement
and the single `test (3.14)` app `15368` check after #524 are preserved.
Ordinary local `final-push` of an unenrolled cycle is exempt from shared
exclusion by decision: it keeps local-only custody, needs no new credential and
is a known gap in the threat model; a claim-only publication credential is a
later GitHub pilot G2 qualification outside A3. Unknown effects retain custody. Original tasks own repair and
local outcome acceptance, with honest inherited grants and unchanged parent
records. Terminal archives preserve lookup without exhausting working state.
Reviewed source precedes compatible installation, credential qualification and
target activation. Canonical source: this amendment and linked
lifecycle/distribution contracts. Owners: lifecycle, distribution and native CI
maintainers. Update tables/text together when interfaces, authority, versions,
custody, transitions or rollout dependencies change.
