# Durable DBSCTR integration coordinator

## Status, scope and profile

Proposed normative contract in the existing Delivery Lifecycle Initiative.
Owner: `dbsctr_v3_lifecycle`; the existing Engineering Profile applies with a
critical risk override for delivery authority. Python, Security and Cloud apply.
This document defines readiness for later Build slices, not installed capability,
merge consent, credential enrollment, source implementation or live activation.

The [runtime adapter amendment](integration-runtime-adapters.md) refines this
contract for live adoption: ordered source and refresh projections, private
delivery obligations, inherited repair authorization, terminal archival, native
attested admission, protected source retention and guarded task-head refresh.
Its explicit v2 runtime/compatibility rules supersede the narrower proposed v1
source assumptions below. The delivered v1 offline core retains its own semantics.
The operator has subsequently authorized rollout to selected targets; no text
here establishes actual enrollment, secret delegation or passing live qualification.
The `target-turn` reconciliation contract (D1–D12) in the [runtime adapter
amendment](integration-runtime-adapters.md#target-turn-reconciliation-contracts)
is normative for the merge, completion, durable tested-tree proof, refusal,
merge-only enrollment, claim binding/release, tracked-turn, repair-ceiling and
source-verification requirements below; its current-source gaps are recorded
there and are not claimed as production wiring here.

V1 coordinates integration while existing GitHub Actions remain authoritative.
Independent agents keep separate PRs, phase commits and concurrent coding/checks.
One final candidate per repository/default branch owns the integration slot from
base capture through candidate CI and verified merge. A final-merge-only mutex
cannot prevent earlier candidates from repeatedly becoming stale.

No native merge queue, hosted batching, speculation, CI-trigger replacement,
reduced check set, result-reuse authority, Dagger activation or automatic cleanup
is included. The [frozen batch claim](#frozen-batch-claim) below specifies a
separate offline exercise of local custody only.
Dagger remains a default-off advisory pilot under its existing owner. Coordination
can reduce avoidable stale-base work; it does not promise more runner capacity or
eliminate waiting for existing CI matrices.

## Ownership and existing authority

| Owner | Responsibility and preserved boundary |
|---|---|
| Lifecycle | Admission, source-series binding, integration state, current-candidate verification, delivery proof and repair ownership |
| Distribution | One versioned opt-in policy, compatible installed generation, credentials projection, rollout, disable and recovery |
| Repository CI owner | Existing triggers, required-check plan, trusted producer definitions, native safeguards and production eligibility |
| Existing control planes | Qualified exact-task feedback and private delivery-handle mapping; no new session or agent |
| Continuous validation / Dagger | Advisory execution and later qualified receipt adoption; no second integration scheduler |

[Engineering ticket upkeep](engineering-ticket-upkeep.md) can consume verified
integration evidence after integration locks close. Its coordinator owns tracker
intents and reconciliation. Tracker outcomes confer no integration or merge
authority.

Reuse the existing exact-head/base, trusted-producer, preservation, supervised
repair and rebased-completion authorities. Existing delivery schema 1 and the
structurally blocked `check pr-review` path retain their current semantics.
They do not become an enabled coordinator or authenticated CI evidence by inference.

The new `integration-coordinator-v1` capability requires an explicit new policy
version, installed-generation qualification and exact repository enrollment.
Shared defaults are off. Personal opt-in selects the normal coordinated route
for all participating personal merges; overrides remain explicit and invalidate
any candidate affected by their source, base or authority change.
New cycles may enroll through the later lifecycle hook. Existing PRs require
explicit, source-bound adoption; opening a PR, adding a label or having an old
Cycle Record is not adoption. Existing active cycles keep their original authority.

## One implementation and proposed interfaces

Proposed source home: `private_dot_config/dotfiles-ai/integration_coordinator/`.
A thin `dot_local/bin/executable_dbsctr-integration` entry point invokes that same
Python core locally and in short Ubuntu GitHub Actions jobs, with Python >=3.12.
No shared CLI edits are needed for the first core slice. Later lifecycle hook and
receipt integration serialize changes to the existing helper with its owner.

The independent first source slice owns closed record schemas, deterministic
state transitions, CAS request construction and injected persistence, requester,
SourceSeries, native-check and native-mutation interfaces. Deterministic fixtures
exercise their guards. It does not implement a live SourceSeries producer,
credential adapter, hosted check inventory or lifecycle receipt consumer. Missing
or unqualified ports return unavailable before native reads/writes; a test double
cannot become production authority. Its entrypoint supports bounded offline
validation/status fixtures only until later adapters qualify live operations.

The following are proposed interfaces, not claims about existing commands:

| Operation | Proposed input and result |
|---|---|
| `submit` | Exact enrolled repository/PR plus lifecycle SourceSeries descriptor; append a durable request and return its control commit/reference |
| `adopt` | Explicitly authorized existing PR and the same source descriptor; no retrospective gate pass or fabricated cycle |
| `status` | Bounded read-only ticket, active generation, qualification and unresolved obligations |
| `advance` | One bounded trusted wakeup; reread ledger/native authority and perform an eligible fenced transition |
| `reconcile` | Resolve an uncertain native request from actual forge state; never assume failure or repeat mutation blindly |
| `operator-resume` | Same active ticket/generation using a qualified operator credential and the same guards; no independent manual merger |

Admission is asynchronous: `submit` may acknowledge **durable requested** after
its append succeeds, but only the worker's verified CAS transition acknowledges
**admitted/queued** and assigns its monotonic FIFO sequence. The response states
which acknowledgment was obtained. Failed persistence is not accepted work.

## Durable repository-local ledger

Each enrolled repository has one precreated control branch and one default-target
index. Its name, native repository identity and allowed writers are explicit
activation policy. Disabled enrollment or a missing branch never creates, repairs
or enables a branch automatically. The control branch is data, never executable
source; repository visibility also applies to every byte and its Git history.

Use bounded typed JSON per ticket plus a bounded target index. Ticket records bind
an opaque integration handle, PR/source version, SourceSeries digest, requester
policy/provenance, state, generation and native operation/evidence references.
The target index binds its schema/policy, FIFO sequence, queued handles, active
handle/generation, candidate identities and any unresolved mutation reservation.
Reject unknown fields/versions, duplicate identities, noncanonical paths and
inconsistent references. Policy fixes finite byte/count limits; enforce them on
both writes and reads before mutation. Capacity refusal retains accepted work
and returns an explicit blocker; it is not permission to discard history.

| Initial v1 bound | Required validation |
|---|---|
| Ticket / target index | At most 128 KiB / 64 KiB of canonical UTF-8 JSON; closed schema/version/state enums |
| Queue / retained tickets | At most 256 admitted queued tickets / 4096 retained tickets; refuse new admission at capacity |
| Source / evidence populations | At most 1024 ordered source commits and 512 bounded native evidence references per ticket |
| Scalar identities | Opaque ASCII handles at most 64 characters; bounded non-secret strings at most 512 characters; native integers positive and <=2^53-1; full repository-format Git OIDs |

Larger limits or retention/disposal need a reviewed policy amendment. No automatic
history rewrite, record deletion or bound increase follows saturation.

No secret, token, raw log, local path, private Cycle Record ID, session identifier
or private adopter identity enters the branch. Use fresh opaque handles; the
existing private lifecycle/control-plane owner maps them to original tasks.
Public-safe original commit IDs and bounded native run/job/result references may
be retained. Diagnostic bodies stay in their existing private evidence stores.

Every accepted update is an append in Git history. Prefer native GraphQL
`createCommitOnBranch` with `CommittableBranch.branchName` and `expectedHeadOid`.
A separately qualified implementation may use one child commit of the observed
tip plus a non-force fast-forward ref update with equivalent stale-writer refusal.
Neither an arbitrary ref update nor a fresh read alone is a CAS guarantee.
On contention, reload and reevaluate. Never force, rewrite or reset the ledger.
Unknown append outcomes are resolved by request/operation identity and native
ancestry before retry. Missing, corrupt or observed rewritten state blocks.

Expected-tip CAS prevents concurrent stale writes; it does not detect arbitrary
rollback after a stateless restart. Enrollment therefore requires native rules
prohibiting force updates and deletion on the control branch for every admitted
writer, including controller/exception credentials, and binds the root commit,
allowed writers and those rules' identity/configuration. Each load verifies root
ancestry and current rules against that binding. Unavailable enforcement, policy
drift or an actor able to bypass these constraints blocks hosted activation.
A trusted repository administrator maliciously changing rules, rewinding history
and restoring the identical policy is outside this source-only threat model;
do not claim standalone cryptographic rollback detection or silently reset state.
A consumer needing that assurance requires a separately qualified continuity
anchor beyond this stateless branch protocol.

Dispatches, callbacks, scheduled wakeups and GitHub's pending job queue are not
the ledger. Wakeups may be duplicated, reordered or lost. A scheduled bounded
rescan recovers durable work without inventing another queue. In particular,
GitHub concurrency's pending-run replacement must not drop accepted tickets.

## Candidate slot, fencing and recovery

A positive generation increases monotonically on candidate/authority replacement;
restart cannot reset or reuse it. It binds the active handle, SourceSeries, native PR head, observed
ultimate-default base, tested candidate/parents, policy and required-check plan.
Its logical slot persists while no job is running. Short stateless invocations
release compute after bounded inspection; they do not surrender that slot while
waiting for CI. Other PRs and CI matrix jobs can run concurrently.

Only CAS-authorized transitions may claim or change the slot. Each external
mutation has a durable unique reservation before the call, a bound invocation
identity and an outcome reference afterward. Competing callbacks cannot both
issue the same reserved mutation. A stale generation cannot update current state.

A generation is not a wall-clock lease. Timeout, silence or worker age never
transfers mutation authority or proves that an earlier actor stopped. Before a
successor can mutate, reconcile the previous native request and invocation's
termination/custody. A ledger fence alone cannot stop a paused old process from
calling GitHub; do not overlap such owners or claim external exactly-once effects.
Unknown outcomes retain the slot until reconciled, not until an arbitrary expiry.

| Current state / event | Required transition or result |
|---|---|
| Durable requested | Verify native requester, enrollment and source authority; admit FIFO or retain a reasoned rejection |
| Queued, slot free | CAS-select one eligible ticket and capture fresh native base/head/policy |
| Qualifying | Request or observe existing candidate CI; record exact candidate and native producer/attempt identities |
| CI pending | Retain logical slot, end invocation and await callback/scheduled reinspection |
| Current complete success | Recheck all guards; reserve one native merge request |
| Failed current candidate | Retain failure and move to repair-pending; release only after outstanding mutation/worker custody is resolved |
| Source/base/policy changes | Invalidate qualification; replan that ticket or block the lost authority |
| Merge request uncertain | Reconcile actual PR/default-ref/object state before any new request |
| Native merge verified | Record delivery; release integration slot while local receipt reconciliation may remain pending |
| Original task unavailable | Retain repair/receipt work for that task; unrelated eligible tickets continue |
| Disabled enrollment | Admit no new work; reconcile owned uncertainty and preserve all records |

A direct merge or another actor's default-branch advance invalidates affected
qualification even if changes look unrelated. The coordinator is cooperative
across enrolled writers, not a lock over every GitHub actor. Unexpected mutations
are observed, recorded and reconciled; no automatic reset or compensating merge.

## Frozen batch claim

**Discovery for #452, offline only.** Can two completed sources land in order
even if the first writer loses its reply? One local batch owner freezes the
order and verifies each actual result before testing the next member. This
narrows the batching deferral in Delivery Lifecycle INT-085 only for a
disposable Git repository. The protected coordinator still admits individual
PRs. No speculative candidates, hosted batch or production entry point.

### Local custody and evidence

Use the existing `batch-*` owner, its owned worktree and a private landing
ref `refs/heads/rnd/batch/<id>`. Keep the original reference base distinct
from the changing tip of this ref. **O** is the tip at freeze. A **landed
base** is the exact tip proven after one member's fast-forward. Neither is a
promise about a remote target. A **ready source** is a unique `dbsctr/…`
branch with exactly one completed `draft_pr` delivery whose published head
equals the observed head. A refreshed draft cannot inherit that match.
Local-only completions, unfinished tasks and ambiguous records are ineligible.

**What crosses each boundary?** Use closed, versioned private records. Bind
each to the same repository and Git common directory. Keep local paths,
Cycle Records, session identities and raw evidence outside tracked content.

| From → to | Required identity and relationship |
|---|---|
| Ready inventory → frozen claim | One batch ID, owned worktree and full landing ref, original base and initial tip O, fresh monotonic generation, ordered list of 1–32 distinct full source refs and exact heads, policy, check plan and ordered preview digest. One immutable checkpoint covers only this selection. |
| Claim → local exclusion | One active owner per landing ref and per source ref. In the common directory, key each source by canonical repository and full ref, **not** by head or batch ID. Bind the expected head, batch, generation and checkpoint in its marker. |
| Later inventory → next claim | Derive a separate next-claim view from the existing durable completed deliveries, excluding frozen or already integrated branches. Deduplicate exact ref/head pairs. Rebuild after restart; do not create a second queue store. Recheck the selected order, eligibility and current tip on admission. |
| Current member → retained candidate | For a polling claim, pin the exact merge on the verified predecessor before asking for evidence. Only the current position can select a candidate. |
| Candidate → injected evidence gate | Bind checkpoint, generation, position, landing ref, actual predecessor tip, frozen head, tested merge OID and ordered parents `[tip, head]`. Require exactly the current required checks, each with check ID, plan and definition digests, trusted producer, run, job, current attempt and conclusion `success`. Retain the evidence digest with the decision. |
| Gate → local ref writer → recovery | One outstanding member reservation binds the checkpoint, position, evidence, exact tested object and one-member preview to the existing old/new batch intent and unique operation identity. The matching drain seal proves writer exit. The verified recorded merge prefix determines the cursor and next base. |

**Text Equivalent:** An immutable claim owns its sources until settlement.
Later arrivals wait separately. Git retains the next exact merge while the
producer checks it. Only its successful binding permits the local writer. A seal
alone proves neither application nor success. The lifecycle owner maintains
these bindings with the custody and check contracts.

### Private record compatibility

The claimed fixture uses batch schema **3**, so an older `load_batch` must
refuse it. Carry the existing open batch fields `batch_id`, `branch`,
`base`, `worktree`, `sources`, `state`, `graphify`, `graphify_policy_set`,
`github`, `created_at` and optional `updated_at` with their existing meanings.
Add `generation` and `claim_digest` referring to one immutable checkpoint.
Only the internal fixture creates claimed state. New freezes use checkpoint
**v2** with the same fields as v1. The version is covered by `claim_digest`:
v1-only readers must refuse v2 before acting. Existing v1 generations retain
their single-call evidence and recovery rules without requiring a pin. Never
silently migrate or downgrade a batch or rewrite a checkpoint.
Keep historical generations and evidence as private, immutable inputs;
the authoritative cursor is the verified length of the new source prefix
since `start_count`, not a second independently writable counter.

| Private record | Exact body fields besides `schema_version` (1 unless specified) |
|---|---|
| Checkpoint (1 or 2) | `repository`, `common_dir`, `batch_id`, `worktree`, `landing_ref`, `reference_base`, `initial_tip`, `start_count`, `generation`, `members` (ordered `{ref, head}`), `policy_digest`, `plan_digest`, `preview_digest` |
| Exclusive marker | `repository`, `ref`, `head`, `batch_id`, `generation`, `claim_digest` |
| Candidate (v2 checkpoint only) | `claim_digest`, `generation`, `position`, `landing_ref`, `base`, `head`, `tested_oid`, `tested_tree`, `tested_parents`, `plan_digest`, `member_preview_digest` |
| Selection witness (v2 checkpoint only) | `claim_digest`, `generation`, `position`, `tested_oid`, `tested_tree` |
| Qualification | `claim_digest`, `generation`, `position`, `landing_ref`, `base`, `head`, `tested_oid`, `tested_parents`, `plan_digest`, `checks` (one `{check_id, definition_digest, producer, run_id, job_id, attempt, conclusion}` per obligation) |
| Member authorization | `claim_digest`, `generation`, `position`, `candidate`, `member_preview_digest`, `qualification_digest`, `intent_digest` |
| Resolution | `claim_digest`, `generation`, `position`, `outcome`, `tip`, `authorization_digest`, `reason` |

**Text Equivalent:** One checkpoint binds an ordered list and its markers.
For v2 each selected position has one selection witness and one retained
candidate, which can be observed many times. Each authorized attempt binds
one qualification and one proposed intent.
Resolutions retain the authorization digest for `landed`, `not_issued` or `not_applied`;
use null only for a pre-effect `failed` or `invalidated` close, with a
bounded reason code. The last landed position closes a successful claim.
Lifecycle owns these schema and compatibility rules; change them with the
restart protocol.

Use the existing canonical SHA-256 digest and strict owner-only persistence.
Limit each record to 1 MiB, require 1–512 checks and at most 512 bytes per
non-path string; local absolute paths are bounded to 4096 bytes. Require
full repository-format OIDs, canonical refs, positive integer generations,
run/job IDs and attempts, and zero-based nonnegative counts and positions
within the corresponding lists. Bound integers to 2^53−1. Reject duplicate
keys, extra fields, invalid links and unsupported versions before effect.

Under the existing batch lock, reserve the full set of refs before exposing
the claim. Use atomic exclusive admission across batch IDs in deterministic
ref order, independent of landing order. Persist enough preparation identity
to reconcile interrupted acquisition and release. No member can run against
a partial set. A marker without a verified claim blocks competing owners;
only the owning recovery path under lock may finish or unwind a proven
pre-effect reservation. Never steal by age, change of head or process exit.
Reject unsafe, corrupt, oversized, duplicate, unknown-version or inconsistent
records without replacing them. Preserve existing preview, origin, clean
worktree, source lineage, Graphify and publication guards.

### Candidate retention across polls

**Which commit can a later invocation land?** Repeating a detached merge
can change its timestamp and object ID even when the tree and parents match.
For a v2 checkpoint, keep the original commit **X** reachable until the
disposable repository is retired. A stored object ID alone cannot protect
the commit from Git pruning.

1. Under the batch lock settle outstanding effects first. With no gate,
   return `unavailable` before selecting anything. Check ownership, policy,
   plan, source eligibility, reference base, verified tip and Graphify
   admission. A failed fetch without confirmed drift returns
   `unavailable / fetch_failed`; preserve any existing selection. An origin
   remote that cannot be read is the same outage for either checkpoint
   version: nothing is closed, every land answer carries the member
   position as that answer does, read while the batch lock is still held so
   that no later landing can change it, and status reports `unavailable`.
   For a closed claim that position is the cursor past the last member, as
   the closed state answer gives, and it names no waiting member. A v1
   sealed recovery without an origin is outside this rule and still
   exits with an error.
2. Key the selection by checkpoint digest and zero-based position. On first
   selection only, build the one-member merge. In this durable order, write
   the immutable selection witness under the batch claim's
   `selections/<claim_digest>/<position>.json`, then the candidate under
   `candidates/<claim_digest>/<position>.json`, then create the direct local
   ref `refs/dbsctr/batch-candidates/<claim_digest>/<position>` at X only if
   absent. Read all three back before the first observation. None of these
   operations moves the landing ref. Never publish the retention ref.
3. Verify the witness, the record and the ref against the checkpoint,
   current member, one-member preview digest and predecessor. Require the
   exact direct ref target X: a commit whose raw bytes hash to X in the
   repository's object format, with the recorded tree and ordered parents
   `[predecessor, head]`, and no Git replacement object for it. Trial merges,
   these checks, the ref writer and recovery all use one raw Git view that
   ignores replacement objects and runs no automatic maintenance, which
   could rewrite the storage about to be inspected. Accept only owner-held
   regular storage for the ref: no symlink, directory or extra link at its
   loose path, no world write and no foreign owner or group, and an
   unshared `packed-refs`. Git's own mode for a new ref, 0666 less the
   caller's umask, is valid, so group write for the owner's own group
   never holds a poll. A partial or disagreeing set,
   including interruption between writes, conflicting or unsafe state, or a
   missing object holds custody for investigation. Evidence of a prior
   selection is any surviving part, a candidate or selection directory that
   already exists when a generation's first position is selected, or a
   qualification or authorization at that position, settled or not; a store
   that cannot be listed is never empty, and this holds for every store:
   claim records and checkpoints, exclusive markers, and the batch records
   the readiness view reads. Do not replace a survivor or
   rebuild over such evidence.
4. Pass the existing binding and plan to the injected gate once per call.
   Return `waiting` or `unavailable` promptly when evidence is pending,
   stale or unreadable. Release the lock between calls; retain X and all
   markers. Reopen the same pair on retry or restart. Keep the gate payload
   unchanged: tree and preview are local checks. A different policy or plan
   cannot use X; refuse the mismatch without rebinding the frozen claim.
5. Recheck custody, drift and the selected pair after a decisive reply,
   before recording a failure or authorizing a write. Resolve an outstanding
   intent against the selection for its **authorized position**, even if
   the batch record already advanced. A retained object never substitutes
   for current evidence, a new authorization or a matching drain seal.
   Check again immediately before publishing the intent, and create it
   without replacing any existing file.

Every landed position keeps its complete set for exactly the merge that
landed: each call verifies all earlier positions before the current one,
and an unexposed generation with any trace at any position keeps its
markers.

The fixture retains at most one selection per evaluated position per
generation, including after closure. A later generation cannot adopt an
old selection. On rollback preserve the records and refs for a compatible
reader. The
validation owner decides whether executions can be reused under #453;
this contract requires a fresh decision for X and works with reuse disabled.

### Member transitions and restart

**When may the next member run?** Recheck the owner, generation, complete
membership and heads, eligibility, policy, expected tip and actual Git
parents before authorizing an effect. First require a clean detached trial
of the **entire** ordered composition at O; conflict refuses the claim before
A can land. This checks compatibility, not speculative CI. The whole-list
Git input digest pins the order; it cannot stand in for the digest of a
one-member apply. Build that preview
from the original reference base, current verified tip and just the current
source. Retain and apply the tested object itself, never a regenerated merge
with merely the same tree. Never infer a claimed landing from ancestry
alone (`recover_batch_merges`) or advance the whole suffix.

Keep both Git preview digests compatible with `batch_preview_digest`.
Under the batch lock, prepare the exact old/new intent including its nonce
in memory. Persist and sync **qualification → authorization with that intent
digest → pending intent**, in that order. Only then invoke the lock-holding
ref writer. Recovery requires the matching authorization as well as the
intent and drain seal. Persist the verified batch result and resolution
before clearing pending evidence. A crash between steps must leave enough
proof to finish bookkeeping without dispatching another writer.

| Given | When | Then |
|---|---|---|
| A and B ready at O | One coordinator freezes `[A,B]` | Persist exactly that order and generation. Reject edits, duplicate or competing claims, stale writers and attempts to bypass custody with manual apply. |
| The claim is open | C arrives or its notification repeats | C waits once for the next claim, including across restart. A and B retain their positions. |
| A's candidate X is retained | The gate returns pending or the caller exits during observation | The next call asks about X again. No qualification, authorization, intent or landing follows from the incomplete observation. B has no candidate yet. |
| A is waiting on X | A reply names Y with the same tree and parents | Wait for X. Keep the original pair and landing tip unchanged. |
| X is retained | Both halves are replaced with an equivalent Y, other bytes are stored under X's name, or a replacement object exists for X | Hold with custody unchanged: the witness still names X, the raw bytes do not hash to X, or the replacement is refused. Nothing is rebuilt. |
| Authorization is durable but the intent was never published | Under lock, the old batch and tip are unchanged, with no pending intent, seal, result or other sign of issuance | Record `not_issued` once. A fresh attempt needs a fresh authorization. Contradictory or missing custody holds for investigation. |
| A is next | The gate verifies the exact no-ff merge T1 with parents `[O, headA]` | Persist the reservation and pending intent before invoking the writer once. Fast-forward the owned landing ref only. Verify T1 and the recorded prefix before advancing. |
| A's response was lost | Restart finds the exact sealed intent and T1 | Reconcile the old record (`reconciled`) or confirm the new one (`already_committed`). Recover the same cursor once, including a crash between record replacement and cursor acknowledgement. Do not invoke the writer again. |
| The matching seal proves exit | The old record and old tip still match | Record `not_applied`; recovery issues no write to the ref. Require a fresh preview, gate and reservation before any later apply. For v2 revalidate the preview against X; never replace X with a new trial. |
| An intent exists | Authorization, seal, intent, owner, worktree, prefix or tip cannot be reconciled | Retain the claim, markers and pending evidence. No replay, next member, finalization, publication, cleanup or takeover. Neither an unchanged ref nor a matching tip without drainage proves the result. |
| A is verified at T1 | B has green evidence at O, a stale attempt or another untrusted binding | Retain B's candidate at T1 for v2. Leave the batch record and landing ref unchanged. Pending or missing evidence also waits. Require new evidence on T1 for the original head. |
| B qualifies on T1 | The verified merge T2 has parents `[T1, headB]` | Record B once, close the claim and release its markers after settlement. A fresh preview and generation on the **same owned ref** can select C at T2. Do not create a new batch from the protected base. |
| B has a confirmed current failure or conflict | A has landed and no effect remains uncertain | Close with the failure, retain A, return B to its original task and leave C and other unlanded work eligible for fresh selection. No silent skip or compensation. |
| A member changes, the reference base drifts or an outsider advances the landing ref | An owner attempts to continue | Invalidate the claim. Reconcile outstanding effects first. Require a fresh selection and checkpoint; never reinterpret an outside advance as an owned result. |

**Text Equivalent:** At O only A may land. Waiting preserves its exact
candidate without advancing the cursor. A verified T1, even after a lost
reply, is the only next base for B. Uncertainty holds everyone in the claim;
stale checks wait without spending a repair. A terminal failure retains the
proven prefix. Late arrivals require a new claim. The lifecycle maintainer
updates these transitions and the acceptance cases together when recovery,
evidence or ownership changes.

### Limits of the proof

Use an internal, explicitly injected offline gate in a disposable repository
with a local fixture origin. Absent or unqualified input returns unavailable
before admitting work or touching a provider. No flag, environment variable,
policy, session message or ordinary `batch-integrate` invocation enables
automatic landing. Preserve unclaimed batch behavior, including historical
records and `--recover-local`. Refuse `--manual` and incompatible writers
on claimed state. On disable retain unresolved custody
for a compatible reader. Do not reset, delete branches, cancel CI or change
permissions, protections, triggers, checks or delivery strategy.

Block finalization and publication while a generation is open or any intent
or effect remains unsettled. After closure the only potential delivery path
is ordinary operator-confirmed batch publication, subject to fresh source,
base, Graphify and DVC guards. Closure itself grants nothing. The disposable
fixture tests that boundary without publishing; its injected evidence can
never qualify real delivery.

A local marker excludes cooperating writers in **one clone** only. Isolate
the fixture from publication, repair and refresh. Any later overlapping use
requires mutual exclusion at freeze **and** each writer's existing reservation
boundary, including hosted refresh, or proven disjoint ref domains. Missing
visibility blocks overlap. `batch_claim_freeze` and its release helpers are the
shared claim API only: this tree contains no production freeze caller (separate
slice), and the API is not production wiring. Target-turn publication and repair
entry points must claim through the shared ledger as specified in D1–D10 of the
runtime adapter reconciliation contract. Real local candidates require a
qualified producer for the actual local object. A fixture double or hosted green
on another base does not qualify it. Local merges prove neither hosted native
delivery correspondence nor protected inclusion.

Keep automatic live landing off. The [GitHub pilot](../../../initiatives/dbsctr-auto-forge-parity/README.md#personal-github-pilot)
and [Forgejo guard](../../../initiatives/dbsctr-auto-forge-parity/INITIATIVE-AUTO.md#forgejo-first-qualification)
each own proof that the provider rejects a base move **across the actual
landing request** with required checks and protections intact. GitHub's
synchronous and asynchronous head pins and a last-second base read do not
establish that property. There is no bypass or alternate merger.

## Native qualification and merge guards

| Evidence / trust boundary | Required guard |
|---|---|
| Coordinator code | Pinned reviewed default-branch core/workflow and compatible policy; never checkout, import or execute PR/control-branch code |
| Requester | Verified native actor and enrolled policy scope; request JSON, labels, roles or Git author strings alone authenticate nothing |
| Source | Current same-repository PR head and SourceSeries authority; changed content invalidates qualification |
| Candidate | Actual tested object and ordered parents bind current base/head; names, branch labels and tree similarity alone are insufficient; candidate tested OID/tree/parents are also durably recorded in the control ledger before merge for post-merge proof without relying on the provider test-merge ref |
| Required checks | Complete current native check/security plan, actual check App/provider, workflow/job/run/attempt and successful applicable outcomes |
| Code scanning | Current required analysis categories/configuration and actual native analysis receipts for the candidate's accepted ref/SHA binding, not merely a green workflow or aggregate |
| Merge request | Exact head guard plus native strict current-base enforcement across the request; preflight reads repository merge settings and fails closed when merge-commit merging is disabled; immediate rereads and local fencing alone do not close the base race |
| Native outcome | Query uncertain results read-only; HTTP 401, 403, 404, 405, 409 and 422 and a disabled merge method are definite no-effect refusals; reconcile returns `NoEffect` only for definite proof and otherwise stays ambiguous; never retry an unknown mutation; verify actual merge strategy, exact ordered parents, tree equality using recorded candidate facts and the landed merge commit, destination ancestry/inclusion and source introduction before declaring delivery |

Preserve every existing CI trigger and its event applicability. V1 may request
only independently authorized native branch synchronization or CI continuation;
it does not add force-full shortcuts, skip workflows or convert stale passes.
A credential must be qualified to cause the required native checks on changed
candidates; automation-token event suppression cannot be treated as successful CI.
Unknown/missing/skipped/neutral/canceled/failed required evidence never passes.
A missing category after a security-configuration change remains uncovered.

Normal and admin modes use the same engine and every qualification guard.
The selected `target-turn` strategy is an ordinary merge commit
(`merge_method: "merge"`) with ordered parents `[base, head]`; the provider
must refuse a concurrent base movement at submission, and completion
accounting verifies the exact tested tree equals the merged tree
(`tree(merge_commit) == tree(tested_pr)`) plus the configured main push checks.
After PR #524 (`1ffc0a81`) the single required PR check is `test (3.14)` from
app `15368`; the four legacy partition contexts and `push: [main]` test
workflow are retired and no redundant post-merge full-suite rerun is required
for the same tested tree. Rebase-shaped single-parent landing commits and
squash are refused by this ordinary merge route. Historical rebase-shaped
delivery decoding remains available for previously recorded deliveries.
Admin mode requires exact-repository policy and the enrolled human's existing
review exception, as permitted by current native protections. It is not a CI,
security, freshness or global protection waiver. Missing native enforcement
blocks even when the merge command accepts an administrator flag.

When the worker lacks the qualified credential, record awaiting-operator.
The operator may resume the same active candidate/slot with the same core,
fresh reads and native guards only after competing mutation authority is resolved.
Do not suggest a separate direct merge command as a second route. If this requires
an online operator, report degraded offline delivery honestly; no stored policy
or source test proves that a sleeping machine can supply the needed credential.
Credential enrollment, storage and revocation require separate runtime approval.

### Ordinary merge commit and post-merge completion

| Given | When | Then |
|---|---|---|
| A qualified ordinary merge candidate | Native preflight runs | Require and read repository merge settings; fail closed before submission when merge-commit merging is disabled, absent or inconsistent with enrollment. Submit `merge_method: "merge"` for the exact authorized `candidate.head` only. Require the current default-branch ref head and the observed PR base to both equal `candidate.base`, `mergeStateStatus == "CLEAN"`, the required `test (3.14)` check from app `15368` with its current qualified producer, run, job and attempt, and `observe_policy()` success. Detect a native merge queue or unsupported merge policy and fail closed before any submission. |
| A native merge request is submitted | The response status is 401, 403, 404, 405, 409 or 422, or the merge method is disabled | Return `NativeRejection` with definite no-effect semantics. Retain the rejection proof, release any matching pre-effect claim, and do not retry the same merge request. |
| A native merge request is submitted | The response or outcome is unknown | Return `Ambiguous`; reconcile the exact PR, head, base and native merge state read-only before any later action. Never submit a second merge request. Reconciliation returns `NoEffect` only for a recorded definite no-effect refusal or other authoritative proof the mutation was not applied; mere silence, timeout or an open unmerged PR without such proof stays ambiguous. |
| The native merge reports `merged is true` | Merge-commit proof is verified | Require the response SHA to equal the observed native merge OID, ordered parents exactly `(candidate.base, candidate.head)`, `tree(merge_oid) == candidate.tree` against the durably recorded candidate tested facts, default-branch ancestry/inclusion and PR introduction attribution. Verify the landed merge commit from fetched projection/source objects; optionally cross-check the tested object only when locally present and refuse any contradiction; never require or fetch the provider test-merge ref after merge. A base move, parent or tree mismatch, extra parent, or rebase-shaped commit fails closed. Historical rebase-shaped delivery decoding remains available for prior records only. |
| A verified native merge is recorded | Post-merge accounting completes | Enforce the order: reserve/CAS, native merge, verify parents/tree/base-race/inclusion, durable `record_delivery` CAS settling the reservation, releasing the slot and marking the ticket `DELIVERED`, archive the terminal ticket, observe configured main push checks through the real `GitHub` `observe_push_checks` on the exact merge commit (Semgrep, CodeQL and dependency checks; no retired `push: main` test rerun), then write the immutable local outcome/completion receipt through `record_completion`. `validate_merge_completion` accepts the coordinator route only with an observed push-check digest bound to the delivery and merge commit. |
| A delivered ticket has pending push checks | A later controller or Initiative tick runs | Re-enter completion accounting for the delivered ticket instead of returning early at the terminal state; re-observe the configured main push checks read-only, wait while pending, and write the completion receipt once when all are successful. Never repeat delivery recording or merge. |
| A required main push check completes with failure or cancellation | Post-merge accounting observes it | Record durable failure evidence bound to the delivery and merge commit with no successful completion receipt, report failure, and do not retry the merge or convert the failed result to success. Original-task or operator reconciliation is required. |
| A new enrollment or new delivery is created | Strategy or merge proof is evaluated | New enrollment and delivery are merge-only: absent or rebase strategy is refused, delivery planning emits merge, and a new delivery refuses rebase or single-parent rebase shape. Historical rebase-shaped delivery decoding remains available for prior records only. |
| A durable delivery-record append acknowledgement is lost | Recovery runs | Reconcile the same native merge read-only and record the delivery once; never issue a second merge or replay the native request. |
| An immutable completion write acknowledgement is lost | Recovery runs | Retry completion only; never repeat delivery recording, native merging or side-effecting proof operations. |

Historical rebase-shaped delivery decoding remains available for previously
recorded deliveries and is never accepted as new proof by this ordinary merge
route. The configured main push checks are observed through the real adapter
after delivery recording and terminal archival, and pending observation is
revisited by later ticks. After #524 the single required PR check remains
`test (3.14)` app `15368`; no redundant post-merge full-suite rerun is needed.
The source still lacks the production push-check observer/receipt writer,
revisit path, repository merge-settings preflight, 405 no-effect mapping and
`NoEffect` reconciliation described above; those are required D3–D6 contracts,
not current behavior.

## SourceSeries, repairs and completion

The lifecycle hook produces the versioned public-safe SourceSeries descriptor
from its actual private authority. The remote worker does not parse Cycle Records
or accept arbitrary caller JSON as proof of formal gate success. Original Gate
Commits, their evidence and their order remain immutable. Record authorized
base-sync merges and empty CI-trigger wrappers separately; never add them as
invented Gate Commits or lose the original-to-landed attribution requirement.

Code-changing repairs return to the original authorized task through its existing
qualified feedback route. Logs are untrusted diagnostics, not instructions or
new write authority. Do not create another agent/session, repeatedly execute
unchanged failures, reset repair accounting or invent a universal three-repair
cap. Existing supervised repair approvals/budgets still apply unless an explicit
qualified amendment changes that authority; for the shared ledger the obligation
repair ceiling is derived from the reviewed grant `repair_limit` (zero or one),
explicit zero refuses every repair reservation, and local per-fingerprint
`ci-repair` consults the bound ceiling when an enrolled obligation exists while
remaining local accounting, not cross-clone authority (D10). Material
semantic/scope/risk choices return to the operator for that ticket, while
unrelated work remains eligible.

A remote delivery receipt records actual forge outcome and source correspondence;
it waits for the original retained checkout's supported custody/completion route.
It cannot reopen a closed cycle, hand-edit opaque state, fabricate a helper v2
receipt or authorize branch/worktree deletion. Keep original source reachable
until existing preservation and separately qualified retirement guards are met.
Native delivery may be verified while local lifecycle reconciliation is pending.

## Qualification, rollout and acceptance

Source, Deploy and Operate are separate claims. First deliver the new core and
entrypoint under the existing Initiative. Later hook/receipt integration preserves
other active shared-helper work. Install compatible code/policy and precreate the
control branch only through approved activation. Qualify credentials, native
protections, scheduled recovery, disable/rollback and original-task feedback
before enabling either repository. No existing shadow enrollment enables this.

| Acceptance case | Required evidence |
|---|---|
| Twelve ready tasks | Concurrent coding/CI; one final candidate slot and no final-merge-only locking claim |
| Client/dispatch lost | Durable requested work survives; no queued acknowledgment before admission or loss through pending-run replacement |
| Two writers / stale tip | Exactly one CAS transition wins; loser rereads without force or overwrite |
| Disabled/missing control state | No automatic enablement, branch creation or silent reinitialization |
| Restart/timeout/late actor | Slot and mutation reservation survive; no age-based takeover or overlapping unknown mutator |
| Outside merge or changed head | Qualification invalidates; native base guard prevents stale delivery across the request |
| Changed CodeQL requirements | Missing current category blocks despite earlier green checks |
| Wrong App/attempt/policy or forged descriptor | No admission/pass; native and lifecycle authority remain distinct |
| Failed ticket / unavailable task | Original failure and repair ownership retained; unrelated tickets continue |
| Base-sync/empty wrappers and ordinary merge | All original phase attribution verified; wrappers accounted separately without forged gate/state changes; new enrollment/delivery merge-only and refuses rebase while historical decode stays readable |
| Credential absent / operator resume | Same slot/core and fresh guards; degraded offline capability explicit |
| Merge timeout / lost response | Read-only outcome reconciliation precedes retry; no guessed duplicate merge; reconcile returns `NoEffect` only for recorded definite no-effect proof and remains ambiguous otherwise |
| Merge settings disabled or HTTP 405 | Preflight or response is a definite no-effect refusal before submission, claim released on definite pre-effect refusal, no retry and no stranded uncertain loop |
| Post-merge tested-tree proof | Candidate tested OID/tree/parents durably recorded before merge; post-merge proof uses landed merge commit and source/projection objects, optionally cross-checks locally present tested object, and never relies on the provider test-merge ref |
| Push-check completion | Real `GitHub` observes configured main push checks on merge commit and writes receipt through `record_completion`; coordinator completion requires observed push-check digest; pending completion is revisited by later ticks; failed required check records durable failure without successful receipt or automatic success retry |
| Shared exclusion entry points and authority | Shared exclusion protects enrolled coordinator tasks (refresh/merge reservations and repair-ref claims), enrolled publication through the enrolled ledger client, and the freeze claim API; no production freeze caller is claimed; owner digest binds enrollment/grant authority; definite pre-effect refusal releases claim, uncertainty retains, no elapsed-time release. Ordinary local `final-push` of an unenrolled cycle is exempt: local-only custody, no shared claim, no new credential, explicitly a known threat-model gap; a claim-only publication credential remains a later GitHub pilot G2 qualification outside A3 |
| Tracked turn and repair ceiling | Refresh/merge reservations enforce open turn bound to current base and head; one renewal, fresh turn on base movement, expired hold not revived, replayable ledger path; obligation ceiling derived from grant repair limit, explicit zero refused, local `ci-repair` consults bound ceiling |
| Ledger limits / corrupt state | Bounded refusal preserving accepted work; no history deletion or zero initialization |
| Source-only delivery / rollback | No enrollment, CI-trigger change, cleanup, Dagger authority or runtime activation claimed |
| Target-turn source verification | Tests use production `GitHub` adapter and production construction sites with exact guard/reason and zero-effect assertions; base-to-HEAD `ty` comparison over changed source/test files has zero new diagnostics without suppression |

## Visual Evidence

### Risks and evidence plan

Remaining qualification risks are native actor/protection visibility, credential
scope and event suppression, control-branch tampering, stale external mutators,
source-wrapper correspondence, bounded state growth and unavailable task delivery.
A cooperative integration owner cannot prevent unenrolled actors or freeze a
changing security policy. Native enforcement and honest unavailability remain
required. V1 does not promise throughput gains before comparable measurements.

| Visual concern | Decision and canonical source |
|---|---|
| Boundary | required: ownership table and local custody limits |
| Interaction | required: proposed interfaces and ordered member transitions |
| State | required: candidate slot and local restart transition tables |
| Data/trust | required: native qualification and local evidence transfer tables |
| Schema | required: durable ledger bounds, CAS ordering and local claim relationships |
| Dependency/deployment | required: separate source, local producer and native qualification steps |
| Quantitative | not_applicable: no measured speedup or capacity projection |

**Text Equivalent:** A trusted client durably requests integration. The shared
core admits eligible work, assigns one repository/default-branch candidate slot,
and observes existing native CI. Fresh policy, producer, candidate and native
base guards permit one reserved ordinary merge request with ordered parents
`[base, head]`; new enrollment and delivery are merge-only and historical rebase
decoding remains read-only for prior records. Preflight reads repository merge
settings and fails closed on a disabled method; HTTP 405 and other definite
refusals are no-effect and reconcile has a no-effect path only for definite
proof. A concurrent base move is refused by the provider. Before merge the
controller durably records candidate tested OID/tree/parents; after merge it
proves the landed merge commit and source correspondence without requiring the
provider test-merge ref, optionally cross-checking a locally present tested
object. Completion accounting uses the observed merge commit and required
`test (3.14)` app `15368`, observes configured main push checks through the real
adapter after delivery recording and archival, revisits pending checks on later
ticks, writes the receipt only with an observed push-check digest bound to the
delivery, and records a failed push check without a successful receipt or
automatic success retry; no redundant post-merge full-suite rerun is required.
Shared exclusion claims bind the enrollment and grant authority; enrolled
coordinator tasks, enrolled publication through the enrolled ledger client and
the freeze claim API use the shared ledger while the freeze API has no
production caller in this tree; definite pre-effect refusal releases a claim
and uncertainty retains it without elapsed-time release. Ordinary local
`final-push` of an unenrolled cycle is exempt with local-only custody, needs no
new credential and is explicitly a known gap in the threat model; a claim-only
publication credential remains a later GitHub pilot G2 qualification outside
A3. Tracked turns are enforced at reservations and replay,
with one renewal and a fresh turn after base movement; repair ceilings come from
the grant repair limit and explicit zero is refused, with local `ci-repair`
consulting the bound ceiling without cross-clone authority. Verified outcomes
release the slot; uncertainty retains custody, and original tasks retain repairs
and local receipt reconciliation. Owner: lifecycle maintainer with
distribution/CI/control-plane owners at their existing boundaries. Update the
tables and this text together when authority, persistence, state transitions,
runtime or evidence changes.

## Offline core source foundation

The [source contract](integration-coordinator-core.md) owns the independent core's
concrete records, pure transitions, complete append construction, offline command
surface and outcome-capacity safeguards. This source foundation preserves every
authority/activation boundary above. It is not a live integration coordinator or
an installed lifecycle receipt consumer.
