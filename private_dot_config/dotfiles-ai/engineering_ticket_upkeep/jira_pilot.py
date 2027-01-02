"""One supervised synthetic registration, supplied by the service owner."""
from dataclasses import dataclass
from pathlib import Path
import re

from . import jira_transport as rest
from .checkpoint import _git
from .declaration import DiscoveryApproval, VerifiedTarget, WorkScope, load_declaration
from .event_preview import Enrollment, Notice, SavedEvent, Story
from .jira_readback import NativeIssue
from .jira_writer import Route
from .reconciliation import Inventory, StoryKey, Work
from .story_effects import Grant, Workflow, digest


@dataclass(frozen=True)
class _Registration:
    enrollment: Enrollment
    event: SavedEvent
    grant: Grant
    route: Route
    journal: Path

    def current(self) -> bool:
        head = _git(self.enrollment.worktree, "rev-parse", "HEAD^{commit}").decode().strip()
        return head == self.event.head

    def enrollments(self, worktree: Path) -> tuple[Enrollment, ...]:
        return (self.enrollment,) if worktree == self.enrollment.worktree and self.current() else ()

    def saved_event(self, notice: Notice) -> SavedEvent | None:
        return self.event if notice == self.event.notice and self.current() else None

    def inventory(self, key: StoryKey) -> Inventory:
        # Only the authenticated transport can establish provider coverage.
        return Inventory(key, False)

    def grants(self) -> tuple[Grant, ...]:
        return (self.grant,) if self.current() else ()


def _registration(t: rest.Target, data: dict) -> _Registration:
    if data.keys() != {"worktree", "head", "journal", "key", "id", "transition", "workflow", "resolutions"}:
        raise rest.Unavailable
    root, journal = Path(data["worktree"]), Path(data["journal"])
    if (not root.is_absolute() or root.resolve(strict=True) != root or journal.is_relative_to(root)
            or not re.fullmatch("[0-9a-f]{40}", data["head"])):
        raise rest.Unavailable
    declaration = load_declaration(root)
    destination = declaration.destination
    if (destination.provider != "jira" or destination.origin != t.site or destination.project_id != t.project
            or destination.board_id or declaration.capabilities != {"issues"}
            or declaration.managed_fields != (("status", "status"),)):
        raise rest.Unavailable
    repository = declaration.repository
    key = StoryKey(f"{repository.origin}/{repository.repository}", destination.issue_identity(), t.marker)
    request = WorkScope(t.marker, "issues", frozenset({"status"}), data["key"])
    work = Work(key, data["head"], "standalone", frozenset({t.marker}))
    story = Story(work, request, DiscoveryApproval(declaration, (request,)))
    notice = Notice("standalone_registered", root, t.marker, digest(data))
    event = SavedEvent(notice, data["head"], "registration", (story,))
    enrollment = Enrollment(root, repository, (VerifiedTarget("issues", destination),), True, True)
    states = data["workflow"]
    if (not isinstance(states, list) or len(states) != 4 or len(set(states)) != 4
            or not isinstance(data["resolutions"], list) or len(data["resolutions"]) != 2
            or not all(re.fullmatch("[1-9][0-9]{0,31}", v)
                       for v in [*states, *data["resolutions"], data["transition"], data["id"]])):
        raise rest.Unavailable
    ready, active, review, closed = states
    done, declined = data["resolutions"]
    workflow: Workflow = (("To Do", ready), ("In Progress", active), ("In Review", review),
                          ("Done", closed), ("Won't Do", closed))
    grant = Grant(story, t.actor, frozenset({"status"}), workflow, data["id"],
                  terminal_resolutions=(("Done", done), ("Won't Do", declined)))
    native = NativeIssue(t.site, t.project, data["id"], data["key"])
    route = Route(native, t.story_type, ready, active, data["transition"])
    return _Registration(enrollment, event, grant, route, journal)


def _parse(raw: bytes) -> tuple[rest.Target, _Registration | None]:
    data = rest._object(raw)
    if data.keys() != {"target", "registration"}:
        raise rest.Unavailable
    target = rest.Target(**data["target"])
    rest.binding(target)
    record = data["registration"]
    return target, None if record is None else _registration(target, record)


def scope_digest(raw: bytes) -> str:
    """Preview the non-secret scope before provisioning the matching service credential."""
    target, record = _parse(raw)
    if record is None:
        return rest.binding(target)
    return rest.binding(target, record.route, record.grant, record.journal)


def run() -> str:
    """Run once from a dedicated service. Only a redacted disposition leaves it."""
    try:
        target, record = _parse(rest._credential_bytes("jira-scope"))
        if record is None:
            return "gap_observed" if rest.probe(target) else "held"
        result, = rest.sync(record.journal, record.event.notice, record, record.grants, target, record.route,
                            enabled=True)
        return result.status
    except Exception:
        return "held"
