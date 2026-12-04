"""A bounded, operator-issued run authorization for VM-resident execution (INT-099a).

The file replaces the lifecycle-CLI cycle check for the vm-local owner kind only. The
runner treats expiry, removal or a digest change as cancellation (exact stop, no new
lane) and never extends the authorization. It holds no other authority and carries no
credentials.
"""
import re
from datetime import datetime, timezone

from . import remote_engine, runner

FIELDS = {"schema_version", "cycle_id", "enrollment_digest", "snapshot_id", "request_id", "expires_at"}
BINDING_FIELDS = {"enrollment_digest", "request_id"}
SNAPSHOT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}\Z")  # a git commit or tree id


def _fail(code):
    raise runner.ValidationError("run_authorization_" + code)


def load(path):
    value = runner.read_private(runner.no_alias(path))
    runner.closed(value, FIELDS, FIELDS)
    runner.identifier(value["cycle_id"])
    runner.identifier(value["request_id"])
    if runner.DIGEST.fullmatch(value["enrollment_digest"]) is None:
        _fail("invalid_digest")
    if SNAPSHOT.fullmatch(value["snapshot_id"]) is None:
        _fail("invalid_digest")
    if not isinstance(value["expires_at"], str):
        _fail("expiry_invalid")
    try:
        expires = datetime.fromisoformat(value["expires_at"])
    except ValueError:
        _fail("expiry_invalid")
    if expires.tzinfo is None or expires.utcoffset() is None:
        _fail("expiry_invalid")
    return value


def expired(value):
    moment = datetime.fromisoformat(value["expires_at"])
    return datetime.now(timezone.utc) >= moment


def open_check(enrollment, binding=None):
    """Decide openness for the vm-local owner kind; None when that kind does not apply."""
    carrier = enrollment.get("adapter_config") if isinstance(enrollment, dict) else None
    carrier = carrier.get("remote_engine") if isinstance(carrier, dict) else None
    if not isinstance(carrier, dict) or carrier.get("owner_kind") != remote_engine.OWNER_KIND_VM_LOCAL:
        return None
    try:
        value = load(carrier["run_authorization"])
    except (KeyError, OSError, ValueError):
        return False  # removal or an unreadable/invalid file is a closed state, never an error
    if value["cycle_id"] != enrollment.get("cycle_id") or expired(value):
        return False
    if binding is not None:
        runner.closed(binding, BINDING_FIELDS, BINDING_FIELDS)
        if (value["enrollment_digest"] != binding["enrollment_digest"]
                or value["request_id"] != binding["request_id"]):
            return False
    return True
