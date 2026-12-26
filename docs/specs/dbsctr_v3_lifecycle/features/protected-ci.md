# Protected CI: shared exclusion, guarded refresh and the refresh-only turn

Context: dbsctr_v3_lifecycle. Profile: `../PROFILE.md`. Risk: critical
(delivery authority). The [protected-ci
contract](../../../initiatives/native-slice-builders/PROTECTED-CI.md) records
D1–D5; this specification describes the source implemented for that slice.
Delivery is source-only; enrollment, activation, the producer adapter and Dagger
execution remain separate. No shared CLI or policy-schema field changes.

**Dated repository policy statement (2026-12-26).** The repository's current
required ordinary-merge pull-request check is `test (3.14)` from GitHub Actions
app `15368`. The contracts and D-rows remain generic and derive required checks
from observed native protection matched to enrolled `pull_request` producers.

## Domain and ownership

The existing integration coordinator owns one durable per-target ledger and
reservation boundary. This slice changes its Lifecycle-owned modules:
`runtime.py`, `controller.py`, `github.py`, `operator.py`, `client.py` and
`initiative_ci.py`, plus their effect tests. The local landing owner and
provider guards keep their own contracts; the coordinator accepts their shared
exclusion claim through the same ledger. The operator owns the refresh
operation right and source-bound adoption; a preference, ordinary draft grant,
Discovery approval or subscription never supplies either.

## Behavior

| Given | When | Required outcome |
|---|---|---|
| Two eligible callers for one protected target (hosted merge or refresh, local Initiative, refresh-only turn) | Both reach `runtime.reserve_native` | One atomic winner through the ledger expected-head CAS; the other is refused. The reservation carries its full-ref domain and is revalidated before the native call and on the final fence. |
| A freeze claim and a reserved or uncertain effect | Either starts while the other holds state | `claim_exclusion` refuses an overlap or unknown reservation visibility (`exclusion_reserved_effect`); `reserve_native` refuses an overlapping claim (`exclusion_claim_overlaps`) or an empty reservation domain while claims exist (`exclusion_visibility_missing`). Provably disjoint full refs are allowed in both orders. A per-clone marker has no authority. |
| A refresh or merge reservation is about to run | Coordinator prepares the reservation and includes a tracked turn | Turn principal, first-confirmation reuse without ledger append, `owner_changed` replacement, one-renewal 90-minute hold, reservation and native rechecks, closure, first-CI-only `turn_ci` and the 4,128-record `invalid_population` bound follow [runtime adapters](integration-runtime-adapters.md#tracked-turn-and-524-accounting) and [coordinator](integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion). |
| A qualified ordinary candidate or delivered ticket reaches preflight, observation or completion | Merge settings, merge queue, push producer or configured main push checks are evaluated | Required checks derive from observed native protection matched to enrolled `pull_request` producers with no hard-coded check name or app ID; preflight refuses `native_merge_queue_unsupported` only when active rulesets or branch rules endpoint expose a `merge_queue` rule (classic protection and repository settings expose no merge-queue field, so hidden requirement is caught only by definite post-submission queue refusal) and refuses `native_push_checks_unenrolled` when the enrolled plan has no push producer; HTTP 405, disabled merge method and post-submission queue refusal are definite no-effect and controller report keeps rejection reason. After delivery recording, completion observes only configured main push checks from enrolled plan producers whose event is `push`; default-setup code-scanning results are not observed. Push-check classification: before the producer loop, `native_check_plan_missing`, `native_push_checks_repository_unbound` and `native_push_checks_unenrolled` are held on that reason and write no failure row, and binding refusals are held on the refusal reason; inside the loop `PushChecksPending` and `Unavailable` in `PUSH_CHECKS_TRANSIENT` (`native_read_unavailable`, `native_run_missing`, `native_population_changed`, `native_population_incomplete`, `native_push_check_missing`, `native_push_check_attempt_changed`) give pending and revisit, `FailedChecks` and any other `Unavailable` give definite failure recorded once with its reason hashed into `failure_digest` and reported once with the constant `native_push_checks_failed` (not idle ticks), and `Invalid` and `Conflict` are held on the refusal reason without aborting the tick; hosted scan reports `delivered` with detail `native_push_checks_pending`, gateway reports status `pending` with detail `native_push_checks_pending` (gateway status word output contract); a plan with no push producer refuses observation with `Unavailable("native_push_checks_unenrolled")` and never produces a zero-check digest; a failed required push check is terminal with durable failure recorded once, no receipt, retry or second merge, never reselected, never blocks other tickets, and archive retains failure. Completion order, observation window, terminal failed-check behavior, coordinator completion digests/proof and managed-route states follow [runtime completion](integration-runtime-adapters.md#tracked-turn-and-524-accounting) and [coordinator completion](integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion); completion capacity, turn-record bound and archive bound follow [runtime durable state](integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle) and [coordinator ledger](integration-coordinator.md#durable-repository-local-ledger). |
| A merged PR advances the base while a local Initiative ticket waits | Guarded refresh is authorized by the plan binding | The coordinator policy `refresh_right` must be true and the local `OperatorAuthority` must carry the refresh right; the stale ticket then reserves one refresh of the exact task head with a retention digest, preserves original source custody, recomputes the projection, candidate, qualification and CI, and proceeds to merge under the same route. |
| A stale ticket lacks the guarded-refresh right | Preparation observes a moved base | No refresh reservation or native refresh; the turn stops at `task_refresh_not_authorized`. |
| A refresh-only ticket or a local Initiative guarded-refresh ticket is presented | Hosted dispatch, local admission or advance runs with policy `refresh_right` false, or the local `OperatorAuthority.refresh_right` false | Refused before any control CAS or native effect (`refresh_operation_not_authorized`). Both fields default off; the policy field is omitted from serialized config when false so legacy policy digests stay unchanged, and `LocalClient.submit` refuses a refresh-only request without the policy right. |
| A new supervised or draft plan names the refresh operation | A refresh-only ticket is admitted | The ticket carries `operation = "refresh_only"` (explicit; the default is `"merge"`) and `operation_version = 1`; it never carries admin delivery or a predecessor, and it can never reserve merge or record delivery. |
| Any refresh-only ticket is admitted | Admission runs without source-bound adoption | Refused (`refresh_adoption_required`), independent of which prior tickets are loaded: the bounded ledger custody cannot prove a PR is new across other archives. With explicit `RefreshAdoption` binding PR identity, reviewed draft/ready state, original source digest, expected head, observed base, policy digest and one reservation generation, admission and the single refresh reservation accept it; mismatches refuse (`refresh_adoption_changed`). |
| A refresh-only ticket is admitted, queued, claimed, retried, restarted or finishing | The native maintenance read observes a different draft/ready state than `RefreshAdoption.reviewed_state` | Refused with a failure result (`refresh_adoption_review_state_changed`); it never completes fresh or stores the mismatched reviewed state. Admission, claim, each active step, before a refresh reservation, before the native refresh call and before recording freshness check the native draft flag; a changed observed base or generation before the reservation also refuses (`refresh_adoption_changed`). |
| A refresh-only ticket reaches qualification | Required checks pass and the final maintenance read matches the candidate | The final read rechecks the native head and base/candidate tested merge oid; a moved head terminates failed, and a moved base or tested oid invalidates and requalifies (or refuses a stale adoption). The read also rechecks the reviewed state and adoption binding (observed base, policy, and expected head/generation before any refresh). Only then does the ticket record a `FreshnessResult` (candidate, qualification, head, base, plan, policy, generation, receipt) and the terminal `fresh` state with no delivery and no merge reservation. Pending checks wait. |
| A refresh-only turn fails checks, is natively rejected or loses source permission | The failure is reported | The turn records a terminal `failed` state with a failure digest and no delivery, freshness, qualification or reservation, releases its queue/active custody, and is archived in the same controller pass (`fail_maintenance` when unreserved; `record_maintenance_rejection` atomically resolves the refresh reservation for a definite native rejection); the controller re-reads the ledger after the failure commit before archiving so native before-image validation accepts the archive append. `record_failure`, `park_queued` and `validation_repair` refuse refresh-only tickets so they cannot deadlock in repair states. Native rejection recovery observes the maintenance read; if a moved base makes the adoption stale, the fresh eligibility check refuses rather than adopting silently. |
| A refresh-only ticket reaches the GitHub adapter | Merge or delivery is requested | The adapter refuses before any native call (`refresh_only_never_merges`); the merge route keeps its open-draft refusal. |
| A maintenance read is used | The PR is an open draft | `observe_maintenance` returns the exact facts including draft state while `observe_pr` still refuses drafts. Maintenance projection, candidate and qualification require the maintenance-specific adapter methods (no fallback to merge-route methods); native rejection recovery uses the same read; local native effects hold the private initiative guard for one exact request (`refresh`). |
| Two sessions demand one exact candidate and obligation | Both request execution and a recorded existing decision is supplied | The same deterministic `ci_demand_digest` identifies one demand; `converge_ci_execution` returns an existing decision and refuses a competing run/job/attempt/executor/ref (`ci_execution_owner_exists`), so an observed run is not preempted. A late result is accepted only for its original candidate expectation and refused for the new one. Durable execution-owner storage and concurrent first-claim arbitration belong to the CI producer boundary outside this slice. |
| A typed `ExactCandidateDecision` arrives at the coordinator boundary | The coordinator consumes it for a protected ticket and generation or local claim identity | Repository, ref, base, head, tested commit and tree, ordered parents, check plan, producer, trusted executor pins, ticket handle, generation and subject digest must match the fresh expectation; run/job/attempt must be positive and success must be true. Stale bases/candidates, late results, unreadable evidence, reuse, reference runs, other executors, changed producers and unknown versions are refused. The consumer is a coordinator boundary function exercised with controlled inputs; no producer adapter is included in this slice. |
| A record from before this slice is loaded | It has no new fields | Closed codecs supply defaults: operation `merge`, version 1, no adoption or freshness, no reservation refs, no exclusion claims. Unknown shapes, versions and fields are refused. |

## Interfaces and compatibility

- **Operation right.** `Ticket.operation` is `merge` (default) or `refresh_only`;
  `Ticket.operation_version` must be 1. A refresh-only ticket requires ordinary
  delivery and no predecessor. The authority binding is `HostedConfig.refresh_right`
  (optional serialized config field, accepted only as true, omitted when false)
  for hosted admission and the local Initiative route, plus
  `OperatorAuthority.refresh_right` for local Initiative admission/advance;
  `operator._invocation` forwards the policy value and `LocalClient.submit`
  refuses refresh-only requests without it. Hosted refresh-only requires the
  policy right; local guarded refresh and refresh-only require both the policy
  and local authority rights.
- **Source-bound adoption.** Every refresh-only ticket requires
  `RefreshAdoption` at admission, binding PR number, reviewed state, original
  source digest, expected head, observed base, policy digest and generation;
  the reservation rechecks the binding against the one reservation generation.
- **Freshness and failure results.** `record_freshness` accepts only a bound
  qualification and candidate for a refresh-only ticket in qualification, after
  the controller's final maintenance read confirms the current head/base and
  candidate tested merge oid and the reviewed/adoption binding, sets terminal
  `fresh` and clears the active slot. `fail_maintenance` sets terminal `failed`
  with a failure digest, removes the ticket from any queue and clears the active
  slot (unreserved failures); `record_maintenance_rejection` atomically resolves
  a matching refresh reservation with its definite no-effect proof and sets the
  same terminal `failed` state. Both refuse merge tickets, and repair
  transitions refuse refresh-only tickets. The controller archives a terminal
  refresh-only failure in the same pass, and already archived terminal results
  are handled idempotently. `record_delivery` and `reserve_native(kind="merge")`
  refuse refresh-only tickets.
- **Shared exclusion.** `Target.exclusions` holds non-overlapping
  `ExclusionClaim` values keyed by owner digest, repository and sorted unique
  full refs. `NativeReservation.refs` records the reservation domain; empty
  refs mean unknown visibility, which blocks overlapping freezes. Claims and
  reservations are replayed through the ledger action log and the existing
  expected-head CAS. Local markers are never consulted. The claim transitions
  are the shared coordinator API for an external freeze/batch owner; this
  tree contains no production freeze caller (separate slice). The shared ledger
  protects enrolled coordinator tasks (refresh/merge reservations and repair-ref
  claims), enrolled publication through the enrolled ledger client, and the
  freeze claim API. Ordinary local `final-push` of an unenrolled cycle is exempt
  ([definition](integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)):
  it keeps local-only custody, writes no shared claim and needs no new
  credential; it is explicitly not protected by shared exclusion and is a known
  threat-model gap, while a claim-only publication credential remains a later
  GitHub pilot G2 qualification outside A3. Target-turn enrolled publication and
  repair entry points claim the exact feature or repair ref through the shared
  ledger with exact transition-kind admission, owner-identity binding (authority
  digest for authority-bound claims, repair principal for repair claims), and
  definite-refusal claim release (D1–D2, D7–D8);
  publication claims cover push, PR creation and ready-transition effects on
  `final-push`, managed `ready()` and gateway `submit` routes, are acquired before
  the first effect, held until release or settlement, not re-read from the
  ledger per effect, and re-check applicable initiative authority fence and
  required tree proof immediately before each effect, with managed `ready()`
  rechecking current grant before marking the effect issued; bounded claim/release
  retry, surfaced release failure and production settle for retained completed
  publication follow [runtime serialization](integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization).
  Repair claim owner, keep/release rules and no-read-only-reconciliation limit
  follow [runtime repair claims](integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)
  and [coordinator repairs](integration-coordinator.md#sourceseries-repairs-and-completion).
  Turn principal, reuse, `owner_changed`, rechecks, `turn_ci` and closure follow
  [runtime tracked turn](integration-runtime-adapters.md#tracked-turn-and-524-accounting)
  and [coordinator completion](integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion);
  turn-record loading follows [coordinator ledger](integration-coordinator.md#durable-repository-local-ledger).
  `command_batch_publish` pushes and creates its draft PR outside shared
  exclusion after its batch claim is settled; that pre-existing batch flow is
  outside this slice's claim coverage.
- **Tested-tree/race-proof accounting.** The dated repository policy statement
  above names the current required check and app; the four legacy partition
  contexts and `push: [main]` test workflow are retired. Required ordinary-merge
  checks are derived from current observed native protection and matched to
  enrolled `pull_request` producers with no hard-coded check name or app ID.
  Merge preflight, no-effect rejection, tested-tree/race-proof and merge-only
  enrollment rules follow [runtime adapters](integration-runtime-adapters.md#target-turn-reconciliation-contracts)
  (D3–D6). Push-check classification is in [Behavior](#behavior); completion
  observation window, completion capacity, turn-record bound and archive bound
  follow [runtime completion](integration-runtime-adapters.md#tracked-turn-and-524-accounting),
  [runtime durable state](integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)
  and [coordinator ledger](integration-coordinator.md#durable-repository-local-ledger).
  No redundant post-merge full-suite rerun is required. Those checks and
  protections are unchanged by this slice.
- **Exact-candidate CI decision.** `ExactCandidateExpectation` is built from
  the protected ticket, candidate and qualification (or a local claim identity)
  plus the trusted executor, producer and ref. `ExactCandidateDecision` carries
  the tested object, check plan, producer, executor pins, run/job/attempt and
  success. `github.consume_ci_decision` is the coordinator consumer and
  `converge_ci_execution` compares a supplied existing decision; neither adds a
  durable owner store or production producer wiring. Unreadable input is
  `ci_decision_unknown`; reuse and reference runs are refused while the reuse
  owner is unqualified.
- **Compatibility.** Existing v1 records and v2 records without the new fields
  decode with defaults; unknown fields and unsupported schema or operation
  versions are refused before any effect. Legacy configs without
  `refresh_right` keep their policy digest. Enabled enrollment resolution that
  lacks `policy_digest` or `enrollment_digest` refuses
  `integration_publication_enrollment_digest_missing` and is never treated as
  unenrolled; non-merge strategy refuses
  `integration_publication_strategy_not_merge`; the workflow-policy coordinator
  consent schema parses an omitted or `rebase` strategy while every consumer
  fails closed. No `dbsctrctl` policy schema or
  provider protection is changed.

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
2. Policy/authority binding: hosted refresh-only refuses an ordinary config,
   local refresh-only and guarded refresh refuse a plain policy or authority,
   the policy field is digest-bound and defaults off, and operator authority
   forwards the policy right.
3. Adoption: every refresh-only ticket requires source-bound adoption, existing
   PR original-source checks hold, mismatched generation/observed base refuses,
   and archived/hidden prior custody cannot bypass adoption.
4. Local Initiative guarded refresh (refresh then merge with retention) and
   refresh-only completion (`fresh`, one refresh reservation, zero merge
   reservations, no delivery, reloadable persisted view), absent and stopped
   permission with zero native effects, and idempotent admission.
5. Reviewed state is revalidated after claim at the active step and before
   freshness; failed checks and native rejections terminate in terminal
   `failed`, release custody and archive in the same controller pass; direct
   refresh-only native rejection and review-mismatch rejection both clear the
   reservation and archive; draft refresh-only native rejection uses the
   maintenance read and reaches reprepare generation 2; final freshness refuses
   a moved head, refuses a moved base or stale adoption binding in both the
   refresh-requiring and no-refresh paths, and never records stale freshness.
6. Refresh-only never reserves merge or records delivery; freshness/failure
   binding; operation right defaults off; legacy decode defaults; unknown
   versions.
7. Maintenance draft read versus merge-route draft refusal; local native refresh
   guard with one exact request for merge and refresh-only tickets; forged
   refresh-only merge refusal.
8. The three CI consumer cases: same head on a new base refuses old green and
   accepts fresh; a supplied existing decision is observed without preemption
   and a late result stays with its original candidate; another executor,
   reference run, reused inputs, failed result, changed producer and unknown
   version are refused.

Existing affected coordinator, Forgejo and Initiative suites keep passing.
Source validation does not claim host installation, live enrollment, the
separate production freeze caller, a durable CI execution-owner store or the
producer adapter; ordinary local `final-push` of an unenrolled cycle
([definition](integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization))
uses only the decided local-custody exemption and has no shared exclusion protection.
Target-turn verification requires production `GitHub` and production
construction-site tests that assert the exact guard or refusal reason and zero
effects (D11), and a base-to-candidate `ty` comparison over changed source and
test files with zero new diagnostics and no suppression (D12).

## Visual Evidence

| Concern | Decision | Review question |
|---|---|---|
| Boundary | required: the [contract Parts and Interfaces](../../../initiatives/native-slice-builders/PROTECTED-CI.md#interfaces) and this domain section | Which coordinator modules and owners change, and which stay outside? |
| Interaction | required: the flow below and the Behavior table | How does a refresh-only turn reach freshness or failure without a merge reservation? |
| State | required: the Behavior rows and `fresh`/`failed`/`reservation` transitions | Which transitions, guards, recovery and terminal states apply? |
| Data/trust | required: the decision fields and exclusion claim fields above | What is matched at the boundary, and what is unknown? |
| Schema | required: `RefreshAdoption`, `FreshnessResult`, `ExclusionClaim`, `ExactCandidateDecision` and the policy `refresh_right` field | What fields are added, and what defaults preserve compatibility? |
| Dependency/deployment | required: the contract Delegation handoff and D5 | What waits for this slice, and where does activation remain? |
| Quantitative | not_applicable: no measured comparison or throughput claim | - |

```mermaid
flowchart TD
    accTitle: Shared exclusion and the refresh-only finish
    accDescr: Every eligible caller and freeze claim meets shared exclusion at runtime.reserve_native through the ledger expected-head compare-and-swap, giving one atomic winner and revalidation before the native call. A refresh-only ticket requires the policy refresh_right (and local authority right), carries explicit source-bound RefreshAdoption, reserves one refresh with its retention digest, recomputes the candidate and qualification on the maintenance route, and records a freshness result or a terminal failure. It never reserves a merge or records delivery. A merge-capable ticket qualifies and merges through the native guard and reports inclusion.
    A[Eligible caller or freeze claim] --> X["runtime.reserve_native: ledger CAS exclusion"]
    X -->|refresh-only ticket with policy right| R[RefreshAdoption for one reservation]
    R --> U[One refresh reservation with retention digest]
    U --> Q[Maintenance projection, candidate and CI qualification]
    Q --> F["FreshnessResult terminal fresh or terminal failed; no merge reservation or delivery"]
    X -->|merge-capable ticket| M[Qualification and native merge guard]
    M --> G["Delivery and inclusion"]
```

**Text Equivalent.** Every eligible caller and every freeze claim meets shared
exclusion at `runtime.reserve_native` through the durable ledger expected-head
compare-and-swap, so one atomic winner holds the reservation; reservation and
turn state are re-checked at the native call and final fence. Publication claims
cover push/create/ready on `final-push`, managed `ready()` and gateway `submit`,
are acquired before the first effect, held until release or settlement and
re-check applicable initiative authority fence and required tree proof before
each effect, with bounded retry, surfaced release failure and production settle
for retained completed publication; `command_batch_publish` push/create stays
outside that claim coverage as pre-existing batch flow. A freeze claim excludes
overlapping or unknown-visibility reservations, and a reservation refuses an
overlapping claim; provably disjoint full refs may proceed. A refresh-only ticket
requires policy `refresh_right` (and the local authority right), carries
source-bound `RefreshAdoption`, reserves one refresh with retention digest,
recomputes maintenance projection, candidate and qualification, and records
terminal fresh or failed without reserving merge or delivery ([Behavior](#behavior)).
Tracked turns, observation window and terminal failed-check behavior follow
[runtime completion](integration-runtime-adapters.md#tracked-turn-and-524-accounting)
and [coordinator completion](integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion);
push-check classification is in [Behavior](#behavior); completion capacity,
turn records and archive bound follow
[runtime durable state](integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)
and [coordinator ledger](integration-coordinator.md#durable-repository-local-ledger).
The typed exact-candidate CI decision consumer matches the fresh expectation and
refuses stale, reused, reference, foreign-executor or unreadable input; durable
execution-owner storage and the producer adapter are outside this slice.
Owner: DBSCTR Lifecycle coordinator maintainer. Change trigger: a change in
reservation exclusion, the refresh operation right, the refresh-only finish rules,
the CI consumer boundary or the linked integration contracts.
