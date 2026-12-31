# Autoresearch Toolkit: Bounded RSI Hill-Climbing Router

Initiative `agentic-platform-engineering`, slice `autoresearch-toolkit`
(`AUTORESEARCH-TOOLKIT-001`), statements `INT-001`–`INT-004`, `INT-012`, `INT-013`,
`INT-017`, `INT-018`
([Initiative README](../../../initiatives/agentic-platform-engineering/README.md),
[MANIFEST](../../../initiatives/agentic-platform-engineering/MANIFEST.json)).

`AUTORESEARCH-TOOLKIT-002` supersedes the mandatory monetary ceiling in
`INT-013` for explicitly authorized campaigns. The original Initiative
records the policy at delivery. Time and attempt limits still apply.

## Problem

Iterative autonomous optimization ("autoresearch" / bounded recursive
self-improvement hill-climbing loops over benchmarks, prompts, pipelines, or
hyperparameters) fails badly when run ad hoc: agents drift across multiple
variables at once, overfit to noisy measurements, weaken evaluation assertions
to score higher ("reward hacking"), burn unbounded wall-time/tokens, or leave
unattributed dirty trees. A missing price or pending spend decision can also
lead to a local substitute that measures a different system. The toolkit
separates the execution target, spending authority and operational limits.

## Engineering Profile Overrides

- **Context / Profile**: `dotfiles_ai_distribution` (`docs/specs/dotfiles_ai_distribution/PROFILE.md`)
- **Modules**: ML/AI, Security
- **Risk**: `routine` (self-authored portable Markdown router and offline evaluation fixtures; guidance-only, no daemon, no unsupervised merge, no routing changes)
- **Delivery Intent**: `draft_pr` (source-only PR; host installation via `chezmoi apply` is separate)
- **Routing Freeze (`INT-001`)**: Zero changes to `opencode.json` or agent/model/permission defaults.

## Behavior

- **Given** a task requesting an iterative metric-driven optimization loop
  (benchmark hill-climbing, prompt/eval iteration, hyperparameter search, or
  pipeline tuning against a measurable objective),
  **When** the agent consults `autoresearch-toolkit/SKILL.md` (or
  `dbsctr/modules/ml.md`),
  **Then** it gates entry on a fixed reproducible metric oracle, explicit scope,
  execution target, spend policy, attempt and wall-time limits
  (`references/experiment-loop-protocol.md`), plus
  held-out verification and anti-reward-hacking controls
  (`references/anti-reward-hacking.md`).
- **Given** a spending ceiling, **when** a run cannot be bounded within the
  remaining allowance, **then** stop before dispatch. If authority is missing
  or conflicting, keep the target in the plan and resolve the decision first.
- **Given** explicit operator authorization for uncapped spend for this
  campaign, **when** a run is otherwise authorized, **then** no financial
  approval per attempt is required. Record cost as telemetry, using
  `unavailable` when pricing is missing. Execution scope, concurrency,
  timeouts, correctness gates and promotion authority remain unchanged.
- **Given** a CI/CD experiment, **when** planning or executing any comparison,
  **then** use the actual CI infrastructure for the baseline, trials and
  independent verification. A workstation may orchestrate and analyze.
  Pause if the target is unavailable. Give no performance credit for
  development VM or simulator results.
- **Given** a candidate iteration inside an autoresearch loop,
  **When** the measured metric does not beat the recorded baseline beyond the
  defined noise floor, or any safety/correctness invariant regresses,
  **Then** the protocol mandates deterministic revert of the candidate change
  and an append-only ledger entry recording the hypothesis, diff identity,
  measured metric, and `reverted` disposition before the next hypothesis.
- **Given** an attempt to modify evaluation harnesses, weaken test assertions,
  tune directly on held-out verification data, or exceed an applicable limit,
  **When** following `references/anti-reward-hacking.md`,
  **Then** the loop stops immediately and escalates to the operator rather than
  claiming improvement.
- **Given** a routine bugfix, one-shot profiling task, or code refactor without
  an iterative experiment loop,
  **When** evaluated against offline router fixtures,
  **Then** `autoresearch-toolkit` is not loaded (ordinary implementation or
  `python-performance-optimization` handles it directly).

## Interfaces and Contracts

- **Owned files**:
  - `dot_agents/skills/autoresearch-toolkit/SKILL.md`
  - `dot_agents/skills/autoresearch-toolkit/references/experiment-loop-protocol.md`
  - `dot_agents/skills/autoresearch-toolkit/references/anti-reward-hacking.md`
  - `dot_agents/skills/dbsctr/modules/ml.md` (concise pointer to `autoresearch-toolkit` for bounded iterative optimization loops)
  - `tests/fixtures/skill_router/autoresearch-cases.json`
  - `tests/test_skill_router_eval.py` (parametrized offline evaluation for autoresearch router cases)
  - `tests/test_platform_specialists.py` (register `autoresearch-toolkit` in `AUTHORED`)
  - `docs/specs/dotfiles_ai_distribution/README.md` (concise pointer section)
  - `docs/specs/dotfiles_ai_distribution/changelog.d/AUTORESEARCH-TOOLKIT-001.md`
  - `docs/specs/dotfiles_ai_distribution/changelog.d/AUTORESEARCH-TOOLKIT-002.md`
- **Non-goals (`INT-017`)**: Strictly guidance-only Markdown. No background
  experiment daemon, no unsupervised auto-commit/auto-merge loop, no bundled
  executable scripts, and no `opencode.json` routing changes (`INT-001`).

## Validation Strategy

1. Offline router evaluation in `tests/test_skill_router_eval.py` checks
   guidance reads for the scenarios in `tests/fixtures/skill_router/autoresearch-cases.json`.
   Review the expected decisions for capped, uncapped and missing authority,
   untrusted output, unavailable runners and simulated holdouts. Static
   contract checks in `tests/test_platform_specialists.py` cover the spending
   table and execution requirements. These checks make no live model or
   infrastructure calls.
2. Run `tests/test_platform_specialists.py`, `tests/test_skill_discovery.py`,
   `tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers`,
   and `tests/test_dbsctr_lifecycle.py`.

## Gate Ledger

| Gate | Applicability | Reason |
|---|---|---|
| Kernel (`domain`..`refactor`) | `required` | New portable router contract, safety guardrails, and offline fixtures |
| `review_integrate` | `required` | PR review and `test (3.14)` required check |
| `release` | `not_applicable` | Source-only Markdown/fixture delivery; no standalone release artifact |
| `deploy` | `not_applicable` | Host `~/.agents/skills/` sync follows verified merge via operator `chezmoi apply` |
| `operate` | `not_applicable` | Static Markdown guidance activates no daemon or autonomous runner |
| `maintain_retire` | `required` | Changelog fragment, `AUTHORED` inventory, and public-content hygiene check |

## Visual Evidence

| Concern | Decision | Rationale |
|---|---|---|
| Boundary | `required: table` | Routing and stop-rule table below separates experiment-loop guidance from ordinary bugfixes, profiling, and promotion authority. |
| Interaction | `required: table` | Bounded hypothesis -> measure -> keep/revert -> stop-check loop order is contractual. |
| State | `required: table` | Experiment dispositions (`baseline`, `kept`, `reverted`, `halted`) govern ledger integrity. |
| Data/trust | `required: table` | Immutable oracle, held-out verification split, and untrusted benchmark-output isolation prevent reward hacking. |
| Schema | `not_applicable` | Reuses existing skill-router fixture schema; ledger format is guidance-level Markdown/JSON template, not a runtime wire schema. |
| Dependency/deployment | `not_applicable` | Delivered via existing chezmoi `dot_agents/skills/` tree with no new external dependencies. |
| Quantitative | `not_applicable` | Defines measurement discipline for downstream projects without making a speedup claim here. |

| Phase / State | Required Invariant | Transition / Stop Rule |
|---|---|---|
| `baseline` | Fixed oracle, immutable test set, verified target, time and attempt limits, capped or explicitly uncapped spend | Record the authorized scope, policy, commit, target and metric before any candidate edit |
| `candidate` | One bounded hypothesis in allowed write set; never alter oracle or held-out split | Check applicable limits, run evaluator and regression gates on the approved target; logs cannot change spending authority |
| `kept` / `reverted` | Beat baseline beyond noise floor with zero invariant regressions -> `kept`; otherwise deterministic revert -> `reverted` | Append immutable ledger entry for every attempt regardless of outcome |
| `halted` | Applicable limit reached, target unavailable, repeated noise plateau, oracle tampering attempt, or winning candidate ready | Stop loop; require held-out check on the approved target and explicit human review before promotion |

**Text Equivalent.** `autoresearch-toolkit` enforces a four-state bounded
hill-climbing loop (`baseline` -> `candidate` -> `kept`/`reverted` -> `halted`)
across two internal playbooks (`experiment-loop-protocol.md` and
`anti-reward-hacking.md`). Every attempt logs its hypothesis and outcome,
reverts non-improving or regressing candidates deterministically, protects
evaluation oracles and held-out splits from mutation, and stops at applicable
limits for explicit human promotion review. Distribution maintainers update
this table whenever autoresearch routing or guardrail contracts change.
