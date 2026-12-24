# Validate a settled remote candidate once

Owner: lifecycle and QA maintainer. Profile: [lifecycle](../PROFILE.md).
Risk: elevated. This guidance slice consumes [tree proof](../../../initiatives/dbsctr-swarm-validation/TREE-PROOF.md)
and the existing [integration guard](workflow-integration-ci.md); it does not
create repair authority, own a consumer pipeline, or supersede any required gate.
Its source contract depends on delivered queue correspondence and existing
evidence custody. OpenCode native event attribution is not a prerequisite:
the guidance relies on authenticated tree proof and supervised repair inputs,
not session timing or inferred activity.

| State | Action |
|---|---|
| An enrolled consumer is editing | Record actual focused local checks: the consumer's configured Ruff, Tach and owned unit check where applicable. Target under three seconds per focused check, measured separately from correctness. Preserve declared authorities, isolation, check scope and required predecessors. |
| The final Gate Commit settles the tree | Authenticate and reuse one current, complete proof for the exact tree and pinned plan, runtime and toolchain. An existing producer run remains with the producer. A changed tree or material binding needs fresh admission; never rerun unchanged complete evidence just to create another receipt. |
| Remote, PR or Merge Queue check fails | Classify against authenticated exact native identity and retain the failure. Consumer/producers retain their repair and proof ownership. Only the existing supervised, digest-approved mechanical `ci-repair` route may reserve an attempt. Use its durable per-problem maximum of three across heads and restarts. |
| A repair changes the tree or validation base | Recheck affected gates; require fresh proof and native CI for the revised tested candidate. Material scope, uncertain diagnosis, lost custody, expired approval, exhausted budget, missing authority or an unsafe remedy stops the loop. |

**Text Equivalent.** Local evidence and remote validation retain separate
decisions. A supervised bounded loop can proceed through a fresh approval and
reservation for each eligible attempt; it stops on green or the first governing
blocker. Unattended repair remains deferred pending separately qualified policy,
actor, attempt accounting and producer handoff. Do not dispatch remote jobs,
apply patches from untrusted CI output, enable automatic merge, waive required
checks or change routing through this guidance.

## Validation and promotion

After serial dependencies, reconcile existing `dbsctr` and `qa` guidance and
review all affected owners. Prove unchanged-tree reuse, changed-tree
invalidation, unavailable lanes, retained failures, attempt exhaustion and
protected current-base requirements in disposable fixtures. The
[candidate plan](../../../initiatives/dbsctr-cycle-speed/REMOTE-VALIDATE-ONCE.plan.json)
is source only; the consumer must separately qualify the remote producer.

## Visual Evidence

Interaction, state, boundary, trust and dependency: required table and Text
Equivalent (who acts when and when must they stop?). Schema: not applicable;
existing records are reused. Quantitative: not applicable until qualified
consumer measurements exist. Lifecycle owns revisions to the loop and authority.
