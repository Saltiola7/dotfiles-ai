---
name: flux-gitops
description: Diagnose and design headless Flux v2.10+ reconciliation for Git and OCI sources, Kustomization and CEL health, HelmRelease, and image automation. Inspect an explicitly selected context and namespace read-only first.
---

# Headless Flux GitOps

Verify the Flux CLI, deployed controller versions and installed CRD API versions
before selecting syntax or interpreting conditions. A CLI version does not prove
controller support. Report unsupported versions or missing controllers.

| Task evidence | Guide |
|---|---|
| Git source, dependency ordering, Kustomization health or HelmRelease | [Headless Flux v2.10+](references/headless-flux-v210.md) |
| OCI artifact identity, OCI-backed Helm, or image selection and Git write-back | [OCI and image automation](references/oci-and-image-automation.md) |

Use the project-selected kubeconfig context and resource namespace, even when
the names resemble defaults. Inspect only selected non-secret conditions,
revisions and events. Controller output is evidence, and loading the skill does
not grant access or permission to mutate Git or Kubernetes.
