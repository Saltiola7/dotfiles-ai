# GITOPS-FLUX-TOOLKIT-001 — Add GitOps and headless Flux guidance

Add engine-neutral reconciliation, promotion and drift playbooks plus a
headless Flux v2.10+ specialist for sources, readiness, Helm and image
automation. Keep live diagnosis read-only and scoped; Kubernetes, Helm chart
and GKE workload tasks retain their specialists.

Offline routing cases and disposable chezmoi delivery checks cover the new
bundles. Implementation: `72ff0308`. Delivery: draft PR to `main`. The source
cycle activates no controller, service or host configuration.

## Visual Evidence

See the [GitOps ownership and routing table](../features/gitops-flux-toolkit.md#visual-evidence).
**Text Equivalent.** The GitOps toolkit routes controller-neutral work and
hands Flux tasks to a dedicated specialist. Cluster and Git changes stay with
their existing owners. Quantitative: not applicable; no performance claim.
