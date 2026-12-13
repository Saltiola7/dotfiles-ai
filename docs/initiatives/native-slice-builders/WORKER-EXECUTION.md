# Ordinary Discovery to protected delivery on Linux

An operator can approve a bounded plan, allow multiple Build sessions and
close the conversation. A later “continue” shows the same workers, what
landed and what needs attention. The rollout covers Omarchy and RHEL. Use
the [distribution Product Intent](../../specs/dotfiles_ai_distribution/PRODUCT.md)
and the three existing Engineering Profiles named in the applicability plans.
This contract describes the target behavior. Installed qualification is pending.

## Execution policy

For a new managed generation on these targets, resolve omitted preferences
as follows. Keep private overrides in `chezmoi.toml`:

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

Apply explicit task overrides before the managed defaults for new selections.
The effective mode belongs in the exact launch review. A changed selection
invalidates its preview. `reuse_discovery_approval = false` disables reuse
independently. When true, require the existing [exact retained approval](../dbsctr-auto-forge-parity/DISCOVERY-APPROVAL-REUSE.md)
for eligible ordinary registration. A new approval is needed for changed
material scope. Reuse, worker launch and protected delivery are distinct
decisions. No preference issues a grant or enrolls a target.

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
3. Offer sequential execution in the current primary. For parallel execution
   require an explicit OpenCode native permission request tied to the reviewed
   launch set **before** allocating a second session. Denial, cancellation
   or unavailable native prompting leaves the launch unperformed. Do not
   emulate consent in chat or use an unconditional shell allow. Separate
   permission-bearing admission from readback and bounded advancement:
   a blanket ask on every `build` cannot distinguish starting from reconnecting.
   Supervised admission covers only the displayed wave. YOLO covers subsequent
   eligible workers in the same approved scope. A read-only reconnect needs
   neither grant renewal nor another launch prompt.
4. Reserve each admitted slice once in the existing private execution journal.
   Bind a distinct top-level session before first dispatch, a Worktrunk checkout
   and a Cycle Record. Verify explicit working directory, branch, agent, model
   and variant from the running service. Use native `build` with GPT-6.2 Sol
   Medium, or `build-claude` with Vertex Opus 5.5 High orchestrating Vertex
   Sonnet 5.5 Medium workers, only where served. Announce named Herdr tabs and
   branches, or session IDs and checkouts outside Herdr. Workers get only
   their own activation. Preserve independent review.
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
   silently fall back to drafts. Reconcile advancing `main`, require fresh
   trusted checks on the exact candidate and applicable independent review,
   and prove protected inclusion before releasing dependents. A draft,
   dispatched prompt or stale green check cannot release a merge dependency.

| Given | When | Required result |
| --- | --- | --- |
| An accepted graph with two disjoint writers and a dependent | Both routes qualify | The two can work concurrently; the dependent waits for its declared evidence. |
| The initiating conversation closes | The next slice becomes eligible | YOLO continues under the same grant. Supervised mode waits for native permission before another launch. |
| A dispatch, registration, push or merge response is lost | Two wakeups or “continue” race | Recover one existing effect or report an unresolved reservation. Never duplicate a session, cycle, publication or terminal result. |
| Authority expires, is revoked or changes materially | New work or a repair is eligible | Block new effects in the affected scope; allow reconciliation. Reopen Discovery for material drift. |
| Trusted CI fails | The shared repair limit is exhausted or the class is unqualified | Hold the obligation with its reason. Preserve an explicit zero limit. |
| A resume finds a previous generation | Only preferences changed | Preserve recorded choices and recheck live authority; incompatible helper or scope changes require review. |

## Delivery ownership and validation

One production primary owns this Initiative, its documentation, dispatch and
deployment. A separate assessor owns runtime compatibility, historical replay,
recovery evidence and independent review. The assessor does not dispatch or
edit shared production paths. Keep private identities and raw observations
out of Git. Reassign any shared edit explicitly before it starts.

| Build slice | Exclusive writes and shared resources | Entry and exit evidence |
| --- | --- | --- |
| `worker-policy` | Distribution: `executable_workflow-policy`, workflow-policy template, example TOML, strict policy readers in `executable_dbsctrctl`, corresponding benchmark fingerprint, distribution docs and policy tests | First. Test both target renders, omitted/explicit combinations, invalid values, tampered bindings, activation compatibility, legacy reads and zero grant effects. |
| `worker-continuation` | Lifecycle: registration and controller composition in `executable_dbsctrctl`, its fingerprint, existing `integration_coordinator` owners, managed wakeup, lifecycle docs and tests | After policy inclusion. Exercise closed-chat advancement, conflict admission, repeated wakes, ambiguous dispatch and delivery, revocation, expiry, scope drift, qualified repair and protected integration with controlled transports. |
| `worker-permission` | OpenCode: managed permissions and agent templates, ordinary Discovery and DBSCTR handoff guidance, native permission and instruction tests | After the controller supplies distinct admission, continuation and observation operations. Verify actual ask, refusal, sequential choice, supervised second wave, YOLO continuation and prompt-free reconnect. Preserve native role limits. |
| `linux-worker-rollout` | Distribution: target runbooks, approved managed destinations, private preimages, deployment receipts and feedback | After all three source changes land. One rollout wave and separate evidence per host as below. |

Use one writer for the shared CLI, fingerprint, Initiative manifest and each
context's README and CHANGELOG. Reconcile their current versions before
publication. Independent read-only assessment can run throughout. Source
slices are critical-risk Python/Security work, with ML/AI on the OpenCode
boundary. Use the existing GitHub feature PR route with
[verified merge completion](../../specs/dbsctr_v3_lifecycle/features/draft-merge-completion.md)
to deliver the toolchain. The draft-only worker route cannot run those plans.
No new Auto enrollment is implied by building this feature.

Run the repository publication and instruction checks, affected pytest
selections, Python compilation and relevant rendered chezmoi and native
OpenCode checks. Exercise `test_remote_workflow_policy`, `test_initiative_local_launch`,
`test_discovery_approval_reuse`, `test_draft_worker_batch`, `test_initiative_service`,
`test_ordinary_begin_restart` and `test_initiative_wire_overlap` where affected.
Use native readback for live claims. A skipped capability test is a gap.
The adjacent plans define gate applicability; results are pending, with no
exceptions. Reopen readiness if the implementation needs broader authority.

## Rollout and acceptance

Pin the complete current merged `main` for both hosts. Preview the Omarchy
managed source and the [RHEL per-user update](../../RHEL_INSTALL.md#5-update-and-roll-back)
before applying either. Inventory local edits, activation state and running
sessions. Preserve preimages and worktrees. Resolve conflicts with their
owners; never force an apply. Reconcile any base change before the wave.
Verify installed bytes, policy activation, actual served routes and effective
permissions on each host. Neither the system nor the running OpenCode service
may be restarted. If a change needs a restart, report it as installed but
inactive. On a partial failure stop new launches, retain evidence and use the
reviewed preimages to recover the prior coherent generation without replacing
new edits.

Use operator-selected production work through ordinary Plan and Build.
Record the launch decision, mode, grant and dispatch correlation privately.
Show overlapping useful activity by at least two distinct workers, exclusive
checkouts, matching cycles, one terminal result per dispatch and verified
delivery. Record operator feedback. Independently observe recovery with no
replay and later eligible work after conversation closure. Qualify controller
restart and upgrades only on corresponding observations. Offline doubles,
CLI versions and overlapping idle sessions do not establish these outcomes.

## Visual Evidence

**Which authority permits each transition?** The ordered dispatch steps,
mode matrix, recovery cases and ownership table above are the canonical text
equivalents. The production primary updates them with any change in authority,
state or rollout order.

| Concern | Evidence |
| --- | --- |
| Boundary | required: delivery ownership table |
| Interaction | required: ordered Dispatch and recovery steps |
| State | required: mode matrix and recovery transition table |
| Data/trust | required: reviewed scope to private grant, worker activation and protected candidate in steps 2–6 |
| Schema | not_applicable: one new scalar; existing policy, journal and grant owners define persistence |
| Dependency/deployment | required: slice entry and exit table and paired rollout sequence |
| Quantitative | not_applicable: no throughput threshold or speedup claim |
