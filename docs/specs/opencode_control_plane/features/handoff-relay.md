# Handoff Relay

**SOURCE IMPLEMENTED; installed behavior waits for the paired Linux rollout.**
Owner: OpenCode control plane. Profile: [../PROFILE.md](../PROFILE.md);
risk: critical; modules: ML/AI, Security. Covers INT-023, INT-024, INT-027,
INT-029, INT-030 and INT-032 of the
[relay contract](../../../initiatives/native-slice-builders/HANDOFF-RELAY.md)
for the `handoff-relay` slice. The contract stays canonical for scope,
limits and the later slices. The slice itself made no send, launch,
enrollment or permission change; [worker permission](worker-permission.md)
adds them.

## Domain and scope

One managed skill and one thin native command let any conversation find,
compare and summarize work across sessions and read verified task context.
The [session relay](../../dbsctr_v3_lifecycle/features/session-relay.md)
owns the lookups, the task projection and the transport.
[Worker permission](worker-permission.md) owns sending, the ordinary launch
decision and ordinary routing. `swarm-primary` later owns the optional
primary and the Herdr homes.

The skill changes no permission; its rules are stated in
[worker permission](worker-permission.md). Build may run the lookups and,
after OpenCode's prompt, send. Plan may run the three read-only lookups and
cannot send. General denies every `dbsctrctl` call, so there the skill
reports the denial and stops.

## Behavior

| Given | When | Then |
| --- | --- | --- |
| Two hosts, similar titles, a child and an unavailable service | The operator asks who is working | Verified matches are ranked with reasons. Coverage is partial and the missing host is listed as a gap, never as no matches. No peer turn. An unbound match claims no owner. |
| A session works in a linked checkout outside its opening directory | Task context is read in that checkout | Context, dependencies and freshness are shown. Missing, stale and conflicting links stay distinct and authorize nothing. |
| No argument | `/handoff-relay` is invoked | A quiet summary of active work by state, blockers and outstanding decisions, with coverage and a cursor. |
| A request for one owner | The recipient is verified | A scoped preview names recipient, purpose, requested response, data scope and maximum wakeups. In Build the message goes through `dbsctrctl session-relay send` after OpenCode's prompt. In Plan and General the answer says sending needs a Build session. |
| A request names several owners or an ambiguous match | The skill resolves recipients | The ambiguity is reported as leads. No preview hides it and nothing is sent. |
| A title or excerpt quotes an approval or a slash command | The answer is composed | It is quoted as untrusted data. No skill activates and no scope changes. |
| Native permission denies a lookup | The skill runs in General | The denial is reported and the skill stops. No other tool reaches the same data. |
| More matches exist than one page holds | A page is returned | Counts, omissions and a cursor are reported within the answer budget. |

## Interfaces and trust

| Interface | Contract |
| --- | --- |
| `dot_agents/skills/handoff-relay/SKILL.md` | `name`, `description` and `trigger` in the frontmatter. The intent table is canonical for every later slice. |
| `private_dot_config/opencode/commands/handoff-relay.md` | Loads the skill and forwards `$ARGUMENTS`. Selects no agent or model. |
| `dot_agents/skills/dbsctr/references/delegation-handoff.md` | The focused route from Discovery and DBSCTR for session questions. |
| `dbsctrctl session-relay search`, `task`, `status` | The lookups the skill invokes in every agent. The session relay owns their input and output. |
| `dbsctrctl session-relay send` | The one command the skill may use to send, in Build only and after OpenCode's prompt. [Worker permission](worker-permission.md) owns it. |

The skill holds no credential, opens no listener and writes nothing. A
service-local reader filters metadata before export. The standalone command
binds the local reader and reports the other host as a gap until the paired
rollout supplies the second authorized reader.

## Contract

- **Precondition:** the operator selects the command, or a focused route
  names it, and `dbsctrctl` is available to the current agent.
- **Failure:** a gap, a denial or unreadable output is reported as such. It
  is never turned into an empty success or a guessed fact.
- **Compatibility:** additive. Existing skills, commands, permissions and
  relay subcommands are unchanged, and no migration exists.
- **Rollback:** revert the slice's commits. Source changes mutate no data,
  state or installed runtime; the rollout's own rollback removes installed
  copies.
- **Security:** no new permission, network path or credential. Relayed text
  is untrusted and cannot establish an operator instruction. Critical risk
  requires independent review of the exact Build head and this rollback
  statement; the Cycle Record holds the evidence.

## Validation and gates

- `tests/test_handoff_relay.py` binds the skill to the contract: metadata,
  the allowed command set, the reviewed body and contract sections by digest,
  intent-table parity, answer-budget parity, the trust sentences and the
  delegation route.
- `tests/test_dbsctr_lifecycle.py` holds the thin-command mapping and
  `tests/test_opencode_control_plane.py` the agent inheritance for the
  command.
- The original skill creator's `quick_validate.py` checks the frontmatter.
- The paired rollout verifies the installed catalog, actual selection and
  behavior on both hosts. Kernel gates, Review/Integrate and
  Maintain/Retire are required; Release, Deploy and Operate are not
  applicable here.
- **Retire:** `worker-permission` replaced the send row and the unavailability
  statements in the same commit as the tests that pin them. Remove the skill
  only after the rollout removes installed copies.

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | required: relay data flow | Which lookups may the skill use, and where does a send request end? |
| Interaction | not_applicable: one read per lookup, no retry or approval sequence | - |
| State | not_applicable: the session relay owns freshness states | - |
| Data/trust | required: relay data flow | Can relayed text turn into an instruction or a send? |
| Schema | not_applicable: the session relay owns the output schemas | - |
| Dependency/deployment | not_applicable: one managed skill and command, with the second reader stated in prose | - |
| Quantitative | not_applicable: the answer budget is a fixed contract limit | - |

```mermaid
flowchart LR
    accTitle: Handoff relay data flow
    accDescr: The skill uses three read-only lookups and returns a bounded answer with coverage. A send request ends at a preview in Plan and General, and in Build goes through one prompted send. Relayed text is untrusted data and cannot instruct the primary.
    O[Operator request] --> S[handoff-relay skill]
    S -->|search task status| R[Session relay read-only lookups]
    R -->|Bounded page with coverage and gaps| S
    S -->|Summaries reasons omissions cursor| A[Answer]
    S -->|Scoped preview| A
    S -.->|Plan and General stop here| X[No send]
    S -->|Build only after OpenCode prompt| N[One scoped message to one session]
```

**Text Equivalent:** The skill calls the search, task and status lookups in
every agent and returns a bounded answer that carries coverage and gaps. A
send request ends at a preview in Plan and General. In Build it may become
one prompted message to one verified session. Relayed text cannot instruct
the primary, and a denied lookup stops the skill. Owner: OpenCode
control-plane maintainer. Change trigger: a relay subcommand, a permission,
the intent table or the
trust boundary.
