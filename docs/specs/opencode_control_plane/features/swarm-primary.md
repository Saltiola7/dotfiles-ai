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
| `swarm` primary | A selectable primary with Plan's shell rules in Plan's order, two more refusals, and edits under `docs/**`. It cannot send, dispatch, register or run a session. | Managed template, beside `plan` |
| Read allows | In Plan and `swarm` a read allow starts at the command. A read run by name is allowed; the same read by path or through a wrapper, and any command carrying a read's text, is refused. | Managed template |
| Model route | Plan and `swarm` use `openai/gpt-6.3-astra` with variant `max`. Build and Build-Claude are unchanged. | Managed template |
| `opencode run` | Build, `build-rnd`, `build-gpt` and `build-claude` ask before `opencode run`, after every allow of the same agent. `swarm` refuses it. | Managed template |
| Legacy profile | `discovery-coordinator` leaves managed source. New selections cannot pick it. An installed copy stays where it is. | Agent source, ignore rules |
| `/swarm` command | A thin command over the helper. It is the only thing that opens a home. | OpenCode command source |
| Home helper | Find the home, create it once, start one named launch, reuse it, reattach it through the restore owner, or hold. Read the binding back before any success. | `dot_local/bin` |

## Behavior

| Given | When | Then |
| --- | --- | --- |
| The managed configuration is applied | The agent list is read | `swarm` is a primary. `discovery-coordinator` is not offered. No existing conversation changes agent. |
| A Plan or `swarm` session | It runs a read by name, such as `dbsctrctl status --json` or `wt list` | Allowed. |
| A Plan or `swarm` session | It runs a read by path, or through `env` or `timeout`, or any command that carries a read's text: a refused verb, `bash -c`, `eval`, `rm`, `make` | Refused. |
| A `swarm` session | It runs a relay send, a dispatch, a registration, `opencode run` or `swarm-home`, plain, carried or wrapped | Refused. |
| A `swarm` session | It asks for any other shell command | Asked, as Plan is. |
| A `swarm` session | It edits a file under `docs/**` | Allowed. Any other edit is refused. |
| Any Build-family agent | It runs `opencode run`, with any spacing between the two words | Asked. |
| A host with Herdr and no Swarm home | The operator runs `/swarm` | The home is created without taking focus, with one Coordinator tab and pane. One `swarm` session starts in it. The binding is read back: service identity, operator, role, pane and directory. |
| A host with a live coordinator | The operator runs `/swarm` | Nothing is created or started. The live coordinator is reused and its binding is read again. |
| A host whose coordinator session has ended | The operator runs `/swarm` | That exact session is reattached by the host's restore owner. Nothing else is restored. |
| A launch whose acknowledgement is lost | The operator runs `/swarm` | The launch is found by the name it was given before anything started. No second session starts. |
| Two opens at once | Both run | One holds with `home_busy`. The other opens once. |
| A home with an ambiguous label, an unexpected occupant, a missing or changed identity, or an unavailable service | The operator runs `/swarm` | Held, with the reason. No input is injected, no focus moved, no identity created or borrowed. |
| Herdr is absent | The operator runs `/swarm` | The recorded session reference is reported, or that there is no coordinator. Nothing starts. |
| Installation, Herdr starting, or `/handoff-relay` used elsewhere | Any of them happens | No coordinator starts. |

## Interfaces

- **`swarm` agent.** One entry in the managed template's agent object: the
  Plan model variable, variant `max`, `edit` with all denied and then
  `docs/**` allowed, and a shell rule block equal to Plan's, in Plan's order,
  followed by `*opencode*run*` and `*swarm-home*` denied. Two tests pin the
  order: the deny-all precedes the document edit, and the two refusals follow
  everything Plan has.
- **Read allows.** Ten rules in Plan and in `swarm` lost their leading
  wildcard: nine `dbsctrctl` reads and `wt list`. A test fails if any allow in
  Plan or `swarm` starts with a wildcard.
- **Model route.** The Plan model variable becomes `openai/gpt-6.3-astra`.
- **`opencode run` ask.** One rule per Build-family agent, spelled so that
  spacing cannot skip it, placed after that agent's allows.
- **Legacy profile.** The managed agent file is removed from source and the
  installed path is ignored, so an apply leaves an existing copy in place
  and a fresh host never receives one.
- **`/swarm` command.** It runs `swarm-home open` once, with the operator's
  directory argument if there is one, and reports the JSON result. It grants
  nothing.
- **Home helper.** `swarm-home open [DIRECTORY]`; the directory defaults to
  the invoking session's. It talks to Herdr through `HERDR_BIN`. It holds one
  lock per host, so two opens cannot both start. Its record is written before
  each step that cannot be taken back and names the host, the home, the tab,
  the pane, the directory, the launch name, the session and the service
  identity. A launch is started under Herdr's native controls with a name no
  other launch has, and that name is on record first. The binding is read by
  the relay's own service-local reader. A reattachment hands the restore
  owner one entry in the owner's manifest format, under the owner's lock,
  and the owner performs the paced start.

## Contracts

- **One session per home.** A second run never starts a session while the
  record names one that is live or restorable. Only a launch carrying this
  home's own name is adopted after a lost acknowledgement.
- **Binding is verified before success.** Service identity, operator, role,
  pane and directory are read back. A mismatch is a gap with its reason, not
  a success.
- **No side effects without explicit use.** Installation, apply, Herdr
  starting and other commands never open a home.
- **Nothing is renamed outside this home.** A home the helper did not open is
  held. Only the first tab of a home the helper created is named.
- **Retirement is source-only.** This cycle removes no installed file. The
  paired rollout decides when an installed legacy copy is removed.
- **Rollback.** Revert the slice's commits. A home already opened keeps its
  session; the record is inert once the helper is gone. Plan's reads by path
  are allowed again.
- **Security.** The helper holds no credential: the relay's reader owns the
  service credential. The helper never sends keys and passes `--no-focus` to
  each Herdr create.

## Validation

- **Rendered configuration:** the `swarm` entry and its order against Plan's;
  no allow in Plan or `swarm` starting with a wildcard; the Plan and `swarm`
  routes; the `opencode run` ask after each Build-family agent's allows; the
  absence of the legacy profile from selections; the ignore rule for its
  installed path.
- **Stock permission engine:** reads, refused commands, the carried, wrapped
  and interpreter forms, the document edit and other edits. The cases run
  only where the pinned core package and `bun` are selected. Nothing in
  required CI selects them, so they are not qualification evidence there.
  All 81 cases in the file were checked against the installed runtime's own
  engine text, 2.5.1, in review; the file pins 2.0.21.
- **Home helper, against a fake Herdr, a fake service reader and the real
  restore owner:** an absent home, reuse, a reattachment, a lost
  acknowledgement, a refused reattachment, each held case, a slow Herdr call,
  a concurrent open, and that a second run creates nothing.
- **Retirement:** a fixture root with an installed legacy copy keeps it across
  an apply of the new source; a fresh root receives none.
- **Not exercised here:** opening a real home, and removing an installed
  legacy copy. Both belong to the paired Linux rollout.

## Limits

- **The model changes for every Plan conversation** at the next service
  start. The previous model stays selectable by name.
- **A read run by path is refused.** A session that ran the helper by path,
  or through `env` or `timeout`, must call it by name. The skills already
  say so.
- **The runtime does not judge redirection targets.** An allowed read can
  write its own output anywhere, as any allowed command can.
- **The `opencode run` refusals over-match.** `git commit -m 'opencode run'`
  is asked in Build and refused in `swarm`.
- **A remembered allow still wins** over a later rule, so a remembered
  `opencode *` allow lets `opencode run` through in Build. The planned
  permission cycle denies remembered shell allows for the Build family.
- **A launch lost and ended before the next run is not recognised.** The
  next run starts a new session; the unused one stays in the service's
  history.
- **A reattached session is read back, not assumed.** If the restore owner
  brings a session back under another primary, `/swarm` holds with
  `role_mismatch`.
- **The first start is Herdr's own.** It waits for readiness but takes no
  place in the owner's start queue, and Herdr's `agent start` has no focus
  option.
- **Reattachment needs the restore owner's state root.** Without
  `DOTFILES_AI_STATE_ROOT` the helper holds with `restore_owner_unconfigured`.
- **`swarm` cannot delegate writing.** It holds Plan's helper rules and no
  discovery-writer rule.
- **The global rules and `general` are unchanged.** Their allows keep their
  leading wildcards.

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | required: the Parts table | Which context owns each change? |
| Interaction | required: the `/swarm` sequence below | What may one run create, reuse, reattach or hold? |
| State | required: the home transition table below | When is a home opened, reused, reattached or held? |
| Data/trust | required: the permission table below | What may Plan and `swarm` do, and what is refused? |
| Schema | not_applicable: the record's fields are listed under Interfaces | - |
| Dependency/deployment | required: the rollout boundary under Validation | What is proven here, and what waits for the rollout? |
| Quantitative | not_applicable: no measured claim | - |

```mermaid
sequenceDiagram
    accTitle: One run of /swarm
    accDescr: The operator runs /swarm. The helper takes the host lock and finds the home. An absent home is created and one named launch starts. A live coordinator is reused. An ended one is reattached by the restore owner. Every success is read back from the service first. Anything unclear is held.
    actor O as Operator
    participant C as /swarm command
    participant H as swarm-home helper
    participant L as Host lock
    participant D as Herdr
    participant R as Restore owner
    participant S as OpenCode service
    O->>C: /swarm
    C->>H: open
    H->>L: take, or hold with home_busy
    H->>D: find the Swarm home and its Coordinator pane
    alt home absent
        H->>D: create the home without focus
        H->>H: record the home and a launch name
        H->>D: start one agent of kind opencode with agent swarm
        D->>S: start session
    else coordinator live
        H->>H: reuse it
    else session ended and recorded
        H->>R: one entry, under the owner's lock
        R->>D: paced start of that exact session
    else label, occupant, identity or service unclear
        H-->>O: held, with the reason
    end
    H->>S: read back service, role and directory
    H->>D: read back the pane and its process
    H-->>O: one verified coordinator, or held
```

**Text Equivalent.** One run of `/swarm` takes the host lock and finds the
home. An absent home is created without focus and one named launch starts; a
live coordinator is reused; an ended one is reattached by the restore owner.
Every success is read back from the service before it is reported. A gap
holds and reports. At most one session starts per home.

| Home state | Event | Guard | Next state |
| --- | --- | --- | --- |
| Absent | `/swarm` | Herdr present, lock taken | Created, one launch starting |
| Absent | `/swarm` | Herdr absent | Absent, no coordinator reported |
| Absent | `/swarm` | Another open holds the lock | Absent, `home_busy` |
| Created | Launch answers | Launch name on record, session live | Opened, once the binding reads back |
| Created | Launch answer lost | Live launch carries the recorded name | Opened, same session |
| Created | Binding does not read back | - | Created, held with the reason |
| Opened | `/swarm` | Recorded session live | Opened, nothing created |
| Opened | Session ends | - | Restorable |
| Opened or Restorable | `/swarm` | Label ambiguous, occupant unexpected, identity missing or changed, service unavailable | Unchanged, held with the reason |
| Restorable | `/swarm` | Restore owner reattaches the exact session | Opened, same session |
| Restorable | `/swarm` | Restore owner refuses | Restorable, held with its reason |

**Text Equivalent.** A home is Absent, Created, Opened or Restorable. Only
`/swarm` with the lock and Herdr creates it. A launch is recognised by its
recorded name, and nothing is a success before the binding reads back. A
later run reuses or reattaches; a gap leaves the state unchanged.

| Request by `swarm` | Result |
| --- | --- |
| Read by name, as Plan allows it | Allowed |
| Any other command outside Plan's read set | Asked, as Plan is |
| Relay send, dispatch, registration, `opencode run`, `swarm-home`, in any form | Refused |
| Edit under `docs/**` | Allowed |
| Any other edit | Refused |
| Any command carrying a read's text, in Plan or `swarm` | Refused |

**Text Equivalent.** `swarm` has Plan's shell answers, may edit documents,
and is refused every send, dispatch, registration and session start. In Plan
and `swarm` a read is allowed only when the command starts with it.

Canonical source: this page and the contract it implements. Change trigger:
an agent rule, the `/swarm` command, a model route or a contract decision.
