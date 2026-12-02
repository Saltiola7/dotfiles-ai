"""The managed owner-side provider of one enrolled Forgejo consumer repository.

Standalone on purpose. The controller copies these bytes and runs them as
``python -I -B`` with one bounded JSON invocation on standard input, the
lifecycle's private custody as the working directory, and an exact environment
that names the service credential directory by path. Isolated mode lets the
program import nothing from its package, so it needs only the standard library.

Inputs, in the order they are trusted:

- the invocation: the envelope and one operation's request, each validated
  against an exact field set before anything is read or sent;
- the controller's own recipe, ``initiative-runtime.json`` in custody: every
  identity comes from there, and none is written into this file;
- the controller's claim records under ``forgejo-initiative/<activation>/``: a
  write is served only for a source the controller has claimed;
- the service credential directory: the operator's write token, read at the
  moment of use and handed to git through a helper that carries its path.

Server objects are read from a private object store that the program fetches
into custody, with replacement objects disabled. A feature head is pushed from
that store, with the controller's checkout objects supplied for that one
command only, so nothing runs inside the checkout's configuration. The guard's
grant reaches the server through the installed harness over the existing SSH
trust, on standard input; no program is transferred.

Every refusal is one fixed code on standard error and a non-zero exit. No path,
token, native response or identity is ever printed.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import stat
import subprocess
import sys
import tempfile
import time
from urllib import error as urlerror
from urllib import request as urlrequest
from urllib.parse import quote, urlsplit

MAX_BYTES = 512 * 1024
MAX_INTEGER = (1 << 53) - 1
VERSION = "15.0.10"
CREDENTIAL_VARIABLE = "DBSCTR_CREDENTIALS_DIRECTORY"
CREDENTIAL_NAMES = frozenset({"forgejo-operator", "forgejo-ci"})
OPERATOR_CREDENTIAL = "forgejo-operator"
RECIPE = "initiative-runtime.json"
CLAIMS = "forgejo-initiative"
STORE = "forgejo-objects"
EXECUTIONS = "forgejo-ci"
SERVER_REFS = "refs/dbsctr/server"
GRANT_CEILING = 86400
CLAIM_KINDS = ("source", "push-claim", "publication-claim", "admission", "reservation", "merge-claim", "grant")
BINDING_FIELDS = frozenset({"origin", "repository", "repository_id", "git_account", "api_account", "version"})
BLOCK_FIELDS = frozenset({"binding", "target_ref", "root_oid", "actor_id", "operator_id", "guard_digest",
                          "dispatcher_digest", "policy_digest", "checks", "bridge_digest", "draft_prefixes",
                          "kind", "provider_program", "credentials", "server"})
SERVER_FIELDS = frozenset({"account", "port", "identity", "known_hosts"})
GUARD_CHECKS = frozenset({"config", "generated_hooks", "guard", "wrapper"})
BRANCH = r"[A-Za-z0-9][A-Za-z0-9._/-]{0,254}"
ACCOUNT = r"[A-Za-z0-9][A-Za-z0-9._-]{0,126}"
PATH = r"/[^\x00-\x1f]{1,4095}"
WRITER = '"$HOME/.local/bin/pi-forgejo-guard" --repository'
SSH = "/usr/bin/ssh"
# Nothing inherited, no configuration file, no agent, no forwarding, no sharing, no proxy.
SSH_OPTIONS = (
    "-T", "-F", "/dev/null", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "IdentitiesOnly=yes",
    "-o", "IdentityAgent=none", "-o", "GlobalKnownHostsFile=none", "-o", "ClearAllForwardings=yes",
    "-o", "ForwardAgent=no", "-o", "ForwardX11=no",
    "-o", "PermitLocalCommand=no", "-o", "ControlMaster=no", "-o", "ControlPath=none", "-o", "ProxyCommand=none",
    "-o", "ProxyJump=none", "-o", "CanonicalizeHostname=no", "-o", "UpdateHostKeys=no",
    "-o", "PasswordAuthentication=no", "-o", "KbdInteractiveAuthentication=no", "-o", "GSSAPIAuthentication=no",
    "-o", "PreferredAuthentications=publickey", "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=10",
    "-o", "ServerAliveCountMax=1",
)
# No helper from any configuration file, no hook, certificates verified, objects checked on transfer.
GIT_OPTIONS = ("-c", "core.hooksPath=/dev/null", "-c", "http.sslVerify=true",
               "-c", "http.followRedirects=false", "-c", "transfer.fsckObjects=true")
GIT_ENVIRONMENT = {
    "PATH": "/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C", "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_ATTR_NOSYSTEM": "1", "GIT_NO_REPLACE_OBJECTS": "1",
    "GIT_ALLOW_PROTOCOL": "https", "GIT_OPTIONAL_LOCKS": "0",
}
SSH_ENVIRONMENT = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C"}


class Refusal(Exception):
    """One fixed diagnostic code; never a path, a token or a native detail."""


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")


def _identity(value: object) -> str:
    """The controller's content identity of a decoded record: the digest of its canonical form."""
    return hashlib.sha256(_canonical(value)).hexdigest()


def _pairs(pairs: list[tuple[str, object]]) -> dict:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise Refusal("duplicate_field")
    return value


def _constant(_value: str) -> object:
    raise Refusal("invalid_number")


def _decode(raw: bytes | str) -> object:
    """Decode JSON that has unique keys and no floating-point or non-finite number."""
    try:
        return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_constant, parse_float=_constant)
    except (ValueError, RecursionError):
        raise Refusal("invalid_json") from None


def _object(value: object, keys: set[str] | frozenset[str]) -> dict:
    if type(value) is not dict or set(value) != keys:
        raise Refusal("invalid_fields")
    return value


def _pattern(value: object, pattern: str) -> str:
    if type(value) is not str or re.fullmatch(pattern, value) is None:
        raise Refusal("invalid_value")
    return value


def _same(left: object, right: object) -> bool:
    return _canonical(left) == _canonical(right)


def _oid(value: object, width: int) -> str:
    oid = _pattern(value, rf"[0-9a-f]{{{width}}}")
    if not oid.strip("0"):
        raise Refusal("invalid_object_id")
    return oid


def _digest(value: object) -> str:
    return _pattern(value, r"[0-9a-f]{64}")


def _integer(value: object) -> int:
    if type(value) is not int or not 0 < value <= MAX_INTEGER:
        raise Refusal("invalid_integer")
    return value


def _branch(ref: object) -> str:
    """One head reference of this repository; return its branch name."""
    if type(ref) is not str or not ref.startswith("refs/heads/"):
        raise Refusal("invalid_ref")
    branch = ref[len("refs/heads/"):]
    if (re.fullmatch(BRANCH, branch) is None or branch.endswith(("/", ".lock"))
            or any(part in ("", ".", "..") for part in branch.split("/"))):
        raise Refusal("invalid_ref")
    return branch


def _private_directory(path: Path) -> None:
    try:
        info = path.lstat()
    except OSError:
        raise Refusal("custody_unavailable") from None
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise Refusal("custody_invalid")


def _private_file(path: Path, limit: int = MAX_BYTES) -> bytes:
    """Read one owner-only regular file. A link, another owner or any group bit is a refusal."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                    or info.st_mode & 0o077 or info.st_size > limit):
                raise Refusal("private_file_invalid")
            raw = stream.read(limit + 1)
    except OSError:
        raise Refusal("private_file_unavailable") from None
    if len(raw) > limit:
        raise Refusal("private_file_invalid")
    return raw


def _write_private(path: Path, raw: bytes) -> None:
    """Place one immutable owner-only file. An identical file already there is left as it is."""
    descriptor, name = tempfile.mkstemp(dir=path.parent)
    temporary = Path(name)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            if _private_file(path) != raw:
                raise Refusal("record_conflict") from None
    except OSError:
        raise Refusal("custody_unavailable") from None
    finally:
        temporary.unlink(missing_ok=True)


def credential_root() -> Path:
    """The service manager's per-user credential root; one user unit's directory lies directly below it."""
    return Path("/run/user") / str(os.getuid()) / "credentials"


def credential_directory(location: object) -> Path:
    """Bind the service credential directory given by path: check it and list its names; read no token."""
    try:
        root = credential_root()
        if not isinstance(location, str) or re.fullmatch(re.escape(str(root)) + r"/[A-Za-z0-9][A-Za-z0-9._-]{0,200}\.service",
                                                          location) is None:
            raise ValueError()
        path = Path(location)
        if path.resolve(strict=True) != path:
            raise ValueError()
        for ancestor in (root.parent, root, path):
            info = ancestor.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
                raise ValueError()
        if stat.S_IMODE(path.lstat().st_mode) != 0o500:
            raise ValueError()
        names = sorted(os.listdir(path))
    except (OSError, RuntimeError, ValueError, TypeError):
        raise Refusal("credential_directory_invalid") from None
    if set(names) != CREDENTIAL_NAMES:
        raise Refusal("credential_directory_invalid")
    return path


def enrollment(custody: Path) -> dict:
    """Read the controller's recipe from custody. Only a consumer block enrols this program."""
    recipe = _decode(_private_file(custody / RECIPE))
    if type(recipe) is not dict or recipe.get("schema_version") != 5 or type(recipe.get("forgejo")) is not dict:
        raise Refusal("recipe_invalid")
    value = recipe["forgejo"]
    if (not BLOCK_FIELDS <= set(value) <= BLOCK_FIELDS | {"pull_request_title"} or value["kind"] != "consumer"
            or _pattern(value["provider_program"], r"[a-z][a-z0-9_]*\.py") is None):
        raise Refusal("recipe_invalid")
    binding = _object(value["binding"], BINDING_FIELDS)
    _integer(binding["repository_id"])
    origin = _pattern(binding["origin"], r"https://[a-z0-9.-]+(?::[1-9][0-9]{0,4})?")
    if origin.endswith(":443"):
        origin = origin.removesuffix(":443")
        binding = {**binding, "origin": origin}
    try:
        parsed = urlsplit(origin)
        hostname, port = parsed.hostname, parsed.port
    except ValueError:
        hostname, port = None, None
    if (hostname is None or len(hostname) > 253 or binding["version"] != VERSION
            or any(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) is None
                   for label in hostname.split("."))
            or re.fullmatch(ACCOUNT + "/" + ACCOUNT, binding["repository"]) is None
            or any(re.fullmatch(ACCOUNT, binding[name]) is None for name in ("git_account", "api_account"))):
        raise Refusal("recipe_invalid")
    target = _branch(value["target_ref"])
    width = len(_pattern(value["root_oid"], r"[0-9a-f]{40}|[0-9a-f]{64}"))
    actor, operator = _integer(value["actor_id"]), _integer(value["operator_id"])
    for name in ("guard_digest", "dispatcher_digest", "policy_digest", "bridge_digest"):
        _digest(value[name])
    checks = value["checks"]
    if type(checks) is not list or not 1 <= len(checks) <= 512:
        raise Refusal("recipe_invalid")
    for check in checks:
        _object(check, {"context", "creator_id", "producer_digest", "definition_digest"})
        _pattern(check["context"], r"[^\x00-\x1f\x7f-\x9f]{1,512}")
        _integer(check["creator_id"])
        _digest(check["producer_digest"])
        _digest(check["definition_digest"])
    server = _object(value["server"], SERVER_FIELDS)
    if _integer(server["port"]) > 65535:
        raise Refusal("recipe_invalid")
    for name in ("identity", "known_hosts"):
        location = _pattern(server[name], r'/[^\x00-\x1f"\\%]{1,4095}')
        if ".." in PurePosixPath(location).parts:
            raise Refusal("recipe_invalid")
    title = value.get("pull_request_title")
    if title is not None and (type(title) is not str or not 1 <= len(title) <= 120 or not title.isprintable()):
        raise Refusal("recipe_invalid")
    return {
        "binding": binding, "repository": binding["repository"], "hostname": hostname,
        "host": hostname if port is None else f"{hostname}:{port}", "target_ref": "refs/heads/" + target,
        "width": width, "actor_id": actor, "operator_id": operator, "root_oid": value["root_oid"],
        "guard_digest": value["guard_digest"], "dispatcher_digest": value["dispatcher_digest"],
        "policy_digest": value["policy_digest"], "checks": checks,
        "check_plan_digest": _identity({"binding": binding, "target_ref": "refs/heads/" + target,
                                        "policy_digest": value["policy_digest"], "checks": checks}),
        "server": {"account": _pattern(server["account"], ACCOUNT), "port": server["port"],
                   "identity": server["identity"], "known_hosts": server["known_hosts"]},
        "title": title,
    }


def claims(custody: Path, fixture: str) -> dict[str, dict[str, dict]]:
    """Every claim record written for this activation family, by activation: the controller's and this program's own."""
    root = custody / CLAIMS
    if root.is_symlink():
        raise Refusal("custody_invalid")
    if not root.exists():
        return {}
    _private_directory(root)
    found: dict[str, dict[str, dict]] = {}
    for activation in sorted(os.listdir(root)):
        if re.fullmatch(r"[0-9a-f]{64}", activation) is None:
            continue
        _private_directory(root / activation)
        records: dict[str, dict] = {}
        for kind in CLAIM_KINDS:
            path = root / activation / f"{kind}.json"
            if path.is_symlink():
                raise Refusal("custody_invalid")
            if not path.exists():
                continue
            value = _object(_decode(_private_file(path)), {"activation", "fixture", "value"})
            if (value["activation"], value["fixture"]) != (activation, fixture) or type(value["value"]) is not dict:
                raise Refusal("claim_changed")
            records[kind] = value["value"]
        found[activation] = records
    return found


class _NoRedirect(urlrequest.HTTPRedirectHandler):
    def redirect_error(self, req, fp, code, msg, headers, newurl):
        return None


class Native:
    """The three server channels: bounded HTTP, the object store and the SSH trust."""

    def __init__(self, scope: dict, custody: Path, credentials: Path, *, remote: str | None = None) -> None:
        self.scope, self.custody, self.credentials = scope, custody, credentials
        self.origin = scope["binding"]["origin"]
        self.store = custody / STORE
        # The remote always derives from the recipe; a local repository is a test's injection.
        self.remote = remote or self.origin + "/" + scope["repository"] + ".git"
        self._token: str | None = None

    def token(self) -> str:
        """The operator's write token, read from the credential directory when first needed."""
        if self._token is None:
            try:
                raw = _private_file(self.credentials / OPERATOR_CREDENTIAL, 4098)
                token = raw.removesuffix(b"\r\n").removesuffix(b"\n").decode("utf-8")
            except UnicodeDecodeError:
                raise Refusal("credential_invalid") from None
            if not 0 < len(token) <= 4096 or not all(33 <= ord(character) < 127 for character in token):
                raise Refusal("credential_invalid")
            self._token = token
        return self._token

    def _credential(self) -> dict[str, str]:
        """The helper for one git command, through git's own configuration channel: never a file, never the token.

        The shell function answers one host only, so a rewritten URL cannot draw the token elsewhere.
        """
        self.token()  # Validate the same owner-only file the helper will read.
        helper = ("!f() { [ \"$1\" = get ] || return 0; h=; p=; "
                  "while IFS= read -r l; do case \"$l\" in host=*) h=${l#host=};; protocol=*) p=${l#protocol=};; esac; done; "
                  f'[ "$p" = https ] && [ "$h" = "{self.scope["host"]}" ] || return 0; '
                  f"u=$(cat -- {shlex.quote(str(self.credentials / OPERATOR_CREDENTIAL))}) || return 0; "
                  f"printf 'username=%s\\npassword=%s\\n' '{self.scope['binding']['git_account']}' \"$u\"; }}; f")
        return {"GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "credential.helper", "GIT_CONFIG_VALUE_0": "",
                "GIT_CONFIG_KEY_1": "credential.helper", "GIT_CONFIG_VALUE_1": helper}

    def http(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict[str, str], object]:
        """One request to the repository's forge with the operator's token: no redirect, no proxy, bounded."""
        headers = {"Accept": "application/json", "Authorization": "token " + self.token()}
        data = None
        if body is not None:
            data, headers["Content-Type"] = _canonical(body), "application/json"
        request = urlrequest.Request(self.origin + path, data=data, method=method, headers=headers)
        opener = urlrequest.build_opener(urlrequest.ProxyHandler({}), _NoRedirect())
        try:
            try:
                with opener.open(request, timeout=10) as response:
                    status, reply, raw = response.status, response.headers, response.read(MAX_BYTES + 1)
            except urlerror.HTTPError as error:
                status, reply, raw = error.code, error.headers, error.read(MAX_BYTES + 1)
                error.close()
        except (OSError, ValueError):
            raise Refusal("http_unavailable") from None
        if len(raw) > MAX_BYTES:
            raise Refusal("http_unbounded")
        kept = {key.lower(): value for key, value in (reply.items() if reply is not None else ())
                if key.lower() in {"link", "x-total-count"} and isinstance(value, str) and len(value) <= 8192
                and "\n" not in value and "\r" not in value}
        value = _decode(raw) if status < 300 and raw.strip() else None
        if status == 409 and method == "POST" and path.endswith("/merge"):
            try:
                value = _decode(raw)
            except Refusal:
                pass
        return status, kept, value

    def _run(self, *arguments: str, extra: dict[str, str] | None = None,
             checkout: str | None = None) -> tuple[int, str]:
        """Run git with an exact environment; whatever it creates in custody is owner-only."""
        command = ["git", *(("-C", checkout) if checkout else ("--git-dir", str(self.store))), *GIT_OPTIONS, *arguments]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=20, check=False,
                                    env={**GIT_ENVIRONMENT, **(extra or {})}, cwd=self.custody, umask=0o077)
        except (OSError, subprocess.SubprocessError):
            raise Refusal("git_unavailable") from None
        return result.returncode, result.stdout

    def _git(self, *arguments: str, extra: dict[str, str] | None = None, checkout: str | None = None) -> str:
        """Run git and return its output; a non-zero exit is one refusal without detail."""
        code, output = self._run(*arguments, extra=extra, checkout=checkout)
        if code:
            raise Refusal("git_refused")
        return output

    def _prepare(self) -> None:
        """The private object store exists and carries no graft, shallowness or alternate."""
        if self.store.is_symlink():
            raise Refusal("custody_invalid")
        self.store.mkdir(mode=0o700, exist_ok=True)
        _private_directory(self.store)
        if any((self.store / name).exists() or (self.store / name).is_symlink()
               for name in ("info/grafts", "shallow", "objects/info/alternates")):
            raise Refusal("store_substituted")
        if not (self.store / "HEAD").is_file():
            algorithm = "sha1" if self.scope["width"] == 40 else "sha256"
            self._git("init", "--bare", "--quiet", f"--object-format={algorithm}")

    def refs(self, wanted: list[str]) -> dict[str, str]:
        """The server's current values of exactly these references; an absent one is missing."""
        self._prepare()
        output = self._git("ls-remote", "--refs", "--", self.remote, *wanted, extra=self._credential())
        found = {}
        for line in output.splitlines():
            oid, _, ref = line.partition("\t")
            if ref in wanted and re.fullmatch(rf"[0-9a-f]{{{self.scope['width']}}}", oid) is not None:
                found[ref] = oid
        return found

    def fetch(self, refs: list[str]) -> None:
        """Bring exactly these server heads and pull heads into the private store."""
        self._prepare()
        self._git("fetch", "--no-tags", "--no-recurse-submodules", "--no-write-fetch-head", "--", self.remote,
                  *(f"+{ref}:{SERVER_REFS}/{ref}" for ref in refs), extra=self._credential())

    def object(self, oid: str) -> dict:
        """One raw commit: its ordered parents and its tree, with replacement objects disabled."""
        if str(self._git("cat-file", "-t", oid)).strip() != "commit":
            raise Refusal("object_unbound")
        lines = str(self._git("show", "-s", "--format=%H%n%P%n%T", oid)).split("\n")
        if len(lines) < 3 or lines[0] != oid:
            raise Refusal("object_unbound")
        return {"oid": oid, "parents": lines[1].split(), "tree": lines[2].strip()}

    def ancestor(self, ancestor: str, descendant: str) -> bool:
        code, _ = self._run("merge-base", "--is-ancestor", ancestor, descendant)
        if code not in (0, 1):
            raise Refusal("ancestry_unproved")
        return code == 0

    def push(self, checkout: str, ref: str, oid: str) -> None:
        """Create exactly one absent server head, packed from the controller's checkout objects.

        The checkout is only asked two read-only questions. Its configuration governs nothing:
        the push runs from the private store, with the checkout's objects supplied for this command only.
        """
        code, head = self._run("rev-parse", "--verify", ref, checkout=checkout)
        code_common, found = self._run("rev-parse", "--path-format=absolute", "--git-common-dir", checkout=checkout)
        common = found.strip()
        if code or head.strip() != oid or code_common or not common.startswith("/") or not Path(common, "objects").is_dir():
            raise Refusal("checkout_unbound")
        self._prepare()
        # --force-with-lease=<ref>: the head must not exist.
        objects = json.dumps(str(Path(common, "objects")), ensure_ascii=False)
        self._git("push", "--no-follow-tags", "--no-verify", f"--force-with-lease={ref}:", "--", self.remote,
                  f"{oid}:{ref}", extra={**self._credential(), "GIT_ALTERNATE_OBJECT_DIRECTORIES": objects})

    def _ssh(self, command: str, document: bytes | None = None) -> tuple[int, str, str]:
        """One fixed command as the Forgejo owner over the existing SSH trust, with nothing inherited."""
        server, scope = self.scope["server"], self.scope
        arguments = [SSH, *SSH_OPTIONS, "-p", str(server["port"]), "-i", server["identity"],
                     "-o", 'UserKnownHostsFile="' + server["known_hosts"] + '"',
                     f"{server['account']}@{scope['hostname']}", f"{WRITER} {scope['repository']} {command}"]
        try:
            result = subprocess.run(arguments, input=document if document is not None else b"",
                                    capture_output=True, timeout=40, check=False,
                                    env=SSH_ENVIRONMENT, cwd=self.custody)
        except (OSError, subprocess.SubprocessError):
            raise Refusal("ssh_unavailable") from None
        return result.returncode, result.stdout.decode("utf-8", "replace"), result.stderr.decode("utf-8", "replace")

    def health(self) -> None:
        """The installed harness's own check that guard, wrapper, configuration and hooks match its receipt."""
        code, out, _ = self._ssh("health")
        try:
            report = _decode(out)
        except Refusal:
            raise Refusal("guard_unverified") from None
        if (code or type(report) is not dict or report.get("status") != "ok" or type(report.get("checks")) is not dict
                or set(report["checks"]) != GUARD_CHECKS or not all(value is True for value in report["checks"].values())):
            raise Refusal("guard_unverified")

    def grant(self, document: dict) -> str:
        """Submit one grant to the fixed server-side writer: "created", or "exists" when one is already there."""
        code, _, err = self._ssh("grant", _canonical(document))
        if code == 0:
            return "created"
        if code == 1 and err.strip() == "pi-forgejo-guard refused: the grant already exists.":
            return "exists"
        raise Refusal("grant_refused")


def _pick(value: object, keys: set[str]) -> dict:
    if type(value) is not dict:
        raise Refusal("native_projection_untrusted")
    return {key: value[key] for key in keys if key in value}


def _pull_row(value: object) -> dict:
    row = _pick(value, {"id", "number", "html_url", "state", "draft", "merged", "mergeable", "title",
                        "merge_commit_sha", "merged_by", "user", "head", "base"})
    for key in ("merged_by", "user"):
        if row.get(key) is not None:
            row[key] = _pick(row[key], {"id", "login"})
    for key in ("head", "base"):
        if key in row:
            side = _pick(row[key], {"ref", "sha", "repo"})
            if "repo" in side:
                side["repo"] = _pick(side["repo"], {"id", "full_name"})
            row[key] = side
    return row


def _status_row(value: object, origin: str) -> dict:
    row = _pick(value, {"id", "status", "context", "creator", "created_at", "target_url"})
    if row.get("creator") is not None:
        row["creator"] = _pick(row["creator"], {"id", "login"})
    url = row.get("target_url")
    if (type(url) is not str or len(url) > 2048 or not url.startswith(origin + "/")
            or re.search(r"[?#%\\\x00-\x20\x7f]", url) is not None):
        row["target_url"] = None
    return row


class Provider:
    """Serve one validated operation. A write is served only for a source the controller has claimed."""

    def __init__(self, scope: dict, claimed: dict[str, dict[str, dict]], native: Native, *, now: int) -> None:
        self.scope, self.claims, self.native, self.now = scope, claimed, native, now
        self.api = "/api/v1/repos/" + scope["repository"] + "/"
        self.fixture = ""

    # ---- native reads that must hold before anything is answered or sent

    def _api(self, method: str, path: str, body: dict | None = None) -> object:
        status, _, value = self.native.http(method, path, body)
        if status != 200:
            raise Refusal("native_read_untrusted")
        return value

    def _principal(self) -> None:
        """The write token belongs to the enrolled account."""
        me = self._api("GET", "/api/v1/user")
        if type(me) is not dict or me.get("id") != self.scope["actor_id"]:
            raise Refusal("principal_unproved")

    def _rule(self) -> dict:
        branch = quote(_branch(self.scope["target_ref"]), safe="")
        rule = self._api("GET", self.api + "branch_protections/" + branch)
        contexts = sorted(check["context"] for check in self.scope["checks"])
        if (type(rule) is not dict or type(rule.get("required_approvals")) is not int or rule["required_approvals"] < 0
                or rule.get("apply_to_admins") is not True or rule.get("enable_push") is not False
                or rule.get("block_on_outdated_branch") is not True or rule.get("enable_status_check") is not True
                or type(rule.get("status_check_contexts")) is not list
                or not all(isinstance(context, str) for context in rule["status_check_contexts"])
                or sorted(rule["status_check_contexts"]) != contexts
                or type(rule.get("enable_merge_whitelist")) is not bool
                or (rule["enable_merge_whitelist"] and type(rule.get("merge_whitelist_usernames")) is not list)):
            raise Refusal("protection_unproved")
        self._merge_allowed(rule, self.scope["binding"]["api_account"])
        return rule

    @staticmethod
    def _merge_allowed(rule: dict, account: str) -> None:
        """In this Forgejo version a protected branch's merge whitelist applies to the owner as well."""
        if rule["enable_merge_whitelist"] and not any(item == account for item in rule["merge_whitelist_usernames"]):
            raise Refusal("merge_not_allowed_by_rule")

    def _refs_unchanged(self, source: dict, ref: str) -> None:
        remote = self.native.refs([self.scope["target_ref"], ref])
        if remote.get(ref) != source["head"] or remote.get(self.scope["target_ref"]) != source["base"]:
            raise Refusal("native_refs_changed")

    def _specs(self) -> list[str]:
        """The server heads that carry every claimed source: the target, each claimed head, each admitted pull head."""
        refs = {self.scope["target_ref"]}
        for records in self.claims.values():
            try:
                if "source" in records:
                    refs.add("refs/heads/" + _branch(records["source"]["ref"]))
                if "admission" in records and _integer(records["admission"]["number"]):
                    refs.add(f"refs/pull/{records['admission']['number']}/head")
            except (Refusal, KeyError, TypeError):
                continue
        observed = self.native.refs(sorted(refs))
        if self.scope["target_ref"] not in observed:
            raise Refusal("target_ref_unavailable")
        return sorted(observed)

    def _claimed(self, match, *kinds: str) -> dict:
        """The one activation whose claimed source matches and that carries every named claim."""
        found = []
        for records in self.claims.values():
            source = records.get("source")
            if (type(source) is not dict or type(source.get("base")) is not str or type(source.get("head")) is not str
                    or not all(kind in records for kind in kinds)):
                continue
            try:
                if match(source):
                    found.append(records)
            except (KeyError, TypeError, Refusal):
                continue
        if len(found) != 1:
            raise Refusal("effect_authority_unproved")
        return found[0]

    # ---- the operations

    def _attest(self, request: dict) -> dict:
        _object(request, set())
        self._principal()
        repository = self._api("GET", self.api.rstrip("/"))
        if (type(repository) is not dict or repository.get("id") != self.scope["binding"]["repository_id"]
                or repository.get("private") is not True):
            raise Refusal("repository_unproved")
        self._rule()
        self.native.health()
        return {"private": True, "actor_id": self.scope["actor_id"], "operator_id": self.scope["operator_id"],
                "repository_id": self.scope["binding"]["repository_id"], "role": "ordinary",
                "root_oid": self.scope["root_oid"], "guard_digest": self.scope["guard_digest"],
                "dispatcher_digest": self.scope["dispatcher_digest"], "policy_digest": self.scope["policy_digest"],
                "check_plan_digest": self.scope["check_plan_digest"], "version": self.scope["binding"]["version"]}

    def _ref(self, request: dict) -> str | None:
        ref = "refs/heads/" + _branch(_object(request, {"ref"})["ref"])
        return self.native.refs([ref]).get(ref)

    def _commit(self, request: dict) -> dict:
        oid = _oid(_object(request, {"oid"})["oid"], self.scope["width"])
        self.native.fetch(self._specs())
        proof = self.native.object(oid)
        if proof["oid"] != oid:
            raise Refusal("object_unbound")
        if len(proof["parents"]) > 64:
            raise Refusal("commit_unbound")
        for value in (proof["tree"], *proof["parents"]):
            _oid(value, self.scope["width"])
        return proof

    def _ancestor(self, request: dict) -> bool:
        request = _object(request, {"ancestor", "descendant"})
        self.native.fetch(self._specs())
        return self.native.ancestor(_oid(request["ancestor"], self.scope["width"]),
                                    _oid(request["descendant"], self.scope["width"]))

    def _projected(self, reply: tuple[int, dict[str, str], object], path: str, *, merging: bool) -> dict:
        """The bounded reply the controller reads: two headers and projected rows, or no rows for a write."""
        status, headers, value = reply
        if not 100 <= status <= 599:
            raise Refusal("http_response_unproved")
        if merging or status >= 300:
            return {"status": status, "headers": headers, "value": None}
        project = (lambda item: _status_row(item, self.scope["binding"]["origin"])) if path.startswith(self.api + "statuses/") \
            else _pull_row
        value = [project(item) for item in value] if type(value) is list else project(value)
        return {"status": status, "headers": headers, "value": value}

    def _http(self, request: dict) -> dict:
        method, path = request.get("method"), request.get("path")
        if type(path) is not str or not path.startswith(self.api):
            raise Refusal("http_scope")
        suffix = path[len(self.api):]
        number, sha = r"[1-9][0-9]{0,15}", rf"[0-9a-f]{{{self.scope['width']}}}"
        if method == "GET":
            _object(request, {"method", "path", "body"})
            # The same three reads the controller's bridge admits, with the same spelling.
            listing = rf"(?:pulls\?state=all|statuses/{sha}\?)(&?page=[0-9]+)&limit=50"
            if request["body"] is not None or re.fullmatch(rf"pulls(?:/{number})?|{listing}", suffix) is None:
                raise Refusal("http_read_scope")
            return self._projected(self.native.http("GET", path), path, merging=False)
        if method != "POST":
            raise Refusal("http_method")
        _object(request, {"method", "path", "body", "expires_at", "expected_base", "expected_head"})
        base, head = (_oid(request[name], self.scope["width"]) for name in ("expected_base", "expected_head"))
        if base == head or _integer(request["expires_at"]) <= self.now:
            raise Refusal("candidate_unbound" if base == head else "expired")
        if suffix == "pulls":
            return self._create(request, base, head)
        merged = re.fullmatch(rf"pulls/({number})/merge", suffix)
        if merged is None:
            raise Refusal("http_write_scope")
        return self._merge(request, int(merged[1]), base, head)

    def _create(self, request: dict, base: str, head: str) -> dict:
        body = _object(request["body"], {"head", "base", "title", "body"})
        ref = "refs/heads/" + _pattern(body["head"], BRANCH)
        title = self.scope["title"] or f"DBSCTR candidate {head[:12]}"
        if body["base"] != _branch(self.scope["target_ref"]) or body["title"] != title or body["body"] != "":
            raise Refusal("create_scope")
        source = self._claimed(lambda item: (item["ref"], item["base"], item["head"]) == (ref, base, head),
                               "publication-claim")["source"]
        self._refs_unchanged(source, ref)
        return self._projected(self.native.http("POST", request["path"], body), request["path"], merging=False)

    def _merge(self, request: dict, number: int, base: str, head: str) -> dict:
        expected = {"Do": "merge", "head_commit_id": head, "force_merge": False,
                    "merge_when_checks_succeed": False, "delete_branch_after_merge": False}
        if not _same(request["body"], expected):
            raise Refusal("merge_scope")
        records = self._claimed(lambda item: (item["base"], item["head"]) == (base, head), "merge-claim", "admission")
        grant = records.get("grant")
        if (records["admission"].get("number") != number or grant is None
                or (grant.get("base"), grant.get("head"), grant.get("pull_request_id"),
                    grant.get("tested_tree"), grant.get("expires_at"))
                != (base, head, records["admission"].get("pull_id"), records["source"]["tree"], request["expires_at"])):
            raise Refusal("effect_authority_unproved")
        self._principal()
        self._rule()
        self.native.health()
        self._refs_unchanged(records["source"], records["source"]["ref"])
        status, headers, value = self.native.http("POST", request["path"], expected)
        message = value.get("message") if type(value) is dict else None
        if status == 409 and isinstance(message, str) and re.fullmatch(
                r"PushRejected with remote message: exact-base guard denied: [a-z][a-z-]{0,63}", message):
            self._record_merge_refusal(records, status, message)
            return {"status": status, "headers": headers, "value": {"message": message}}
        return self._projected((status, headers, value), request["path"], merging=True)

    def _record_merge_refusal(self, records: dict, status: int, message: str) -> None:
        activation = next(key for key, value in self.claims.items() if value is records)
        _write_private(self.native.custody / CLAIMS / activation / "merge-refusal.json",
                       _canonical({"activation": activation, "fixture": self.fixture,
                                   "value": {"status": status, "message": message}}))

    def _push(self, request: dict) -> str:
        _object(request, {"checkout", "ref", "oid", "expected_old", "expires_at"})
        checkout = _pattern(request["checkout"], PATH)
        if (str(PurePosixPath(checkout)) != checkout or ".." in PurePosixPath(checkout).parts
                or checkout.startswith("//") or request["expected_old"] is not None):
            raise Refusal("push_scope")
        ref, oid = "refs/heads/" + _branch(request["ref"]), _oid(request["oid"], self.scope["width"])
        if ref == self.scope["target_ref"]:
            raise Refusal("push_scope")
        if _integer(request["expires_at"]) <= self.now:
            raise Refusal("expired")
        source = self._claimed(lambda item: (item["ref"], item["head"]) == (ref, oid), "push-claim")["source"]
        remote = self.native.refs([self.scope["target_ref"], ref])
        if ref in remote or remote.get(self.scope["target_ref"]) != source["base"]:
            raise Refusal("native_refs_changed")
        self.native.push(checkout, ref, oid)
        if self.native.refs([ref]).get(ref) != oid:
            raise Refusal("push_unproved")
        return oid

    def _candidate(self, subject: object) -> dict:
        """Validate one subject as the fixture wire did, and bind it to this enrollment's check plan."""
        subject = _object(subject, {"binding", "target_ref", "pull_number", "candidate"})
        candidate = _object(subject["candidate"], {"generation", "source_digest", "projection_digest", "head", "base",
                                                   "tested_oid", "tested_parents", "tree", "plan_digest", "policy_digest",
                                                   "schema_version"})
        if (not _same(subject["binding"], self.scope["binding"]) or subject["target_ref"] != self.scope["target_ref"]
                or _integer(candidate["schema_version"]) != 2 or _integer(candidate["generation"]) != 1
                or candidate["plan_digest"] != self.scope["check_plan_digest"]
                or candidate["policy_digest"] != self.scope["policy_digest"]
                or candidate["tested_oid"] != candidate["head"] or candidate["head"] == candidate["base"]
                or type(candidate["tested_parents"]) is not list or len(candidate["tested_parents"]) != 1):
            raise Refusal("ci_candidate_unbound")
        for value in (candidate["head"], candidate["base"], candidate["tree"], *candidate["tested_parents"]):
            _oid(value, self.scope["width"])
        for name in ("source_digest", "projection_digest"):
            _digest(candidate[name])
        _integer(subject["pull_number"])
        return candidate

    def _ci(self, request: dict) -> object:
        """The producer's execution record for exactly this subject and check, or None when none exists."""
        _object(request, {"subject", "check"})
        if not any(_same(request["check"], check) for check in self.scope["checks"]):
            raise Refusal("ci_check_unbound")
        self._candidate(request["subject"])
        path = self.native.custody / EXECUTIONS / (_identity({"schema_version": 1, "subject": request["subject"],
                                                              "check": request["check"]}) + ".json")
        if path.is_symlink():
            raise Refusal("custody_invalid")
        if not path.exists():
            return None
        record = _object(_decode(_private_file(path)), {"schema_version", "execution"})
        execution = record["execution"]
        if (record["schema_version"] != 1 or type(execution) is not dict
                or set(execution) != {"subject", "context", "producer_digest", "invocation", "phase", "receipts", "started_at"}
                or not _same(execution["subject"], request["subject"])
                or execution["context"] != request["check"]["context"]
                or execution["producer_digest"] != request["check"]["producer_digest"]
                or type(execution["receipts"]) is not list or len(execution["receipts"]) > 512):
            raise Refusal("ci_execution_unbound")
        return execution

    def _reviewer(self, number: int, head: str, author: int, required: int) -> int | None:
        """The lowest identifier among enough independent approvals of exactly this head."""
        rows = self._api("GET", f"{self.api}pulls/{number}/reviews")
        if type(rows) is not list:
            raise Refusal("review_untrusted")
        excluded = {author, self.scope["actor_id"], *(check["creator_id"] for check in self.scope["checks"])}
        approved = set()
        for row in rows:
            user = row.get("user") if type(row) is dict else None
            identifier = user.get("id") if type(user) is dict else None
            if (type(identifier) is int and identifier not in excluded and row.get("state") == "APPROVED"
                    and row.get("stale") is False and row.get("dismissed") is not True and row.get("commit_id") == head):
                approved.add(identifier)
        return min(approved) if len(approved) >= required else None

    def _pull(self, intent: dict, candidate: dict) -> int:
        """Read the admitted pull request back, bind it to the intent, and return its author's identifier."""
        number = intent["subject"]["pull_number"]
        row = self._api("GET", f"{self.api}pulls/{number}")
        if type(row) is not dict:
            raise Refusal("native_candidate_changed")
        author, sides = row.get("user"), {name: row.get(name) for name in ("head", "base")}
        if (row.get("id") != intent["pull_request_id"] or row.get("number") != number
                or row.get("state") != "open" or row.get("draft") is not False or row.get("merged") is not False
                or row.get("mergeable") is not True or type(author) is not dict
                or author.get("id") != self.scope["actor_id"]
                or any(type(side) is not dict for side in sides.values())
                or (sides["head"].get("sha"), sides["head"].get("ref")) != (candidate["head"], _branch(intent["source_ref"]))
                or (sides["base"].get("sha"), sides["base"].get("ref")) != (candidate["base"], _branch(self.scope["target_ref"]))):
            raise Refusal("native_candidate_changed")
        return author["id"]

    def _preconditions(self, request: dict) -> dict | None:
        """Prove the merge path live, provision one grant, and return what the controller re-verifies."""
        request = _object(request, {"intent", "reservation", "activation_id", "grant_id", "expires_at"})
        activation, deadline = _digest(request["activation_id"]), _integer(request["expires_at"])
        _digest(request["grant_id"])
        if deadline <= self.now:
            raise Refusal("expired")
        records = self.claims.get(activation)
        if (records is None or not {"source", "admission", "reservation"} <= records.keys()
                or not _same(records["reservation"], request["reservation"])):
            raise Refusal("effect_authority_unproved")
        intent = _object(request["intent"], {"target", "subject", "source_ref", "projection", "pull_request_id"})
        candidate, reservation = self._candidate(intent["subject"]), request["reservation"]
        source, admission = records["source"], records["admission"]
        target = {"binding": self.scope["binding"], "target_ref": self.scope["target_ref"],
                  "actor_id": self.scope["actor_id"], "guard_digest": self.scope["guard_digest"],
                  "dispatcher_digest": self.scope["dispatcher_digest"]}
        if (not _same(intent["target"], target) or intent["source_ref"] != source["ref"]
                or (candidate["head"], candidate["base"], candidate["tree"]) != (source["head"], source["base"], source["tree"])
                or _integer(intent["pull_request_id"]) != admission.get("pull_id")
                or intent["subject"]["pull_number"] != admission.get("number")
                or reservation.get("kind") != "merge" or reservation.get("uncertain") is not False
                or reservation.get("subject_digest") != _identity(candidate)
                or reservation.get("generation") != candidate["generation"]
                or (reservation.get("expected_head"), reservation.get("expected_base")) != (candidate["head"], candidate["base"])):
            raise Refusal("effect_authority_unproved")
        self._principal()
        rule = self._rule()
        self.native.health()
        self._refs_unchanged(source, source["ref"])
        author = self._pull(intent, candidate)
        required = rule["required_approvals"]
        reviewer = self._reviewer(intent["subject"]["pull_number"], candidate["head"], author, required) if required else None
        if required and reviewer is None:
            return None
        grant = {"schema_version": 1, "repository_id": self.scope["binding"]["repository_id"], "ref": self.scope["target_ref"],
                 "base": candidate["base"], "head": candidate["head"], "tested_tree": candidate["tree"],
                 "actor_id": self.scope["actor_id"], "pull_request_id": intent["pull_request_id"],
                 "activation_id": activation, "expires_at": min(deadline, self.now + GRANT_CEILING)}
        # Retain the first expiry across a retry; never extend or replace a grant.
        retained = records.get("grant")
        if retained is not None:
            expiry = _integer(retained.get("expires_at"))
            if not self.now < expiry <= grant["expires_at"] or not _same(retained, {**grant, "expires_at": expiry}):
                raise Refusal("grant_conflicts")
            grant = retained
        if self.native.grant(grant) == "exists":
            if retained is None:
                raise Refusal("grant_conflicts")
        else:
            _write_private(self.native.custody / CLAIMS / activation / "grant.json",
                           _canonical({"activation": activation, "fixture": self.fixture, "value": grant}))
        return {"target": target, "policy_digest": candidate["policy_digest"], "reviewer_id": reviewer,
                "reviewed_head": candidate["head"] if reviewer is not None else None, "grant": grant,
                "required_approvals": required}

    def serve(self, envelope: dict) -> object:
        """Validate the envelope against the recipe, then serve one operation."""
        envelope = _object(envelope, {"schema_version", "fixture_digest", "binding", "target_ref", "operation", "request"})
        if (_integer(envelope["schema_version"]) != 1 or not _same(envelope["binding"], self.scope["binding"])
                or envelope["target_ref"] != self.scope["target_ref"]):
            raise Refusal("scope_unbound")
        self.fixture = _digest(envelope["fixture_digest"])
        operation = envelope["operation"]
        handlers = {"attest": self._attest, "ref": self._ref, "commit": self._commit, "ancestor": self._ancestor,
                    "http": self._http, "ci_execution": self._ci, "push_feature": self._push,
                    "merge_preconditions": self._preconditions}
        if type(operation) is not str or operation not in handlers:
            raise Refusal("unknown_operation")
        return handlers[operation](envelope["request"])


def main(argv: list[str] | None = None) -> int:
    """One invocation in, one bounded response out; the exit code is the only other signal."""
    os.umask(0o077)
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        if not 1 <= len(raw) <= MAX_BYTES:
            raise Refusal("unbounded_request")
        envelope = _object(_decode(raw), {"schema_version", "fixture_digest", "binding", "target_ref", "operation", "request"})
        custody = Path.cwd()
        _private_directory(custody)
        scope = enrollment(custody)
        fixture = _digest(envelope["fixture_digest"])
        native = Native(scope, custody, credential_directory(os.environ.get(CREDENTIAL_VARIABLE)))
        result = Provider(scope, claims(custody, fixture), native, now=int(time.time())).serve(envelope)
        response = _canonical({"schema_version": 1, "fixture_digest": envelope["fixture_digest"], "result": result})
        if len(response) > MAX_BYTES:
            raise Refusal("response_unbounded")
        sys.stdout.buffer.write(response)
        sys.stdout.buffer.flush()
        return 0
    except Refusal as error:
        sys.stderr.write(f"forgejo provider refused: {error}.\n")
        return 1
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError):
        sys.stderr.write("forgejo provider refused: request_unavailable.\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
