# DBSCTR Delivery Lifecycle

## One pull request per local wave

Discovery amendment, 2026-12-20 · [contract and Build handoff](../../specs/dbsctr_v3_lifecycle/features/local-waves.md)
· [first source plan](LOCAL-WAVE-SOURCE.plan.json) · [ledger](MANIFEST.json).

Today each eligible batch member has already opened a draft. In the proposed
workflow Discovery groups changes that can be reviewed and rolled back
together. Each slice keeps its own Worktrunk checkout, checks and review.
The Git owner combines the approved local results in order, qualifies the
combined change and opens **one draft** after approval. CI checks the actual
PR candidate and runs any outstanding work. A late slice waits for another
wave. Four members would trigger one initial PR run instead of four; measure
total executions and elapsed time separately.

**First Build:** `local-wave-source` only. Prove that a reviewed, unpublished
GitHub result can be retained and verified offline. The support change itself
uses today's supervised draft and verified-merge route. This proposal creates
no enrollment, CI authority or live landing right.

| Path | Owner and entry condition |
|---|---|
| Source → composition | Lifecycle owns Git custody and Worktrunk integration. Start with the delivered offline claim; keep one writer for shared lifecycle files. |
| Evidence → supervised publication | The validation owner and the governed consumer qualify independently, in parallel. Each must prove both exact and selective reuse for its own rollout. Lifecycle consumes their decisions. |
| Linux adoption | Distribution qualifies Omarchy and RHEL and enables the new default only for the exact approved repository. OpenCode retains session ownership. |
| Protected delivery | The existing coordinator orders one PR per wave. Automatic landing stays blocked pending ordinary merge-commit support and provider rejection of concurrent base movement at the merge boundary. |

**Text Equivalent:** Local source proof comes first. The two validation
owners can work independently. Each rollout needs composition, its own
evidence and supervised publication qualification. Protected landing has a
separate, later approval. Lifecycle maintains this summary with the linked
contract and ledger whenever prerequisites change.

For waves, this amendment takes precedence over earlier individual-draft,
rebase, administrator, branch-rewrite and immediate-cleanup provisions below.
Leave existing agreements, ordinary draft selection and other Initiatives
intact. Private consumer contracts stay in their own repository.

## Local Git and shared landing

For #452, [the frozen batch contract](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#frozen-batch-claim)
defines how to land an ordered set of completed sources once, even across
interruption. The [Build handoff](INTEGRATION-COORDINATOR.md#offline-shared-landing)
maps the work to existing local custody, the evidence interface and the
separate protected target owner. [Applicability plan](SHARED-LANDING.plan.json)
· [Readiness ledger](MANIFEST.json) · INT-117–INT-135.

**What if checks finish after the caller exits?** INT-126–INT-130 extend
`shared-landing-offline` with [candidate retention across polls](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#candidate-retention-across-polls).
Git keeps one exact merge for the current member. A later call can use the
result for that commit even after restart, without depending on cross-commit
receipt reuse. The [acceptance cases](INTEGRATION-COORDINATOR.md#candidate-persistence-follow-up)
use injected results and real local Git objects.

**Delivered:** `shared-landing-offline` in #473 (`53be5bba`), #477
(`4889ae6f`), #484 (`c07d5935`), #489 (`aaa67ed5`), #491 (`a56a437c`)
and #497 (`60ea2ec4`). INT-131–INT-135 cover Git ref modes, unreadable
stores and the position reported during origin outages. Ten source and
follow-up cycles completed with eight required gates passed and no exceptions
per cycle. The [lifecycle changelog](../../specs/dbsctr_v3_lifecycle/CHANGELOG.md)
records the individual changes. Acceptance used disposable Git repositories.
Real evidence production, cross-clone exclusion and provider enforcement
remain open under #452. Reissue affected receipts after any manifest change;
existing registrations keep their original authority.

## Rebased delivery amendment

[Rebased delivery and validation handoff](REBASED-DELIVERY.md) records the
operator-approved context map and narrowed first source slice: preserve original
phase evidence, verify rebased commit correspondence and support guarded cleanup.
The existing Dagger work owns later queue/CI feedback adoption. The earlier
merge-commit-only contract below remains the legacy route. The new proof has
source implementation; verified integration and managed qualification remain
separate. MANIFEST.json owns readiness.

This Initiative makes successful DBSCTR delivery converge back to a clean base
checkout without requiring operators to reason about stale feature branches and
worktrees. Automatic merge remains disabled unless machine-local Chezmoi policy
enables it.

The coordinator repository is `Saltiola7/dotfiles-ai`. The canonical machine
ledger is [`MANIFEST.json`](MANIFEST.json).

## Canonical Continuation Discovery

The operator also approved same-repository canonical-session continuation across
the existing lifecycle, OpenCode and distribution contexts. Its decisions,
source evidence, proposed contracts, acceptance and reopened readiness are in
[`CANONICAL-CONTINUATION.md`](CANONICAL-CONTINUATION.md). This is not delivered
behavior by itself or an implementation approval. The continuation slices do not depend on
automatic merge. Native session identity remains unchanged; execution-target
selection is separate from conversation home.

### Checkout-Independent Continuation Correction

The operator approved the three-context corrective scope in
[CHECKOUT-INDEPENDENT-CONTINUATION.md](CHECKOUT-INDEPENDENT-CONTINUATION.md):
source-independent record validation, stable worktree identity, explicit release
of unfinished-cycle selection, reachable diagnostics, and qualified host/live
recovery. Core source merged in PR #178; the adapter specification is ready against
that dependency. Rollout remains captured, and independent review must finish
before rollout or live v2 activation. Adapter launch needs its own fresh feasibility
and exact approval. Neither source merge nor restart establishes installed controls.

The prior cycle-session retirement journey below remains the automatic-delivery
scope. Reconcile `base-session-handoff` before promoting it so that it does not
require replacing conversations already rooted in a canonical checkout.

### Visual Evidence

| Concern | Decision |
|---|---|
| Boundary | not_applicable: continuation authority is represented in the linked Discovery contract, not duplicated here |
| Interaction | not_applicable: handover ordering is canonical in the linked Discovery contract |
| State | not_applicable: the manifest and linked transition table own readiness and runtime states |
| Data/trust | not_applicable: the linked contract owns private evidence and native-session boundaries |
| Schema | not_applicable: this index defines no storage schema |
| Dependency/deployment | required: delivery dependency tables below and in the linked Discovery contract |
| Quantitative | not_applicable: no measured comparison is claimed |

The Initiative owner updates these references when scope, ownership or dependency
changes. **Text Equivalent:** Automatic merge, its configuration and legacy
base-session handoff remain sequential. Canonical continuation follows a separate
core-to-OpenCode-to-rollout dependency chain, with no automatic-merge prerequisite.

## Success

- An enabled cycle creates a ready pull request and binds every merge action to
  its exact head commit.
- Normal repositories use GitHub auto-merge and retain branch protection.
- Administrator merge runs only for an exact configured repository after all
  required checks report success.
- A verified merge fast-forwards a compatible clean base checkout, then removes
  only the clean DBSCTR-owned cycle worktree and branch.
- Dirty, changed, diverged, unmerged, failed, or ambiguous state remains
  untouched and reports a bounded blocker.
- Control returns to a stable base-checkout session after the cycle session
  exits; session identity is not silently rebound to another repository path.

## Context Map

| Context | Responsibility | Dependency |
|---|---|---|
| `dbsctr_v3_lifecycle` | Merge policy, exact-head verification, post-merge synchronization, and safe cleanup | None |
| `dotfiles_ai_distribution` | Chezmoi policy rendering and unattended maintenance invocation | Lifecycle delivery contract |
| `opencode_control_plane` | Stable base-session handoff and cycle-session retirement | Lifecycle and distribution runtime |

The user approved this complete context map and automatic-after-CI policy on
2026-08-29. Administrator merge is restricted to an exact repository allowlist.

## Delivery Slices

| Slice | Execution owner | Outcome | Depends on |
|---|---|---|---|
| `verified-merge-core` | `build` | Disabled-by-default exact-head merge and post-merge cleanup primitives | None |
| `chezmoi-delivery-policy` | `build` | Machine-local opt-in and exact administrator repository allowlist | `verified-merge-core` |
| `base-session-handoff` | `build` | Return control to the stable base checkout after verified cleanup | `chezmoi-delivery-policy` |
| `canonical-continuation-core` | `build` | Delivered isolated core; live enrollment remains off | None |
| `canonical-continuation-opencode` | `build` | Delivered adapter and native same-conversation qualification | `canonical-continuation-core` |
| `canonical-continuation-rollout` | `build` | Delivered to host and configured guests with native qualification | `canonical-continuation-opencode` |
| `checkout-independent-continuation-core` | `build` | Delivered core source in PR #178; independent review deferred until before rollout/live v2 activation | `canonical-continuation-core` |
| `checkout-independent-continuation-opencode` | `build` | Typed release/diagnostics and qualified same-session routing | `checkout-independent-continuation-core` |
| `checkout-independent-continuation-rollout` | `build` | Compatible targeted host deployment and live release/reattach recovery | `checkout-independent-continuation-opencode` |
| `shared-landing-offline` | `build` | Frozen local selection, one retained candidate per member, polling and restart without duplicate effects | Existing #455 custody; independent of hosted adapters and CI cutover |

## Safety Boundary

`--admin` is not a global fallback. It is valid only for an exact configured
repository after GitHub reports every required check successful. Missing policy,
authentication, checks, merge identity, checkout identity, or ancestry fails
closed. Automatic delivery never force-pushes, resolves conflicts, resets a
checkout, removes dirty work, or bypasses failed or pending checks.

## Non-Goals

- No universal administrator bypass.
- No squash or rebase merge support in the first delivery contract.
- No mutation of repositories that do not opt in.
- No attempt to move one OpenCode session identity between worktree paths.

## Durable coordination amendment

The [runtime adapter amendment](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md)
now consolidates the unstarted lifecycle, Actions and distribution source into one
`integration-runtime-adapters` slice after the delivered offline core. The operator
authorizes subsequent two-target activation and guarded enrolled task-head refresh;
native qualification and explicit credential delegation still precede enablement.
The historical no-force restriction remains for default/control refs and unrelated
work. Dagger stays a separate shadow workstream. Source-cycle completion, remote
delivery, post-merge validation and local outcome acceptance remain distinct.

[INTEGRATION-COORDINATOR.md](INTEGRATION-COORDINATOR.md) extends the approved
context map with one shared GitHub-hosted coordinator and per-repository adapters.
Its first release preserves current CI triggers; Dagger stays a separately opted-in
shadow observer. The current delivery work owns coordinator/native adoption; the
validation owner consumes the handoff. Source, personal installation and hosted
activation remain distinct. Earlier merge-commit-only and cleanup assumptions
remain historical contracts, not authority for the new rebase coordinator.
