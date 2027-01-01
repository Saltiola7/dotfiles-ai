"""Supervised proof with a synthetic transport and the real durable journal."""
from dataclasses import replace
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep import github_qualification as q
from engineering_ticket_upkeep.core import Approval, Coordinator
from engineering_ticket_upkeep.issue_create_candidate import IssueCreateCandidate, Reply


class Fixture:
    def __init__(self, path):
        self.path = path
        self.writes = []
        self.comments = []
        self.lose = 0
        self.partial = False
        self.row = {
            "id": q.TEST.issue_id, "node_id": q.TEST.node_id, "number": 557,
            "url": q.URL, "repository_url": q.REPO_URL, "title": q.TITLE,
            "body": q.ORIGINAL, "user": {"login": q.ACCOUNT}, "state": "open",
            "updated_at": q.INITIAL, "comments": 0, "labels": [], "assignees": [], "locked": False,
        }
        self.actor = q.ACCOUNT
        self.approval = q.APPROVAL

    def send(self, method, url, body):
        if method == "GET":
            if url == q.REPO_URL:
                value = {"id": q.TEST.repository_id, "full_name": q.TEST.repository}
            elif url.startswith(q.REPO_URL + "/issues?"):
                if self.partial:
                    return Reply(503, url, b"{}")
                value = [self.row] if url.endswith("&page=1") else []
            elif url == q.URL:
                value = self.row
            else:
                assert url == q.URL + "/comments?per_page=100"
                value = self.comments
            return Reply(200, url, json.dumps(value).encode())
        assert q.Journal(self.path).load(q.KEY).pending
        self.writes.append(method)
        data = json.loads(body)
        assert set(data) == {"body"}
        if method == "POST":
            assert url == q.URL + "/comments" and data["body"] == q.COMMENT
            self.comments.append({**data, "id": 88, "user": {"login": q.ACCOUNT}, "issue_url": q.URL})
            self.row["comments"] = 1
        else:
            assert method == "PATCH" and url == q.URL
            self.row.update(data)
        if self.lose == len(self.writes):
            raise TimeoutError
        return Reply(201 if method == "POST" else 200, url, b"{}")

    def run(self):
        return q.qualify(ROOT, self.path, self.send, lambda: self.actor, self.approval)


@pytest.fixture
def case(tmp_path, monkeypatch):
    fixture = Fixture(tmp_path / "journal")
    candidate = IssueCreateCandidate(q.BINDING, work_id=q.WORK, description=q.ORIGINAL, send=fixture.send)
    coordinator = Coordinator(fixture.path)
    fixture.row["title"] = "unrelated"
    def lost(*args):
        raise TimeoutError
    monkeypatch.setattr(candidate, "create", lost)
    assert coordinator.upkeep(Approval(candidate.destination, q.WORK, q.ORIGINAL), candidate,
                              enabled=True) == "pending"
    fixture.row["title"] = q.TITLE
    return fixture


@pytest.mark.parametrize("lost", [0, 1, 2, 3])
def test_one_effect_per_step_after_interruption(case, lost):
    case.lose = lost
    if lost:
        with pytest.raises(TimeoutError):
            case.run()
    assert case.run() == "restored"
    assert case.run() == "restored"
    assert case.row["body"] == q.ORIGINAL and len(case.comments) == 1
    assert case.writes == ["POST", "PATCH", "PATCH"]


@pytest.mark.parametrize("change", [
    {"state": "closed"}, {"id": 3}, {"body": "newer"}, {"updated_at": "2027-01-02T12:00:00Z"},
    {"user": {"login": "other"}}, {"labels": [{"name": "changed"}]},
])
def test_unexpected_issue_holds(case, change):
    case.row.update(change)
    with pytest.raises(ValueError):
        case.run()
    assert not case.writes


def test_approval_and_coverage_required(case):
    case.approval = replace(q.APPROVAL, scope=())
    with pytest.raises(ValueError):
        case.run()
    case.approval = q.APPROVAL
    case.actor = "other"
    with pytest.raises(ValueError):
        case.run()
    case.actor = q.ACCOUNT
    case.partial = True
    with pytest.raises(ValueError):
        case.run()
    assert not case.writes


def test_uncertain_change_never_restores_over_competing_edit(case):
    case.lose = 2
    with pytest.raises(TimeoutError):
        case.run()
    case.row["body"] = "human edit"
    with pytest.raises(ValueError):
        case.run()
    assert case.writes == ["POST", "PATCH"]


def test_drift_after_reservation_stays_pending(case):
    def drift():
        if q.Journal(case.path).load(q.KEY).pending:
            case.row["body"] = "new edit"
        return q.ACCOUNT

    with pytest.raises(ValueError):
        q.qualify(ROOT, case.path, case.send, drift, case.approval)
    case.row["body"] = q.ORIGINAL
    with pytest.raises(ValueError):
        case.run()
    assert not case.writes


def test_changed_comment_blocks_restoration(case):
    case.lose = 2
    with pytest.raises(TimeoutError):
        case.run()
    case.comments[0]["id"] = 89
    with pytest.raises(ValueError):
        case.run()
    assert case.writes == ["POST", "PATCH"]
