"""Behavioral contracts for the default-off local advisory runner."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from continuous_validation import runner


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, text=True,
                          capture_output=True).stdout.strip()


@pytest.fixture
def worktree(tmp_path):
    primary = tmp_path / "primary"
    primary.mkdir()
    git(primary, "init", "-b", "main")
    git(primary, "config", "user.name", "Fixture")
    git(primary, "config", "user.email", "fixture@invalid")
    git(primary, "config", "commit.gpgsign", "false")
    (primary / "source.py").write_text("value = 1\n")
    (primary / "removed.py").write_text("old = True\n")
    (primary / ".gitignore").write_text(".env\nignored/\n")
    git(primary, "add", ".")
    git(primary, "commit", "-m", "base")
    target = tmp_path / "task"
    git(primary, "worktree", "add", "-b", "task", str(target))
    return target


def private_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(json.dumps(value))
    path.chmod(0o600)
    return path


def test_disabled_runner_never_executes_adapter_or_creates_state(tmp_path):
    state = tmp_path / "absent"
    config = private_json(tmp_path / "enrollment.json", {
        "schema_version": 1, "enabled": False, "state_dir": str(state)})
    result = runner.run_request({"schema_version": 1, "enrollment": str(config),
                                 "trigger": "edit", "request_id": "disabled"})
    assert result["status"] == "disabled"
    assert not state.exists()


def test_unknown_fields_and_invalid_session_fail_closed():
    with pytest.raises(runner.ValidationError):
        runner.validate_enrollment({"schema_version": 1, "enabled": False,
                                    "automatic_enable_everywhere": True})


def test_dirty_snapshot_is_clean_git_and_preserves_original_checkout(worktree, tmp_path):
    before_head = git(worktree, "rev-parse", "HEAD")
    before_index = Path(git(worktree, "rev-parse", "--path-format=absolute", "--git-path", "index")).read_bytes()
    (worktree / "source.py").write_text("value = 2\n")
    (worktree / "removed.py").unlink()
    (worktree / "new.py").write_text("new = True\n")
    (worktree / ".env").write_text("PRIVATE_FIXTURE=do-not-copy\n")
    result = runner.capture_snapshot(worktree, ["**"], tmp_path / "state", before_head)
    snapshot = Path(result["path"])
    assert (snapshot / "source.py").read_text() == "value = 2\n"
    assert (snapshot / "new.py").exists()
    assert not (snapshot / "removed.py").exists()
    assert not (snapshot / ".env").exists()
    assert git(snapshot, "status", "--porcelain", "--untracked-files=no") == ""
    assert set(git(snapshot, "diff", "--name-only", result["base"] + "...HEAD").splitlines()) == {"new.py", "removed.py", "source.py"}
    assert git(worktree, "rev-parse", "HEAD") == before_head
    assert Path(git(worktree, "rev-parse", "--path-format=absolute", "--git-path", "index")).read_bytes() == before_index


def test_snapshot_content_identity_changes_with_source_and_modes(worktree, tmp_path):
    base = git(worktree, "rev-parse", "HEAD")
    first = runner.capture_snapshot(worktree, ["**"], tmp_path / "state", base)
    second = runner.capture_snapshot(worktree, ["**"], tmp_path / "state", base)
    assert first["id"] == second["id"]
    (worktree / "source.py").chmod(0o755)
    third = runner.capture_snapshot(worktree, ["**"], tmp_path / "state", base)
    assert third["id"] != first["id"]


def test_snapshot_refuses_escaping_symlink(worktree, tmp_path):
    private = tmp_path / "private"
    private.write_text("private fixture\n")
    (worktree / "escape.py").symlink_to(private)
    with pytest.raises(runner.ValidationError):
        runner.capture_snapshot(worktree, ["**"], tmp_path / "state", git(worktree, "rev-parse", "HEAD"))


ADAPTER = r'''import json,platform,sys,time
from pathlib import Path
request=json.load(sys.stdin)
config=request.get('config',{})
action=sys.argv[1]
def check(name,kind):
    return {'id':name,'class':kind,'backend':'native','lane':{'os':sys.platform,'architecture':platform.machine(),'python':platform.python_version(),'tools':{},'dependencies':{}},'timeout_seconds':3,'cacheable':False,'configuration':{}}
if action=='describe':
    value={'schema_version':1,'adapter_id':'fixture','input_patterns':['**'],'checks':[check('quick','cheap'),check('slow','expensive')]}
elif action=='select':
    value={'schema_version':1,'checks':['unknown'] if config.get('unknown') else ['quick','slow'],'reason':'fixture scope','complete':not config.get('incomplete',False)}
else:
    Path(request['log_path']).write_text('started\n')
    time.sleep(config.get('delay',0))
    failed='fail' in (Path(request['snapshot'])/'source.py').read_text()
    Path(request['log_path']).write_text('private fixture log\n')
    value={'schema_version':1,'check_id':request['check']['id'],'status':'failed' if failed else 'passed','exit_code':1 if failed else 0,'runtime':{'python':platform.python_version()},'test_ids':['fixture::case'],'diagnostic_codes':['assertion_failed'] if failed else []}
print(json.dumps(value))
'''


@pytest.fixture
def configured(worktree, tmp_path, monkeypatch):
    adapter = worktree / '.ci/adapter.py'
    adapter.parent.mkdir()
    adapter.write_text(ADAPTER)
    git(worktree, 'add', '.ci/adapter.py')
    git(worktree, 'commit', '-m', 'fixture adapter')
    value = {
        'schema_version': 1, 'enabled': True, 'mode': 'shadow',
        'worktree': str(worktree), 'adapter': '.ci/adapter.py',
        'adapter_digest': hashlib.sha256(adapter.read_bytes()).hexdigest(),
        'adapter_python': sys.executable, 'adapter_config': {},
        'repository_id': runner.repository_id(worktree),
        'session_id': str(uuid.uuid4()), 'cycle_id': 'fixture-cycle',
        'base': git(worktree, 'rev-parse', 'HEAD'), 'state_dir': str(tmp_path / 'state'),
    }
    path = private_json(tmp_path / 'enrollment.json', value)
    monkeypatch.setattr(runner, 'cycle_open', lambda _, binding=None: True)
    monkeypatch.setattr(runner, 'budget_root', lambda: tmp_path / 'shared-admission')
    monkeypatch.setattr(runner, 'pressure', lambda _: False)
    return path, value


def request(path, trigger='edit'):
    return {'schema_version': 1, 'enrollment': str(path), 'trigger': trigger}


def test_edit_runs_cheap_checks_and_retains_heavy_requirement(configured):
    path, _ = configured
    result = runner.run_request(request(path))
    assert result['status'] == 'pending'
    assert result['pending_checks'] == ['slow']
    assert [(item['check_id'], item['status']) for item in result['observations']] == [('quick', 'passed')]
    assert result['observations'][0]['executed'] is True
    assert result['observations'][0]['cache_reused'] is False


def test_checkpoint_runs_both_owned_checks_and_preserves_private_evidence(configured):
    path, value = configured
    result = runner.run_request(request(path, 'checkpoint'))
    assert result['status'] == 'passed'
    assert result['pending_checks'] == []
    assert len(result['observations']) == 2
    for observation in result['observations']:
        artifact = Path(value['state_dir']) / 'observations' / (observation['id'] + '.json')
        assert json.loads(artifact.read_text())['snapshot_id'] == result['snapshot_id']
        assert artifact.stat().st_mode & 0o077 == 0


@pytest.mark.parametrize('boundary', ['before_run', 'after_describe', 'inside_capture', 'after_capture'])
def test_checkpoint_head_advance_never_reaches_selection_or_checks(configured, monkeypatch, boundary):
    path, value = configured
    root = Path(value['worktree'])
    head = git(root, 'rev-parse', 'HEAD')
    selected = []
    original_adapter = runner.adapter_call
    original_capture = runner.capture_snapshot

    def advance():
        git(root, 'commit', '--allow-empty', '-m', 'advance after checkpoint eligibility')

    def adapter_call(enrollment, action, *args, **kwargs):
        if action in {'select', 'execute'}:
            selected.append(action)
        result = original_adapter(enrollment, action, *args, **kwargs)
        if action == 'describe' and boundary == 'after_describe':
            advance()
        return result

    def capture(*args, **kwargs):
        if boundary == 'inside_capture':
            advance()
        result = original_capture(*args, **kwargs)
        if boundary == 'after_capture':
            advance()
        return result

    monkeypatch.setattr(runner, 'adapter_call', adapter_call)
    monkeypatch.setattr(runner, 'capture_snapshot', capture)
    if boundary == 'before_run':
        advance()
    result = runner.run_request({**request(path, 'checkpoint'), 'checkpoint_head': head})
    assert result['status'] == 'interrupted'
    assert result['error_code'] == 'checkpoint_head_changed'
    assert result['observations'] == []
    assert selected == []


def test_checkpoint_head_matching_capture_runs_and_is_digest_bound(configured):
    path, value = configured
    head = git(Path(value['worktree']), 'rev-parse', 'HEAD')
    payload = {**request(path, 'checkpoint'), 'request_id': 'bound-checkpoint', 'checkpoint_head': head}
    first = runner.run_request(payload)
    assert first['status'] == 'passed'
    assert len(first['observations']) == 2
    repeated = runner.run_request(payload)
    assert repeated['new_execution'] is False
    assert repeated['coalesced_with'] == payload['request_id']
    with pytest.raises(runner.ValidationError, match='request_identity_reused'):
        runner.run_request({**payload, 'checkpoint_head': 'a' * 40})


@pytest.mark.parametrize('head', [True, None, {}, [], 'HEAD', 'a' * 39, 'a' * 41, 'A' * 40, 'g' * 64])
def test_checkpoint_head_requires_a_full_lowercase_object_id(configured, head):
    path, value = configured
    with pytest.raises(runner.ValidationError, match='invalid_checkpoint_head'):
        runner.run_request({**request(path, 'checkpoint'), 'checkpoint_head': head})
    assert not Path(value['state_dir']).exists()


@pytest.mark.parametrize('trigger', ['edit', 'manual'])
def test_checkpoint_head_is_not_accepted_for_other_triggers(configured, trigger):
    path, value = configured
    head = git(Path(value['worktree']), 'rev-parse', 'HEAD')
    with pytest.raises(runner.ValidationError, match='invalid_checkpoint_head'):
        runner.run_request({**request(path, trigger), 'checkpoint_head': head})
    assert not Path(value['state_dir']).exists()


@pytest.mark.parametrize('length', [40, 64])
def test_checkpoint_head_full_formats_are_valid_but_mismatched_capture_is_interrupted(configured, length):
    path, _ = configured
    result = runner.run_request({**request(path, 'checkpoint'), 'checkpoint_head': 'a' * length})
    assert result['status'] == 'interrupted'
    assert result['error_code'] == 'checkpoint_head_changed'
    assert result['observations'] == []


def test_closed_task_does_not_create_state_or_execute_adapter(configured, monkeypatch):
    path, value = configured
    monkeypatch.setattr(runner, 'cycle_open', lambda _, binding=None: False)
    with pytest.raises(runner.ValidationError, match='enrolled_task_closed'):
        runner.run_request(request(path))
    assert not Path(value['state_dir']).exists()


def test_selection_cannot_claim_unknown_check_or_silently_complete(configured):
    path, value = configured
    private_json(path, {**value, 'adapter_config': {'unknown': True}})
    rejected = runner.run_request(request(path))
    assert rejected['status'] == 'unavailable'
    assert rejected['error_code'] == 'invalid_selection'
    private_json(path, {**value, 'adapter_config': {'incomplete': True}})
    result = runner.run_request(request(path, 'checkpoint'))
    assert result['status'] == 'pending'
    assert 'selection_incomplete' in result['pending_checks']


def test_adapter_change_requires_explicit_reenrollment(configured):
    path, value = configured
    adapter = Path(value['worktree']) / value['adapter']
    adapter.write_text(adapter.read_text() + '\n# new adapter\n')
    with pytest.raises(runner.ValidationError, match='adapter_identity_changed'):
        runner.run_request(request(path))


def test_current_failure_uses_structured_feedback_only(configured, monkeypatch):
    from continuous_validation import feedback
    path, value = configured
    (Path(value['worktree']) / 'source.py').write_text('fail = True\n')
    delivered = []
    def deliver(enrollment, observation, **kwargs):
        delivered.append((enrollment, observation, kwargs))
        return {'status': 'accepted'}
    monkeypatch.setattr(feedback, 'deliver', deliver)
    result = runner.run_request(request(path))
    assert result['status'] == 'failed'
    assert len(delivered) == 1
    assert delivered[0][1]['diagnostic_codes'] == ['assertion_failed']
    assert 'private fixture log' not in json.dumps(result)
    assert delivered[0][2]['current_snapshot_id'] == result['snapshot_id']


def test_stop_during_execution_interrupts_result_and_suppresses_feedback(configured, monkeypatch):
    import threading
    path, value = configured
    private_json(path, {**value, 'adapter_config': {'delay': 1.0}})
    def disable_started_execution():
        import time
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            logs = Path(value['state_dir']) / 'logs'
            if logs.exists() and any('started' in item.read_text() for item in logs.glob('*.log')):
                private_json(path, {**value, 'enabled': False})
                return
            time.sleep(0.02)
        raise AssertionError('fixture check never started')
    timer = threading.Thread(target=disable_started_execution)
    timer.start()
    try:
        result = runner.run_request(request(path))
    finally:
        timer.join(12)
    assert result['status'] == 'pending'
    assert result['observations'][0]['status'] == 'interrupted'
    assert 'feedback' not in result['observations'][0]


def test_budget_serializes_expensive_checks_across_processes(tmp_path):
    import multiprocessing
    context = multiprocessing.get_context('fork')
    shared = tmp_path / 'budget'
    queue = context.Queue()
    def worker(label):
        with runner.Budget(shared, 2, 1).slot('expensive', timeout=3):
            queue.put(('start', label, __import__('time').monotonic()))
            __import__('time').sleep(0.2)
            queue.put(('end', label, __import__('time').monotonic()))
    first = context.Process(target=worker, args=('first',))
    second = context.Process(target=worker, args=('second',))
    first.start()
    second.start()
    events = [queue.get(timeout=5) for _ in range(4)]
    first.join(5)
    second.join(5)
    assert first.exitcode == second.exitcode == 0
    assert [event[0] for event in sorted(events, key=lambda item: item[2])] == ['start', 'end', 'start', 'end']


@pytest.mark.parametrize("trigger,interactive", [
    ("manual", True), ("affected", True), ("checkpoint", True), ("edit", False), ("commit", False),
])
def test_admission_priority_comes_from_request_kind(configured, monkeypatch, trigger, interactive):
    from contextlib import contextmanager

    path, value = configured
    private_json(path, {**value, "adapter_config": {"interactive": not interactive}})
    payload = {**request(path, trigger), "request_id": "interactive-" + uuid.uuid4().hex}
    with pytest.raises(runner.ValidationError, match="invalid_schema"):
        runner.run_request({**payload, "interactive": True})
    original = runner.Budget.slot
    admitted = []

    @contextmanager
    def observe(budget, kind, *args, **kwargs):
        with original(budget, kind, *args, **kwargs) as waited:
            entry, = runner.read_private(budget.index)["entries"]
            assert set(entry) == {"token", "class", "target", "state", "created"}
            assert entry["state"] == "running" and entry["target"] == "local"
            admitted.append((kind, entry["token"].startswith("interactive-")))
            yield waited

    monkeypatch.setattr(runner.Budget, "slot", observe)
    result = runner.run_request(payload)
    assert result["status"] == ("pending" if trigger == "edit" else "passed")
    kinds = ["cheap", "cheap"] + ([] if trigger == "edit" else ["expensive"])
    assert admitted == [(kind, interactive) for kind in kinds]  # preparation and every selected check


@pytest.mark.parametrize("background", ["cheap", "expensive"])
def test_admission_priority_only_reorders_waiters(tmp_path, background):
    import time
    from concurrent.futures import ThreadPoolExecutor

    root = tmp_path / "shared"
    owner = runner.Budget(root, 1, 1)
    order = []

    def work(label, kind, interactive):
        budget = runner.Budget(root, 2, 1, target=label, interactive=interactive)
        with budget.slot(kind, timeout=10):
            entries = runner.read_private(budget.index)["entries"]
            assert [row["target"] for row in entries if row["state"] == "running"] == [label]
            order.append(label)

    # Register in a known order while the sole running lease remains charged.
    with ThreadPoolExecutor(3) as pool:
        with owner.slot("expensive"):
            holder, = runner.read_private(owner.index)["entries"]
            futures = []
            for label, kind in [("ci", background), ("first", "expensive"), ("second", "expensive")]:
                future = pool.submit(work, label, kind, label != "ci")
                futures.append(future)
                deadline = time.monotonic() + 5
                while not any(item["target"] == label and item["state"] == "queued"
                              for item in runner.read_private(owner.index)["entries"]):
                    if future.done():
                        future.result()
                        pytest.fail("waiter displaced an admitted owner")
                    assert time.monotonic() < deadline
                    time.sleep(0.01)
                assert runner.read_private(owner.index)["entries"][0] == holder and order == []
        for future in futures:
            future.result(timeout=12)
    assert order == ["first", "second", "ci"]
    assert runner.read_private(owner.index)["entries"] == [] and not list(root.glob("*.lease"))


def test_admission_priority_respects_charged_slots_and_pressure(tmp_path):
    root = tmp_path / "shared"
    owner = runner.Budget(root, 2, 2)
    foreground = runner.Budget(root, 2, 2, interactive=True)
    limits = {"max_running": 2, "max_expensive": 2}
    private_json(owner.index, {"schema_version": 2, "entries": [], "limits": limits})
    with owner.slot("expensive"):
        with pytest.raises(runner.Deferred, match="admission_deferred"):
            with foreground.slot("expensive", timeout=0.2):
                pytest.fail("priority cannot open a second expensive slot")
        with foreground.slot("cheap"):
            assert len(runner.read_private(owner.index)["entries"]) == 2
    with pytest.raises(runner.Deferred, match="admission_deferred"):
        with foreground.slot("expensive", timeout=0.2, pressure=lambda: True):
            pytest.fail("interactive work must respect pressure")
    with pytest.raises(runner.Interrupted, match="superseded"):
        with foreground.slot("cheap", cancel=lambda: True):
            pytest.fail("canceled waiter admitted")
    assert runner.read_private(owner.index) == {"schema_version": 2, "entries": [], "limits": limits}
    assert not list(root.glob("*.lease"))


def test_admission_priority_preserves_cheap_preference_and_aging(tmp_path):
    budget = runner.Budget(tmp_path / "shared")
    queued = {"state": "queued", "class": "expensive", "target": "local"}
    old = dict(queued, token=uuid.uuid4().hex, created=0)
    checkpoint = dict(queued, token="interactive-" + uuid.uuid4().hex, created=10)
    quick = {**checkpoint, "class": "cheap", "token": "interactive-" + uuid.uuid4().hex, "created": 11}
    value = {"schema_version": 2, "entries": [old, checkpoint, quick],
             "limits": {"max_running": 2, "max_expensive": 1}}
    assert budget._next_waiter(value, 12) == quick
    assert budget._next_waiter(value, 16) == checkpoint
    old["state"] = "running"
    assert budget._next_waiter(value, 16) == quick


def test_admission_priority_pressure_does_not_block_cheap_work(tmp_path, monkeypatch):
    from types import SimpleNamespace

    root = tmp_path / "shared"
    owner = runner.Budget(root, 2, 1)
    interactive = runner.Budget(root, 2, 1, interactive=True)
    elapsed = 0

    def advance(_):
        nonlocal elapsed
        elapsed += 1
        entries = runner.read_private(owner.index)["entries"]
        if elapsed == 1:
            assert [item["state"] for item in entries] == ["running", "queued"]
        elif elapsed == 2:
            assert [item["state"] for item in entries] == ["running"]
            with owner.slot("cheap", timeout=1):
                assert len(runner.read_private(owner.index)["entries"]) == 2

    monkeypatch.setattr(runner, "time", SimpleNamespace(monotonic=lambda: elapsed, sleep=advance))
    with owner.slot("expensive"):
        with pytest.raises(runner.Deferred, match="admission_deferred"):
            with interactive.slot("expensive", timeout=2, pressure=lambda: elapsed == 1):
                pytest.fail("another expensive lease is still charged")
        assert elapsed == 3 and len(runner.read_private(owner.index)["entries"]) == 1
    assert runner.read_private(owner.index)["entries"] == [] and not list(root.glob("*.lease"))


def test_admission_priority_cannot_discard_uncertain_work(tmp_path):
    root = tmp_path / "shared"
    foreground = runner.Budget(root, interactive=True)
    with pytest.raises(runner.UncertainTermination):
        with foreground.slot("expensive"):
            raise runner.UncertainTermination("unsettled")
    unknown, = runner.read_private(foreground.index)["entries"]
    assert unknown["state"] == "unknown" and (root / (unknown["token"] + ".lease")).exists()
    with pytest.raises(runner.ValidationError, match="admission_completion_unknown"):
        with foreground.slot("cheap"):
            pytest.fail("unresolved local execution")
    other = runner.Budget(root, target="other", interactive=True)
    with pytest.raises(runner.Deferred, match="admission_deferred"):
        with other.slot("expensive", timeout=0.2):
            pytest.fail("other target must still charge the unknown execution")
    with other.slot("cheap"):
        assert runner.read_private(other.index)["entries"][0] == unknown
    assert runner.read_private(other.index)["entries"] == [unknown]


def test_admission_priority_at_inventory_bound_preserves_index(tmp_path):
    budget = runner.Budget(tmp_path / "shared", interactive=True)
    entries = [{"token": f"retained-{i}", "class": "cheap", "state": "unknown",
                "target": "other", "created": i} for i in range(256)]
    private_json(budget.index, {"schema_version": 2, "entries": entries,
                                "limits": {"max_running": 2, "max_expensive": 1}})
    before = budget.index.read_bytes()
    with pytest.raises(runner.Deferred, match="admission_deferred"):
        with budget.slot("cheap", timeout=0.2):
            pytest.fail("full inventory admitted a waiter")
    assert budget.index.read_bytes() == before and not list(budget.root.glob("*.lease"))


def test_admission_priority_rejects_duplicate_lease_without_cleanup(tmp_path):
    budget = runner.Budget(tmp_path / "shared", interactive=True)
    item = {"token": "interactive-" + uuid.uuid4().hex, "class": "cheap", "target": "other",
            "state": "unknown", "created": 1}
    private_json(budget.index, {"schema_version": 2, "entries": [item, item],
                                "limits": {"max_running": 3, "max_expensive": 1}})
    before = budget.index.read_bytes()
    with pytest.raises(runner.ValidationError, match="admission_inventory_invalid"):
        with budget.slot("cheap"):
            pytest.fail("ambiguous token admitted")
    assert budget.index.read_bytes() == before and not list(budget.root.glob("*.lease"))


def test_admission_priority_uncertain_write_failure_keeps_charge(tmp_path, monkeypatch):
    budget = runner.Budget(tmp_path / "shared", interactive=True)
    original = budget._read
    failed = False

    def fail_once(**kwargs):
        nonlocal failed
        if kwargs.get("cleanup") and not failed:
            failed = True
            raise OSError("settlement unavailable")
        return original(**kwargs)

    monkeypatch.setattr(budget, "_read", fail_once)
    with pytest.raises(OSError, match="settlement unavailable"):
        with budget.slot("expensive"):
            raise runner.UncertainTermination("unsettled")
    retained, = runner.read_private(budget.index)["entries"]
    assert retained["state"] == "running" and (budget.root / (retained["token"] + ".lease")).exists()
    with pytest.raises(runner.ValidationError, match="admission_completion_unknown"):
        with budget.slot("cheap"):
            pytest.fail("unconfirmed execution lost its charge")


@pytest.mark.parametrize("outcome", ["passed", "failed", "revoked", "uncertain", "late", "timeout", "linked"])
def test_commit_join_overlapping_requests_keep_independent_evidence(configured, monkeypatch, outcome):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    path, value = configured
    state = Path(value["state_dir"])
    if outcome == "failed":
        (Path(value["worktree"]) / "source.py").write_text("# fail\n")
        git(value["worktree"], "commit", "-am", "failing fixture")
    observer = dict(value, session_id=str(uuid.uuid4()), admission_timeout_seconds=1 if outcome == "timeout" else 10)
    if outcome == "linked":
        observer["worktree"] = str(path.parent / "other-task")
        git(value["worktree"], "worktree", "add", "-b", "other-task", observer["worktree"], "HEAD")
    other = private_json(path.with_name("observer.json"), observer)
    first = dict(request(path, "commit"), request_id="producer")
    second = dict(request(other, "commit"), request_id="observer")
    execute, reserve = runner.execute_adapter, runner.reserve_observations
    started, reserved, release = Event(), Event(), Event()
    calls = []

    def run(enrollment, check, payload, root, directory, cancel, execution):
        who = execution["request_id"]
        calls.append((who, check["id"]))
        if who == "producer" and check["id"] == ("slow" if outcome == "late" else "quick"):
            started.set()
            assert release.wait(15)
            if outcome == "uncertain":
                raise runner.UncertainTermination("termination_unconfirmed")
        return execute(enrollment, check, payload, root, directory, cancel, execution)

    def admit(*args, **kwargs):
        result = reserve(*args, **kwargs)
        if args[4] == "observer":
            if outcome == "revoked":
                private_json(other, {"schema_version": 1, "enabled": False})
            reserved.set()
        return result

    monkeypatch.setattr(runner, "execute_adapter", run)
    monkeypatch.setattr(runner, "reserve_observations", admit)
    with ThreadPoolExecutor(2) as pool:
        owner = pool.submit(runner.run_request, first)
        try:
            assert started.wait(8)
            follower = pool.submit(runner.run_request, second)
            assert reserved.wait(8)
            if outcome in {"revoked", "timeout"}:
                waiting = follower.result(timeout=6)
                assert not owner.done() and not waiting["new_execution"]
                assert not any(item["executed"] for item in waiting["observations"])
                if outcome == "timeout":
                    assert waiting["status"] == "pending" and waiting["pending_checks"] == ["quick", "slow"]
                else:
                    assert all(item["status"] == "interrupted" for item in waiting["observations"])
        finally:
            release.set()
        a, b = owner.result(timeout=10), follower.result(timeout=10)
    assert b["generation"] == (1 if outcome == "linked" else a["generation"] + 1)
    assert a["receipt_context"] == b["receipt_context"]
    assert len(a["observations"]) == len(b["observations"]) == 2
    assert runner.read_private(state / "retention.json")["entries"] == []
    assert len(list((state / "observations").iterdir())) == 4
    if outcome == "uncertain":
        assert calls == [("producer", "quick")]
        assert a["status"] == b["status"] == "unavailable"
        unknown, = runner.read_private(runner.budget_root() / "index.json")["entries"]
        assert unknown["state"] == "unknown" and not b["new_execution"]
        return
    assert a["status"] == ("failed" if outcome == "failed" else "passed")
    assert calls == [("producer", "quick"), ("producer", "slow")] + (
        [("observer", "quick")] if outcome == "late" else [])
    assert not runner.read_private(runner.budget_root() / "index.json")["entries"]
    if outcome in {"revoked", "timeout"}:
        return
    assert b["status"] == a["status"] and b["new_execution"] is (outcome == "late")
    for original, joined in zip(a["observations"], b["observations"], strict=True):
        assert original["id"] != joined["id"] and original["executed"]
        assert joined["request_id"] == "observer" and joined["generation"] == b["generation"]
        if outcome == "late" and joined["check_id"] == "quick":
            assert joined["executed"] and "joined_from" not in joined
            continue
        assert not joined["executed"] and not joined["cache_reused"] and joined["execution_seconds"] == 0
        assert joined["joined_from"]["id"] == original["id"]
        assert joined["joined_from"]["request_id"] == "producer"
        assert joined["log_path"] != original["log_path"] and Path(joined["log_path"]).read_bytes() == b""
        assert all(joined[k] == original[k] for k in ("status", "test_ids", "runtime", "lane", "cache_key"))
    for req, saved in ((first, a), (second, b)):
        replay = runner.run_request(req)
        assert not replay["new_execution"] and replay["observations"] == saved["observations"]
    # A later request cannot claim an already finished, non-cacheable check.
    fresh = runner.run_request(dict(second, request_id="independent"))
    assert all(item["executed"] for item in fresh["observations"])
    assert calls[-2:] == [("independent", "quick"), ("independent", "slow")]
    original = a["observations"][-1]
    private_json(state / "observations" / (original["id"] + ".json"), dict(original, test_ids=["changed"]))
    before = list(calls)
    refused = runner.run_request(second)
    assert refused["status"] == "unavailable" and not refused["new_execution"] and calls == before


@pytest.mark.parametrize("change", ["target", "config", "base", "manual", "incomplete", "unresolved"])
def test_commit_join_requires_equivalent_validated_inputs(configured, monkeypatch, change):
    path, value = configured
    other = dict(value)
    if change == "target":
        other["admission_target"] = "another-target"
    elif change == "config":
        other["adapter_config"] = {"delay": 0}
    elif change == "base":
        other["base"] = "main"
    elif change == "incomplete":
        private_json(path, dict(value, adapter_config={"incomplete": True}))
        other["adapter_config"] = {"incomplete": True}
    elif change == "unresolved":
        prepare = runner.prepare_selection

        def describe(*args, **kwargs):
            manifest, patterns, snapshot = prepare(*args, **kwargs)
            for check in manifest["checks"]:
                check["lane"]["tools"] = {"uv": "identity unresolved"}
            return manifest, patterns, snapshot

        monkeypatch.setattr(runner, "prepare_selection", describe)
    second = private_json(path.with_name("different.json"), {**other, "admission_timeout_seconds": 1})
    reserve = runner.reserve_observations
    nested = []

    def overlap(*args, **kwargs):
        result = reserve(*args, **kwargs)
        monkeypatch.setattr(runner, "reserve_observations", reserve)
        nested.append(runner.run_request(request(second, "manual" if change == "manual" else "commit")))
        return result

    monkeypatch.setattr(runner, "reserve_observations", overlap)
    first = runner.run_request(request(path, "commit"))
    for result in (first, nested[0]):
        assert len(result["observations"]) == 2
        assert all(item["executed"] and "joined_from" not in item for item in result["observations"])


def test_commit_join_dead_owner_keeps_its_reservation(configured, monkeypatch):
    path, value = configured
    begin = runner.start_observation
    state = Path(value["state_dir"])

    def crash(directory, identity):
        begin(directory, identity)
        raise SystemExit(1)

    monkeypatch.setattr(runner, "start_observation", crash)
    with pytest.raises(SystemExit):
        runner.run_request(dict(request(path, "commit"), request_id="abandoned"))
    monkeypatch.setattr(runner, "start_observation", begin)
    before = runner.read_private(state / "retention.json")
    assert [item["state"] for item in before["entries"]] == ["started", "reserved"]
    private_json(path, dict(value, admission_timeout_seconds=1))
    monkeypatch.setattr(runner, "execute_adapter", lambda *args: pytest.fail("unsettled owner replaced"))
    result = runner.run_request(request(path, "commit"))
    assert result["status"] == "unavailable" and not result["new_execution"]
    assert [item["diagnostic_codes"] for item in result["observations"]] == [["commit_completion_unknown"]] * 2
    assert runner.read_private(state / "retention.json") == before


def test_commit_join_rechecks_execution_inputs_before_start(configured, monkeypatch):
    from contextlib import contextmanager

    path, _ = configured
    slot = runner.Budget.slot
    identity = runner.observation_cache_key
    changed = False

    @contextmanager
    def drift(self, kind, *args, **kwargs):
        nonlocal changed
        with slot(self, kind, *args, **kwargs) as queued:
            if kind == "expensive":
                changed = True
            yield queued

    def key(*args, **kwargs):
        return "a" * 64 if changed else identity(*args, **kwargs)

    monkeypatch.setattr(runner.Budget, "slot", drift)
    monkeypatch.setattr(runner, "observation_cache_key", key)
    result = runner.run_request(request(path, "commit"))
    quick, slow = result["observations"]
    assert quick["executed"] and quick["status"] == "passed"
    assert slow["status"] == "unavailable" and slow["diagnostic_codes"] == ["commit_execution_inputs_changed"]
    assert not slow["executed"] and Path(slow["log_path"]).read_bytes() == b""


def test_commit_join_ambiguous_owner_refuses_without_reclaim(configured, monkeypatch):
    path, value = configured
    state = Path(value["state_dir"])
    ledger = state / "retention.json"
    reserve = runner.reserve_observations

    def duplicate(*args, **kwargs):
        result = reserve(*args, **kwargs)
        current = runner.read_private(ledger)
        entry = current["entries"][0]
        assert entry["commit_owner"] is True
        current["entries"].append(dict(entry, id=uuid.uuid4().hex, request_id="another"))
        runner.write_private(ledger, current)
        return result

    monkeypatch.setattr(runner, "reserve_observations", duplicate)
    monkeypatch.setattr(runner, "execute_adapter", lambda *args: pytest.fail("ambiguous ownership"))
    result = runner.run_request(request(path, "commit"))
    assert result["status"] == "unavailable" and result["error_code"] == "commit_owner_invalid"
    assert len(runner.read_private(ledger)["entries"]) == 3
    assert not list((state / "observations").iterdir())


def test_commit_join_comparison_cannot_count_a_second_execution(tmp_path):
    left = comparison_observation(tmp_path)
    joined = {**left, "id": "second", "request_id": "observer", "generation": 2,
              "executed": False, "execution_seconds": 0,
              "joined_from": {"id": left["id"], "generation": 1,
                              "request_id": left["request_id"], "sha256": runner.digest(left)}}
    comparison = compare_pair(tmp_path, left, joined)
    assert not comparison["qualified"] and not comparison["matched"]
    assert "duplicate_sample" in comparison["qualification_reasons"][1]
    for change in ({"executed": True}, {"cache_reused": True}, {"execution_seconds": 3},
                   {"joined_from": {}}, {"joined_from": {**joined["joined_from"], "generation": 0}}, {"id": left["id"]},
                   {"joined_from": {**joined["joined_from"], "sha256": "wrong"}}):
        with pytest.raises(runner.ValidationError):
            runner.validate_observation({**joined, **change})


def comparison_observation(tmp_path, **changes):
    identities = changes.get('test_ids', ['fixture::case'])
    receipt = {'schema_version': 1, 'kind': 'pytest-junit-v1',
               'encoding': 'pytest-nodeid-or-sha256-v1', 'scope': 'completed', 'complete': True,
               'case_count': len(identities), 'reported_count': len(identities),
               'outcomes': {'passed': len(identities), 'failed': 0, 'error': 0, 'skipped': 0},
               'opaque_count': 0, 'omitted_count': 0,
               'ids_digest': runner.digest(identities), 'failed_test_ids': []}
    return {
        'schema_version': 1, 'id': 'observation-one', 'request_id': 'request-one',
        'snapshot_id': 'a' * 64, 'generation': 1, 'check_id': 'quick',
        'lane': {'os': 'linux', 'architecture': 'arm64', 'python': '3.14',
                 'tools': {'uv': '0.9.2'}, 'dependencies': {'uv.lock': 'f' * 64}},
        'manifest_digest': 'b' * 64, 'selection_digest': 'c' * 64, 'cache_key': 'd' * 64,
        'status': 'passed', 'exit_code': 0,
        'runtime': {'os': 'linux', 'architecture': 'arm64', 'python': '3.14.4', 'tools': {'uv': '0.9.2'}, 'test_identity': receipt},
        'test_ids': ['fixture::case'], 'diagnostic_codes': [], 'executed': True,
        'cache_reused': False, 'queue_seconds': 0.0, 'elapsed_seconds': 1.0,
        'execution_seconds': 1.0, 'at': '2026-10-24T00:00:00+00:00',
        'log_path': str(tmp_path / 'private.log'), 'advisory': True,
        'resource_metrics': 'unavailable', 'dagger_cache_metrics': 'unavailable', **changes,
    }


def compare_pair(tmp_path, left, right, *, distinct_samples=True):
    # Independent samples share modeled inputs, not immutable observation IDs.
    if distinct_samples:
        right = dict(right)
        if right.get('id') == 'observation-one':
            right['id'] = 'observation-two'
        if right.get('request_id') == 'request-one':
            right['request_id'] = 'request-two'
    paths = [private_json(tmp_path / 'left.json', left), private_json(tmp_path / 'right.json', right)]
    return runner.compare({'schema_version': 1, 'observations': [str(path) for path in paths]})


def test_compare_refuses_different_source_or_runtime(tmp_path):
    common = comparison_observation(tmp_path)
    result = compare_pair(tmp_path, common, {**common, 'lane': {**common['lane'], 'os': 'darwin'}})
    assert result['matched'] is False
    assert result['differences'] == ['lane']


def test_compare_rejects_sparse_json_instead_of_matching_missing_fields(tmp_path):
    with pytest.raises(runner.ValidationError):
        compare_pair(tmp_path, {'schema_version': 1}, {'schema_version': 1})


@pytest.mark.parametrize('changes,field', [
    ({'runtime': {'os': 'linux', 'architecture': 'arm64', 'python': '3.13.9', 'tools': {'uv': '0.9.2'}}}, 'runtime'),
    ({'cache_key': 'e' * 64}, 'cache_key'),
    ({'test_ids': ['fixture::different_case']}, 'test_ids'),
])
def test_compare_binds_actual_runtime_cache_and_selected_tests(tmp_path, changes, field):
    common = comparison_observation(tmp_path)
    right = {**common, **changes}
    if 'test_ids' in changes:
        right['runtime'] = {**right['runtime'], 'test_identity': comparison_observation(tmp_path, test_ids=changes['test_ids'])['runtime']['test_identity']}
    result = compare_pair(tmp_path, common, right)
    assert result['matched'] is False
    assert field in result['differences']


@pytest.mark.parametrize('changes', [
    {'elapsed_seconds': -1.0}, {'elapsed_seconds': float('nan')},
    {'execution_seconds': float('inf')}, {'elapsed_seconds': True},
    {'executed': 1}, {'cache_reused': 1}, {'generation': True},
    {'cache_key': 'missing'}, {'unexpected': True}, {'status': {}},
    {'runtime': {'os': {}, 'architecture': 'arm64', 'python': '3.14.4'}},
])
def test_compare_rejects_malformed_controller_observations(tmp_path, changes):
    common = comparison_observation(tmp_path)
    with pytest.raises(runner.ValidationError):
        compare_pair(tmp_path, common, {**common, **changes})


@pytest.mark.parametrize('runtime', [{}, {'python': 'identity unresolved'},
    {'capability': 'dagger_backend_unavailable'}, {'adapter_python': '3.14.4', 'os': 'linux', 'architecture': 'arm64'},
    {'os': 'darwin', 'architecture': 'arm64', 'python': '3.14.4'}])
def test_compare_marks_unknown_runtime_unqualified_even_when_equal(tmp_path, runtime):
    observation = comparison_observation(tmp_path, runtime=runtime)
    result = compare_pair(tmp_path, observation, observation)
    assert result['matched'] is False
    assert result['qualified'] is False
    assert result['status'] == 'unqualified'


def test_compare_separates_outcomes_and_cache_measurements_from_input_identity(tmp_path):
    common = comparison_observation(tmp_path)
    left = {**common, 'runtime': {**common['runtime'], 'cache': 'miss', 'cache_metrics': {'hits': 0}}}
    right = {**common, 'status': 'failed', 'exit_code': 1,
        'runtime': {**common['runtime'], 'cache': 'hit', 'cache_metrics': {'hits': 3}},
        'elapsed_seconds': 0.5, 'execution_seconds': 0.5,
        'resource_metrics': {'cpu_seconds': 0.2}}
    result = compare_pair(tmp_path, left, right)
    assert result['matched'] is True
    assert result['qualified'] is True
    assert result['statuses'] == ['passed', 'failed']
    assert result['executed'] == [True, True]
    assert result['cache_reused'] == [False, False]
    assert result['metric_availability'][0]['resource_metrics'] == 'unavailable'
    assert result['metric_availability'][1]['resource_metrics'] == 'available'


def test_default_status_has_no_state_side_effect(tmp_path):
    result = subprocess.run([sys.executable, str(ROOT / 'dot_local/bin/executable_continuous-validation'),
                             'status', '--json'], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == {'schema_version': 1, 'status': 'disabled', 'enabled': False}


def test_repeated_request_id_does_not_execute_again(configured):
    path, value = configured
    payload = {**request(path), 'request_id': 'one-operation'}
    first = runner.run_request(payload)
    second = runner.run_request(payload)
    assert second['new_execution'] is False
    assert second['coalesced_with'] == 'one-operation'
    assert second['observations'][0]['id'] == first['observations'][0]['id']
    assert len(list((Path(value['state_dir']) / 'snapshots').iterdir())) == 1
    git(Path(value['worktree']), 'commit', '--allow-empty', '-m', 'different source commit')
    with pytest.raises(runner.ValidationError, match='request_source_changed'):
        runner.run_request(payload)
    (Path(value['worktree']) / 'source.py').write_text('changed = True\n')
    with pytest.raises(runner.ValidationError, match='request_source_changed'):
        runner.run_request(payload)


def test_snapshot_git_objects_are_self_contained(worktree, tmp_path):
    result = runner.capture_snapshot(worktree, ['**'], tmp_path / 'state', git(worktree, 'rev-parse', 'HEAD'))
    snapshot = Path(result['path'])
    assert not (snapshot / '.git/objects/info/alternates').exists()
    assert git(snapshot, 'cat-file', '-t', result['base']) == 'commit'
    assert git(snapshot, 'remote') == ''


def test_private_records_and_schema_refuse_unsafe_inputs(tmp_path):
    path = private_json(tmp_path / 'record.json', {'schema_version': 1, 'enabled': False})
    path.chmod(0o644)
    with pytest.raises(runner.ValidationError, match='unsafe_private_record'):
        runner.load_enrollment(path)
    with pytest.raises(runner.ValidationError, match='unsupported_schema'):
        runner.validate_enrollment({'schema_version': True, 'enabled': False})
    with pytest.raises(runner.ValidationError, match='non_json_value'):
        runner.canonical({'value': float('nan')})


def test_status_inspects_records_without_executing_checks(configured):
    path, value = configured
    assert not Path(value['state_dir']).exists()
    result = runner.inspect_status(path)
    assert result['status'] == 'enrolled'
    assert result['latest_observations'] == []
    assert not Path(value['state_dir']).exists()
    assert result['capabilities']['dagger_runtime'] == 'adapter_owned_not_probed'


def test_unknown_termination_keeps_admission_blocked(tmp_path):
    budget = runner.Budget(tmp_path / 'budget')
    with pytest.raises(runner.UncertainTermination):
        with budget.slot('cheap'):
            raise runner.UncertainTermination('termination_unconfirmed')
    index = runner.read_private(tmp_path / 'budget/index.json')
    assert index['entries'][0]['state'] == 'unknown'
    with pytest.raises(runner.ValidationError, match='admission_completion_unknown'):
        with budget.slot('cheap'):
            raise AssertionError('must not admit')


def test_commit_request_is_not_interrupted_by_a_newer_head(configured, monkeypatch):
    import threading
    import time
    path, value = configured
    private_json(path, {**value, "adapter_config": {"delay": 0.8}})
    moved = threading.Event()

    def newer_demand():
        deadline = time.monotonic() + 10
        logs = Path(value["state_dir"]) / "logs"
        while time.monotonic() < deadline:
            if logs.exists() and any("started" in item.read_text() for item in logs.glob("*.log")):
                git(value["worktree"], "commit", "--allow-empty", "-m", "newer demand")
                moved.set()
                return
            time.sleep(0.02)
        raise AssertionError("fixture check never started")

    timer = threading.Thread(target=newer_demand)
    timer.start()
    try:
        result = runner.run_request({"schema_version": 1, "enrollment": str(path), "trigger": "commit",
                                     "request_id": "commit-late-result"})
    finally:
        timer.join(12)
    assert moved.is_set()
    assert result["request_id"] == "commit-late-result" and result["status"] == "passed"
    assert [(item["check_id"], item["status"], item["executed"]) for item in result["observations"]] == [
        ("quick", "passed", True), ("slow", "passed", True)]


def test_commit_snapshot_uses_committed_blobs_modes_and_selection(configured, monkeypatch):
    path, value = configured
    root = Path(value["worktree"])
    source = root / "source.py"
    source.write_text("value = 2\n")
    source.chmod(0o755)
    git(root, "commit", "-am", "selected change")
    head = git(root, "rev-parse", "HEAD")
    source.write_text("# fail: staged\n")
    source.chmod(0o644)
    git(root, "add", "source.py")
    source.write_text("# fail: unstaged\n")
    (root / "removed.py").unlink()
    (root / "local.py").write_text("editing\n")
    before = git(root, "status", "--porcelain")
    seen = []
    original = runner.adapter_call

    def observe(enrollment, action, payload, cwd, *args, **kwargs):
        if action in {"describe", "select"}:
            seen.append((action, cwd != root, (cwd / "source.py").read_bytes(),
                         os.access(cwd / "source.py", os.X_OK), (cwd / "removed.py").exists(),
                         (cwd / "local.py").exists(), payload.get("changed_paths")))
        return original(enrollment, action, payload, cwd, *args, **kwargs)

    monkeypatch.setattr(runner, "adapter_call", observe)
    payload = {**request(path, "commit"), "request_id": "committed-only"}
    result = runner.run_request(payload)
    assert seen == [("describe", True, b"value = 2\n", True, True, False, None),
                    ("select", True, b"value = 2\n", True, True, False, ["source.py"])]
    assert result["status"] == "passed" and len(result["observations"]) == 2
    assert result["receipt_context"]["head"] == head
    assert result["receipt_context"]["base"] == value["base"]
    assert git(root, "status", "--porcelain") == before
    source.write_text("# fail: another edit\n")
    replay = runner.run_request(payload)
    assert not replay["new_execution"] and replay["observations"] == result["observations"]
    assert len(seen) == 2
    assert runner.run_request(request(path, "edit"))["observations"][0]["status"] == "failed"


@pytest.mark.parametrize("boundary", ["authorization", "describe", "select"])
def test_commit_snapshot_pins_both_revisions_before_waiting(configured, monkeypatch, boundary):
    path, value = configured
    root = Path(value["worktree"])
    private_json(path, {**value, "base": "main"})
    head, base = (git(root, "rev-parse", ref) for ref in ("HEAD", "main"))
    moved = []
    original = runner.adapter_call

    def advance(step):
        if not moved and step == boundary:
            (root / "source.py").write_text("# fail: next commit\n")
            git(root, "commit", "-am", "advance")
            git(root, "update-ref", "refs/heads/main", head, base)
            moved.append(step)

    def adapter(enrollment, action, *args, **kwargs):
        advance(action)
        return original(enrollment, action, *args, **kwargs)

    monkeypatch.setattr(runner, "cycle_open", lambda _, binding=None: advance("authorization") or True)
    monkeypatch.setattr(runner, "adapter_call", adapter)
    result = runner.run_request(request(path, "commit"))
    assert moved == [boundary] and result["status"] == "passed"
    snapshot, = Path(value["state_dir"]).glob("snapshot-*.json")
    saved = runner.read_private(snapshot)
    assert (saved["head"], saved["original_base"]) == (head, base)
    assert all(item["snapshot_id"] == saved["id"] for item in result["observations"])


@pytest.mark.parametrize("change", ["head", "base", "missing_context", "swapped_base", "snapshot"])
def test_commit_snapshot_replay_requires_original_candidate(configured, change):
    path, value = configured
    root = Path(value["worktree"])
    private_json(path, {**value, "base": "main"})
    payload = {**request(path, "commit"), "request_id": "bound"}
    result = runner.run_request(payload)
    assert result["status"] == "passed"
    record = Path(value["state_dir"]) / "requests/bound.json"
    if change == "head":
        git(root, "commit", "--allow-empty", "-m", "new tip")
    elif change == "base":
        git(root, "update-ref", "refs/heads/main", "HEAD")
    else:
        journal = runner.read_private(record)
        summary = journal["result"]
        if change == "missing_context":
            summary.pop("receipt_context", None)
        elif change == "swapped_base":
            summary.setdefault("receipt_context", {})["base"] = git(root, "rev-parse", "HEAD")
        else:
            journal["files_digest"] = "0" * 64
            if "receipt_context" in summary:
                summary["receipt_context"]["content_digest"] = journal["files_digest"]
        private_json(record, journal)
    before = record.read_bytes()
    with pytest.raises(runner.ValidationError, match="request_source_changed"):
        runner.run_request(payload)
    assert record.read_bytes() == before


@pytest.mark.parametrize("outer,inner", [("commit", "edit"), ("edit", "commit"), ("commit", "commit")])
def test_commit_snapshot_separate_from_edit_supersession(configured, monkeypatch, outer, inner):
    path, value = configured
    original = runner.adapter_selection
    inner_results = []

    def select(*args, **kwargs):
        selection = original(*args, **kwargs)
        monkeypatch.setattr(runner, "adapter_selection", original)
        if inner == outer:
            git(value["worktree"], "commit", "--allow-empty", "-m", "different demand")
        inner_results.append(runner.run_request({**request(path, inner), "request_id": "inner"}))
        return selection

    monkeypatch.setattr(runner, "adapter_selection", select)
    result = runner.run_request({**request(path, outer), "request_id": "outer"})
    nested, = inner_results
    for trigger, attempt in ((inner, nested), (outer, result)):
        assert attempt["status"] == ("passed" if trigger == "commit" else "pending")
        assert len(attempt["observations"]) == (2 if trigger == "commit" else 1)
        assert all(item["generation"] == attempt["generation"] and item["request_id"] == attempt["request_id"]
                   for item in attempt["observations"])
    if inner == outer:
        assert result["snapshot_id"] != nested["snapshot_id"]
        assert result["generation"] == nested["generation"] + 1
    else:
        current = runner.read_private(runner.generation_path(value))
        assert current["request_id"] == ("outer" if outer == "edit" else "inner")
    assert runner.read_private(Path(value["state_dir"]) / "retention.json")["entries"] == []


@pytest.mark.parametrize("change", ["disable", "modify_snapshot", "move_snapshot_head", "move_snapshot_base"])
def test_commit_snapshot_refuses_changed_authority_or_selector_writes(configured, monkeypatch, change):
    path, value = configured
    private_json(path, {**value, "base": "main"})
    original = runner.adapter_selection

    def select(enrollment, trigger, manifest, snapshot, *args):
        result = original(enrollment, trigger, manifest, snapshot, *args)
        if change == "disable":
            private_json(path, {"schema_version": 1, "enabled": False})
        elif change == "move_snapshot_head":
            git(snapshot["path"], "update-ref", "HEAD", "HEAD^")
        elif change == "move_snapshot_base":
            git(snapshot["path"], "update-ref", "refs/heads/base", "HEAD")
        else:
            source = Path(snapshot["path"]) / "source.py"
            source.chmod(0o600)
            source.write_text("value = 5\n")
        return result

    monkeypatch.setattr(runner, "adapter_selection", select)
    monkeypatch.setattr(runner, "execute_adapter", lambda *args: pytest.fail("invalid commit executed"))
    result = runner.run_request(request(path, "commit"))
    assert result["status"] == "interrupted" and result["observations"] == []
    assert result["error_code"] == ("superseded" if change == "disable" else "selection_changed")


def test_commit_snapshot_never_runs_uncommitted_adapter(configured, monkeypatch):
    path, value = configured
    adapter = Path(value["worktree"]) / value["adapter"]
    adapter.write_text(ADAPTER + "\n# local changes\n")
    private_json(path, {**value, "adapter_digest": hashlib.sha256(adapter.read_bytes()).hexdigest()})
    monkeypatch.setattr(runner, "adapter_call", lambda *args, **kwargs: pytest.fail("uncommitted adapter ran"))
    result = runner.run_request(request(path, "commit"))
    assert result["status"] == "unavailable" and result["error_code"] == "adapter_identity_changed"


@pytest.mark.parametrize("change", ["moved_base", "untracked_symlink"])
def test_commit_snapshot_keeps_stale_failures_private(configured, monkeypatch, change):
    from continuous_validation import feedback
    path, value = configured
    root = Path(value["worktree"])
    (root / "source.py").write_text("# fail: committed error\n")
    git(root, "commit", "-am", "failing candidate")
    private_json(path, {**value, "base": "main"})
    original = runner.execute_adapter

    def execute(*args):
        result = original(*args)
        if result["check_id"] == "quick":
            if change == "moved_base":
                git(root, "update-ref", "refs/heads/main", "HEAD")
            else:
                (root / "editing.py").symlink_to(root / "source.py")
        return result

    monkeypatch.setattr(runner, "execute_adapter", execute)
    monkeypatch.setattr(feedback, "deliver", lambda *a, **kw: pytest.fail("stale feedback"))
    result = runner.run_request(request(path, "commit"))
    assert result["status"] == "failed"
    assert [obs["status"] for obs in result["observations"]] == ["failed", "failed"]
    assert all("feedback" not in obs for obs in result["observations"])


def test_commit_snapshot_refuses_changed_input_before_next_check(configured, monkeypatch):
    path, _ = configured
    original = runner.execute_adapter
    calls = []

    def execute(enrollment, check, payload, *args):
        calls.append(check["id"])
        result = original(enrollment, check, payload, *args)
        source = Path(payload["snapshot"]) / "source.py"
        source.chmod(0o600)
        source.write_text("edited by check\n")
        return result

    monkeypatch.setattr(runner, "execute_adapter", execute)
    result = runner.run_request(request(path, "commit"))
    assert calls == ["quick"]
    assert result["status"] == "unavailable"
    assert [obs["executed"] for obs in result["observations"]] == [True, False]
    assert all(obs["diagnostic_codes"] == ["snapshot_modified_by_check"] for obs in result["observations"])


def test_commit_snapshot_rejects_repeated_blob_expansion(configured, monkeypatch):
    path, value = configured
    root = Path(value["worktree"])
    for name in ("one", "two", "three"):
        (root / name).write_bytes(b"x" * 8192)
    git(root, "add", "one", "two", "three")
    git(root, "commit", "-m", "identical paths")
    monkeypatch.setattr(runner, "MAX_SOURCE", 16384)
    monkeypatch.setattr(runner, "adapter_call", lambda *a, **kw: pytest.fail("expanded source admitted"))
    result = runner.run_request(request(path, "commit"))
    assert result["status"] == "unavailable" and result["error_code"] == "source_limit"


@pytest.mark.parametrize("change", ["disable", "close"])
def test_commit_snapshot_rechecks_authority_after_admission(configured, monkeypatch, change):
    from contextlib import contextmanager
    path, _ = configured
    original = runner.Budget.slot

    @contextmanager
    def admit(self, kind, *args, **kwargs):
        with original(self, kind, *args, **kwargs) as waited:
            if kind == "expensive":
                if change == "disable":
                    private_json(path, {"schema_version": 1, "enabled": False})
                else:
                    monkeypatch.setattr(runner, "cycle_open", lambda _, binding=None: False)
            yield waited

    monkeypatch.setattr(runner.Budget, "slot", admit)
    result = runner.run_request(request(path, "commit"))
    assert [(obs["status"], obs["executed"]) for obs in result["observations"]] == [
        ("passed", True), ("interrupted", False)]
    assert runner.read_private(runner.budget_root() / "index.json")["entries"] == []


def test_commit_snapshot_watcher_binding_stays_internal(configured):
    path, value = configured
    candidate = runner.observe_commit(runner.load_enrollment(path))
    payload = {**request(path, "commit"), "request_id": "unrelated"}
    with pytest.raises(runner.ValidationError, match="invalid_commit_candidate"):
        runner.run_request(payload, observed_commit=candidate)
    with pytest.raises(runner.ValidationError):
        runner.run_request({**payload, "observed_commit": list(candidate)})
    private_json(path, {**value, "adapter_config": {"delay": 0.01}})
    with pytest.raises(runner.Interrupted, match="superseded"):
        runner.run_request({**payload, "request_id": candidate.watcher_id(value)}, observed_commit=candidate)
    assert not Path(value["state_dir"]).exists()


@pytest.mark.parametrize("change", ["excluded", "unsupported", "missing_template"])
def test_commit_snapshot_preserves_source_policy(configured, change):
    path, value = configured
    root = Path(value["worktree"])
    if change == "missing_template":
        adapter = root / value["adapter"]
        adapter.write_text(ADAPTER.replace("['**']", "['**','.env.template']"))
        private_json(path, {**value, "adapter_digest": hashlib.sha256(adapter.read_bytes()).hexdigest()})
        git(root, "commit", "-am", "declare template")
        (root / ".env.template").write_text("FIXTURE=\n")
        git(root, "add", ".env.template")
    else:
        if change == "excluded":
            (root / ".env").write_text("FIXTURE=\n")
            git(root, "add", "-f", ".env")
        else:
            (root / "link").symlink_to("source.py")
            git(root, "add", "link")
        git(root, "commit", "-m", "unsupported input")
    result = runner.run_request(request(path, "commit"))
    assert result["status"] == "unavailable"
    assert result["error_code"] == {"excluded": "excluded_changed_input", "unsupported": "source_kind_unsupported",
                                    "missing_template": "template_not_tracked"}[change]


def test_interrupted_request_id_is_not_automatically_reexecuted(configured):
    path, value = configured
    payload = {**request(path), 'request_id': 'interrupted-operation'}
    runner.private_dir(Path(value['state_dir']))
    record = Path(value['state_dir']) / 'requests/interrupted-operation.json'
    private_json(record, {'schema_version': 1, 'request_digest': runner.digest(payload),
                         'enrollment_digest': runner.digest(runner.read_private(path))})
    result = runner.run_request(payload)
    assert result['status'] == 'unavailable'
    assert result['error_code'] == 'previous_execution_interrupted'
    assert result['new_execution'] is False
    assert not (Path(value['state_dir']) / 'snapshots').exists()


def test_filtered_git_history_omits_excluded_blobs_and_is_deterministic(worktree, tmp_path):
    (worktree / '.env').write_text('PRIVATE_HISTORY_TOKEN=never-export\n')
    git(worktree, 'add', '-f', '.env')
    git(worktree, 'commit', '-m', 'historical private file')
    base = git(worktree, 'rev-parse', 'HEAD')
    first = runner.capture_snapshot(worktree, ['**'], tmp_path / 'state', base)
    second = runner.capture_snapshot(worktree, ['**'], tmp_path / 'state', base)
    assert first['commit'] == second['commit']
    def git_bytes(result):
        root = Path(result['path']) / '.git'
        return {str(item.relative_to(root)): item.read_bytes() for item in root.rglob('*') if item.is_file()}
    assert git_bytes(first) == git_bytes(second)
    snapshot = Path(first['path'])
    names = git(snapshot, 'rev-list', '--objects', '--all')
    assert '.env' not in names
    assert first['original_base'] == base
    assert git(snapshot, 'status', '--porcelain', '--untracked-files=no') == ''


def test_filtered_history_preserves_three_dot_selection_and_refuses_hidden_changes(worktree, tmp_path):
    base = git(worktree, 'rev-parse', 'HEAD')
    (worktree / 'source.py').write_text('value = 4\n')
    git(worktree, 'add', 'source.py')
    git(worktree, 'commit', '-m', 'source change')
    result = runner.capture_snapshot(worktree, ['**'], tmp_path / 'state', base)
    assert git(Path(result['path']), 'diff', '--name-only', result['base'] + '...HEAD') == 'source.py'
    (worktree / '.env').write_text('PRIVATE_HISTORY_TOKEN=hidden-change\n')
    git(worktree, 'add', '-f', '.env')
    git(worktree, 'commit', '-m', 'excluded change')
    with pytest.raises(runner.ValidationError, match='excluded_changed_input'):
        runner.capture_snapshot(worktree, ['**'], tmp_path / 'other', base)


def test_explicit_qualified_feedback_enrollment_and_closed_receipt(configured, tmp_path, capsys):
    path, value = configured
    qualification = private_json(tmp_path / 'qualification.json', {
        'schema_version': 1, 'transport': 'codex-queue', 'codex_version': '0.163.0',
        'active_delivery': True, 'idle_wake': True})
    arguments = ['enroll', '--enable-shadow', '--worktree', value['worktree'],
                 '--adapter', value['adapter'], '--session-id', value['session_id'],
                 '--cycle-id', value['cycle_id'], '--base', value['base'],
                 '--state-dir', value['state_dir'], '--enrollment', str(path)]
    assert runner.main(arguments) == 0
    assert runner.read_private(path)['feedback_enabled'] is False
    assert runner.main([*arguments, '--feedback-qualification', str(qualification)]) == 0
    enabled = runner.load_enrollment(path)
    assert enabled['feedback_enabled'] is True
    assert enabled['feedback_qualification']['qualified'] is True
    assert enabled['feedback_qualification_receipt']['assertion'] == 'operator_supplied'
    private_json(qualification, {'schema_version': 1, 'transport': 'codex-queue',
        'codex_version': '0.163.0', 'active_delivery': True, 'idle_wake': False})
    assert runner.main([*arguments, '--feedback-qualification', str(qualification)]) == 2
    assert 'invalid_feedback_receipt' in capsys.readouterr().out


def test_filtered_history_keeps_diverged_merge_base_semantics(worktree, tmp_path):
    original = git(worktree, 'rev-parse', 'HEAD')
    (worktree / 'source.py').write_text('task = True\n')
    git(worktree, 'add', 'source.py')
    git(worktree, 'commit', '-m', 'task change')
    primary = worktree.parent / 'primary'
    (primary / 'main-only.py').write_text('main = True\n')
    git(primary, 'add', 'main-only.py')
    git(primary, 'commit', '-m', 'base advanced')
    base = git(primary, 'rev-parse', 'HEAD')
    expected = git(worktree, 'diff', '--name-only', base + '...HEAD')
    result = runner.capture_snapshot(worktree, ['**'], tmp_path / 'state', base)
    assert git(Path(result['path']), 'diff', '--name-only', result['base'] + '...HEAD') == expected == 'source.py'
    assert result['original_base'] == base != original


def test_historical_blob_bytes_share_the_source_limit(worktree, tmp_path, monkeypatch):
    (worktree / 'source.py').write_text('x' * 300)
    git(worktree, 'add', 'source.py')
    git(worktree, 'commit', '-m', 'large previous source')
    base = git(worktree, 'rev-parse', 'HEAD')
    (worktree / 'source.py').write_text('x = 1\n')
    git(worktree, 'add', 'source.py')
    git(worktree, 'commit', '-m', 'small current source')
    monkeypatch.setattr(runner, 'MAX_SOURCE', 128)
    with pytest.raises(runner.ValidationError, match='source_history_limit'):
        runner.capture_snapshot(worktree, ['**'], tmp_path / 'state', base)
    assert not list((tmp_path / 'state/snapshots').iterdir())


def test_inherited_git_redirection_cannot_retarget_snapshot_mutations(worktree, tmp_path, monkeypatch):
    base = git(worktree, 'rev-parse', 'HEAD')
    monkeypatch.setenv('GIT_DIR', str(tmp_path / 'not-the-enrolled-repository'))
    monkeypatch.setenv('GIT_INDEX_FILE', str(tmp_path / 'unrelated-index'))
    result = runner.capture_snapshot(worktree, ['**'], tmp_path / 'state', base)
    assert Path(result['path'], 'source.py').read_text() == 'value = 1\n'
    assert not (tmp_path / 'unrelated-index').exists()


def test_adapter_stderr_is_bounded_before_it_reaches_disk(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, 'MAX_LOG', 1024)
    log = tmp_path / 'logs/stderr.log'
    # Keep the producer alive so the log-bound check owns its termination.
    with pytest.raises(runner.Interrupted, match='log_limit'):
        runner.process([sys.executable, '-c',
                        "import signal,sys;sys.stderr.write('x'*10000);"
                        "sys.stderr.flush();print('{}',flush=True);signal.pause()"],
                       {}, tmp_path, log, 3)
    assert log.stat().st_size <= 1024


def test_enroll_preserves_venv_python_and_its_prepared_dependencies(configured, tmp_path):
    import venv
    path, value = configured
    environment = tmp_path / 'prepared-runtime'
    venv.EnvBuilder(with_pip=False, symlinks=True).create(environment)
    executable = environment / 'bin/python'
    assert executable.is_symlink()
    purelib = Path(subprocess.run([str(executable), '-c',
        "import sysconfig;print(sysconfig.get_path('purelib'))"], check=True,
        capture_output=True, text=True).stdout.strip())
    (purelib / 'prepared_dependency.py').write_text('VALUE = "present-only-in-venv"\n')
    adapter = Path(value['worktree']) / value['adapter']
    adapter.write_text(ADAPTER.replace('request=json.load(sys.stdin)',
        'import prepared_dependency\nrequest=json.load(sys.stdin)').replace(
        "'runtime':{'python':platform.python_version()}",
        "'runtime':{'python':platform.python_version(),'prefix':sys.prefix,'dependency':prepared_dependency.VALUE}"))
    assert runner.main(['enroll', '--enable-shadow', '--worktree', value['worktree'],
        '--adapter', value['adapter'], '--python', str(executable),
        '--session-id', value['session_id'], '--cycle-id', value['cycle_id'],
        '--base', value['base'], '--state-dir', value['state_dir'],
        '--enrollment', str(path)]) == 0
    assert runner.read_private(path)['adapter_python'] == str(executable)
    result = runner.run_request(request(path, 'checkpoint'))
    assert result['status'] == 'passed'
    assert all(item['runtime']['prefix'] == str(environment) for item in result['observations'])
    assert all(item['runtime']['dependency'] == 'present-only-in-venv' for item in result['observations'])


@pytest.mark.parametrize('mutate_source', [False, True])
def test_declared_build_metadata_is_ignored_but_captured_source_remains_immutable(configured, mutate_source):
    path, value = configured
    adapter = Path(value['worktree']) / value['adapter']
    source = ADAPTER.replace("'input_patterns':['**']", "'input_patterns':['**','!build/fixture.egg-info/**']")
    source = source.replace("    time.sleep(config.get('delay',0))", """    metadata=Path(request['snapshot'])/'build/fixture.egg-info/PKG-INFO'
    metadata.parent.mkdir(parents=True,exist_ok=True)
    metadata.write_text('generated packaging metadata\\n')
    if config.get('mutate_source'):
        captured=Path(request['snapshot'])/'source.py'
        captured.chmod(0o644)
        captured.write_text('changed = True\\n')
    time.sleep(config.get('delay',0))""")
    adapter.write_text(source)
    private_json(path, {**value, 'adapter_digest': hashlib.sha256(source.encode()).hexdigest(),
                        'adapter_config': {'mutate_source': mutate_source}})
    result = runner.run_request(request(path, 'checkpoint'))
    if mutate_source:
        assert result['status'] == 'unavailable'
        assert all('snapshot_modified_by_check' in item['diagnostic_codes'] for item in result['observations'])
    else:
        assert result['status'] == 'passed'
        assert all(item['status'] == 'passed' for item in result['observations'])
    assert (Path(value['worktree']) / 'source.py').read_text() == 'value = 1\n'


def test_declared_excluded_history_never_travels_and_tracked_changes_refuse(worktree, tmp_path):
    metadata = worktree / 'build/fixture.egg-info/PKG-INFO'
    metadata.parent.mkdir(parents=True)
    metadata.write_text('PRIVATE_BUILD_METADATA=do-not-export\n')
    git(worktree, 'add', 'build')
    git(worktree, 'commit', '-m', 'existing generated metadata')
    base = git(worktree, 'rev-parse', 'HEAD')
    patterns = ['**', '!build/fixture.egg-info/**']
    result = runner.capture_snapshot(worktree, patterns, tmp_path / 'state', base)
    snapshot = Path(result['path'])
    assert not (snapshot / 'build/fixture.egg-info/PKG-INFO').exists()
    assert 'PKG-INFO' not in git(snapshot, 'rev-list', '--objects', '--all')
    before = runner.inventory(worktree, patterns, content=False)
    metadata.write_text('changed excluded tracked metadata\n')
    assert runner.inventory(worktree, patterns, content=False) == before
    with pytest.raises(runner.ValidationError, match='excluded_changed_input'):
        runner.capture_snapshot(worktree, patterns, tmp_path / 'dirty', base)
    git(worktree, 'add', 'build')
    git(worktree, 'commit', '-m', 'excluded metadata changed')
    with pytest.raises(runner.ValidationError, match='excluded_changed_input'):
        runner.capture_snapshot(worktree, patterns, tmp_path / 'committed', base)


@pytest.mark.parametrize('patterns', [['**', '!'], ['**', '!../escape'], ['**', '!/absolute'], ['!build/**']])
def test_input_exclusions_require_positive_and_safe_nonempty_relative_globs(worktree, tmp_path, patterns):
    with pytest.raises(runner.ValidationError):
        runner.capture_snapshot(worktree, patterns, tmp_path / 'state', git(worktree, 'rev-parse', 'HEAD'))


def test_abrupt_controller_exit_does_not_reclaim_recorded_running_lease(tmp_path):
    shared = tmp_path / 'budget'
    script = """import os,sys
sys.path.insert(0,sys.argv[1])
from continuous_validation import runner
with runner.Budget(sys.argv[2],1,1).slot('cheap',timeout=3):
    os._exit(23)
"""
    exited = subprocess.run([sys.executable, '-c', script,
        str(ROOT / 'private_dot_config/dotfiles-ai'), str(shared)], timeout=5)
    assert exited.returncode == 23
    assert runner.read_private(shared / 'index.json')['entries'][0]['state'] == 'running'
    with pytest.raises(runner.ValidationError, match='admission_completion_unknown'):
        with runner.Budget(shared, 1, 1).slot('cheap', timeout=1):
            raise AssertionError('unconfirmed execution must keep its slot charged')
    assert runner.read_private(shared / 'index.json')['entries'][0]['state'] == 'running'


def test_abrupt_queued_exit_can_be_reclaimed_without_running_work(tmp_path):
    import time
    shared = tmp_path / 'budget'
    budget = runner.Budget(shared, 1, 1)
    script = """import sys
sys.path.insert(0,sys.argv[1])
from continuous_validation import runner
with runner.Budget(sys.argv[2],1,1).slot('cheap',timeout=10):
    raise AssertionError('parent still owns only slot')
"""
    with budget.slot('cheap', timeout=2):
        queued = subprocess.Popen([sys.executable, '-c', script,
            str(ROOT / 'private_dot_config/dotfiles-ai'), str(shared)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                if any(item['state'] == 'queued' for item in runner.read_private(shared / 'index.json')['entries']):
                    break
                time.sleep(0.02)
            else:
                raise AssertionError('fixture did not queue')
            queued.kill()
            queued.wait(timeout=2)
        finally:
            if queued.poll() is None:
                queued.kill()
            queued.communicate(timeout=2)
    with budget.slot('cheap', timeout=1):
        assert len(runner.read_private(shared / 'index.json')['entries']) == 1
    assert runner.read_private(shared / 'index.json')['entries'] == []


@pytest.mark.parametrize('same_observation', [False, True])
def test_compare_never_counts_one_request_as_two_samples(tmp_path, same_observation):
    common = comparison_observation(tmp_path)
    right = {**common, 'id': common['id'] if same_observation else 'observation-two'}
    result = compare_pair(tmp_path, common, right, distinct_samples=False)
    assert result['matched'] is False
    assert result['status'] == 'unqualified'
    assert all('duplicate_sample' in reasons for reasons in result['qualification_reasons'])


def test_declared_tracked_template_is_captured_and_others_stay_excluded(worktree, tmp_path):
    (worktree / '.env.template').write_text('PLACEHOLDER_NAME=\n')
    git(worktree, 'add', '-f', '.env.template')
    git(worktree, 'commit', '-m', 'template')
    base = git(worktree, 'rev-parse', 'HEAD')
    (worktree / '.env.template').write_text('PLACEHOLDER_NAME=\nSECOND_NAME=\n')  # unstaged edit is captured
    (worktree / '.env').write_text('PRIVATE_FIXTURE=do-not-copy\n')
    (worktree / '.env.local').write_text('PRIVATE_LOCAL=do-not-copy\n')
    result = runner.capture_snapshot(worktree, ['**', '.env.template'], tmp_path / 'state', base)
    snapshot = Path(result['path'])
    assert (snapshot / '.env.template').read_text() == 'PLACEHOLDER_NAME=\nSECOND_NAME=\n'
    assert not (snapshot / '.env').exists() and not (snapshot / '.env.local').exists()
    assert '.env.template' in git(snapshot, 'ls-tree', '-r', '--name-only', result['base'])


def test_undeclared_or_glob_declared_template_is_excluded(worktree, tmp_path):
    (worktree / '.env.template').write_text('PLACEHOLDER_NAME=\n')
    git(worktree, 'add', '-f', '.env.template')
    git(worktree, 'commit', '-m', 'template')
    base = git(worktree, 'rev-parse', 'HEAD')
    for patterns in (['**'], ['**', '.env.*'], ['**', '**/.env.template'], ['**', '.env.template', '!.env.template']):
        result = runner.capture_snapshot(worktree, patterns, tmp_path / ('state-' + str(len(patterns)) + patterns[-1][:1]), base)
        assert not (Path(result['path']) / '.env.template').exists(), patterns


@pytest.mark.parametrize('staged', [False, True])
def test_declared_template_must_be_tracked(worktree, tmp_path, staged):
    base = git(worktree, 'rev-parse', 'HEAD')
    (worktree / '.env.template').write_text('PLACEHOLDER_NAME=\n')
    if staged:
        git(worktree, 'add', '-f', '.env.template')
        result = runner.capture_snapshot(worktree, ['**', '.env.template'], tmp_path / 'state', base)
        assert (Path(result['path']) / '.env.template').exists()
    else:
        with pytest.raises(runner.ValidationError, match='template_not_tracked'):
            runner.capture_snapshot(worktree, ['**', '.env.template'], tmp_path / 'state', base)


def test_declared_template_that_does_not_exist_is_refused(worktree, tmp_path):
    base = git(worktree, 'rev-parse', 'HEAD')
    with pytest.raises(runner.ValidationError, match='template_not_tracked'):
        runner.capture_snapshot(worktree, ['**', 'configs/.env.template'], tmp_path / 'state', base)


def test_plain_env_is_never_selected_even_when_named_exactly():
    assert not runner.selected_name('.env', ['**', '.env'])
    assert not runner.selected_name('sub/.env', ['**', 'sub/.env'])
    assert runner.selected_name('sub/.env.example', ['**', 'sub/.env.example'])
    assert not runner.selected_name('sub/.env.example', ['**', '.env.example'])


def test_private_dir_accepts_overflow_uid_ancestors_only_in_unprivileged_userns(tmp_path, monkeypatch):
    import stat as stat_mod
    from types import SimpleNamespace
    uid_map = tmp_path / 'uid_map'
    overflow = tmp_path / 'overflowuid'
    overflow.write_text('65534\n')
    sticky_tmp = SimpleNamespace(st_mode=stat_mod.S_IFDIR | stat_mod.S_ISVTX | 0o777, st_uid=65534)
    ro_root = SimpleNamespace(st_mode=stat_mod.S_IFDIR | 0o755, st_uid=65534)
    foreign = SimpleNamespace(st_mode=stat_mod.S_IFDIR | stat_mod.S_ISVTX | 0o777, st_uid=1002)

    uid_map.write_text('0 0 4294967295\n')
    assert not runner.trusted_parent(Path('/tmp'), sticky_tmp, uid=1000, uid_map=uid_map, overflow_path=overflow)

    uid_map.write_text('1000 1000 1\n')
    assert runner.trusted_parent(Path('/tmp'), sticky_tmp, uid=1000, uid_map=uid_map, overflow_path=overflow)
    monkeypatch.setattr(runner.os, 'access', lambda p, mode: False)
    assert runner.trusted_parent(Path('/'), ro_root, uid=1000, uid_map=uid_map, overflow_path=overflow)
    monkeypatch.setattr(runner.os, 'access', lambda p, mode: True)
    assert not runner.trusted_parent(Path('/writable'), ro_root, uid=1000, uid_map=uid_map, overflow_path=overflow)
    assert not runner.trusted_parent(Path('/tmp'), foreign, uid=1000, uid_map=uid_map, overflow_path=overflow)
