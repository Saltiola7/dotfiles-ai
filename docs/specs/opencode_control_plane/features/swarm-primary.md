# Swarm primary and its Herdr home

**SOURCE CONTRACT; the recovery-helper retirement amendment is
[Swarm home helper retirement](../../../initiatives/swarm-home-helper-retirement/SWARM-HOME-HELPER-RETIREMENT.md),
and a real home on either host is exercised by the paired Linux rollout.**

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
| Read allows | In Plan and `swarm` an allow starts at the command: a read run by name is allowed, and the same read by path or through a wrapper, or any command carrying a read's text, is refused or asked, never allowed without a prompt. In the Build family the six helper allows start at the command and the global scan allows stand beside the default allow, so a carried text no longer overrides an ask or a deny. |
| Redirections | Plan and `swarm` refuse every redirection. An allowed read must not write anywhere. | Managed template |
| Model route | Plan and `swarm` use `openai/gpt-6.3-astra` with variant `max`. Build and Build-Claude are unchanged. | Managed template |
| `opencode run` | Build, `build-rnd`, `build-gpt` and `build-claude` ask before `opencode run`, after every allow of the same agent. `swarm` refuses it. | Managed template |
| Legacy profile | `discovery-coordinator` leaves managed source. New selections cannot pick it. An installed copy stays where it is. | Agent source, ignore rules |
| `/swarm` command | A thin command over the helper. It is the only thing that opens a home. | OpenCode command source |
| Home helper | Find the home, create it once, start one named launch with explicit `--project` selection, reuse it, verify the project ID in readback, hold when the recorded coordinator is missing, or hold. Read the binding back before any success. | `dot_local/bin` |

## Behavior

| Given | When | Then |
| --- | --- | --- |
| The managed configuration is applied | The agent list is read | `swarm` is a primary. `discovery-coordinator` is not offered. No existing conversation changes agent. |
| A Plan or `swarm` session | It runs a read by name, such as `dbsctrctl status --json` or `wt list` | Allowed. |
| A Plan or `swarm` session | It runs a read by path, or through `env` or `timeout`, or any command that carries a read's text: a refused verb, `bash -c`, `eval`, `rm`, `make` | Refused, or asked where no rule names it. Never allowed without a prompt. |
| A Plan or `swarm` session | It runs any command with a redirection, including an allowed read | Refused. |
| A Build-family agent | It runs an asked command that carries a helper verb's text, such as `git push "dbsctrctl begin"` | Asked, as the command itself is. |
| A Build-family agent | It runs an asked or refused command that carries a scan read's text, such as `git push --force origin main "/dbsctrctl review-history"` | Asked or refused, as the command itself is. |
| A Build-family agent | It runs `wt list` through `timeout` or by path | Asked. `general` refuses it. |
| A copy of the helper outside the managed tree | The operator runs `/swarm` | Held before a lock file exists or anything changes. |
| Any other failure inside the helper | `/swarm` runs | Held as `internal_error`, with the exception's class and message as the detail. |
| A Build-family agent | It runs a helper verb by name, by path through an interpreter, or through `env` or `timeout` | Allowed, as before. |
| A `swarm` session | It runs a relay send, a dispatch, a registration, `opencode run` or `swarm-home`, plain, carried or wrapped | Refused. |
| A `swarm` session | It asks for any other shell command | Asked, as Plan is. |
| A `swarm` session | It edits a file under `docs/**` | Allowed. Any other edit is refused. |
| Any Build-family agent | It runs `opencode run`, with any spacing between the two words | Asked. |
| A host with Herdr and no Swarm home | The operator runs `/swarm` with explicit `--project PROJECT` | The home is created without taking focus, with one Coordinator tab and pane. One `swarm` session starts in the selected project. The explicit project token matches `[A-Za-z0-9][A-Za-z0-9._-]{0,127}`. The binding is read back before success: service identity, operator role `swarm`, session `projectID`, pane and coordinator directory. |
| The service default project differs from the selected owner, or the project selection is omitted, malformed, mismatched or ambiguous | The operator runs `/swarm` | Missing `--project` is a usage refusal. A malformed selection holds as `project_invalid`; a mismatch or ambiguous binding holds as `project_mismatch`, with no host write, launch, permission mutation or replay. Never infer the selected project from the service default, working directory or environment. |
| A host with a live coordinator | The operator runs `/swarm` | Nothing is created or started. The live coordinator is reused only when the explicit project binding and directory verify. The binding is read again. |
| A host whose coordinator session has ended | The operator runs `/swarm` | The helper holds with `coordinator_missing`; it neither starts a replacement nor calls a recovery owner. If that exact session is live again, reuse and binding verification succeed normally. |
| A launch whose acknowledgement is lost | The operator runs `/swarm` | The launch is found by the name it was given before anything started. No second session starts. |
| Two opens at once | Both run | One holds with `home_busy`. The other opens once. |
| A home with an ambiguous label, an unexpected occupant, a missing or changed identity, or an unavailable service | The operator runs `/swarm` | Held with the reason. Before anything changes, no input is injected, no focus moved, no identity created or borrowed. A first open held at the read-back has started its one launch; it is held, not reported. |
| Herdr is absent | The operator runs `/swarm` | The recorded session reference is reported, or that there is no coordinator. Nothing starts. |
| Installation, Herdr starting, or `/handoff-relay` used elsewhere | Any of them happens | No coordinator starts. |

## Interfaces

- **`swarm` agent.** One entry in the managed template's agent object: the
  Plan model variable, variant `max`, `edit` with all denied and then
  `docs/**` allowed, and a shell rule block equal to Plan's, in Plan's order,
  with `*opencode*run*` and `*swarm-home*` denied ahead of the redirection
  refusals that end both blocks. Two tests pin the
  order: the deny-all precedes the document edit, and the two refusals follow
  everything Plan has.
- **Read allows.** Ten rules in Plan and in `swarm` lost their leading
  wildcard: nine `dbsctrctl` reads and `wt list`. The Build family's six
  allows are anchored the same way. A test fails if any allow in Plan,
  `swarm`, `build`, `build-rnd`, `build-gpt` or `build-claude` starts with a
  wildcard.
- **Redirections.** Four rules end the shell block of Plan and of `swarm`:
  `*>*`, `*<&*`, `*<*` and `*>(*` denied. Two tests pin their place.
- **Global block.** The eight `incident-scan` and `review-history` allow
  rules follow the default allow, and `wt list` starts at the command; the
  three unanchored denies for `knowledge-export`, `history-source-` and
  `dksctl` follow the `wt list` allow. A test pins that the default allow and
  the two path-qualified scan forms are the only wildcard-led allows and
  stand first, and that the three denies stand after `wt list*`.
- **Model route.** The Plan model variable becomes `openai/gpt-6.3-astra`.
- **`opencode run` ask.** One rule per Build-family agent, spelled so that
  spacing cannot skip it, placed after that agent's allows.
- **Legacy profile.** The managed agent file is removed from source and the
  installed path is ignored, so an apply leaves an existing copy in place
  and a fresh host never receives one.
- **`/swarm` command.** It forwards the operator's explicit `PROJECT` and
  optional directory to `swarm-home open --project PROJECT [DIRECTORY]` once
  and reports the JSON result. It never substitutes the service default, the
  working directory or an environment value for a missing project. It grants
  nothing.
- **Home helper.** `swarm-home open --project PROJECT [DIRECTORY]`; the
  project is explicit, must match `[A-Za-z0-9][A-Za-z0-9._-]{0,127}`, and the
  directory defaults to the invoking session's only when omitted. A missing
  `--project` is a usage refusal; a malformed project is held as
  `project_invalid`, and a mismatched or ambiguous binding is held as
  `project_mismatch`, with no host write, launch, permission mutation or
  replay. It talks to Herdr through `HERDR_BIN`. It holds one lock per host, so
  two opens cannot both start. Its record is written before each step that
  cannot be taken back and names the host, the home, the selected project, the
  tab, the pane, the directory, the launch name, the session and the service
  identity. Legacy records without `project` remain readable; a legacy
  `state_root` field is preserved and ignored. Before reporting success or a
  permission decision, the read-back uses the relay's own service-local reader
  and must match service identity, operator role `swarm`, session `projectID`
  and coordinator directory; a service default project never substitutes. A
  launch is started under Herdr's native controls with a name no other launch
  has, and that name is on record first. When a recorded home has no live
  coordinator, the helper returns a held `coordinator_missing` report (exit 3)
  without creating, starting, sending input or loading a recovery owner. The
  helper checks its own location before it takes the lock and resolves only the
  existing relay reader as its package companion. Any other failure is held as
  `internal_error`, with the exception's class and message as the detail.

## Contracts

- **One session per home.** A second run never starts a session while the
  record names one that is live; if the recorded coordinator is no longer
  live, the home holds with `coordinator_missing`. Only a launch carrying this
  home's own name is adopted after a lost acknowledgement.
- **Binding is verified before success.** Service identity, operator identity
  and role `swarm`, session `projectID`, pane and coordinator directory are
  read back. A missing or malformed project holds as `project_invalid`; a
  mismatch or ambiguous binding holds as `project_mismatch`, with no write,
  launch or permission replay. A missing or unverified project holds; the
  service default is never accepted as the selected owner.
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
  service credential. The helper never sends keys itself and passes
  `--no-focus` to each Herdr create. The missing-coordinator path sends no
  pane input and loads no recovery owner.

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
  All 99 cases in the file were checked against the installed runtime's own
  engine text, 2.5.1, in review; the file pins 2.0.21.
- **Home helper, against a fake Herdr and a fake service reader:** an absent
  home, live reuse, a lost acknowledgement, a missing coordinator held with
  `coordinator_missing` and unchanged record, manual exact-session reuse, a
  slow Herdr call, a concurrent open, and that a second run creates nothing.
  The focused suite also proves explicit `--project` selection, the token rule,
  missing-project usage refusal, `project_invalid`/`project_mismatch` holds
  with no write or replay, readback of service identity, role `swarm`, session
  `projectID` and directory, legacy records without `project` keeping
  `state_root`, and that the helper never imports, loads or invokes a restore
  owner.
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
- **A redirected command is refused in Plan and `swarm`.** `git diff > patch`
  and `ls 2>/dev/null` are refused where they were asked. A pipe still asks
  for the other command.
- **Build refuses four verbs in wrapped form.** The helper by absolute path,
  through `env` or through `command`, for `reconcile-target`, `phase-span`,
  `execution-benchmark` and `execution-dag` is refused in every Build-family
  agent. The global rules and the two agent files already refused it; `build`
  and `build-rnd` overrode that by position.
- **A missing coordinator stays held.** The helper reports
  `coordinator_missing` until the exact recorded session is live again; it
  does not start a replacement or call a recovery owner. The operator or
  stock Herdr recovery owns any later restart.
- **Project selection is explicit.** Both services may resolve a different
  default project from the selected owner; `--project` must be supplied as one
  token matching `[A-Za-z0-9][A-Za-z0-9._-]{0,127}` and verified against the
  live session's `projectID`, role `swarm` and directory before a home is
  reported opened or reused. Legacy records without `project` remain readable
  with `state_root` preserved. Saved permissions remain project-scoped and are
  not inferred from the service default; malformed or mismatched selections
  never mutate or replay permissions.
- **The read-back needs the relay package.** Without it the helper holds
  with `service_reader_unavailable`.
- **The `opencode run` refusals over-match.** `git commit -m 'opencode run'`
  is asked in Build and refused in `swarm`.
- **A remembered allow still wins** over a later rule, so a remembered
  `opencode *` allow lets `opencode run` through in Build. The planned
  permission cycle denies remembered shell allows for the Build family.
- **A launch lost and ended before the next run is not recognised.** The
  next run starts a new session; the unused one stays in the service's
  history.
- **A manually restored session is read back, not assumed.** If the exact
  recorded session is live under another primary, `/swarm` holds with
  `role_mismatch`.
- **The first start is Herdr's own.** It waits for readiness and Herdr's
  `agent start` has no focus option.
- **`swarm` cannot delegate writing.** It holds Plan's helper rules and no
  discovery-writer rule.
- **A prefix defeats a rule that starts at the command.** A bare assignment, or `nohup`, `exec` or `xargs`, in front of a command
leaves every rule unmatched that starts at the command or at a fixed
name, and the command falls to the global default allow:
`FOO=1 git push --force origin main` is allowed in the Build family, in
`general` and in the builders, where the plain command is refused. Plan
and `swarm` ask or refuse it.
  It predates this cycle, is not changed here, and gets its own cycle.
- **`general` is unchanged.** The global block changed once, in D13.

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | required: the Parts table | Which context owns each change? |
| Interaction | required: the `/swarm` sequence below | What may one run create, reuse or hold? |
| State | required: the home transition table below | When is a home opened, reused or held? |
| Data/trust | required: the permission table below | What may Plan and `swarm` do, and what is refused? |
| Schema | not_applicable: the record's fields are listed under Interfaces | - |
| Dependency/deployment | required: the rollout boundary under Validation | What is proven here, and what waits for the rollout? |
| Quantitative | not_applicable: no measured claim | - |

```mermaid
sequenceDiagram
    accTitle: One run of /swarm
    accDescr: The operator runs /swarm with an explicit project selection. The helper takes the host lock and finds the home. An absent home is created and one named launch starts in the selected project. A live coordinator is reused only after project and directory readback. A recorded home with no live coordinator holds with coordinator_missing and exit 3. Every success is read back from the service first. Anything unclear is held.
    actor O as Operator
    participant C as /swarm command
    participant H as swarm-home helper
    participant L as Host lock
    participant D as Herdr
    participant S as OpenCode service
    O->>C: /swarm --project PROJECT [DIR]
    C->>H: open --project PROJECT [DIR]
    H->>L: take, or hold with home_busy
    H->>D: find the Swarm home and its Coordinator pane
    alt home absent
        H->>D: create the home without focus
        H->>H: record the home, project and a launch name
        H->>D: start one agent of kind opencode with agent swarm
        D->>S: start session in selected project
    else coordinator live
        H->>H: verify project and reuse it
    else session ended and recorded
        H-->>O: held coordinator_missing; record and pane unchanged
    else label, occupant, project, identity or service unclear
        H-->>O: held, with the reason
    end
    H->>S: read back service, role, projectID and directory
    H->>D: read back the pane and its process
    H-->>O: one verified coordinator, or held
```

**Text Equivalent.** One run of `/swarm` takes the host lock, requires an
explicit project selection and finds the home. An absent home is created
without focus and one named launch starts in the selected project; a live
coordinator is reused only after project and directory readback; a recorded
home with no live coordinator holds with `coordinator_missing` (exit 3)
without starting or loading a recovery owner. Every success is read back from
the service before it is reported. A gap holds and reports. At most one
session starts per home.

| Home state | Event | Guard | Next state |
| --- | --- | --- | --- |
| Absent | `/swarm` | Herdr present, lock taken | Created, one launch starting |
| Absent | `/swarm` | Herdr absent | Absent, no coordinator reported |
| Absent | `/swarm` | Another open holds the lock | Absent, `home_busy` |
| Created | Launch answers | Launch name on record, session live | Opened, once the binding reads back |
| Created | Launch answer lost | Live launch carries the recorded name | Opened, same session |
| Created | Binding does not read back | - | Created, held with the reason |
| Opened | `/swarm` | Recorded session live | Opened, nothing created |
| Opened | Session ends | Recorded session not live | Held `coordinator_missing`, record unchanged |
| Missing/Held | `/swarm` | Exact recorded session is live again | Opened by reuse and verified |
| Opened or Held | `/swarm` | Label ambiguous, occupant unexpected, identity missing or changed, service unavailable | Unchanged, held with the reason |

**Text Equivalent.** A home is Absent, Created, Opened or Held. Only
`/swarm` with the lock and Herdr creates it. A launch is recognised by its
recorded name, and nothing is a success before the binding reads back. A
later run reuses a live coordinator or holds when the recorded coordinator is
missing; a gap leaves the state unchanged.

| Request by `swarm` | Result |
| --- | --- |
| Read by name, as Plan allows it | Allowed |
| Any other command outside Plan's read set | Asked, as Plan is |
| Relay send, dispatch, registration, `opencode run`, `swarm-home`, in any form | Refused |
| Edit under `docs/**` | Allowed |
| Any other edit | Refused |
| Any command carrying a read's text, in Plan or `swarm` | Refused, or asked; never allowed |
| Any command with a redirection, in Plan or `swarm` | Refused |

**Text Equivalent.** `swarm` has Plan's shell answers, may edit documents,
and is refused every send, dispatch, registration and session start. In Plan
and `swarm` a read is allowed only when the command starts with it.

Canonical source: this page and the contract it implements. Change trigger:
an agent rule, the `/swarm` command, a model route or a contract decision.
