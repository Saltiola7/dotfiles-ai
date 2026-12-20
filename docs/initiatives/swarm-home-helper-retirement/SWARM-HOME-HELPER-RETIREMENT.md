# Swarm home helper retirement dependency

**Discovery contract, awaiting operator acceptance.** Owner: OpenCode control
plane with the Dotfiles AI Distribution and lifecycle owners. Profile:
`../../specs/opencode_control_plane/PROFILE.md`. Risk: `elevated`. The slice
changes one managed helper's missing-coordinator behavior and its tests and
contract to remove a dependency on the recovery helper being retired by
`RECOVERY-HELPER-RETIREMENT-001` (INT-032). It changes no permissions, model
routes, launch commands, installed files, credentials or merge authority.

## Decisions

| # | Decision |
| --- | --- |
| D1 | Remove the owner-backed reattachment from `dot_local/bin/executable_swarm-home`: no `herdr-opencode-restore` companion path, dynamic import, owner manifest/lock, `DOTFILES_AI_STATE_ROOT` requirement or owner invocation remains on any supported path. |
| D2 | Preserve exact absent-home open and live-coordinator reuse: open once with one named launch, read the binding back, reuse a live coordinator without creating or starting anything, and keep every existing lock, ambiguous-home, occupant, identity, service, lost-acknowledgement and Herdr-absence hold. |
| D3 | When a recorded home's coordinator session is not live, hold with reason `coordinator_missing` and exit 3. Do not start a replacement session, send pane input, delete or rewrite the recorded session identity, call a recovery owner, or claim the home was reattached. If the exact recorded session becomes live again (for example after an operator's manual recovery), reuse and verify it normally. |
| D4 | Remove the test file's real-owner import and dedicated owner-backed reattachment/refusal/disabled/busy cases. Keep open/reuse/lost-acknowledgement/concurrency/binding cases, add `coordinator_missing` coverage, and prove no supported helper path references, loads or executes the retired restore owner. |
| D5 | Reconcile the OpenCode swarm-primary specification and context README to the revised behavior. The Linux rollout contract and its pin are owned by `linux-worker-rollout` and are updated only after this change and the retirement land on protected `main`. |
| D6 | Source-only delivery: one Build cycle with focused tests and verified merge. Release, Deploy and Operate are not applicable; live installation, runtime observation, legacy-copy cleanup and rollback remain with separate rollout approval. |
| D7 | Keep `swarm` permissions and model route, `/swarm` command, legacy `discovery-coordinator` retirement, relay reader, record location and helper location checks unchanged. Existing records containing the legacy `state_root` field remain readable; the new helper neither requires nor uses that field. |

## What was found

At protected `main` `89842205`:

- `dot_local/bin/executable_swarm-home` resolves the restore owner through
  `companions()`, imports and executes `herdr-opencode-restore` in `reattach()`,
  requires the owner's state root, writes its one-entry manifest and calls its
  paced restore when a recorded home's session has ended.
- `tests/test_swarm_home.py` imports the real owner as `OWNER` and has dedicated
  tests for reattachment, owner refusal, owner lock contention and helper
  confirmation. The fixture creates a SQLite recovery database for that owner.
- `docs/specs/opencode_control_plane/features/swarm-primary.md` and the context
  README promise owner-backed reattachment.
- `docs/initiatives/gpt6-herdr-recovery/recovery.md` and INT-032 record that
  `RECOVERY-HELPER-RETIREMENT-001` removes `executable_herdr-opencode-restore`
  and `executable_herdr-server-owner.tmpl`, and that its publication waits for
  this owner to clear the dependency and reconcile the rollout contract.

## Behavior

| Given | When | Then |
| --- | --- | --- |
| A host with Herdr and no Swarm home | The operator runs `/swarm` | The home is created without focus, one named `swarm` launch starts and the binding is read back. No recovery owner is loaded or run. |
| A host with a live coordinator | The operator runs `/swarm` | Nothing is created, started or sent. The live coordinator is reused and verified. |
| A recorded home whose coordinator is no longer live | The operator runs `/swarm` | The helper exits 3 with `status: held`, `reason: coordinator_missing`; record, pane, session and service state remain unchanged; no replacement starts and no owner/helper runs. |
| A recorded home whose exact session is live again in its pane | The operator runs `/swarm` | The exact session is reused and its binding is verified; no new launch occurs. |
| A launch acknowledgement is lost | The operator runs `/swarm` | The recorded launch name identifies the one session; it is opened and verified without a second start. |
| Two opens run at once | Both run | One holds with `home_busy`; the other opens once. |
| An occupant, label, identity, role, directory, service or helper location is unclear or changed | `/swarm` runs | Held with the existing bounded reason before any new start, rename, pane input or identity change. |
| The restore helper is absent, disabled, locked or has no state root | Any `/swarm` path runs | Behavior is unchanged: open, reuse and `coordinator_missing` hold never inspect or invoke it. |
| Herdr is absent | The operator runs `/swarm` | The existing `references` or `no_coordinator` result is reported and nothing starts. |
| Installation, Herdr startup or another command runs | Any of them runs | No Swarm home or coordinator starts. |

## Interfaces

- **`swarm-home open [DIRECTORY]`.** The command, JSON success report shape
  and exit codes remain compatible. Success statuses remain `opened` and
  `reused`; holds remain `status: held` with exit 3 and bounded reasons.
- **No restore-owner companion.** Remove the restore-owner path from helper
  location/companion resolution. The helper still resolves the existing
  private relay package for read-back and still rejects an unmanaged helper
  location before taking a lock or creating files.
- **`coordinator_missing` hold.** When the home and record exist, the pane
  has no live agent session, and the record names a session (or a live launch
  is not confirmed), return `{"status": "held", "reason": "coordinator_missing",
  "detail": null}` with exit 3. Preserve the existing `launch_conflict`,
  `occupant_mismatch`, `launch_ambiguous`, `launch_elsewhere`, `pane_missing`
  and other distinct reasons before reaching this branch.
- **Record compatibility.** Keep the existing record fields and host check.
  Existing records may contain `state_root`; load them without requiring it.
  New records need not add or depend on recovery-owner state.
- **Read-back.** Service, role, directory, pane process owner and directory
  checks continue through the relay's service-local reader. Missing relay
  package still holds `service_reader_unavailable`.
- **Rollout boundary.** The helper's installed generation is deployed only by
  the separately approved paired rollout. This cycle verifies source and
  disposable fixtures only.

## Contracts

- **One live coordinator or a held home.** A missing coordinator never causes
  a replacement launch or recovery-owner call.
- **No handwritten recovery semantics.** `swarm-home` does not import, inspect,
  execute or lock the recovery helper; all restore/retirement behavior belongs
  to stock Herdr or the operator's separate recovery process.
- **Binding before success.** A success is reported only after the service
  identity, role, directory, pane and operator checks pass.
- **No side effects without explicit `/swarm`.** Installation, Herdr startup,
  the `/handoff-relay` command and other commands never open a home or create
  a lock/record.
- **Preserve existing holds.** Existing safety refusals and the unmanaged
  helper-location guard remain ahead of any side effect. `--no-focus` remains
  on each Herdr workspace create.
- **No new authority.** No credential, permission rule, model route, dispatch,
  relay send or merge authority changes.

## Validation

- **Home helper:** run `tests/test_swarm_home.py` against the existing fake
  Herdr and fake service reader. Cover absent-home open, live reuse, lost
  acknowledgement, concurrency, unexpected occupant, role/directory/service
  mismatch, missing coordinator hold with unchanged record, manual exact-session
  recovery reuse, unmanaged helper location, missing relay package and Herdr
  absence. Assert no `pane run`, new `agent start`, restore-owner manifest or
  lock call occurs on the missing path.
- **Negative dependency check:** assert `tests/test_swarm_home.py` no longer
  imports or creates the real restore-owner fixture, and the helper source
  contains no `herdr-opencode-restore`, `herdr-server-owner`, `reattach` or
  restore-owner invocation path. The remaining tests must not require the
  retired scripts to exist.
- **Related suites:** run `tests/test_opencode_control_plane.py`,
  `tests/test_native_helper_delegation.py`, `tests/test_global_agent_instructions.py`
  and affected distribution rendering checks for the rendered agents, commands
  and helper placement. Use the existing project authorities; no live host,
  service or recovery state is contacted.
- **Artifacts:** record README and CHANGELOG reviews, publication/privacy check,
  instruction checks and `git diff --check` on the final tree. The Build cycle
  records a verified merge to protected `main`; no Final Push to `main` occurs.
- **Not proven here:** installed `/swarm` behavior on Omarchy or RHEL, removal
  of an installed legacy coordinator copy, recovery-helper deletion, or the
  rollout's later combined-tree validation. Those remain with their owners.

## Risks

| Risk | Handling |
| --- | --- |
| A caller expects `/swarm` to restore an ended coordinator | Hold with `coordinator_missing`, keep the record, and document the manual exact-session recovery path; do not silently start a replacement or call the retired helper. |
| A stale installed helper still loads the retired file | Source-only cycle makes no live claim; the paired rollout pins the combined reviewed revision and verifies installed bytes before use. |
| An old record contains `state_root` or misses newer fields | Keep loading compatible host/workspace/tab/pane/session fields and ignore legacy `state_root`; no migration or record rewrite unless the normal open path already writes it. |
| A missing-coordinator branch accidentally starts or sends input | Add a focused test asserting no `agent start`, `pane run`, owner manifest or owner lock call, and preserve the record's session identity. |
| A source change silently changes permissions or routes | Restrict edits to the helper, its focused tests and named docs; run rendered/instruction checks. |
| An installed copy or recovery state is changed before approval | No deployment, cleanup or service action is authorized; retain private preimages and follow approved rollout procedure. |

## Parts

| Part | Change |
| --- | --- |
| `dot_local/bin/executable_swarm-home` | Remove restore-owner companion resolution, import, manifest/lock handling and reattachment; hold `coordinator_missing`; preserve open/reuse/read-back. |
| `tests/test_swarm_home.py` | Remove real-owner import and dedicated owner-backed cases; add missing-coordinator and no-owner-dependency coverage while preserving open/reuse cases. |
| `docs/specs/opencode_control_plane/features/swarm-primary.md` | Amend behavior, interfaces, contracts, validation, limits and visual evidence to remove owner-backed reattach and document the missing-coordinator hold. |
| `docs/specs/opencode_control_plane/README.md` | Update the SWARM-PRIMARY summary to describe reuse or safe hold without owner-backed reattachment. |
| `docs/initiatives/swarm-home-helper-retirement/` | This Initiative ledger, README, contract and applicability plan. |
| `docs/initiatives/native-slice-builders/LINUX-WORKER-ROLLOUT.md` | Not edited here: the rollout owner updates the pin and removes live-reattach promises after this change and the recovery retirement land. |
| `docs/initiatives/gpt6-herdr-recovery/recovery.md` | Owned by `RECOVERY-HELPER-RETIREMENT-001`; not edited here. |

## Delegation handoff

One Build primary owns the helper, tests, spec and ledger because they share
the same behavioral contract. A second writer would race the helper and its
focused owner tests.

| Task | Can start | Why |
| --- | --- | --- |
| Corrective `opencode_control_plane` Build | After exact launch approval | Owns `executable_swarm-home`, `tests/test_swarm_home.py` and the OpenCode contract. |
| Independent review | With Build | Read-only review of open/reuse/hold behavior and absence of restore-owner dependency. |
| `RECOVERY-HELPER-RETIREMENT-001` completion | After this slice lands on `main` | INT-032 requires the combined tree and removal of the restore-owner dependency. |
| `linux-worker-rollout` contract/pin update | After both source changes land | Must pin combined tree and remove live-reattach promises before deployment. |

## Ledger

`gpt6-herdr-recovery` `RECOVERY-HELPER-RETIREMENT-001` is local and active;
its INT-032 awaits this owner's source change on protected `main`. No Build
cycle is registered for this corrective slice yet. The protected baseline is
`main` at `898422057820938c3d7508c4f782af421d6262ce`.

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | required: the Parts and Ownership/order tables | Which context edits the helper, tests and specs, and which changes wait outside? |
| Interaction | required: the `/swarm` flow below | What may one run open, reuse or hold? |
| State | required: the home transition table below | What are the legal home states and evidence for missing/reused/open? |
| Data/trust | not_applicable: no new data transport, credential or retention boundary is added; private records and relay read-back keep their existing boundaries. | - |
| Schema | not_applicable: existing record fields and host checks remain compatible; legacy `state_root` is ignored. | - |
| Dependency/deployment | required: the dependency order below | What must land before recovery retirement and rollout can proceed? |
| Quantitative | not_applicable: no throughput or speedup claim | - |

```mermaid
flowchart TD
    accTitle: Swarm home open, reuse, or hold without a recovery owner
    accDescr: An explicit /swarm run validates the helper location, takes the host lock and inspects the Swarm home. An absent home is created once with one named launch and read back. A live coordinator is reused. A recorded home with no live coordinator holds with coordinator_missing. No restore helper is loaded or invoked.
    A[/swarm command/] --> B{Helper location managed?}
    B -->|no| H[held: helper_location_unmanaged, no side effects]
    B -->|yes| C{Take home lock}
    C -->|busy| H2[held: home_busy]
    C -->|lock| D{Swarm home exists?}
    D -->|no| E[create without focus, start one named launch, read back binding]
    D -->|yes| F{Coordinator live?}
    F -->|yes| R[reuse exact live coordinator and verify binding]
    F -->|no| G{Record names a session?}
    G -->|yes| M[held: coordinator_missing; record and pane unchanged]
    G -->|no| E
    E --> V{Read-back valid?}
    R --> V
    V -->|yes| S[opened or reused JSON]
    V -->|no| H[held with bounded reason]
```

**Text Equivalent.** An explicit `/swarm` command checks the helper location
and host lock before side effects. An absent home gets one named launch and a
binding check. A live coordinator is reused without creating or starting
anything. A recorded home without a live coordinator holds with
`coordinator_missing`; it does not start a replacement, send pane input or
load a restore owner. No success is reported before the read-back verifies the
service, role, directory, pane and operator.

```mermaid
flowchart LR
    accTitle: Dependency order for Swarm helper retirement
    accDescr: The opencode_control_plane corrective slice lands first. RECOVERY-HELPER-RETIREMENT-001 validates the combined tree and lands next. The Linux worker rollout then refreshes its pin and amends its contract before any deployment.
    O[opencode_control_plane corrective change] --> R[recovery-helper retirement lands]
    R --> L[Linux rollout pin and contract amendment]
    L --> D[separate live deployment approval]
```

**Text Equivalent.** The corrective OpenCode slice must land on protected
`main` before `RECOVERY-HELPER-RETIREMENT-001` completes. The rollout then
pins the combined reviewed revision and amends its contract before any live
deployment. None of these steps grants deployment, restart or cleanup
authority.

| Home state | Event | Guard | Next state |
| --- | --- | --- | --- |
| Absent | `/swarm` | Herdr present, lock taken | Created, one launch starting |
| Absent | `/swarm` | Herdr absent | Absent, no coordinator reported |
| Absent | `/swarm` | Another open holds the lock | Absent, `home_busy` |
| Created | Launch answers or lost acknowledgement | Launch name on record, session live | Opened, once binding reads back |
| Created | Binding does not read back | - | Created, held with the reason |
| Opened | `/swarm` | Recorded session live | Opened, nothing created |
| Opened | Session ends | Recorded session not live | Held `coordinator_missing`, record unchanged |
| Missing/Held | `/swarm` | Exact recorded session live again | Opened by reuse and verified |
| Opened | `/swarm` | Label, occupant, identity or service unclear | Unchanged, held with the reason |

**Text Equivalent.** A home is Absent, Created, Opened or Held. Only `/swarm`
with the lock and Herdr creates it. A launch is recognized by its recorded
name and nothing succeeds before the binding reads back. A missing coordinator
is held with `coordinator_missing`; a later exact-session live reuse succeeds;
any other gap leaves state unchanged.

Canonical source: this contract and
[`features/swarm-primary.md`](../../specs/opencode_control_plane/features/swarm-primary.md).
Owner: OpenCode control plane maintainer. Change trigger: helper behavior,
record/read-back semantics, Swarm ownership or retirement dependency changes.
