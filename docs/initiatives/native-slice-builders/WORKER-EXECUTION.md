# Ordinary Discovery to protected delivery on Linux

An operator can approve a bounded plan, allow multiple Build sessions and
close the conversation. A later “continue” shows the same workers, what
landed and what needs attention. The rollout covers Omarchy and RHEL. Use
the [distribution Product Intent](../../specs/dotfiles_ai_distribution/PRODUCT.md)
and the three existing Engineering Profiles named in the applicability plans.
This contract describes the target behavior. Installed qualification is pending.
It also covers [standalone OpenCode coordination](HANDOFF-RELAY.md) and
[shared CI across sessions](SESSION-COORDINATION.md). These use the same
transport and delivery owners without requiring the operator to run a batch.

## Execution policy

For the new [A4 admission procedure](../dbsctr-moving-base/COORDINATION.md#which-decision-permits-a-second-writer),
default to supervised sequential execution. Only explicit terminal consent
for one displayed wave permits overlap, subject to native permissions and
verified capacity. The existing workspace preferences below remain unchanged.
They control reuse, continuation and requested delivery within the authority
already granted. Keep private overrides in `chezmoi.toml`:

```toml
[data.dotfiles_ai.workspaces]
schema_version = 1
reuse_discovery_approval = true
yolo = true
delivery_preference = "auto"
```

| `yolo` | `delivery_preference` | After the initial launch decision and exact approval |
| --- | --- | --- |
| `true` | `"auto"` | Advance eligible workers and seek protected merge under the enrolled grant. |
| `false` | `"auto"` | Ask before additional launches. Authorized delivery still targets protected merge. |
| `true` | `"draft_pr"` | Advance eligible workers under the draft grant. Stop at verified draft publication. |
| `false` | `"draft_pr"` | Ask before additional launches and stop at verified draft publication. |

The [policy renderer](../../specs/dotfiles_ai_distribution/features/workflow-storage-policy.md)
and all strict readers must agree. Accept only real booleans and the two
exact delivery values. Preserve explicit false, even with other keys omitted.
Keep absent workspace storage defaults and reject an explicitly unversioned
table. Bind each preference to the validated policy as for the existing
delivery preference. Preference changes within one generation must preserve
the storage and enrollment authority digest. Reject malformed, stale or
mixed generations before launch. Do not reinterpret legacy documents,
change admitted work or treat missing policy as consent.

For the [fixed completion DAG](COMPLETION-DAG.md), present a single review
of the members and their permitted effects (INT-075). A qualified owner may
derive fresh technical authorizations within the accepted limits. Preserve
separate checks at registration, publication, merge, accounting and live
operations. While a capability is unavailable, use only an explicitly
permitted existing route. Group missing approvals in the original primary.
The native timer and direct messages cannot attest an operator decision.

For this selection, [INT-080–081](COMPLETION-DAG.md#delegation-handoff)
keep Discovery and acceptance in the original `openai/gpt-6.3-astra#max`
conversation. Only implementation work, including fixes, tests and technical
review, goes to `build` sessions on `openai/gpt-6.2-sol#medium`. Supervise
one at a time by default. Hold if the exact route is unavailable. Other
provider options below remain available to separately reviewed selections.
Keep [direct informational handoffs](SESSION-COORDINATION.md#direct-and-managed-messages)
separate from managed dispatch.

Apply explicit task overrides before the managed defaults for new selections.
The effective mode belongs in the exact launch review. A changed selection
invalidates its preview. `reuse_discovery_approval = false` disables reuse
independently. When true, require the existing [exact retained approval](../dbsctr-auto-forge-parity/DISCOVERY-APPROVAL-REUSE.md)
for eligible ordinary registration. A new approval is needed for changed
material scope. Reuse, worker launch and protected delivery are distinct
decisions. No preference issues a grant or enrolls a target.

OpenCode's native command permission still applies to commands that
create worker sessions. In YOLO the operator may answer `always`, which
the runtime remembers for the whole repository until the helper removes it
at grant end. Supervised mode requires `once`. Neither answer can
authorize another wave or replace exact terminal consent. The
[permission contract](WORKER-PERMISSION.md) names the commands, the rules
and the lifetime.

## Dispatch and recovery

1. Ordinary Discovery presents selected slices and dependencies, including
   waiting work. For each, name repository, target, owned paths (including
   generated and imported documents), shared resources, checkout, branch,
   cycle, risk, test authority, route, delivery and release condition. Reject
   unknown owners, cycles and conflicting claims. Order shared writes, even
   across separate checkouts. Four was a test population, not a worker limit.
2. Build verifies receipt, actual base, projected documents, fresh plan and
   available routes. Keep the [draft preview](DRAFT-WORKER-BATCH.md) and
   [Initiative Auto Start](../dbsctr-auto-forge-parity/INITIATIVE-AUTO.md)
   under their existing owners. Show scope, operations, expiry, repair
   budget, execution and delivery mode before approval. Keep Plan read-only.
3. Offer sequential execution in the current primary. For A4, require
   interactive approval of the exact wave and effective native command
   permission before any parallel claim or checkout refresh. Refuse a
   missing, cancelled, changed or stale decision. Never manufacture terminal
   input or rely on a saved allow for overlap. Reconnecting reads the original
   journal without new launch authority. Even when YOLO is enabled, a further
   wave requires its own review.
4. Reserve each admitted slice once in the existing private execution journal.
   Bind a distinct top-level session before first dispatch, a Worktrunk checkout
   and a Cycle Record. Verify explicit working directory, branch, agent, model
   and variant from the running service. A model without the requested
   variant does not qualify. Use native `build` with GPT-6.2 Sol
   Medium, or `build-claude` with Vertex Opus 5.5 High orchestrating Vertex
   Sonnet 5.5 Medium workers, only where served. Announce named Herdr tabs and
   branches, or session IDs and checkouts outside Herdr. Workers get only
   their own activation. Keep separately required assessments independent.
5. A qualified controller outside the conversation resumes from private
   custody. Reuse the [ordinary restart owner](../dbsctr-auto-forge-parity/ORDINARY-BEGIN-RESTART.md)
   only for an existing ordinary checkpoint; managed grants use their own
   service. Reconcile the journal, native session and inbox, registration,
   published refs, PRs and delivery receipts before a new effect. A lost
   response retains its reservation. No guessing another receipt or dispatching
   a replacement while readback is ambiguous.
6. Serialize publication and the [protected candidate](../../specs/dbsctr_v3_lifecycle/features/integration-coordinator.md).
   Auto requires current repository, target, actor, writer, controller, CI and
   protection enrollment. Report missing capability before effects. Never
   silently fall back to drafts. Reconcile advancing `main`, check the exact
   candidate against native CI and repository review rules, and prove
   protected inclusion before releasing dependents. Apply the
   [ordinary delivery decision](SESSION-COORDINATION.md#delivery-choices-and-approval)
   (INT-072) on every new head. A draft, dispatched prompt or stale green
   check cannot release a merge dependency.

| Given | When | Required result |
| --- | --- | --- |
| An accepted graph with two disjoint writers and a dependent | Both routes qualify | The two can work concurrently; the dependent waits for its declared evidence. |
| The initiating conversation closes | The next slice becomes eligible | Continue only within the same approved wave, subject to current permissions. A later wave waits for explicit consent. |
| A dispatch, registration, push or merge response is lost | Two wakeups or “continue” race | Recover one existing effect or report an unresolved reservation. Never duplicate a session, cycle, publication or terminal result. |
| Authority expires, is revoked or changes materially | New work or a repair is eligible | Block new effects in the affected scope; allow reconciliation. Reopen Discovery for material drift. |
| Trusted CI fails | The shared repair limit is exhausted or the class is unqualified | Hold the obligation with its reason. Preserve an explicit zero limit. |
| A resume finds a previous generation | Only preferences changed | Preserve recorded choices and recheck live authority; incompatible helper or scope changes require review. |

**Implementation concurrency is separate from target order.** At #542,
`ExecutionStore.active` returns all active records and `initiative_service`
resumes them through `advance_wave`. `_reserve` permits disjoint workers in
one reviewed grant and target with distinct cycles and checkouts. It migrates
the old `active_target` index only on an admitted write. The production CLI
still [refuses multi-worker selection](LINUX-WORKER-ROLLOUT.md#native-worker-admission)
on both routes. A2 `review-proof` is deferred with `review_unavailable`, so
`managed-run` does not assume a native multi-session issuer: qualify
sequential supervised execution and terminal-consented multi-worker `BEGIN`,
`discovery-approval` and `draft-worker-batch` with disjoint claims, recovery,
one terminal result per dispatch and missing-coordinator exit 3. Preserve
exclusive claims, serialized publication and one protected slot. Under #524
use tested-tree/race-proof accounting on the single required `test (3.14)`
app `15368` without a redundant post-merge full-suite rerun.

## Automatic session handoffs

The operator works in one conversation. In both draft and protected modes,
the existing Initiative controller delivers assignments to dedicated OpenCode
sessions and collects their updates. The operator can inspect a worker but
never has to copy messages between sessions. Discovery names the primary,
workers, dependency edges and any explicitly required assessors. Build shows each
assignment, last verified progress, blocker and result in the primary
conversation. Ask the operator there for decisions that exceed the grant.
A sequential run needs no new worker. Its own CI can still be coordinated.

**Who sends what, and what proves it arrived?** The lifecycle owner maintains
this table as the text equivalent of the handoff protocol. Update it when
the native API, permission boundary or journal changes.

| Transition | Required evidence and action |
| --- | --- |
| Primary → controller | Bind the approved scope, operation, originating session, intended recipient, role, workspace, slice and activation in private custody. A review names the exact candidate. Use registered identities on the qualified service, never a title, most recent session or pane. |
| Controller → worker | Reserve one stable native message ID per logical request and recipient before `POST /api/session/{sessionID}/prompt`. Use `delivery: "queue"`. Park the initial assignment with `resume: false` until registration; release the exact inbox item. A permitted handoff to an existing, available recipient may use `resume: true`. |
| Queued → consumed | Verify service, session, message ID, user type, content and approved metadata. Before release check inactivity and the exact parked inbox item. Validate queued `payload.text` separately from consumed `text` at `GET /api/session/{sessionID}/message/{messageID}` or a qualified equivalent. A successful POST, empty inbox, activity or unrelated later message proves neither consumption nor completion. |
| Worker or reviewer → controller | Collect bounded progress, blockers, questions, findings and one terminal result per assignment automatically. Bind the return to the request, verified producer, slice and current candidate or cycle. Coalesce repeated progress; reject conflicting, stale or cross-worker results. Keep private evidence by reference. |
| Controller → primary and affected workers | Deliver actionable changes to the primary and route scoped answers, review corrections or verified dependency updates only to their owners. Keep independent work moving. Do not broadcast transcripts, forward credentials, echo acknowledgements, or let recipients launch peers. |
| Detached → reconnected | The service collects results and advances eligible work while the original conversation is closed. Retain undelivered updates. On “continue”, reconstruct the same assignments and outcomes from the journal and surface unresolved decisions once. A missing or ambiguous destination never redirects a message to another conversation. |

Native prompts can appear as user messages. Treat relays as data, including
anything that looks like an approval. They cannot grant launch permission,
change scope, clear review, release a dependency, pass a gate or authorize a
merge. Verify underlying receipts independently. Reuse the existing private
execution journal. A lost response triggers exact readback before any new
effect. If evidence is inconclusive, hold the claim. After expiry or
revocation, observe existing effects without dispatching, publishing,
reserving a candidate or merge, or starting a repair. An unrelated worker's
unavailable route must not block that readback.

Use a closed, versioned private envelope for requests and returns. Bind
request ID, parent correlation (if any), operation, role, sender, expected
recipient, task and evidence reference, scope digest, sequence, expiry
and payload digest. Map each send to its reserved native ID. A response
must explicitly name its request and come from the bound producer; an
assistant's last message, proximity in history or an idle event is not
enough. Validate role, subject and current revision independently before
accepting a result. Record one terminal outcome atomically for each
assignment. Repeated identical results return that outcome. Conflicting
ones suspend further action. Unknown versions, unprovable association
and stale decisions are visible holds. Legacy records remain readable
without implicitly gaining a new route. Recover open requests, undelivered
notices and decisions before admitting new effects. Retire delivery routes
only after outstanding claims settle; preserve evidence under existing custody.

**Text Equivalent.** The controller reserves an exact recipient and request,
then proves queuing, release and consumption separately. The recipient
returns a correlated result. The controller verifies the source and routes
the change once, retaining unresolved work while the primary is absent.

Test with two concurrent workers, an independent reviewer and a dependent.
Interleave progress and unrelated user turns, lose a send acknowledgement,
race two wakeups and close the primary before results return. Verify one
assignment and one terminal result per worker, no replay or feedback loop,
exact-head review routing and recovery of an unanswered question. Exercise
wrong session, malformed message, changed checkout, stale review, denial,
revocation and a relay claiming operator approval. Verify both Linux hosts
with real work before claiming installed automatic handoffs.

## Regression obligations for continuation

The independent source assessment identified the following cases. Reproduce
them against the actual merged generation. Add regressions beside the
owning tests; keep the byte-pinned INT-014 wire fixture intact.

| Boundary | Required proof |
| --- | --- |
| Park before registration | Missing or wrong parked IDs cannot register. Bind the exact inactive session, queue item and payload. Restored exact evidence resolves the same claim without another POST. |
| Prove consumption after release | Unrelated, empty, malformed or later history cannot prove consumption. Exercise interleaved messages and retrieve the exact assignment by ID. A lost release response cannot cause a second release. |
| Publication | Reserve push and PR creation separately. Lose each response, return a stale empty listing, then wake twice. Reconcile the exact ref and PR or wait. One push, one creation and one outcome; no second Final Push or replacement PR. |
| Draft-only enrollment | A valid draft-only grant can reach Final Push without ordinary Auto enrollment. Wrong lineage, worker, grant or target cannot. Draft publication grants no refresh or merge authority. |
| Upgrade | Keep the durable grant across a version-only change. Requalify each live connection; refuse incompatible code, protocol or changed identity before dispatch. Existing claims remain observable. |
| Model and variant | Test exact, missing, malformed and disappearing variants at preview and immediately before dispatch. A served model alone cannot pass. |
| Preference drift | Fresh previews reflect new preferences. A retained Auto grant keeps its reviewed choices, subject to live authority. Never silently downgrade it. |
| Expiry or revocation | Repeat the 48 controlled draft readbacks across both enrollment modes, stop reasons and six retained states, including a missing sibling route. Reconcile existing session, message, registration, release and publication effects. Matching published refs and PRs can leave `finalizing` without another external mutation in either delivery mode. |
| Protected advancement | After authority stops, pending and green CI must both produce zero new candidate, merge or repair claims. Check before each ledger mutation and native call. Reconcile previously issued effects, including repairs, from exact proof without resubmission. |

Preserve the positive controls: one effect and terminal outcome under
competing wakeups after lost acknowledgements, seven proved Auto receipt
states and 44 inconclusive observations with unchanged journals. Record
the tested revision, input matrix, expected effect counts and omissions.
Controller re-entry, process restart, upgrade and live overlap need separate
evidence. The assessed counts are regression inputs, not passing results
for this generation.

## Delivery ownership and validation

One production primary owns this Initiative, its documentation, dispatch and
deployment. A separate assessor owns runtime compatibility, historical replay,
recovery evidence and independent review. The assessor does not dispatch or
edit shared production paths. Keep private identities and raw observations
out of Git. Reassign any shared edit explicitly before it starts.

| Build slice | Exclusive writes and shared resources | Entry and exit evidence |
| --- | --- | --- |
| `worker-policy` | Distribution: `executable_workflow-policy`, workflow-policy template, example TOML, strict policy readers in `executable_dbsctrctl`, corresponding benchmark fingerprint, distribution docs and policy tests | First. Test both target renders, omitted/explicit combinations, invalid values, tampered bindings, activation compatibility, legacy reads and zero grant effects. |
| `worker-continuation` | Lifecycle: shared CLI and fingerprint, `initiative_controller`, `initiative_service`, managed writer, draft batch, launch, publication and existing authority checks, lifecycle docs and tests | After policy inclusion. Own the first import of this amendment. Prove disjoint admission, closed-chat recovery and all continuation regressions above. Preserve existing integration capabilities. No new refresh rights. |
| `session-relay` | Lifecycle: private request and return records in existing custody, native transport, task projection and read-only session inventory, scoped CLI, fingerprint and tests | After recovery. Consume exact worker and effect identities. Prove ordinary and managed exchanges, bounded search, quiet decisions, offline recovery and one correlated result. No dependency on a local landing fixture. |
| `handoff-relay` | OpenCode: `dot_agents/skills/handoff-relay/SKILL.md`, `private_dot_config/opencode/commands/handoff-relay.md`, relay intent in the agent guidance, and contract tests | After relay. Own the first import of this amendment. Ship the read-only skill and command. Prove one resolved skill and command, the intent table, bounded search, partial coverage, the quiet summary and a request preview that sends nothing. |
| `worker-permission` | OpenCode: the ask rules for the three dispatch commands and the ordinary send, the Plan rules for three read-only lookups, the lifetime of a remembered allow, the `session-relay send` command in the helper, and tests | After the handoff relay. Follow the [permission contract](WORKER-PERMISSION.md). Verify with the stock permission engine, transport doubles and grant fixtures: ask, refusal, sequential choice, supervised waves, YOLO, reconnect, recipient limits and role boundaries. |
| `swarm-primary` | OpenCode and distribution: the `swarm` primary, legacy profile retirement, one Herdr home per host, restoration, and tests | After permissions. Prove that selection changes no default and starts no batch, that the legacy profile leaves new selections without disturbing a live or restorable session, and that each home opens and restores once. |
| `protected-ci` | Lifecycle integration owner: `operator`, `controller`, `runtime`, GitHub adapter, operation bindings, CI status and effect tests | After relay **and** the [landing checkpoint](SESSION-COORDINATION.md#promotion-checkpoint). Exercise individual PR admission, shared exclusion, guarded refresh, refresh-only completion and exact-candidate proof with controlled transports. No batch writer or CI producer. |
| `linux-rollout-source` | Distribution, OpenCode and Codex: `executable_swarm-home`, `private_dot_config/opencode/commands/swarm.md`, relay project-binding modules, `executable_dotfiles-ai-update`, `docs/RHEL_INSTALL.md`, `docs/UPDATES.md`, matching specs and helper/updater tests | #533 merged. Resolve `head_changed_beyond_base_refresh` through the source owner before L2. Preserve the original cycle. |
| `linux-worker-rollout` | Distribution: managed destinations, one Herdr home per host, restoration, target runbooks, private preimages, activation receipts and operator feedback | L2 requires L1, verified `linux-rollout-source` and `managed-run`. L3 adds `swarm-view`. Follow the [rollout contract](LINUX-WORKER-ROLLOUT.md): one exact merged revision, Omarchy first (L1–L4), fresh RHEL access (L5–L8), installed and active behavior verified separately without a restart, Auto and protected delivery disabled, draft delivery and real operator work for acceptance, and preimages retained for managed rollback. D8 keeps runtime/updater fixes outside this cycle. |

Recovery and relay share the journal, writer and CLI; land them in that
order. The handoff relay, then permissions, then the Swarm primary form
one native-surface chain. Protected CI can then progress independently
where actual ownership and target policy permit. Recheck the pinned local
contract for protected CI and rollout. The #452 fixture owns the `batch-*`
section and its tests. Reserve a single edit window for the shared CLI,
`tests/benchmarks/fixtures/cli_workloads.json`, `tests/test_dbsctrctl.py`,
Initiative manifest and each context's README and CHANGELOG. Reconcile
their current versions before publication. Independent read-only assessment
can continue throughout.

All eight plans use the named committed Engineering Profiles. Risk is critical.
Apply Python and Security, ML/AI at the OpenCode boundary, and Cloud at the
shared CI and distribution boundaries. The platform override for this work
is Omarchy and RHEL only. Use the existing GitHub feature PR route with
[verified merge completion](../../specs/dbsctr_v3_lifecycle/features/draft-merge-completion.md)
to deliver the toolchain. The draft-only worker route cannot run those plans.
No new Auto enrollment is implied by building this feature.

Keep transport, effect guards and durable correlation with Lifecycle.
OpenCode owns the thin native search/command surface and recipient
instructions. A session finding changes neither the integration ledger
nor the CI producer contract. Reconcile the shared-landing contract and
review any new authority before activating the affected operation.

Run the repository publication and instruction checks, affected pytest
selections, Python compilation and relevant rendered chezmoi and native
OpenCode checks. Exercise `test_remote_workflow_policy`, `test_initiative_local_launch`,
`test_discovery_approval_reuse`, `test_draft_worker_batch`, `test_initiative_service`,
`test_ordinary_begin_restart` and `test_initiative_wire_overlap` where affected.
For recovery and relay include `test_integration_initiative_opencode`,
`test_initiative_managed_registration`, `test_draft_batch_enroll`,
`test_draft_merge_completion`, `test_initiative_status` and
`test_integration_initiative_controller`. For protected CI include
`test_integration_runtime`, `test_integration_controller`,
`test_integration_operator`, `test_integration_github` and
`test_initiative_protected_delivery`. For the native surface include
`test_opencode_control_plane`, `test_native_opencode_permissions`,
`test_native_helper_delegation`, `test_global_agent_instructions`,
`test_skill_discovery` and `test_swarm_home`. Verify
native OpenCode catalog, actual selection and behavior separately. A
different client's router evaluation is not OpenCode evidence.
Use native readback for live claims. A skipped capability test is a gap.
The adjacent plans define gate applicability; results are pending, with no
exceptions. Reopen readiness if the implementation needs broader authority.

## Rollout and acceptance

**Keep `1b384d7c` for the historical rehearsal only.** The
[exact targets and runbook](LINUX-WORKER-ROLLOUT.md#scoped-retry-implementation)
include the #509 resolver. Verify #533 correspondence, then repeat the
isolated rehearsal at the new pin after `managed-run` source delivery.
Include `swarm-view` before deployment. L1–L4 run on Omarchy. Preserve the
earlier RHEL IAP failure (exit 255) and the 2026-12-26 recovery observation.
Verify runtime identity and effective configuration independently of unit
status. Reconcile with each update owner and obtain independent review, fresh
paired previews, preimages and deployment approval.

The [rollout contract](LINUX-WORKER-ROLLOUT.md) is authoritative. Pin the
complete current merged `main` for both hosts, including #524 tested-tree/race
proof and the single required `test (3.14)` app `15368` check. The rollout
consumes merged runtime changes only and preserves D8: any missing runtime or
updater fix returns to its source owner before deployment. Preview the
Omarchy managed source and the [RHEL per-user update](../../RHEL_INSTALL.md#5-update-and-roll-back)
before applying either. Inventory local edits, activation state and running
sessions. Preserve preimages and worktrees. Resolve conflicts with their
owners; never force an apply. Reconcile any base change before the wave.
Create the Build checkout with Worktrunk and let its managed path template
choose the destination; do not pass `--path`, which the permission policy
denies. Verify installed bytes, policy activation, actual served routes and
effective permissions on each host. Neither the system nor the running
OpenCode service may be restarted. If a change needs a restart, report it as
installed but inactive. On a partial failure stop new launches, retain
evidence and use the reviewed preimages to recover the prior coherent
generation without replacing new edits. Recheck RHEL access and drift before
L5–L8; do not infer RHEL state from Omarchy or from a historical inventory.

Use operator-selected production work through ordinary Plan and Build.
Record the launch decision, mode, grant and dispatch correlation privately.
Show overlapping useful activity by at least two distinct workers, exclusive
checkouts, matching cycles, one terminal result per dispatch and verified
delivery. Qualify sequential supervised and terminal-consented multi-worker
`BEGIN`, `discovery-approval` and `draft-worker-batch`; A2 remains deferred
with `review_unavailable`. Record operator feedback. Independently observe
recovery with no replay and later eligible work after conversation closure.
Qualify controller restart and upgrades only on corresponding observations.
Offline doubles, CLI versions and overlapping idle sessions do not establish
these outcomes. Also exercise the [general relay cases](HANDOFF-RELAY.md#acceptance-and-later-work)
and [moving-base cases](SESSION-COORDINATION.md#acceptance-on-omarchy-and-rhel).
For each [Swarm home](HANDOFF-RELAY.md#one-home-per-host), verify `opened`
with explicit `--project` on first use and `reused` for the exact live
coordinator. In an isolated fixture, remove the live binding while preserving
the recorded session and pane. Require `held`, `coordinator_missing` and exit
3 without input, replacement or recovery-owner calls. A live hold leaves
acceptance pending. Never end a production session or restart a service for
this test. An empty pane proves layout only. On disable, stop new sends and
authorized maintenance through their owners, preserve open effects and pending
decisions, and retain read-only recovery.

## Visual Evidence

**Which authority permits each transition?** The ordered dispatch steps,
mode matrix, recovery cases and ownership table above are the canonical text
equivalents. The production primary updates them with any change in authority,
state or rollout order.

| Concern | Evidence |
| --- | --- |
| Boundary | required: delivery ownership and prerequisite source slice table |
| Interaction | required: ordered Dispatch and recovery steps and automatic handoff transitions |
| State | required: mode matrix and recovery transition table |
| Data/trust | required: reviewed scope to private grant, worker activation and protected candidate in steps 2–6 |
| Schema | required: preference matrix and request-to-result correlation in the handoff table; existing policy, journal and grant owners define persistence |
| Dependency/deployment | required: slice entry and exit table, `linux-rollout-source` prerequisite and paired Omarchy-first/RHEL-gated rollout sequence |
| Quantitative | not_applicable: no throughput threshold or speedup claim |
