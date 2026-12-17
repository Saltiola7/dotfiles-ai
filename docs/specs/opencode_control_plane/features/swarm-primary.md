# Swarm primary and its Herdr home

**SOURCE IMPLEMENTED; a real home on either host is exercised by the paired
Linux rollout.**

Implements the
[Swarm primary contract](../../../initiatives/native-slice-builders/SWARM-PRIMARY.md).
Owner: OpenCode control plane maintainer with the Dotfiles AI distribution
owner. Risk: critical. Context:
[OpenCode control plane](../README.md), with
[Dotfiles AI distribution](../../dotfiles_ai_distribution/README.md) for the
home. Module: none of the language modules; the change is managed
configuration, one shell-backed helper and their tests.

| Part | Decision | Where |
| --- | --- | --- |
| `swarm` primary | A selectable primary with Plan's shell rules and edits under `docs/**`. It cannot implement, register, launch or send. | Managed template, beside `plan` |
| Model route | Plan and `swarm` use `openai/gpt-6.3-astra` with variant `max`. Build and Build-Claude are unchanged. | Managed template |
| `opencode run` | Build, `build-rnd`, `build-gpt` and `build-claude` ask before `opencode run`, after every allow of the same agent. | Managed template |
| Legacy profile | `discovery-coordinator` leaves managed source. New selections cannot pick it. An installed copy stays where it is. | Agent source, ignore rules |
| `/swarm` command | A thin command over the helper. It is the only thing that opens a home. | OpenCode command source |
| Home helper | Find the home; create it, reuse it, reattach it or hold. Start at most one session and verify its binding. | `dot_local/bin` |

## Behavior

| Given | When | Then |
| --- | --- | --- |
| The managed configuration is applied | The agent list is read | `swarm` is a primary. `discovery-coordinator` is not offered. No existing conversation changes agent. |
| A `swarm` session | It asks for a command in Plan's set | Allowed, refused or asked exactly as Plan is. |
| A `swarm` session | It edits a file under `docs/**` | Allowed. Any other edit is refused. |
| A `swarm` session | It runs `dbsctrctl session-relay send` | Refused. Only Build sends. |
| Any Build-family agent | It runs `opencode run`, with any spacing between the two words | Asked. |
| Any Build-family agent | It runs a dispatch command through the helper | Asked once, at that command. |
| A host with Herdr and no Swarm home | The operator runs `/swarm` | The home is created with one Coordinator tab and pane. One `swarm` session starts in it, bound to that service, operator, role, pane and directory, and the binding is read back. |
| A host with a live coordinator | The operator runs `/swarm` | Nothing is created. The live pane is reused. |
| A host whose coordinator session ended and is restorable | The operator runs `/swarm` | That exact session is reattached. No new prompt and no idle turn. |
| A home with an ambiguous label, an unexpected occupant, a missing identity or an unavailable service | The operator runs `/swarm` | Held, and the gap reported. No input is injected, no focus moved, no identity created or borrowed. |
| Any host | Herdr is absent | `/swarm` reports the permitted native references of any existing coordinator session privately, and starts nothing. |
| Installation, Herdr starting, or `/handoff-relay` used elsewhere | Any of them happens | No coordinator starts. |

## Interfaces

- **`swarm` agent.** One entry in the managed template's agent object: the
  Plan model variable, variant `max`, `edit` with `docs/**` allowed and all
  else denied, and a shell rule block equal to Plan's. A test fails if the
  two blocks diverge.
- **Model route.** The Plan model variable becomes `openai/gpt-6.3-astra`.
  Every place that used it follows, and nothing else changes.
- **`opencode run` ask.** One rule per Build-family agent, spelled so that
  spacing cannot skip it, placed after that agent's allows.
- **Legacy profile.** The managed agent file is removed from source and the
  installed path is ignored, so an apply leaves an existing copy in place
  and a fresh host never receives one. The role lists, the readiness link and
  the tests that named it are updated together.
- **`/swarm` command.** An OpenCode command that runs the home helper once
  with `open` and reports its result. It grants nothing.
- **Home helper.** `swarm-home open` with subcommands `open` and `status`.
  It talks to Herdr and to the OpenCode service through the existing
  native reader. It writes a small record of the home under the operator's
  state directory: host, space, tab, pane, session ID and service identity.
  `status` reads it and the live state, and changes nothing.

## Contracts

- **One session per home.** A second run never starts a session while the
  record names one that is live or restorable. A lost acknowledgement is
  reconciled by reading the pane and the session before anything starts.
- **Binding is verified before success.** Service identity, operator, role,
  pane and directory are read back. A mismatch is a gap, not a success.
- **No side effects without explicit use.** Installation, apply, Herdr
  starting and other commands never open a home.
- **Retirement is source-only.** This cycle removes no installed file. The
  paired rollout decides when an installed legacy copy is removed.
- **Rollback.** Revert the slice's commits. A home already opened keeps its
  session; the helper's record is inert once the helper is gone.
- **Security.** The helper holds no credential. It refuses a pane whose
  occupant is not the session it recorded, and never sends keys.

## Validation

- **Rendered configuration:** the `swarm` entry and its order; the equality
  of its shell rules with Plan's; the Plan and `swarm` routes; the
  `opencode run` ask after each Build-family agent's allows; the absence of
  the legacy profile from selections; the ignore rule for its installed path.
- **Stock permission engine:** `swarm` against a Plan-allowed lookup, a
  Plan-denied command, a `docs/**` edit, a refused edit elsewhere and a
  refused send; each Build-family agent asked before `opencode run` with the
  spacing variants; the legacy profile refused. They run only where the
  pinned core package is selected.
- **Home helper, against Herdr and service doubles:** an absent home, a live
  coordinator, a restorable coordinator, each held case, Herdr absent, a
  second run creating nothing, and a lost acknowledgement.
- **Retirement:** a fixture root with an installed legacy copy keeps it across
  an apply of the new source; a fresh root receives none.
- **Not exercised here:** opening a real home, and removing an installed
  legacy copy. Both belong to the paired Linux rollout.

## Limits

- **The model changes for every Plan conversation** at the next service
  start. The previous model stays selectable by name.
- **`swarm` cannot delegate writing.** It holds Plan's helper rules and no
  discovery-writer rule. Coordinating means preparing documents and handing
  them to a session that may act.
- **A home needs Herdr.** Without it the command reports references only.
- **An installed legacy copy outlives its selection** until the rollout
  removes it, after checking which sessions bind it.
- **One record per host.** The helper keeps one home record per operator and
  host. Two operators on one host have two records and two homes.
- **Verification of a binding is a read-back.** It proves what the service
  reports, not who typed the command.

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | required: the Parts table | Which context owns each change? |
| Interaction | required: the `/swarm` sequence below | What may one run create, reuse, reattach or hold? |
| State | required: the home transition table below | When is a home opened, reused, reattached or held? |
| Data/trust | required: the permission table below | What may `swarm` do, and what is it refused? |
| Schema | not_applicable: the home record has six named fields, listed under Interfaces | - |
| Dependency/deployment | required: the rollout boundary under Validation | What is proven here, and what waits for the rollout? |
| Quantitative | not_applicable: no measured claim | - |

```mermaid
sequenceDiagram
    accTitle: One run of /swarm
    accDescr: The operator runs /swarm. The helper looks for the home. An absent home is created and one swarm session starts. A live coordinator is reused. A restorable one is reattached. Anything unclear is held and reported.
    actor O as Operator
    participant C as /swarm command
    participant H as swarm-home helper
    participant D as Herdr
    participant S as OpenCode service
    O->>C: /swarm
    C->>H: open
    H->>D: find the Swarm home and its Coordinator pane
    alt home absent
        H->>D: create space, tab and pane
        H->>D: start one agent of kind opencode with agent swarm
        D->>S: start session
        H->>S: read back service, operator, role, pane and directory
        H-->>O: one verified coordinator
    else coordinator live
        H->>D: reuse the live pane
        H-->>O: the same coordinator
    else coordinator restorable
        H->>S: reattach the exact earlier session
        H-->>O: the same session
    else label, occupant, identity or service unclear
        H-->>O: held, with the gap
    end
```

**Text Equivalent.** One run of `/swarm` finds the home. An absent home is
created and one `swarm` session starts in it; the helper reads the binding
back before it reports success. A live coordinator is reused, a restorable
one is reattached as the same session. A gap holds and reports. At most one
session starts per home.

| Home state | Event | Guard | Next state |
| --- | --- | --- | --- |
| Absent | `/swarm` | Herdr present, service available | Opened, one bound session |
| Absent | `/swarm` | Herdr absent | Absent, references reported |
| Opened | `/swarm` | Recorded session live | Opened, nothing created |
| Opened | Session ends, restorable | - | Restorable |
| Opened or Restorable | `/swarm` | Label ambiguous, occupant unexpected, identity missing or service unavailable | Unchanged, gap reported |
| Restorable | `/swarm` | Exact session reattaches | Opened, same session |

**Text Equivalent.** A home is Absent, Opened or Restorable. Only `/swarm`
with Herdr and a live service opens it. A later run reuses or reattaches; a
gap leaves the state unchanged.

| Request by `swarm` | Result |
| --- | --- |
| Command in Plan's set | As Plan: allowed, asked or refused |
| Edit under `docs/**` | Allowed |
| Any other edit | Refused |
| `dbsctrctl session-relay send` | Refused |
| Helper or worker dispatch | Refused |

**Text Equivalent.** `swarm` has Plan's shell answers, may edit documents,
and is refused every send and every dispatch.

Canonical source: this page and the contract it implements. Change trigger:
an agent rule, the `/swarm` command, a model route or a contract decision.
