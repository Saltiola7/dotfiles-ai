# Flux OCI sources and image automation

Confirm installed APIs, controller versions, authorized context and namespace
before inspecting live state. Use `flux get sources oci --context "$context"
-n "$namespace"` and the installed `flux get images` subcommands for scoped
diagnosis. Do not print registry, Git or signature-verification Secret data.

| Stage | Evidence |
|---|---|
| OCI source | `OCIRepository` selected ref, observed artifact revision/digest, verification condition if configured, and any fetch or authentication failure |
| Consumer | Exact source reference and attempted/applied revision of the Kustomization or HelmRelease. Confirm that the chart or manifest consumer read the intended artifact. |
| Image scan and selection | `ImageRepository` scan freshness and `ImagePolicy` filter/order, selected tag and digest when reflected; distinguish a mutable tag from a pinned digest |
| Git write-back | `ImageUpdateAutomation` source and update path, markers, selected policy, target branch and observed push commit. A successful push is not proof the target cluster applied that revision. |

Follow the actual dependency chain and compare matching revisions. Preserve the
project's registry authentication, verification, tag/digest and branch
protection policies; a failed verification must remain visible. Report
unavailable or cross-namespace evidence explicitly. If the owner approves a
fix, propose the smallest reviewed desired-state change and name the follow-up
reconciliation evidence. Do not rerun image automation or push as part of reads.

References: [OCIRepository](https://fluxcd.io/flux/components/source/ocirepositories/),
[ImagePolicy](https://fluxcd.io/flux/components/image/imagepolicies/),
[ImageUpdateAutomation](https://fluxcd.io/flux/components/image/imageupdateautomations/).
