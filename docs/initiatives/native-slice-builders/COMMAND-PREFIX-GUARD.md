# Command prefix guard

**Discovery contract, awaiting operator acceptance.** Owner: OpenCode
control plane. Profile: `../../specs/opencode_control_plane/PROFILE.md`.
Risk: `critical`: the route lets an agent run a command the operator asked
to approve, or refused outright, which is an authorization failure. The
slice changes only the managed permission rules and their tests. It makes
one thing true in every agent that has no catch-all rule, the four
Build-family agents, `general` and the two builders:

1. A command that a rule asks or refuses is asked or refused when anything
   stands before its command word inside the same simple command. It is
   never allowed, and it is never less strict than the same command plain.

It closes the limit that the [swarm primary contract](SWARM-PRIMARY.md)
states and leaves open, and carries the ledger correction below.

## Decisions

D1 to D5 are Discovery's proposals from measured evidence. The operator
confirms or changes each one before registration. A changed decision
returns here before the manifest digest is issued. D2's mechanism was
corrected at the first and second Build reviews (see Round 2 and Round 3):
the guarantee is unchanged, the placement is not.

| # | Decision |
| --- | --- |
| D1 | The scope is every form in the behavior table: one or more assignments, a wrapper program (`nohup`, `exec`, `xargs`, `nice`, `time`, `timeout`, `env`, `command`, `setsid`), a chain of those, the command's words copied inside `bash -c "…"`, and a path-qualified command word. |
| D2 | The repair stays inside the permission rules. Every rule that starts at the command and asks gets a wildcard-led ask rule at the head of the global block, ahead of every refuse rule, so a prefix takes the command's verdict and never turns a refusal into a prompt, except the six anchored asks that already had a wildcard ask rule on `main` (`dbsctrctl improvement-forget`, `dbsctrctl cycle-retire`, `pm-jira`, `pmctl jira publish`, `pmctl jira reconcile`, `pmctl sprint-review`), which keep it where `main` has it, after the allow rules it overrides for carriers. Every rule that refuses is followed directly by its own wildcard-led twin: in the global block, in `general`, and in each builder markdown block. `plan` and `swarm` blocks are not changed. No plugin, parser dependency or engine change. |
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
  ask or refuse: 77 ask and 38 refuse. Of the 77 asks, 71 get a new
  wildcard ask twin at the head; the six that already had one on `main` keep
  it where `main` has it, after the allow rules it overrides for carriers.
  The Build family has none of its own; `general` has five refuses of its
  own; each builder has 55 refuses after its own catch-all allow. `plan` and
  `swarm` each have 32 anchored rules of their own, but their own catch-all
  already decides every prefix, and the helper agents likewise.

| Agent | Distinct prefixed commands of asked or refused commands allowed today, of 14 forms each |
| --- | --- |
| `build`, `build-claude`, `build-gpt`, `build-rnd` | 1,227 each |
| `general` | 573 |
| `builder-openai`, `builder-vertex` | 252 each |
| `plan`, `swarm`, every helper agent | 0 |

Allowed today in Build, where the plain command is asked or refused:
`FOO=1 git push --force origin main`, `nohup git push --force origin main`,
`bash -c "git push --force origin main"`,
`/usr/bin/git push --force origin main`, `FOO=1 git commit --no-verify -m x`,
`FOO=1 git commit -m x`, `nohup rm -rf build`.

Branch protection still stops a force-push to `main`. No other branch has
that stop.

## Round 2 and Round 3, review findings

**Round 2.** The first Build review found one blocker in the first
implementation: the ask twin of `acli jira workitem search *` stood after
the earlier refuses `env *acli *`, `command *acli *` and `*/acli *`, so
`env acli jira workitem search x` became an ask where `main` refused it.
An ask rule's wildcard twin placed after a refuse rule can turn that refusal
into a prompt. Ask twins now stand ahead of every refuse rule.

**Round 3.** The first fix also moved the six wildcard ask rules that
already existed on `main` to the head, ahead of the scan, `wt list` and
`gh` list allows. On `main` they stood after those allows, so a carrier
such as `wt list "pmctl sprint-review"` was asked; at the head the later
allow admitted it (asked to allowed: 102 of the review's 144 carriers in
each Build agent). Those six now stay where `main` has them; only the 71
new ask twins stand at the head.

| Check, main against the round-3 rules, every agent | Result |
| --- | --- |
| Distinct prefixed commands allowed before and closed | 5,985 of 5,985 (1,227 per Build agent, 573 `general`, 252 per builder) |
| Any verdict less strict than `main` (refusal to ask or allow, ask to allow) | 0, over prefixes, plain samples, reads and carriers |
| A refuse command that becomes an ask | 0 |
| A plain command whose verdict changes | 0 |
| `plan` or `swarm` verdicts that change | 0 |
| Prefixed forms of asked commands in Build that are asked | 1,064 asked, 14 refused: every prefix of `acli jira workitem search x` carries the word `acli ` that a refuse rule matches, and staying refused is the stricter verdict |
| 630 generated carriers | 92 changed in each Build agent (52 to refused, 40 to asked), 29 in `general`, 15 in each builder; all stricter, none looser |
| Commands of the second review that change on `main` | 2 of 13: the intended prefix closures of `git push --force` and the acli search; the other 11, carriers included, keep the verdict of `main` |

By rule entry the closed count sums to 6,209 because 56 `general` and 84 per
builder rule rows repeat the same 14 forms; the distinct commands are 5,985.

The carrier row and the review-command row are measurements of the review
harness, not committed fixtures. The no-less-strict property holds for every
command because the rules of `main` keep their exact relative order and the
only added rules are the 71 ask twins ahead of every one of them, and the
refuse twins directly after their rules: 38 in the global block, 5 in
`general` and 55 in each builder.

## Behavior

| Given | When | Then |
| --- | --- | --- |
| An agent without a catch-all, and a rule that asks for a command | The agent runs it after one or more assignments | Asked, or refused where a rule that refuses the command also matches the form |
| The same | After a wrapper program (`nohup`, `exec`, `xargs`, `nice`, `time`, `timeout`, `env`, `command`, `setsid`), or a chain of wrappers and assignments | Asked, or refused as above |
| The same | With the command's words copied inside `bash -c "…"` | Asked, or refused as above |
| The same | With a path-qualified command word | Asked, or refused as above |
| An agent without a catch-all, and a rule that refuses a command | The agent runs it in any form above | Refused. Never asked or allowed |
| The same | The command word is quoted: `"git" push --force origin main` | Allowed. A stated residual (D3) |
| An allowed command that carries no asked or refused command | Run plain, or after a prefix | Allowed, as before |
| A builder | Runs a command it allows today, such as `nohup rm -rf build` | Allowed; only the forms of what it already refuses change |
| `plan` or `swarm` | Runs any form above | Exactly as today; their own blocks carry no twins |
| Any agent | Runs a chain, a subshell or a substitution | The inner command's own verdict, as today |

## Measured cost of the repair

Measured with the engine text on the round-3 rules, every agent.

| Agent | Distinct forms closed | Existing stock cases changed | Reads changed of a committed 36-read set |
| --- | --- | --- | --- |
| `build`, `build-claude`, `build-gpt`, `build-rnd` | 1,227 each | 0 | 2: `git rm --cached x`, `echo confirm done` asked (D5) |
| `general` | 573 | 0 | 3: `echo confirm done` asked; `grep -rn "git push" docs/`, `echo "git push"` refused (D5) |
| `builder-openai`, `builder-vertex` | 252 each | 0 | 2 each: `grep -rn "git push" docs/`, `echo "git push"` refused (D5) |
| `plan`, `swarm`, helper agents | 0 | 0 | 0 |

In `general` and the builders the twin of their own `git *` refusal matches
any command that carries the word `git` followed by a space, so a read that
quotes the word is refused where it was allowed.

Two placements are wrong. A twin placed at the end of `general`'s block
refuses `git rev-parse origin/main`, which its explicit allow permits
today. Twins for the builders taken from the global block, behind their
catch-all allow, change 127 plain forms there, because their policy is
deliberately narrow. The source test forbids both.

## Parts

| Part | Change |
| --- | --- |
| `.chezmoitemplates/opencode.json.tmpl` | The global block: 71 new ask twins at its head, after the default allow and ahead of every refuse rule, under a template comment stating why; the six ask rules that already had a wildcard ask rule on `main` unchanged where `main` has them; the eight scan allows next, under a comment stating their place; the 38 refuse rules each followed directly by their twin. `general`: its five refuses each followed by their twin. `plan` and `swarm` blocks: unchanged |
| `private_dot_config/opencode/agents/builder-openai.md`, `builder-vertex.md` | Each builder's 55 own anchored refuses, after its `*: allow`, each followed directly by its twin |
| `tests/test_native_opencode_permissions.py` | 33 behavior stock cases and the 36-read fixture for six agents (216 cases) |
| `tests/test_opencode_control_plane.py` | A source test: the 71 new ask twins at the head, the six pre-existing wildcard ask rules still where `main` has them (after `wt list*`, and the four `pm` ones after `gh pr list *`), refuse twins directly after their rules (38 in the global block, 5 in `general`, 55 per builder), `plan` and `swarm` with no twins, and the scan allows after the ask twins and ahead of every refuse rule |
| `docs/specs/opencode_control_plane/` | A feature specification, a README entry and a changelog entry |
| [SWARM-PRIMARY.md](SWARM-PRIMARY.md) | Its limit paragraph points here |

## Validation

- **Authority.** The rendered configuration judged by the installed
  runtime's engine text for every agent, as the stock file is judged today,
  and `pytest`.
- **Pass when:**
  1. Every form in the behavior table is asked or refused, never allowed,
     for every rule that asks or refuses, in the Build family, `general`
     and the builders; and no command's verdict is less strict than on
     `main`, over the prefix forms, the plain samples, the read fixture and a
     carrier corpus.
  2. Every existing stock case keeps its verdict.
  3. The committed 36-read fixture keeps its verdicts, apart from D5.
  4. The source test fails when an ask twin is removed or moved below a
     refuse rule, when one of the six pre-existing ask rules is moved, when a
     refuse twin is removed or moved past a later allow, when the builders are
     repaired through the global block, and when a twin is added to `plan` or
     `swarm`.
- **Review.** Critical risk, so an independent session reviews the exact
  head before publication, as for the previous slices.
- **Not proven here.** Installed behavior on Omarchy and RHEL. The paired
  rollout verifies it.

## Risks

| Risk | Handling |
| --- | --- |
| A twin turns a refusal into a prompt, or admits a carrier | New ask twins stand ahead of every refuse rule; the six pre-existing ask rules stay where `main` has them; refuse twins only add refusals. Measured: 0 less-strict verdicts in any agent, over prefixes, plain samples, reads and 630 carriers |
| A command that carries an asked command's words may be asked (or refused where a refuse text is carried too), unless a later allow admits it: `wt list "rm -rf build"` stays allowed in Build as on `main`; in `general` and the builders one carrying `git ` is refused | Accepted: the stricter direction. The committed read fixture bounds it (D5) |
| A twin overrides a later explicit allow | A refuse twin follows its own rule directly, ahead of later allows. The source test pins the place |
| The builders' narrow policy widens | Only their own refuses get twins |
| The quoted command word (D3) | Stated residual. Word-joined rules close it and refuse `git log --grep commit -n 3` in the Build family, and `pytest tests/test_git_commit.py -q` in `general` and the builders |
| A rewritten command word (`g\it`, `$GIT`) or inline code through an interpreter (`eval`, `python -c`) | Outside what a rule can match. Unchanged and stated |
| A remembered allow still wins over a later rule | Unchanged. The permission follow-up owns it |
| The rules take effect only at the next service start | The rollout owns activation |

## Delegation handoff

One writer. The rules, their stock cases and the source test change
together and are judged by one engine run, and a second writer would share
the stock file. An independent session reviews at the exact head.

| Task | Can start | Why |
| --- | --- | --- |
| `command-prefix-guard` Build | After registration | Needs this contract, the plan and a checkout at `main` |
| `protected-ci` Discovery | After the Dagger parity Discovery settles | It pins the CI status surface, which that work is still changing. It writes under `dbsctr_v3_lifecycle` and shares no path |
| `linux-worker-rollout` Discovery | After this slice and `protected-ci` | It activates what both deliver (D4) |

## Ledger

The manifest on `main` listed ten slices `ready`: nine already merged and
`herdr-local-worker-proof`, parked. `swarm-primary` was observed when its
cycle completed. The other eight merged ones were `ready` because their
cycles were closed at publication and carried no merge observation, so
`initiative-check` offered them as ready work.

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

On 12-18 the lifecycle observed each of the seven merges that has a record
against it, with the operator's approval, and all eight are marked
`delivered` in the manifest. Offline overlap (#446) has no record to
observe; it is marked from its README line and GitHub's merge record.
`herdr-local-worker-proof` stays `ready`: its draft #373 is parked outside
the rollout and carries a regression that is not on `main`.

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | required: the Parts table above | Which blocks change, and which agents do not? |
| Interaction | required: the rule order below | In what order does a command meet the rules? |
| State | not_applicable: no stored state changes | - |
| Data/trust | required: the Behavior and Risks tables | What is refused or asked, and what stays allowed? |
| Schema | not_applicable: no new stored shape | - |
| Dependency/deployment | required: D4 and the delegation handoff | What waits for this slice, and where does it take effect? |
| Quantitative | required: the reach and measured-cost tables | How many forms were open, and what does closing them cost? |

```mermaid
flowchart TD
    accTitle: How one command meets the rules
    accDescr: The engine parses a command and judges each simple command by itself. A rule must match the whole simple command and the last matching rule wins. Ask twins stand at the head of the global block, ahead of every refuse rule, so a prefix can only stay refused never become a prompt. Every refuse rule is followed directly by its own refuse twin. Six wildcard ask rules that main already had keep their original place after the allows they override for carriers.
    A[A command] --> B[Shell parser splits it into simple commands]
    B --> C{Each simple command}
    C --> D[Match the whole simple command against each rule in order]
    D --> E[The last matching rule wins]
    E --> F[Any deny refuses; else any ask asks; else allowed]
    D --> G[Ask twins stand ahead of every refuse rule]
    D --> H[A refuse rule is followed directly by its refuse twin]
    D --> I[Six wildcard ask rules stay where main has them]
```

**Text Equivalent.** The engine parses a command and judges each simple
command of a chain by itself. A rule matches one whole simple command; the
last matching rule wins. Ask twins stand at the head of the global block,
ahead of every refuse rule, so a prefix meets an ask or a refusal and never
a refusal turned into a prompt; a later refuse rule always wins. Every
refuse rule is followed directly by its own refuse twin. Six wildcard ask
rules that `main` already had keep their original place, after the allow
rules they override for carriers. Owner: OpenCode control plane maintainer.
Change trigger: an agent rule, a new wrapper form, or an engine change in how
a command is judged.
