# Native DBSCTR cycle runtime attribution

Owner: OpenCode control-plane maintainer; lifecycle owns reducers and private
storage. Profile: [control plane](../PROFILE.md). Risk: critical. The operator's
retained audit reports 0 complete samples out of 200. No new attribution may
backfill those samples or turn unavailability into zero.

## Selected producer and event contract

Use a dedicated `@opencode/plugin` with ID `dotfiles-ai.dbsctr-runtime-adapter`
and adapter schema `v1`. The plugin is disabled by default; enabling it needs
an explicit environment or configuration opt-in. Preserve `INT-103`: no
changes to routing, agent, model, or provider defaults.

Subscribe using `ctx.event.subscribe`, the same OpenCode V2 route used by
[the idle-hold plugin](../../../../private_dot_config/dotfiles-ai/opencode-idle-hold/index.ts).
Select `session.execution.started`, `session.execution.succeeded`,
`session.execution.failed`, `session.execution.interrupted`, `permission.asked`,
`permission.replied`, `form.created`, `form.replied`, and `form.cancelled`.
Verify usable event identity, session/operation correlation, ordering and
lifecycle coverage in the selected runtime before granting timing credit.

| Boundary | Rule |
|---|---|
| Native runtime to the adapter | Verify the same-UID, mode-`0600` `service.json` registration and local server ownership. Read `location.directory` from the authenticated loopback `/api/session/<id>` and resolve it to an active linked checkout and its active Cycle Record. Verify the native session and execution identity against that binding; a path by itself, caller labels, prompt text, or wall time grants no authority. |
| Execution and operator waits | Map verified active execution to `implementation`, yielding to primary-declared `remote_proof` or `delivery` without overwriting either. Enter `operator_wait` only for the bound session's sole unanswered permission request or form under the existing idle-hold prompt-blocked rule. Resume on a verified reply or execution transition. Cancellation is not evidence of resumed work. |
| Adapter to lifecycle | Reuse the existing [`phase-span`](../../dbsctr_v3_lifecycle/features/cycle-swarm-telemetry.md) authority. Separate automatic attribution from primary declarations; never double-count child activity. Deduplicate in the private ledger by `(session_id, cycle_id, event_type, native_event_seq_or_id)`. Identical retries are idempotent; conflicting or out-of-order observations record an explicit gap. |
| Crash, fork, missing metadata or terminal event | Report `partial` or `unavailable`. Fork metadata never inherits attribution; the fork starts contributing only after verified post-fork execution inside its own bound checkout. Do not infer elapsed time from silence, fabricate terminal transitions, or backfill historical cycles. Preserve existing ledger bounds, forgetting and privacy rules. |
| Private reports | Reconcile against the same completed-cycle definitions and opt-in phase schema. Export only the existing approved aggregate surface; no paths, prompts, bodies, credentials, identities or raw errors. |

**Text Equivalent.** A qualified native event supplies a lifecycle-bound input.
Lifecycle reconciles it with existing operation and primary evidence. Native
unavailability blocks automatic credit without blocking ordinary cycle work.
Disable the adapter on rollback and keep compatible readers and prior evidence.
Do not change any agent, model, tool permissions or provider routing defaults.

The Linux remote-user source installs the plugin entry and a local reader
without registering a plugin. Separately qualified activation must load that
entry and set `DOTFILES_AI_DBSCTR_RUNTIME_ADAPTER_ENABLED=1` and
`DOTFILES_AI_DBSCTR_RUNTIME_ADAPTER_REGISTRATION` to the managed absolute
`service.json` path. The phase writer additionally requires the existing
activated workflow policy. No permissions or routing templates opt in.

Record observed waits from the authenticated waiting snapshot, rather than
backdating them to a request whose blocking state had not been verified.
The private `phase-report` and schema-2 performance report keep native
observations separate from primary totals; public cohorts and schema 1 do not
expose this lane. A complete native sample describes only its closed,
observed intervals. It does not establish a complete lifecycle timeline.

## Validation and promotion

Build against the selected producer and verify its actual OpenCode V2 payload
and continuation behavior before activation. Test serial and overlapping activity, ownership drift,
duplicates, human waits, cancellation, crash, fork, incomplete terminal evidence,
privacy and typed refusal with disposable fixtures. Check schema 1 and 2 readers
and phase coverage against a fixed synthetic timeline before comparing any real
cohort. No native plugin activation or shared-service restart is part of source
delivery. A missing stable native event identity or binding stays unavailable.
The [candidate plan](../../../initiatives/dbsctr-cycle-speed/RUNTIME-ADAPTER.plan.json)
is not a launch receipt.

## Visual Evidence

Boundary, interaction, state, data/trust and schema: required table and Text
Equivalent above (which events can contribute?). Dependency/deployment: covered
by the Initiative serial handoff. Quantitative: not applicable to admission;
historical coverage is unqualified for improvement claims. The control-plane
owner updates this when event custody, transition, deployment or privacy changes.
