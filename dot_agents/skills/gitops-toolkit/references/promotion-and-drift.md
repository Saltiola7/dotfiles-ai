# GitOps promotion and drift

Identify the repository directory and owner of each environment, the reviewed
promotion branch or commit, the exact artifact digest, and environment-specific
configuration. Carry the verified artifact from one environment to the next
through the established review. Preserve the project's approval, secret
management and verification owners.

1. Compare reviewed desired state, rendered intent, and observed state for the
   same target and revision. Distinguish controller-owned drift, documented
   ignored or admission-managed fields, rollout delay, and manual overrides.
2. Map dependency order, expected conditions and rollback points. Verify that the
   controller fetched the intended revision and the workload became healthy
   before claiming promotion. An artifact existing in a registry is not delivery.
3. Prefer a reviewed desired-state revert to the last known-good revision or
   digest. Confirm that dependency versions, persistent data and migrations can
   tolerate the rollback. Check pruning and deletion impact before proposing any
   action. Keep any approved emergency cluster override in the incident record
   and reconcile it through Git before closing.

Keep diagnosis and proposals read-only until the owner approves a state change.
Do not expand drift exclusions, suspend reconciliation or apply live edits solely
to make an observed difference disappear.
