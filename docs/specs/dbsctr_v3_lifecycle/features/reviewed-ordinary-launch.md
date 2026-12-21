# Reviewed ordinary launch

Implements [the moving-base launch contract](../../../initiatives/dbsctr-moving-base/LAUNCH.md).
Build prepares an exact ordinary Initiative launch. OpenCode owns operator
provenance, permission, withdrawal and the effect fence. Lifecycle owns
material comparison, checkout movement, reservation and registration. Worktrunk
owns allocation. Delivery and installed qualification have separate owners.

## Visual Evidence

**Which decision can move which checkout?** Boundary, data/trust and schema
require this private record flow. `ordinary_launch` is a private coordinator
module. `dbsctrctl` supplies native Begin, Git and provider operations. No new
command, environment switch, public receipt or startup trigger exists.

| Producer and record | Consumer and binding |
|---|---|
| Build: `ordinary_launch_member` | One read-only preview per clean linked checkout. Include explicit local/off or draft_pr/draft_pr intent, account and upstream, immutable source and floor, plan, scope, dependency snapshot, write set, shared resources and validation inputs. The fixed limits permit one forward move per turn, one registration, zero repairs and no live or protected operations. |
| Lifecycle: `proposal` v1 | The complete sorted set of 1–64 unique members by content digest. Keep bounded member objects and complete selection together for presentation. The operator reviews every member including the floor, impact and stop rules before deciding. |
| Native owner: `resolve_review_proof` | Only `verified` with the original `reviewed_launch` request, challenge, proposal digest and decision ID admits retention. Resolve again inside the owner fence before effects. Keep the original binding in private custody without a clock deadline. Missing proof means `review_unavailable`. |
| Build: `Request(1, reference, member, generation)` | Private lookup selects the exact member, initially generation zero. Current workflow reuse policy, permission, execution capabilities, dependencies and impact must still be proved. No caller-supplied arguments on continue. |
| Lifecycle: private claim journal | Ordinary Begin, draft batches and Auto share claim exclusion. Publish a new database, its device/inode anchor and event schema together. Only an authorized ordinary claimant can finish initialization. Readers never repair custody. |
| Lifecycle: append-only attempt and registration proof | Under checkout and cycle locks reserve against the shared claim inventory. Bind the generation, previous head, observed target, actual fresh launch and effect intent before writing. Keep immutable provenance in common Git custody. Cycle `initiative_approval` v5 uses `reviewed_launch`, `launch_digest` and `authorization_digest`. Historical checks need neither the live owner nor renewed consent. |

**Text Equivalent.** A decision covers a closed list. Execution replaces
stale observations, never reviewed terms. The owner must serialize withdrawal
with effects and attest current permissions, disjoint impact and unpublished
provider refs. A missing or ambiguous capability holds the member. Keep raw
identity, paths and evidence private. Existing exact approvals, managed grants,
follow-ups, stacked work and restart checkpoints retain their own protocols.
All claimants consult the same inventory. Preserve existing database identities
and reservations across retries, including when the launch owner is offline.

**What may a retry do?** Interaction and state require these scenarios.

| Given | When | Then |
|---|---|---|
| No qualified decision or a different subject | Continue | Hold before a Git write. Never infer approval from a message, route, timestamp or permission. |
| An unrelated member waits for a prerequisite | Prepare, refresh or perform the final receipt check | The selected member can proceed. Require its own prerequisite closure to be delivered and verified at the observed target before effects. Preserve conflict and committed document deferral checks. |
| Initialization stopped before a claim | Inspect an empty private directory or a verified, pristine execution database without the ordinary schema | Readers see no claims. Under shared exclusion a verified ordinary claimant can finish setup without replacing an existing database or its anchor. |
| Missing or inconsistent custody, including a database without its anchor | Inspect or claim | Hold every writer. Preserve the evidence for reconciliation. Never infer a new anchor from the remaining database. |
| SQLite fails | Read or persist a claim | Stop before any new effect. After a possible advance or registration return `uncertain` and reconcile on a later turn. |
| A stale generation, busy resource or foreign checkout | Claim | Observe or wait; do not refresh first. Independently owned disjoint work remains eligible. |
| A reviewed floor or last proven advance | A descendant arrives before import, including during final verification | Compare raw ancestry, prospective import and current committed material. After proving independence, pin and fast-forward once. Repeat native checks, fresh exact preflight and final comparison. |
| An approved import path disappears from the plan | The destination already has the exact mode and blob | Omit only that object. A different object, deletion, changed contract, validation input or unclear impact requires review. |
| A prior advance this turn | Another tip appears | Record `waiting_base` with the latest observation. A later authorized turn uses the next generation; no internal polling or timeout release. |
| An effect might have run | Interruption or changed base during import | Return `uncertain`. Reconcile native objects and durable records first. Never reset, repeat an import or infer success from silence. |
| Matching durable registration | Lost reply, restart or later withdrawal | Return the recorded cycle once verified, without another effect. Preserve the proof after completion. |

**Text Equivalent.** An unrelated wait cannot veto an eligible launch.
Every selected prerequisite and conflict still matters. Only proven unused
storage permits initialization. Unverifiable storage blocks admission.
Before effects, stale evidence costs another check.
After a possible effect, only verified readback can advance the attempt.
Registration consumes one member. A material change requires a replacement
decision for affected work. No migration of existing grants. To retire, stop
admission, reconcile pending effects and retain historical readers and private
evidence with their cycles. Rollback must preserve those readers.

Dependency/deployment is **not_applicable: paired rollout has its own
[qualification contract](../../../initiatives/dbsctr-moving-base/QUALIFICATION.md)**.
Quantitative is **not_applicable: attempt limits are invariants**. The lifecycle
owner updates both tables and Text Equivalents when records or guards change.
Verify with `pytest tests/test_ordinary_launch.py tests/test_ordinary_launch_authority.py
tests/test_draft_worker_batch.py tests/test_discovery_approval_reuse.py
tests/test_ordinary_begin_restart.py tests/test_initiative_cli_approval.py
tests/test_worktrunk_registration.py` and the typed Forgejo fixtures.
