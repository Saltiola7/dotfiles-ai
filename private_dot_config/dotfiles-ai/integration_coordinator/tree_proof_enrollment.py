"""Signed tree-proof policy admission, independent of the candidate checkout."""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

from . import lifecycle


NAMESPACE = "dotfiles-ai.tree-proof-enrollment@v1"
ISSUER = "dotfiles-ai-tree-proof"
MAX_POLICY = 256 * 1024
MAX_VERIFIER = 64 * 1024 * 1024
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
SHA = re.compile(r"[a-f0-9]{64}")
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}")
PROFILE = re.compile(r"docs/specs/[A-Za-z0-9_-]+/PROFILE\.md")
IDENTITY = {"repository", "profile", "authority_id"}
REVOCATION = {"policy_serial", "min_valid_serial", "revoked_serials", "valid_from", "valid_until"}
RUNTIME = {"check_plan_digest", "environment_digest", "toolchain_digest", "checks", "producer", "verifier_version"}
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
# Linux UAPI values, also for Python builds compiled without these names.
F_ADD_SEALS = getattr(fcntl, "F_ADD_SEALS", 1033)
IMMUTABLE_SEALS = (
    getattr(fcntl, "F_SEAL_SEAL", 0x01)
    | getattr(fcntl, "F_SEAL_SHRINK", 0x02)
    | getattr(fcntl, "F_SEAL_GROW", 0x04)
    | getattr(fcntl, "F_SEAL_WRITE", 0x08)
)


def require(condition):
    if not condition:
        raise ValueError("invalid signed tree proof enrollment")


def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def document(raw):
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=lifecycle.no_duplicates)
    require(isinstance(value, dict) and type(value.get("schema_version")) is int and value["schema_version"] == 1)
    return value


def safe_directory(info, uid):
    return (stat.S_ISDIR(info.st_mode) and info.st_uid in (0, uid) and not info.st_mode & 0o022)


@contextmanager
def open_file(path, checkout, uid, limit, *, modes=None, executable=False):
    """Resolve beneath opened directory inodes; never follow an alias."""
    require(path.anchor == "/" and ".." not in path.parts and not path.is_relative_to(checkout.resolve()))
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    directory = os.open("/", directory_flags)
    try:
        require(safe_directory(os.fstat(directory), uid))
        for part in path.parts[1:-1]:
            fd = os.open(part, directory_flags, dir_fd=directory)
            os.close(directory)
            directory = fd
            require(safe_directory(os.fstat(directory), uid))
        fd = os.open(path.name, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            owners = (0, uid) if executable else (uid,)
            require(stat.S_ISREG(info.st_mode) and info.st_uid in owners and info.st_nlink == 1
                    and not info.st_mode & 0o6022 and 0 < info.st_size <= limit
                    and (modes is None or stat.S_IMODE(info.st_mode) in modes)
                    and (not executable or info.st_mode & 0o111))
            yield stream
            after = os.fstat(fd)
            require((after.st_size, after.st_mtime_ns, after.st_ctime_ns)
                    == (info.st_size, info.st_mtime_ns, info.st_ctime_ns))
    finally:
        os.close(directory)


def bounded_read(stream, limit):
    data = stream.read(limit + 1)
    require(0 < len(data) <= limit)
    return data


def identity(item):
    require(matches(REPOSITORY, item["repository"]) and matches(PROFILE, item["profile"])
            and matches(ID, item["authority_id"]))
    return item["repository"].lower(), item["profile"]


def serial(value):
    return type(value) is int and 0 < value < 2**53


def current(item, now, parse_time):
    floor, number, revoked = (item[name] for name in ("min_valid_serial", "policy_serial", "revoked_serials"))
    require(serial(floor) and serial(number) and floor <= number and isinstance(revoked, list)
            and len(revoked) <= 256 and all(serial(value) for value in revoked)
            and revoked == sorted(set(revoked)) and number not in revoked
            and parse_time(item["valid_from"]) <= parse_time(now) < parse_time(item["valid_until"]))


def policy_projection(raw_profile, plan):
    """Only the closed fenced declaration carries validation policy authority."""
    lines = raw_profile.decode("utf-8").splitlines()
    marker = "```dbsctr-validation-policy"
    require(lines.count(marker) == 1)
    start = lines.index(marker) + 1
    end = lines.index("```", start)
    policy = document("\n".join(lines[start:end]).encode())
    require(set(policy) == RUNTIME | {"schema_version", "gates", "evidence_policy", "graphify"}
            and policy["gates"] == {gate: item["applicability"] for gate, item in plan["gates"].items()}
            and canonical(policy["evidence_policy"]) == canonical(plan.get("evidence_policy"))
            and canonical(policy["graphify"]) == canonical(plan.get("graphify"))
            and all(matches(SHA, policy[field]) for field in (
                "check_plan_digest", "environment_digest", "toolchain_digest"))
            and all(matches(ID, policy[field]) for field in ("producer", "verifier_version")))
    checks = policy["checks"]
    require(isinstance(checks, list) and 3 <= len(checks) <= 256 and all(matches(ID, name) for name in checks)
            and checks == sorted(set(checks)) and {"tests", "coverage", "typing"} <= set(checks))
    return policy


def authorize_signature(anchor, allowed, signature, payload):
    key = bounded_read(anchor, 2048).split()
    require(len(key) == 2 and key[0] == b"ssh-ed25519"
            and re.fullmatch(rb"[A-Za-z0-9+/]+={0,2}", key[1]))
    expected = f'{ISSUER} namespaces="{NAMESPACE}" '.encode() + b" ".join(key) + b"\n"
    require(bounded_read(allowed, 4096) == expected)
    allowed.seek(0)
    allowed_fd, signature_fd = allowed.fileno(), signature.fileno()
    result = subprocess.run(
        ["/usr/bin/ssh-keygen", "-Y", "verify", "-f", f"/proc/self/fd/{allowed_fd}",
         "-I", ISSUER, "-n", NAMESPACE, "-s", f"/proc/self/fd/{signature_fd}"],
        pass_fds=(allowed_fd, signature_fd), input=payload, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, cwd="/", env=ENV, timeout=5)
    require(result.returncode == 0)


def select(trust, bundles, uid, checkout, repository, profile, declaration, raw_profile, plan, now, parse_time):
    modes = {0o400, 0o444}
    # Current authority is distributed independently, never taken from the
    # candidate or writable bundle store. Absence of a matching entry does
    # not silently admit a signed declaration.
    with open_file(trust / "current.json", checkout, uid, MAX_POLICY, modes=modes) as stream:
        catalog = document(bounded_read(stream, MAX_POLICY))
    require(set(catalog) == {"schema_version", "enrollments"} and isinstance(catalog["enrollments"], list)
            and len(catalog["enrollments"]) <= 256)
    selected = None
    seen = set()
    for entry in catalog["enrollments"]:
        require(isinstance(entry, dict) and set(entry) == IDENTITY | REVOCATION | {"policy_sha256"}
                and matches(SHA, entry["policy_sha256"]))
        key = identity(entry)
        require(key not in seen)
        seen.add(key)
        if key == (repository.lower(), profile["path"]):
            selected = entry
    if selected is None:
        require(declaration is None or declaration["schema_version"] == 1)
        return None
    require(declaration is not None and declaration["schema_version"] == 2
            and declaration["authority_id"] == selected["authority_id"])
    current(selected, now, parse_time)
    bundle_id = selected["policy_sha256"]
    user = os.getuid()
    with open_file(bundles / (bundle_id + ".json"), checkout, user, MAX_POLICY, modes={0o400, 0o600}) as bundle:
        raw = bounded_read(bundle, MAX_POLICY)
    require(hashlib.sha256(raw).hexdigest() == bundle_id)
    bundle = document(raw)
    require(set(bundle) == IDENTITY | REVOCATION | {
        "schema_version", "validation_policy", "verifier", "verifier_sha256"})
    current(bundle, now, parse_time)
    require(all(bundle[field] == selected[field] for field in IDENTITY | REVOCATION)
            and isinstance(bundle["verifier"], str) and matches(SHA, bundle["verifier_sha256"]))
    with (
        open_file(trust / "issuer.pub", checkout, uid, 2048, modes=modes) as anchor,
        open_file(trust / "allowed_signers", checkout, uid, 4096, modes=modes) as allowed,
        open_file(bundles / (bundle_id + ".sig"), checkout, user, 16 * 1024, modes={0o400, 0o600}) as signature,
    ):
        authorize_signature(anchor, allowed, signature, raw)
    profile_bytes = raw_profile()
    projection = policy_projection(profile_bytes, plan)
    projection_digest = hashlib.sha256(canonical(projection)).hexdigest()
    require(canonical(bundle["validation_policy"]) == canonical(projection)
            and projection_digest == declaration["validation_policy_digest"]
            and projection["check_plan_digest"] == declaration["check_plan_digest"])
    policy = {**{field: bundle[field] for field in IDENTITY | {"verifier", "verifier_sha256"}},
              **{field: projection[field] for field in RUNTIME}, "profile_blob": profile["blob"],
              "profile_sha256": hashlib.sha256(profile_bytes).hexdigest(), "signed_enrollment": bundle_id,
              "policy_serial": selected["policy_serial"]}
    with sealed_verifier(policy, checkout):
        pass
    return policy


@contextmanager
def sealed_verifier(policy, checkout):
    """Snapshot verified bytes to an immutable executable FD before spawning."""
    path = Path(policy["verifier"])
    flags = os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING
    fd = os.memfd_create("dbsctr-tree-proof-verifier", flags)
    try:
        digest = hashlib.sha256()
        remaining = MAX_VERIFIER
        with open_file(path, checkout, os.getuid(), MAX_VERIFIER, executable=True) as installed:
            with os.fdopen(os.dup(fd), "wb") as snapshot:
                while chunk := installed.read(64 * 1024):
                    remaining -= len(chunk)
                    require(remaining >= 0)
                    digest.update(chunk)
                    snapshot.write(chunk)
        require(digest.hexdigest() == policy["verifier_sha256"])
        os.fchmod(fd, 0o500)
        fcntl.fcntl(fd, F_ADD_SEALS, IMMUTABLE_SEALS)
        os.lseek(fd, 0, os.SEEK_SET)
        yield fd
    finally:
        os.close(fd)
