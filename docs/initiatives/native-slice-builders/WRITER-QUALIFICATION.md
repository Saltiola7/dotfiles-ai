# Managed worker dispatch on the installed OpenCode

OpenCode upgrades continuously, so the managed writer must not be pinned to
one release. It qualifies by behaviour on whatever service is installed:
each step proves its own effect from native session resources, and an
incompatible release fails closed at that step with a fixed reason instead
of being refused by version number.

## Contract

- **Park.** A dispatched prompt is parked when the session inbox holds exactly
  that message, unchanged, and the session is not active.
- **Release.** Release switches that inbox item to steer delivery and requires
  the native `204`. Released means the item is steering or has left the
  inbox; delivered means it has left the inbox and the session has begun
  processing, shown by a bounded read of its first message. An item that
  leaves without the session starting is never reported as delivered.
- **No event log.** The session event log is not read; its format is not a
  contract. A lost dispatch response is reconciled from the inbox.
- **No version pin.** The writer and helper accept the installed release. A
  grant binds the installed helper code, not the OpenCode version or process,
  so an upgraded or restarted service resumes the same batch. The per-process
  transport still proves the exact service instance for every effect.
- **State aliases.** The credential owner admits a symlink owned by root or
  the user when every component of its resolved target passes the same
  ownership and replaceability checks, and the directory is private itself or
  shielded by a private ancestor. Aliases owned by anyone else stay refused.

## Acceptance

Fixture tests cover park, release, in-flight and delivered observations,
cancelled prompts, lost responses, foreign or altered inbox items and
unowned aliases. An opt-in live check exercises the real writer on the
installed service: one session in a disposable directory, parked, released
and observed delivered. On the Omarchy candidate (OpenCode 2.4.2, aliased
state directory) that check passes without a service restart, and a real
draft-only batch preview gets past service qualification.
