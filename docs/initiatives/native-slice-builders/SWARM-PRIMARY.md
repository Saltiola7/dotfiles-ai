# Swarm primary and its Herdr home

**Discovery contract, awaiting operator acceptance.** Owner: OpenCode
control plane with DBSCTR Lifecycle. Profile:
`../../specs/opencode_control_plane/PROFILE.md`. Risk: `critical`. The slice
changes which primaries are selectable, retires a profile with a broad shell
permission and changes Plan's model route. This slice makes three things true
for ordinary `/discovery` and `/dbsctr`:

1. A `swarm` primary can be selected: thin, coordinating, and read-only on
   the relay.
2. The legacy `discovery-coordinator` profile is no longer offered to new
   selections, and no conversation is switched.
3. Each host has one Swarm home whose coordinator is opened once, by an
   explicit command, and then only restored.

It implements the
[Swarm primary and Herdr home contract](HANDOFF-RELAY.md#optional-swarm-primary-and-herdr-home)
and carries the amendments below.

## Decisions

The operator decided D1 to D7 in two interview rounds, D8 to D10 at the first Build review,
and D11 and D12 at the second, and D13 at the third.

| # | Decision |
| --- | --- |
| D1 | One cycle delivers the `swarm` profile, the retirement and both homes. |
| D2 | `swarm` is read-only on the relay, as Plan is. Only Build sends, so D5 of the [permission contract](WORKER-PERMISSION.md) is unchanged. |
| D3 | `discovery-coordinator` is retired from new selections and from the role lists. This cycle changes managed source only. An installed copy is left where it is; the paired Linux rollout removes it after checking what still binds it. |
| D4 | `swarm` uses Plan's model route and inherits the selected model. |
| D5 | `swarm` has Plan's permission set plus edits under `docs/**`, and no other shell allow. It cannot implement, register or launch. |
| D6 | `/swarm` is the explicit use of a home. It creates the home if it is absent and starts one `swarm` session in its pane. Nothing starts at installation, when Herdr starts, or from `/handoff-relay` used elsewhere. |
| D7 | Plan's route becomes GPT-6.3 Astra Max, `openai/gpt-6.3-astra` with variant `max`. `swarm` follows it. The Build and Build-Claude routes do not change. |
| D8 | Outside Plan's read set, `swarm` asks as Plan does. A relay send, a dispatch, a registration, `opencode run` and `swarm-home` are refused in any form. |
| D9 | Plan's read allows are fixed in this cycle. The relay contract already promises that Plan cannot send. |
| D10 | A read allow starts at the command. A read run by path or through a wrapper is refused in Plan and `swarm`. |
| D11 | The Build family follows. Its six wildcard-led allows start at the command, so a carried helper verb no longer skips an operator ask. |
| D12 | Plan and `swarm` refuse every redirection. An allowed read must not write anywhere. |
| D13 | The global block's two scan allows stand beside its default allow, and its `wt list` allow starts at the command, so a carried text takes the command's own verdict in every Build-family agent. |

## Amendments carried by this pass

**INT-010.** It names GPT-6.2 Astra Max for Plan. It is amended to
GPT-6.3 Astra Max for Plan and for `swarm`. The Build, worker and
Build-Claude routes in it are unchanged. The provider lists
`openai/gpt-6.3-astra` on the development host.

**The permission contract.** Two changes the operator chose earlier for
the next amendment:

1. Build asks before `opencode run`. The ask follows every allow of the
   same agent, so a dispatch command the helper runs is not asked about
   twice. Plan and General are unchanged.
2. The four ask patterns are spelled as the code has them, with no
   inner spaces, because the runtime matches the raw command text and
   a double space must not skip an ask. The new `opencode run` ask is
   spelled the same way.

**Plan's read allows.** The runtime takes the last rule that matches the
raw command text. Plan's read allows had a leading wildcard, so any
command carrying the text of a read was allowed without a prompt: a
refused `dbsctrctl` verb, `bash -c`, `eval`, `rm`, a `python3 -c`
one-liner. Found at the first Build review on the installed runtime,
2.5.1: 40 of 59 probe forms. Each read allow now starts at the command.
No read run by name changes. A read run by path, or through `env` or
`timeout`, is refused. The skills instruct sessions to call the helper
by name.

**Build's allows.** The same class let a Build-family agent skip an operator ask:
`git push "dbsctrctl begin"` was allowed where `git push` is asked, and
`rm -rf build "dbsctrctl start"` where `rm -rf build` is asked. Found at the
second Build review. Each of the six allows now starts at the command in
`build`, `build-rnd`, `build-gpt` and `build-claude`. A helper call by name,
by path through an interpreter, or through `env` or `timeout`, answers as
before. The helper by absolute path, through `env` or through `command`,
for `reconcile-target`, `phase-span`, `execution-benchmark` and
`execution-dag` is refused: the global rules and the two agent files
already refuse those forms, and `build` and `build-rnd` overrode that by
position.

**Redirections.** The runtime asks nothing about a redirection target, so
an allowed read wrote its output anywhere without a prompt in Plan and
`swarm`, whose edits are refused. Four trailing denies in each block
refuse every redirection. A redirected command is refused where it was
asked.

**The global scan allows.** The global block allows all, then asks and
denies by rules that start at the command. Three allows stood after
those, with a leading wildcard: the path forms of `incident-scan` and
`review-history`, and `wt list`. In every agent without a catch-all of
its own, each Build-family agent, a command carrying that text was
allowed: `git push --force origin main "/dbsctrctl review-history"`.
Found at the third Build review, after D11's rows had claimed the
opposite. The eight scan allow rules now stand beside the default allow,
and `wt list` starts at the command. On the installed engine, for all 18
agents: only the four Build agents change; the nine carriers are asked or
refused; `timeout 5 wt list` and a `wt list` by path are asked; every
plain form and every other agent answer as before. The three unanchored
global denies that stood before the `wt list` allow now follow it, so a
`wt list` carrier of a denied command stays denied rather than becoming an
ask.

**A prefix defeats a rule that starts at the command.** A bare assignment, or `nohup`, `exec` or `xargs`, in front of a command
leaves every rule unmatched that starts at the command or at a fixed
name, and the command falls to the global default allow:
`FOO=1 git push --force origin main` is allowed in the Build family, in
`general` and in the builders, where the plain command is refused. Plan
and `swarm` ask or refuse it.
Found at the third Build review. It predates this cycle and no row of
this contract claims otherwise. It is not changed here and gets its own
cycle.

## What was found

Read from the repository at `bbeb97cc` and from the development host:

- No `swarm` agent exists. The managed agent files are the Build family,
  `discovery-coordinator`, the discovery writers, the explore helpers,
  `reviewer-openai` and the scout helpers.
- `discovery-coordinator` is a primary of 52 lines. It allows edits under
  `docs/**` and every shell command but some `dbsctrctl` forms. That is
  the old unrestricted shell permission, which `swarm` must not copy.
- Eight files name it: `CHILD-WRITER-READINESS.md`, `HANDOFF-RELAY.md`,
  `MANIFEST.json`, one historical ticket, and four test files
  (`test_dbsctr_lifecycle.py`, `test_native_helper_delegation.py`,
  `test_native_opencode_permissions.py`, `test_opencode_control_plane.py`).
- None of the newest 192 sessions on the development host uses that agent.
  Older pages were not read. The rollout repeats that check before
  removing an installed copy.
- Herdr gives this repository workspaces, tabs and panes, and starts an
  agent in a pane under native controls. Two helpers already create tabs
  and restore panes. No Herdr home is tracked as static configuration.
- Plan's route is `openai/gpt-6.2-astra` with variant `max` in the managed
  template. Five files name the model routes: the template, the
  delegation handoff reference, and three test files.

## Behavior

| Given | When | Then |
| --- | --- | --- |
| The managed configuration is applied | The agent list is read | `swarm` is a primary. `discovery-coordinator` is not offered. No existing conversation changes agent. |
| A `swarm` session | It runs a relay send, a dispatch, a registration, `opencode run` or `swarm-home`, in any form | It is refused. It may edit `docs/**`. |
| A `swarm` session | It asks for any other shell command outside Plan's read set | It is asked, as Plan is. |
| A `swarm` session | It asks for a relay lookup | It is allowed, as Plan is. |
| A Plan or `swarm` session | It runs a read by name | It is allowed. |
| A Plan or `swarm` session | It runs the same read by path or through a wrapper, or any command that carries a read's text | It is refused, or asked where no rule names it. Never allowed without a prompt. |
| A Build-family agent | It runs an asked or refused command that carries the text of a helper verb the six allows or the two scan allows name | Asked or refused, as the command itself is. |
| A Build-family agent | It runs `wt list` through `timeout` or by path | Asked. |
| A Build-family agent | It runs a helper verb by name, by path through an interpreter, or through `env` or `timeout` | Allowed, as before. |
| A Plan or `swarm` session | It runs any command with a redirection, including an allowed read | Refused. |
| A host with Herdr and no Swarm home | The operator runs `/swarm` | The home is created with one Coordinator tab and pane, and one `swarm` session starts in it, bound to that service, operator, role, pane and directory. |
| A host with a Swarm home | The operator runs `/swarm` again | No second session or pane. The live one is reused, or its exact earlier session is reattached. |
| A home whose label is ambiguous, or whose occupant is unexpected, or whose service is unavailable | `/swarm` runs | It holds and reports the gap. It injects no input, steals no focus and creates no identity. |
| The managed configuration, any agent | The Plan and `swarm` routes are read | Both are `openai/gpt-6.3-astra` with variant `max`. Build and Build-Claude are as before. |

## Parts

| Part | Owner | Change |
| --- | --- | --- |
| Agent definitions | OpenCode control plane | Add `swarm`. Retire `discovery-coordinator` from selections and role lists. |
| Managed template | OpenCode control plane | The `swarm` rules, the Plan route, read allows that start at the command in Plan, `swarm` and the Build family, the redirection refusals in Plan and `swarm`, and the `opencode run` ask for the Build family. |
| `/swarm` command | OpenCode control plane with Dotfiles AI distribution | Create the home, start one session, reuse or reattach, hold on a gap. |
| Discovery skill and role guidance | DBSCTR Lifecycle | Name `swarm` where the legacy profile was named. Update the readiness link. |
| Tests | Each part | Rendered configuration, stock permission engine where selected, command behavior against Herdr doubles, and the model routes. |

## Validation

- **Rendered configuration:** the `swarm` rules and their order, that no
  allow in Plan or `swarm` starts with a wildcard, the absence of the
  legacy profile from selections, the Plan and `swarm` routes, and the
  `opencode run` ask after every allow of its agent.
- **Stock permission engine:** `swarm` against Plan's set, a `docs/**`
  edit and a refused edit elsewhere, a refused shell command and a
  refused send; the carried, wrapped and interpreter forms refused for
  Plan and `swarm`; Build asked before `opencode run` with the spacing
  variants. They run only where the pinned core package is selected.
  Nothing in required CI selects it, so they are not qualification
  evidence there. Their verdicts were checked against the installed
  runtime's own code in review.
- **Command, against Herdr and service doubles:** an absent home, a home
  with a live coordinator, a coordinator reattached through the restore
  owner, a lost acknowledgement, a slow Herdr call, a concurrent open,
  and that a second run creates nothing. The tests hold on 38 of the 39
  reasons the helper names. The last, `herdr_absent` as a hold, cannot
  follow the presence check, which answers `references` or
  `no_coordinator`.
- **Retirement:** a session bound to the legacy agent is not switched, and
  an installed copy is not removed by this cycle.
- **Not exercised here:** opening a real home on either host, and removal
  of an installed legacy copy. Both belong to the paired Linux rollout.

## Risks

- **Build refuses some wrapped helper calls.** The helper by absolute path,
  through `env` or through `command`, for four verbs is refused in every
  Build-family agent, as the global rules already asked. A session that
  used one of those forms calls the verb by name.
- **A prefix still defeats an anchored rule.** A bare assignment, or `nohup`, `exec` or `xargs`, in front of a command leaves every rule unmatched that starts at the command or at a fixed name, and the command falls to the global default allow: `FOO=1 git push --force origin main` is allowed in the Build family, in `general` and in the builders, where the plain command is refused. Plan and `swarm` ask or refuse it.
  Not changed by that cycle. The [command prefix guard](COMMAND-PREFIX-GUARD.md)
  closes the forms it names.
- **A redirected command is refused in Plan and `swarm`.** `git diff > patch`
  and `ls 2>/dev/null` are refused where they were asked.
- **A read run by path is refused.** Every Plan conversation that ran the
  helper by path, or through `env` or `timeout`, is refused at the next
  service start and must call it by name. The operator chose it over a
  refusal list, which cannot cover interpreters, double spaces or verbs
  not yet written.
- **A changed Plan route.** Every Plan conversation moves to a new model at
  the next service start. The operator chose it; the previous model stays
  selectable by name.
- **A home that cannot be verified in source.** The open-once and restore
  rules are proven with doubles here and on the hosts in the rollout.
- **An installed legacy copy outlives its selection.** A session that still
  binds it keeps its agent until the rollout removes the copy.
- **The `opencode run` ask.** Build is asked for a direct `opencode run`.
  A helper's dispatch is asked about once, at its own command.

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | required: the Parts table | Which context owns each change? |
| Interaction | required: the `/swarm` sequence, once | What does one run create, reuse or hold? |
| State | required: the Behavior table | When is a home opened, reused or held? |
| Data/trust | required: the permission rows | What may `swarm` do, and what is it refused? |
| Schema | not_applicable: no new stored shape | - |
| Dependency/deployment | required: the rollout boundary under Validation | What is proven here, and what waits for the rollout? |
| Quantitative | not_applicable: no measured claim | - |

**Text Equivalent.** `swarm` is a thin primary with Plan's permissions and
route plus document edits. `/swarm` opens each host's coordinator once and
only restores it afterwards. The legacy profile leaves new selections and
keeps its installed copies until the rollout checks them. Owner: OpenCode
control plane maintainer with the distribution owner. Change trigger: an
agent rule, the `/swarm` command, a model route or a contract decision.
