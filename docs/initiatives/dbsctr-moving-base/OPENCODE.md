# One verified chat review and one shared status view

**Deferred decision proof and ready view · `opencode_control_plane` ·
`review-proof` and `swarm-view`.** `review-proof` is deferred with
`review_unavailable`: the supported native runtime has no qualified
operator-only issuer, so it does not block `target-turn`, `managed-run` or
`swarm-view`. Existing exact approval procedures remain available. The
operator makes decisions in the originating conversation. Build prepares the
proposal. Only a separately qualified native owner can attest the decision.
Swarm explains progress and outstanding decisions without owning a writer,
approval store or queue. `swarm-view` is ready for source work after
`managed-run` (#544) and precedes L3/`linux-qualification`.

## Prove the decision boundary first

The observed OpenCode v2 surface offers forms, a form reply containing an
`answer`, queued prompts and synthetic messages. The form ID, answer and
session ID establish correlation. They do not, by themselves, distinguish an
operator action from an API client. A user-shaped message is not sufficient.

**Review question: which observation can authorize another session?**

| Producer → receiver | Required evidence and response |
|---|---|
| Build → native review surface | Present the [closed proposal](LAUNCH.md#review-once), scope digest, all selected members, effects, omissions and holds. Use accessible text, explicit approve/decline actions, no default acceptance. The choice covers only displayed, inspectable material. A changed selection requires a new review. |
| Operator interaction → trusted native owner | Require an operator-only decision channel distinguishable from agent/API submission. Bind one fresh challenge to the exact proposal, original service and conversation, operator, decision ID and action. An answer before the complete review, a cancelled question or a reused challenge cannot approve. |
| Native owner → Lifecycle | Resolve the decision independently by private reference. Verify issuer, subject, purpose, exact digest, original action, unique consumption and current revocation/supersession through the trusted owner. Persist one immutable decision and its link to the approval. Never accept an agent-written receipt as evidence. |
| Resume → execution owner | A later authorized Build or controller resolves that same decision and current state. Verify the present actor, native permissions, scope and resource ownership again. No dependency on reopening chat history or copying an identifier from a terminal. |
| Decline, revoke, narrow or replace → controller | Decline creates no authority. An operator can stop the selection or a member in chat. Confirm the affected set, record the stop against the current generation and prevent new effects before reporting success. Reconcile in-flight effects. A new decision supersedes only explicitly replaced work. |

**Text Equivalent.** The operator sees the complete bounded plan once. A
trusted issuer must attest the choice independently of a message or agent.
Lifecycle stores its reference; an authorized controller verifies it at use.
Repeated delivery returns the original result. An unverified or conflicting
answer holds the work. No worker may approve itself or enlarge the plan.

`review-proof` defines a versioned, read-only resolver with outcomes
`verified`, `declined`, `revoked`, `superseded`, `unavailable` and `conflict`.
Only `verified` returns a binding to the original challenge, decision and
scope. Keep references, actor identity and raw evidence in private custody.
Unknown versions and missing, mixed or stale owner observations hold. Test
positive readback with a controlled owner and prove refusal of equal text from
ordinary prompts, synthetic messages, form/API replies without independent
provenance, agents, forwarded approvals, forks and altered subjects. Race
approval, cancellation, revocation and replay across restart.

**Capability gate.** Establish the trust boundary on the supported native
runtime before enabling any decision. If its operator and automation clients
are indistinguishable, report `review_unavailable` and reopen the issuer
design. A passing fixture or negative capability report is not successful
live qualification. Introducing another identity provider, listener or
approval service is a new decision. The current exact consent paths remain
available on their existing terms. Because A2 is deferred, `managed-run`
depends only on `target-turn` and qualifies sequential supervised execution
plus terminal-consented multi-worker `BEGIN`, `discovery-approval` and
`draft-worker-batch` routes; no native review proof or issuer is assumed.

## Coordinate without broadcasts

Use [session relay](../../specs/dbsctr_v3_lifecycle/features/session-relay.md),
[worker permissions](../../specs/opencode_control_plane/features/worker-permission.md)
and [Swarm](../../specs/opencode_control_plane/features/swarm-primary.md).
The existing controller continues without a Swarm home or an open chat.
Never choose a recipient by title, directory alone, latest activity or a fork.

**Review question: does a state change need a model turn?**

| State change → audience | Delivery behavior |
|---|---|
| Target tip, CI progress or queue position → shared view | Read the latest verified projection on demand and at safe boundaries. Coalesce by target, member, generation and reason. Zero unsolicited model turns. Preserve prior evidence in the journal. |
| Material blocker → originating owner | Show one grouped decision with affected members, reason, known evidence, missing proof and available action. Other authorized sessions can see it. A reply there is a proposal until verified by the decision owner. |
| Actionable work → assigned worker | Use the existing authorized native `/prompt` protocol: reserve the exact message ID, queue and park the initial request until registration, verify the expected inbox and consumed message on the selected service, then reconcile the return. Preserve its permission and wake budget. |
| Optional informational hint → authorized view | Only if separately supported by the relay's transport and permission checks, a queued `/synthetic` hint with `resume: false` may point to a newer revision. Its loss, duplication or forgery must not change progress. No direct send around relay restrictions; no dependency on adding this transport. |
| Duplicate, late, disconnected or missing owner → journal | Retain the outstanding decision and reconcile the original ID. No broadcast, resend on silence, automatic skill invocation, inferred delivery or fallback recipient. |

**Text Equivalent.** Show ordinary progress silently. Ask only the verified
owner when action is needed. The existing assignment protocol carries work;
synthetic text can only hint that a newer view exists. An unavailable service
produces a visible coverage gap and leaves ownership intact.

The coordinator may separately prepare [direct informational handoffs](../native-slice-builders/SESSION-COORDINATION.md#direct-and-managed-messages)
for existing owners. These use the OpenCode API outside the Swarm read
path. A `/synthetic` message cannot release a queued `/prompt`, authorize
work, wake a paused owner or stand in for verified consumption.

### Read a consistent snapshot without waking workers

`swarm-view` follows [managed-run](COORDINATION.md#continue-one-approved-run).
At `0cc25bac` the Initiative reader has retained counts and reasons, but no
observed queue position. Relay observations are checkout-scoped. Opening a Swarm home can
start a session, and the `initiative-auto status` command can remove saved
permissions at grant end. Neither command belongs in the view's read path.

| Question for one selected run | Authoritative input | On disagreement or loss |
|---|---|---|
| Which members need attention? | Use `initiative_service.read_status` and the retained assignment journal at one verified generation. Match the selected set, activation and owner before joining relay facts. | Recheck the generation after reading. Withhold a mixed snapshot. A missing owner remains unavailable. A checkout HEAD alone cannot establish a shared generation. |
| Who can act on this target? | Read queue, exclusions and tracked turns at the same pinned control tip for the enrolled target. Read turns explicitly if the control reader omits them. | Report missing fields as unobserved, including position and holder. Never infer an empty queue, a free ref or delivery. |
| Who should receive a decision? | Group by originating decision owner, target, generation and reason. Include affected members, evidence and freshness, missing proof and next action. Use the original decision reference for resolution. | Coalesce duplicate and late notices. No alternate recipient, approval by reply, implicit dispatch or new wake from a refresh. |

**Text Equivalent.** Join only matching observations. A missing field stays
unknown and a changed generation invalidates the join. The view reads a
bounded, sanitized page; it never ticks the controller, opens a home, sends a
prompt, cleans up permissions or releases a claim. The controller still runs
with no Swarm home. OpenCode maintains this table when the Initiative, relay
or control-branch readers change.

Show the selected total, per-state counts,
queue owner, observed generation and freshness, pending decisions, actual
check reuse/reruns, remaining repair budget, shared exclusion holder and exact
ref domain, tracked turn state, hold expiry and next action. For shared
exclusion show one owner per full-ref domain (freeze, refresh/merge turn,
publication or repair) only from the pinned remote control-branch ledger; a
local marker or unavailable readback is unobserved, never a free claim. The
owner identity binds enrollment and policy plus the authority digest for authority-bound claims (repair claims bind the stable repair principal); it does not prove
distinct human operators when competing clones share one operator's authority.
Distinguish unobserved from zero, unknown/empty visibility from disjoint refs,
stopped from delivered, and a draft from inclusion. Show the tracked turn in the
normal flow as `refreshing` while held, then `landed` with the verified merge
commit or `hold released` after settlement; `CI running` with exact head and run
ID appears only when `turn_ci` records a turn's first CI observation, which the
normal refresh path (closed before CI runs on the new head) and merge path
(confirmed only after qualification succeeds) do not reach. Tracked turn principal,
reuse without ledger append, `owner_changed` replacement, hold and renewal,
native rechecks, closure, first-CI-only `turn_ci` and the 4,128-record
`invalid_population` bound follow
[runtime tracked turn](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting),
[coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion)
and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger).
Read the pinned remote control-branch
ledger as sole authority; report unobserved fields, unavailable reads, absent
completion records, pending/blocked managed completion reports or completion
capacity holds as unobserved, unavailable or the exact reason rather than
implying a holder, completed delivery or active turn exists. The 16-ticket
observation window and pending/held reporting follow
[runtime completion](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#tracked-turn-and-524-accounting)
and [coordinator completion](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#ordinary-merge-commit-and-post-merge-completion);
push-check classification follows
[protected-ci behavior](../../specs/dbsctr_v3_lifecycle/features/protected-ci.md#behavior);
coordinator completion records require the 64-hex `observation_digest` and
`outcome_digest` and proof `coordinated_outcome` in
[runtime contracts](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#target-turn-reconciliation-contracts).
Completion capacity and next-admission `record_size_limit` follow
[runtime durable state](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#durable-state-retention-and-revision-lifecycle)
and [coordinator ledger](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#durable-repository-local-ledger);
the archive bound follows the same durable-state section: a loaded view carries
at most 32 archive records (`MAX_ARCHIVE_CONTEXT`), and production reads load
archive records only for requested handles and obligations whose current ticket
is not live, so the bound is not reached through the lifecycle.
Shared exclusion covers enrolled
coordinator tasks, enrolled publication through the enrolled ledger client on
`final-push`, managed `ready()` and gateway `submit` push/create/ready effects,
and the freeze claim API; the publication claim is acquired before the first
effect, held until release or settlement, not re-read from the ledger per effect,
and rechecks applicable initiative authority fence plus required tree proof
immediately before each effect, with bounded claim/release retry, surfaced release
failure and production settle for retained completed publication; managed ready
rechecks current grant before marking effect issued; publication claims reuse the
frozen-approval owner, an approval change stops the retry before any ledger call
at the retained `prepared` step and leaves the old approval's claim to an
invocation holding the old record; repair claim owner, keep/release rules and
no-read-only-reconciliation limit follow
[runtime serialization](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization)
and [coordinator repairs](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md#sourceseries-repairs-and-completion).
Ordinary local
`final-push` of an unenrolled cycle ([definition](../../specs/dbsctr_v3_lifecycle/features/integration-runtime-adapters.md#cross-clone-turn-freeze-publication-and-repair-serialization))
is exempt, keeps local-only custody, needs no new credential and is a known threat-model gap, so the view must not display it as
shared-exclusion protected; `command_batch_publish` pushes and creates its draft
PR outside shared exclusion after batch claim settles, as pre-existing batch flow
outside this slice's claim coverage. A claim-only publication credential remains
a later GitHub pilot G2 qualification outside A3.
Retain the [attention budget](../native-slice-builders/HANDOFF-RELAY.md#context-and-attention-budget),
pagination and private data boundaries. A view cannot dispatch, register,
release a claim, mutate a ref or turn a status read into a controller tick.
Keep it before L3 and `linux-qualification` so no rollout step depends on an
unproven view.

Preserve the native permission prompt for actual dispatch. One verified
Discovery review is not a saved shell allow. `yolo` may use eligible native
permission; supervised selections still ask. Never rely on a remembered
command prefix to identify a grant. Reconcile end-of-grant cleanup with
concurrent work; a lost allow can require permission again but cannot
transfer rights. Preserve Plan, General, provider and reviewer boundaries.

## Acceptance

For this selection, keep A5 Discovery in the original conversation.
Source review at `0cc25bac` verified inclusion of A4 (`a49e71e0`), the
relay send-owner cases from #545 and the worker variant rules from #546.
Preserve both later changes. After exact launch approval, assign one Sol
worker the read-only projection in `integration_coordinator/relay_view.py`,
its reader interfaces and the affected tests below. Confirm exact paths
and ownership before dispatch. Treat any required writer, shared CLI,
runtime identity or permission change as a separate review.

Exercise the projection through the existing relay reader. Use
`initiative_service.read_status` and the matching
`initiative_evidence.Evidence.snapshot` for the selected grant. For an
enrolled target, `read_control` omits the turn files: use `list_turns`
and `file_at` at its returned tip and check the tip again before emitting
the page. Withhold a changed join; when a turn alone is missing, preserve
the verified observations and mark that turn unobserved.

Exercise the managed runtime and contract fixtures in
`tests/test_native_opencode_permissions.py`, `tests/test_opencode_control_plane.py`,
`tests/test_session_relay.py`, `tests/test_handoff_relay.py`,
`tests/test_integration_initiative_opencode.py`, `tests/test_initiative_status.py`,
`tests/test_relay_view.py` and `tests/test_swarm_home.py`.
Include wrong recipients, two services, mixed generations, an offline host,
an operator stop during dispatch, out-of-order notices and restart with no
Swarm session. Change the control tip between reads, withhold only the turn
record, and read a terminal grant with remembered permissions. Assert no
mixed result, no duplicate decision and zero permission changes, journal
writes, launches, controller ticks or wakeups from status or replay.

## Visual Evidence

Boundary, interaction, schema and data/trust are **required: decision flow
table and snapshot inputs**. State is **required: delivery behavior and snapshot tables**. Dependency/deployment
is **not_applicable: the paired proof is specified in [qualification](QUALIFICATION.md)**.
Quantitative is **not_applicable: no performance comparison**. The OpenCode
owner updates both tables and their Text Equivalents here when the protocol,
permission boundary, delivery budget or shared claim/turn view changes. A2
remains deferred with `review_unavailable`; A5 remains a read-only view before
L3 and `linux-qualification` and shows the pinned remote exclusion holder and
tracked turn without becoming a writer. The view never upgrades an unavailable
claim, pending completion or non-replayable turn into an observed state; the
authority binding limit and target-turn shared-exclusion, tracked-turn,
completion and target-record completion-capacity contracts are stated in the
reconciliation contract.
