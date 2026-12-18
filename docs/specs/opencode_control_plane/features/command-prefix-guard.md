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
| Twins | Every rule that starts at the command and asks or refuses is followed directly by a rule with the same effect and a leading wildcard, so a prefixed form of the command takes the command's own verdict. | Managed template: the global block, `general`, `plan` and `swarm`; the two builder markdown agents |
| Scope | One or more assignments; a wrapper program (`nohup`, `exec`, `xargs`, `nice`, `time`, `timeout`, `env`, `command`, `setsid`) or a chain of them; the command's words copied inside `bash -c "…"`; a path-qualified command word. | The template and the builder agents |
| Residual | A quoted command word, such as `"git" push --force origin main`, stays allowed in the Build family. | Limits |
| Ordering | `linux-worker-rollout` depends on this slice. | Contract D4 |

## Behavior

| Given | When | Then |
| --- | --- | --- |
| An agent without a catch-all, and a rule that asks for a command | It runs the command after one or more assignments | Asked |
| The same | After a wrapper program, or a chain of wrappers and assignments | Asked |
| The same | With the command's words copied inside `bash -c "…"` | Asked |
| The same | With a path-qualified command word | Asked |
| An agent without a catch-all, and a rule that refuses a command | It runs the command in any form above | Refused |
| The same | The command word is quoted: `"git" push --force origin main` | Allowed; stated residual |
| An allowed command that carries no asked or refused command, such as `FOO=1 git status` | Run plain, or after a prefix | Allowed, as before |
| A builder | It runs a command it allows today, such as `nohup rm -rf build` | Allowed; only the forms of what it already refuses change |
| `plan` or `swarm` | It runs any form above | As today; none of their verdicts changes |
| Any agent | It runs a chain, a subshell or a substitution: `echo hi && git push --force origin main` | The inner command's own verdict, as today |

## Interfaces

- **Global block.** 115 rules start at the command and ask or refuse; each is
  followed directly by its twin `"*" + rule` with the same effect. Six already
  had a wildcard-led twin; it now stands directly after its rule. A source
  test pins the place and the counts: 115 in the global block, 5 in `general`,
  32 in `plan`, 32 in `swarm`.
- **`general`.** Its own `git *`, `gh *`, `chezmoi apply*`, `dvc push*` and
  `npm publish*` gain their twins after them. `git rev-parse origin/main` stays
  allowed; `FOO=1 git rev-parse origin/main` is refused.
- **Builders.** Each builder markdown block opens with `*: allow` and holds 55
  anchored refuses of its own; each gains its twin after it. The global block
  cannot reach a builder, whose catch-all allow follows it. The source test
  reads both markdown files.
- **`plan` and `swarm`.** Their own anchored refuses gain twins after them as
  D2 says. Verdicts do not change, because both already ask or refuse whatever
  no rule matches.
- **Stock cases.** `tests/test_native_opencode_permissions.py` gains 30 cases
  across Build, `general`, the two builders, `plan` and `swarm`.

## Contracts

- **The command's own verdict.** A prefixed form of an asked command is asked;
  of a refused command, refused; of an allowed command that carries no asked
  or refused command, allowed as before.
- **A twin never moves past a later rule.** `general`'s `git rev-parse
  origin/main` allow still wins over the twin of `git *`, directly after it.
- **Builders keep their narrow policy.** Only their own refuses gain twins; a
  plain command they allow today keeps its verdict.
- **Rollback.** Revert the slice's commit; the rules return to their previous
  form. The rollback needs no data migration.
- **Security.** The change adds refusals and asks only; nothing that was
  refused becomes allowed. The one deliberate limit is the quoted command
  word.

## Validation

- **Rendered configuration:** the source test above, and the existing stock
  cases unchanged.
- **Stock permission engine:** the 30 new cases are judged only where the
  pinned core package and `bun` are selected; nothing in required CI selects
  them. All 129 cases in the file were checked against the installed runtime's
  own engine text, 2.5.1, during the cycle, and 6,209 of 6,209 prefixed forms
  of asked or refused commands took the plain verdict in the exposed agents.
- **Affected suite:** `tests/test_opencode_control_plane.py`,
  `tests/test_native_helper_delegation.py`, `tests/test_dbsctr_lifecycle.py`
  and the stock file, with the three `bun`-dependent host cases deselected.
- **Not exercised here:** the installed service picks the rules up at its next
  start; the paired rollout verifies it on both hosts.

## Limits

- **A quoted command word is allowed in the Build family.**
  `"git" push --force origin main` runs without a prompt. Plan and `swarm`
  ask or refuse it. Rules that close it also refuse ordinary reads:
  `git log --grep commit -n 3` in the Build family, and
  `pytest tests/test_git_commit.py -q` in `general` and the builders.
- **The `rm` twin asks for two reads:** `git rm --cached x` and a command
  containing `rm` followed by a space, such as `echo confirm done`, in the
  Build family and `general`.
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
| Boundary | required: the Parts table | Which blocks change, and which agents do not? |
| Interaction | required: the rule order below | In what order does a command meet the rules? |
| State | not_applicable: no stored state changes | - |
| Data/trust | required: the Behavior and Limits tables | What is refused or asked, and what stays allowed? |
| Schema | not_applicable: no new stored shape | - |
| Dependency/deployment | required: the Limits table and D4 | What waits for this slice, and where does it take effect? |
| Quantitative | required: the source-data table below | How many forms were open, and what does closing them cost? |

```mermaid
flowchart TD
    accTitle: How one command meets the rules
    accDescr: The engine parses the command and judges each simple command by itself. A rule must match the whole simple command. The last matching rule wins. A twin follows each anchored ask or refuse rule, so a prefixed form meets the twin after every earlier rule.
    A[A command] --> B[Shell parser splits it into simple commands]
    B --> C{Each simple command}
    C --> D[Match the whole simple command against each rule in order]
    D --> E[The last matching rule wins]
    E --> F[Any deny refuses; else any ask asks; else allowed]
    D --> G[An anchored ask or refuse is followed directly by its wildcard twin]
```

**Text Equivalent.** The engine parses a command and judges each simple
command of a chain by itself. A rule matches one whole simple command; the
last matching rule wins. A twin follows every rule that starts at the command
and asks or refuses, so a prefix before the command word meets the twin and
takes the command's own verdict. Owner: OpenCode control plane maintainer.
Change trigger: an agent rule, a new wrapper form, or an engine change in how
a command is judged.

| Agent | Forms of asked or refused commands allowed before | Closed | Stock cases changed | Reads changed of 36 |
| --- | --- | --- | --- | --- |
| `build`, `build-claude`, `build-gpt`, `build-rnd` | 1,227 each | 1,227 each | 0 | 2: `git rm --cached x`, `echo confirm done` asked |
| `general` | 629 | 629 | 0 | 3: `echo confirm done` asked; `grep -rn "git push" docs/` and `echo "git push"` refused |
| `builder-openai`, `builder-vertex` | 336 each | 336 each | 0 | 2 each: `grep -rn "git push" docs/`, `echo "git push"` refused |
| `plan`, `swarm`, every helper agent | 0 | none needed | 0 | 0 |

**Text Equivalent.** Before the change, 6,209 forms of asked or refused
commands took the default allow; all are closed. No existing stock case and
no plain form changes. The seven changed reads are the accepted cost in the
contract (D5).

Canonical source: this page and the contract it implements. Change trigger: an
agent rule, a new wrapper form or a contract decision.
