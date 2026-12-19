# Protected CI: shared exclusion, guarded refresh and the refresh-only turn

Context: dbsctr_v3_lifecycle. Profile: `../PROFILE.md`. Risk: critical
(delivery authority). The [protected-ci
contract](../../../initiatives/native-slice-builders/PROTECTED-CI.md) records
D1–D5; this specification describes the source implemented for that slice.
Delivery is source-only; enrollment, activation, the producer adapter and Dagger
execution remain separate. No shared CLI or policy-schema field changes.

## Domain and ownership

The existing integration coordinator owns one durable per-target ledger and
reservation boundary. This slice changes its Lifecycle-owned modules:
`runtime.py`, `controller.py`, `github.py`, `operator.py` and `initiative_ci.py`,
plus their effect tests. The local landing owner and provider guards keep their
own contracts; the coordinator accepts their shared exclusion claim through
the same ledger. The operator owns the refresh operation right and source-bound
adoption; a preference, ordinary draft grant, Discovery approval or
subscription never supplies either.

## Behavior

| Given | When | Required outcome |
|---|---|---|
| Two eligible callers for one protected target (hosted merge or refresh, local Initiative, refresh-only turn) | Both reach `runtime.reserve_native` | One atomic winner through the ledger expected-head CAS; the other is refused. The reservation carries its full-ref domain and is revalidated before the native call and on the final fence. |
| A freeze claim and a reserved or uncertain effect | Either starts while the other holds state | `claim_exclusion` refuses an overlap or unknown reservation visibility (`exclusion_reserved_effect`); `reserve_native` refuses an overlapping claim (`exclusion_claim_overlaps`) or an empty reservation domain while claims exist (`exclusion_visibility_missing`). Provably disjoint full refs are allowed in both orders. A per-clone marker has no authority. |
| A merged PR advances the base while a local Initiative ticket waits | Guarded refresh is authorized by the plan binding | The stale ticket reserves one refresh of the exact task head with a retention digest, preserves original source custody, recomputes the projection, candidate, qualification and CI, and proceeds to merge under the same route. |
| A stale ticket lacks the guarded-refresh right | Preparation observes a moved base | No refresh reservation or native refresh; the turn stops at `task_refresh_not_authorized`. |
| A new supervised or draft plan names the refresh operation | A refresh-only ticket is admitted | The ticket carries `operation = "refresh_only"` (explicit; the default is `"merge"`) and `operation_version = 1`. It never carries admin delivery or a predecessor, and it can never reserve merge or record delivery. |
| An existing PR in the ledger receives a refresh-only ticket | Admission runs without source-bound adoption | Refused (`refresh_adoption_required`). With explicit `RefreshAdoption` binding PR identity, reviewed draft/ready state, original source digest, expected head, observed base, policy digest and one reservation generation, admission and the single refresh reservation accept it; mismatches refuse (`refresh_adoption_changed`). |
| A refresh-only ticket reaches qualification | Required checks pass | The ticket records a `FreshnessResult` (candidate, qualification, head, base, plan, policy, generation, receipt) and the terminal `fresh` state with no delivery and no merge reservation. Pending checks wait; failed checks return a failure. |
| A refresh-only ticket reaches the GitHub adapter | Merge or delivery is requested | The adapter refuses before any native call (`refresh_only_never_merges`); the merge route keeps its open-draft refusal. |
| A maintenance read is used | The PR is an open draft | `observe_maintenance` returns the exact facts including draft state while `observe_pr` still refuses drafts. The maintenance projection, candidate and qualification paths use that read; local native effects hold the private initiative guard for one exact request (`refresh`). |
| Two sessions demand one exact candidate and obligation | Both request execution | The same deterministic `ci_demand_digest` identifies one demand; `converge_ci_execution` observes the existing run and never preempts it with another run, job or attempt. A late result is accepted only for its original candidate expectation and refused for the new one. |
| A typed `ExactCandidateDecision` arrives at the coordinator boundary | The coordinator consumes it for a protected ticket and generation or local claim identity | Repository, ref, base, head, tested commit and tree, ordered parents, check plan, producer, trusted executor and tool/image pins, ticket handle, generation, subject digest, attempt and success must match the fresh expectation. Stale bases/candidates, late results, unreadable evidence, reuse, reference runs, other executors and unknown versions are refused. |
| A record from before this slice is loaded | It has no new fields | Closed codecs supply defaults: operation `merge`, version 1, no adoption or freshness, no reservation refs, no exclusion claims. Unknown shapes, versions and fields are refused. |

## Interfaces and compatibility

- **Operation right.** `Ticket.operation` is `merge` (default) or `refresh_only`;
  `Ticket.operation_version` must be 1. A refresh-only ticket requires ordinary
  delivery and no predecessor; `RefreshAdoption` binds an existing PR to one
  reservation. `guarded_refresh` remains the native task-branch permission for
  merge-capable tickets, and the explicit operation right authorizes refresh on
  a refresh-only ticket.
- **Freshness result.** `record_freshness` accepts only a bound qualification
  and candidate for a refresh-only ticket in qualification, sets the terminal
  `fresh` state and clears the active slot. `record_delivery` and
  `reserve_native(kind="merge")` refuse refresh-only tickets.
- **Shared exclusion.** `Target.exclusions` holds non-overlapping
  `ExclusionClaim` values keyed by owner digest, repository and sorted unique
  full refs. `NativeReservation.refs` records the reservation domain; empty
  refs mean unknown visibility, which blocks overlapping freezes. Claims and
  reservations are replayed through the ledger action log and the existing
  expected-head CAS. Local markers are never consulted.
- **Exact-candidate CI decision.** `ExactCandidateExpectation` is built from
  the protected ticket, candidate and qualification (or a local claim identity)
  plus the trusted executor, producer and ref. `ExactCandidateDecision` carries
  the tested object, check plan, producer, executor pins, run/job/attempt and
  success. `github.consume_ci_decision` is the coordinator consumer;
  `converge_ci_execution` coalesces two sessions onto one execution owner.
  Unreadable input is `ci_decision_unknown`; reuse and reference runs are
  refused while the reuse owner is unqualified.
- **Compatibility.** Existing v1 records and v2 records without the new fields
  decode with defaults; unknown fields and unsupported schema or operation
  versions are refused before any effect. No hosted/local enrollment,
  `dbsctrctl` policy schema or provider protection is changed.

## Validation

The named affected suites are `tests/test_integration_runtime.py`,
`tests/test_integration_controller.py`, `tests/test_integration_operator.py`,
`tests/test_integration_github.py` and
`tests/test_initiative_protected_delivery.py`. They exercise, with controlled
transports only:

1. Shared exclusion in both orders for refresh and merge reservations, unknown
   visibility, uncertain reservations, disjoint refs, release and local-marker
   non-authority; revalidation refuses a native call after a shared claim
   appears.
2. Local Initiative guarded refresh (refresh then merge with retention) and
   refresh-only completion (`fresh`, one refresh reservation, zero merge
   reservations, no delivery, reloadable persisted view), absent and stopped
   permission with zero native effects, and existing-PR adoption admission.
3. Refresh-only never reserves merge or records delivery; freshness binding;
   operation right defaults off; legacy decode defaults; unknown versions.
4. Maintenance draft read versus merge-route draft refusal; local native refresh
   guard with one exact request for merge and refresh-only tickets; forged
   refresh-only merge refusal.
5. The three CI consumer cases: same head on a new base refuses old green and
   accepts fresh; two sessions converge on one execution owner and a late result
   stays with its original candidate; another executor, reference run, reused
   inputs, failed result, changed producer and unknown version are refused.

Existing affected coordinator, Forgejo and Initiative suites keep passing.
Host installation, live enrollment and the producer adapter are not proven here.

## Visual Evidence

| Concern | Decision | Review question |
|---|---|---|
| Boundary | required: the [contract Parts and Interfaces](../../../initiatives/native-slice-builders/PROTECTED-CI.md#interfaces) and this domain section | Which coordinator modules and owners change, and which stay outside? |
| Interaction | required: the flow below and the Behavior table | How does a refresh-only turn reach freshness without a merge reservation? |
| State | required: the Behavior rows and `fresh`/`reservation` transitions | Which transitions, guards, recovery and terminal states apply? |
| Data/trust | required: the decision fields and exclusion claim fields above | What is matched at the boundary, and what is unknown? |
| Schema | required: `RefreshAdoption`, `FreshnessResult`, `ExclusionClaim`, `ExactCandidateDecision` | What fields are added, and what defaults preserve compatibility? |
| Dependency/deployment | required: the contract Delegation handoff and D5 | What waits for this slice, and where does activation remain? |
| Quantitative | not_applicable: no measured comparison or throughput claim | - |

```mermaid
flowchart TD
    accTitle: Shared exclusion and the refresh-only finish
    accDescr: Every eligible caller and freeze claim meets shared exclusion at runtime.reserve_native through the ledger expected-head compare-and-swap, giving one atomic winner and revalidation before the native call. A refresh-only ticket carries the explicit operation right, requires source-bound adoption for an existing PR, reserves one refresh with its retention digest, recomputes the candidate and qualification on the maintenance route, records a freshness result and never reserves a merge or records delivery. A merge-capable ticket qualifies and merges through the native guard and reports inclusion.
    A[Eligible caller or freeze claim] --> X["runtime.reserve_native: ledger CAS exclusion"]
    X -->|refresh-only ticket| R[Explicit operation right and RefreshAdoption]
    R --> U[One refresh reservation with retention digest]
    U --> Q[Maintenance projection, candidate and CI qualification]
    Q --> F["FreshnessResult; terminal fresh; no merge reservation or delivery"]
    X -->|merge-capable ticket| M[Qualification and native merge guard]
    M --> G["Delivery and inclusion"]
```

**Text Equivalent.** Every eligible caller and every freeze claim meets shared
exclusion at `runtime.reserve_native` through the durable ledger expected-head
compare-and-swap, so one atomic winner holds the reservation and the exclusion
is revalidated before the native call and on the final fence. A freeze claim
excludes overlapping or unknown-visibility reservations, and a reservation
refuses an overlapping claim; provably disjoint full refs may proceed. A
refresh-only ticket is admitted only through its explicit operation right and,
for an existing PR, explicit source-bound adoption; it reserves one refresh of
the exact task head with the original source retention digest, recomputes the
projection, candidate and CI qualification through the maintenance read, and
records a `FreshnessResult` in the terminal `fresh` state without ever reserving
a merge or recording delivery. A merge-capable ticket qualifies and merges
under the native guard and reports inclusion; the merge route keeps its
open-draft refusal. The typed exact-candidate CI decision consumer matches the
fresh expectation and refuses stale, reused, reference, foreign-executor or
unreadable input. Owner: DBSCTR Lifecycle coordinator maintainer. Change
trigger: a change in reservation exclusion, the refresh operation right, the
refresh-only finish rules, the CI consumer boundary or the linked integration
contracts.
