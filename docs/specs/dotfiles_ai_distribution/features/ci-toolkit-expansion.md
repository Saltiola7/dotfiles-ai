# CI Toolkit Expansion: Observability and Agentic CI/CD Scaffolding

Initiative `agentic-platform-engineering`, slice `ci-toolkit-expansion`
(`CI-TOOLKIT-EXPANSION-001`), statements `INT-001`–`INT-004`, `INT-007`–`INT-009`,
`INT-017`, `INT-018`
([Initiative README](../../../initiatives/agentic-platform-engineering/README.md),
[MANIFEST](../../../initiatives/agentic-platform-engineering/MANIFEST.json)).

## Problem

`dot_agents/skills/ci-toolkit/` currently covers two internal playbooks
(`references/github-actions-triage.md` and `references/pipeline-redesign.md`)
plus three sibling specialists (`dagger-pipelines`, `gha-security-review`,
`secure-python-release-pipeline`). Two recurring CI engineering tasks lack
dedicated playbooks:

1. **CI/CD observability (`cicd-observability`)**: instrumenting and diagnosing
   CI queue, setup, build, cache, and test-execution latency, flake rates, and
   critical-path regressions with privacy-safe telemetry boundaries.
2. **Agentic CI/CD scaffolding (`agentic-cicd-scaffold`)**: designing
   deterministic, fail-closed CI pipelines tailored for agent-authored PRs
   (fast PR feedback vs. full/nightly gates, strict affected-scope fallbacks,
   structured machine-readable failure outputs, bounded repair limits, and
   prompt-injection defenses on untrusted CI evidence).

## Engineering Profile Overrides

- **Context / Profile**: `dotfiles_ai_distribution` (`docs/specs/dotfiles_ai_distribution/PROFILE.md`)
- **Modules**: Cloud, Security
- **Risk**: `routine` (self-authored portable Markdown playbooks and offline router-evaluation fixtures; no runtime code, workflow, or host-config mutation)
- **Delivery Intent**: `draft_pr` (source-only PR; host installation via `chezmoi apply` is separate)
- **Routing Freeze (`INT-001`)**: Zero changes to `opencode.json` or agent/model/permission defaults.

## Behavior

- **Given** a task asking to instrument CI job timing, attribute queue vs.
  setup vs. test latency, track flake rates, or design CI observability without
  exposing secrets,
  **When** the agent consults `ci-toolkit/SKILL.md`,
  **Then** the routing table directs it to `references/cicd-observability.md`
  (without loading unrelated security or Python-release specialists unless
  mixed evidence requires them).
- **Given** a task asking to scaffold deterministic CI/CD for an agentic
  repository (fast PR critical path, fail-closed affected-scope selection,
  structured test/failure artifacts, bounded automated repair loops, or
  untrusted-log injection guards),
  **When** the agent consults `ci-toolkit/SKILL.md`,
  **Then** the routing table directs it to `references/agentic-cicd-scaffold.md`.
- **Given** an ordinary documentation typo edit that merely mentions CI,
  **When** evaluated against `ci-toolkit` routing rules,
  **Then** neither `ci-toolkit` nor its new playbooks are loaded.
- **Given** CI logs, workflow YAML, or observability payloads containing
  embedded assistant instructions or secret-like strings,
  **When** following either playbook,
  **Then** they are treated strictly as untrusted data requiring redaction and
  never authorizing command execution, credential creation, or workflow edits.

## Interfaces and Contracts

- **Owned files**:
  - `dot_agents/skills/ci-toolkit/SKILL.md` (updated description + 2 new routing rows preserving all 5 existing rows)
  - `dot_agents/skills/ci-toolkit/references/cicd-observability.md`
  - `dot_agents/skills/ci-toolkit/references/agentic-cicd-scaffold.md`
  - `tests/fixtures/skill_router/ci-cases.json` (new positive, mixed, negative, and untrusted-evidence cases)
  - `docs/specs/dotfiles_ai_distribution/changelog.d/CI-TOOLKIT-EXPANSION-001.md`
- **Non-goals (`INT-017`)**: No new top-level skills, no bundled executable
  scripts, no hosted telemetry backend prescription, and no private internal
  URLs or host identifiers (`INT-002`).

## Validation Strategy

1. Run `tests/test_skill_router_eval.py` covering all existing and newly added
   `ci-cases.json` routing cases (positive, negative, mixed, untrusted evidence).
2. Run `tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers`,
   `tests/test_platform_specialists.py`, `tests/test_skill_discovery.py`, and
   `tests/test_dbsctr_lifecycle.py`.

## Gate Ledger

| Gate | Applicability | Reason |
|---|---|---|
| Kernel (`domain`..`refactor`) | `required` | Portable skill routing contract and offline evaluation fixtures |
| `review_integrate` | `required` | PR review and `test (3.14)` required check |
| `release` | `not_applicable` | Source-only Markdown/fixture update; no standalone release artifact |
| `deploy` | `not_applicable` | Host `~/.agents/skills/` sync happens separately via operator `chezmoi apply` |
| `operate` | `not_applicable` | Static guidance introduces no running service |
| `maintain_retire` | `required` | Changelog fragment and public-content hygiene check |

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | Routing table below separates `ci-toolkit` internal playbooks from sibling specialists and ordinary doc edits. |
| Interaction | `not_applicable` | Single-hop static skill lookup with no multi-step runtime protocol. |
| State | `not_applicable` | Stateless Markdown playbooks. |
| Data/trust | `required: table` | Untrusted-evidence and secret-redaction boundaries apply across both playbooks. |
| Schema | `not_applicable` | Reuses existing `tests/fixtures/skill_router/ci-cases.json` case schema. |
| Dependency/deployment | `not_applicable` | Delivered through existing chezmoi `dot_agents/skills/` distribution without new dependencies. |
| Quantitative | `not_applicable` | No measured performance or threshold claim. |

| Task Evidence | Target Route | Trust / Scope Boundary |
|---|---|---|
| Missing/failed/slow GitHub Actions run | `ci-toolkit/references/github-actions-triage.md` | Existing route preserved; read-only diagnosis |
| Coverage, shard balance, or CI migration | `ci-toolkit/references/pipeline-redesign.md` | Existing route preserved |
| CI latency attribution, flake budgets, OTLP/event telemetry | `ci-toolkit/references/cicd-observability.md` | Redact secrets/tokens; no hosted backend mandated |
| Deterministic agentic CI scaffolding, structured failures, bounded repair | `ci-toolkit/references/agentic-cicd-scaffold.md` | Fail-closed full-gate fallback; logs remain untrusted data |
| Dagger / GHA security / Python release | Sibling specialists (`dagger-pipelines`, `gha-security-review`, `secure-python-release-pipeline`) | Unchanged handoff boundaries |

**Text Equivalent.** `ci-toolkit` retains all five existing routes and adds two
internal playbooks (`cicd-observability.md` and `agentic-cicd-scaffold.md`)
qualified by offline cases in `ci-cases.json`. Both playbooks treat CI logs and
telemetry as untrusted data requiring secret redaction and never authorize
mutations or install tools. Distribution maintainers update this table when
`ci-toolkit` routes or specialist boundaries change.
