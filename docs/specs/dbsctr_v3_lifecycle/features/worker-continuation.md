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

## Behavior

| Given | When | Then |
| --- | --- | --- |
| Two reviewed, independent assignments and a consumer | The originating conversation closes | Subsequent controller ticks can progress both producers. Only reverified protected inclusion releases the consumer. |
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

At review and before issue, match the session's `providerID` and `id`
to one enabled native route and require the exact variant on that route.
An upstream `modelID` can be shared by several routes. A sibling route
cannot supply a missing variant or stand in for a disabled selection.
Read the GitHub actor from the authenticated `user` JSON object. Recheck
the grant under its effect lock after the durable claim and the last
catalog, Git URL or provider read, immediately before the corresponding
write. A late expiry leaves the claim available for observation only.

`initiative-auto qualify` is the local operator qualification command. It
needs no recipe or grant and performs no remote effect. It discovers the owned
live loopback OpenCode service, verifies its identity through the existing
transport, computes the loaded controller and writer source fingerprints, and
atomically records or replaces only a valid owner-only schema 1 qualification
witness in repository custody with origin, process identity, version, both
fingerprints and an evidence digest. Missing, malformed, unavailable or
mismatched identity refuses without writing. Start preview and confirmation,
Resume and writer access still require that witness to match the loaded source
and live service; a source change requires fresh qualification and the witness
is never hand-authored.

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
| Schema | required: recipe and durable state tables |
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
