"""Validate repository declarations and bind already-issued Discovery approval."""

from dataclasses import dataclass, replace
import json
from contextlib import closing
import os
from pathlib import Path
import re
import stat
import tomllib
from typing import Literal
from urllib.parse import urlsplit


Provider = Literal["jira", "github", "forgejo"]
Capability = Literal["issues", "planning"]
_DECLARATION = "dbsctr-tracker.toml"
_REFERENCE = (
    "The DBSCTR tracker declaration is [dbsctr-tracker.toml](dbsctr-tracker.toml)."
)
_MAX_INPUT_BYTES = 64 * 1024
_NATIVE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*")
_ISSUE_FIELDS = frozenset({"description", "title", "status"})
_PLANNING_FIELDS = frozenset({"sprint", "points", "assignee"})


class DeclarationError(ValueError):
    """The local configuration cannot establish a write destination."""


@dataclass(frozen=True)
class Repository:
    provider: Literal["github", "forgejo"]
    origin: str
    repository: str


@dataclass(frozen=True)
class Destination:
    provider: Provider
    origin: str
    repository: str | None = None
    project_id: str | None = None
    board_id: str | None = None

    def issue_identity(self) -> str:
        """Canonical adapter identity for native issues, independent of board."""
        return json.dumps(
            [self.provider, self.origin, self.repository, self.project_id], separators=(",", ":"),
        )


@dataclass(frozen=True)
class VerifiedTarget:
    capability: Capability
    destination: Destination


@dataclass(frozen=True)
class Declaration:
    repository: Repository
    destination: Destination
    capabilities: frozenset[Capability]
    managed_fields: tuple[tuple[str, str], ...]
    sprint_cap: int | None
    fallback_path: str | None


@dataclass(frozen=True)
class WorkScope:
    work_id: str
    capability: Capability
    fields: frozenset[str]
    issue_key: str | None = None
    full_description: bool = False
    planning_values: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class DiscoveryApproval:
    """Trusted input from Discovery. A repository file cannot issue approval."""

    declaration: Declaration
    scope: tuple[WorkScope, ...]


@dataclass(frozen=True)
class Binding:
    declaration: Declaration | None = None
    reason: str = "approved"


def _read(root: Path, name: str) -> str:
    path = root / name
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with closing(os.fdopen(descriptor, "rb")) as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise DeclarationError("missing_or_unsafe_file")
            data = stream.read(_MAX_INPUT_BYTES + 1)
        if len(data) > _MAX_INPUT_BYTES:
            raise DeclarationError("oversized_file")
        return data.decode("utf-8")
    except OSError as error:
        raise DeclarationError("missing_or_unsafe_file") from error
    except UnicodeError as error:
        raise DeclarationError("unreadable_file") from error


def _table(value: object, required: set[str], optional: set[str] | None = None) -> dict:
    if (not isinstance(value, dict) or not required <= value.keys()
            or value.keys() - required - (optional or set())):
        raise DeclarationError("invalid_schema")
    return value


def _origin(value: object) -> str:
    if not isinstance(value, str):
        raise DeclarationError("invalid_origin")
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or not parsed.hostname
            or value != f"https://{parsed.hostname}"
            or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*[a-z0-9]", parsed.hostname)):
        raise DeclarationError("invalid_origin")
    return value


def _repository(value: object) -> str:
    if not isinstance(value, str) or not _REPOSITORY.fullmatch(value):
        raise DeclarationError("invalid_repository")
    return value


def _native_id(value: object) -> str:
    if not isinstance(value, str) or not _NATIVE_ID.fullmatch(value):
        raise DeclarationError("invalid_target_or_field")
    return value


def load_declaration(root: Path) -> Declaration:
    return parse_declaration(_read(root, "AGENTS.md"), _read(root, _DECLARATION))


def parse_declaration(instructions: str, content: str) -> Declaration:
    references = [
        line.strip() for line in instructions.splitlines()
        if "DBSCTR tracker declaration" in line
    ]
    if references != [_REFERENCE]:
        raise DeclarationError("missing_or_ambiguous_reference")
    try:
        raw = tomllib.loads(content)
        _table(raw, {"schema_version", "repository", "tracker", "capabilities", "managed_fields"},
               {"planning", "fallback"})
        if type(raw["schema_version"]) is not int or raw["schema_version"] != 1:
            raise DeclarationError("unsupported_schema")
        source = _table(raw["repository"], {"provider", "origin", "repository"})
        match source["provider"]:
            case "github":
                source_provider = "github"
            case "forgejo":
                source_provider = "forgejo"
            case _:
                raise DeclarationError("invalid_repository_provider")
        repository = Repository(source_provider, _origin(source["origin"]), _repository(source["repository"]))
        flags = _table(raw["capabilities"], {"issues", "planning"})
        if any(type(value) is not bool for value in flags.values()) or not any(flags.values()):
            raise DeclarationError("invalid_capability")
        capabilities: set[Capability] = set()
        if flags["issues"]:
            capabilities.add("issues")
        if flags["planning"]:
            capabilities.add("planning")

        target = _table(raw["tracker"], {"provider", "origin"}, {"repository", "project_id", "board_id"})
        origin = _origin(target["origin"])
        board = _native_id(target["board_id"]) if "board_id" in target else None
        if bool(board) != flags["planning"]:
            raise DeclarationError("missing_or_unexpected_board")
        match target["provider"]:
            case "jira" if "repository" not in target:
                destination = Destination("jira", origin, project_id=_native_id(target.get("project_id")),
                                          board_id=board)
            case "github" | "forgejo" as provider if "project_id" not in target:
                destination = Destination(provider, origin, repository=_repository(target.get("repository")),
                                          board_id=board)
            case _:
                raise DeclarationError("invalid_tracker_target")

        allowed_fields = (_ISSUE_FIELDS if flags["issues"] else frozenset()) | (
            _PLANNING_FIELDS if flags["planning"] else frozenset()
        )
        fields = _table(raw["managed_fields"], set(), set(allowed_fields))
        if not fields or ("description" in fields and fields["description"] != "full"):
            raise DeclarationError("invalid_managed_fields")
        managed = tuple(sorted((name, _native_id(value)) for name, value in fields.items()))
        if len({value for name, value in managed if name != "description"}) != len(
            [name for name, _ in managed if name != "description"]
        ):
            raise DeclarationError("ambiguous_managed_fields")

        cap = None
        if "planning" in raw:
            planning = _table(raw["planning"], {"max_points_per_contributor_per_sprint"})
            cap = planning["max_points_per_contributor_per_sprint"]
            if destination.provider != "jira" or not flags["planning"] or type(cap) is not int or cap != 8:
                raise DeclarationError("invalid_sprint_cap")

        fallback = None
        if "fallback" in raw:
            fallback = _table(raw["fallback"], {"path"})["path"]
            if (destination.provider != "jira" or not isinstance(fallback, str)
                    or not all(_NATIVE_ID.fullmatch(part) for part in fallback.split("/"))):
                raise DeclarationError("invalid_fallback_path")
        return Declaration(repository, destination, frozenset(capabilities), managed, cap, fallback)
    except DeclarationError:
        raise
    except ValueError as error:
        raise DeclarationError("invalid_declaration") from error


def bind_approval(
    root: Path, repository: Repository, verified_targets: tuple[VerifiedTarget, ...],
    approval: DiscoveryApproval | None, request: WorkScope, *, enabled: bool = False,
    committed_declaration: tuple[str, str] | None = None,
) -> Binding:
    """Resolve one request against existing authority without contacting a tracker."""
    if enabled is not True:
        return Binding(reason="disabled")
    try:
        declaration = (load_declaration(root) if committed_declaration is None
                       else parse_declaration(*committed_declaration))
    except DeclarationError as error:
        return Binding(reason=str(error))
    if repository != declaration.repository:
        return Binding(reason="repository_mismatch")
    expected = declaration.destination
    if request.capability == "issues":
        expected = replace(expected, board_id=None)
    candidates = tuple(item.destination for item in verified_targets
                       if item.capability == request.capability)
    if candidates != (expected,):
        return Binding(reason="missing_ambiguous_or_mismatched_target")
    if approval is None or approval.declaration != declaration:
        return Binding(reason="approval_mismatch")
    matching = [
        scope for scope in approval.scope
        if (scope.work_id, scope.capability) == (request.work_id, request.capability)
    ]
    allowed_fields = _ISSUE_FIELDS if request.capability == "issues" else _PLANNING_FIELDS
    if (not request.work_id.strip() or request.capability not in declaration.capabilities
            or not request.fields or not request.fields <= allowed_fields
            or not request.fields <= dict(declaration.managed_fields).keys()
            or len(matching) != 1):
        return Binding(reason="scope_mismatch")
    scope = matching[0]
    if request.capability == "planning":
        values = dict(request.planning_values)
        if (len(values) != len(request.planning_values) or values.keys() != request.fields
                or not all(_NATIVE_ID.fullmatch(value) for value in values.values())
                or tuple(sorted(values.items())) != tuple(sorted(scope.planning_values))):
            return Binding(reason="scope_mismatch")
    elif request.planning_values:
        return Binding(reason="scope_mismatch")
    if (request.issue_key != scope.issue_key or not request.fields <= scope.fields
            or ("description" in request.fields and request.issue_key is not None
                and not (request.full_description and scope.full_description))):
        return Binding(reason="scope_mismatch")
    return Binding(declaration)
