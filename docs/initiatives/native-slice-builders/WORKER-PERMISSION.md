# Worker permission and ordinary sending

**Discovery contract, approved for Build.** Owner: OpenCode control plane
with DBSCTR Lifecycle. Profile: `../../specs/opencode_control_plane/PROFILE.md`.
Risk: critical. This slice makes three things true for ordinary `/discovery`
and `/dbsctr`:

1. Starting several sessions asks, through OpenCode's own permission prompt.
2. An ordinary Plan conversation can use `/handoff-relay` without switching
   agents.
3. A Build conversation can send one scoped message to one verified session,
   after OpenCode's own prompt.

It implements the [sending contract](HANDOFF-RELAY.md#sending-from-an-ordinary-conversation)
and completes the [execution policy](WORKER-EXECUTION.md#execution-policy).
The relay slice stays read-only. `swarm-primary` and the paired Linux rollout
stay separate.

## Decisions

The operator decided these after a probe of the installed OpenCode v2.5.1
runtime:

| # | Decision |
| --- | --- |
| D1 | The launch decision is OpenCode's permission prompt on the commands that create worker sessions. There is no custom permission key. |
| D2 | A remembered allow ends with its grant. The helper removes it when the grant completes or is revoked. |
| D3 | Supervised mode always answers `once`. It saves nothing, and an existing saved allow for a dispatch command blocks a supervised launch until it is removed. |
| D4 | Plan may run the three read-only relay lookups. General stays denied. |
| D5 | Only Build may send from an ordinary conversation, and every send asks. A send is always answered `once`. |
| D6 | A forked session is not a routable recipient. The helper keeps refusing forks. |
| D7 | Build asks before `opencode run`. The ask follows every allow of its agent, so a dispatch command the helper runs is not asked about twice. Amended by the [Swarm primary contract](SWARM-PRIMARY.md). |

## What the runtime does

Verified on the installed runtime by reading its program text and by live
reads:

- A permission prompt takes `once`, `always` or `reject`.
- `always` saves the action and the request's command patterns as a project
  permission, when the request carries patterns. Later requests in that
  project are evaluated with the saved entries as `allow`.
- A project spans every linked worktree of a repository. All `dotfiles-ai`
  checkouts share one project id, so one remembered allow reaches workers in
  their own checkouts.
- Saved permissions can be listed, updated and removed.
- `reject` also rejects the other pending requests from the same message.
- No saved permission existed on the development host when the probe ran.

Not verified: whether a saved permission survives a service restart, and
which patterns a request saves for a given command. D2 holds in both cases.

## Interfaces

| Interface | Contract |
| --- | --- |
| Dispatch commands | `dbsctrctl draft-worker-batch build`, `dbsctrctl initiative-auto start` and `dbsctrctl initiative-auto resume`. Reading the helper, these are the only command paths that reach the controller's session creation. Build proves that with a test. |
| Build rules | For each dispatch command the ask is spelled as the runtime matches raw text, with no inner space: `*dbsctrctl*draft-worker-batch*build*`, `*dbsctrctl*initiative-auto*start*` and `*dbsctrctl*initiative-auto*resume*`, each placed after the existing allows so the later rule wins. `*dbsctrctl*session-relay*send*` is `ask` the same way, and so is `*opencode*run*` (D7). |
| Plan rules | After the deny, `*dbsctrctl session-relay search*`, `*dbsctrctl session-relay task*` and `*dbsctrctl session-relay status*` are `allow`. Nothing wider: never `session-relay *`. |
| General rules | Unchanged. Every `dbsctrctl` call stays denied. |
| Send command | `dbsctrctl session-relay send --to SESSION --request KEY --purpose NAME`, with the message text on standard input, at most 6 KiB of UTF-8. |
| Saved permissions | The helper lists and removes them through the service-local transport: `GET /api/permission/saved` and `DELETE /api/permission/saved/{id}`. Both routes are added to its allowlist. |
| YOLO preference | The helper reads it with its existing `workflow_policy_yolo`. |

### The send command

1. The recipient must be a verified top-level session, through the existing
   managed route. A fork is refused.
2. The recipient must be idle with an empty inbox, and the message ID must
   never have been used. Otherwise the command refuses and sends nothing.
3. The message ID is `msg_` followed by the SHA-256 of `msg_` and the request
   key. Metadata carries schema version 1, authority `none`, the purpose,
   the request key, sender, recipient and the payload digest.
4. The command posts once, then reads the message back. Text and metadata
   must match. It prints one JSON receipt.
5. The command refuses when a saved allow matches the send command, and
   names that saved permission's ID. This keeps D5.

The sender ID is supplied by the caller. It is not authenticated, and a
recipient treats it as untrusted.

### Lifetime of a remembered allow

- **Before any dispatch:** the helper lists saved permissions. In supervised
  mode an allow that matches a dispatch command is a refusal that names the
  ID. In YOLO mode the prompt decides between `once` and `always`.
- **When a grant completes and when it is revoked:** the helper removes every
  saved allow that matches a dispatch command. A failure is reported with
  the ID and is never described as removed.
- **Consequence, accepted:** a second YOLO grant in the same repository loses
  its remembered allow when the first one ends, and asks again. That is the
  safe direction.

## Behavior

| Given | When | Then |
| --- | --- | --- |
| Build, YOLO, no saved allow | A dispatch command runs | OpenCode asks. `once` launches this wave only. `always` is saved for the project, and later dispatches in the grant do not ask. |
| Build, supervised | A dispatch command runs | OpenCode asks every time and nothing is saved. |
| Build, supervised, a saved allow matches a dispatch command | The dispatch command runs | Refused with the saved permission's ID. No session is created. |
| A YOLO grant | Completes or is revoked | Every saved allow matching a dispatch command is removed, and the outcome is reported. |
| Removal fails | The grant ends | Reported with the ID. Not claimed as removed. |
| Plan | `session-relay search`, `task` or `status` runs | Allowed. |
| Plan | `session-relay send`, a dispatch command or any other `dbsctrctl` call runs | Denied. |
| Plan | A compound command chains an allowed lookup with a denied command | Denied. |
| General | Any `dbsctrctl` call runs | Denied. |
| Build, no saved allow for send | `session-relay send` names one idle top-level session | OpenCode asks. `once` sends one message and returns a receipt carrying the read-back. |
| Build | The recipient is busy, has a queued item, is a fork, or the request key was used | Refused. Nothing is sent. |
| Build | A saved allow matches the send command | Refused with its ID. Nothing is sent. |
| Any agent | A relay subcommand other than these four runs | Unchanged. |
| The operator | Uses `/handoff-relay` in Plan | It finds and previews. A send request reports that sending needs a Build session. |

## What changes in delivered text

- **Skill.** The send route and the sentences that say sending is unavailable
  are replaced: Plan and General cannot send; Build can message one recipient
  through `dbsctrctl session-relay send`, and OpenCode asks first. The intent
  labels do not change. The pinned body digest is updated deliberately.
- **Carried follow-ups.** Pin a digest of the contract sections the skill
  derives from, so a contract edit cannot silently diverge from the skill.
  Re-wrap the one changelog line of the `HANDOFF-RELAY-001` entry that runs
  to 124 columns.

## Validation

- **Stock permission engine.** One case per new rule and its near misses:
  `send` against `search`, `initiative-auto status` against `start`, and a
  plain `dbsctrctl start`. Compound commands that chain an allowed lookup
  with a denied command must be denied.
- **Send command** against a transport double: the happy path, a busy
  recipient, a queued item, a reused key, a fork, a read-back mismatch and
  the saved-allow refusal. Exactly one post in each accepted case.
- **Lifetime** against grant fixtures: removal at completion and at
  revocation, the supervised refusal, and failure reporting.
- **Publication and instruction checks**, with the skill digest updated in
  the same commit as its test.
- **Live behavior.** The prompt's `once` and `always` on a real service is
  exercised by the operator in the paired rollout, not in source tests.

## Contracts, risks and assumptions

- **Rule order.** The later matching rule wins. The repository's native test
  already relies on this for Plan's allow after its deny.
- **Patterns.** These rules match command text. Build reads the patterns the
  runtime actually saves before relying on a narrow one.
- **Persistence.** Unverified. Removal at grant end covers both outcomes.
- **Rollback.** Revert the slice's commits. A saved allow left behind is
  inert once the dispatch rules return to `allow`, and can still be removed
  by ID.
- **Forks.** The tracker session in use is a fork. Lane notices to it keep
  the operator's one-time approved direct route; D6 does not generalize it.
- **Shared files.** The helper CLI, its tests and the benchmark fingerprint
  are edited by one writer in one checkout, in a window agreed with the
  tracker.

## Delegation handoff

One Build writer in its own checkout. The change spans managed OpenCode
configuration, the helper CLI and tests, which share files with other
sessions. No helper is needed. Build stops for any question that reopens
these decisions.

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | not_applicable: the interface table names each owner and rule | - |
| Interaction | required: launch decision sequence | When does the prompt appear, and what does each answer save? |
| State | required: the lifetime rules above | When is a remembered allow created and removed? |
| Data/trust | required: the send command's five steps | What may one message cause, and what proves it was delivered? |
| Schema | not_applicable: the message shape repeats the delivered relay's | - |
| Dependency/deployment | not_applicable: one managed configuration and one helper command | - |
| Quantitative | not_applicable: no measured claim | - |

```mermaid
sequenceDiagram
    accTitle: Launch decision and remembered allow
    accDescr: A dispatch command asks in Build. Once launches one wave. Always is saved for the repository project and removed when the grant ends. Supervised mode never saves and refuses while a saved allow exists.
    participant B as Build session
    participant O as Operator
    participant P as Project permissions
    participant C as Controller
    B->>B: Dispatch command and YOLO preference
    alt Supervised and a saved allow matches
        B--xB: Refuse and name the saved allow
    end
    B->>O: OpenCode permission prompt
    O-->>B: Once, always in YOLO only, or reject
    opt Always
        B->>P: Save the allow for the project
    end
    B->>C: Controller step and session creation
    C->>P: Grant completed or revoked, remove matching saved allows
```

**Text Equivalent:** A dispatch command in Build asks the operator. `once`
launches one wave. `always`, in YOLO only, is saved for the whole repository
project and is removed when the grant completes or is revoked. Supervised
mode saves nothing and refuses while a saved allow matches. Owner: OpenCode
control-plane maintainer. Change trigger: a dispatch command, a permission
rule, the saved-permission API or a decision above.
