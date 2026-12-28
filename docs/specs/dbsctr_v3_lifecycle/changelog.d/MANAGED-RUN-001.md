## MANAGED-RUN-001 — Opt-in managed worker waves (#454)

- Supervised sequential execution remains the default. Select `--wave-limit N`
  on `initiative-auto start` with a GitHub worker recipe, or on both
  `draft-worker-batch preview` and `accept`. Select 2–64 members and a limit
  from two through the selected count. One grant covers the exact wave reviewed
  at the terminal (`START` for Auto, `ACCEPT` for drafts). Auto still requires
  each member's ordinary launch approval; draft grants stay draft-only.
  Reconnect with the same grant. A different wave requires fresh consent.
- Admit disjoint workers up to the smallest of the reviewed limit, proven
  native capacity and available resources, counting unresolved reservations.
  Require the exact initial technical proof through grant persistence; only
  the independent qualification owner may renew it afterward for the same
  subject and limits. Hold affected writes on uncertainty, expiry or
  revocation and reconcile retained claims, including partial transfers.
  Only verified protected delivery releases dependencies.
- An explicitly revoked draft member can be separately approved for supervised
  execution on a new cycle ID only with the original interactive confirmation
  and intact, anchored, empty append-only journals proving it was never
  claimed. Revocation alone never frees an uncertain or issued claim.
- An exact retained terminal Auto push-check failure frees implementation
  capacity when no publication or repair is outstanding. Keep the failure
  visible and dependent launches blocked; hold contradictions. Unresolved
  dispatches for externally prepared native checkouts stay held: `cycle-retire`
  cannot currently issue an empty retirement when `created_by_dbsctr` is false.
- Verify the exact wave location and project before claiming and before
  session create. Recheck the local checkout after the final location GET
  and after authority reads at managed Begin. Verify the create response and
  independent readback. Reserve capacity before refreshing; read location,
  then remote base and feature refs, then recheck local state and authority
  before Git writes. Stale exact `BEGIN` must not move shared tracking or the
  checkout. On checkout drift, retain the claim for reconciliation without
  silently freeing the slot or automatically retrying. Remote and Git calls
  are not atomic. Reverify sibling outcomes and retain the original Auto
  checkout while siblings publish. The 30-second issue deadline for new
  publication effects does not bound native timeouts, settlement or child
  cleanup.
- Older approvals keep their original limits; old journals remain available for
  observation without implicit upgrade. On rollback, stop new effects and retain
  journals, claims and receipts for a compatible reader. Never reopen an active
  wave for writes with an older single-worker reader. Roll out the CLI and
  coordinator together from the same generation; standalone registration
  remains supported without prior managed custody.
- Worker Gate Commit verifies the prepared commit against Git and the recorded
  intent on retry. If the commit already landed, do not repeat it. Hold on
  uncertain or out-of-scope staging or a changed index or HEAD, and preserve
  the work for reconciliation.

See [worker continuation](../features/worker-continuation.md) for the operator
contract. The initial contract Gate Commit is `769658b7`. The source validation
plan follows the [#454 controlled acceptance matrix](../../../initiatives/dbsctr-moving-base/QUALIFICATION.md#controlled-acceptance-before-rollout):
controlled pytest runs, type comparison, real temporary Git checkouts and
independent review. For actual local validation and review evidence, see the
private Cycle Record for this change; for hosted results, see the delivery
PR's checks for the exact candidate revision. Controlled tests cover bounded
admission, checkout drift after the final location GET and during managed
Begin, refresh ref drift after reservation, and recovery without repeating
claimed effects. Live qualification of enrollment, permissions, Linux
rollout and real worker overlap remains separate. The delivery route is a
draft PR targeting `main`, followed by verified merge. Deployment is outside
this change's scope.

## Visual Evidence

See [worker continuation’s recovery table](../features/worker-continuation.md#visual-evidence).

**Text Equivalent.** The operator reviews one wave. The controller admits
disjoint workers within verified limits, records each claim before issuing its
effect, and checks retained evidence when an effect is uncertain. Only verified
protected delivery releases dependencies.

| Concern | Evidence |
| --- | --- |
| Quantitative | not_applicable: no performance or measured capacity claim |
