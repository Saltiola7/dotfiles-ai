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
| Launch decision | The commands that create worker sessions ask through OpenCode's own permission prompt | Rules of the four Build-family agents |
| Ordinary routing | Plan may run the three read-only relay lookups; General stays denied | Plan rules in the managed configuration |
| End of a grant | The dispatch commands, the resume tick and the status command remove remembered allows | The helper's two dispatch commands and its status command |
| Ordinary send | Build may send one scoped message to one verified session, after the prompt | `dbsctrctl session-relay send` in the relay module |
| Remembered allow | A saved `always` ends with its grant, and supervised mode refuses while one matches a dispatch command | The helper's two dispatch commands |

## Behavior

| Given | When | Then |
| --- | --- | --- |
| `build`, `build-rnd`, `build-gpt` or `build-claude` | A dispatch command or `session-relay send` runs | The stock engine answers `ask`. Every other `dbsctrctl` command keeps its verdict. |
| The same agents | The same command is spelled with a double space or a tab between its words | The stock engine still answers `ask`. |
| Plan | `session-relay search`, `task` or `status` runs | Allowed. `send`, `preview` and every dispatch command stay denied. |
| Plan | A compound command chains an allowed lookup with a denied command | Each part is evaluated, and the denied part refuses the command. |
| General | Any `dbsctrctl` call runs | Denied. No rule names the relay. |
| A Build-family agent, supervised, a saved allow covers a dispatch command | The dispatch command runs | Refused. The message names the saved permission and the native command that removes it. |
| A Build-family agent, supervised, saved permissions cannot be read or the selected project is not explicitly bound | The dispatch command runs | Refused. This fails closed; never fall back to the service default project. |
| A Build-family agent or helper | The selected project differs from the service default | Use the explicit `--project` selection, one token matching `[A-Za-z0-9][A-Za-z0-9._-]{0,127}`, and exact project-scoped saved-permission reads. Before a permission decision, read back service identity, operator role `swarm`, session `projectID` and coordinator directory; preserve legacy records without `project` and `state_root`, and preserve existing saved entries. |
| A helper or permission reader | `--project` is omitted, malformed, mismatched or ambiguous | Missing `--project` is a usage refusal. A malformed project is held as `project_invalid`; a mismatch or ambiguity is held as `project_mismatch`, with zero permission writes, deletes or replay. Never fall back to the service default, working directory or environment. |
| A Build-family agent, YOLO | A dispatch command runs | The helper adds no check. The prompt decides between `once` and `always`. |
| A draft batch | Every worker is `delivered`, `stopped` or `superseded`, or the grant is inactive or revoked | Every saved allow matching a dispatch command is removed, and each removal is reported. |
| Initiative Auto | A resume tick reports `complete`, or the grant is inactive or revoked | The same removal and report. |
| Any grant | `initiative-auto status` finds every slice delivered, or any slice stopped by a revoked or expired grant | The same removal and report, on standard error. |
| A grant ends | Removal fails or cannot run | Reported with the ID or an error. Never described as removed. |
| A Build-family agent | `session-relay send` names one idle top-level session, and no saved allow covers the command | One post, then an exact read-back. One JSON receipt. |
| A Build-family agent | The recipient is a fork, busy or queued, the request key was used, or a saved allow covers the command | Refused. Nothing is sent. |
| A Build-family agent | The read-back differs from what was posted | Reported as unverified. The one post is not repeated. |

## Interfaces

| Interface | Contract |
| --- | --- |
| Build-family rules | In `build` and `build-rnd`, and in the `build-gpt` and `build-claude` agent files, after the six allows: `*dbsctrctl*draft-worker-batch*build*`, `*dbsctrctl*initiative-auto*start*`, `*dbsctrctl*initiative-auto*resume*` and `*dbsctrctl*session-relay*send*`, each `ask`. |
| Plan rules | After `*dbsctrctl *` and the existing allows: `dbsctrctl session-relay search*`, `dbsctrctl session-relay task*` and `dbsctrctl session-relay status*`, each `allow`. Each starts at the command: the runtime takes the last match on the raw text, so an allow with a leading wildcard would pass any command that carries the text. Anchored by `swarm-primary`. Nothing wider. |
| `dbsctrctl session-relay send --to SESSION --request KEY --purpose NAME [--from SESSION]` | Text on standard input, at most 6 KiB of UTF-8. The request key derives the message ID. A refusal prints its code and detail, never the generic read diagnostic. |
| Saved permissions | Strictly `GET /api/permission/saved?projectID=<exact selected project>` and `DELETE /api/permission/saved/{id}` are admitted with an explicit project binding. Bare, extra-query, duplicate-query, malformed-project and wrong-project `GET` requests, and every other method or path, are refused as `Invalid` before any request. `Route` fields remain unchanged for journal compatibility. Existing entries are preserved unless a matching grant end removes them. |
| `require_fresh_launch_decision` | Runs in `draft-worker-batch build`, before `initiative-auto start` confirms a grant, and before its resume loop. |
| `grant_finished`, `status_finished` and `end_launch_decision` | Decide the end of a grant from the controller's own states and the status report, and perform the removal. |

## Contracts

- **Rule order.** The later matching rule wins, so each `ask` follows every
  allow of the same agent.
- **Ask patterns.** The runtime matches the raw command text, so the four
  patterns name their words without the spaces between them. The contract
  spells them `*dbsctrctl <command>*`; that spelling can be skipped by a
  double space, and should be corrected at the next Discovery amendment. A
  `dbsctrctl` command whose text merely contains both words also asks.
- **Matching a saved allow.** A saved shell pattern matches when it covers
  one of the commands, as a shell pattern. The runtime remembers an answer as
  a command prefix, `dbsctrctl *` for any `dbsctrctl` command, so that pattern
  covers every dispatch command and the send. A plain pattern and a JSON list
  of words are both read. The pattern is also tested behind each wrapper in
  the helper's list that can start the command written after it: `env`,
  `sudo`, `timeout` and `command`, verified against the installed runtime;
  `exec`, `nohup`, `nice`, `setsid`, `time`, `xargs`, `strace`, `stdbuf`,
  `ionice`, `chrt`, `flock`, `script`, `unbuffer`, `doas`, `pkexec`,
  `systemd-run` and `dbus-run-session`; the shells `sh`, `bash`, `zsh`, `dash`,
  `ksh` and `fish` with `-c`; `su`, `run0`, `busybox`, `watch`, `chroot`,
  `chronic`, `kubectl exec`, `docker run`, `podman run`, `toolbox` and
  `distrobox`; and the run-style launchers of `uv`, `conda`, `micromamba`,
  `pipenv`, `poetry`, `direnv`, `nix`, `nix-shell` and `just`. On the build
  host, seventeen of those installed were run, and each started the command.
  The privileged and container wrappers were not run. `builtin`, `task --`,
  `go run`, `cargo run` and `pipx run` do not start one and are not listed.
  A bare assignment prefix, `VAR=value *`, is recognised by its shape. The
  installed runtime remembers a real one as the command's own name,
  `dbsctrctl *`, which already covers every dispatch command, so the shape
  costs one refusal and guards a runtime that remembers the prefix instead.
  An assignment word typed with quotes is a command name, which starts
  nothing. A double-quoted one counts as the bare shape, because the
  normalisation turns its quotes into spaces, so `"VAR=value" *` reads
  `VAR=value *`. The single-quoted and split-quoted forms, `'VAR=value' *`
  and `VAR"="value *`, are not recognised.
- **Explicit project binding.** A project is one token matching
  `[A-Za-z0-9][A-Za-z0-9._-]{0,127}`. Missing `--project` is a usage refusal;
  malformed selections are held as `project_invalid`, and mismatched or
  ambiguous bindings are held as `project_mismatch`, with zero permission
  writes, deletes or replay. Before a permission decision, verify service
  identity, operator role `swarm`, session `projectID` and coordinator
  directory. Legacy home records without `project` remain readable with
  `state_root` preserved. None of these checks changes the `Route` fields or
  journal schema.
- **Only shell permissions are launch decisions.** A remembered permission of
  another tool is left alone, whatever its pattern, and is never removed. An
  entry whose action is not text is reported as unrecognized.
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
- **Stock permission engine:** twenty-seven cases for the new rules and their
  near misses, including a chained command, one case per Build-family agent,
  and the spacing variants. They run only where the pinned core package is
  selected.
- **Relay module, against a service double:** the send's accepted path, a busy
  recipient, a queued item, a reused key, a fork, a differing read-back, the
  remembered-allow refusal, the text and selection bounds, listing, removal,
  a failed removal, and the two admitted saved-permission routes against bare,
  extra-query, duplicate-query, malformed-project and wrong-project `Invalid`
  refusals before any request. The list against a literal copy of itself, each
  listed wrapper alone against its remembered pattern, the five wrappers that
  do not start a command and the single-quoted and split-quoted assignment
  words, which are not claimed, and the double-quoted assignment word, which
  is. Explicit project tests cover the token rule, missing-project usage
  refusal, `project_invalid`/`project_mismatch` holds with zero permission
  writes, deletes or replay, readback of service identity, role `swarm`,
  session `projectID` and coordinator directory, legacy records without
  `project` keeping `state_root`, and unchanged `Route` fields.
- **Helper:** the supervised refusal and its unreadable case, YOLO skipping
  the check, the grant-end conditions, the status rule, the removal report and
  its failure, the command's receipt and refusal through the real parser, and
  the structure of the helper: each dispatch command consults the launch
  decision before it steps. A remembered permission of another tool is shown
  to block nothing and to survive the removal.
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
- **One answer covers every `dbsctrctl` prompt.** Because the runtime
  remembers by command prefix, removing a remembered allow at the end of a
  grant also returns the operator's other `dbsctrctl` prompts.
- **A grant can end with no later command.** The remembered allow then stays
  until the next dispatch or status command for that grant. In YOLO the next
  grant's first launch would not prompt. Closing that needs a record of the
  remembered allows at grant creation, which is an open decision.
- **Patterns are not an access boundary.** Spacing between words no longer
  skips an ask. Other spellings that the scanner does not reduce to the
  command, or a caller that hides it in a script, are outside what a pattern
  can prove. The supervised check still refuses a remembered allow, but it
  cannot tell whether a prompt was shown.
- **`opencode run` is outside these rules.** Build may still start a session
  directly with it. Whether that needs a prompt is a decision for the
  contract, not for this slice.
- **Wrappers beyond the list, and other spellings.** An allow remembered
  for a wrapper outside that list, for a two-word name such as
  `docker exec`, for a wrapper typed by a path the samples do not use, or
  for a script that hides the command, is not recognised. `find -exec` takes
  its path before the command, so it is not listed. `just --` is listed on
  its documentation, which has `just --command` run a command; it was not
  run, because `just` is not installed on the build host.
- **Listing the shells has a cost.** `bash *` and `sh *` are the likeliest
  remembered patterns in a project. The independent review observed that, in
  this profile, a Plan session is offered `always` for an ordinary command
  such as a shell script, and a Build session is offered `always` for
  anything that asks, including a wrapped dispatch typed directly. While one
  is remembered, a supervised launch and the send refuse, and the status
  command after the last grant removes it.
- **Two requests.** The availability check and the post are separate. A
  recipient that turns busy in between is still posted to, once.
- **Pinned core.** The stock-engine test runs on core 2.0.21. The installed
  runtime is 2.5.1, and the independent review confirmed the expected
  verdicts against it.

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
command in the explicitly bound selected project, and removes every matching
one when a grant ends, reporting each outcome. It never substitutes a
service's different default project for explicit project selection. One send
command posts once to one verified session and reads it back. Owner: OpenCode
control-plane maintainer. Change trigger: a rule, a dispatch command, the
saved-permission routes, project selection or a contract decision.
