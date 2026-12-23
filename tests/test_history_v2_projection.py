"""OpenCode V2 projection contracts, using only disposable source and state."""

import fcntl
import json
import runpy
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest


HELPER = Path(__file__).resolve().parents[1] / "dot_local/bin/executable_dbsctrctl"


@pytest.fixture(scope="module")
def core():
    return runpy.run_path(str(HELPER))


@pytest.fixture
def v2_source(tmp_path):
    database = tmp_path / "synthetic history #2.sqlite"
    with closing(sqlite3.connect(database)) as connection:
        connection.executescript("""
            CREATE TABLE session_v2(
                id TEXT PRIMARY KEY, parent_id TEXT, fork_session_id TEXT,
                agent TEXT, time_created INTEGER NOT NULL
            );
            CREATE TABLE session_message(
                id TEXT PRIMARY KEY, session_id TEXT NOT NULL, type TEXT NOT NULL,
                seq INTEGER NOT NULL, time_created INTEGER NOT NULL, data TEXT NOT NULL
            );
        """)
    return database


@pytest.fixture
def fork_history(v2_source):
    with closing(sqlite3.connect(v2_source)) as connection:
        connection.executescript("""
            INSERT INTO session_v2 VALUES
                ('ses_source', NULL, NULL, NULL, 1784073600000),
                ('ses_subagent', 'ses_source', NULL, NULL, 1784073600001),
                ('ses_fork', NULL, 'ses_source', NULL, 1784073600002),
                ('ses_nested', NULL, 'ses_fork', NULL, 1784073600003),
                ('ses_sibling', NULL, 'ses_source', NULL, 1784073600004),
                ('ses_independent', NULL, NULL, NULL, 1784073600005);
            INSERT INTO session_message VALUES
                ('msg_fork', 'ses_fork', 'assistant', 0, 1784073600002, 'PRIVATE_BODY_SENTINEL');
        """)
    return v2_source


def test_v2_privacy_walks_toward_copies_only(core, fork_history):
    excluded = core["historical_excluded_family"]
    assert excluded(str(fork_history), "ses_source") == {
        "ses_source", "ses_subagent", "ses_fork", "ses_nested", "ses_sibling",
    }
    assert excluded(str(fork_history), None, "msg_fork") == {"ses_fork", "ses_nested"}


def test_v2_ambiguous_fork_lineage_fails_closed(core, fork_history):
    with closing(sqlite3.connect(fork_history)) as connection, connection:
        connection.execute("UPDATE session_v2 SET fork_session_id='ses_nested' WHERE id='ses_source'")
    with pytest.raises(RuntimeError, match="unsupported_history_source"):
        core["historical_excluded_family"](str(fork_history), "ses_source")


@pytest.mark.parametrize("command", [
    ("review-history", "--aggregate-only"),
    ("incident-scan", "--summary-only"),
])
def test_v2_missing_index_has_typed_failure(v2_source, tmp_path, command):
    state = tmp_path / "private-state"
    result = subprocess.run(
        [sys.executable, str(HELPER), *command, "--database", str(v2_source), "--state-root", str(state)],
        cwd=tmp_path, capture_output=True, text=True, timeout=30,
    )
    assert (result.returncode, result.stdout, result.stderr) == (75, "", "source_index_unavailable\n")


def test_v2_detail_works_without_an_index(v2_source, tmp_path):
    state = tmp_path / "private-state"
    result = subprocess.run(
        [sys.executable, str(HELPER), "review-history", "--database", str(v2_source), "--state-root", str(state)],
        cwd=tmp_path, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout
    assert not (state / "reviews/history-source-index.sqlite3").exists()


@pytest.mark.parametrize("kind", ["step-start", "step-finish", "patch", "file", "subtask",
                                   "snapshot", "compaction", "retry"])
def test_v2_non_tool_parts_have_no_text_or_tool_evidence(core, kind):
    assert core["history_v2_part"]({"type": kind}, time=42) == (42, None, None, None, None, 0)


@pytest.mark.parametrize("status", ["pending", "cancelled"])
def test_v2_unfinished_tool_is_not_a_failure(core, status):
    payload = {"type": "tool", "id": "call", "name": "read", "state": {"status": status}}
    assert core["history_v2_part"](payload, native_type="tool", native_call="call", time=42) == (
        42, "call", "read", "other", None, 0)


def test_v2_pruned_parent_does_not_break_family_privacy(core, v2_source):
    with closing(sqlite3.connect(v2_source)) as connection, connection:
        connection.executescript("""
            INSERT INTO session_v2 VALUES
                ('ses_one','ses_pruned',NULL,NULL,1),
                ('ses_two','ses_pruned',NULL,NULL,2),
                ('ses_copy',NULL,'ses_one',NULL,3),
                ('ses_other',NULL,'ses_pruned_fork',NULL,4);
        """)
        layout = core["history_v2_layout"](connection)
        family = core["history_v2_privacy_family"](connection, layout, {"ses_one"}, float("inf"))
        assert family == {"ses_one", "ses_two", "ses_copy", "ses_pruned"}
        assert core["history_v2_privacy_family"](
            connection, layout, {"ses_other"}, float("inf")) == {"ses_other"}


def test_v2_oversized_split_part_is_projected_without_supplied_body(core, v2_source, tmp_path):
    with closing(sqlite3.connect(v2_source)) as connection, connection:
        connection.executescript("""
            CREATE TABLE session_part(
                message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT,
                call_id TEXT, time_created INTEGER, data TEXT
            );
            INSERT INTO session_v2 VALUES ('ses_fixture',NULL,NULL,'builder-openai',1784073600000);
            INSERT INTO session_message VALUES ('msg_fixture','ses_fixture','assistant',0,1784073600000,'{}');
        """)
        secret = "PRIVATE_BODY_SENTINEL" * 220_000
        body = json.dumps({"type": "file", "url": secret})
        assert len(body) > 4 * 1024 * 1024
        connection.execute("INSERT INTO session_part VALUES (?,?,0,'file',NULL,1784073600000,?)",
                           ("msg_fixture", "ses_fixture", body))
        layout = core["history_v2_layout"](connection)
        core["history_v2_validate_message_metadata"](connection, layout)
        rows = list(core["history_v2_native_messages"](connection, layout))
    assert len(rows) == 1
    assert rows[0][-1][0][:6] == (1784073600000, None, None, None, None, 0)
    assert "PRIVATE_BODY_SENTINEL" not in repr(rows)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    report = subprocess.run(
        [sys.executable, str(HELPER), "review-history", "--database", str(v2_source),
         "--state-root", str(tmp_path / "state")],
        cwd=tmp_path, capture_output=True, text=True, timeout=30,
    )
    assert report.returncode == 0, report.stderr
    assert "PRIVATE_BODY_SENTINEL" not in report.stdout
    assert json.loads(report.stdout)["session_ids"] == ["ses_fixture"]


def test_v2_projection_read_accepts_wal_append_and_refuses_database_replacement(
        core, v2_source, tmp_path, capsys):
    args = SimpleNamespace(database=str(v2_source), state_root=str(tmp_path / "state"))
    with closing(sqlite3.connect(v2_source)) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        with writer:
            writer.execute("INSERT INTO session_v2 VALUES ('ses_old',NULL,NULL,NULL,1)")
            writer.execute("INSERT INTO session_message VALUES ('msg_old','ses_old','user',0,1,'{\"text\":\"DBSCTR\"}')")
        core["command_history_source_index_refresh"](args)
        assert json.loads(capsys.readouterr().out)["state"] == "ready"
        admitted = core["require_history_source_index"](args)
        with writer:
            writer.execute("INSERT INTO session_message VALUES ('msg_new','ses_old','user',1,2,'{\"text\":\"new\"}')")
        core["require_unchanged_history_source"](args, admitted)
        with writer:
            writer.execute("UPDATE session_v2 SET parent_id='ses_pruned' WHERE id='ses_old'")
        with pytest.raises(core["SourceIndexUnavailable"]):
            core["require_unchanged_history_source"](args, admitted)
    renamed = tmp_path / "old-source.sqlite"
    v2_source.rename(renamed)
    v2_source.write_bytes(renamed.read_bytes())
    with pytest.raises(core["SourceIndexUnavailable"]):
        core["require_unchanged_history_source"](args, admitted)


def test_v2_oversized_message_refresh_preserves_body_free_partial_evidence(core, v2_source, tmp_path, capsys):
    with closing(sqlite3.connect(v2_source)) as source, source:
        source.execute("INSERT INTO session_v2 VALUES ('ses_fixture',NULL,NULL,'builder-openai',1784073600000)")
        source.execute("INSERT INTO session_message VALUES ('msg_big','ses_fixture','assistant',0,1784073600000,?)",
                       (json.dumps({"content": [{"type": "file", "url": "PRIVATE_BODY_SENTINEL" * 900_000}]}),))
    state = tmp_path / "state"
    args = SimpleNamespace(database=str(v2_source), state_root=str(state))
    core["command_history_source_index_refresh"](args)
    assert json.loads(capsys.readouterr().out)["state"] == "ready"
    path = state / "reviews/history-source-index.sqlite3"
    with closing(sqlite3.connect(path)) as projection:
        assert projection.execute(
            "SELECT tool_call_count,tool_error_count,provider_error_count FROM index_sessions").fetchone() == (-1, -1, -1)
    assert b"PRIVATE_BODY_SENTINEL" not in path.read_bytes()
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    report = subprocess.run(
        [sys.executable, str(HELPER), "review-history", "--database", str(v2_source),
         "--state-root", str(tmp_path / "live-state")],
        cwd=tmp_path, capture_output=True, text=True, timeout=30,
    )
    assert report.returncode == 0, report.stderr
    assert "PRIVATE_BODY_SENTINEL" not in report.stdout
    assert json.loads(report.stdout)["session_ids"] == ["ses_fixture"]
    refused = subprocess.run(
        [sys.executable, str(HELPER), "incident-scan", "--summary-only", "--database", str(v2_source),
         "--state-root", str(state)],
        cwd=tmp_path, capture_output=True, text=True, timeout=30,
    )
    assert (refused.returncode, refused.stdout, refused.stderr) == (75, "", "source_index_unavailable\n")


def test_v2_activation_accepts_append_during_its_read_transaction(
        core, v2_source, tmp_path, monkeypatch, capsys):
    args = SimpleNamespace(database=str(v2_source), state_root=str(tmp_path / "state"))
    baseline_digest = core["history_v2_privacy_digest"]
    observations = []
    with closing(sqlite3.connect(v2_source)) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        with writer:
            writer.execute("INSERT INTO session_v2 VALUES ('ses_old',NULL,NULL,NULL,1)")
            writer.execute("INSERT INTO session_message VALUES ('msg_old','ses_old','user',0,1,'{\"text\":\"DBSCTR\"}')")

        def append_during_activation(*values):
            observations.append(True)
            if len(observations) == 2:
                with writer:
                    writer.execute("INSERT INTO session_message VALUES "
                                   "('msg_new','ses_old','user',1,2,'{\"text\":\"new\"}')")
            return baseline_digest(*values)

        monkeypatch.setitem(core["command_history_source_index_refresh"].__globals__,
                            "history_v2_privacy_digest", append_during_activation)
        core["command_history_source_index_refresh"](args)
    assert len(observations) == 2
    assert json.loads(capsys.readouterr().out)["state"] == "ready"
    with closing(sqlite3.connect(Path(args.state_root) / "reviews/history-source-index.sqlite3")) as index:
        assert index.execute(
            "SELECT covered_message_ceiling FROM index_generations WHERE state='ready'").fetchone() == (1,)


def test_v2_activation_keeps_last_generation_when_lineage_changes(
        core, v2_source, tmp_path, monkeypatch, capsys):
    state = tmp_path / "state"
    args = SimpleNamespace(database=str(v2_source), state_root=str(state))
    refresh = core["command_history_source_index_refresh"]
    stamp = core["history_v2_snapshot_stamp"]
    source_checks = 0
    with closing(sqlite3.connect(v2_source)) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        with writer:
            writer.execute("INSERT INTO session_v2 VALUES ('ses_main',NULL,NULL,'builder-openai',1784073600000)")
        refresh(args)
        assert json.loads(capsys.readouterr().out)["state"] == "ready"
        sidecar = state / "reviews/history-source-index.sqlite3"

        def active_generation():
            with closing(sqlite3.connect(sidecar)) as index:
                return index.execute("SELECT generation_id FROM active_generation").fetchone()[0]

        previous = active_generation()

        def change_before_activation(database, *, identity_only=False):
            nonlocal source_checks
            source_checks += 1
            if source_checks == 2:
                with writer:
                    writer.execute("UPDATE session_v2 SET parent_id='ses_pruned' WHERE id='ses_main'")
            return stamp(database, identity_only=identity_only)

        with monkeypatch.context() as scoped:
            scoped.setitem(refresh.__globals__, "history_v2_snapshot_stamp", change_before_activation)
            with pytest.raises(core["HistoryRefreshFailure"], match="source_changed"):
                refresh(args)
        assert capsys.readouterr() == ("", "")
        assert active_generation() == previous
        with closing(sqlite3.connect(sidecar)) as index:
            assert index.execute("SELECT state FROM index_generations").fetchall() == [("ready",)]
        refresh(args)
        assert json.loads(capsys.readouterr().out)["state"] == "ready"
        assert active_generation() != previous


def test_refresh_cli_emits_closed_failure_and_hides_private_details(core, monkeypatch, capsys):
    def unavailable(_args):
        raise core["HistorySourceUnavailable"]("PRIVATE_BODY_SENTINEL")

    monkeypatch.setitem(core["command_history_refresh_cli"].__globals__,
                        "command_history_source_index_refresh", unavailable)
    with pytest.raises(SystemExit) as failure:
        core["command_history_refresh_cli"](None)
    assert failure.value.code == 75
    assert capsys.readouterr() == ("", "history_projection_refresh=source_unavailable\n")


def test_v2_live_pages_and_lineage_match_in_linked_checkout(v2_source, tmp_path):
    with closing(sqlite3.connect(v2_source)) as connection, connection:
        connection.executescript("""
            INSERT INTO session_v2 VALUES
                ('ses_source', NULL, NULL, NULL, 1784073600000),
                ('ses_fork', NULL, 'ses_source', NULL, 1784073600001);
            INSERT INTO session_message VALUES
                ('msg_source', 'ses_source', 'user', 0, 1784073600000, '{"text":"DBSCTR PRIVATE_BODY_SENTINEL"}'),
                ('msg_fork', 'ses_fork', 'user', 0, 1784073600001, '{"text":"DBSCTR PRIVATE_BODY_SENTINEL"}');
        """)
    repo, linked = tmp_path / "primary", tmp_path / "linked"
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "commit", "--allow-empty", "-qm", "fixture"],
        cwd=repo, check=True, capture_output=True,
    )
    subprocess.run(["git", "worktree", "add", "--detach", str(linked)],
                   cwd=repo, check=True, capture_output=True)
    state = tmp_path / "private-state"
    command = [sys.executable, str(HELPER), "review-history", "--database", str(v2_source),
               "--state-root", str(state), "--limit", "1"]

    def page(cwd, *extra):
        result = subprocess.run([*command, *extra], cwd=cwd, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stderr
        assert "PRIVATE_BODY_SENTINEL" not in result.stdout
        return json.loads(result.stdout)

    first = page(repo)
    assert first["session_ids"] == ["ses_fork"]
    assert first["continuation"] == 1
    pinned = [argument for key in ("snapshot", "session_ceiling", "part_ceiling", "database_digest")
              for argument in ("--" + key.replace("_", "-"), str(first[key]))]
    assert page(linked, *pinned) == first
    assert page(linked, *pinned, "--cursor", "1")["session_ids"] == ["ses_source"]
    assert page(linked, "--excluded-session-id", "ses_source")["session_ids"] == []
    assert page(repo, "--excluded-session-id", "ses_fork")["session_ids"] == ["ses_source"]
    with closing(sqlite3.connect(v2_source)) as connection, connection:
        connection.execute("UPDATE session_message SET data='{\"text\":\"changed\"}' WHERE id='msg_fork'")
    stale = subprocess.run([*command, *pinned], cwd=linked, capture_output=True, text=True, timeout=30)
    assert stale.returncode != 0 and not stale.stdout
    assert not (state / "reviews/history-source-index.sqlite3").exists()


def test_v2_live_validates_off_page_parts_after_exclusions(v2_source, tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    with closing(sqlite3.connect(v2_source)) as connection, connection:
        connection.executescript("""
            INSERT INTO session_v2 VALUES
                ('ses_bad', NULL, NULL, 'builder-openai', 1784073600000),
                ('ses_new', NULL, NULL, 'builder-openai', 1784073600001);
            INSERT INTO session_message VALUES
                ('msg_bad', 'ses_bad', 'assistant', 0, 1784073600000,
                 '{"content":[{"type":"text","text":"one","text":"two"}]}');
        """)
    command = [sys.executable, str(HELPER), "review-history", "--database", str(v2_source),
               "--state-root", str(tmp_path / "private-state"), "--limit", "1"]
    invalid = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert (invalid.returncode, invalid.stdout, invalid.stderr) == (
        1, "", "dbsctrctl: analytics projection unavailable: unsupported_history_source\n",
    )
    allowed = subprocess.run([*command, "--excluded-session-id", "ses_bad"], cwd=tmp_path,
                             capture_output=True, text=True, timeout=30)
    assert allowed.returncode == 0, allowed.stderr
    assert json.loads(allowed.stdout)["session_ids"] == ["ses_new"]


def test_late_fork_is_suppressed_in_retained_history(v2_source, tmp_path, core, capsys):
    with closing(sqlite3.connect(v2_source)) as connection, connection:
        connection.execute("INSERT INTO session_v2 VALUES ('ses_late',NULL,'ses_forgotten',NULL,1784073600000)")
    state = tmp_path / "private-state"
    clock = 1784073600000
    scan = {"snapshot": clock, "session_ceiling": 1, "part_ceiling": 0, "database_digest": "a" * 64}
    item = core["candidate_history_evidence"](
        {"session_id": "ses_late", "cycles": [], "last_activity": clock}, scan)
    with core["review_lock"](state), closing(core["ensure_ledger_for_write"](state)) as ledger, ledger:
        core["ledger_put_history_evidence"](ledger, item)
        ledger.execute("INSERT INTO review_tombstones VALUES ('forgotten_session', ?, ?)",
                       ("ses_forgotten", clock))
    args = core["parser"]().parse_args(["review-history", "--archive-only", "--database", str(v2_source),
                                       "--state-root", str(state)])
    core["agent_analytics_output"](lambda: args.func(args))
    assert json.loads(capsys.readouterr().out)["session_ids"] == []


def test_v2_forget_rolls_back_on_source_change(v2_source, tmp_path, core, monkeypatch):
    with closing(sqlite3.connect(v2_source)) as connection, connection:
        connection.execute("INSERT INTO session_v2 VALUES ('ses_source',NULL,NULL,NULL,1784073600000)")
    state = tmp_path / "private-state"
    stage = core["stage_pre_forget_state"]

    def changed_source(*args):
        staged = stage(*args)
        with closing(sqlite3.connect(v2_source)) as connection, connection:
            connection.execute(
                "INSERT INTO session_v2 VALUES ('ses_late',NULL,'ses_source',NULL,1784073600000)")
        return staged

    monkeypatch.setitem(core["command_review_forget"].__globals__, "stage_pre_forget_state", changed_source)
    args = core["parser"]().parse_args(
        ["review-forget", "--database", str(v2_source), "--state-root", str(state), "--session-id", "ses_source"])
    with pytest.raises(core["HistorySourceUnavailable"]):
        args.func(args)
    assert core["review_index"](state)["forgotten_sessions"] == {}


def test_interactive_history_never_waits_for_review_lock(v2_source, tmp_path, core):
    state = tmp_path / "private-state"
    with core["review_lock"](state) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = subprocess.run(
            [sys.executable, str(HELPER), "incident-scan", "--summary-only",
             "--database", str(v2_source), "--state-root", str(state)],
            cwd=tmp_path, capture_output=True, text=True, timeout=5,
        )
    assert (result.returncode, result.stdout, result.stderr) == (75, "", "source_index_unavailable\n")


def test_v2_refresh_projects_split_and_inline_calls_once(v2_source, tmp_path, core, monkeypatch, capsys):
    with closing(sqlite3.connect(v2_source)) as connection, connection:
        connection.executescript("""
            CREATE TABLE session_part(
                message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT,
                call_id TEXT, time_created INTEGER, data TEXT
            );
            INSERT INTO session_v2 VALUES ('ses_fixture', NULL, NULL, NULL, 1784073600000);
            INSERT INTO session_message VALUES
                ('msg_user', 'ses_fixture', 'user', 0, 1784073600000, '{"text":"DBSCTR"}'),
                ('msg_split', 'ses_fixture', 'assistant', 1, 1784073600001, '{"content":[]}'),
                ('msg_inline', 'ses_fixture', 'assistant', 2, 1784073600002,
                 '{"content":[{"type":"tool","id":"call","name":"read","state":{"status":"completed"}}]}');
            INSERT INTO session_part VALUES ('msg_split', 'ses_fixture', 0, 'tool', 'call', 1784073600001,
                '{"type":"tool","id":"call","name":"read","state":{
                    "status":"error","error":{"code":"timeout","message":"PRIVATE_BODY_SENTINEL"}}}');
        """)
    state = tmp_path / "private-state"
    common = ["--database", str(v2_source), "--state-root", str(state)]
    command = [sys.executable, str(HELPER)]
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    refresh = subprocess.run(
        [*command, "history-source-index-refresh", *common], cwd=tmp_path,
        capture_output=True, text=True, timeout=30,
    )
    assert refresh.returncode == 0, refresh.stderr
    assert json.loads(refresh.stdout)["material_rows"] == 3
    sidecar = state / "reviews/history-source-index.sqlite3"
    with closing(sqlite3.connect(sidecar)) as index:
        assert index.execute(
            "SELECT part_rowid,tool_state,failure_class FROM index_rows ORDER BY part_rowid"
        ).fetchall() == [(1, None, None), (2, "failed", "timed_out"), (3, "success", None)]
    assert b"PRIVATE_BODY_SENTINEL" not in sidecar.read_bytes()
    for arguments in (["incident-scan", "--summary-only"], ["review-history", "--aggregate-only"]):
        report = subprocess.run(
            [*command, *arguments, *common], cwd=tmp_path, capture_output=True, text=True, timeout=30,
        )
        assert report.returncode == 0, report.stderr
        assert "PRIVATE_BODY_SENTINEL" not in report.stdout
        assert json.loads(report.stdout)["schema_version"] == 1
    connect = sqlite3.connect
    native_reads = []

    def protected_connect(database, *args, **kwargs):
        connection = connect(database, *args, **kwargs)
        if database == v2_source.as_uri() + "?mode=ro":
            def authorize(action, table, column, schema, trigger):
                if action == sqlite3.SQLITE_READ and table in ("session_message", "session_part") and column == "data":
                    native_reads.append(table)
                    return sqlite3.SQLITE_DENY
                return sqlite3.SQLITE_OK
            connection.set_authorizer(authorize)
        return connection

    monkeypatch.setattr(sqlite3, "connect", protected_connect)
    monkeypatch.chdir(tmp_path)
    for arguments in (["incident-scan", "--summary-only"], ["review-history", "--aggregate-only"]):
        parsed = core["parser"]().parse_args([*arguments, *common])
        core["agent_analytics_output"](lambda: parsed.func(parsed))
        checked = json.loads(capsys.readouterr().out)
        assert checked["schema_version"] == 1
    replay = core["parser"]().parse_args(["review-history", "--capture-id", checked["capture_id"], *common])
    core["agent_analytics_output"](lambda: replay.func(replay))
    assert json.loads(capsys.readouterr().out)["session_ids"] == ["ses_fixture"]
    with closing(connect(v2_source)) as connection, connection:
        connection.execute("UPDATE session_v2 SET fork_session_id='ses_missing' WHERE id='ses_fixture'")
    with pytest.raises(core["SourceIndexUnavailable"]):
        core["agent_analytics_output"](lambda: replay.func(replay))
    assert not capsys.readouterr().out
    assert native_reads == []
