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
waiting members. The operator owns that decision; the native qualification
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
| A launch or release reply is uncertain | A controller reconnects | Read the original claims first. Suppress new effects in the affected wave while ambiguity remains. Allow sibling readback; separately authorized independent work still requires proven exclusion. |
| The same terminal result arrives twice or conflicts with an earlier one | The controller reconciles the assignment | Persist one result under its original identity. Return it on exact replay. Hold on conflict and retain both observations. |
| Shared paths, a shared resource, duplicate checkout or no ownership proof | The controller checks admission | Reject conflicting claims. Without the new proof, keep the existing serial route. |
| A parked assignment or consumed message | The native response is lost and two controllers reconnect | Read the reserved identity; only its matching evidence advances the cursor once. Missing evidence holds the claim. |
| A feature ref exists and PR creation timed out | The next listing is empty | Retain both claims and inspect again. Never publish a replacement. |
| A changed preference or restarted service | A controller reopens custody | Preserve the reviewed delivery choice. Requalify the connection, exact route, installed code, actor, target and enrollment before new effects. |
| Expired or revoked authority | A sibling route disappears or CI becomes green | Observe retained effects independently. Do not launch, publish, qualify a new candidate, merge or spend a repair. |
| One worker remains outstanding | Another grant requests a disjoint worker, even on another target branch | Hold the second before refreshing its checkout or reserving a session. Separate grants cannot supply permission for parallel execution. |
| A completed draft's checkout was retired | An unrelated assignment needs the slot | Recheck the retained registration and exact native PR from common custody. Release the slot only on a match, without recreating the checkout. |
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
the option retains the original routes. The draft operator enters
`ACCEPT <digest>` after reviewing the graph. Auto additionally requires
each ordinary `BEGIN <cycle> <digest>` or `--discovery-approval <digest>`
verified through fresh ordinary preflights, followed by the distinct
`START <initiative> <digest>` for managed registration and delivery.
No ordinary Cycle Record is created by that review. Recheck each member
before managed Begin. An incompatible enrollment or moved exact launch
requires a new review. Old approval formats cannot grant overlap.

The private `initiative-native-qualification.json` version 2 extends the
existing service witness with `project`, `common_digest` (canonical
common Git directory), `native_capacity`, `resource_limit`, `valid_from`
and `valid_until`. The qualification owner supplies measured capacity,
resource allocation and the evidence digest. Neither CLI accepts these
facts from a launch caller. Require current service, version, PID, project,
code and time interval. A missing or changed witness blocks new effects.
The existing supervised single-worker draft needs no capacity file.

Grant schema 3 binds `wave` version 1, its origin, member launch digests,
optional retained Discovery digest, project, technical witness digest and
all three limits to the original proposal. Its operations are launch only
for drafts and launch, admission and merge for Auto. The worker recipe
has no repair entitlement. Persist the grant only after recomputing the
review. Reopen it by digest. Keep the existing dispatch cursor; retain
versioned outcomes and conflicting evidence in the same SQLite journal.
An exact replay returns the original result. A contradiction holds the
wave. Preserve old journals for observation without an implicit upgrade.

For `managed-run` use an explicit version in the existing private grant
and execution journal. Old approvals keep their original limits. Unknown
versions, absent capability, changed scope or mixed generations cannot
start workers. Keep observation of original effects available.

| Binding | Scope and validation |
| --- | --- |
| Consent for one wave | Bind the displayed members and dependencies, launch origins, plans and imports, operator, controller, service and project, qualified routes, repository and target, delivery ceiling, mode, concurrency and technical validity to the reviewed digest. Recompute before acceptance. No rights flow from a recipe, session title or preference. |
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
Read the GitHub actor from the authenticated `user` JSON object. Recheck
the grant under its effect lock after the durable claim and the last
catalog, Git URL or provider read, immediately before the corresponding
write. A late expiry leaves the claim available for observation only.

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
| `finalizing` | Feature ref and open PR | Separate immutable push and create claims; exact owned head, repository, branch, base, PR identity and reviewed draft state |
| Completed launch-only draft | Common Cycle Record, retained launch, publication and native PR | Match the registered checkout identity, repository, branches, head and PR even after promotion, merge or checkout retirement. Check the immutable PR claim for generations that issued it. This proves neither protected delivery nor follow-up authority. |
| `awaiting_merge` under Auto | Frozen publication and coordinator outbox | Match the recorded PR number, URL and draft state to the snapshot. Bind one ticket to its digest and repository/PR pair. Verify that same pair, delivered ticket, obligation and native inclusion, then complete the Cycle Record before reporting delivery. |
| Direct completion from `active` or `finalizing` | [External receipt](draft-merge-completion.md#operator-and-coordinator-interfaces) | Validate `external_completion` on read. It is separate from a frozen publication and its `merge_completion`; neither route can substitute for missing evidence on the other. |
| `dispatched` / `admitted` | Protected ledger and provider | Exact admission and verified delivery. Reconcile an issued repair from its bound result. |
| Final assignment result | Bound journal and the original provider or publication owner | Match the activation, grant, slice, cycle, session, message, writer and receipt. Record verified publication or delivery once. A final failed push check retains failure evidence and never releases a dependency. |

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
Retain private paths, native IDs and raw responses outside shared evidence.
