"""Run the guarded coordinator through a controlled Jira v3 boundary."""
from dataclasses import replace
import json
from multiprocessing import get_context
import os
from pathlib import Path
import subprocess
import sys

import pytest

from test_engineering_ticket_guarded_upkeep import Case, SHARED, RESOLUTIONS, git
from test_engineering_ticket_jira_status import document
from test_engineering_ticket_jira_story import response
from engineering_ticket_upkeep.declaration import load_declaration
from engineering_ticket_upkeep.jira_readback import NativeIssue
from engineering_ticket_upkeep.jira_writer import JiraWriter, Route
from engineering_ticket_upkeep.reconciliation import Member, Progress
from engineering_ticket_upkeep.story_journal import Journal


MAPPING = NativeIssue("https://jira.example.invalid", "10001", "102", "FAKE-2")
ROUTE = Route(MAPPING, "10", "10", "11", "51")


class Server:
    site = MAPPING.site
    actor = "robot"
    retries = 0
    redirects = False
    complete = True
    failure = ""

    def __init__(self, case):
        self.path = case.path
        self.key = case.key
        self.issue = response(description=document(), status={"id": "10"})
        self.issue.update(id="102", key="FAKE-2")
        self.issue["fields"]["project"] = {"id": "10001"}
        self.history = []
        self.calls = []
        self.transitions = [{"id": "51", "to": {"id": "11"}, "isAvailable": True, "fields": {}}]

    def coverage(self, key, timeout):
        assert key == self.key and timeout == 5
        return (MAPPING,) if self.complete else None

    def request(self, method, path, body, timeout):
        assert timeout == 5 and path.startswith("/rest/api/3/issue/102")
        if method == "GET":
            assert body is None
            if path.endswith("/transitions?expand=transitions.fields"):
                return json.dumps({"transitions": self.transitions}).encode()
            if "/changelog?" in path:
                return json.dumps({"startAt": 0, "total": len(self.history), "isLast": True,
                                   "values": self.history}).encode()
            assert path.startswith("/rest/api/3/issue/102?fields=")
            return json.dumps(self.issue).encode()
        assert method == "POST" and path == "/rest/api/3/issue/102/transitions"
        self.calls.append(body)
        intent = Journal(self.path).load(self.key).pending
        assert intent and body.keys() == {"transition", "historyMetadata"}
        assert body["transition"] == {"id": "51"}
        meta = body["historyMetadata"]
        assert meta["extraData"]["attempt"] == intent.attempt
        if self.failure == "before":
            raise SystemExit
        fields = self.issue["fields"]
        fields.update(status={"id": "11"}, updated="2026-01-02T03:04:06.000+0000")
        self.history.append({"id": "77", "historyMetadata": meta, "author": {"accountId": "robot"},
                             "items": [{"field": "status", "from": "10", "to": "11"}]})
        if self.failure == "crash":
            self.path.with_suffix(".remote").write_text(json.dumps([self.issue, self.history]))
            self.entered.set()
            assert self.release.wait(20)
            os._exit(17)
        if self.failure == "after":
            raise SystemExit
        if self.failure == "timeout":
            raise TimeoutError
        return b""


def setup_case(root: Path):
    case = Case(root)
    config = root / "dbsctr-tracker.toml"
    config.write_text(config.read_text().split("[managed_fields]")[0] + '[managed_fields]\nstatus = "status"\n')
    git(root, "commit", "-qam", "Status only")
    head = git(root, "rev-parse", "HEAD")
    case.facts.event = replace(case.facts.event, head=head)
    work = replace(case.item.work, source_revision=head, fields=frozenset())
    scope = replace(case.item.request, fields=frozenset({"status"}), issue_key="FAKE-2", full_description=False)
    approval = replace(case.item.approval, declaration=load_declaration(root), scope=(scope,))
    progress = Progress(case.key, frozenset({Member("slice", "active", False)}))
    case.save(replace(case.item, work=work, request=scope, approval=approval, paths=(), rendering=None,
                      progress=progress))
    case.grant = replace(case.grant, operations=frozenset({"status"}), workflow=SHARED,
                         terminal_resolutions=RESOLUTIONS, native_id="102")
    port = replace(case.service.qualification, workflow=SHARED, operations=case.grant.operations,
                   terminal_resolutions=RESOLUTIONS, conditional=False)
    server = Server(case)
    case.service = JiraWriter(port, case.grant, ROUTE, server)
    return case, server


@pytest.mark.parametrize("failure", ["", "before", "after", "timeout"])
def test_resume(tmp_path, failure):
    case, server = setup_case(tmp_path)
    server.failure = failure
    if failure in {"before", "after"}:
        with pytest.raises(SystemExit):
            case.sync()
    else:
        assert case.sync().status == ("pending" if failure else "verified")
    case.service = replace(case.service)
    assert case.sync().status == {"before": "pending", "": "unchanged"}.get(failure, "verified")
    assert case.sync().status == ("pending" if failure == "before" else "unchanged")
    assert len(server.calls) == 1
    assert b"Private note" not in case.path.read_bytes()


@pytest.mark.parametrize("fault", ["actor", "attempt", "duplicate", "source", "document", "title", "extra"])
def test_uncertain_proof_retains_claim(tmp_path, fault):
    case, server = setup_case(tmp_path)
    server.failure = "timeout"
    assert case.sync().status == "pending"
    entry, = server.history
    if fault == "actor":
        entry["author"]["accountId"] = "someone"
    elif fault == "attempt":
        entry["historyMetadata"]["extraData"]["attempt"] = "different"
    elif fault == "duplicate":
        server.history.append(entry)
    elif fault == "source":
        entry["items"][0]["from"] = "12"
    elif fault == "document":
        server.issue["fields"]["description"]["content"].reverse()
    elif fault == "title":
        server.issue["fields"]["summary"] = "Changed"
    else:
        entry["items"].append({"field": "Sprint"})
    assert case.sync().status == "pending"
    assert case.attempts() == [("status", "pending")] and len(server.calls) == 1


@pytest.mark.parametrize("fault", ["coverage", "retry", "redirect", "site", "actor", "required", "closed", "grant"])
def test_refuse_before_write(tmp_path, fault):
    case, server = setup_case(tmp_path)
    if fault == "coverage":
        server.complete = False
    elif fault == "retry":
        server.retries = 1
    elif fault == "redirect":
        server.redirects = True
    elif fault == "site":
        server.site = "https://other.invalid"
    elif fault == "actor":
        server.actor = "other"
    elif fault == "required":
        server.transitions[0]["fields"]["comment"] = {"required": True}
    elif fault == "closed":
        server.issue["fields"].update(status={"id": "13"}, resolution={"id": "81"})
    else:
        case.grant = replace(case.grant, operations=frozenset({"status", "comment"}))
    assert case.sync().status in {"held", "pending", "unchanged"}
    assert not server.calls


@pytest.mark.parametrize("fault", ["none", "truncated", "offset", "total", "late_edit", "revoked"])
def test_paged_recovery(tmp_path, fault):
    case, server = setup_case(tmp_path)
    server.failure = "timeout"
    assert case.sync().status == "pending"
    request = server.request

    def paged(method, path, body, timeout):
        if "/changelog?" not in path:
            return request(method, path, body, timeout)
        if "startAt=0&" in path:
            return json.dumps({"values": [{"id": "76"}], "startAt": 0, "total": 2,
                               "isLast": fault == "truncated"}).encode()
        assert "startAt=1&" in path
        if fault == "late_edit":
            server.issue["fields"]["summary"] = "Other author"
        if fault == "revoked":
            case.grant = replace(case.grant, actor="other")
        return json.dumps({"values": server.history, "startAt": 0 if fault == "offset" else 1,
                           "total": 3 if fault == "total" else 2, "isLast": True}).encode()

    server.request = paged
    assert case.sync().status == ("verified" if fault == "none" else "pending")
    assert len(server.calls) == 1


def test_process_crash_with_competing_worker(tmp_path):
    case, server = setup_case(tmp_path)
    ctx = get_context("spawn")
    server.entered, server.release = ctx.Event(), ctx.Event()
    server.failure = "crash"
    worker = ctx.Process(target=case.sync)
    worker.start()
    try:
        assert server.entered.wait(20)
        server.failure = ""
        assert case.sync().status == "pending"
        assert not server.calls
    finally:
        server.release.set()
        worker.join(20)
        if worker.is_alive():
            worker.terminate()
            worker.join()
    assert worker.exitcode == 17
    server.issue, server.history = json.loads(case.path.with_suffix(".remote").read_text())
    assert case.sync().status == "verified"
    assert case.sync().status == "unchanged"
    assert case.attempts() == [("status", "verified")] and not server.calls


@pytest.mark.parametrize("change", ["revision", "grant", "transition"])
def test_last_read_before_dispatch(tmp_path, monkeypatch, change):
    case, server = setup_case(tmp_path)
    reserve = Journal.reserve

    def drift(*args):
        state = reserve(*args)
        if change == "revision":
            server.issue["fields"]["updated"] = "2026-01-02T03:04:05.001+0000"
        elif change == "grant":
            case.grant = replace(case.grant, actor="other")
        else:
            server.transitions[0]["isAvailable"] = False
        return state

    monkeypatch.setattr(Journal, "reserve", drift)
    assert case.sync().status == "held"
    assert case.attempts() == [("status", "unsent")] and not server.calls


@pytest.mark.parametrize("profile,arch", [("omarchy", "arm64"), ("remote-user", "amd64")])
def test_installed_recovery_and_disable(tmp_path, profile, arch):
    from test_tracker_distribution import PACKAGE, RECEIPT, SETTING, environment, profile_data, project, select

    data = profile_data(profile, "linux", arch)
    select(data, True, False)
    targets = [str(tmp_path / p) for p in (SETTING, PACKAGE, RECEIPT.parent)]
    project(tmp_path, data, "apply", "--parent-dirs", *targets)
    subprocess.run([sys.executable, "-IB", "-c", """
from pathlib import Path
import sys
home = Path.home()
sys.path.insert(0, str(home / '.config/dotfiles-ai'))
from engineering_ticket_upkeep import jira_writer, guarded_upkeep, host
assert all(Path(m.__file__).is_relative_to(home) for m in (jira_writer, guarded_upkeep, host))
assert host.read_host().enabled
sys.path.append(sys.argv[1])
from test_engineering_ticket_jira_writer import test_resume
root = home / 'consumer'
root.mkdir()
test_resume(root, 'timeout')
""", str(Path(__file__).parent)], env=environment(tmp_path), cwd=tmp_path, check=True, timeout=30)
    journal = tmp_path / "consumer/journal.sqlite"
    proof = journal.read_bytes()
    select(data, False, False)
    project(tmp_path, data, "apply", str(tmp_path / SETTING))
    assert not json.loads((tmp_path / SETTING).read_text())["enabled"]
    assert journal.read_bytes() == proof
