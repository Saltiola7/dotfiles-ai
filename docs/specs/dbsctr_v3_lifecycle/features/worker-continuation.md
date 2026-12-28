# Worker continuation

## Domain

Lifecycle owns the private grant, execution journal, Cycle Record and
publication. OpenCode owns the top-level session, inbox and consumed user
message. GitHub owns the feature ref, pull request and protected ledger.
The [worker execution contract](../../../initiatives/native-slice-builders/WORKER-EXECUTION.md)
defines release conditions, route selection and the Linux qualification
boundary. The [integration coordinator](integration-coordinator.md) alone
owns protected target order. An assignment is one activation of one slice
in one grant. A claim records intent before an effect; it is neither proof
of success nor permission to repeat the effect.

A wave is the closed set displayed at one interactive decision, including
waiting members. One grant covers that wave; a different wave requires a
new decision. The operator owns that decision; the native qualification
owner attests service capacity and local resource limits. The admission
owner counts every unresolved reservation against the smaller limit. A
result is a verified observation tied to one assignment. Launch, consumption,
worker outcome and protected inclusion are separate facts.

## Behavior

| Given | When | Then |
| --- | --- | --- |
| Two reviewed, independent assignments and a consumer | The originating conversation closes | Subsequent controller ticks can progress both producers. Only reverified protected inclusion releases the consumer. |
| An ordinary `BEGIN` or retained Discovery approval | A second writer would overlap | Require the [exact wave decision](../../../initiatives/dbsctr-moving-base/COORDINATION.md#which-decision-permits-a-second-writer) and native command permission. Without them, preserve supervised sequential execution and make no parallel claim. |
| A qualified wave at its limit | A third member becomes eligible or a concurrent tick races admission | Wait before checkout refresh or reservation. Recheck occupancy under the shared admission lock. Never count an unresolved worker as free. |
| A saved permission, chat approval or redirected confirmation | A new wave is requested | Leave its workers unclaimed. Offer a supervised single worker. |
| An exact registration or reusable Discovery decision | An enrolled operator selects a wave | Display each launch and a separate protected delivery decision. Reject a missing launch, changed scope or unqualified service before starting a worker. |
| A pending release has no exact consumption proof | Another member is ready | Keep the reservation. Read issued effects before permitting new ones. A missing coordinator still gives `coordinator_missing` and exit 3 from Swarm home. |
| An effect in a wave is ambiguous | A controller reconnects | Read the original claims first. Suppress new effects in the affected wave, including sibling publication. Keep exact readback available; separately authorized independent work still requires proven exclusion. |
| The same terminal result arrives twice or conflicts with an earlier one | The controller reconciles the assignment | Persist one result under its original identity. Return it on exact replay. Hold on conflict and retain both observations. |
| Shared paths, a shared resource, duplicate checkout or no ownership proof | The controller checks admission | Reject conflicting claims. Without the new proof, keep the existing serial route. |
| A parked assignment or consumed message | The native response is lost and two controllers reconnect | Read the reserved identity; only its matching evidence advances the cursor once. Missing evidence holds the claim. |
| A feature ref exists and PR creation timed out | The next listing is empty | Retain both claims and inspect again. Never publish a replacement. |
| A changed preference or restarted service | A controller reopens custody | Preserve the reviewed delivery choice. Requalify the connection, exact route, installed code, actor, target and enrollment before new effects. |
| An expired legacy grant, inactive wave proof or revoked grant | A sibling route disappears or CI becomes green | Observe retained effects independently. Do not launch, publish, qualify a new candidate, merge or spend a repair. |
| A draft wave is explicitly revoked | An operator wants to supervise a member separately | Require the original interactive confirmation and intact, anchored, empty append-only journals proving that member was never claimed. Require separate approval and a new cycle ID. Revocation alone never frees an uncertain or issued claim. |
| One worker remains outstanding | Another grant requests a disjoint worker, even on another target branch | Hold the second before refreshing its checkout or reserving a session. Separate grants cannot supply permission for parallel execution. |
| A completed draft's checkout was retired | An unrelated assignment needs the slot | Recheck the retained registration and exact native PR from common custody. Release the slot only on a match, without recreating the checkout. |
| Auto retains an exact terminal push-check failure | An unrelated assignment needs the slot | Free implementation capacity only if no publication or repair remains outstanding. Keep the failure visible and dependent launches blocked. Hold on contradictory evidence. |
| A publication is waiting for merge | Another PR points at the same head | Refuse a substituted PR in the Cycle Record, outbox or verified outcome. Leave the original publication pending. |
| A merge was verified directly before Final Push froze a publication | The operator retries `complete-external --cycle-id` | Reverify the existing external receipt without creating a snapshot or changing the original result. |

## Interfaces and custody

`initiative-auto start` reviews a private recipe. The optional GitHub
schema 6 form extends the GitHub recipe with `workers`, keyed exactly like
`slices`. Each entry has the draft claim fields `agent`, `model`, `variant`,
`write_set` and `shared_resources`. The recipe digest binds the graph.
Include generated files and imported documents in ownership. Reject path
aliases, ancestor overlaps and duplicate resources. The prepared checkout,
branch and cycle are distinct per worker. Existing recipe digests and grant
limits retain their meaning. A recipe alone never grants launch permission.

### Admission and assignment evidence

Use `--wave-limit N` on both `draft-worker-batch preview` and `accept`,
or on `initiative-auto start` with a GitHub worker recipe. Select 2–64
members and a limit from two through the selected population. Omitting
the option retains the original supervised serial routes. The draft operator
enters `ACCEPT <digest>` after reviewing the graph. Auto additionally requires
each ordinary `BEGIN <cycle> <digest>` or `--discovery-approval <digest>`
verified through fresh ordinary preflights, followed by the distinct
`START <initiative> <digest>` for managed registration and delivery.
No ordinary Cycle Record is created by that review. Recheck each member
before managed Begin. An incompatible enrollment or stale exact `BEGIN`
launch requires a new review. A stale exact `BEGIN` must not move shared
tracking or the checkout. Retained Discovery approval can continue after
unrelated base movement only if a fresh preflight still matches the reviewed
member. Check occupancy under the shared admission lock and durably reserve
the worker before refreshing its checkout. Under the registration lock,
verify the original clean checkout, branch, tip, configured upstream and
absence of an active cycle. For each refresh issue check, read the native
location first, then the remote base and feature refs. Require the reserved
base tip and an unpublished feature branch, then recheck local checkout
state, the original reservation and authority. Record the refresh claim
before copying objects or fast-forwarding; repeat the checks before copying
from a temporary object store and again before the fast-forward. The local
remote-tracking ref may be stale. An authorized refresh must leave reviewed
inputs, shared tracking refs and `FETCH_HEAD` untouched. Old approval formats
cannot grant overlap.

The private `initiative-native-qualification.json` version 2 extends the
existing service witness with `project`, `common_digest` (canonical
common Git directory), `native_capacity`, `resource_limit`, `valid_from`
and `valid_until`. The qualification owner supplies measured capacity,
resource allocation and the evidence digest. Neither CLI accepts these
facts from a launch caller. Require current service, version, PID, project,
code, active native command permission and a current proof interval. A
missing witness or changed subject blocks new effects.
The existing supervised single-worker draft needs no capacity file.

Grant schema 3 binds `wave` version 1, its origin, member launch digests,
optional retained Discovery digest, project, technical witness subject,
initial proof and all three limits to the original proposal. Its operations
are launch only for drafts and launch, admission and merge for Auto. The
worker recipe has no repair entitlement. Require the exact reviewed initial
technical proof through grant persistence. Persist the grant only after
recomputing the review within its acceptance window. Reopen it by digest.
Keep the existing dispatch cursor; retain versioned outcomes and conflicting
evidence in the same SQLite journal.
An exact replay returns the original result. A contradiction holds the
wave. Preserve old journals for observation without an implicit upgrade.

Legacy grants expire at `expires_at`. For schema 3, that timestamp also
caps the initial proof's use, while the exact operator decision is retained.
Only after the grant is persisted can the independent qualification owner
supply replacement proof. It must be current, with a new evidence digest and
both validity endpoints later than the initial proof's. The subject,
including service identity,
project, repository custody and installed code, and every approved limit
must match exactly. The controller and workers cannot renew their own proof.
Renewal leaves the grant and journal unchanged, cannot replace active native
permission or bypass revocation, and does not authorize another wave.

For `managed-run` use an explicit version in the existing private grant
and execution journal. Old approvals keep their original limits. Unknown
versions, absent capability, changed scope or mixed generations cannot
start workers. Roll out the CLI and coordinator together from the same
generation for managed writes. Standalone registration without prior
managed custody remains supported. Keep observation of original effects
available.

| Binding | Scope and validation |
| --- | --- |
| Consent for one wave | Bind the displayed members and dependencies, launch origins, plans and imports, operator, controller, service and project, qualified routes, repository and target, delivery ceiling, mode, concurrency and initial technical proof to the reviewed digest. Recompute before acceptance. No rights flow from a recipe, session title or preference. |
| Admission | Under the existing common reservation lock check the proven capacity, approved limit and available resources. Use the smallest limit. Count reserved, active and uncertain assignments once across ticks. Require exclusive cycle, canonical checkout, branch, path and resource claims before even a preflight fast-forward. Never combine grants for capacity. |
| Request and result | Bind grant, wave, slice, activation, native session, reserved message ID, producer and candidate or cycle. Save each claim before issuing its effect. Recheck the grant and route immediately before issue. Accept a terminal result once under the same binding and retain its evidence reference. |

**Text Equivalent.** One wave can admit several disjoint workers within a
verified limit. Read-only observation needs no fresh launch approval. A
disappearing inbox entry, a cancelled prompt, `release_accepted` or
`dispatched` cannot settle an assignment. A verified draft publication,
verified protected delivery or attributable final stop/failure is a
distinct outcome. A temporary hold is pending. A stop cannot release a
dependency or clear an uncertain effect. Release claims only after the
original owner verifies settlement. Keep event retention, readiness and
observed useful overlap separate.

At review and before issue, match the session's `providerID` and `id`
to one enabled native route and require the exact variant on that route.
An upstream `modelID` can be shared by several routes. A sibling route
cannot supply a missing variant or stand in for a disabled selection.
For both Auto and draft waves, call `GET /api/location` with
`location[directory]` set to the reviewed worker checkout at acceptance, at
reservation and as the final remote read before native session creation.
Require the exact returned directory and `project.id` at each check. Check
active native permission remotely before the final location GET. After it
returns, verify the canonical checkout and Git worktree identity, reviewed
branch and prepared tip, upstream and repository binding, clean worktree and
index, and availability for the reviewed cycle before submitting create.
Require the exact reviewed `projectID` in the session create response and in
an independent readback of that session, along with the other reviewed
bindings.
Read the GitHub actor from the authenticated `user` JSON object. After the
last remote read, including the final location GET before create, recheck the
local grant, technical proof, durable claim and applicable deadline under the
effect lock immediately before issue. A late expiry or revocation holds the
write and leaves the claim available for observation.

At managed worker Begin, recheck the checkout identity, branch, upstream and
expected tip after authority reads and before each registration write. Require
a clean checkout except at the Discovery import commit, where the staged paths
and entries must match the approved import exactly.

If the checkout changes, stop before the next write, keep the reservation and
any existing claims, and preserve the checkout, index and recorded evidence.
Do not silently release the slot or automatically retry the effect. Read back
the original identities; reconcile any partial refresh or registration before
proceeding, and obtain fresh review if the approved launch no longer matches.
Remote reads, Git operations and native writes are separate calls. The local
locks coordinate participating writers; these checks cannot prevent a manual
or external change between the last check and the effect.

The 30-second wave Final Push deadline governs only the issue of new wave
publication effects. It does not bound reader or lock duration, native
timeouts, settlement of issued effects or child cleanup.
An uncertain or partial transfer keeps its claim pending until reconciled.
Reverify retained sibling outcomes against their original evidence before
relying on them to advance the wave. Keep the original Auto checkout
available for evidence while siblings are still publishing.

`initiative-auto resume` reopens the inode-bound journal; `status` projects
all selected slices. A bounded tick visits existing claims before admitting
eligible work. Registration changes process working directory, so tick
operations run serially even when the resulting workers run concurrently.
Draft acceptance and Auto reservation share the common Git directory's
worker inventory across target refs. Only disjoint workers in the same
authorized wave can share a slot. Protected ordering remains per target.
`draft-worker-batch build` reopens the original per-worker journals. A
launch-only grant stays draft-only, including without ordinary enrollment.
The controller never issues a substitute for a missing grant or journal.

## Visual Evidence

**What can advance after a lost response?** Lifecycle maintains this
transition table with the controller, writer and Final Push contracts.

| Durable state | Read from | Proof required before advancement |
| --- | --- | --- |
| `session_claimed` | Native session | Exact top-level identity, agent, directory and reviewed model route |
| `dispatch_claimed` | Session inbox and activity | One inactive queued item; exact session, message ID, user type, `payload.text` and metadata |
| `registration_claimed` | Private Cycle Record | Same activation, session, cycle and launch; assignment still parked |
| `release_claimed` / `release_accepted` | Inbox and `GET /api/session/{sessionID}/message/{messageID}` | After the item leaves the inbox, the exact GET binds the verified session. The consumed user message must match the reserved ID, top-level text and metadata. It need not repeat the session ID; a conflicting ID fails. |
| Worker Gate Commit | Git branch, HEAD and index; retained request and Cycle Record | On retry, verify the exact branch, prepared commit, tree, parents, request and Cycle Record intent. Do not rerun a committed Git effect. If staging is ambiguous or out of scope, or the index or HEAD has changed, hold and preserve the evidence without discarding work. Reconcile unresolved work before advancing. |
| `finalizing` | Feature ref and open PR | Separate immutable push and create claims; exact owned head, repository, branch, base, PR identity and reviewed draft state |
| Completed launch-only draft | Common Cycle Record, retained launch, publication and native PR | Match the registered checkout identity, repository, branches, head and PR even after promotion, merge or checkout retirement. Check the immutable PR claim for generations that issued it. This proves neither protected delivery nor follow-up authority. |
| `awaiting_merge` under Auto | Frozen publication and coordinator outbox | Match the recorded PR number, URL and draft state to the snapshot. Bind one ticket to its digest and repository/PR pair. Verify that same pair, delivered ticket, obligation and native inclusion, then complete the Cycle Record before reporting delivery. |
| Direct completion from `active` or `finalizing` | [External receipt](draft-merge-completion.md#operator-and-coordinator-interfaces) | Validate `external_completion` on read. It is separate from a frozen publication and its `merge_completion`; neither route can substitute for missing evidence on the other. |
| `dispatched` / `admitted` | Protected ledger and provider | Exact admission and verified delivery. Reconcile an issued repair from its bound result. |
| Final assignment result | Bound journal and the original provider or publication owner | Match the activation, grant, slice, cycle, session, message, writer and receipt. Record verified publication or delivery once. An exact terminal Auto push-check failure frees implementation capacity only with no outstanding publication or repair. Retain the failure, keep dependent launches blocked and hold contradictions. |

**Text Equivalent.** The service reserves each effect once and records its
observed result against the same assignment. Session activity, a missing
inbox item and a later message cannot stand in for consumption. One target
publication lock spans ref and PR observation through local completion.
Only verified delivery advances dependencies; a draft never does.

| Concern | Evidence |
| --- | --- |
| Boundary | required: Domain ownership |
| Interaction | required: recovery transition table |
| State | required: recovery transition table |
| Data/trust | required: proof sources and stop rules |
| Schema | required: recipe, admission bindings and durable state tables |
| Dependency/deployment | required: linked worker execution ownership and paired rollout |
| Quantitative | not_applicable: no speed or throughput claim |

## Validation and retirement

Use the [controlled recovery matrix](../../../initiatives/native-slice-builders/WORKER-EXECUTION.md#regression-obligations-for-continuation)
with real temporary Git checkouts and private journals. Keep live session,
permission, Linux deployment and upgrade qualification separate. On disable
or incompatible upgrade, stop new effects, preserve pending claims and
receipts, and reconcile with a compatible reader. Never downgrade an active
multi-worker journal to a singleton writer or recreate a missing identity.
`cycle-retire` currently cannot issue an empty retirement for an externally
prepared native checkout (`created_by_dbsctr: false`). An unresolved dispatch
for that checkout stays held.
Retain private paths, native IDs and raw responses outside shared evidence.
