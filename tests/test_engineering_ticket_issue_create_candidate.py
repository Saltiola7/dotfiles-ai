"""Loopback only. Completeness is injected fixture evidence, not provider pagination."""
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import sys
import threading
from urllib.parse import parse_qs, urlsplit

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.core import Approval, Coordinator, TrackerUnavailable
from engineering_ticket_upkeep.issue_create_candidate import (
    Binding, IssueCreateCandidate, PermissionDenied, Reply,
)

WORK = "synthetic/work"
BODY = "## Outcome\n\nRead [fixture](https://example.invalid/artifact).\n"


def fake_service(provider):
    origin = "https://github.com" if provider == "github" else "https://forge.example.invalid"
    binding = Binding(provider, origin, "fixture/disposable", 31, "synthetic")
    rows, methods = [], []
    flags = {"mode": "lost", "page_mode": "normal"}
    mixed_rows = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def response(self, status, document):
            raw = json.dumps(document).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            parts = urlsplit(self.path)
            if parts.path.endswith("/fixture/disposable"):
                methods.append("META")
                self.response(200, {"full_name": "fixture/disposable", "id": 31})
                return
            if parts.path.endswith("/17"):
                methods.append("GET")
                self.response(200, rows[0])
                return
            method = "per_page" if provider == "github" else "limit"
            query = parse_qs(parts.query)
            assert query == {"state": ["all"], method: ["25"], "page": query["page"]}
            page = int(query["page"][0])
            methods.append(f"LIST{page}")
            mode = flags["page_mode"]
            if mode == "partial" and page == 2:
                self.response(503, {})
            elif mode.startswith("mixed"):
                offset = (page - 1) * 25
                if mode == "mixed_incomplete" and page == 27:
                    self.response(503, {})
                    return
                ordered = [*mixed_rows, *rows]
                self.response(200, ordered[offset:offset + 25])
            elif mode == "repeat":
                self.response(200, rows[:1])
            elif mode == "budget":
                api = "https://api.github.com" if provider == "github" else origin
                self.response(200, [{"title": "unrelated", "id": page, "number": page,
                                     "url": api + parts.path + f"/{page}"}])
            elif mode == "paged":
                api = "https://api.github.com" if provider == "github" else origin
                other = {"title": "unrelated", "id": 111, "number": 111,
                         "url": api + parts.path + "/111"}
                self.response(200, [other] if page == 1 else rows if page == 2 else [])
            else:
                self.response(200, rows if page == 1 else [])

        def do_POST(self):
            methods.append("POST")
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert set(data) == {"title", "body"}
            if flags["mode"] == "denied":
                self.response(403, {})
                return
            api = "https://api.github.com" if provider == "github" else origin
            item = {**data, "number": 17, "id": 42, "url": api + self.path + "/17",
                    "user": {"login": "synthetic"}, "state": "open",
                    "comments": 2, "assignees": [], "labels": []}
            if provider == "github":
                item.update(node_id="I_synthetic", repository_url=api + "/repos/fixture/disposable")
            else:
                item.update(repository={"id": 31, "full_name": "fixture/disposable",
                                        "owner": "fixture", "name": "disposable"}, pull_request=None)
            rows.append(item)
            if flags["mode"] == "lost":
                self.connection.shutdown(socket.SHUT_RDWR)
                self.close_connection = True
            else:
                self.response(201, item)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
    worker.start()

    def send(method, url, body):
        conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        try:
            conn.request(method, urlsplit(url).path + ("?" + urlsplit(url).query if urlsplit(url).query else ""), body=body)
            reply = conn.getresponse()
            return Reply(reply.status, url, reply.read())
        finally:
            conn.close()

    def adapter():
        return IssueCreateCandidate(binding, work_id=WORK, description=BODY, send=send)

    try:
        yield adapter, rows, methods, flags, mixed_rows
    finally:
        server.shutdown()
        worker.join()
        server.server_close()


@pytest.fixture(params=["github", "forgejo"])
def service(request):
    yield from fake_service(request.param)


@pytest.fixture
def github_service():
    yield from fake_service("github")


def test_uncertain_create_reconciles_once_through_raw_readback(service, tmp_path):
    adapter, rows, methods, _, _ = service
    request = Approval(adapter().destination, WORK, BODY)
    journal = tmp_path / "journal"
    assert Coordinator(journal).upkeep(request, adapter(), enabled=True) == "pending"
    assert Coordinator(journal).upkeep(request, adapter(), enabled=True) == "17"
    assert methods == ["META", "LIST1", "POST", "META", "LIST1", "LIST2", "GET"]
    assert len(rows) == 1 and rows[0]["state"] == "open" and rows[0]["comments"] == 2
    assert rows[0]["assignees"] == rows[0]["labels"] == []


@pytest.mark.parametrize("drift", ["owner", "id", "ambiguous", "partial", "body", "repository", "repeat", "budget"])
def test_recovery_does_not_guess_or_retry(service, tmp_path, drift):
    adapter, rows, methods, flags, _ = service
    request = Approval(adapter().destination, WORK, BODY)
    journal = tmp_path / "journal"
    assert Coordinator(journal).upkeep(request, adapter(), enabled=True) == "pending"
    if drift == "owner":
        rows[0]["user"]["login"] = "other"
    elif drift == "id":
        rows[0]["id"] = True
    elif drift == "ambiguous":
        rows.append({**rows[0], "id": 43, "number": 18, "url": rows[0]["url"][:-2] + "18"})
    elif drift in {"partial", "repeat", "budget"}:
        flags["page_mode"] = drift
    elif drift == "repository":
        if "repository" in rows[0]:
            rows[0]["repository"]["id"] = 999
        else:
            rows[0]["repository_url"] += "-other"
    else:
        rows[0]["body"] = "unexpected"
    assert Coordinator(journal).upkeep(request, adapter(), enabled=True) == "held"
    assert methods.count("POST") == 1


def test_success_and_update_refusal(service, tmp_path):
    factory, rows, methods, flags, _ = service
    tracker = factory()
    flags["mode"] = "ok"
    request = Approval(tracker.destination, WORK, BODY)
    coordinator = Coordinator(tmp_path / "journal")
    assert coordinator.upkeep(request, tracker) == "held"
    assert not methods
    assert coordinator.upkeep(request, tracker, enabled=True) == "pending"
    assert methods == ["META", "LIST1", "POST", "GET"]
    assert not tracker.replace_description("17", "unqualified", "changed")
    assert methods == ["META", "LIST1", "POST", "GET"] and rows[0]["body"] == BODY


def test_permission_denial_is_distinct_and_does_not_retry(service, tmp_path):
    factory, rows, methods, flags, _ = service
    flags["mode"] = "denied"
    with pytest.raises(PermissionDenied):
        factory().create(WORK, BODY)
    methods.clear()
    tracker = factory()
    request = Approval(tracker.destination, WORK, BODY)
    journal = tmp_path / "journal"
    for _ in range(2):
        assert Coordinator(journal).upkeep(request, factory(), enabled=True) == "pending"
    assert methods == ["META", "LIST1", "POST", "META", "LIST1"] and not rows


def test_closed_marker_on_short_second_page_reconciles(service, tmp_path):
    adapter, rows, methods, flags, _ = service
    request = Approval(adapter().destination, WORK, BODY)
    journal = tmp_path / "journal"
    assert Coordinator(journal).upkeep(request, adapter(), enabled=True) == "pending"
    rows[0]["state"] = "closed"
    flags["page_mode"] = "paged"
    methods.clear()
    assert Coordinator(journal).upkeep(request, adapter(), enabled=True) == "17"
    assert methods == ["META", "LIST1", "LIST2", "LIST3", "GET"]
    assert rows[0]["state"] == "closed"


@pytest.mark.parametrize("case", ["complete", "incomplete", "ambiguous", "malformed_pr"])
def test_github_mixed_inventory_over_old_budget(github_service, tmp_path, case):
    adapter, rows, methods, flags, inventory = github_service
    tracker = adapter()
    title = tracker._title(WORK)
    for i in range(625):
        n = i + 100
        row = {"number": n, "id": n, "title": "unrelated", "url": f"{tracker.collection}/{n}"}
        if i < 619:
            row["pull_request"] = {"url": f"{tracker.repository_url}/pulls/{n}"}
        inventory.append(row)
    inventory[0]["title"] = title  # A PR does not own the issue marker.
    if case == "ambiguous":
        for row in inventory[-2:]:
            row["title"] = title
    elif case == "malformed_pr":
        inventory[-1]["pull_request"] = None
    elif case == "incomplete":
        extra = dict(inventory[-1])
        extra.update(number=999, id=999, url=f"{tracker.collection}/999")
        inventory.append(extra)  # One short nonempty page before the failure.
    flags["page_mode"] = "mixed_incomplete" if case == "incomplete" else "mixed"
    request = Approval(tracker.destination, WORK, BODY)
    journal = tmp_path / "journal"
    if case == "complete":
        assert Coordinator(journal).upkeep(request, tracker, enabled=True) == "pending"
        assert methods == ["META", *[f"LIST{i}" for i in range(1, 27)], "POST"]
        rows[0]["state"] = "closed"
        methods.clear()
        assert Coordinator(journal).upkeep(request, adapter(), enabled=True) == "17"
        assert methods == ["META", *[f"LIST{i}" for i in range(1, 28)], "GET"]
        assert len(rows) == 1
    else:
        assert Coordinator(journal).upkeep(request, tracker, enabled=True) == "held"
        assert "POST" not in methods and not rows


@pytest.mark.parametrize(("issue_count", "total", "failure"), [
    (500, 5000, None),
    (501, 501, "issue_inventory_budget_exceeded"),
    (500, 5001, "github_combined_inventory_budget_exceeded"),
])
def test_github_inventory_budgets(issue_count, total, failure):
    repo = "fixture/disposable"
    repo_url = f"https://api.github.com/repos/{repo}"
    numbers = []

    def send(method, url, body):
        if url == repo_url:
            return Reply(200, url, json.dumps({"full_name": repo, "id": 31}).encode())
        query = parse_qs(urlsplit(url).query)
        page = int(query["page"][0])
        size = int(query["per_page"][0])
        numbers.append(page)
        rows = []
        for number in range((page - 1) * size + 1, min(page * size, total) + 1):
            row = {"id": number, "number": number, "title": "fixture",
                   "url": f"{repo_url}/issues/{number}"}
            if number > issue_count:
                row["pull_request"] = {"url": f"{repo_url}/pulls/{number}"}
            rows.append(row)
        return Reply(200, url, json.dumps(rows).encode())

    tracker = IssueCreateCandidate(
        Binding("github", "https://github.com", repo, 31, "synthetic"),
        work_id=WORK, description=BODY, send=send,
    )
    if failure:
        with pytest.raises(TrackerUnavailable, match=failure):
            tracker._scan_all_states()
    else:
        assert len(tracker._scan_all_states()) == issue_count
        assert numbers == list(range(1, 202))
