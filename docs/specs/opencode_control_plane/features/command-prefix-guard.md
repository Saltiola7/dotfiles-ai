# Command prefix guard

**SOURCE IMPLEMENTED; the rendered rules are judged by the installed runtime's
engine text for every agent.**

Implements the
[command prefix guard contract](../../../initiatives/native-slice-builders/COMMAND-PREFIX-GUARD.md).
Owner: OpenCode control plane maintainer. Risk: critical. Context:
[OpenCode control plane](../README.md). Module: none of the language modules;
the change is managed configuration and its tests.

| Part | Decision | Where |
| --- | --- | --- |
| Ask twins | Every rule that starts at the command and asks has a wildcard-led ask rule at the head of the global block, after the default allow and ahead of every refuse rule, so a prefix takes the command's verdict and never turns a refusal into a prompt. The six asks that already had a wildcard ask rule on `main` keep it where `main` has it, after the allow rules it overrides for carriers. | Managed template, global block |
| Refuse twins | Every rule that starts at the command and refuses is followed directly by its own wildcard-led twin; in the global block, in `general`, and in each builder markdown block. | Managed template; builder markdown agents |
| `plan` and `swarm` | Untouched: their own blocks carry no twins, and their catch-alls already decide every prefix. | Managed template |
| Scope | One or more assignments; a wrapper program (`nohup`, `exec`, `xargs`, `nice`, `time`, `timeout`, `env`, `command`, `setsid`) or a chain of them; the command's words copied inside `bash -c "…"`; a path-qualified command word. | Global block; builder agents |
| Residual | A quoted command word, such as `"git" push --force origin main`, stays allowed in the Build family. | Limits |
| Ordering | `linux-worker-rollout` depends on this slice. | Contract D4 |

## Behavior

| Given | When | Then |
| --- | --- | --- |
| An agent without a catch-all, and a rule that asks for a command | It runs the command after one or more assignments | Asked, or refused where a rule that refuses the command also matches the form |
| The same | After a wrapper program, or a chain of wrappers and assignments | Asked, or refused as above |
| The same | With the command's words copied inside `bash -c "…"` | Asked, or refused as above |
| The same | With a path-qualified command word | Asked, or refused as above |
| An agent without a catch-all, and a rule that refuses a command | It runs the command in any form above | Refused; never asked or allowed |
| An agent without a catch-all, and a rule that asks for a command | It runs the command plain or prefixed, where a rule that refuses it also matches: `env acli jira workitem search x`, or any prefix of `acli jira workitem search x` | Refused: the stricter verdict |
| The same | The command word is quoted: `"git" push --force origin main` | Allowed; stated residual |
| An allowed command that carries no asked or refused command, such as `FOO=1 git status` | Run plain, or after a prefix | Allowed, as before |
| A builder | It runs a command it allows today, such as `nohup rm -rf build` | Allowed; only the forms of what it already refuses change |
| `plan` or `swarm` | It runs any form above | Exactly as today; their own blocks carry no twins |
| Any agent | It runs a chain, a subshell or a substitution: `echo hi && git push --force origin main` | The inner command's own verdict, as today |

## Interfaces

- **Global block.** The default allow stands first; then 71 new wildcard-led
  ask twins, in the order of the anchored ask rules they twin, ahead of every
  refuse rule; then the eight scan allows; then the remaining rules in the
  order of `main`, the six pre-existing wildcard ask rules among them, and
  each of the 38 anchored refuses followed directly by its twin. Two template
  comments state the order. A source test pins the place and the counts.
- **`general`.** Its own `git *`, `gh *`, `chezmoi apply*`, `dvc push*` and
  `npm publish*` are followed directly by their twins. `git rev-parse
  origin/main` stays allowed; `FOO=1 git rev-parse origin/main` is refused.
- **Builders.** Each builder markdown block (`builder-openai.md`,
  `builder-vertex.md`) opens with `*: allow` and holds 55 anchored refuses of
  its own; each is followed directly by its twin. The global block cannot
  reach a builder, whose catch-all allow follows it.
- **`plan` and `swarm`.** Their own blocks are unchanged: 64 and 66 rules,
  32 anchored each, no twins. Every verdict is as on `main`.
- **Stock cases.** `tests/test_native_opencode_permissions.py` gains 33
  behavior cases and the 36-read fixture for six agents (216 cases).

## Contracts

- **The command's own verdict, or stricter.** A prefixed form of an asked
  command is asked, or refused where a rule that refuses it matches the form
  (every prefix of `acli jira workitem search x`); of a refused command,
  refused; of an allowed command that carries no asked or refused command,
  allowed as before. No verdict is less strict than on `main`; no refuse
  becomes an ask.
- **An ask twin never follows a refuse rule.** Ask twins stand at the head of
  the block, so any later refuse rule wins.
- **A refuse twin never moves past a later allow.** `general`'s `git
  rev-parse origin/main` allow still wins over the twin of `git *`, directly
  after it.
- **Builders keep their narrow policy.** Only their own refuses gain twins; a
  plain command they allow today keeps its verdict.
- **Rollback.** Revert the slice's commit; the rules return to their previous
  form. The rollback needs no data migration.
- **Security.** The change adds refusals and asks only; nothing that was
  refused becomes allowed or asked, and nothing that was asked becomes
  allowed. The one deliberate limit is the quoted command word.

## Validation

- **Rendered configuration:** the source test above, and the existing stock
  cases unchanged.
- **Engine check, installed 2.5.1 engine text, every agent:** 5,985 distinct
  prefixed commands of asked or refused commands were allowed on `main` and
  are all asked or refused now (1,227 per Build agent, 573 in `general`, 252
  per builder); no verdict is less strict than on `main` over the prefix
  forms, the plain samples, the read fixture and 630 carriers; no refuse
  becomes an ask; no plain command changes; `plan` and `swarm` verdicts do
  not change. Of the prefixed forms of asked commands, 1,064 in Build are
  asked and 14 are refused: the 14 forms of `acli jira workitem search x`.
  Of the carriers, 92 change in each Build agent, 29 in `general` and 15 in
  each builder, all to a stricter verdict and none looser (a review
  measurement; the property holds for every command because `main`'s rules
  keep their relative order and only the ask twins ahead of them and the
  refuse twins after their rules are added). The 36-read fixture covers six
  agents — build, general, builder-openai, builder-vertex, plan and swarm;
  build-claude, build-gpt and build-rnd match build by engine measurement.
- **Stock permission engine:** all 348 cases in the file agree with the 2.5.1
  engine text; 32 of them fail on `main`. The cases run in the pinned runtime
  only where its core package and `bun` are selected; nothing in required CI
  selects them.
- **Affected suite:** `tests/test_opencode_control_plane.py`,
  `tests/test_native_helper_delegation.py`, `tests/test_dbsctr_lifecycle.py`
  and the stock file, with the three `bun`-dependent host cases deselected:
  110 passed, 7 skipped, 3 deselected.
- **Not exercised here:** the installed service picks the rules up at its next
  start; the paired rollout verifies it on both hosts.

## Limits

- **A quoted command word is allowed in the Build family.**
  `"git" push --force origin main` runs without a prompt. `general` and the
  builders also allow it; `plan` and `swarm` ask; the helper agents refuse.
  Rules that close it also refuse ordinary reads: `git log --grep commit -n 3`
  in the Build family, and `pytest tests/test_git_commit.py -q` in `general`
  and the builders.
- **The `rm` twin asks for two reads:** `git rm --cached x` and a command
  containing `rm` followed by a space, such as `echo confirm done`, in the
  Build family and `general`.
- **A read that carries an asked command's words is asked or allowed by its
  place.** `echo "rm -rf build"` is asked in Build where `main` allowed it;
  `wt list "rm -rf build"` stays allowed because the later `wt list` allow
  admits it, as on `main`.
- **In `general` and the builders the twin of `git *` refuses reads that
  quote the word:** `grep -rn "git push" docs/` and `echo "git push"` are
  refused where they were allowed.
- **Rewritten command words and inline interpreter code stay outside the
  rules.** `g\it push`, `$GIT push`, `eval` and `python -c` match no twin.
- **A remembered allow still wins** over a later rule. The planned permission
  cycle owns it.
- **Activation.** The rules take effect at the next service start.

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | required: the Part table at the top | Which blocks change, and which agents do not? |
| Interaction | required: the rule order below | In what order does a command meet the rules? |
| State | not_applicable: no stored state changes | - |
| Data/trust | required: the Behavior and Limits tables | What is refused or asked, and what stays allowed? |
| Schema | not_applicable: no new stored shape | - |
| Dependency/deployment | required: the Ordering row at the top and the Limits list | What waits for this slice, and where does it take effect? |
| Quantitative | required: the source-data table below | How many forms were open, and what does closing them cost? |

```mermaid
flowchart TD
    accTitle: How one command meets the rules
    accDescr: The engine parses the command and judges each simple command by itself. A rule matches the whole simple command and the last matching rule wins. Ask twins stand at the head of the global block, ahead of every refuse rule, so a prefix stays refused where a refuse rule matches and asks otherwise. Every refuse rule is followed directly by its own refuse twin.
    A[A command] --> B[Shell parser splits it into simple commands]
    B --> C{Each simple command}
    C --> D[Match the whole simple command against each rule in order]
    D --> E[The last matching rule wins]
    E --> F[Any deny refuses; else any ask asks; else allowed]
    D --> G[Ask twins stand ahead of every refuse rule]
    D --> H[A refuse rule is followed directly by its refuse twin]
```

**Text Equivalent.** The engine parses a command and judges each simple
command of a chain by itself. A rule matches one whole simple command; the
last matching rule wins. The 71 new ask twins stand at the head of the global
block, ahead of every refuse rule, so a prefix meets an ask or a refusal and a
later refuse rule always wins: a refusal is never turned into a prompt. The
six wildcard ask rules that `main` already had keep their original place,
after the allow rules they override for carriers. Every refuse rule is
followed directly by its own refuse twin. Owner: OpenCode control plane
maintainer. Change trigger: an agent rule, a new wrapper form or an engine
change in how a command is judged.

| Agent | Distinct prefixed commands allowed on `main` | Closed now | Existing stock cases changed | Committed 36-read fixture changed |
| --- | --- | --- | --- | --- |
| `build`, `build-claude`, `build-gpt`, `build-rnd` | 1,227 each | 1,227 each | 0 | 2 each: `git rm --cached x`, `echo confirm done` asked |
| `general` | 573 | 573 | 0 | 3: `echo confirm done` asked; `grep -rn "git push" docs/`, `echo "git push"` refused |
| `builder-openai`, `builder-vertex` | 252 each | 252 each | 0 | 2 each: `grep -rn "git push" docs/`, `echo "git push"` refused |
| `plan`, `swarm`, every helper agent | 0 | none needed | 0 | 0 |

**Text Equivalent.** Before the change, 5,985 distinct prefixed commands of
asked or refused commands took the default allow (6,209 when duplicate rule
rows are counted); all are closed, and none is less strict. No existing stock
case and no plain form changes. The 15 changed agent-read verdicts come from
four distinct commands: `git rm --cached x`, `echo confirm done`,
`grep -rn "git push" docs/` and `echo "git push"`; they are the accepted cost
in contract D5.

Canonical source: this page and the contract it implements. Change trigger: an
agent rule, a new wrapper form or a contract decision.
