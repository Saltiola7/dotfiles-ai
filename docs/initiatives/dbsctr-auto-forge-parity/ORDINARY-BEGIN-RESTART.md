# Ordinary Begin restart

The native internal function `ordinary_begin_restart` composes existing ordinary
Begin for local and Draft PR scopes. It is not a new CLI command, watcher, approval
issuer, or managed Auto grant. Call it only from a qualified, single-threaded
coordinator process that owns the private restart context.

The owner supplies a protected directory FD, an independently retained checkpoint
content hash, current operator and run identity, a clock, and the parsed ordinary
Begin arguments for the selected checkout. It must not accept these as agent
assertions. The private checkpoint holds one previously selected opaque receipt,
bound to UID, operator, run, repository, exact native scope digest and expiry.
The receiver checks ownership, mode, link count, content pin and field uniqueness.
No public output contains a checkpoint path, receipt reference, or launch digest.

1. Without a checkpoint descriptor and pin, stop without invoking Begin.
2. Obtain a native review preflight. Resolve the checkpoint against that scope and
   run the native reuse preflight using the saved receipt. The preflight can fetch
   comparison refs as normal, but does not register.
3. Compare both exact launch plans after removing only the receipt field. Check the
   checkpoint again for drift or expiry. Call ordinary Begin once with the receipt
   and current authorized launch digest. Begin rechecks authority and owns the
   registration lock and record.
4. Missing or invalid authority never prompts, searches for another receipt, or
   falls back to caller-confirmed consent. If the registration call errors, return
   `registration_unconfirmed` and reconcile native state before retrying. Do not
   assume no worktree changes occurred after the mutation boundary was entered.

The function is not automatically wired to startup. Existing managed
`InitiativeService.resume` loads a different grant type and is intentionally
unchanged. Deployment requires an ordinary-Begin owner to supply the protected
checkpoint and invoke this function on restart. Fresh approval capture remains
outside this change.

Validate with `python3 -m pytest -q tests/test_ordinary_begin_restart.py
tests/test_discovery_approval_reuse.py`. The restart test uses only a disposable
native checkout and a synthetic schema-compatible receipt. It does not issue or
read real operator consent.
