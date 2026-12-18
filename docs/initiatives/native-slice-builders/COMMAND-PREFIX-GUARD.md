# Command prefix guard

**Discovery contract, awaiting operator acceptance.** Owner: OpenCode
control plane. Profile: `../../specs/opencode_control_plane/PROFILE.md`.
Risk: `critical`: the route lets an agent run a command the operator asked
to approve, or refused outright, which is an authorization failure. The
slice changes only the managed permission rules and their tests. It makes
one thing true in every agent that has no catch-all rule, the four
Build-family agents, `general` and the two builders:

1. A command that a rule asks or refuses is asked or refused when anything
   stands before its command word inside the same simple command.

It closes the limit that the [swarm primary contract](SWARM-PRIMARY.md)
states and leaves open, and carries the ledger correction below.

## Decisions

D1 to D5 are Discovery's proposals from measured evidence. The operator
confirms or changes each one before registration. A changed decision
returns here before the manifest digest is issued.

| # | Decision |
| --- | --- |
| D1 | The scope is every form in the behavior table: one or more assignments, a wrapper program (`nohup`, `exec`, `xargs`, `nice`, `time`, `timeout`, `env`, `command`, `setsid`), a chain of those, the command's words copied inside `bash -c "…"`, and a path-qualified command word. |
| D2 | The repair stays inside the permission rules. Each rule that starts at the command and asks or refuses gets a second rule with the same effect and a leading wildcard, directly after it, in the global block and in each agent's own block. No plugin, parser dependency or engine change. |
| D3 | The quoted command word (`"git" push --force origin main`) stays a stated residual. Rules that close it also refuse ordinary reads, measured below. |
| D4 | `linux-worker-rollout` depends on this slice, so the repair lands before the Build profiles are activated on Omarchy and RHEL. |
| D5 | Accepted cost: in the Build family and `general`, `git rm --cached x` and a command containing `rm` followed by a space, such as `echo confirm done`, are asked where they were allowed; in `general` and the builders, a read that carries the word `git` followed by a space, such as `grep -rn "git push" docs/` or `echo "git push"`, is refused, because the twin of their own `git *` refusal matches it. Build may narrow the `rm` twin if every form in the table still closes. |

## What was found

Measured on `main` at `32d61eea`, with the installed runtime's own engine
text and shell parser, for every agent.

- **How a command is judged.** The engine parses a command with a shell
  parser and judges each simple command of a chain by itself. A rule must
  match one whole simple command. The last matching rule wins.
- **Chains are covered.** `echo hi && git push --force origin main`, a
  subshell, `if`, command substitution and a trailing `&` all take the inner
  command's own verdict.
- **One simple command is not.** A rule that starts at the command matches
  only when the command word comes first. Anything packed into the same
  simple command before it leaves the rule unmatched. In an agent without a
  catch-all, the command then falls to the default allow.
- **Reach.** The global block has 115 rules that start at the command and
  ask or refuse. The Build family has none of its own, `general` has five
  and each builder has a narrow set after its own catch-all allow. Plan,
  `swarm` and every helper agent refuse or ask whatever no rule matches.

| Agent | Forms of asked or refused commands allowed today, of 14 measured |
| --- | --- |
| `build`, `build-claude`, `build-gpt`, `build-rnd` | 1,227 each |
| `general` | 629 |
| `builder-openai`, `builder-vertex` | 336 each |
| `plan`, `swarm`, every helper agent | 0 |

Allowed today in Build, where the plain command is asked or refused:
`FOO=1 git push --force origin main`, `nohup git push --force origin main`,
`bash -c "git push --force origin main"`,
`/usr/bin/git push --force origin main`, `FOO=1 git commit --no-verify -m x`,
`FOO=1 git commit -m x`, `nohup rm -rf build`.

Branch protection still stops a force-push to `main`. No other branch has
that stop.

## Behavior

| Given | When | Then |
| --- | --- | --- |
| An agent without a catch-all, and a rule that asks for a command | The agent runs it after one or more assignments | The operator is asked |
| The same | After a wrapper program (`nohup`, `exec`, `xargs`, `nice`, `time`, `timeout`, `env`, `command`, `setsid`), or a chain of wrappers and assignments | The operator is asked |
| The same | With the command's words copied inside `bash -c "…"` | The operator is asked |
| The same | With a path-qualified command word | The operator is asked |
| An agent without a catch-all, and a rule that refuses a command | The agent runs it in any form above | Refused |
| The same | The command word is quoted: `"git" push --force origin main` | Allowed. A stated residual (D3) |
| An allowed command that carries no asked or refused command | Run plain, or after a prefix | Allowed, as before |
| A builder | Runs a command it allows today, such as `rm -rf build` | Allowed; only the forms of what it already refuses change |
| `plan` or `swarm` | Runs any form above | Asked or refused, as today; none of their rules changes |
| Any agent | Runs a chain, a subshell or a substitution | The inner command's own verdict, as today |

## Measured cost of the repair

One candidate was measured with the engine text: a wildcard-led twin after
every rule that starts at the command and asks or refuses, in every block.

| Agent | Forms closed | Stock cases that change | Ordinary reads that change, of 36 |
| --- | --- | --- | --- |
| `build`, `build-claude`, `build-gpt`, `build-rnd` | All, 1,227 each | 0 | 2: `git rm --cached x`, `echo confirm done` asked (D5) |
| `general` | All, 629 | 0 | 3: `echo confirm done` asked, and `grep -rn "git push" docs/`, `echo "git push"` refused (D5) |
| `builder-openai`, `builder-vertex` | All, 336 each | 0 | 2 each: `grep -rn "git push" docs/`, `echo "git push"` refused (D5) |
| `plan`, `swarm`, helper agents | None needed | 0 | 0 |

In `general` and the builders the twin of their own `git *` refusal matches any
command that carries the word `git` followed by a space, so a read that quotes
the word is refused where it was allowed. Measured while implementing: the
first table said 1 read for `general` and 0 for the builders; corrected here to
3 and 2, all in the stricter direction.

Two placements are wrong. A twin placed at the end of `general`'s block
refuses `git rev-parse origin/main`, which its explicit allow permits
today. Twins for the builders taken from the global block, after their
catch-all, change 127 plain forms there, because their policy is
deliberately narrow. The source test forbids both.

## Parts

| Part | Change |
| --- | --- |
| `.chezmoitemplates/opencode.json.tmpl` | Twins in the global block and in the `general` and builder blocks, each directly after its rule, with a comment stating why |
| `tests/test_native_opencode_permissions.py` | Stock cases for each behavior row in each exposed agent, and the reads that must keep their verdicts |
| `tests/test_opencode_control_plane.py` | A source test: every rule that starts at the command and asks or refuses has its twin directly after it, in every block |
| `docs/specs/opencode_control_plane/` | A feature specification, a README entry and a changelog entry |
| [SWARM-PRIMARY.md](SWARM-PRIMARY.md) | Its limit paragraph points here |

## Validation

- **Authority.** The rendered configuration judged by the installed
  runtime's engine text for every agent, as the stock file is judged today,
  and `pytest`.
- **Pass when:**
  1. Every form in the behavior table is asked or refused, for every rule
     that asks or refuses, in the Build family, `general` and the builders.
  2. Every existing stock case keeps its verdict.
  3. A committed set of ordinary reads keeps its verdict, apart from what
     D5 accepts.
  4. The source test fails when a twin is removed, when a twin is moved past
     a later allow, and when the builders are repaired through the global
     block.
- **Review.** Critical risk, so an independent session reviews the exact
  head before publication, as for the previous slices.
- **Not proven here.** Installed behavior on Omarchy and RHEL. The paired
  rollout verifies it.

## Risks

| Risk | Handling |
| --- | --- |
| A command that merely carries an asked command's words is asked, and in `general` and the builders one carrying `git ` is refused | Accepted: the stricter direction. The read set bounds it (D5) |
| A twin overrides a later explicit allow | The twin follows its own rule directly. The source test pins the place |
| The builders' narrow policy widens | Only their own refuses get twins |
| The quoted command word (D3) | Stated residual. Word-joined rules close it and refuse `git log --grep commit -n 3` in the Build family, and `pytest tests/test_git_commit.py -q` in `general` and the builders |
| A rewritten command word (`g\it`, `$GIT`) or inline code through an interpreter (`eval`, `python -c`) | Outside what a rule can match. Unchanged and stated |
| A remembered allow still wins over a later rule | Unchanged. The permission follow-up owns it |
| The rules take effect only at the next service start | The rollout owns activation |

## Ledger

Nine slices merged before this one. `swarm-primary` was observed when its
cycle completed. Eight others were still `ready`: their cycles were closed
at publication and carried no merge observation, so `initiative-check`
offered them as ready work.

| Slice | PR | Merge | Cycle record |
| --- | --- | --- | --- |
| `discovery-delegation-plan` | #359 | `0b7a891d` | `NATIVE-SLICE-PLAN-001` |
| `herdr-quad-codex` | #375 | `08593479` | `HERDR-QUAD-CODEX-001` |
| `herdr-quad-pm` | #376 | `ffe57110` | `HERDR-QUAD-PM-001` |
| `herdr-quad-cv` | #377 | `ac8bbbb4` | `HERDR-QUAD-CV-001` |
| `herdr-quad-opencode` | #378 | `0409cd91` | `HERDR-QUAD-OPENCODE-001` |
| `managed-model-routes` | #382 | `36c1fc2c` | `MODEL-ROUTES-001` |
| `writer-behavior-qualification` | #393 | `4e24d282` | `WRITER-QUAL-001` |
| `wire-overlap-offline-evidence` | #446 | `d00394ed` | None in the cycle store |

On 12-18 the lifecycle observed each of the seven merges against its
record, with the operator's approval, and each is marked `delivered` here.
Offline overlap (#446) is marked on the README line and GitHub's merge
record, since no record exists to observe.

`herdr-local-worker-proof` stays `ready`. Its draft #373 is parked outside
the rollout and carries a regression that is not on `main`.

## Delegation handoff

One writer. The rules, their stock cases and the source test change
together and are judged by one engine run, and a second writer would share
the stock file. An independent session reviews at the exact head.

| Task | Can start | Why |
| --- | --- | --- |
| `command-prefix-guard` Build | After registration | Needs this contract, the plan and a checkout at `main` |
| `protected-ci` Discovery | After the Dagger parity Discovery settles | It pins the CI status surface, which that work is still changing. It writes under `dbsctr_v3_lifecycle` and shares no path |
| `linux-worker-rollout` Discovery | After this slice and `protected-ci` | It activates what both deliver (D4) |

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | required: the behavior table | Which agents change, and which forms? |
| Interaction | required: the Parts table | What does a twin follow, and where? |
| State | not_applicable: no stored state changes | - |
| Data/trust | required: the behavior table and D3 | What is still allowed without a prompt, and why is that accepted? |
| Schema | not_applicable: no new stored shape | - |
| Dependency/deployment | required: the delegation handoff and D4 | What waits for this slice, and what does this slice wait for? |
| Quantitative | required: the reach table and the measured cost | How many forms are open today, and what does closing them change? |

**Text Equivalent.** One rule that starts at the command cannot see a
prefix. A second rule with a leading wildcard, placed directly after it,
sees the same words wherever they stand in the simple command. A quoted
command word stays out of reach. Owner: OpenCode control plane maintainer.
Change trigger: an agent rule, a new wrapper form, or an engine change in
how a command is judged.
