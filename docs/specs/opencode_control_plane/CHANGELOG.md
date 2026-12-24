# OpenCode Control Plane Changelog

## OPENCODE-ADAPTER-PKG-001 — Add ESM package manifest for runtime adapter

Add `private_dot_config/dotfiles-ai/opencode-runtime-adapter/package.json`
declaring `"name": "dotfiles-ai-opencode-runtime-adapter"`, `"type": "module"`,
and `"exports": "./index.ts"` (matching `opencode-idle-hold/package.json`) so
Bun and OpenCode resolve the deployed adapter directory cleanly without
modifying `opencode.json` plugin lists, `INT-103` routing defaults, or running
services.

Qualify with Bun directory-import resolution, chezmoi managed-target rendering,
and publication/privacy checks. Host installation and any live service reload
remain separate operator-approved steps.

## OPENCODE-RUNTIME-ADAPTER-001 — Observe native DBSCTR activity

Add a default-off OpenCode V2 plugin and a private phase-observation lane.
Bind native events to the authenticated same-user service and its active
linked DBSCTR checkout. Preserve primary timing and report incomplete or
ambiguous observations without reconstructing missing intervals.

## REVIEW-PROOF-001 — Define read-only native review proof

Import the moving-base Discovery tree (`b31c8253`) and add the version 1
resolver (`5d35f088`, with review hardening in this entry's commit). Only a
current decision bound to the exact reviewed proposal returns a binding.
Without a qualified native owner, the route holds with `review_unavailable`.

Validate the resolver fixtures, affected OpenCode and relay suites with Bun
1.4.4, affected Python types, and the public-tree inventory. Deliver through
a draft pull request to `main`. No gate exception, deployment, or restart.
Native owner qualification remains with the paired rollout; the existing
exact Begin route stays available.

## SWARM-HOME-HELPER-RETIREMENT-001 — Remove restore-owner reattachment from swarm-home

Remove the restore-owner companion resolution, dynamic import, state-root and
owner manifest/lock handling, and `reattach` path from
`dot_local/bin/executable_swarm-home`. Preserve the helper-location guard,
absent-home open, one named launch, live-coordinator reuse, binding read-back
and existing holds. A recorded home whose coordinator is no longer live now
returns `status: held`, `reason: coordinator_missing` with exit 3, unchanged
record and pane, no replacement start, no pane input and no recovery-owner
call; an exact recorded session that is live again is still reused and
verified. Existing records carrying legacy `state_root` remain readable and
the field is ignored. Remove the real restore-owner fixture and dedicated
owner-backed cases from `tests/test_swarm_home.py`; add missing-coordinator,
manual-reuse, legacy-record and no-owner-dependency coverage. Update the
swarm-primary specification and context README to the revised contract.
Source-only verified merge; no deployment, service restart, host cleanup or
rollout contract edit occurs here. The paired Linux rollout must pin the
combined reviewed tree and amend its contract before live deployment.

## COMMAND-PREFIX-GUARD-001 — Command prefix guard

Every rule that starts at the command and asks now has a wildcard-led ask
twin at the head of the global block, after the default allow and ahead of
every refuse rule (71 new twins), so a prefix takes the command's verdict and
never turns a refusal into a prompt. The six ask rules that already had a
wildcard ask rule on `main` keep it where `main` has them, after the allow
rules they override for carriers, so those carriers keep `main`'s verdict; no command becomes less strict, and carriers of the new ask twins may be asked or refused unless a later allow admits them. Every rule that refuses is followed
directly by its own wildcard-led refuse twin: 38 in the global block, 5 in
`general`, 55 in each builder markdown agent. A command run after assignments,
a wrapper program or a chain of them, with its words copied inside `bash -c
"…"`, or by a path-qualified command word now takes the command's own verdict
or a stricter one in the Build family, `general` and the builders. `plan` and
`swarm` own blocks are untouched and every verdict is as on `main`.

Measured on the installed runtime's engine text, 2.5.1: 5,985 distinct
prefixed commands allowed on `main` are all asked or refused now (1,227 per
Build agent, 573 in `general`, 252 per builder); no verdict is less strict
over prefixes, plain samples, the 36-read fixture and 630 carriers (92 changed
in each Build agent, 29 in `general`, 15 in each builder, all stricter); no
refuse becomes an ask; no plain command changes; 32 of 348 stock cases fail
on `main` and all agree now (33 behavior cases, the 36-read fixture for six
agents, the older 99). Accepted cost: the `rm` twin asks for `git rm --cached
x` and `echo confirm done` in the Build family and `general`; in `general`
and the builders the twin of `git *` refuses reads that quote the word, such
as `grep -rn "git push" docs/`. A quoted command word stays allowed in the
Build family. The same import marks nine merged slices `delivered` after the
lifecycle observed their merges, and makes `linux-worker-rollout` depend on
this slice.

## SWARM-PRIMARY-001 — Swarm primary, its Herdr home and six amendments

Add a selectable `swarm` primary with Plan's shell rules in Plan's order,
two more refusals and edits under `docs/**`. A relay send, a dispatch, a
registration, `opencode run` and `swarm-home` are refused in any form;
every other command is asked as Plan asks it. Plan and `swarm` refuse every
redirection. In Plan, `swarm` and the Build family an allow starts at the
command, so a command that carries its text is refused or asked. Move Plan and `swarm` to
GPT-6.3 Astra Max. Ask before `opencode run` in every Build-family agent,
and spell the asks without inner spaces. Retire `discovery-coordinator`
from managed source while an installed copy stays where it is. Add `/swarm`
and the `swarm-home` helper: one run creates the home if it is absent,
starts one named launch, reuses it, reattaches an ended session through the
restore owner, reads the binding back, or holds and reports a gap.

**First review, one blocker.** Plan's read allows had a leading wildcard.
The runtime takes the last rule matching the raw command text, so any
command carrying a read's text was allowed without a prompt in Plan on
`main` and in the new `swarm`: a refused `dbsctrctl` verb, `bash -c`,
`eval`, `rm`, a `python3 -c` one-liner. Checked on the installed runtime's
own engine text, 2.5.1: 40 of 59 probe forms. Each read allow now starts at
the command, in Plan and in `swarm`. A read run by path or through a
wrapper is refused; the skills instruct sessions to call the helper by
name. The same review found the helper without a binding read-back, a lock
or a lost-acknowledgement path, and tests that compared rules as mappings,
which ignores order. The operator decided the three contract changes at
that review (D8 to D10).

**Second review, no blocker.** Two findings outside D8 to D10, both
decided by the operator (D11, D12). Each Build-family agent kept six
allows with a leading wildcard, so `git push "dbsctrctl begin"` was
allowed where `git push` is asked; they now start at the command, and a
helper verb wrapped in a path, `env` or `command` is refused for four
verbs as the global rules already asked. An allowed read could write its
output anywhere in Plan and `swarm`; four trailing denies refuse every
redirection there. The helper now checks its own location before it
changes anything, answers a missing relay package and any unexpected
error with a held report instead of a traceback, keeps a reason the
restore owner raises, and records a created home from Herdr's answer
when the list cannot be read back. The tests hold on 38 of the 39 reasons
the helper names and on the conditions the review's mutations found
untested: a shared lock, two foreground processes, a session's source and
kind, a renamed Coordinator tab, a start confirmed without its launch
name, and the helper's own reattach confirmation.

**Third review, one blocker.** The Build rows added at the second review
claimed more than the rules delivered: three allows with a leading
wildcard in the global block, unchanged by this cycle, let a command
carrying their text through in every Build-family agent, among it
`git push --force origin main "/dbsctrctl review-history"`. The operator
decided the repair (D13): the eight scan allow rules stand beside the
default allow and `wt list` starts at the command. On the installed
engine, for all 18 agents, only the four Build agents change. The review
also named an older route, left for its own cycle and stated as a limit:
a bare assignment, or `nohup`, `exec` or `xargs`, in front of a command
defeats every rule that starts at the command, in the Build family,
`general` and the builders. The helper now checks its location before it
takes the lock.

**Fourth review, no blocker.** Two wording points, both corrected. Three
`wt list` carriers of globally denied commands had become asks in the
Build agents because the `*wt *` ask stood after three unanchored denies;
the three denies now follow the `wt list` allow, so those carriers are
denied again and no plain form changes. The row about `wt list` through
`timeout` or by path names the four Build-family agents: `general`
refuses it.

Discovery import `001865b3` on `bbeb97cc`; two reconciliations with `main`,
at `60ea2ec4` after PR #497 and at `cc3afea4` after PR #498; Build Gate
Commits for the specification, the
rules, the legacy retirement, the command and helper, this entry, and the
first-review corrections, the second-review corrections, and the third-review
 correction. Validation on
the host on the merged tree: the seven affected modules pass; 7 cases are skipped (native V2 binary, host smoke,
helper resolution and stock core unselected) and three `bun`-dependent cases
are deselected. The
stock-engine cases run only where the pinned core is selected, and nothing
in required CI selects it: they are not qualification evidence there. All
99 cases in the file were checked against the installed 2.5.1 engine text
in review; the file pins 2.0.21. Opening a real home, and removing an
installed legacy copy, belong to the paired Linux rollout. No deployment.
Intended delivery: draft PR to `main`, complete at verified merge.

## WORKER-PERMISSION-001 — Launch decision, remembered allows and ordinary send

Set the three dispatch commands and `session-relay send` to `ask` in every
Build-family agent, allow the three read-only relay lookups in Plan, and
leave General denied. Add `dbsctrctl session-relay send`: one message from
standard input to one verified top-level session, one post, an exact
read-back and one receipt. A supervised launch refuses while a saved allow
covers a dispatch command, and the end of a grant, seen by a dispatch, resume
or status command, removes every matching one, reporting each outcome. The
skill and its command now say that Plan and General read and preview, and
that Build sends after the prompt.

Discovery import `2c719316` on `a56a437c`; Build Gate Commits for the
specification, for the rules, command, hooks and tests, and for this entry,
and one correction after independent review. The review of `49f19f03` found
that the runtime remembers an answer as a command prefix, `dbsctrctl *` for
any `dbsctrctl` command, which the matcher did not treat as covering the
dispatch commands, and that three Build-family agents had none of the asks.
The correction matches a saved pattern when it covers the command, adds the
asks to `build-rnd`, `build-gpt` and `build-claude`, lets the status command
forget a revoked or expired grant's allow, spells the four patterns without
inner spaces so that spacing cannot skip the ask, and pins each call site in
the helper's structure. The second round added three corrections: only a
shell permission counts as a launch decision, so a remembered permission of
another tool blocks nothing and is never removed; an allow remembered for a
wrapper is recognised behind it, for `env`, `sudo`, `timeout` and `command`
as verified against the installed runtime, for the further wrappers the
review named, and for any assignment prefix; and a revoked or expired grant
counts as ended even when a slice was delivered first. The corrections were
checked by 479 tests across the affected modules and the benchmark tests,
and by the relay and helper tests after each one.

The third round found no blocker. The fourth found none either. It named
the wrappers the list lacked and three entries that cannot start a
command. The list takes the six shells and the other wrappers named, and
`builtin`, `task --`, `go run` and `cargo run` leave it, the last after a
check on the host. One test checks each listed wrapper alone. Seventeen
installed wrappers were run on the host, and each started the command.
The fifth round found no blocker and left three corrections. `pipx run`
leaves the list: it runs an app from a package, as `go run` does, and the
runtime writes `pipx *` for every pipx command. `just --` stays, on its
documentation, which has `just --command` run a command. A second shape
check, added for an assignment word typed with quotes, is withdrawn; the
fourth round's statement behind it was wrong. A quoted assignment word is
a command name, which starts nothing, and the runtime remembers a real
assignment as the command's own name. The first check stays as a guard
for a runtime that remembers the prefix. The list is pinned by a literal
copy in its test, because a test that reads the list passes for any list:
twenty-one single removals had survived the suite, and each of the
forty-seven now fails.

The sixth round found no blocker. It confirmed the first check, which it
could not settle for the pinned stock-engine core either, and left two
sentences of the specification to make exact. A double-quoted assignment
word counts as the bare shape, because the normalisation turns its quotes
into spaces; the single-quoted and split-quoted forms do not. A Build
session is offered `always` for anything that asks, not only a Plan
session for an ordinary command. Each shape now has its row in the test.

The branch was reconciled with `main` three times: at `7a39c8d5` after
PR #492, at `16046854` after PR #493 and PR #494, and at `66a5619b` after
PR #495, which shares no path with this cycle and leaves the helper as it
was. The inherited paths are `main`'s own content. The lifecycle changelog
keeps both entries, and the benchmark fingerprint carries the digest of
the merged helper. Validation on the host, on the tree merged at
`16046854`: the suite in four shards, 9973 passed and 96 skipped, with the
two test modules `main` had just gained run separately in the gate
evidence. Eight failures were environmental. Six need `bun`, one expects
`uv` to be absent, and one compares a projected file's mode with a source
that this checkout wrote under a umask of `077`; this cycle does not touch
it. After the last correction the affected modules and the benchmark tests
passed again, 331 tests. On the tree merged at `66a5619b`, the tests of the
six inherited paths and of this cycle's modules pass, 443 tests. Nine benchmark
tests cannot pass in the evidence sandbox, whose user namespace leaves
`/tmp` with an owner the evidence module cannot vouch for, so the gate
evidence covers the other modules. Three `bun`-dependent tests were
deselected as on every run here. The twenty-seven stock-engine cases for
the new rules run only where the pinned core is selected, so required CI
is their first execution. The live prompt is left to the paired Linux
rollout. No exceptions or deployment. Intended delivery: draft PR to
`main`, complete at verified merge.

## HANDOFF-RELAY-001 — Read-only handoff relay skill and command

Add one managed skill and one thin command that find, compare and summarize
work across sessions through the existing relay lookups and stop at a scoped
preview. The Discovery contract stays canonical; `worker-permission` owns
sending, the ordinary launch decision and ordinary routing. No permission
changes, so Plan and General still deny the lookups and the skill reports the
denial.

Discovery import `506e2a18` on `aaa67ed5`; Build Gate Commits for the
specification, for the skill, command, route and tests, for this entry, and
for three corrections after independent review. The first review, of
`6c0d7692`, found no source blockers and four notes: the drift test caught
only 13 of 22 skill mutations, two sentences disagreed with the code or
contract, and the skill did not require quoting relayed strings on a command
line. The second, of `aa6b3c30`, found no source blockers and three notes on
test strength. The third, of `472a1bcb`, found no source blockers and three
notes and suggested ending the enumeration of drifts. The corrections pin
every backticked span, each route boundary, the trust sentences, both
descriptions, the whole command body and one digest of the whole skill body,
so any later edit updates the digest deliberately; they also forbid
`dbsctrctl` and other tool names outside an allowed span. Replays catch all
31 mutations of the first two reviews. Validation on the host: 128 passed
with one opt-in native test skipped and three `bun`-dependent tests
deselected because this host has no `bun`; required CI covers them. Gate
evidence ran in the evidence sandbox, where the two nested-sandbox tests of
the publication step cannot run; they passed on the host. The skill creator's
validator accepts the skill once its `trigger` line is removed, as for the
other command-backed skills. No exceptions or
deployment. Intended delivery: draft PR to `main`, complete at verified
merge. Installed catalog, selection and the second host's reader remain with
the paired Linux rollout.

## HELPER-BASE-INSPECTION-REFRESH-001 — Validate the helper on the updated base

Integrate the landed recipe and producer changes into the existing helper PR.
The permission change remains limited to the local comparison-commit lookup.

## HELPER-BASE-INSPECTION-001 — Allow General to identify the comparison commit

The exact `git rev-parse origin/main` lookup is allowed. Fetch, commit,
worktree creation and cycle registration remain denied. A disposable native
Build session delegates these commands to General against both rendered and
projected configurations. Draft delivery to `main`; no service restart required.

## MODEL-ROUTES-001 — Shared planning and worker defaults

Ship native Plan and Build model/variant defaults in the managed config and
document explicit provider-matched model selection for top-level workers.

## 2026-11-25 — HERDR-QUAD-OPENCODE-REFRESH-002

- Reconcile draft #378 with the base containing #374 and revalidate
  command routing and the incoming reconciliation-evidence tests. No
  runtime change or deployment is part of this refresh.

## 2026-11-25 — HERDR-QUAD-OPENCODE-REFRESH-001

- Reconcile draft #378 with the protected base containing #375–#377 and
  revalidate the command-routing and incoming worker regressions. No
  runtime change or deployment is part of this refresh.

## 2026-11-25 — HERDR-QUAD-OPENCODE-001

- Give each inherited slash command a named parameterized test case so route
  overrides identify the affected command. Preserve the inheritance assertion
  and separate provider-specific agent/model checks; no runtime changes.

## 2026-11-15 — Reconciliation and CI budget headroom

- Reconciled the completion-journey PR with #321's equivalent fixture-clock
  pinning (test-only, landed bytes adopted) and carried #322's shard timeout
  raise to 150 minutes with all three workflow contract pins updated; partition 2
  measured 85-87 minutes and crossed 90 with #320's added tests.
- Validation: 116 contract tests plus both edited files clean under selected
  typing environments; production helper, agents and providers unchanged. Fresh
  native CI at the new head gates the ordinary merge; managed installation of the
  two primary guides follows the verified merged commit under separate approval.

## 2026-11-14 — Truthful completion journey source

- Pin feedback-test wall clocks to their synthetic observations so the 30-day
  retention boundary cannot disable retry/consent/publication assertions as the
  calendar advances. Production retention and explicit expiry tests are unchanged.
- Add supported completion-capability/report guidance to both existing Build
  primaries without changing frontmatter, providers, models or permissions.
- Separate source delivery, deployment, acceptance, logical completion and cleanup;
  preserve original evidence identity, classified blockers and denied-operation
  boundaries. Preview success never substitutes for completed state.
- Add instruction contracts and synthetic public-CLI multi-PR/idempotent/historical
  journey coverage. Actual qualification, retained red evidence, Gate Commits
  and feature delivery remain in the Cycle Record; native CI is still required.
- Source-only: no paid model benchmark, new adapter/parser, managed installation,
  consumer recovery, automation activation or cleanup.

## 2026-11-04 — Shared global activation policy

- Global instructions now render from the shared distribution template. Explicit
  skill activation replaces automatic lifecycle/style routing; activated DBSCTR
  owns its canonical Caveman and Ponytail dependencies.
- Retired the managed Ponytail injector without removing unrelated plugins.
  Superseded the mandatory session-move handoff contract; native permissions,
  provider boundaries, review procedure and startup choices remain unchanged.
- Rendering, plugin migration/idempotency, distribution and instruction checks
  pass. Source delivery precedes the separately authorized local rollout; private
  evidence retains native qualification and rollback preimages.

## 2026-10-16 — WORKFLOW-COMPRESSION-EVALUATION source

- Added the embedded ten-case synthetic fixture, strict source/rubric/content
  identities, three-replay oracle and exact fact/outcome/leak quality checks.
  Protected authority/state cases bypass transforms and preserve raw recovery.
- Added omission, false-label, changed-outcome, secret, malformed/incomplete-record
  and stacking counterexamples. Baseline rubric labels are not independent model
  judgments; pure Python negative callbacks are not RTK/trim1 implementations.
- Candidate routes remain unqualified/unavailable in fixed denominators. No live
  filter comparison, installed-tool absence, runtime compatibility, token/billing,
  latency or savings claim. Usage/cache/cost remain unavailable.
- Existing private evidence owns Evaluation/QA records; the Cycle Record retains
  reds, final gates and review. No new CLI/store/dependency, Gate Exception, install,
  proxy, model call, live filtering, state transformation, activation or restart.
  Intended Final Push: feature branch and draft PR to `Saltiola7/dotfiles-ai:main`.

## 2026-10-16 — WORKFLOW-NATIVE-HANDOFF source

- Added ordered native current-conversation return guidance, safe unique-primary
  synchronization, unavailable/partial-success retention and outside-checkout
  preservation checks before separately authorized removal. Idle historical work
  gets no fabricated session; session movement grants no CLI actor authority.
- Documented eligible Discovery/Build checkout reuse and the existing one-code-only
  Build checkout bootstrap for unmerged authority, with complete import closure,
  fresh receipts and exact approval; no new allocator or duplicate environment.
- Added failing-then-passing guidance regressions with affected lifecycle, helper,
  permission, record-projection and publication checks. Critical read-only review
  and final evidence remain in the Cycle Record; no Gate Exceptions.
- Source-only delivery: live history/attachment/compaction preservation remains
  unqualified. No host apply, production handoff, cleanup, service restart, model
  call or dependency change. Intended Final Push: feature branch and draft PR to
  `Saltiola7/dotfiles-ai:main`; activation follows separately approved qualification.

## 2026-10-16 — WORKFLOW-PROMPT-AUTHORITY source

- Kept canonical guidance once in AGENTS, added explicit missing-skill disposition
  and provenance requirement, and prevented phase duplication or budget-based gate
  weakening. Provider references now carry verified minimal current guidance,
  with no model/effort/provider-route change or copied upstream autonomy prompt.
- Audits skip absent/denied DKS, preserve unavailable usage/cache/billing and raw
  recovery, and keep lossy filters away from gate authority and opaque native state.
- Validation uses failing-then-passing source instruction checks, affected rendered
  configuration/role/helper suites, publication checks and diff review; the Cycle
  Record owns final gate evidence. No runtime qualification or savings claim.
- No Gate Exceptions, skill/filter installation, paid model calls, host activation,
  service restart, dependency update or deletion. Intended Final Push is the feature
  branch and draft PR to `Saltiola7/dotfiles-ai:main`; compression remains off.

## Unreleased — workflow-convergence Discovery

- Specified native current-conversation handoff, canonical Caveman/Ponytail
  ownership, minimal current-provider guidance and default-off compression
  evaluation. No custom identity/continuation transport is reintroduced.
- Source and runtime acceptance remain pending; no model request, filter install,
  service restart or live session/history qualification is claimed here.

## 2026-10-15 — NATIVE-HELPER-ROUTE-FIXTURE

- Corrected the CI route fixture to exercise committed provider/model routes
  against V2 session/message tables. Retained separate V1 provider-alias coverage;
  both schemas reject foreign providers and mismatched Vertex namespaces.
- Production admission and installed configuration remain unchanged. The original
  Claude fixture failure is preserved in cycle evidence; focused activation,
  native authority and helper checks provide replacement evidence. No deployment
  or Gate Exceptions required. Intended delivery: existing feature PR into `main`.

## 2026-10-15 — NATIVE-HELPER-DELEGATION

- Restored role-bounded native helper allowlists. Build-Claude pins Vertex Opus
  5.5/Sonnet 5.5; Build-GPT defaults to Sol 6.1 Fast with OpenAI Sol 6.1/Terra
  helpers. Native Build/Plan helpers inherit the selected model; Plan defaults
  to Sol 6.1 Fast and cannot launch writing helpers. Reviewer profile retained.
- Added docs-only Discovery helpers and aligned global/Discovery/DBSCTR
  instructions. Primary retains lifecycle state, review, integration and delivery;
  independent slice orchestration remains deferred. Managed helper maps replace
  stale grants rather than merging extra machine-local helper permissions.
- Passed 80 affected checks, including host deployment verification and fresh
  synthetic native 2.0.30 parent/child sessions. Verified model inheritance,
  Plan and cross-provider helper denials, and docs-only child writes. Two older
  exact-candidate checks were not selected; no paid inference or real-provider
  child launch is claimed.
- Operator approved targeted host apply and configuration reload without shared
  service restart. Preserved Vertex options, repository references and unrelated
  settings; retained private rollback backup. Initial apply stopped safely on
  missing host rendering data; original failure and passing replacement evidence
  remain recorded. Provider overlays no longer suggest flagship child fallback.
- Implementation Gate Commits: `ac869d7`, `c52e7ea`. No Gate Exceptions approved.
- Intended delivery: feature branch and draft PR into `main`, after required
  gates pass. Final Gate Commit and actual Final Push remain in the Cycle Record.

## 2026-10-06 — SSD-OPENCODE-PREFERENCES-1

- Deployed native Tab/Shift+Tab agent cycling and disabled-by-default Chrome
  DevTools 1.10.1 / Playwright MCP 0.0.83 declarations. Operator confirmed agent
  cycling and slash-command autocomplete; live browser MCP status was disabled.
- Preserved unrelated local preferences, MCPs and the Herdr plugin; malformed
  CLI input fails without overwrite. Focused validation passed 28 tests, including
  isolated native V2 disabled-transport startup and idempotent rendering.
- Retained pre-apply configuration for rollback. Maintenance requalification and
  ownership are recorded in README; no histories, credentials or archives retired.
- Implementation Gate Commit: `2481320`; Discovery import: `d614ada`. Gate Exceptions:
  none. Intended Final Push: recorded feature branch and draft PR into `main`;
  actual push and final completion commit belong to the Cycle Record.

## 2026-10-03 — OPENCODE-V2-CONTROL-PLANE

- Fixed a permission regression: the old JSON projection sorted last-match-wins
  maps, changing a force-removal denial into ask. The ordered stdlib modifier
  preserves managed rule order and unrelated local values, rejects malformed
  input without replacement, and keeps the existing private file mode.
- Added native cli.json theme projection, pinned V2-capable Ponytail 4.10.3,
  and retired the unsupported Initiative hook in favor of native instructions
  plus independently enforced CLI receipt/interactive-confirmation checks.
- Passed 121 affected control-plane, native policy, CLI registration, distribution
  and portable-rendering tests. Focused checks were refreshed after tightening
  the native role-readiness deadline. Exact 2.0.22 qualification covers 14 managed
  roles, declared provider routes, plugin prompt/skill/command loading, Plan/Build
  mutation boundaries, compound shell denial and synthetic MCP allow/deny/ask
  cancellation through native Code Mode. Services stopped after each attempt.
- Ponytail archive SHA-512 SRI verified before isolated extraction; no install
  hooks executed. Native tests used its verified package entrypoint through a
  local fixture, not a production npm install. Dependabot input is unavailable
  because repository alerts are disabled (403); no scanner-clean claim is made.
- Implementation Gate Commit: `64cc0cc`. No Gate Exceptions. Intended Final Push:
  cycle feature branch and draft PR into main; exact final delivery is recorded in
  the Cycle Record. No production apply, restart, history conversion or activation.
  Live provider/MCP connectivity, UI appearance/approval, enabled DKS transport,
  Desktop/guest qualification and coherent recovery remain downstream obligations.
  Requalify changed candidate/dependency bytes and actual machine-local overrides.

## 2026-10-03 — Native workspace source transition

- Retired the custom DBSCTR catalog and continuation modules. Native shell roles
  invoke the shared CLI; Plan/builders retain mutation restrictions and Worktrunk
  overrides cannot bypass removal rules through global-option ordering.
- Retained Initiative context injection and citation-only retrieval. The chezmoi merge
  removes known obsolete managed permission keys while preserving unfamiliar local
  rules for operator review. Deployed stale adapters remain explicit retirement targets.
- Passing evidence includes rendering/role regressions, stock 2.0.21 migration,
  shell scanning and 24 native permission cases. Gate Commit `b14db1e`; shared
  lifecycle Cycle Record holds gates and draft-delivery evidence. No Gate Exceptions.
- Source delivery does not qualify V2 config loading, approval UI, history migration,
  cached running plugins or fleet rollout. Restart follows separately approved apply.

## 2026-10-01 — OPENCODE-V2-QUALIFICATION

- Added a tests-only V2 CLI surface probe with checksum/identity binding,
  isolated environment and working roots, bounded subprocesses, anchored cleanup
  and sanitized partial-capability evidence. No new dependency or managed apply.
- Red evidence: missing probe module; a later FIFO regression reproduced blocking
  input validation and passed after nonblocking candidate opening.
- Passed 17 scoped tests on Python 3.12.14 and 3.14.7. The checksum-verified macOS
  OpenCode 2.0.21 candidate passed all seven identity/CLI/path checks. Other native
  platforms, continuation, history migration and deployment remain unqualified.
- The probe is not an activation validator. Requalify changed candidate bytes or
  CLI contracts; later slices own complete native compatibility and migration.
- Dependabot input unavailable because repository alerts are disabled; dependency
  metadata is unchanged. Gate Exceptions: none. Intended Final Push: feature
  branch and draft PR into main; exact Gate Commit and push evidence belong to
  the Cycle Record. No installation, conversation restart or live data migration.

## 2026-09-26 — GPT6-MODEL-ROUTING

- Replaced active GPT-5.6 routes with Astra for default/Plan/Build/reviewer and
  Hermes profiles, Sol for Builder/Scout, and Luna for Explore/small-model work.
  Claude Build and its command select Vertex Opus 5.5. Provider affinity,
  reasoning levels, permissions and historical accounting identities remain intact.
- Red regression: six route/default assertions failed against old source.
  Green validation: 130 affected control-plane, portable-distribution and Hermes
  tests passed. Installed OpenCode and managed Codex catalogs list the selected
  models; catalog presence does not prove provider entitlement or inference quality.
- Source-only delivery; no apply, process restart, or recovery-state mutation.
  Later targeted rollout must verify local overrides and loaded configuration.
  Dependabot input unavailable because alerts are disabled; dependencies unchanged.
  Gate Exceptions: none. Intended Final Push: feature branch and draft PR to main;
  actual commit/push/merge evidence belongs to the Cycle Record.

## 2026-09-25 - Checkout-Safe Continuation Adapter

- Added explicit v2 bind/recovery/release, paired-helper capability reporting,
  versioned selection caching and target-independent inspect/audit/status.
  Plan retains read/status access without writer authority or consent prompts.
- Kernel adapter commit: `80b4e5d`. Qualified 181 initial scoped checks, then 331
  combined adapter/core/deployment checks after approved compatibility completion.
  The real OpenCode 1.18.31 loopback probe passed twelve phases, including legacy
  and bound file-error completion, invalid-target recovery, explicit release to
  Discovery, same-conversation restart/reattachment, Plan denial and branch drift.
  These are isolated fixtures, not proof of recovery of a production conversation.
- Restored the installed `native_error` interface using inspected `70831d0`
  behavior and shared persisted file-terminal proof for v1/v2. Kept explicit finish
  permission at ask. Native testing reproduced a short-reader/commit race;
  admission and commit now share the existing deadline without transaction replay.
- The operator explicitly authorized bounded lighter completion, tested merge and
  targeted backed-up host deployment. Independent review is an accepted risk for
  this rollout only, owned by the operator and due before the next continuation
  upgrade. CI, identity, fencing, preservation and rollback checks are not waived.
- Deployment accepts only exact known committed target blobs, optionally including
  the explicitly named reviewed compatibility baseline. Configuration projection
  remains limited to continuation-owned fields. Active processes are not restarted
  automatically; the operator must reload the original conversation in Build.
- Intended publication is a feature-branch PR followed by the explicitly requested
  checked merge. Actual merge, installed-byte verification and private backup
  receipt are reported separately; FNBH movement and feature-ledger credit are not
  authorized by this recovery work.

## 2026-09-23 - Explicit launcher worktree root

- The centralized OpenCode wrapper honors a non-empty incoming
  `DBSCTR_WORKTREE_ROOT`, falling back to the machine-configured root only when
  absent or empty. Native routing, data/state roots, startup guards, managed
  dispatch and arguments remain unchanged.
- Executable chezmoi-rendered capture regression failed before the fix and passed
  afterward; scoped launcher, remote-user, control-plane and portability tests,
  rendered Bash syntax and targeted deployment diff were reviewed. One unrelated
  Herdr owner timing assertion failed in the full suite; the remaining launcher
  suite passed. Deployment uses only a reviewed targeted wrapper apply after merge.
- Risk: elevated; Release not applicable. Intended Final Push: feature branch
  and draft PR into protected main. Cycle Record retains gate, merge, deployment
  and operation evidence; no FNBH item credit is claimed.

## 2026-09-15 - Canonical Continuation Adapter

- Added role-aware preflight, explicit enrollment/provider/recovery/handover
  approval, native-tool mediation and restored per-session execution routing.
  Structured edits/patches and shell cwd target the cycle, not canonical main;
  helper admission tokens remain per-call rather than process-global.
- Preserved native conversation identity, primary Plan reads, child restrictions,
  existing permission rules and operator provider choices. Registry references
  derive from the configured state root. Unqualified mutation paths fail closed.
- Native OpenCode 1.18.29 qualification used isolated homes/repositories and a
  scripted loopback provider. Real attach/write/bash/preflight passed; a new
  process resumed the exact same session with a different same-provider model.
  Canonical files remained untouched, and a separate reader's write was denied.
- Fault injection killed a cache-spilling SQLite writer. Read-only preflight
  correctly refused the hot journal; exact file-bound storage consent restored
  readability without changing ownership, followed by separate generation-bound
  writer recovery. The initial failed adapter worktree remains preserved.
- Added bounded storage recovery, lost-idle-owner recovery, explicit terminal
  route release and refusal to treat a missing enrolled database as empty state.
  No migration, history deletion, ownership timeout or OS-sandbox claim.
- Affected pytest scope: 453 passed, one skipped, 42 subtests passed. Compilation,
  configuration/reference rendering and native qualification passed. No dependency
  added. Dependabot advisory inputs remain unavailable because repository alerts
  are disabled; no vulnerability clearance is inferred. No Gate Exception.
- Implementation Gate Commit: `4ceb72d`. This slice changes source only; Release,
  Deploy and Operate are not applicable here. Managed host-then-guest installation,
  runtime loading and real-cycle enrollment remain the rollout slice's obligations.
  Intended Final Push: recorded feature branch and draft PR into protected main;
  actual final-push outcome is retained in the Cycle Record.

## 2026-09-06 - Ordinary Session Successor Integration

- Reapplied PR 160's reviewed `8c94efa` and `49f2f4c` patch on protected-base
  `fe15a09`, preserving the newer DKS lifecycle expectation and Vertex identity
  repair. No framework behavior beyond the original 14-path scope was added.
- Replayed the original command-routing regression against the new base: it
  failed before integration. Fresh affected validation passes all 86 tests.
  The imported patch matches its pinned source except for the preserved upstream
  lifecycle test expectation and this successor evidence entry.
- Installed-target verification, real minimal-PATH helper execution and fresh
  ordinary/coordinator role checks passed. Installed bytes already matched, so
  no target rewrite, service restart or history/worktree migration was needed.
- Original Cycle Record, commits, branch and PR 160 remain unchanged. The
  successor creates its own Gate Commits and evidence; original commits are not
  falsely claimed as ancestors. No gate exception. Release is not applicable.
  Intended delivery: replacement feature PR and normal merge only after required
  CI passes and the expected head remains current with main. Post-push base races
  are not repaired by this slice and never authorize forced merge or stale gates.

## 2026-09-06 - Ordinary Session Foundation

- Added one shared managed-helper fallback for all three runtime runners and the
  Initiative plugin. Existing PATH wrappers remain preferred; fallback changes
  only the child's dependency PATH and never retries a failed execution.
- Ordinary Discovery retains the selected primary. Ordinary primaries deny Task,
  typed Begin rejects child launch before side effects, and the explicitly
  selected coordinator retains its scoped orchestration. Updated skills, routing
  and the control-plane view without deleting coordinator or subagent definitions.
- Red-first evidence: seven targeted failures and one compatibility pass. All 86
  affected control-plane/lifecycle tests pass, including modifier replacement,
  minimal PATH, plugin unavailability and current-primary checks. Dependabot
  alerts are disabled; no dependency changed and no vulnerability clearance is
  claimed from that unavailable advisory source.
- Targeted deployment used the explicit AI machine config with scripts excluded.
  Installed-target verification, real minimal-PATH helper smoke and fresh native
  role/config resolution passed. Existing processes retain old loaded config
  until an operator restart; no session history, database or worktree was moved.
  Rollback reapplies only this cycle's prior managed targets with the same machine
  config after drift review; unrelated configuration remains preserved.
- Implementation Gate Commit: `8c94efa`. Gate Exceptions: none. Release is not
  applicable. Intended Final Push: feature-branch PR into protected main, with
  merge only after required CI passes. Cross-repository attachment, worktree
  migration, automatic merge policy and all-target rollout remain later slices.

## 2026-09-06 - DKS Routing Disable

- Bound `dks_context` permission to the master knowledge-store flag and directed
  disabled codebase, architecture, and R&D work straight to Graphify or
  authoritative source inspection without a DKS attempt.
- Kept disabled evidence unavailable rather than zero and preserved enabled
  source compatibility for the dependent host-retirement cycle. No DKS data,
  service, credential, or source artifact changed in this slice.
- Red-first permission coverage and affected control-plane/lifecycle tests passed:
  82 tests. Deployment changes only managed OpenCode configuration after the
  machine-local master flag becomes false; a fresh process verifies denial.
  Gate Exceptions: none. Release: not applicable. Intended Final Push: feature
  branch draft PR into protected main.

## 2026-09-06 - Restore Host Database Routing

- Reapplied only the OpenCode launcher with the existing machine config and
  reviewed rolling-stable source, restoring external-volume XDG routing and
  guards without reverting managed-binary dispatch or running update scripts.
- Clean-environment `opencode db path` changed from the home-directory database
  to `/Volumes/ext/state/xdg/data/opencode/opencode.db`; Chezmoi verification and
  shell syntax validation passed. Existing processes and both databases were
  retained; accidental-database session reconciliation remains separate.
- [ADR 0001](adr/0001-preserve-machine-state-routing.md) records the RCA,
  deployment evidence, explicit-config recovery, and rollback boundaries.

## 2026-09-05 - Primary External Directory Access

- Replaced the managed global external-directory deny with `allow` and removed
  redundant Build/Build-RND path exceptions. Repository references remain
  advertised. Plan edit denial, explicit Builder restrictions, secret-tool
  approvals, and Git/lifecycle controls remain unchanged.
- Three red-first regression checks reproduced the old deny; all 47 affected
  control-plane tests passed after repair. Modifier coverage verifies replacement
  of an existing global deny while preserving unrelated machine-local settings.
- The operator authorized bounded preparation while a required skill reference
  was inaccessible, then requested bootstrap deployment to break that dependency.
  Targeted managed-config apply and verify passed before normal gate closure.
  After the operator restarted OpenCode, the previously denied reference read
  succeeded. This chronology is not a claim that deployment followed prior gates.
- Residual risk: primary filesystem location is no longer an OpenCode access
  boundary; OS permissions, isolation, privacy policy, and tool-specific controls
  still apply. Rollback reapplies the prior template and requires a restart.
  Intended delivery: feature-branch draft PR into protected `main`; final commit,
  gate evidence, and push outcome remain in the Cycle Record.

## 2026-09-01 - Exact Linked-Source Initiative Begin

- Exposed optional Initiative source and target checkout fields inside
  `dbsctr_begin`'s nested Initiative schema while retaining the shared receipt,
  origin, approval, occupancy, plan, default-branch, and race checks. Schema-5
  Begin now binds runtime validation to the exact recorded source checkout;
  unrelated linked worktrees still fail closed and Initiative Begin creates no
  Herdr call.
- Red-first regressions covered linked-source Begin and attach, unrelated
  worktrees, real nested-schema parsing, separate Initiative source/target
  checkouts, and zero Herdr calls. Affected tests passed, the configured full
  suite passed with 669 tests, one expected skip, and 21 subtests, and independent
  review found no in-scope issue.
- The already-identical managed tool stayed at SHA-256
  `75c510d2dfadd6fd3b110321688f3e96221ebee05d532634db6a8efc69dcbd10`.
  The helper delta `c327a899fb0dd3011984ed2f31c2df8aafc5b442bc812c9e866e7a808feac2a6`
  was applied without overwriting concurrent helper changes; the deployed helper
  is `c3232a93e270803212a984ad2e2ca8b4e3e991ee51d672370c6d362d94c45bd2`.
  A fresh process loaded both fields and the live helper passed linked-source
  Begin/attach smoke. No Herdr process or tab was used. Gate Commit: `cd69c8c`.
  Gate Exceptions: none. Intended Final Push: replacement draft pull request into
  protected `main`, superseding but not closing draft PR #121.

## 2026-09-01 - History Snapshot Availability Alignment

- Aligned later typed History/Incident availability with the lifecycle-owned
  schema-version-3 immutable snapshot and separate freshness status.
- Model-visible requests still never build, refresh, or scan source payloads;
  adapter implementation remains in the dependent runtime-recovery slice.

## 2026-09-01 - Remote User Authentication

- Forced remote OpenCode config, data, state, and cache into the invoking Unix
  user's home and kept Vertex credential paths out of rendered configuration.
- Added one content-free readiness command for independently initiated OpenAI,
  Vertex, Codex, and 1Password authentication. Provider output is discarded.
- Red-first focused tests and affected OpenCode, Codex, distribution, and remote
  environment tests passed. Disposable CentOS proof and Gate Commit identities
  are recorded by the completing cycle; no shared VM or live credential was used.

## 2026-08-31 - Cross-Repository Same-Session Begin Readiness

- Required explicit Initiative Begin to accept separate coordinator and
  context-home checkouts while reusing the existing receipt, origin, plan,
  branch, occupancy, approval, and post-approval race checks.
- Kept the current Build primary attached without Herdr or child-session creation;
  same-repository defaults and the Discovery-only child launcher remain unchanged.
  This Discovery update changes no managed adapter or runtime.

## 2026-08-31 - History Projection Adapters

- Exposed aggregate History and Incident summary modes through closed, bounded
  OpenCode adapters while keeping detailed mode compatibility and private
  identities outside returned summaries.
- Deployed the managed runtime and tool adapters with the lifecycle projection-v2
  helper. Focused control-plane tests and live aggregate/summary operations passed.

## 2026-08-31 - Same-Session Initiative Build

- Restricted `dbsctr_initiative_launch` and its Herdr child creation to Discovery
  Coordinator. Primary Build modes now use exact approval-bound Initiative Begin
  and remain in their current same-repository session; Plan and subagents deny
  both Initiative paths. All 80 affected tests pass and independent review found
  no remaining issue. Targeted overlay deployment preserved concurrent unmerged
  managed changes and resolved idempotently. Gate Commit: `96a7bbd`.

## 2026-08-31 - History Projection Availability Readiness

- Bound ready aggregate History and Incident summary subprocesses to the
  lifecycle-owned body-free schema-version-2 projection after ordering-only live
  operations exceeded 180 seconds on the representative source.
- Kept projection build, extension, verification, compaction, and source payload
  access outside model-visible requests. This Discovery-only contract changes no
  deployed adapter. Gate Exceptions: none.

## 2026-08-31 - Remote User Authentication Discovery

- Defined isolated CentOS x86_64 OpenCode configuration and independent per-user
  OpenAI and Vertex authentication without credential-dependent render or shell
  startup.
- Restricted readiness probes to content-free provider outcomes and prohibited
  host or peer credential copying. No managed configuration or runtime changed.

## 2026-08-31 - History Source-Index Availability Contract

- Reserved exact `source_index_unavailable` lifecycle classification for missing,
  preparing, stale, incompatible, corrupt, or insufficiently covered private
  History boundary-index generations.
- Kept generation, source, privacy, path, and row identities outside the later
  model-visible availability envelope. This Discovery-only contract changes no
  deployed adapter. Gate Exceptions: none.

## 2026-08-31 - Optional DKS Routing Discovery

- Replaced mandatory DKS-first routing with one optional project- and revision-
  compatible attempt under a shared five-second deadline and immediate typed
  fallback to authoritative source inspection.
- Required a paired value gate covering correctness, errors, p95, median completion
  time, tool calls, and token cost; failed or stale evidence disables automatic
  routing without retiring the projection or manual CLI.
- This change establishes durable authority only; implementation, benchmark,
  deployment, and activation remain separately gated.

## 2026-08-30 - Cross-Checkout Initiative Source Repair

- Restored explicit Initiative-source launch by resolving the selected checkout
  to its Git root and rejecting missing or non-repository sources without path
  disclosure.
- Scrubbed inherited Git repository and configuration overrides from local
  repository validation so source identity cannot be redirected by process state.
- All 229 affected tests, one expected skip, 21 subtests, Python compilation,
  and independent security review pass. Gate Commit: `48a604a`. Gate Exceptions:
  none. Intended Final Push: feature branch and draft pull request into protected
  `main`.

## 2026-08-30 - Coordinator Workspace Affinity

- Bound ordinary and Initiative DBSCTR Build tabs to the invoking Herdr pane's
  live workspace instead of UI focus, including fresh fallback, and failed closed
  before retaining malformed or mismatched caller, tab, pane, or agent identity.
- Preserved previously confirmed agents when a later prompt re-probe fails and
  retained the existing rule that no pre-existing session is moved or closed.
- All 47 affected control-plane tests and Bun bundling pass, and independent
  review found no remaining issue. Deployment applied only the launcher delta on
  top of a concurrent managed query-summary runtime and preserved that unrelated
  work. A live cross-focus smoke created the disposable tab in the coordinator
  workspace while another workspace remained focused, then closed it. Gate
  Commit: `b623430`. Gate Exceptions: none. Intended Final Push: feature branch
  and draft pull request into protected `main`.

## 2026-08-30 - History Aggregate Read-Side Cache Contract

- Clarified that bounded aggregate telemetry may create an owner-private,
  atomic, 24-hour transient capture without gaining permission to mutate review,
  Incident, cycle, gate, claim, or canonical source state.
- Implementation and typed availability remain owned by their dependent Build
  slices; this Discovery update changes normative authority only.

## 2026-08-30 - Atomic Cross-Checkout Initiative Launch

- Kept Initiative manifests repository-relative while adding an explicitly
  validated coordinator checkout for cross-worktree launch.
- Replaced receipt-bearing shell launch input with confirmed-agent prompting,
  required strict Herdr launch identity, and made failed pre-agent tab creation
  transactional.
- Added regressions for source/target separation, terminal-input bounds, malformed
  launch output, pending-agent proof, cleanup, and fork fallback. All 47 focused
  control-plane tests and Bun bundling pass. The two-file managed apply is
  source-identical; fresh Bun schema loading exposes both source arguments, and a
  disposable Herdr 0.8.2 session detected the bounded Build command before being
  stopped and deleted. Gate Commit: `ee7f8ae`. Gate Exceptions: none. Intended
  Final Push: feature branch and draft pull request into protected `main`.

## 2026-08-30 - Query-Recovery Contract Reconciliation

- Bound DKS contention classification to exit `75`, empty stdout, and exact
  `projection_busy` stderr while retaining OpenCode ownership of typed model
  availability.
- Captured mode-specific History/Incident subprocess cleanup, schema validation,
  typed unavailability, and hosted-private evidence prohibitions.
- This reconciliation changes durable authority only; implementation and managed
  deployment remain in separately approved dependent slices.

## 2026-08-29 - Initiative Launch Registry Fallback

- Added explicit Initiative mode to the always-present `dbsctr_begin` adapter so
  primary Build can launch a ready slice when the host omits only the standalone
  launcher export. Both entry points share receipt, exact approval,
  cycle-occupancy, repository, plan-digest, ownership, mutation, and fork checks;
  ordinary begin remains prompt-free and Plan/subagents remain denied.
- The regression failed when `dbsctr_begin` ignored Initiative input. The final
  union preserves protected-main performance-audit, cycle-occupancy, and VM
  handoff safeguards; affected tests, Bun bundling, Git whitespace, targeted
  deployment identity, and fresh schema loading pass. Fresh OpenCode processes
  are required to load the expanded tool schema. Gate Exceptions: none. Intended
  Final Push: feature branch and draft pull request into protected `main`.

## 2026-08-29 - Purposeful VM Handoff Authority

- Restricted VM handoff to the dedicated `build-rnd` primary and made the adapter
  validate the invoking worker environment, session, Discovery state and report,
  exact owned paths, authorization, and autonomous risk before permission or VM
  access. Ordinary Build and every other agent deny the tool.
- The managed config, scheduler routing, and guarded adapter were deployed. The
  adapter deployment preserved unrelated Initiative checks already active on the
  host rather than applying their source-side removal; fresh OpenCode processes
  are required to load the new agent and tool bundle. All 147 affected tests,
  rendered JSON, permission assertions, and Git whitespace validation pass.
- Rollback reapplies the prior managed adapter and config together; keeping the
  handoff denied is the safe intermediate state if those targets cannot move
  atomically.
- Independent review found approval-window worker and instance races. The adapter
  now binds approval and parity to the resolved instance, rereads worker authority
  after approval and parity, and rejects remapping before VM access.
- The remediated live adapter preserves the host's existing Initiative checks;
  fresh Bun imports, the deny/deny/ask permission matrix, scheduler health, and
  explicit instance-bound parity for both managed workspaces pass.
- Maintenance keeps launch backoff intact after failures and requires an explicit
  operator reset; rollback denies the handoff before replacing the adapter or
  agent configuration. No handoff contract is retired by this change.

## 2026-08-29 - DKS Query Recovery Discovery

- Defined available and unavailable DKS tool envelopes, retained the 35-second
  deadline and citation validation, and prohibited raw-error disclosure or
  unavailable-to-citation conversion.
- Kept upstream parallel-batch finalization and system-message rendering outside
  the repository-owned recovery contract.

## 2026-08-29 - Initiative Launch Authority Alignment

- Aligned digest-bound Initiative launch with its coordinator-plus-primary-Build
  contract while keeping Plan and every subagent denied, and prohibited denied
  launcher probes or VM-handoff substitution.
- The focused regression failed against the prior Build denies. All 45 control-plane
  tests and Git whitespace validation pass. A targeted managed apply is source-identical;
  fresh OpenCode 1.18.25 resolution confirms Plan denies the launcher while native
  Build, `build-gpt`, `build-claude`, and Discovery Coordinator expose it under
  `ask`. Existing processes require restart. Implementation Gate Commit: `cc16835`.
  Gate Exceptions: none. Intended Final Push: feature branch and draft pull request
  into protected `main`.

## 2026-08-29 - Corrected Sol Context Metadata

- Corrected managed base and Fast GPT-5.6 Sol limits to 1,050,000 context,
  922,000 input, and 128,000 output tokens while preserving the exact
  65,536-token recent compaction tail and inherited trigger defaults.
- The focused regression first failed with missing managed `limit` metadata.
  All 46 control-plane tests, rendered JSON, isolated and live OpenCode 1.18.25
  parsing, both resolved model records, canonical tickets, and Git whitespace
  validation pass. The target-only deploy preview contained only the two limit
  objects; apply succeeded with mode `0600`, and fresh OpenCode processes resolve
  the corrected limits. Source Gate Commit: `2444897`. Gate Exceptions: none.
  Intended Final Push: feature branch and draft pull request into protected
  `main`.
## 2026-08-29 - Managed Compaction Retention

- Configured managed OpenCode sessions to preserve 65,536 recent tokens
  verbatim after automatic compaction while inheriting OpenCode's trigger,
  pruning, turn-count, and safety-reserve defaults.
- The focused regression failed with missing `compaction` before implementation.
  All 44 control-plane tests, rendered JSON, OpenCode 1.18.25 resolution, 178
  canonical tickets, and Git whitespace validation pass. No managed config was
  applied; a future apply requires an OpenCode restart. Gate Commit: `4bb382b`.
  Gate Exceptions: none. Intended Final Push: feature branch and draft pull
  request into protected `main`.

## 2026-08-29 - Fork-Defined Operational Incidents

- Added `/incident` and provider-neutral typed scan, register, update, and forget
  adapters while denying mutation tools and direct command forms to Plan and
  subagents.
- Targeted deployment is source-identical and idempotent. The live config parses,
  the incident helper command is available, and the deployed TypeScript tool
  bundle passes. Same-user unrestricted shell remains a documented trust boundary,
  not OS privilege separation.

## 2026-08-28 - Interactive Discovery Shell

- Granted only Discovery Coordinator unrestricted Bash for native CLI, API,
  notebook-kernel, and private-system investigation while retaining docs-scoped
  structured edits, shell-denied Explore/Scout, and ask-gated Initiative launch.
- Added native-interface preference, no browser-as-shell-proxy behavior, local
  governed-result filtering, and explicit confirmation boundaries for consequential
  effects. Focused lifecycle/control-plane validation passed 72 tests; independent
  elevated-risk review found no remaining issue.
- Targeted deployment changed only the coordinator and is source-identical and
  idempotent. A fresh OpenCode process resolved `bash: allow` and passed a shell
  smoke; existing processes require restart. Gate Commit: `71ae564`. Gate
  Exceptions: none. Intended Final Push: feature branch and draft pull request into
  protected `main`.

## 2026-08-28 - Initiative Discovery Orchestration

- Added a docs-only Discovery coordinator, normal/compaction durable context,
  exact digest/plan/repository-bound launch approval, cross-repository targets,
  current Herdr tab/agent syntax, and fork-specific fresh fallback.
- Targeted deployment is source-identical and idempotent; the deployed plugin
  smoke passed. Initiative launch is denied outside the coordinator.

## 2026-08-25 - Managed VM Handoff Runtime Parity

- Required exact managed host/guest OpenCode parity before VM handoff creates a
  Herdr workspace and replaced the invalid uppercase handoff identity with
  `dbsctr-handoff`; callers still cannot select a different agent or authority.
- Both managed guests accept `run --agent build --interactive` on OpenCode
  1.18.23. The parser smoke used no model inference; regression and affected
  control-plane tests passed.

## 2026-08-25 - Canonical Completion Reconciliation

- Closed OCP-31, OCP-36, OCP-37, and OCP-39 against their retained implementation,
  deployment, operation, and validation evidence. No control-plane behavior or
  managed configuration changed.

## 2026-08-24 - OCP-39 Scoped Herdr XDG State

- Removed generic XDG data/state homes from the Herdr LaunchAgent while
  preserving explicit external state, DBSCTR, Hermes, worktree, OpenCode wrapper,
  and lifecycle-worker routing.
- Regression evidence failed on the leaked Herdr variable before implementation;
  79 affected tests, centralized/native plist lint, and Git whitespace validation
  passed afterward.
- Targeted deployment changed only the managed plist and left no diff. The guarded
  loader preserved the healthy active server on PID `2974`; launchd adopts the
  corrected environment at the next natural login or reboot. Gate Commit:
  `39e12a1`. Gate Exceptions: none. Intended Final Push: feature branch and draft
  pull request into protected `main`.

## 2026-08-24 - OCP-38 Client History Migration

- Added a fail-closed SQLite migration command that retains exactly declared
  projects and related OpenCode history, rebases approved paths, removes global
  identity and credential state, validates relationships, and leaves its source
  unchanged.
- Migrated three projects and 3,054 sessions into the isolated client guest.
  SQLite integrity, foreign keys, child-session relationships, todo retention,
  backup and rollback readiness, database permissions, and direct MacBook Herdr
  attachment through Tailscale SSH passed. All 56 affected tests, Python
  compilation, and Git whitespace validation passed. Gate Exceptions: none.
  Implementation Gate Commit: `e60253a`. Intended Final Push: feature branch and
  draft pull request into protected `main`.

## 2026-08-23 - Federated Lens Summary

- Added read-only `dbsctr_lens_summary`, which validates complete source-local
  capture distributions, bounded evidence, source order, terminal manifest and
  telemetry before writing a lens-bound private receipt. Partial, stale-capture,
  cross-lens, malformed, and unsafe evidence fails closed.

## 2026-08-22 - OCP-37 GPT-5.6 Fast Routing

- Routed native Plan and Build, `build-gpt`, Reviewer, and `/dbsctr-gpt` to Sol
  Fast; Explore and disposable small-model work to Luna Fast; and Scout and
  Builder to Terra Fast. Existing reasoning efforts and provider affinity remain
  unchanged.
- Red/green routing checks and 53 affected tests passed with Git whitespace
  validation. A targeted managed deployment preserved unrelated host state, and
  a fresh OpenCode process resolved every exact Fast identity and effort. Current
  OpenCode processes require one normal restart. Fast priority processing uses
  twice the published standard token rates; fallback cost-card estimates do not
  yet cover Fast IDs. Gate Commit: `d49c9b4`. Gate Exceptions: none. Intended
  Final Push: feature branch and draft pull request into protected `main`.

## 2026-08-18 - PM Kernel Commands

- Migrated control-plane work records to canonical tickets and deployed
  provider-neutral `/pm-kernel`, `/backlog-migration`, and `/sprint-review`
  commands without granting live Jira mutation.

Historical `Intended Final Push` values record the policy at the time. Current
delivery requires a feature branch and verified draft pull request into protected
`main`.

## 2026-08-15 - OCP-36 Official 1Password MCP

- Added the desktop-bundled 1Password MCP to managed macOS OpenCode config using
  the pinned absolute command `/usr/local/bin/1password-mcp`; Fedora guests remain
  excluded because they lack the desktop approval boundary.
- Documented the Environment-only capability and security boundary: desktop
  approval remains authoritative, secret values are not returned, and Password
  Manager vault/item or service-account administration remains outside this MCP.
- Independent review restricted all `1password_*` tools globally and added the
  sole primary Build override as `ask`; guest-branch exclusion is covered by a
  focused template test. The command claim is limited to absolute launcher-path
  pinning because macOS denied direct provenance inspection of the root-owned
  link.
- Deployed only the MCP object to the live config, preserving unmerged OCP-35
  permissions. A fresh OpenCode process resolved the exact command and reported
  both `context7` and `1password` connected; 47 affected tests passed. A fresh
  read-only Environment probe discovered the official documentation, completed
  desktop authentication, and listed Environments successfully; none currently
  exist. No secret values were requested and no mutation occurred. The current
  interactive process requires one normal restart to load the added tool schema.
  Implementation Gate Commits: `ca24f64`, `e24d12d`, `9e7178a`, `5aeebf4`.

## 2026-08-13 - OCP-35 Exact Session Recovery

- Restored 39 pre-failure OpenCode sessions into their persisted Herdr panes
  without interrupting three emergency sessions, then captured all 42 exact
  active session identities for restart recovery.
- Added atomic minute-level active-session capture, fail-closed SQLite and pane
  validation, exact managed-wrapper resume, duplicate prevention, bounded Herdr
  calls, and launchd owner shutdown forwarding.
- Affected validation passed 44 tests, Python and Bash syntax checks, plist lint,
  Git whitespace checks, exact 42-entry live preflight, and idempotent no-op
  recovery. Gate Exceptions: none. A deliberate second Herdr restart was not run
  because it would terminate the active delivery session. Intended Final Push:
  feature branch and draft pull request into protected `main`.

## 2026-08-10 - OCP-34 Cross-Checkout Cycle Routing

- Added registry-bounded `dbsctr_attach` targeting and session-scoped routing for
  subsequent cycle tools, removing the requirement to relaunch OpenCode in an
  active cycle worktree.
- Provider Build agents inherit centralized-state paths from generated global
  permissions. Targeted deployment passed with an empty managed diff; fresh
  OpenCode resolution includes centralized worktree access. Current processes
  require one normal restart to load the new tool schema. Implementation Gate
  Commits: `fae3b76`, `22d548b`. Intended Final Push: feature branch and draft
  pull request into protected `main`.

## 2026-08-09 - OCP-33 Luna Routing

- Routed the managed `small_model` default and read-only `explore-openai` agent
  to GPT-5.6 Luna. Scout and Builder remain on Terra, Reviewer remains on Sol,
  and compaction routing is unchanged.
- Red/green routing checks and 43 affected control-plane and portability tests
  passed with Git whitespace validation. Gate Exceptions: none. Implementation
  Gate Commits: `b7339ea`, `1c8353a`. No managed configuration was applied.
  Intended Final Push: feature branch and draft pull request into protected
  `main`.

## 2026-08-08 - OCP-32 Centralized Durable State

- Added optional centralized OpenCode, DBSCTR, Hermes, and Herdr durable state,
  fail-closed drive guards, exact Build permissions, and native defaults when no
  root is configured. Existing SQLite formats and local credentials remain
  unchanged.
- Portabilized five active cycle records to schema 4, copied state with online
  SQLite backups, repaired 15 linked worktrees, and restored 39 exact sessions
  plus three intentional auto panes. The native registry and machine config are
  retained as timestamped rollback artifacts.
- Affected validation passed 315 tests with one existing skip, Python compilation,
  plist lint, Git whitespace checks, centralized environment checks, SQLite
  `quick_check`, Hermes service validation, and 42-pane readiness. Gate
  Exceptions: none. Implementation Gate Commits: `4fe1680..62f1010`. Intended
  Final Push: feature branch and draft pull request into protected `main`.

## 2026-07-31 - OCP-31 Isolated Lens Workers

- Added one-lens worker plans, deterministic review-session family attribution,
  pass telemetry, a dedicated lens-audit skill, and an explicit autonomous flag
  for evidence-ready noncritical P1-P3 Discovery. Critical or uncertain work and
  every merge/deploy decision remain operator-owned. Affected validation passed.
- Added same-repository linked-worktree targeting to typed reconciliation so a
  source-rooted Build session can safely finish an isolated cycle.

## 2026-07-30 - V3.35 Documentation Reconciliation

- Corrected the current OCP-30 and provider-native harness status, retained Opus 5
  availability as a provider-local follow-up, and replaced ambiguous writing-skill
  provenance with exact commits. No managed configuration was applied.

## 2026-07-28 - Writing Skill ACLI Boundary

- Added direct ACLI account-status, work-item view, and comment-list reads plus
  ask-gated bounded JQL search to global and native Plan contexts. Unbounded,
  browser, filter, wrapper, separator, redirection, and mutation forms are denied.
- Rendered permission contracts and isolated OpenCode configuration discovery
  passed. No live managed configuration was applied; existing OpenCode processes
  remain unchanged. Implementation and remediation commits: `761d01e`,
  `6904ff6`, `4b00081`. Intended Final Push: `origin/main`.

## 2026-07-28 - OCP-29 Hermes-Origin Discovery

- Added exact leased-reservation claiming before process start, deterministic
  native OpenCode session correlation, durable worker registration, and blocked
  cleanup on post-registration failure. Hermes can initiate Discovery without a
  Herdr pane but cannot answer Discovery or bypass DBSCTR authority.
- Host and guest Codex inference plus gateway restart checks passed before
  cutover. Affected QA passed 193 tests with one existing skip. Commits:
  `269125b..dc6d284`. Intended Final Push: `origin/main`.

## 2026-07-26 - Provider-Native Harness Delivery

- Added `/dbsctr-gpt` and `/dbsctr-claude`, provider-conditional guidance,
  Opus 5 high, exact loaded-runtime activation, telemetry schema `2`, and typed
  report-only evaluation read/save boundaries without cross-provider fallback.
- Affected QA passed with 219 tests and one existing environment skip; Python
  compilation, externalized Bun build, rendered config, targeted deployment,
  source identity, and idempotence passed. A fresh GPT-5.6 process attached the
  exact activated identity. Opus 5 remained unavailable because the Bedrock
  adapter did not consume SSO credentials and is tracked as a provider-local
  follow-up. Iterative independent review closed selective-backup, stale-receipt,
  Bedrock-family, commit-trace, and bounded-cache findings; final review reported
  no material findings. Intended Final Push: `origin/main`.

## 2026-07-26 - Provider-Native Harness Discovery

- Defined exact provider entry, Opus 5 high, provider-local review behavior,
  separately versioned exact telemetry, loaded-runtime activation identity, and
  strict no-cross-provider routing contracts.
- Reconciled against deployed DAI-011 commit `c24f7e5`; 215 affected tests passed,
  one skipped, and iterative independent review found no material issues. No
  implementation or deployment occurred. Intended Final Push: `origin/main`.

## 2026-07-26 - DAI-011 Operational Federation

- Federated review schema version `2` binds source captures and configured source
  order, removes only the aggregate wall-clock timeout, and returns serialized
  runtime-health results at the typed boundary. Autonomous review excludes its
  own host session, uses private transient captures as evidence, and allows only
  read-only GitHub issue and pull-request listing without operator interaction.
- Live installed-tool traversal and a controlled native-Build worker reached the
  human Discovery boundary; direct helper success alone is no longer accepted as
  operational evidence.

## 2026-07-24 - OCP-26 Federated VM Control

- Added typed federated history filters and configured-workspace implementation handoff.
  Both boundaries enforce exact sanitized schemas; continuation state binds the
  query, manifests are independently verified, and handoff success requires a
  valid Herdr pane identity.
- Renamed the fixed host helper to `sandbox-vm`; guest Herdr and OpenCode retain
  native names because client identity belongs to the Lima sandbox boundary.
- Updated typed VM handoff to Herdr 0.7.5's workspace/root-pane contract before
  starting `--kind opencode`; the unsupported direct `--cwd` agent launch was
  removed after live guest validation.
- Clarified that handoff success proves bounded Herdr launch acceptance, while
  guest cycle and draft-PR progress remain asynchronous and guest-authoritative.

## 2026-07-23 - OCP-25 Improvement Retirement Permission

- Added a trailing broad `ask` rule for every shell-wrapped
  `dbsctrctl improvement-forget` invocation while retaining existing improvement
  tool permissions. Rendered configuration contracts and targeted deployment
  passed. Implementation evidence: `ec9cbc4`, `732ae79`.

## 2026-07-19 - Exact Local Reference Boundary

- Replaced the duplicate generated `path/*` allow with distinct exact-root and
  recursive-subtree rules after global deny. This preserves access after
  OpenCode merges and deduplicates reference permissions.
- Validation: red rule-shape regression, 25 focused tests, targeted dry-run and
  deployment passed. Existing OpenCode processes require restart. Gate
  Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-19 - Portable Reference Permission Ordering

- Replaced configured-reference scalar denial with ordered external-directory
  rules: deny every external path first, then allow only the configured
  configured reference subtree. Empty configurations retain scalar deny behavior.
- Validation: red permission regression, 25 focused tests, targeted dry-run and
  deployment passed. Existing OpenCode processes require restart. Gate
  Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-19 - Portable Local Repository Reference

- Added an optional machine-local reference path that renders one named
  OpenCode reference without committing teammate-specific absolute paths. Empty
  shared defaults preserve the deny-by-default external-directory boundary.
- Validation: 25 focused control-plane and portability tests passed; configured
  and empty rendering passed; targeted chezmoi dry-run, deployment idempotence,
  and `opencode debug config` passed. Existing OpenCode processes require
  restart. Gate Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-19 - Compact Analytics Adapters

- Added read-only `dbsctr_history_capture`, `dbsctr_history_telemetry`, and
  `dbsctr_benchmark` tools over finalized helper contracts. Capture pages remain
  cursor-bounded, legacy telemetry becomes explicitly unavailable, and benchmark
  replay returns the immutable helper result without adapter-side classification.
- Adapters use shell-free argument vectors, a shared 256 KiB output cap,
  30-second process-group timeout, strict response schemas, and raw plus decoded
  path/URL rejection. They receive global read permission and no analytics write
  authority.
- Validation: 20 control-plane tests, Bun bundle, rendered permissions, injection,
  malformed/unsafe/oversized output, legacy availability, and deployed live
  telemetry probes passed. Independent review was unavailable because the
  reviewer could not access the isolated worktree; direct primary review found
  and fixed escaped-JSON privacy handling. Gate Commit: `0611451`. Gate
  Exceptions: none. Deployment: exact OpenCode runtime/tool/config targets.
  Existing OpenCode processes require restart. Intended Final Push: `origin/main`.

## 2026-07-19 - Advisory Runtime Health

- Added read-only `dbsctr_runtime_health` normalization over structured Herdr
  current-pane output with canonical identity checks, a two-second process-group
  timeout, one shared 64 KiB output budget, and no path or error disclosure.
- Hardened runtime attachment below shell permissions: authoritative OpenCode
  message ownership must match the supplied parentless primary session, and the
  CLI accepts no database override. Builder child sessions fail closed.
- Validation: 19 control-plane tests, focused helper attachment tests, Bun
  bundle, diff checks, and independent security review passed with no findings.
  Gate Commits: `c96093d`, `3f2a102`, `102abf5`, `51dcba4`. Gate Exceptions:
  none. Deployment: targeted helper/runtime/tool apply, idempotence, source
  identity, and live healthy-pane normalization passed. OpenCode restart is
  required for existing processes to load the new tool. Intended Final Push:
  `origin/main`.

## 2026-07-19 - Runtime And Analytics Interface Discovery

- Approved future OCP-17 advisory runtime-health behavior and OCP-18 bounded
  capture, telemetry, and benchmark adapters without claiming those ready
  interfaces are deployed.
- Validation: 52 affected tests, diff checks, and independent contract review.
  Contract Gate Commits: `dcea012`, `bacdaaa`, `7c336b0`, `a02bfce`. Gate
  Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-18 - Exact History Cohort Save

- Added optional `limit` and `cursor` fields to the typed history-save adapter,
  preserving legacy payloads while enabling source-bound continuation cohorts.
- Validation: executable adapter payload check, Bun bundle, 145 passed and 1
  skipped across Python 3.12-3.14, and independent review with no findings.
  Gate Exceptions: none. Intended Final Push: feature branch and draft pull
  request against `origin/main` only.

## 2026-07-18 - Exact Custom Build Selection

- Removed uppercase frontmatter name overrides so `build-gpt` and
  `build-claude` match their filename-derived CLI/runtime IDs. Documented that
  model selection never changes the active primary agent.
- Retained hard task allowlists: `build-claude` can delegate only to Bedrock
  Claude Sonnet 5 Explore, Scout, and Builder agents.
- Live probes confirmed uppercase IDs are absent, `build-claude` rejects an
  OpenAI Explore request, and `explore-bedrock` runs
  `amazon-bedrock/global.anthropic.claude-sonnet-5`.

## 2026-07-18 - Autonomous R&D Worker

- Added provider-neutral typed improvement status, claim, and update tools with
  native-Build-only mutation authority and explicit Builder denial.
- Added `/dbsctr-improve` for global sanitized review, holistic research,
  distinct claim, Discovery pause, explicit proceed, isolated draft-PR DBSCTR,
  and truthful no-finding escalation.
- Validation: 157 passed, 1 skipped; resolved config, fresh command/tool
  deployment, role isolation, and independent review passed. Gate Exceptions:
  none. Intended Final Push: `origin/main`.

## 2026-07-16 — Scout Context7 And Standing Build Begin

- Added the managed Context7 remote MCP with optional environment-backed
  1Password credential use, global denial, and Scout-only access. Fresh anonymous
  and authenticated connections passed, and a fresh Scout query used Context7.
- Replaced redundant typed-begin approval with standing authorization for native
  and provider-affine Build primaries. Plan and every subagent remain denied;
  only Build primaries may access helper-owned DBSCTR worktrees without prompts.
- Validation: 39 affected tests, Bun transpilation, rendered and resolved config,
  independent security review, targeted deployment/idempotence, role isolation,
  MCP connectivity, and fresh Scout use passed. Gate Exceptions: none. Gate
  Commits: `30789fa`, `9abea1b`, `791bc22`. Intended Final Push: `origin/main`.

## 2026-07-16 — V3.16 Historical Review And Backtesting

- Added typed historical scan and atomic report-save tools, fixed-cohort replay,
  composable filters, immutable scan identity, and standing local save authority
  while denying the write to read-only and Builder subagents.
- Validation: 118 affected tests passed and 1 skipped; Bun checks, rendered and
  resolved config, targeted deployment/idempotence, live history/privacy probes,
  and independent OpenAI review passed.

## 2026-07-15 — V3.14 Structured Runtime Correlation

- Typed begin now forwards stable OpenCode tool-context identity. Optional Herdr
  launch uses no-focus and returns advisory structured metadata without another
  helper mutation.
- Validation: 108 affected tests passed and 1 skipped; Bun build, resolved config,
  targeted deployment, idempotence, and structured runtime fixtures passed.

## 2026-07-15 — V3.13 Review Queue And Retention

- Propagated immutable session/part ceilings and database identity through the
  typed review tools, preserving stable completion while private detailed
  reports age into compact tombstones.
- Validation: 106 affected tests passed and 1 skipped; Bun build, resolved
  permissions, real scan, targeted deployment, and idempotence passed.

## 2026-07-15 — Trustworthy DBSCTR Review Snapshots

- Propagated one immutable review cutoff through typed scans, continuations, and
  permission-gated completion while retaining read-only Plan scans.
- Rejected changed candidate metadata and concurrent duplicate completion, and
  exposed unknown session state without prose inference.
- Validation: 102 affected tests passed and 1 skipped; Bun build, resolved config,
  authoritative database scan, targeted deployment/idempotence, and deployed
  identity passed. Independent review reported no remaining findings.
- Gate Commit: `e04aa78`. Deployment: targeted local chezmoi apply. Gate
  Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-15 — Private DBSCTR Review

- Added provider-neutral `/dbsctr-review`, read-only `dbsctr_review`, and
  permission-gated `dbsctr_review_complete` surfaces without a plugin.
- Denied completion to bounded Builders and guarded common raw helper invocation
  forms while preserving the documented non-sandbox Bash permission model.
- Validation: 95 affected tests passed and 1 skipped; Bun build, resolved config,
  targeted deployment/idempotence, deployed identity, real scan, and fresh skill
  loading passed. Independent review reported no remaining findings.
- Gate Commit: `f2eb3f1`. Deployment: targeted local chezmoi apply. Gate
  Exceptions: none. Intended Final Push: `origin/main`.

## 2026-07-13 — Retire Unsupported Pro Agents and Restore Native Build

- Confirmed `gpt-5.6-sol-pro` had not sent genuine Pro reasoning before
  OpenCode 1.17.19, then bypassed the new OAuth filter with a correctly formed
  base-Sol request and observed the ChatGPT backend reject
  `reasoning.mode: "pro"` with `unsupported_value`.
- Removed the Sol-Pro override and the `Plan-GPT-Pro`, `Plan-GPT-Pro-Max`, and
  `Build-GPT-Pro` agents, including explicit chezmoi target retirement.
- Re-enabled native Build because OpenCode 1.17.20 hard-codes native Plan exit to
  agent key `build`; retained `Build-GPT` Sol medium and Terra subagents for
  manual provider-affine execution.
- Passed 35 affected tests, JSON parsing, diff checks, independent review,
  source-bound chezmoi dry-run/apply/status, resolved-config checks, and fresh
  native Build and `Build-GPT` tool probes. No gate exceptions were used.
- Gate commits: `af14f90`, `98900a3`, `4da132f`, `dcebd6c`. Deployment is local;
  intended Final Push target is `origin/main`.

## 2026-07-11 — Discovery

- Approved provider-neutral workflow commands and provider-affine delegation.
- Kept OpenCode Bedrock Claude and raw LM Studio.
- Approved complete removal of Claude Code, Meridian, Headroom, OMO, and their
  historical project documentation and machine state.
- Approved OpenCode-only skill curation and removal of Claude-specific or
  Anthropic-dependent Caveman skills.
- Required Graphify preservation with a freshness/relevance fallback and no
  duplicate project plugin.
- Set Discovery2 confidence to 99%.

## 2026-07-11 — Implementation

- Made workflow commands inherit the selected primary and aligned Plan/Build
  permissions with the approved autonomy boundary.
- Denied direct Anthropic provider use while preserving Bedrock Claude and raw
  LM Studio.
- Removed Claude Code, Meridian, Headroom, OMO, incompatible skills, packages,
  services, authentication, state, wrappers, providers, and historical docs.
- Made the skills CLI the sole owner of its mutable lock and constrained installs
  to the curated OpenCode set.
- Refreshed Graphify's global skill to 0.8.46, retained both Git hooks and query
  behavior, and removed the duplicate project integration.
- Added seven focused control-plane contract tests; all passed.
- Live Plan and Build-GPT probes passed. Build-Claude resolved to Bedrock Opus
  but its live request was blocked by an expired AWS SSO token; model listing and
  resolved provider-affinity assertions passed as next-best evidence.
