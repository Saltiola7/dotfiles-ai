# Protected CI coordination

**Discovery contract, awaiting operator acceptance.** Owner: DBSCTR Lifecycle
(`dbsctr_v3_lifecycle`). Profile: `../../specs/dbsctr_v3_lifecycle/PROFILE.md`.
Risk: `critical`: the slice decides which writer may hold the protected target
queue, when an authorized candidate may be refreshed, and which CI result may
qualify it, so a gap is an authorization or delivery-integrity failure. The
slice changes only the existing integration coordinator's Lifecycle-owned
modules and their tests, with controlled transports. It makes these things
true for an individual protected PR:

1. Shared exclusion at the existing `runtime.reserve_native` reservation
   boundary for every eligible caller, including hosted refresh, the local
   Initiative route and the refresh-only turn; a frozen batch excludes already
   reserved effects in both orders.
2. An authorized guarded refresh on the local Initiative route for an exact
   task head, retaining original source custody and verifying the resulting
   projection and actual base.
3. A refresh-only maintenance turn, admitted through an explicit refresh
   operation right that defaults off, which reports freshness or failure and
   never reaches a merge reservation.
4. A typed qualified exact-candidate CI decision consumed at the coordinator
   boundary for the three cases of
   [SESSION-COORDINATION.md](SESSION-COORDINATION.md#local-dagger-evidence-for-dotfiles-ai).
5. The existing merge route keeps its open-draft refusal and exact-candidate
   proof. No enrollment, activation, producer adapter, Dagger execution, batch
   writer, new registry or new merge path is added.

## Decisions

The operator answered D1 to D5 as recommended on 12-18. A changed decision
returns here before the manifest digest is issued.

| # | Decision |
| --- | --- |
| D1 | Full slice in one critical cycle: shared exclusion at the existing `runtime.reserve_native` boundary for every eligible caller, guarded refresh on the local Initiative route, the new refresh-only maintenance operation (never a merge reservation; its result reports freshness or failure, never inclusion), and exact-candidate CI consumer boundary tests. Controlled transports only; no enrollment or activation. |
| D2 | Define and pin the CI consumer boundary now: the coordinator consumes a typed, qualified exact-candidate CI decision over the three consumer cases of [SESSION-COORDINATION.md](SESSION-COORDINATION.md#local-dagger-evidence-for-dotfiles-ai). Re-pin the [Dagger cutover plan](../dagger-ci-cutover/README.md) to its current reviewed source (`57ce89d1`, blob `b0f19a74`); the [promotion checkpoint](SESSION-COORDINATION.md#promotion-checkpoint) rechecks that pin before Build and before merge. No producer adapter and no Dagger execution in this slice. |
| D3 | A new explicit refresh operation right in the coordinator ticket and plan binding for both hosted and local Initiative admission. Only an authority naming the refresh operation admits a refresh-only ticket; an existing PR needs explicit source-bound adoption (PR identity, reviewed draft or ready state, original source, expected head, observed base, policy and generation bound to one reservation). An Auto preference, ordinary draft grant, Discovery approval or subscription never supplies it; defaults off. |
| D4 | INT-037 recheck reconciled and re-pinned: the frozen batch contract is `docs/specs/dbsctr_v3_lifecycle/features/integration-coordinator.md` at blob `36e1f2a083f36e82d4386d2262ffe0f1bd473128` (Discovery commit `96a80e2e`). Since the previous pin `ff0e9579` (12-12) the reviewed source adds "Candidate retention across polls", the selection witness and version-2 checkpoint records (+101/−12) and leaves the consumer cases as written. Exclusion sits at `runtime.reserve_native` for every eligible caller, freeze excludes already-reserved effects, and overlapping live writers stay disabled with no enrollment or activation in this cycle. |
| D5 | Coordinator modules only: `operator`, `controller`, `runtime`, the GitHub adapter (`github.py`), operation bindings, CI status and their effect tests. Reopen with the operator if a shared CLI or policy-schema edit (`executable_dbsctrctl`, its benchmark fingerprint, `tests/test_dbsctrctl.py`) is unavoidable. |

## What was found

On `main` at `9f17dcef` (12-18), with the existing integration coordinator and
its runtime-adapter contract.

- **The coordinator exists.** `private_dot_config/dotfiles-ai/integration_coordinator/`
  holds `runtime.py` (durable ledger, generations and `reserve_native`),
  `controller.py` (hosted and local Initiative admission and advance),
  `operator.py`, `github.py` and `initiative_ci.py`. The delivered v1 offline
  core keeps its own semantics; the
  [runtime adapter amendment](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md)
  supplies the v2 rules this slice uses.
- **The local Initiative route refuses refresh today.** `controller.admit_initiative`,
  `_advance` and `github.py` accept the local Initiative route only for
  `delivery_mode == "ordinary"`, `guarded_refresh == False` and no
  `predecessor`; a stale queued local PR stops at `task_refresh_not_authorized`.
  No authorized refresh path is proven end to end.
- **The merge route refuses drafts.** `github.observe_pr` refuses open drafts on
  the merge route, and `controller._advance` normally moves from passing
  qualification to merge. An authorized maintenance turn needs its own
  operation-specific read and finish; merely allowing draft observations or
  setting `guarded_refresh` is insufficient.
- **No refresh-only operation exists.** `SESSION-COORDINATION.md` calls the
  refresh-only turn a new contract to qualify. `Ticket` carries only
  `delivery_mode` (`ordinary` or `admin`), `guarded_refresh` and `predecessor`:
  no operation right and no refresh-only ticket or finish path exists, and the
  current merge-capable ticket cannot stand in for one.
- **Exclusion is not proven.** The
  [competing writers section](SESSION-COORDINATION.md#who-excludes-competing-writers)
  requires exclusion at the shared refresh reservation (`runtime.reserve_native`)
  and revalidation before the native call for every eligible caller, including
  hosted refresh; freeze must exclude already-reserved effects; overlapping
  live writers stay disabled. One atomic winner across the hosted, local and
  maintenance callers and both orders against a freeze is not demonstrated on
  this source.
- **Enrollment stays off.** `.github/dbsctr-integration.json` is
  `{"schema_version": 2, "enabled": false}` in the reviewed source, and the
  [personal GitHub pilot](../dbsctr-auto-forge-parity/README.md#personal-github-pilot)
  requires independent qualification. Selecting Auto, installing the relay or
  passing source tests never activates protected delivery.
- **The pins moved.**
  - INT-037 pin: [SESSION-COORDINATION.md](SESSION-COORDINATION.md#shared-landing-interlock)
    pinned the frozen batch contract at Discovery commit `45ad97b8` and blob
    `ff0e9579` (12-12). The reviewed source on `main` is blob `36e1f2a0` at
    commit `96a80e2e` (12-17, last changed; the substantive change `b62f4995`
    on 12-16 hardened candidate retention). The +101/−12 change adds
    "Candidate retention across polls", the selection witness and version-2
    checkpoint records and leaves the consumer cases as written.
  - Dagger plan pin: SESSION-COORDINATION pinned
    `docs/initiatives/dagger-ci-cutover/README.md` at `d51c12b9` (12-09). On
    `main` the file last changed at `57ce89d1` (12-15, blob `b0f19a74`) when
    the foundation landed as #500: the plan reports 1 of 6 delivered, and
    `dagger-ci-parity` and `dagger-ci-status-consumption` remain `discovering`.
    It still describes a future producer; existing required checks and native
    protections govern until parity, producer qualification, cutover and
    rollback rehearsal.
- **Write set and acceptance.** [WORKER-EXECUTION.md](WORKER-EXECUTION.md)
  gives this slice the Lifecycle integration owner modules (`operator`,
  `controller`, `runtime`, the GitHub adapter, operation bindings, CI status
  and effect tests), after `session-relay` and the landing checkpoint. Its
  acceptance is individual PR admission, shared exclusion, guarded refresh,
  refresh-only completion and exact-candidate proof with controlled transports,
  and no batch writer or CI producer. The named tests are
  `tests/test_integration_runtime.py`, `tests/test_integration_controller.py`,
  `tests/test_integration_operator.py`, `tests/test_integration_github.py`
  and `tests/test_initiative_protected_delivery.py`.

## Interfaces

- **Refresh operation right.** The coordinator ticket and plan binding carry
  the operation the authority names; the refresh right is a new explicit
  field that defaults off and is admitted by both hosted and local Initiative
  admission. Only an authority naming the refresh operation admits a
  refresh-only ticket. A new supervised or draft plan may explicitly cover
  clean refresh and freshly triggered checks without granting merge; an
  existing PR requires explicit source-bound adoption binding PR identity,
  reviewed draft or ready state, original source, expected head, observed
  base, policy and generation to one reservation. An Auto preference, ordinary
  draft grant, Discovery approval or subscription never supplies the right.
- **Refresh-only reservation.** Bind the allowed operation, PR identity,
  reviewed draft or ready state, original source, expected head, observed
  base, policy and generation to one reservation; deduplicate repeated notices
  for the same revision and base; never create a merge reservation from a
  refresh-only right; refuse unknown operation versions and mixed writers.
- **Typed qualified exact-candidate CI decision.** The coordinator consumes a
  trusted decision carrying repository and ref, actual predecessor or target
  base, head, tested commit and its tree, ordered parents, the current check
  plan and definitions, trusted executor, platform and tool or image pins,
  producer, run, job and attempt, and success, matched to the local claim
  identity or the protected ticket and generation. Unreadable evidence is
  unknown. A reference run or a different executor never silently replaces a
  required producer. Only the #453 owner may reuse proven unchanged inputs
  under its qualified rules.

## Behavior

| Given | When | Then |
| --- | --- | --- |
| Two eligible callers for one protected target (hosted refresh, local Initiative, refresh-only turn or a frozen batch claim) | Both try to reserve at `runtime.reserve_native` | One atomic winner holds the reservation; the other is refused or sees no slot. The exclusion is revalidated before the native call and after release; a read followed by two independent writes never admits both |
| A frozen batch claim and a reserved refresh, publication or repair | Either starts while the other holds state | Freeze excludes already-reserved effects and refresh never writes a claimed or frozen ref; one owner at most, no mutation on missing visibility, and no successor until that owner settles. Head, base and authority are rechecked after release |
| A local marker or per-clone claim would be the only fence across clones or hosts | Two writers would rely on it | The overlapping live writers stay disabled; require shared exclusion or provably disjoint refs. Local tests cannot establish cross-host or provider proof |
| The local Initiative route holds a stale queued PR that is behind an advancing base | Guarded refresh is authorized | Reserve one guarded refresh of the exact task head; preserve original source custody; verify the resulting projection and actual base; recompute affected evidence, review requirements and native CI for the new candidate. A base-only refresh is not a failed-check repair, and a refresh-only right never reaches a merge reservation |
| A supervised or draft refresh-only ticket is admitted, retried or finishes | Admission, a retry or the final effect check runs | The allowed operation is bound through admission, retries and the final effect check; the ticket never reaches a merge reservation; draft or ready state is retained; the result reports freshness or failure, never inclusion; the turn is released after reconciliation and does not wait in the slot for a human merge |
| The base moves during a native refresh update | The update reports | First reconcile the actual result, then make a fresh eligibility decision; observe the existing CI run for the new candidate before requesting any authorized retry; a required red check follows the repair rules and budgets, never a loop of unchanged retries |
| A refresh-only or draft ticket runs after restart | The controller resumes | Restore the same operation, reservation and freshness result; zero merge reservations even after restart; a revoked or absent refresh permission produces zero writes |
| An existing PR has only an Auto preference, ordinary draft grant, Discovery approval or subscription | A refresh would be attempted | No right: report freshness and the missing capability; dispatch no write and do not silently switch delivery mode; explicit source-bound adoption is required |
| Same head, new base (consumer case 1) | The coordinator decides qualification | Verify repository, ref, actual predecessor or target base, head, tested commit and its tree, ordered parents, current check plan and definitions, trusted executor, platform and tool or image pins, producer, run, job and attempt, and success; match the local claim identity or protected ticket and generation. An old green status cannot qualify the next object; require a fresh complete decision for the current candidate, including current-base nightly evidence when policy applies; unreadable evidence is unknown |
| Two sessions observe one check for the same candidate and obligation (consumer case 2) | A commit, poll or repeated request arrives | Converge on one execution owner; observe an existing run and never preempt it; a late result stays attached to its original candidate; reconcile uncertainty before retrying |
| Executor loss, relocation or fallback (consumer case 3) | Another runner continues the work | A different runner does not acquire integration rights; retain the same ledger, generation, pending operations and one authorized writer; prove prior custody settled before takeover; if ownership is uncertain, hold the effect and report the blocker; a reference run cannot silently replace a required producer |
| A merge-capable ticket reaches the merge route | The PR is an open draft | The route still refuses open drafts; a refresh-only or maintenance ticket never becomes a merge-capable ticket |

## Parts

| Part | Change |
| --- | --- |
| `private_dot_config/dotfiles-ai/integration_coordinator/runtime.py` | Shared exclusion at `runtime.reserve_native` for every eligible caller, revalidated before the native call and after release; freeze excludes already-reserved effects; the refresh operation right and refresh-only reservation binding, default off |
| `controller.py` | Local Initiative guarded refresh; the refresh-only maintenance route and its operation-specific read and finish, never moving to a merge reservation; hosted and local admission of the refresh operation right; source-bound adoption; deduplication of repeated notices; reconcile a moved base before a fresh eligibility decision |
| `operator.py` | Refresh-only turn through the existing tick and resume; freshness or failure result, never inclusion; source-bound adoption and restart custody |
| `github.py` | Operation-specific maintenance read and finish while the merge route keeps its open-draft refusal; typed qualified exact-candidate CI decision consumer boundary |
| Operation bindings and CI status (`initiative_ci.py`) | Typed qualified exact-candidate decision, matching against the local claim identity or protected ticket and generation; refusal of unknown operation versions and mixed writers |
| `tests/test_integration_runtime.py`, `tests/test_integration_controller.py`, `tests/test_integration_operator.py`, `tests/test_integration_github.py`, `tests/test_initiative_protected_delivery.py` | Controlled-transport races for exclusion in both orders, a second clone, stale generation and uncertain outcome; guarded refresh; refresh-only completion with restart and zero merge reservations; revoked or absent permission and zero writes; the three CI consumer cases |
| `docs/specs/dbsctr_v3_lifecycle/` | Specification, README and changelog entries for the operation, exclusion and CI consumer boundary |

## Validation

- **Authority.** Affected `pytest` through the lifecycle evidence path on
  controlled transports, judged at the committed head; the planned gates are
  domain, behavior, spec, contract, test_driven_implementation, refactor,
  review_integrate and maintain_retire, with release, deploy and operate not
  applicable because source tests activate no control branch, refresh
  permission, enrollment or installation.
- **Pass when:**
  1. Exclusion holds at `runtime.reserve_native` for every eligible caller
     (hosted refresh, local Initiative, refresh-only reservation and
     frozen-batch freezes) in both orders, including a second clone, stale
     generation and uncertain outcome; one owner at most, no mutation on
     missing visibility, no successor until settled; freeze excludes
     already-reserved effects; overlapping live writers stay disabled.
  2. Local Initiative guarded refresh reserves one refresh of the exact task
     head, keeps original source custody, verifies the projection and actual
     base, recomputes evidence, review and native CI for the new candidate,
     and never runs as a failed-check repair.
  3. The refresh-only maintenance turn: the explicit refresh operation right
     admits it in hosted and local Initiative admission, defaults off, and
     requires source-bound adoption for an existing PR; the operation, PR
     identity, state, source, head, base, policy and generation bind to one
     reservation; repeated notices deduplicate; it never reaches a merge
     reservation (zero even after restart); its result reports freshness or
     failure, never inclusion; draft or ready state is retained; a moved base
     reconciles then makes a fresh eligibility decision; revoked or absent
     permission produces zero writes; unknown operation versions and mixed
     writers cannot advance.
  4. The merge route keeps its open-draft refusal.
  5. The typed qualified exact-candidate CI decision is consumed at the
     boundary for the three consumer cases (same head with a new base; two
     sessions, one check; executor loss, relocation or fallback), including
     stale green, a late result, unreadable evidence and unknown versions; no
     producer adapter or Dagger execution.
  6. Tests fail when two writers are admitted by the exclusion, when a
     refresh-only ticket reaches a merge reservation, when source-bound
     adoption is missing, when an open draft is accepted on the merge route,
     or when any required field or check of the three consumer cases is
     dropped.
- **Review.** Critical risk, so an independent session reviews the exact head
  before publication, as for the previous slices.
- **Pins.** Before Build and before merge, recheck the INT-037 frozen-batch
  blob and the Dagger cutover plan pin; a changed source returns here for
  reconciliation.
- **Not proven here.** Live enrollment (`.github/dbsctr-integration.json` stays
  disabled), personal GitHub pilot qualification, Forgejo cross-host proof,
  Dagger producer execution and activation on Omarchy and RHEL. The paired
  rollout verifies installed behavior.

## Risks

| Risk | Handling |
| --- | --- |
| Two independent writers both see an empty slot | One atomic reservation at `runtime.reserve_native`, revalidated before the native call and after release; freeze excludes already-reserved effects; overlapping live writers stay disabled |
| A per-clone claim or local marker becomes the only fence | Not accepted: local markers cannot arbitrate across clones or hosts. Require shared exclusion or provably disjoint refs and keep the fixture isolated |
| Refresh turns into a silent merge, or a base-only refresh becomes a failed-check repair | A refresh-only ticket cannot reach a merge reservation; the merge route keeps its draft refusal; the result reports freshness or failure, never inclusion; refresh serves only a clean scope-preserving advance |
| An existing PR refreshes on a general preference alone | The refresh right defaults off; explicit source-bound adoption binds PR, head, base, policy and generation; Auto preference, ordinary draft grant, Discovery approval and subscription never supply it |
| A stale green CI result qualifies a new base | The typed exact-candidate decision binds repository, ref, base, head, tree, parents, check plan, executor pins, producer and attempt; an old status cannot qualify the next object; unreadable is unknown; only the #453 owner may reuse proven unchanged inputs |
| A second runner takes over during fallback | Retain ledger, generation, pending operations and one authorized writer; prove prior custody settled; hold and report if ownership is uncertain |
| Pins drift under the slice (the Dagger plan or the frozen-batch contract) | Re-pinned at Discovery; the promotion checkpoint rechecks both before Build and before merge; changed source returns here |
| Scope creep into the shared CLI or policy schema | Coordinator modules only (D5); reopen with the operator if a shared CLI or policy-schema edit is unavoidable |
| Tests or fixtures look like live activation | No enrollment, activation, credential or deployment in this slice; `.github/dbsctr-integration.json` stays disabled; the rollout owns activation |
| Mixed writers or unknown operation versions advance a turn | Refuse the turn: unknown versions and mixed writers cannot advance; a maintenance result or an unknown version never reports inclusion |

## Delegation handoff

One writer. Exclusion, guarded refresh, the refresh-only operation and the CI
consumer boundary share the coordinator's reservation boundary, ledger, ticket
binding and the five named test modules; a second writer would race the same
state and fixtures. An independent session reviews at the exact head.

| Task | Can start | Why |
| --- | --- | --- |
| `protected-ci` Build | After registration | Needs this contract, the plan and a clean checkout at `main` |
| `linux-worker-rollout` Discovery | After this slice and the other source slices land | It activates what the sources deliver; the order places this slice before the rollout |
| Dagger `dagger-ci-parity` and `dagger-ci-status-consumption` | Independently | Owns producer-specific adapter and execution; serialize shared coordinator edits; the promotion checkpoint rechecks the plan pin before Build and before merge |
| Remembered-allows permission cycle | Independently | Recorded follow-up; shares no path |

## Ledger

On `main` at `9f17dcef` the manifest listed 16 slices `delivered` and two
`ready`: `herdr-local-worker-proof`, parked on draft #373 outside the rollout
because its regression is not on `main`, and `command-prefix-guard`. The
`command-prefix-guard` cycle completed at publication; its post-delivery
receipt observed the merge of head `8e050efe` in #503 as `9f17dcef`
(`unchanged_head`), which is the merge observation that marks it `delivered`
in this promote commit. `protected-ci` becomes `ready` from `discovering`,
its dependency `session-relay` already delivered. The remaining `discovering`
slices are `linux-worker-rollout`, `slice-writer-and-evidence` and
`native-builder-qualification`.

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | required: the Interfaces and Parts tables | Which coordinator modules and owners change, and which stay outside? |
| Interaction | required: the flow below and the Behavior table | How does a refresh-only turn or an exact-candidate decision move without reaching a merge reservation? |
| State | required: the Behavior rows for the reservation, refresh-only, restart and merge routes | What are the legal transitions, guards, recovery and terminal results for refresh-only versus merge? |
| Data/trust | required: the typed CI decision fields in Interfaces and the Risks table | What data crosses the coordinator boundary, and what is unknown or unreadable? |
| Schema | required: the refresh right and operation binding in Interfaces and D3 | What persistent fields, bindings and defaults change? |
| Dependency/deployment | required: the Delegation handoff and Validation pins | What waits for this slice, and where does activation occur? |
| Quantitative | not_applicable: no measured comparison or throughput estimate | - |

```mermaid
flowchart TD
    accTitle: Refresh-only and protected merge turns stay separate
    accDescr: Every eligible caller and frozen batch claim meets shared exclusion at runtime.reserve_native, which grants one atomic winner. A refresh-only ticket needs the explicit refresh operation right bound to the PR, original source, head, observed base, policy and generation; it performs a guarded refresh of the exact task head, observes the fresh exact-candidate CI decision, keeps draft or ready state, reports freshness or failure and never reserves a merge. A merge-capable ticket rechecks review, authority and the exact-candidate CI decision, then binds a native current-base merge and reports inclusion.
    A[Eligible caller or frozen batch claim] --> X["runtime.reserve_native: one atomic winner"]
    X -->|refresh-only ticket| R[Explicit refresh operation right: PR, source, head, base, policy, generation]
    R --> U[Guarded refresh of the exact task head]
    U --> C[Typed exact-candidate CI decision]
    C --> F["Report freshness or failure; keep draft or ready state; no merge reservation"]
    X -->|merge-capable ticket| M[Recheck review, authority and exact-candidate CI decision]
    M --> G["Native current-base merge; report inclusion"]
```

**Text Equivalent.** Every eligible caller and every frozen batch claim meets
shared exclusion at `runtime.reserve_native`, which grants one atomic winner; a
refresh only proceeds against an unfrozen ref and a freeze excludes
already-reserved effects. A refresh-only ticket is admitted only through the
explicit refresh operation right, bound to the PR identity, reviewed draft or
ready state, original source, expected head, observed base, policy and
generation, and defaults off; an existing PR needs explicit source-bound
adoption, and no preference, ordinary draft grant, Discovery approval or
subscription supplies the right. The turn performs a guarded refresh of the
exact task head, observes the fresh typed qualified exact-candidate CI
decision, keeps draft or ready state, reports freshness or failure and never
reserves a merge. A merge-capable ticket rechecks review, authority and the
exact-candidate CI decision, matches the decision to the protected ticket and
generation, binds a native current-base merge and reports inclusion. Unknown
operation versions, mixed writers, unreadable evidence or uncertain ownership
cannot advance a turn and hold the effect. Owner: DBSCTR Lifecycle coordinator
maintainer. Change trigger: a change in reservation exclusion, the refresh
operation right, the refresh-only finish rules, the CI consumer boundary or the
linked integration contracts.
