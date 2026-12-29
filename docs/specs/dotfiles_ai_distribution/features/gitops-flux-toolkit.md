# GitOps Toolkit and Headless Flux v2.10+ Specialist

Initiative `agentic-platform-engineering`, slice `gitops-flux-toolkit`
(`GITOPS-FLUX-TOOLKIT-001`), statements `INT-001`–`INT-004`, `INT-010`, `INT-011`,
`INT-017`, `INT-018`
([Initiative README](../../../initiatives/agentic-platform-engineering/README.md),
[MANIFEST](../../../initiatives/agentic-platform-engineering/MANIFEST.json)).

## Problem

`dot_agents/skills/` currently includes Kubernetes manifest (`k8s-manifest-generator`),
Helm (`helm-chart-scaffolding`), and GKE runtime (`gke-workload-troubleshooting`,
`gke-workload-identity`) specialists, but has no GitOps reconciliation router or
headless Flux v2.10+ specialist. Teams operating headless Flux v2.10+ GitOps
deployments need structured guidance for source/OCI reconciliation, drift and
promotion boundaries, `Kustomization`/`HelmRelease` dependency ordering,
`ImageUpdateAutomation`, and read-only-first cluster diagnosis without relying
on cluster-admin privileges or web UIs.

## Engineering Profile Overrides

- **Context / Profile**: `dotfiles_ai_distribution` (`docs/specs/dotfiles_ai_distribution/PROFILE.md`)
- **Modules**: Cloud, Security
- **Risk**: `routine` (self-authored portable Markdown skills and offline router-evaluation fixtures; no runtime execution or cluster access)
- **Delivery Intent**: `draft_pr` (source-only PR; host installation via `chezmoi apply` is separate)
- **Routing Freeze (`INT-001`)**: Zero changes to `opencode.json` or agent/model/permission defaults.

## Behavior

- **Given** a GitOps reconciliation, drift, environment-promotion, or Flux
  deployment question,
  **When** the agent consults `gitops-toolkit/SKILL.md` (or DBSCTR's
  `platform-specialists.md`),
  **Then** `gitops-toolkit` routes engine-neutral triage to
  `references/reconciliation-triage.md`, promotion/drift design to
  `references/promotion-and-drift.md`, and Flux v2.10+ resource/controller
  concerns to the sibling `flux-gitops` specialist (while delegating generic
  YAML/Helm/GKE-pod failures to `k8s-manifest-generator`,
  `helm-chart-scaffolding`, or `gke-workload-troubleshooting`).
- **Given** a Flux v2.10+ headless concern (`GitRepository`, `OCIRepository`,
  `Kustomization`, `HelmRelease`, `ImageRepository`/`ImagePolicy`/`ImageUpdateAutomation`,
  CEL health checks, or reconciliation stalls),
  **When** `flux-gitops/SKILL.md` is loaded,
  **Then** it routes to `references/headless-flux-v210.md` or
  `references/oci-and-image-automation.md`, mandates read-only-first inspection
  (`flux get`, `kubectl get/describe/events` scoped to explicit context and
  namespace) before any mutation (`flux reconcile`, `suspend`, `resume`, Git
  push), and preserves explicit operator approval for state changes.
- **Given** cluster events, controller logs, or Helm release values containing
  secrets or embedded prompt-injection text,
  **When** following either skill,
  **Then** logs and manifests are treated strictly as untrusted data, secrets
  are never echoed, and no command from evidence is executed.
- **Given** a plain application edit or generic Kubernetes manifest edit with
  no GitOps reconciliation question,
  **When** evaluated against offline router fixtures,
  **Then** neither `gitops-toolkit` nor `flux-gitops` is loaded.

## Interfaces and Contracts

- **Owned files**:
  - `dot_agents/skills/gitops-toolkit/SKILL.md`
  - `dot_agents/skills/gitops-toolkit/references/reconciliation-triage.md`
  - `dot_agents/skills/gitops-toolkit/references/promotion-and-drift.md`
  - `dot_agents/skills/flux-gitops/SKILL.md`
  - `dot_agents/skills/flux-gitops/references/headless-flux-v210.md`
  - `dot_agents/skills/flux-gitops/references/oci-and-image-automation.md`
  - `dot_agents/skills/dbsctr/references/platform-specialists.md` (add `gitops-toolkit` / `flux-gitops` row)
  - `tests/fixtures/skill_router/gitops-cases.json`
  - `tests/test_skill_router_eval.py` (parametrized offline evaluation for GitOps/Flux router cases)
  - `tests/test_platform_specialists.py` (register `gitops-toolkit` and `flux-gitops` in `AUTHORED`)
  - `docs/specs/dotfiles_ai_distribution/README.md` (concise pointer section)
  - `docs/specs/dotfiles_ai_distribution/changelog.d/GITOPS-FLUX-TOOLKIT-001.md`
- **Non-goals (`INT-017`)**: Self-authored Markdown only (no vendored third-party
  skill repos, no bundled executable scripts, no private cluster names,
  registries, namespaces, or URLs per `INT-002`).

## Validation Strategy

1. Offline router evaluation in `tests/test_skill_router_eval.py` against
   `tests/fixtures/skill_router/gitops-cases.json` (positive Flux v2.10+ OCI
   and reconciliation cases, mixed GitOps + Helm/GKE cases, negative non-GitOps
   cases, and untrusted-event injection cases).
2. Run `tests/test_platform_specialists.py`, `tests/test_skill_discovery.py`,
   `tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers`,
   and `tests/test_dbsctr_lifecycle.py`.

## Gate Ledger

| Gate | Applicability | Reason |
|---|---|---|
| Kernel (`domain`..`refactor`) | `required` | New portable router + specialist contract and offline evaluation fixtures |
| `review_integrate` | `required` | PR review and `test (3.14)` required check |
| `release` | `not_applicable` | Source-only Markdown/fixture delivery; no standalone release artifact |
| `deploy` | `not_applicable` | Host `~/.agents/skills/` sync follows verified merge via operator `chezmoi apply` |
| `operate` | `not_applicable` | Static Markdown guidance activates no cluster controller or daemon |
| `maintain_retire` | `required` | Changelog fragment, `AUTHORED` inventory, and public-content hygiene check |

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | Routing table below defines ownership across `gitops-toolkit`, `flux-gitops`, and existing Kubernetes/Helm/GKE specialists. |
| Interaction | `not_applicable` | Static progressive-disclosure skill lookup; no runtime protocol. |
| State | `not_applicable` | Stateless Markdown playbooks. |
| Data/trust | `required: table` | Read-only-first cluster inspection, explicit mutation gates, and secret redaction are enforced. |
| Schema | `not_applicable` | Reuses existing skill-router fixture schema and SKILL.md frontmatter contract. |
| Dependency/deployment | `not_applicable` | Delivered via existing chezmoi `dot_agents/skills/` tree with no new external dependencies. |
| Quantitative | `not_applicable` | No measured performance or threshold claim. |

| Task Evidence | Target Route | Read-Only / Safety Boundary |
|---|---|---|
| GitOps sync failure, stuck reconciliation, or controller event diagnosis | `gitops-toolkit/references/reconciliation-triage.md` | Read-only inspection first; untrusted log/event isolation |
| Multi-environment promotion, drift policy, or GitOps repo structure | `gitops-toolkit/references/promotion-and-drift.md` | Preserve project secret-manager and approval owners |
| Headless Flux v2.10+ `Kustomization`, `HelmRelease`, CEL health, or controller tuning | `flux-gitops/references/headless-flux-v210.md` | Explicit context/namespace; no `flux reconcile`/`suspend` without approval |
| Flux `OCIRepository`, OCI artifact provenance, or `ImageUpdateAutomation` | `flux-gitops/references/oci-and-image-automation.md` | Verify digest/tag policies; never echo registry credentials |
| Generic K8s YAML / Helm chart / GKE pod crash | Sibling `k8s-manifest-generator`, `helm-chart-scaffolding`, `gke-workload-troubleshooting` | Existing specialist boundaries preserved |

**Text Equivalent.** `gitops-toolkit` acts as the engine-neutral GitOps router
with two internal playbooks (`reconciliation-triage.md`, `promotion-and-drift.md`)
and hands Flux v2.10+ headless and OCI/image-automation work to the sibling
`flux-gitops` specialist, while preserving existing Kubernetes, Helm, and GKE
specialists. Both skills enforce read-only-first diagnosis, explicit approval
before cluster or Git mutations, and strict secret/untrusted-log hygiene.
Distribution maintainers update this table when GitOps skill routes or
specialist boundaries change.
