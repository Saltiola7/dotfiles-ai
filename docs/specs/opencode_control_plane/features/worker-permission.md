# Worker Permission

**SOURCE IMPLEMENTED; the live prompt is exercised by the paired Linux rollout.**
Owner: OpenCode control plane with DBSCTR Lifecycle. Profile:
[../PROFILE.md](../PROFILE.md); risk: critical; modules: ML/AI, Security.
Implements the [permission contract](../../../initiatives/native-slice-builders/WORKER-PERMISSION.md)
of the `worker-permission` slice. That contract stays canonical for its six
decisions. No custom permission key, new credential or listener is introduced.

## Domain and scope

| Part | What is true after this slice | Where it lives |
| --- | --- | --- |
| Launch decision | The commands that create worker sessions ask through OpenCode's own permission prompt | Build rules in the managed configuration |
| Ordinary routing | Plan may run the three read-only relay lookups; General stays denied | Plan rules in the managed configuration |
| Ordinary send | Build may send one scoped message to one verified session, after the prompt | `dbsctrctl session-relay send` in the relay module |
| Remembered allow | A saved `always` ends with its grant, and supervised mode refuses while one matches a dispatch command | The helper's two dispatch commands |

## Behavior

| Given | When | Then |
| --- | --- | --- |
| Build | A dispatch command or `session-relay send` runs | The stock engine answers `ask`. Every other `dbsctrctl` command keeps its verdict. |
| Plan | `session-relay search`, `task` or `status` runs | Allowed. `send`, `preview` and every dispatch command stay denied. |
| Plan | A compound command chains an allowed lookup with a denied command | Each part is evaluated, and the denied part refuses the command. |
| General | Any `dbsctrctl` call runs | Denied. No rule names the relay. |
| Build, supervised, a saved allow matches a dispatch command | The dispatch command runs | Refused. The message names the saved permission and the native command that removes it. |
| Build, supervised, saved permissions cannot be read | The dispatch command runs | Refused. This fails closed. |
| Build, YOLO | A dispatch command runs | The helper adds no check. The prompt decides between `once` and `always`. |
| A draft batch | Every worker is `delivered`, `stopped` or `superseded`, or the grant is inactive or revoked | Every saved allow matching a dispatch command is removed, and each removal is reported. |
| Initiative Auto | A resume tick reports `complete`, or the grant is inactive or revoked | The same removal and report. |
| A grant ends | Removal fails or cannot run | Reported with the ID or an error. Never described as removed. |
| Build | `session-relay send` names one idle top-level session, and nothing is remembered for the command | One post, then an exact read-back. One JSON receipt. |
| Build | The recipient is a fork, busy or queued, the request key was used, or a saved allow matches | Refused. Nothing is sent. |
| Build | The read-back differs from what was posted | Reported as unverified. The one post is not repeated. |

## Interfaces

| Interface | Contract |
| --- | --- |
| Build rules | After the six allows: `*dbsctrctl draft-worker-batch build*`, `*dbsctrctl initiative-auto start*`, `*dbsctrctl initiative-auto resume*` and `*dbsctrctl session-relay send*`, each `ask`. |
| Plan rules | After `*dbsctrctl *` and the existing allows: `*dbsctrctl session-relay search*`, `*dbsctrctl session-relay task*` and `*dbsctrctl session-relay status*`, each `allow`. Nothing wider. |
| `dbsctrctl session-relay send --to SESSION --request KEY --purpose NAME [--from SESSION]` | Text on standard input, at most 6 KiB of UTF-8. The request key derives the message ID. A refusal prints its code and detail, never the generic read diagnostic. |
| Saved permissions | `GET /api/permission/saved` and `DELETE /api/permission/saved/{id}`, added to the service-local transport's allowlist. No other method or path is admitted for them. |
| `require_fresh_launch_decision` | Runs in `draft-worker-batch build`, before `initiative-auto start` confirms a grant, and before its resume loop. |
| `grant_finished` and `end_launch_decision` | Decide the end of a grant from the controller's own states, and perform the removal. |

## Contracts

- **Rule order.** The later matching rule wins, so each `ask` follows every
  allow of the same agent.
- **Matching a saved allow.** Its resource is normalized by dropping list and
  quote punctuation. It matches when it equals a dispatch command or begins
  with it, so a plain pattern and a JSON list of words both match.
- **Unrecognized entries.** A saved permission without an ID, an action and a
  resource is never ignored. It blocks a supervised launch and every send.
- **Rollback.** Revert the slice's commits. A saved allow left behind is inert
  once the dispatch rules return to `allow`, and can still be removed by ID.
- **Security.** Saved permissions are only listed and removed; nothing is
  created through them. A fork is never a recipient. The sender ID is
  caller-supplied and unauthenticated, and a recipient treats it as untrusted.

## Validation

- **Rendered configuration:** each new rule, its agent, and its order after
  the rule it shadows.
- **Stock permission engine:** sixteen cases for the new rules and their near
  misses, including a chained command. They run only where the pinned core
  package is selected.
- **Relay module, against a service double:** the send's accepted path, a busy
  recipient, a queued item, a reused key, a fork, a differing read-back, the
  remembered-allow refusal, the text and selection bounds, listing, removal,
  a failed removal, and the two admitted routes against every refused shape.
- **Helper:** the supervised refusal and its unreadable case, YOLO skipping
  the check, the grant-end conditions, the removal report and its failure,
  and the command's receipt and refusal through the real parser.
- **Not exercised here.** The prompt's `once` and `always` on a real service,
  and the exact pattern the runtime saves for a command, belong to the paired
  Linux rollout.

## Limits

- Whether a saved permission survives a service restart is unverified. The
  removal at the end of a grant holds in both cases.
- The item shape of a saved permission was read from the runtime's program
  text: an ID for the removal route, an action and a resource. Any other shape
  fails closed and is reported, never skipped.
- A second YOLO grant in the same repository loses its remembered allow when
  the first one ends, and asks again.

## Visual Evidence

| Concern | Decision | Review question |
| --- | --- | --- |
| Boundary | required: the Parts table | Which agent or command owns each change? |
| Interaction | not_applicable: the contract shows the launch sequence once | - |
| State | required: the two grant-end rules in Behavior | When is a remembered allow created and removed? |
| Data/trust | not_applicable: the ordinary send repeats the relay's own record table | - |
| Schema | not_applicable: the saved-permission shape is stated under Limits | - |
| Dependency/deployment | not_applicable: one managed configuration and one helper command | - |
| Quantitative | not_applicable: no measured claim | - |

**Text Equivalent.** Four Build rules ask and three Plan rules allow. The
helper refuses a supervised launch while a saved allow matches a dispatch
command, and removes every matching one when a grant ends, reporting each
outcome. One send command posts once to one verified session and reads it
back. Owner: OpenCode control-plane maintainer. Change trigger: a rule, a
dispatch command, the saved-permission routes or a contract decision.
