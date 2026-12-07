"""Internal ordinary Begin restart. Never issues or selects new authority."""
from hashlib import sha256
import json
import os
import re
import stat


class Refused(ValueError):
    pass


class FenceRefused(RuntimeError):
    """Owner refused entry before any approval-dependent native effect."""


class FenceEntryRefused(RuntimeError):
    """Native wrapper confirmed the refusal happened on entry."""


def pairs(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise Refused("duplicate field")
    return obj


def read_selected(directory_fd, *, pin, owner, run, repository, scope, now):
    """The parent supplies a trusted dirfd and pin, not a caller path."""
    try:
        directory = os.fstat(directory_fd)
        if (not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid()
                or stat.S_IMODE(directory.st_mode) != 0o700):
            raise Refused("not protected custody")
        flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open("selection.json", flags, dir_fd=directory_fd), "rb") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != directory.st_uid
                    or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
                raise Refused("not protected selection")
            raw = stream.read(2049)
        if len(raw) > 2048 or sha256(raw).hexdigest() != pin:
            raise Refused("checkpoint pin changed")
        doc = json.loads(raw, object_pairs_hook=pairs)
        current = dict(owner=owner, run=run, repository=repository, scope=scope, uid=os.getuid())
        if (type(doc) is not dict
                or doc.keys() != (current.keys() | {"expires_at", "selected_receipt"})
                or type(doc["uid"]) is not int
                or type(doc["expires_at"]) is not int or not now < doc["expires_at"]
                or any(doc[k] != v for k, v in current.items())
                or not isinstance(doc["selected_receipt"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", doc["selected_receipt"])):
            raise Refused("checkpoint binding unavailable")
        return doc["selected_receipt"]
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        raise Refused("checkpoint_unavailable") from exc


def resume(*, checkpoint_fd, checkpoint_pin, operator, run, repository, clock,
           review, reuse_preflight, register, scope_digest, launch_digest):
    """Run under a qualified checkpoint owner. Never return private Begin inputs."""
    if checkpoint_fd is None or checkpoint_pin is None:
        return {"status": "retained_authority_unavailable"}
    try:
        reviewed = review()
        scope = reviewed["discovery_scope"]
        plan = dict(reviewed["plan"])
        scope_id = scope_digest(scope)
        if (reviewed["schema_version"] != 1 or plan["discovery_scope_digest"] != scope_id
                or "discovery_approval_digest" in plan
                or reviewed["launch_digest"] != launch_digest(plan)):
            return {"status": "invalid_preflight"}
        selected = read_selected(checkpoint_fd, pin=checkpoint_pin, owner=operator,
                                 run=run, repository=repository, scope=scope_id, now=clock())
    except Refused:
        return {"status": "retained_authority_unavailable"}
    except (KeyError, OSError, RuntimeError, TypeError, ValueError):
        return {"status": "preflight_unavailable"}

    try:
        checked = reuse_preflight(selected)
        authorized = dict(checked["plan"])
        digest = launch_digest(authorized)
        if (checked["schema_version"] != 1 or checked["launch_digest"] != digest
                or authorized.pop("discovery_approval_digest", None) != selected):
            return {"status": "invalid_preflight"}
        if authorized != plan:
            return {"status": "scope_or_launch_changed"}
    except (KeyError, OSError, RuntimeError, TypeError, ValueError):
        return {"status": "retained_authority_unavailable"}

    try:
        if read_selected(checkpoint_fd, pin=checkpoint_pin, owner=operator, run=run,
                         repository=repository, scope=scope_id, now=clock()) != selected:
            return {"status": "retained_authority_unavailable"}
    except Refused:
        return {"status": "retained_authority_unavailable"}

    try:
        register(selected, digest)
    except FenceEntryRefused:
        return {"status": "host_authority_unavailable"}
    except (KeyError, OSError, RuntimeError, TypeError, ValueError):
        # Begin can fail after worktree changes. Do not claim a clean stop or retry.
        return {"status": "registration_unconfirmed"}
    return {"status": "registered"}
