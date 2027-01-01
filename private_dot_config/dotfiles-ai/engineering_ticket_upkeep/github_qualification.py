"""One supervised exercise. No credential selection, automatic hook or issue creation."""
from collections.abc import Callable
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from .declaration import (
    Declaration, Destination, DiscoveryApproval, Repository, VerifiedTarget, WorkScope, bind_approval,
)
from .github_readback import NativeIssue, project_mapped_issue
from .issue_create_candidate import Binding, IssueCreateCandidate, Reply
from .reconciliation import StoryKey
from .story_effects import Intent, NativeStory, Operation, digest
from .story_journal import Journal


ACCOUNT = "Saltiola7"
REPO = "Saltiola7/dotfiles-ai"
REPO_URL = f"https://api.github.com/repos/{REPO}"
URL = REPO_URL + "/issues/557"
TEST = NativeIssue(REPO, 1299898541, 557, 7434903517, "I_kwDOTXrgrc8AAAABuyef3Q")
SOURCE = Repository("github", "https://github.com", REPO)
TARGET = Destination("github", SOURCE.origin, repository=REPO)
BINDING = Binding("github", SOURCE.origin, REPO, TEST.repository_id, ACCOUNT)
WORK = "github-issues/disposable-create-recovery-001"
KEY = StoryKey(REPO, TARGET.issue_identity(), WORK)
SCOPE = WorkScope(WORK, "issues", frozenset({"description"}), "557", True)
APPROVAL = DiscoveryApproval(
    Declaration(SOURCE, TARGET, frozenset({"issues"}), (("description", "full"),), None, None),
    (SCOPE,),
)
INITIAL = "2027-01-01T18:36:02Z"
TITLE = "DBSCTR work " + digest([KEY.destination, TEST.repository_id, WORK])
ORIGINAL = (
    "## Disposable GitHub Issues qualification test\n\n"
    "This test checks whether the tracker can recover a lost create response without opening a duplicate. "
    "No implementation work is requested.\n\nRelated tracker: #450. Inventory and readback: #556."
)
COMMENT = "Preservation check for #450: this comment should survive a temporary description edit and restoration."
EDIT = ORIGINAL + "\n\nTemporary qualification note: verifying a description-only edit."
STEPS: tuple[tuple[Operation, str], ...] = (
    ("comment", COMMENT), ("description", EDIT), ("description", ORIGINAL),
)
Transport = Callable[[str, str, bytes | None], Reply]


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError("github_qualification_held")


def _observe(send: Transport, step: int, receipt: str | None) -> tuple[NativeStory, str | None]:
    reply = send("GET", URL, None)
    story = project_mapped_issue(
        reply.body, response_status=reply.status, response_url=reply.url,
        verified_repository_id=TEST.repository_id, expected=TEST, key=KEY,
    )
    row = IssueCreateCandidate._parse(reply.body)
    _require(row["title"] == TITLE and row["body"] == (EDIT if step == 2 else ORIGINAL)
             and not story.issue.closed and row.get("locked") is False
             and row.get("labels") == [] and row.get("assignees") == []
             and row.get("user", {}).get("login") == ACCOUNT and row.get("comments") == int(step > 0))
    if step == 0:
        _require(row["updated_at"] == INITIAL)
    url = URL + "/comments?per_page=100"
    result = send("GET", url, None)
    _require(result.status == 200 and result.url == url)
    comments = IssueCreateCandidate._json(result.body)
    if not isinstance(comments, list) or len(comments) != int(step > 0):
        raise ValueError("github_qualification_comments_changed")
    if comments:
        item = comments[0]
        _require(item.get("issue_url") == URL and item.get("user", {}).get("login") == ACCOUNT
                 and item.get("body") == COMMENT and type(item.get("id")) is int and item["id"] > 0
                 and (receipt is None or receipt == str(item["id"])))
        receipt = str(item["id"])
    return story, receipt


def qualify(root: Path, path: Path, send: Transport, actor: Callable[[], str],
            approval: DiscoveryApproval | None = None) -> str:
    """Caller holds the repository writer lock and supplies a bounded, single-attempt transport."""
    def authorize() -> None:
        _require(approval == APPROVAL and actor() == ACCOUNT and bind_approval(
            root, SOURCE, (VerifiedTarget("issues", TARGET),), approval, SCOPE, enabled=True,
        ).declaration == APPROVAL.declaration)

    authorize()
    _require(path.is_file() and not path.is_symlink())
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        claim = db.execute("SELECT description_digest FROM intent WHERE destination=? AND work_id=?",
                           (KEY.destination, WORK)).fetchall()
    _require(claim == [(sha256(ORIGINAL.encode()).hexdigest(),)])
    journal = Journal(path)
    # Only this exercise uses the legacy create journal. Each step reserves and
    # finishes exactly once; a pending reservation is observation-only on restart.
    while True:
        state = journal.load(KEY)
        step, pending = divmod(state.generation, 2)
        _require(state.legacy and not state.closed and not state.waiting and not state.linked
                 and pending == int(state.pending is not None) and step <= len(STEPS)
                 and (state.generation == 0 or (state.reference, state.native_id) == ("557", str(TEST.issue_id))))
        receipt = state.comment[1] if state.comment else None
        _require(bool(receipt) == (step > 0))
        if step == len(STEPS):
            _require(not pending)
            _observe(send, step, receipt)
            return "restored"
        operation, content = STEPS[step]
        attempt = digest((WORK, step, content))
        if state.pending is None:
            expected = EDIT if step == 2 else ORIGINAL
            coverage = IssueCreateCandidate(
                BINDING, work_id=WORK, description=expected, send=send,
            ).search(WORK)
            _require(coverage.complete and not coverage.ambiguous and len(coverage.exact) == 1
                     and coverage.exact[0].key == "557")
            before, _ = _observe(send, step, receipt)
            intent = Intent(KEY, attempt, operation, ACCOUNT, "557", str(TEST.issue_id),
                            before.issue.revision, digest(ORIGINAL), digest(STEPS), digest(content), None, None)
            state = journal.reserve(state, intent, tuple(op for op, _ in STEPS[step + 1:]), frozenset({WORK}))
            authorize()
            current, _ = _observe(send, step, receipt)
            _require(before == current)
            payload = json.dumps({"body": content}).encode()
            if operation == "comment":
                reply = send("POST", URL + "/comments", payload)
                _require(reply.status == 201 and reply.url == URL + "/comments")
            else:
                reply = send("PATCH", URL, payload)
                _require(reply.status == 200 and reply.url == URL)
        else:
            _require(state.pending.attempt == attempt and state.pending.payload == digest(content)
                     and state.pending.scope == digest(STEPS) and state.pending.operation == operation)
        after, comment_id = _observe(send, step + 1, receipt)
        journal.finish(state, "verified", comment_id if operation == "comment" else "557",
                       revision=after.issue.revision)
