---
description: Open once, or reuse or reattach, this host's one Swarm coordinator. Starts nothing at install or on other commands.
---

Run `swarm-home open --project <projectID>` once, adding the operator's directory argument if there is one, and report its JSON result to the operator. The project must be supplied explicitly; do not infer one from the service default, current directory or environment.

- `opened`, `reused` or `reattached`: name the session, the pane and the directory. Report it as the host's coordinator.
- `held`: report the reason and the detail, and change nothing. Do not retry by starting an agent yourself.
- `references` or `no_coordinator`: report that Herdr is absent and start nothing.

This command grants nothing. Do not start more than one coordinator.

$ARGUMENTS
