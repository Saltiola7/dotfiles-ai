# Preview Story proposals from enrolled lifecycle events

`enrollment-and-events` · `TICKET-ENROLLMENT-001` · DBSCTR Lifecycle ·
Method Revision 3.30 · Elevated risk

The prerequisite `offline-reconciliation` landed in PR #469 at `55864921`;
DBSCTR verified delivery.
This contract defines source behavior. It grants no consumer enrollment or
tracker access. See the [Initiative](README.md),
[Engineering Profile](../../specs/dbsctr_v3_lifecycle/PROFILE.md) and
[reconciliation rules](../../specs/dbsctr_v3_lifecycle/features/ticket-reconciliation.md).

## Authority and scope

Turn successful DBSCTR events and approved source artifacts into a read-only
preview: which Story would change, why, or which fact is missing. The same
preview path serves Initiative outcomes and enrolled standalone work. A
standalone cycle has no Initiative requirement, but needs the enrolled
standalone policy and its own approved work scope.

Keep enrollment default-off. Reuse the [declaration and approval binding](../../specs/dbsctr_v3_lifecycle/features/engineering-ticket-upkeep.md#offline-declaration-and-approval-binding):
an independent machine-local opt-in, exactly one trusted repository
enrollment and purpose-specific issue target, a verified consumer identity,
and the committed root reference and declaration. Match the approved
destination, capability, stable work ID, fields, and any existing issue
binding. For an existing issue, keep full-description and status ownership
separate. Planning permission never travels with issue permission. Local Git
configuration only corroborates an independently enrolled origin; it cannot
establish identity. Unknown or conflicting authority holds; disabled
enrollment and explicit opt-out skip before calling any provider-facing port.

In this source slice, a trusted test owner supplies enrollment, target
verification and all-state inventory via injected read ports. A production
adapter or enrollment store is not selected by the event, loaded from a task
branch, or activated by this slice. Reuse the existing schema-1 declaration and
projection contracts; add no credential store, runtime registry, persistent
event queue, or journal. No live read, write, fallback commit, sprint allocation,
new scheduler, or CI changes.

## Resolve committed facts

Resolve the event to the exact lifecycle-owned record and applicable approved
artifact set. The event is a notification, not approval. A manifest `ready`
value, a branch name, a Git subject, or a native issue identifier does not
authorize ticket work. Treat an Initiative approval as a distinct, persisted
decision for the exact outcome grouping. Cycle registration can notify the
preview of that approval only if the approved binding and receipt are
available; it must not infer Initiative-wide approval from a slice launch.
Missing approval, enrollment or issue inventory stays visible as a bounded
hold or pending result.

Use existing committed-blob handling from `checkpoint.py` and digest checks
from `render.py`. Read regular bounded blobs from the authorized commit and
work no broader than the approved artifact inventory. Recheck the relevant
record and approval pins before returning the proposal. For a Gate Commit
triggered from an active checkout, also recheck the task head. For a verified
delivery event, resolve the saved source and proof by cycle ID instead of asking
the current checkout for its active cycle. Dirty files, symlinks, moving refs,
unsupported record shapes and replaced authority cannot substitute for pinned
facts. Project the current whole outcome; do not accumulate state by blindly
applying the last event.

## Event and decision contract

| Notification | Evidence to consume | Required preview behavior |
|---|---|---|
| Approved Initiative grouping | Persisted, exact Discovery authority plus separately approved tracker bindings | Preview one To Do proposal per approved Story group. Repeated slice launches reuse the group. Missing grouping authority holds. |
| Successful standalone registration | Saved matching Cycle Record, approved standalone policy and work binding | Preview In Progress unless opted out. Preflight, low-level record creation without the required authority, and rejected registration produce no eligible event. |
| Successful Gate Commit | Saved cycle-owned commit, completed gate dispositions, and current task head | Recompute progress for the affected outcome after lifecycle locks close. Failed or superseded commits cannot advance the proposal. |
| Review or publication | Saved review state or verified publication snapshot bound to the correct cycle | Evaluate In Review when applicable. Draft, ready, failed CI, and awaiting-merge evidence cannot establish delivery or operator-declared impediments. |
| Verified delivery | Existing authenticated completion proof accounting for the cycle's work | Recompute whole-Story acceptance and pending corrections. A merged observation without source proof, or a legacy publication-time completion, cannot yield Done. |
| Explicit sprint refinement | Approved reporting period and attributed evidence, including all-state coverage | Preview split, carry or missing work through the same planner. Run no board mutation and assign no points. |

Use a small immutable notice carrying its kind, exact record locator and
expected revision or proof identity. Keep artifact bytes, credentials, private
ticket details and human prose out of notices and command diagnostics. Preview
accepts injected read authorities and returns either a bounded disposition or
the planner's proposals for the narrow scope. It does not append a Cycle Record
pass or create a durable receipt. An operator-facing diagnostic can report the
reason without echoing payloads or changing a command's stdout, exit code or
recorded result.

Reuse the native dispatcher's successful post-lock boundary. Keep the preview
consumer independent of `optional_shadow_checkpoint` and managed validation
imports. Only emitted, locked-and-saved outcomes may reach the consumer.
For event kinds without a qualified notification source, permit explicit
preview from pinned stored facts in the source harness. Do not add a polling
daemon, intercept human UI actions, or invent a Sprint or Discovery action.
Duplicate notices recompute the same result when the current evidence is
unchanged. Delayed notices may hold or recompute from a newer authorized
snapshot; they never regress publication or replay an old create. Preserve
the existing description-only fixture and do not route preview through its
mutating `PostLockOwner` or `Coordinator`.

## Acceptance and Build handoff

1. Start with a disposable registered cycle and committed synthetic declaration,
   approvals and artifacts. Prove preflight or a failed command cannot enter
   the preview. Prove a successful Gate Commit enters after the lock is released
   and hits the same planner as an explicit preview. Check begin/standalone
   admission, publication, verified delivery, review and refinement using their
   recorded evidence or pinned-source path.
2. Swap the worktree, origin, destination, selected issue, source pin or same-name
   artifact. Exercise dirty overlays, symlinks, changed committed bytes,
   duplicate or stale authority, disabled policy, opt-out, and unavailable
   inventory. Require no provider call before admission and no writes at any
   point. Verify identical authoritative output with continuous validation
   absent, disabled, or raising an advisory failure.
3. Replay and reorder approval, checkpoint, publication and proof. Preserve
   grouped Story identity, open status through intermediate merges, and
   separate closed history. A tracker-preview exception or timeout preserves
   the successful lifecycle command and its output. Confirm no fake terminal
   proof, gate changes, lookups on skipped work or native network calls.

One Lifecycle writer owns the resolver, event adapter and tests because the
CLI dispatch boundary and proof interpretation must agree. Candidate write
scope: `private_dot_config/dotfiles-ai/engineering_ticket_upkeep/`,
`dot_local/bin/executable_dbsctrctl` for the bounded dispatch seam,
`tests/test_engineering_ticket_*.py` and the Lifecycle changelog. Coordinate
the shared CLI path with delivery and validation owners before editing. Keep
their workflow, queue, CI, enrollment and result-authority code out of this
slice. Guarded upkeep and distribution wait for the preview interface.

Use the frozen Python 3.14 test group and repository pin in `uv.lock`.
Compile changed Python, run scoped `ty check` with
`--extra-search-path private_dot_config/dotfiles-ai`, and run the affected
engineering-ticket, lifecycle, Initiative, post-lock and verified-merge
tests, plus the repository's
[publication checks](../../specs/dbsctr_v3_lifecycle/features/early-delivery-checks.md).
Exercise retired fixture callers for compatibility. Retain native CI.

The [applicability plan](ENROLLMENT.plan.json) selects Python and Security work.
Domain, Behavior, Spec, Contract, Test-driven
Implementation, Refactor, Review/Integrate and Maintain/Retire are required.
Release, Deploy and Operate are inapplicable: this slice neither releases a
separate package, activates a consumer, nor runs a service. Removal of the
preview and its call site restores previous behavior without data migration.
The operator selected a draft PR to `main` for this cycle. Preflight with
`--delivery-intent draft_pr --integration-mode draft_pr` and the plan's
`verified_merge` contract. Publication leaves the cycle awaiting protected
review, merge and verified delivery. Ready publication remains the default
for subsequent slices subject to qualification.

## Visual Evidence

| Concern | Classification |
|---|---|
| Boundary and data/trust | required: flowchart below |
| Interaction and state | required: event table above and post-lock order below |
| Schema | not_applicable: immutable in-process notices; no durable schema change |
| Dependency/deployment | required: Initiative dependency diagram and Build handoff |
| Quantitative | not_applicable: the slice makes no throughput or capacity claim |

**Where does the preview get authority, and what can it affect?**

```mermaid
flowchart LR
    accTitle: Advisory Story preview
    accDescr: A successful saved lifecycle result can notify an independent preview after locks close. Trusted enrollment and pinned evidence govern the planner. The original result is returned unchanged.
    L[Saved lifecycle result] --> R[Return original result]
    L -->|After lock release| N[Notification]
    P[Trusted enrollment and committed evidence] --> B[Resolve and recheck binding]
    N --> B
    B -->|Authorized complete facts| S[Offline planner]
    B -->|Missing or conflicting facts| H[Hold or pending]
    S --> A[Read-only proposals]
```

**Text Equivalent:** A saved lifecycle result has an independent return path.
Only after its locks close can a notice reach the preview. The resolver checks
trusted enrollment and committed evidence. A complete authorized input reaches
the offline planner; missing or conflicting facts yield a hold or pending
disposition. Neither branch writes to a provider or changes the lifecycle
result. Lifecycle owns this diagram and the event table, and updates both when
the event scope, trust boundary, or dispatch order changes.
