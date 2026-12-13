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

## Interfaces and custody

`initiative-auto start` reviews a private recipe. The optional GitHub
schema 6 form extends the GitHub recipe with `workers`, keyed exactly like
`slices`. Each entry has the draft claim fields `agent`, `model`, `variant`,
`write_set` and `shared_resources`. The recipe digest binds the graph.
Include generated files and imported documents in ownership. Reject path
aliases, ancestor overlaps and duplicate resources. The prepared checkout,
branch and cycle are distinct per worker. Existing recipe digests and grant
limits retain their meaning. A recipe alone never grants launch permission.

`initiative-auto resume` reopens the inode-bound journal; `status` projects
all selected slices. A bounded tick visits existing claims before admitting
eligible work. Registration changes process working directory, so tick
operations run serially even when the resulting workers run concurrently.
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
