# Local Git waves and one supervised draft

[Delivery Lifecycle](../../../initiatives/dbsctr-delivery-lifecycle/README.md)
· [manifest](../../../initiatives/dbsctr-delivery-lifecycle/MANIFEST.json)
· 2026-12-20 · proposed for #452.

**Build boundary:** `local-wave-source` is ready for preflight. It proves
unpublished source custody in disposable repositories. The later sections
set acceptance criteria for separate slices. No current command, installed
default, permission or protected check changes through Discovery.

## What changes for a developer? (INT-136–138)

Today `completed_deliveries` requires a completed `draft_pr` with an exact
published head. Combining four such drafts cannot avoid their initial CI
runs. A **wave** is an ordered group of independently reviewed slices with
one purpose, one repository, one target ref and one rollback decision.
Discovery names the members before development. The operator reviews their
order, dependencies and scope. Each member keeps its own lifecycle evidence.
Only the combined head is proposed for publication.

**Who may change what?** These boundaries apply to each enrolled repository.

| From → to | Contract |
|---|---|
| Discovery → Lifecycle | Approved membership and dependency kinds, context homes, write sets, shared resources, review and rollback boundaries. One owner per overlapping path, fixture, output or shared writer. |
| Worktrunk → Lifecycle | One clean, code-only linked checkout per writer and a separate integration checkout in the same Git common directory. Use [native allocation and preservation](worktrunk-native-workspaces.md) and [activated storage policy](../../dotfiles_ai_distribution/features/workflow-storage-policy.md). |
| Git owner → validation owner → Git owner | Git pins each candidate. Validation executes or proves work and returns a verifiable decision. Only Git advances the local integration ref. |
| Publisher → protected coordinator | One approved head and one draft. The existing FIFO owns the sole live target slot. Validation owns no merges. OpenCode owns sessions and routes findings to the original task. |
| Distribution → enrolled host | Install an approved generation and exact repository policy. Each consumer retains its own CI, accounts, access rules, budgets and rollout records. |

**Text Equivalent:** Discovery selects work, Worktrunk supplies checkouts,
Git combines the results and validation reports what passed. The publisher
opens one draft. Only the existing coordinator may advance the protected
target. Distribution enables each repository separately.

## First slice: a verifiable unpublished result (INT-139–143)

The new **local source** is a reviewed result bound to one approved wave.
It authorizes consideration for composition only. Keep the existing
[draft contract](draft-merge-completion.md), GitHub schemas through 5,
[Forgejo schema 6](forgejo-local-registration.md), `--stacked-on`, draft worker
batches and [published-source claims](integration-coordinator.md#frozen-batch-claim)
unchanged. A branch, Git note, historical `local` intent, PR status or
free-standing JSON receipt cannot become a local source.

**What identifies a result?** Use closed, versioned private records under the
existing lifecycle owner. The following are required bindings, reusing
existing receipt, Git, gate and profile fields where present.

| Record | Identity and cardinality |
|---|---|
| Wave plan v1 | One wave ID, canonical GitHub repository, full target ref, ordered list of 1–32 distinct Initiative slice IDs and declared edges. Each member has one context, write set and shared-resource assignment. Bind the committed plan as an Initiative artifact. Compute the manifest, artifact and plan digests outside the document they identify. |
| Member registration | One native Cycle Record per admitted member. Reserve schema **7**, `delivery_intent=local`, `delivery.mode=wave_source`, with an explicit wave binding. Require the approved Initiative receipt, source commit, launch and plan digests, profile blob, risk, policy generation, wave digest, member position, cycle ID, repository, common directory, worktree identity, full task ref and upstream. Bind the comparison base separately from the exact starting commit and any prerequisite result digests. |
| Local source v1 | One immutable result for that registration: member binding digest, start, head, tree, ordered own commits, approved import identity if present, gate and review evidence digests, completion time and private retention ref. The enclosing record moves from `active` to `source_ready`. Record no PR number, publication, protected completion or delivery timestamp. |
| Consumer | Resolve exactly one result by repository, common directory, wave, member, cycle, ref and head. Recheck intrinsic record validity and live Git custody before use. Return the bound identity or a bounded refusal. Ambiguous or unreadable inventory cannot establish eligibility. |

**Text Equivalent:** A plan contains one or more members. Each approved
registration can produce one immutable result. A reader must find that
result in its original checkout and verify its exact commit and evidence.
An older reader must refuse the new schema before mutation.

Use the existing canonical digest and owner-only file conventions. Reject
unknown versions/fields, duplicate keys or IDs, malformed types, unsafe
paths, partial data and mismatched filenames. Never store raw logs, account
secrets, private paths or session identities in tracked plans or PR metadata.
Keep local evidence and original commit objects reachable through interruption.

**Which transitions are safe?** The first Build exercises the following
internal operations with approved registration inputs supplied by a
controlled fixture. Use real Git objects, locks, evidence and file writes.
No production launch switch, enrollment, network, mock pass in the live
reader, or change to the existing batch source selector belongs here.

| Given | When | Then |
|---|---|---|
| A clean registered linked checkout, a matching approved member and an exact start | Validate the registration | Match the native checkout, branch, comparison base, receipt, profile, policy and write scope. Refuse a primary, detached, foreign, already-owned or dirty checkout, unknown ahead history or changed approval. |
| An active member | Seal its source | Under existing mutation and target locks re-read ownership, active pointer, record and Git state. Verify required gate envelopes and independent review, current profile, amendments, artifact reviews, graph/data obligations, approved imports and exact ordered history from the member start. Require passing applicable checks. A waiver supplies no successful execution. |
| A validated result | Retain it | Pin the exact head with create-only Git ownership before recording `source_ready` atomically. Retire only the matching active pointer after durable readback. A ref alone never proves readiness. |
| A crash after pinning or recording | Resume the same operation | Reconcile the exact owner, expected object and record under lock. Finish an attributable partial write once or hold for inspection. A matching retry returns the original result; conflicting pins, pointers or records stay intact. |
| A retained result | Inspect, consume or attempt ordinary delivery | Recheck the original ref, pin, commit, tree, ordered history and current bindings. Hold on drift. Refuse ordinary push, PR creation, merge, external completion, later gate edits and automatic removal. No fetch, credential lookup or remote effect during sealing or inspection. |

**Text Equivalent:** Validation precedes retention, retention precedes the
durable source result, and pointer release comes last. Recovery may finish
the same verified operation. Any uncertain ownership or changed input holds
the result. A successful local source has no remote delivery authority.

**Red first:** in disposable Git reproduce the inability to admit an
unpublished reviewed member while keeping `completed_source` strict. Prove
the new internal route succeeds for a valid member, with zero provider
requests and zero changes to the comparison ref. Test `main` and `master`,
missing and duplicate records, substituted same-tree commits, changed
review/evidence, foreign clones, malformed plans, unrecorded commits, two
concurrent sealers, pruning, every interruption above and an older reader.
Assert original record bytes, refs, pointer ownership and effect counts on
refusal. Exercise existing draft, local-only and frozen-claim recovery.

## From the plan to one draft (INT-144–149)

**When can work advance?** The following sequence governs later slices.

| Step | Required observation and effect |
|---|---|
| 1. Start | Resolve the exact enrolled repository and target from trusted policy. Bind the reviewed plan to one clone. Worktrunk supplies each task and integration checkout. Preserve hooks and data controls. Refuse missing policy, unknown overlap, cyclic or out-of-order prerequisites. Do not infer `origin/main` or allocate through raw Git. |
| 2. Release a dependency | A code-only edge allows B to start at A's pinned, validated and reviewed local result. Verify B's own commits relative to that start. Multiple prerequisites require one proven starting lineage containing every pinned result; otherwise wait. A changed A invalidates dependent readiness transitively. A merge, release or deployment edge waits for independent proof of that event; split such work across waves. |
| 3. Freeze | Preview the complete ordered composition without moving the ref. Refuse conflicts, scope or Graphify mismatch, extra, absent or reordered members. Bind approval to plan, actual target base, starting tip, generation, full refs, exact source digests and heads, preview and validation policy. Recheck after acquiring exclusion. Late C remains eligible for a later wave. |
| 4. Advance locally | Retain one exact merge with ordered parents `[actual predecessor, member head]` before requesting evidence. Require a fresh decision for that position. Preserve the [authorization, intent, seal and recovery protocol](integration-coordinator.md#candidate-retention-across-polls). Do not replay a lost success or substitute a merge with identical tree and parents. |
| 5. Validate the wave | Finish required generated outputs and data evidence first. Run the mandatory pre-PR checkpoint below against the final combined head and current target. Revalidate the binding immediately before each effect. A changed head, base, policy or membership invalidates the affected approval and decision. |
| 6. Publish once | After separate exact-head approval, publish only the integration branch and create one draft. Bind intent to repository, target, branch, head, wave and generation. Reconcile a lost push or create response by native readback. Hold if ambiguous. Never push member branches, duplicate a PR or force-update a branch. |
| 7. Verify delivery | Recompute CI on the actual PR or merge-group candidate. A draft, a protected merge, post-merge checks and each member's approved completion receipt are separate facts. Verify the native introducing PR, exact source lineage and final result before attributing inclusion to any member. |

**Text Equivalent:** B may build on reviewed A before publication. Freeze
the whole plan, qualify each successive merge, then check the final head
before publishing a single draft. Re-read uncertain effects before retrying.
Later CI, merge and individual completion each need their own evidence.

Acceptance: freeze `[A,B]` at O, leave C out, lose A's reply and recover
twice. Count exactly one A writer and movement. A result for B at O must
wait. Only B qualified on A's actual landed object may advance. A changed
prerequisite or confirmed failure returns to its original writer; retain
the proven prefix and resolve uncertainty before closing the generation.
Require fresh approval for a replacement plan. Also demonstrate four local
members, zero member pushes and exactly one draft, including a restart
between provider acceptance and recording the PR.

## Mandatory pre-PR validation and reuse (INT-150–153)

This is a **wave publication condition** in both repositories. It leaves
each member's lifecycle gates intact. Use affected checks at selected
committed milestones, especially before releasing a dependent. A governed
remote runner may receive unpublished code only after separate approval
of source scope, access, privacy, resource limits and retention. Join
identical work through the validation owner. A local-only result stays local.

1. Recompute the entire repository PR plan for the combined candidate,
   including required current-base checks and any forced full run. Execute
   all pre-publication obligations or prove their inputs. Identify checks
   requiring a hosted event separately; retain every native obligation.
   A missing producer, unknown scope, pending or failed required result
   blocks publication. No advisory fallback can satisfy this checkpoint.
2. Under #453 keep each execution immutable. Compare per-check source and
   relevant base content, tests, selection rules, dependency closure,
   definition, runtime, platform, tool/image pins, trust and coverage.
   Require producer, run, job, attempt, result and evidence digest. Keep a
   positive equivalence proof for every reused execution. Re-run affected,
   missing, stale, untrusted or unsupported work on a qualified runner.
3. Issue a fresh decision covering exactly the current obligations for
   **each** local merge, final wave, PR and merge group, even at an unchanged
   head. Bind repository, ref, base, head, tested commit/tree, ordered parents,
   plan, policy, producer and generation, plus claim/position, wave or
   protected ticket as appropriate. One current success per required check.
   A skipped required job, cache hit, old green status or tree match cannot
   qualify a candidate. Keep independent audits and non-reusable checks.
4. Pass only an opaque, verifiable reference to CI. CI resolves its own
   candidate and plan, verifies provenance independently and runs outstanding
   checks. Missing evidence falls back to ordinary required execution; if
   that cannot run or fails, block. Preserve native checks, security analyses,
   attempts, review, post-merge checks and the qualified producer identity.

The [current protected CI reader](protected-ci.md) rejects reused and
reference decisions. Keep that behavior for v2. Require a separately
versioned, jointly tested producer/consumer contract before admitting
equivalence proofs. Never clear a reuse flag to pass an old reader.
The first reuse rollout must prove **both** exact combined reuse and
selective reuse across unrelated base movement. Test relevant base changes,
partial coverage, producer or plan drift, forced runs, a red base, duplicate
demand and late failures. Compare with independent fresh runs. Record
initial PR count, executions, reuse by check, reruns, queue and wall time
for matched workloads. Report base and post-merge work separately.

## Deployment and protected landing (INT-154–157)

* Qualify the two repositories in parallel against their own credentials,
  CI authorities and deployment records. Qualify Omarchy and RHEL separately.
  After explicit enrollment and passing local and supervised draft drills,
  make waves the default for new eligible work in that repository. Preserve
  explicit ordinary drafts, old cycles and a visible hold on unqualified
  wave requests. Existing `auto` preferences grant no authority.
* Before overlapping any live writer prove disjoint refs or use the existing
  [shared exclusion ledger](protected-ci.md). Use `claim_exclusion` for freeze
  and `reserve_native` for **every** remote writer, including publication and
  repair. Recheck full ref domains before each native effect and final
  decision. Unknown visibility blocks. A `refresh_only` ticket cannot merge
  or record delivery. Existing PRs need explicit adoption. Race two hosts
  and clones in both orders. Keep claims through restart and unknown effects.
  Reconcile before `release_exclusion`. A local lock, timeout or session
  exit cannot transfer ownership.
* Keep automatic landing disabled. The current rebase adapter is incompatible.
  Require the ordinary protected merge-commit route: after specific approval
  mark the reviewed draft ready, verify current protections, reviews, checks,
  producer and candidate, then `PUT pulls/N/merge` with `merge_method=merge`
  and the exact approved `sha`. Prove the provider rejects base movement
  **during** the request under the real actor and rules. A pinned head,
  last read or queue setting alone is insufficient. No administrator bypass,
  rebase, squash, force-push or automatic branch deletion.
* Roll back by stopping new admission, dispatch and publication, preserving
  outstanding reservations and reconciling effects. Restore ordinary draft
  selection for new work through the policy owner. Preserve logs privately,
  pinned sources and successful worktrees for at least 24 hours; pending,
  dirty, unmerged or uncertain work stays retained. Age grants no removal
  permission. Use existing preservation checks and separate cleanup approval.

## Build handoff and Gate Ledger

**Who can proceed?** The manifest records each dependency. External proof
and deployment prerequisites below also apply before promotion.

| Slice or adjacent owner | Entry, write scope and proof |
|---|---|
| `local-wave-source` | After exact approval, one Lifecycle writer owns the local source and record sections of `dot_local/bin/executable_dbsctrctl`, focused lifecycle tests, affected CLI benchmark fingerprint and lifecycle completion entry. Keep the writer and refusal tests together. Preserve the provider and worker owners' edits. |
| `local-wave-composition` | After the source slice, qualify production registration, dependency release, Worktrunk integration and versioned claim admission in isolation. Preserve existing batch schemas 1–3 and checkpoint versions 1–2. |
| `wave-evidence-admission` | After the source contract and owner agreement, Lifecycle adapts the decision reader. Validation owns #453, durable demand arbitration, executor parity and publication. The governed consumer owns its independent qualification. No duplicate executor or queue. |
| `wave-draft-publication` | After composition and evidence admission, qualify shared exclusion, the mandatory gate and idempotent single draft with controlled transports. Prove no second writer or push on restart. |
| `wave-linux-rollout` | Distribution owns installation and exact policy. Require separate deployment approval, qualified producer, live exclusion and supervised draft, rollback and restart evidence per repository and host. |
| `wave-protected-landing` | Coordinator and provider owners must prove the ordinary merge strategy and atomic freshness with native protections intact. Remains blocked for live use. Require a separate activation plan after the supervised rollout. |
| Adjacent work now | Validation and consumer owners may prepare independent evidence fixtures and provider owners may assess native guards. Worker concurrency stays with #454. Serialize edits to the CLI, fingerprints, shared tests, profiles, coordinator interfaces and ledgers. Return revision, scope, commands, results and omissions to the owning primary. |

**Text Equivalent:** Only local source custody enters this Build. Composition
and the evidence reader follow it; both precede publication. Deployment
requires separate qualification, and automatic landing has an additional
provider blocker. Other owners can prepare disjoint evidence in parallel.

`LOCAL-WAVE-SOURCE-001` · [Engineering Profile](../PROFILE.md) · critical
risk (wrong source or authority could reach protected delivery) · Python
and Security · Omarchy and RHEL · source-only `draft_pr` to `main` with
verified merge completion. No change to default profile, support floor or
checker. Use the [applicability plan](../../../initiatives/dbsctr-delivery-lifecycle/LOCAL-WAVE-SOURCE.plan.json).

| Gates | Applicability | Result | Exceptions |
|---|---|---|---|
| Domain, Behavior, Spec, Contract, Test Driven Implementation, Refactor | Required individually | Pending | None |
| Review/Integrate, Maintain/Retire | Required individually | Pending | None |
| Release | No separately released artifact | Not applicable | None |
| Deploy | No host installation or enrollment | Not applicable | None |
| Operate | No service activated | Not applicable | None |

Check the manifest, links, staged import closure and
[publication authorities](early-delivery-checks.md) before receipt and
preflight. Use a clean native task checkout on the freshly fetched base.
Stop for exact launch approval. A changed input requires a new preview.
In Build, compile changed Python, run locked `ty` for affected scope and
use `uv run --frozen --python 3.14 --group test pytest` on the complete
affected host test files before recording implementation evidence or
publishing. Include lifecycle, CLI, Worktrunk, Forgejo compatibility and
benchmark regressions as affected. Check `git diff --check` and preserve
native CI. Reopen Discovery on material drift. Publication, merge, completion
receipts and deployment require separate authorization.

## Visual Evidence

The Lifecycle owner updates these tables and their adjacent Text Equivalents
with changes to this contract or the Initiative dependencies.

| Concern | Decision and review question |
|---|---|
| Boundary | required: ownership table in “What changes for a developer?” — who can act? |
| Interaction | required: plan-to-draft sequence — when is dependent work or publication safe? |
| State | required: first-slice transition table — how does interruption affect readiness? |
| Data/trust | required: directional ownership table — where does evidence cross authority? |
| Schema | required: first-slice identity table — what binds one source to one member? |
| Dependency/deployment | required: Build handoff table — which approvals and proofs precede activation? |
| Quantitative | not_applicable: no measured savings or performance threshold determines admission. |
