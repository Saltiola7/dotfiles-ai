# One review, fresh ordinary launches

**Delivered contract · `dbsctr_v3_lifecycle` · `ordinary-launch`.** Delivered
in PR #511 at `9c0c08c4`; its missing merge, exclusion, repair and accounting
controls are assigned to [`target-turn`](COORDINATION.md). This contract
removes the race between reviewing a selected Initiative and starting its
named cycles.
The operator approves the work and the allowed forward movement. Begin still
proves the exact base, checkout and import it actually uses. No test suite,
PR update or publication is a side effect of this preparation.

## Review once

Build prepares one review of the selected graph using committed Discovery,
the [ordinary material projection](../dbsctr-auto-forge-parity/DISCOVERY-APPROVAL-REUSE.md)
and the [native decision](OPENCODE.md). Show every selected slice, dependency,
context, owner, checkout, branch, target, risk, validation, delivery ceiling,
write and resource claim, shared exclusion boundary (freeze, refresh/merge
turn, publication and repair), repair budget (explicit zero or the default
single shared repair per delivery obligation), live-effect boundary and stop
rule. Explicitly show permission to advance **unregistered task checkouts only**.
An operator never has to type a terminal confirmation, find a digest, move a
checkout or copy progress between sessions on this route.

**Review question: what can change without another decision?**

| Private record → consumer | Binding and cardinality |
|---|---|
| Committed proposal → native review | One versioned, canonical, closed list of 1–64 distinct named launches. Bind each member by digest to its full reviewed object. Respect existing bounded private-object and preview limits; reject duplicates, overflow, missing pages or unknown versions before asking. One confirmation covers the whole set, never the visible page alone. |
| Member → material comparison | Bind source and destination identities, Initiative, slice, context, cycle, exact checkout identity and task branch, trusted upstream/ref and remote, provider/account, approved base floor, source snapshot, requirements and dependency/release closure, profile, plan, risk, test/evidence policy, approved imports (paths, modes, blobs, sections, deferrals), write set, resources, route and operation limits. Use existing native identities and exact committed objects, not labels. |
| Verified decision → private custody | One immutable approval of the proposal digest by the verified operator. Bind purpose, policy, approving service and decision evidence. No elapsed-time expiry. A durable revocation, supersession, completion or material change prevents further use of the affected authority. A replacement never overwrites history. |
| Approval + member → execution journal | One consumable registration per named member, not one attempt per approval. Persist the reservation, observed tips, checked-out head, attempt generation, exact launch digest, effects and outcome. Multiple observations or failed preparations do not create another launch. |
| Exact registration → Cycle Record | Bind the actual comparison base, exact fresh launch, import provenance, member and approval evidence. Use a distinct versioned proof method. Do not label it `interactive_cli`, `agent_confirmed`, existing `discovery_reuse` or `initiative_auto`. Preserve historical verification after revocation. |

**Text Equivalent.** Only the verified decision covers the fixed member list.
The controller may replace stale preparation evidence, never change who or
what was approved. Successful registration consumes just that member. A
short-lived credential, reservation, proof or execution capability must still
be current. Reacquire only under existing authority; never extend an expired
grant, migrate an old approval or bypass a revocation. No timeout releases a
writer. The material record and the execution journal have separate digests.

## Ordinary Begin boundary

Keep the current `begin --preflight --review-discovery`, `discovery-approval`,
exact terminal and `--approval agent-confirmed` semantics. No reinterpretation
of an old chat response or stale `--expected-launch-digest`. The new path is
a private composition of native Begin under a qualified owner, not a flag
asserting that the caller verified an operator.

Use a versioned internal request `(decision reference, member, expected
generation)` resolved by that owner. Resolve the original review and current
revocation state from trusted custody. Derive ordinary Begin arguments from
the reviewed member and current committed evidence. A reference, session ID,
environment variable, saved shell permission or caller-supplied JSON cannot
establish authority. With missing native proof, report `review_unavailable`.
Offer current exact review separately; never silently downgrade delivery.

`ordinary-launch` owns this consumer, the current-base preparation and Build
guidance. It must be testable without an enrolled controller. `review-proof`
owns the other side of the interface. When both are available, Build presents
the selected review once, resolves its recorded choice and runs the eligible
ordinary members through this same boundary. On “continue”, use the exact
selection linked to the task; ambiguous matches require a choice, never a
search for any usable approval. Include this handoff in the managed Discovery
and DBSCTR instructions. Keep the live route disabled until the native proof
and installed consumer have been qualified together.

Apply only to fresh, supported ordinary Initiative `local` or `draft_pr`
registration, with active reuse policy and explicit mode. Preserve provider
rules, including Forgejo local-only restrictions. An ordinary member conveys
no protected delivery right. Follow-up, stacked, resume-existing, integration
authorization, managed Auto and draft batch grants retain their own protocols.
[Managed continuation](COORDINATION.md) can reuse the preparation rules only
within its separately verified assignment. Never spend both authorities.

## One attempt

**Review question: what if the target advances at each possible boundary?**

| Given | When | Required transition |
|---|---|---|
| Ready member; operator may still be reviewing other work | Preparing a review | Observe each checkout and target independently. Only read-only preflight and existing comparison fetches. No checkout movement, registration, pending writer or lock across human review. |
| A verified member is selected | Before touching the task branch | Claim once in existing custody. Under the native checkout and cycle locks re-read approval, eligibility, dependencies, policy, branch, upstream, cleanliness, worktree identity, occupancy, claims and actual target via the provider's controlled fetch. A stale observation cannot win the claim. |
| Checkout is at the reviewed floor or the last proven catch-up | Target is the same | Skip checkout movement. Recompute the current receipt and exact launch. |
| Target advanced one or many times | Fresh tip descends from the last proven head and changes are allowed | Check the prospective import and material comparison **before** moving. Pin the observed object, recheck expected old HEAD and ownership, then fast-forward once directly to that object. Recheck the worktree, profile, dependency evidence, imports and native checkout requirements, including data setup. |
| Current base and checkout agree | Immediately before registration | Obtain a fresh exact preflight. Bind its digest to this member and generation. Repeat native authority, comparison fetch, feature-ref, target and launch checks under the existing registration boundary. Require exact equality before import and cycle creation. |
| A base-only change is first seen in that recheck, before import | The attempt has not advanced the checkout | Discard stale proof. Apply the same guarded catch-up once and repeat the full current-base preflight and final checks. Never compare a partial launch or accept the old digest. |
| The base moves again after catch-up | No import or registration has begun | Return `waiting_base`, retain the verified head and approval, replace older pending observations and release the preparation turn. Retry only on a later explicit continue or independently authorized controller turn. No spin, model wake per commit or new approval for waiting. |
| A write may have happened | A response is lost, the owner restarts, or the base changes during import | Return `uncertain`. Reconcile the reserved checkout, exact old/new objects, import commit and native active/cycle records before any new effect. A matching registration returns that same result. Ambiguity holds; no second import, reset, cleanup or guessed success. |
| Two sessions, grants or retries collide | One owns a member, checkout, cycle, branch or overlapping resource | Observe the existing claim or wait. A different owner cannot refresh first and compete for registration afterwards. |
| A remote ref effect meets a frozen batch, tracked turn, publication or repair claim in another clone or host | Full refs overlap or visibility is unknown | Serialize only through the remote control-branch exclusion ledger: one expected-head CAS winner or provably disjoint full refs, unknown/empty visibility holds, and duplicate freeze/turn claims across clones are refused. Local markers are intra-clone only and cannot supply this exclusion. Launch preparation and registration remain local custody and do not write the remote ledger; target-turn enrolled publication and repair entry points, claim scope, invocation and approval-change limits, managed-ready grant recheck and tracked turn behavior follow [runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization), the [reconciliation contracts](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts), [tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting) and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion). Ordinary local `final-push` of an unenrolled cycle ([definition](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)) is exempt: it keeps local-only custody, writes no shared claim, needs no new credential and is a known threat-model gap; a claim-only publication credential remains a later GitHub pilot G2 qualification outside A3. |

**Text Equivalent.** From approval, reserve once, prove a safe forward move,
advance at most once per admitted attempt, recompute the exact launch and
register once. The preparation and registration claim in this table is local
custody; it grants no protected ref claim and does not replace the remote
exclusion ledger required before freeze, refresh/merge turn, enrolled
publication or repair. The normative target-turn entry points, owner identity
rules (authority-bound for freeze and publication claims, principal-bound for
repair claims, and no authority digest for the tracked turn) and claim/turn
rules are stated in the linked reconciliation contract. Ordinary local `final-push` of an unenrolled cycle ([definition](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)) is exempt from shared exclusion by decision: it keeps
local-only custody, needs no new credential and is a known gap in the threat
model, so it is not represented as shared-exclusion protected; a claim-only
publication credential remains a later GitHub pilot G2 qualification outside
A3. A second move waits. Before-effect refusals preserve local
work; after a possible effect, recover evidence before retry. A remote may
advance after the last observation. Record the actual verified object and leave
later reconciliation to its owner; this is not a remote compare-and-swap.

### What counts as unrelated?

- Prove ancestry from the reviewed floor through each retained advance using
  real Git objects without replacement history. Reject rewind, rewrite,
  divergence, unknown ancestry, local commits, changed tracking, published
  task refs, active cycles, dirty or unexpected HEAD, identity or claim drift.
  Do not switch, stash, rebase, force, overwrite ignored work or move the
  Discovery checkout. Worktrunk remains the allocation owner.
- Recompute material authority at both source and destination. The only
  permitted import contraction is a reviewed object **already identical**
  at the target. A new path, changed mode/blob/section, ambiguous deletion,
  conflicting change or unclear publication closure blocks before import.
  Keep requirement and prerequisite meaning pinned. Verified prerequisite
  inclusion and progress bookkeeping can advance without changing intent.
- Compare incoming changes against the reviewed write, validation and
  dependency closure and the [impact rules](COORDINATION.md#impact-and-recovery).
  Unknown impact is not independence. A changed contract, risk or right
  returns `review_required` for affected work. Base movement alone spends
  neither approval nor a repair attempt; a clean refresh, evidence readback or
  observed in-progress run spends no repair. Repairs share one remote-ledger
  reservation per delivery obligation across retries, clones and hosts, with the
  obligation ceiling derived from the reviewed grant `repair_limit` (default
  one) and explicit zero refused; local `ci-repair` consults the bound ceiling
  when an enrolled obligation exists, refuses the PR whose outbox packet is
  unreadable and refuses every repair when an unreadable packet's PR cannot be
  determined (`integration_enrolled_obligation_unavailable`); the local
  per-fingerprint `ci-repair` ledger is not cross-clone authority.
- Compare the current source via `material_snapshot` and `same_material`
  for the selected slice and its transitive dependencies. Keep the original
  source commit for audit. A new manifest revision needs a new exact receipt
  even when only verified progress changed. Never ignore a changed normative
  blob as “editorial” without an existing qualified projection.

## Source acceptance

Start from `tests/test_initiative_cli_approval.py`,
`tests/test_discovery_approval_reuse.py`, `tests/test_ordinary_begin_restart.py`,
`tests/test_worktrunk_registration.py` and provider fixtures. Use disposable
remotes and linked checkouts. Inject advances during review, both fetches,
after fast-forward and during import. Include a nonempty import, already
landed artifact, newly conflicting profile, dependency change, force update,
dirty/ignored paths, foreign work, active checkout, revocation and lost reply.
Assert exact Git objects, cycle count, provenance and zero remote writes.
Reopen with the same decision after a long clock jump and after cancellation.
Verify legacy rejection of stale exact digests and no silent conversion.
Run the [contention cases](QUALIFICATION.md) before enabling this path.

## Visual Evidence

Boundary, data/trust and schema are **required: private record flow table**.
Interaction and state are **required: attempt transition table**. Dependency/
deployment is **not_applicable: rollout belongs to the qualification contract**.
Quantitative is **not_applicable: the retry bound, one-repair ceiling and
90-minute hold are rules, not a measured comparison**. The lifecycle owner
maintains the tables and Text Equivalents here on any authority, journal,
serialization or registration change.
