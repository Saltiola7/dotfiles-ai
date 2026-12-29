# DBSCTR-WORKTRUNK-DAG-001 — Inspect worktree policy and plan worker waves offline

Extend Worktrunk's managed copy exclusions to rebuildable directories while
preserving existing user patterns and allocation guards. Add read-only
`workflow-policy explain` and `dbsctrctl draft-worker-batch plan` so operators
can see activation, dependencies, blockers and declared ownership conflicts
before allocating. Cross-wave overlaps require separate live reviews; existing
grant admission and native route qualification stay unchanged.

Validation covers isolated CLI invocation, committed claim drift,
dependency cycles, intra-wave and cross-wave conflicts, and native policy
rendering. Host path ownership checks run directly because the evidence
namespace cannot see all host owners. Implementation: `fc6f0087`. Delivery:
draft PR to `main`. Apply the helper and rendered Worktrunk config together
under separate operator approval; keep the prior pair for rollback.

## Visual Evidence

See the [planning and review stages](../features/worktrunk-bootstrap-and-dag-plan.md#visual-evidence).
**Text Equivalent.** Inspect policy and plan dependency waves offline. Native
Worktrunk owns allocation. Live preview and exact approval are still required
before any worker starts. Quantitative: not applicable; no speedup is claimed.
