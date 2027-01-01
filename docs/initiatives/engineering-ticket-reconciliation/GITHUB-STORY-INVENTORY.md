# Offline GitHub Story inventory and status-index projection

`github-story-inventory` · `TICKET-GITHUB-INVENTORY-001` · Method Revision 3.30 ·
[DBSCTR Lifecycle](../../specs/dbsctr_v3_lifecycle/PROFILE.md) · Elevated risk ·
Python and Security

This slice prepares the source foundation for **GitHub-first visibility on
[#450](https://github.com/Saltiola7/dotfiles-ai/issues/450)** in the
[Initiative](README.md). The operator selected a dated status-index comment on
`#450` as the first visible milestone, covering existing canonical outcome
issues `#450`–`#454` and grouped uncovered unfinished work without modifying
original issue descriptions, disturbing closed `#451`, or touching synthetic
smoke `#439`. Live GitHub writes, repository enrollment and automated sync
activation follow in `github-issues`.

## Why a source slice comes first

`Saltiola7/dotfiles-ai` already exceeds 500 combined GitHub issues and pull
requests, so `IssueCreateCandidate._scan_all_states()` fails with
`github_combined_inventory_budget_exceeded` before reaching an empty
terminating page. `github_readback.py` projects only raw Markdown bodies and
cannot project a mapped GitHub issue observation for `reconciliation.plan`.
Nothing yet renders or validates the privacy-checked `#450` status-index
comment from approved outcome facts.

Deliver those three offline capabilities in one lifecycle source slice with
synthetic fixtures and loopback pagination tests. Keep credentials, live HTTP
calls, host enablement and tracker writes out of this slice.

## Scope and contracts

### 1. Production-sized mixed GitHub pagination

Extend `private_dot_config/dotfiles-ai/engineering_ticket_upkeep/issue_create_candidate.py`
so all-state GitHub scanning scales across production-sized mixed issue and
pull-request listings exceeding 500 combined rows:

- Raise the default GitHub combined scan ceiling to at least `5000` rows
  (`GITHUB_MAX_SCANNED_ROWS = 5000`, `MAX_ROWS = 500`, `PAGE_SIZE = 100` for
  GitHub or equivalent bounded page budget reaching an empty terminating page)
  while keeping explicit fail-closed budget enforcement when a listing still
  exceeds the ceiling.
- Keep the empty-page termination rule: a short non-empty page never proves
  completeness.
- Exclude valid `pull_request` rows whose `pull_request.url` matches
  `https://api.github.com/repos/<owner>/<repo>/pulls/<number>`; refuse missing,
  non-object or mismatched `pull_request` markers with
  `ambiguous_github_pull_request_row`.
- Preserve closed issues in all-state coverage and refuse duplicate numeric IDs,
  duplicate issue numbers, wrong URLs or repository-ID drift.

### 2. Offline mapped GitHub issue readback

Keep `github_readback.project_raw_issue` compatible with existing callers and
add `project_mapped_issue` in
`private_dot_config/dotfiles-ai/engineering_ticket_upkeep/github_readback.py`:

```python
def project_mapped_issue(
    payload: bytes, *, response_status: int, response_url: str,
    verified_repository_id: int, expected: NativeIssue,
    key: StoryKey, workflow: Workflow | None = None,
    excluded_numbers: frozenset[int] = frozenset({439}),
) -> NativeStory: ...
```

- Verify `response_status == 200`, exact `response_url`, `verified_repository_id`,
  1 MiB UTF-8 JSON without duplicate keys, non-PR identity, exact `number`,
  immutable `id` and `node_id`, and `number not in excluded_numbers` (refusing
  synthetic smoke `#439` before projection).
- Validate nonblank single-line printable `title`, canonical UTF-8 `body`
  (`""` allowed only when explicitly empty string, never `null`), exact `"open"`
  or `"closed"` `state`, canonical label names from `labels`, and RFC 3339 UTC
  `updated_at`.
- Compute a deterministic SHA-256 observation `revision` over bound native
  identity, state, sorted label names, `updated_at`, `title` and `body`.
- When `workflow` is supplied, require `NativeStory.lifecycle(workflow)` to
  resolve consistently with open/closed state or hold as unmapped when the
  caller evaluates lifecycle transitions; when `workflow` is `None`, still
  return the verified `NativeStory` for visibility-only indexing and adoption
  review without requiring pre-created workflow labels.

### 3. Deterministic `#450` status-index projection

Add `private_dot_config/dotfiles-ai/engineering_ticket_upkeep/github_status_index.py`
to render and validate the dated status-index comment for `#450`:

- Consume a pinned snapshot date, canonical tracker anchor (`#450`), approved
  canonical outcome entries (`#450`–`#454`), and optional grouped uncovered
  unfinished outcome rows (current and unfinished scope only; no retrospective
  historical creation).
- Each row carries issue reference (or proposed outcome slug for an uncovered
  group), plain title, status (`Active`, `Parked`, `Blocked`, `In Review`, or
  `Closed`), concise blocker or dependency note, next concrete action, and
  verified PR references where present.
- Enforce single-active-outcome focus when `max_active=1` (default): zero or
  more than one `Active` row raises a bounded `ValueError` reason unless the
  caller explicitly passes a higher limit.
- Refuse synthetic smoke `#439`, duplicate issue numbers or outcome IDs, any
  proposal to rewrite an existing issue's original description in index mode,
  control characters, local filesystem paths, transient session identifiers, or
  any string matching the repository's banned/legacy public-content patterns.
- Emit normalized Markdown containing one deterministic comment-state digest
  line so a subsequent sync can detect unchanged status and skip duplicate
  comments.

## Acceptance matrix

| Given | When | Required observation |
|---|---|---|
| Mixed GitHub inventory with >500 combined rows (mostly PRs plus open and closed issues) | Scan all states | Complete only after an empty terminating page, exclude valid PRs, retain closed `#451` and open `#450`/`#452`–`#454`, and hold if the page budget is exhausted before an empty page. |
| A listing or direct read referencing synthetic smoke `#439` or a PR payload | Project mapped issue or build status index | Refuse with a bounded reason; never adopt `#439` or project a PR as an issue. |
| One mapped GitHub issue JSON with reordered keys or unrelated fields | Call `project_mapped_issue` twice | Identical `NativeStory` and SHA-256 `revision`; title, body, open/closed state or label drift changes `revision` and surfaces only the changed fields to `reconciliation.plan`. |
| Canonical outcomes `#450` (Active) and `#451` (Closed) plus `#452`–`#454` (Parked) and grouped unfinished work | Render `#450` status index | Emit deterministic Markdown table, blockers, next step, linked PRs and state digest; re-rendering identical facts produces identical bytes. |
| Two outcomes marked `Active` under default single-feature focus, or text containing a private path or banned identifier | Render `#450` status index | Refuse with a bounded `ValueError` before emitting Markdown. |

## Validation and delivery

The [applicability plan](GITHUB-STORY-INVENTORY.plan.json) binds
[`docs/specs/dbsctr_v3_lifecycle/PROFILE.md`](../../specs/dbsctr_v3_lifecycle/PROFILE.md).
Domain, Behavior, Spec, Contract, Test-driven Implementation, Refactor,
Review/Integrate and Maintain/Retire are required. Release, Deploy and Operate
are not applicable for this offline source slice.

Run the [early publication checks](../../specs/dbsctr_v3_lifecycle/features/early-delivery-checks.md),
compile changed Python modules, run pinned `ty check` with
`--extra-search-path private_dot_config/dotfiles-ai` and `--extra-search-path tests`,
and run:

```sh
uv run --frozen --python 3.14 --group test pytest \
  tests/test_engineering_ticket_*.py tests/test_synthetic_jira_reported_shape.py -q
```

Deliver via `--delivery-intent draft_pr --integration-mode draft_pr` to `main`
under the [verified merge](../../specs/dbsctr_v3_lifecycle/features/draft-merge-completion.md)
contract. Rollback reverts the three source files and tests without migrating
journals or touching live issues.

## Delegation handoff

| Task | Outcome and target | Prerequisite evidence | Writable paths and shared resources | Validation authority and owner |
|---|---|---|---|---|
| `github-story-inventory` (`TICKET-GITHUB-INVENTORY-001`, **ready now**) | Scale GitHub mixed pagination >500 rows, add `project_mapped_issue`, and add deterministic `#450` status-index renderer in `Saltiola7/dotfiles-ai` | Delivered `#474` (`guarded-upkeep`) and `#476` (`tracker-distribution`); committed Discovery closure | `private_dot_config/dotfiles-ai/engineering_ticket_upkeep/{issue_create_candidate,github_readback,github_status_index}.py`, `tests/test_engineering_ticket_{issue_create_candidate,github_readback,github_status_index}.py`, `docs/specs/dbsctr_v3_lifecycle/changelog.d/TICKET-GITHUB-INVENTORY-001.md` (or `CHANGELOG.md`); one writer (`S2` / active Build primary) so shared tracker fixtures stay conflict-free | Early publication checks, `ty check`, affected `pytest` (`3.14`), and hosted `test (3.14)` PR check; Build primary |
| `github-issues` (waits on `github-story-inventory`) | Publish verified `#450` status index, then qualify repository-scoped GitHub Issues write access, disposable create + lost-response recovery, adoption, PR linkage and guarded edits | Verified merge of `github-story-inventory` and operator target/write authorization | `Saltiola7/dotfiles-ai` tracker enrollment/adapters and `#450` status comment; exclusive repository issue-writer lease | Live readback, recovery and preservation proofs + `test (3.14)`; `S2` / Build primary |
| `jira-terminal-upkeep` (waits on `github-issues`) | Align `story_effects` / `story_plan` / `guarded_upkeep` with `INT-029` shared terminal Jira status + distinct approved resolution IDs | Verified completion of `github-issues` (preserving single-feature focus) and delivered `#487` | `private_dot_config/dotfiles-ai/engineering_ticket_upkeep/{story_effects,story_plan,guarded_upkeep}.py`, `tests/test_engineering_ticket_guarded_upkeep.py` | Early publication checks, `ty check`, affected `pytest` (`3.14`), hosted `test (3.14)`; Build primary |
| `jira-pilot` (waits on `jira-terminal-upkeep`) | Enroll the approved Jira consumer privately and qualify one existing mapped Story through verified delivery before expanding to other active work | Verified merge of `jira-terminal-upkeep` and consumer-local authorization | Consumer-private `AGENTS.md`, `dbsctr-tracker.toml` and private pilot evidence only | Consumer CI gate + exact ACLI/v3 readback proofs; Build primary in consumer checkout |

Keep work with one active writer (`github-story-inventory` only) because all
three Python files share the `engineering_ticket_upkeep` package and test
fixtures, and operator steering prioritizes finishing GitHub visibility before
starting Jira changes.

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary and data/trust | required: diagram below separates public GitHub issue facts, offline projection and future live comment/write admission |
| Interaction and state | required: acceptance matrix above covers >500-row scan termination, `#439` refusal, revision stability and single-active status rendering |
| Schema | not_applicable: reuses `NativeIssue`, `NativeStory` and deterministic Markdown digest markers without new persistent stores |
| Dependency/deployment | required: delegation handoff table above orders `github-story-inventory` → `github-issues` → `jira-terminal-upkeep` → `jira-pilot` |
| Quantitative | not_applicable: `5000` scanned rows and `max_active=1` are bounded policy guards, not measured throughput benchmarks |

**How do GitHub inventory facts become a `#450` status index without unguarded writes?**

```mermaid
flowchart LR
    accTitle: Offline GitHub inventory and status-index flow
    accDescr: Bounded mixed pagination filters pull requests and synthetic smoke issue 439, projects mapped issues, and renders a privacy-checked status index for issue 450 before any live write slice runs.
    L[All-state GitHub pages >500 rows] --> F[Exclude valid PRs and refuse malformed rows or #439]
    F --> M[project_mapped_issue -> NativeStory + revision]
    A[Approved canonical outcomes #450-#454 and unfinished groups] --> I[github_status_index renderer]
    M --> I
    I --> C[Privacy-checked dated #450 status-index Markdown + state digest]
```

**Text Equivalent:** All-state pagination walks mixed GitHub pages until an
empty terminating page, excludes valid pull requests, and refuses malformed rows
or synthetic smoke `#439`. `project_mapped_issue` produces a verified
`NativeStory` and deterministic revision. `github_status_index` combines those
observations with approved canonical and unfinished outcome groups into a
privacy-checked Markdown status comment and state digest without performing any
network call or mutating original issue descriptions. Canonical owner: DBSCTR
Lifecycle; update this visual whenever the pagination ceiling, mapped fields or
index contract change.
