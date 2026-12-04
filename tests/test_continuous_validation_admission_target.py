"""Target-scoped admission: unknown completion blocks only its own target but stays charged."""
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))
from continuous_validation import runner
from test_continuous_validation import configured, private_json, request, worktree  # noqa: F401

# Shape of a schema-1 entry left by an earlier uncertain remote workload.
LEGACY = {"class": "cheap", "created": 129056.4679285, "state": "unknown",
          "token": "legacy-4a3da5af3a024b87a7588c5b1ee53dc9-v4"}
LIMITS = {"max_expensive": 1, "max_running": 2}


def seed(root, entries, schema=1, limits=LIMITS):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    runner.write_private(root / "index.json", {"schema_version": schema, "entries": entries, "limits": limits})
    return root / "index.json"


def entries(root):
    return runner.read_private(root / "index.json")["entries"]


def raw_sha(root):
    index = root / "index.json"
    return hashlib.sha256(index.read_bytes()).hexdigest() if index.exists() else "0" * 64


def annotate(root, token, target, tmp_path, phrase=None, expected=None):
    return runner.admission_annotate(
        token, target, phrase if phrase is not None else f"ANNOTATE {token} {target}",
        expected_sha256=expected if expected is not None else raw_sha(root),
        root=root, receipt_dir=tmp_path / "annotations")


def test_legacy_unscoped_unknown_refuses_every_target(tmp_path):
    root = tmp_path / "admission"
    seed(root, [dict(LEGACY)])
    for target in ("local", "seo-remote"):
        with pytest.raises(runner.ValidationError, match="admission_completion_unknown"):
            with runner.Budget(root, 2, 1, target=target).slot("cheap", timeout=1):
                raise AssertionError("must not admit")
    assert entries(root) == [LEGACY]


def test_annotated_unknown_blocks_only_its_own_target_and_stays_charged(tmp_path):
    root = tmp_path / "admission"
    seed(root, [dict(LEGACY)])
    result = annotate(root, LEGACY["token"], "prior-engine", tmp_path)
    assert result["status"] == "annotated"
    with runner.Budget(root, 2, 1, target="seo-remote").slot("cheap", timeout=2):
        live = entries(root)
        assert {item["state"] for item in live} == {"unknown", "running"}
        kept = next(item for item in live if item["state"] == "unknown")
        assert kept == {**LEGACY, "target": "prior-engine"}
    # The unknown entry survives the writes made by a full slot cycle.
    assert entries(root) == [{**LEGACY, "target": "prior-engine"}]
    with pytest.raises(runner.ValidationError, match="admission_completion_unknown"):
        with runner.Budget(root, 2, 1, target="prior-engine").slot("cheap", timeout=1):
            raise AssertionError("same target must refuse")
    assert entries(root) == [{**LEGACY, "target": "prior-engine"}]


def test_unknown_entry_is_charged_against_running_and_expensive_limits(tmp_path):
    root = tmp_path / "admission"
    seed(root, [{**LEGACY, "target": "prior-engine"}], schema=2)
    # One running slot total: the unknown entry occupies it.
    with pytest.raises(runner.Deferred, match="admission_deferred"):
        with runner.Budget(root, 1, 1, target="other").slot("cheap", timeout=0.3):
            raise AssertionError("charged slot must defer")
    seed(root, [{**LEGACY, "target": "prior-engine", "class": "expensive"}], schema=2)
    with runner.Budget(root, 2, 1, target="other").slot("cheap", timeout=1):
        pass
    with pytest.raises(runner.Deferred, match="admission_deferred"):
        with runner.Budget(root, 2, 1, target="other").slot("expensive", timeout=0.3):
            raise AssertionError("expensive charge must defer")


def test_other_target_unknown_without_lease_is_retained_not_a_lease_error(tmp_path):
    root = tmp_path / "admission"
    seed(root, [{**LEGACY, "target": "prior-engine"}], schema=2)
    assert not list(root.glob("*.lease"))
    with runner.Budget(root, 2, 1, target="local").slot("cheap", timeout=1):
        pass
    assert entries(root) == [{**LEGACY, "target": "prior-engine"}]


def test_fresh_and_upgraded_indexes_are_schema_two_with_targets(tmp_path):
    fresh = tmp_path / "fresh"
    with runner.Budget(fresh, 2, 1, target="seo-remote").slot("cheap", timeout=1):
        item = entries(fresh)[0]
        assert item["target"] == "seo-remote"
    assert runner.read_private(fresh / "index.json")["schema_version"] == 2
    old = tmp_path / "old"
    seed(old, [], schema=1)
    with runner.Budget(old, 2, 1).slot("cheap", timeout=1):
        assert entries(old)[0]["target"] == "local"
    assert runner.read_private(old / "index.json")["schema_version"] == 2


@pytest.mark.parametrize(("mutation", "code"), [
    (lambda e: e.update(target=None), "invalid_identifier"),
    (lambda e: e.pop("created"), "admission_inventory_invalid"),
    (lambda e: e.update(extra=1), "admission_inventory_invalid"),
    (lambda e: e.update(target="Bad Target"), "invalid_identifier"),
])
def test_schema_two_is_closed_and_validated(tmp_path, mutation, code):
    root = tmp_path / "admission"
    entry = {**LEGACY, "target": "prior-engine"}
    mutation(entry)
    seed(root, [entry], schema=2)
    with pytest.raises(runner.ValidationError, match=code):
        with runner.Budget(root, 2, 1, target="local").slot("cheap", timeout=1):
            raise AssertionError("must refuse")


def test_schema_two_rejects_targetless_live_entries_and_unknown_schema(tmp_path):
    root = tmp_path / "admission"
    seed(root, [{"class": "cheap", "created": 1.0, "state": "queued", "token": "queued-a"}], schema=2)
    with pytest.raises(runner.ValidationError, match="admission_inventory_invalid"):
        with runner.Budget(root, 2, 1).slot("cheap", timeout=1):
            raise AssertionError("must refuse")
    seed(root, [], schema=3)
    with pytest.raises(runner.ValidationError, match="unsupported_schema"):
        with runner.Budget(root, 2, 1).slot("cheap", timeout=1):
            raise AssertionError("must refuse")


def test_same_target_refusal_while_waiting_does_not_strand_the_waiter(tmp_path):
    root = tmp_path / "admission"
    holder = runner.Budget(root, 1, 1, target="local")
    outcome = {}

    def waiter():
        try:
            with runner.Budget(root, 1, 1, target="seo-remote").slot("cheap", timeout=10):
                outcome["admitted"] = True
        except runner.ValidationError as error:
            outcome["error"] = str(error)

    with holder.slot("cheap", timeout=2):
        thread = threading.Thread(target=waiter)
        thread.start()
        deadline = time.monotonic() + 5
        while not any(item["state"] == "queued" for item in entries(root)):
            assert time.monotonic() < deadline
            time.sleep(0.02)
        with runner.locked(root / "index.lock"):
            value = runner.read_private(root / "index.json")
            value["entries"].append({"token": "late-unknown", "class": "cheap", "state": "unknown",
                                     "created": 2.0, "target": "seo-remote"})
            runner.write_private(root / "index.json", value)
        thread.join(timeout=5)
        assert outcome == {"error": "admission_completion_unknown"}
    remaining = entries(root)
    assert [item["token"] for item in remaining] == ["late-unknown"]
    assert sorted(path.name for path in root.glob("*.lease")) == []


def test_annotation_changes_only_the_target_and_records_a_receipt(tmp_path):
    root = tmp_path / "admission"
    index = seed(root, [dict(LEGACY)])
    before = index.read_bytes()
    result = annotate(root, LEGACY["token"], "prior-engine", tmp_path)
    after = runner.read_private(index)
    assert after == {"schema_version": 1, "entries": [{**LEGACY, "target": "prior-engine"}], "limits": LIMITS}
    receipt = runner.read_private(Path(result["receipt"]))
    assert receipt["before_sha256"] == hashlib.sha256(before).hexdigest()
    assert receipt["before"] == before.decode()
    assert receipt["after_sha256"] == hashlib.sha256(index.read_bytes()).hexdigest()
    assert receipt["token"] == LEGACY["token"] and receipt["target"] == "prior-engine"
    assert oct(Path(result["receipt"]).stat().st_mode & 0o777) == "0o600"
    again = annotate(root, LEGACY["token"], "prior-engine", tmp_path)
    assert again["status"] == "unchanged"
    assert index.read_bytes() == json.dumps(after, sort_keys=True, separators=(",", ":")).encode() + b"\n"


@pytest.mark.parametrize("case", ["wrong_token", "wrong_phrase", "retarget", "queued", "running",
                                  "bad_target", "no_index"])
def test_annotation_refusals_change_nothing(tmp_path, case):
    root = tmp_path / "admission"
    live = [{"class": "cheap", "created": 1.0, "state": case, "token": "live-a", "target": "local"}]
    if case in {"queued", "running"}:
        index = seed(root, live, schema=2)
        token, target, phrase = "live-a", "prior-engine", None
    elif case == "retarget":
        index = seed(root, [{**LEGACY, "target": "prior-engine"}], schema=2)
        token, target, phrase = LEGACY["token"], "other-engine", None
    elif case == "no_index":
        root.mkdir(mode=0o700)
        index = root / "index.json"
        token, target, phrase = "missing", "prior-engine", None
    else:
        index = seed(root, [dict(LEGACY)])
        token, target, phrase = LEGACY["token"], "prior-engine", None
        if case == "wrong_token":
            token = "not-the-token"
        if case == "wrong_phrase":
            phrase = "ANNOTATE nothing here"
        if case == "bad_target":
            target = "Bad Target"
    before = index.read_bytes() if index.exists() else None
    with pytest.raises(runner.ValidationError):
        annotate(root, token, target, tmp_path, phrase)
    assert (index.read_bytes() if index.exists() else None) == before
    assert not (tmp_path / "annotations").exists() or not list((tmp_path / "annotations").iterdir())


def test_enrollment_target_defaults_to_local_and_is_validated(tmp_path):
    assert "admission_target" in runner.ENROLLMENT_FIELDS
    assert runner.admission_target({}) == "local"
    assert runner.admission_target({"admission_target": "seo-remote"}) == "seo-remote"
    with pytest.raises(runner.ValidationError, match="invalid_identifier"):
        runner.admission_target({"admission_target": "no spaces"})


def test_cli_annotation_is_an_explicit_operator_command(tmp_path, monkeypatch, capsys):
    root = tmp_path / "state/admission"
    seed(root, [dict(LEGACY)])
    monkeypatch.setattr(runner, "budget_root", lambda: root)
    monkeypatch.setattr(runner, "default_state_root", lambda: tmp_path / "state")
    assert runner.main(["admission-annotate", "--token", LEGACY["token"], "--target", "prior-engine",
                        "--expected-index-sha256", raw_sha(root),
                        "--approval", f"ANNOTATE {LEGACY['token']} prior-engine"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "annotated"
    assert entries(root) == [{**LEGACY, "target": "prior-engine"}]
    assert os.path.isdir(tmp_path / "state/admission-annotations")


def test_enrollment_rejects_an_invalid_admission_target(configured):
    path, value = configured
    runner.validate_enrollment({**value, "admission_target": "seo-remote"})
    with pytest.raises(runner.ValidationError, match="invalid_identifier"):
        runner.validate_enrollment({**value, "admission_target": "not valid"})
    assert runner.admission_target(runner.validate_enrollment(dict(value))) == "local"


def _run_with_target(configured, target, tmp_path):
    path, value = configured
    private_json(path, {**value, "admission_target": target})
    return runner.run_request(request(path))


def test_run_request_uses_the_enrollment_target_for_unknown_completions(configured, tmp_path):
    root = tmp_path / "shared-admission"
    seed(root, [{**LEGACY, "target": "prior-engine"}], schema=2)
    # An unrelated target still runs its work while the unknown entry stays charged and untouched.
    ok = _run_with_target(configured, "seo-remote", tmp_path)
    assert ok["status"] in {"pending", "passed"} and ok["observations"]
    assert entries(root) == [{**LEGACY, "target": "prior-engine"}]
    # The same target is unavailable before any adapter work.
    blocked = _run_with_target(configured, "prior-engine", tmp_path)
    assert (blocked["status"], blocked["error_code"], blocked["observations"]) == (
        "unavailable", "admission_completion_unknown", [])
    assert entries(root) == [{**LEGACY, "target": "prior-engine"}]


def test_annotation_keeps_live_entries_valid_in_a_schema_one_index(tmp_path):
    root = tmp_path / "admission"
    holder = runner.Budget(root, 2, 1, target="local")
    with holder.slot("cheap", timeout=2):
        value = runner.read_private(root / "index.json")
        value["schema_version"] = 1
        value["entries"] = [{key: item for key, item in entry.items() if key != "target"}
                            for entry in value["entries"]] + [dict(LEGACY)]
        runner.write_private(root / "index.json", value)
        assert annotate(root, LEGACY["token"], "prior-engine", tmp_path)["status"] == "annotated"
        stored = entries(root)
        assert [item["state"] for item in stored] == ["running", "unknown"]
        assert "target" not in stored[0] and stored[1]["target"] == "prior-engine"
        with pytest.raises(runner.Deferred):
            with runner.Budget(root, 2, 1, target="local").slot("cheap", timeout=0.3):
                pytest.fail("two running slots are charged: the unknown entry and the holder")


def test_annotation_refuses_an_index_the_reader_would_refuse(tmp_path):
    root = tmp_path / "admission"
    index = seed(root, [dict(LEGACY), {"class": "cheap", "created": 1.0, "state": "queued", "token": "x", "extra": 1}])
    before = index.read_bytes()
    with pytest.raises(runner.ValidationError, match="admission_inventory_invalid"):
        annotate(root, LEGACY["token"], "prior-engine", tmp_path)
    assert index.read_bytes() == before


def test_cleanup_never_refuses_on_another_entrys_lease_anomaly(tmp_path):
    root = tmp_path / "admission"
    budget = runner.Budget(root, 3, 1, target="local")
    with budget.slot("cheap", timeout=2):
        with runner.locked(root / "index.lock"):
            value = runner.read_private(root / "index.json")
            value["entries"].append({"token": "ghost", "class": "cheap", "state": "running",
                                     "created": 1.0, "target": "other"})
            runner.write_private(root / "index.json", value)  # no lease file for the ghost
    assert [item["token"] for item in entries(root)] == ["ghost"]
    assert not list(root.glob("*.lease"))


def receipts(tmp_path):
    folder = tmp_path / "annotations"
    return sorted(path.name for path in folder.iterdir()) if folder.exists() else []


@pytest.mark.parametrize("expected", ["0" * 64, "f" * 64, "not-a-hash", "A" * 64, ""])
def test_stale_or_malformed_preimage_changes_nothing(tmp_path, expected):
    root = tmp_path / "admission"
    index = seed(root, [dict(LEGACY)])
    before = index.read_bytes()
    with pytest.raises(runner.ValidationError, match="annotation_preimage"):
        annotate(root, LEGACY["token"], "prior-engine", tmp_path, expected=expected)
    assert index.read_bytes() == before and receipts(tmp_path) == []


def test_preimage_guard_precedes_the_unchanged_shortcut(tmp_path):
    root = tmp_path / "admission"
    seed(root, [{**LEGACY, "target": "prior-engine"}], schema=1)
    with pytest.raises(runner.ValidationError, match="annotation_preimage_changed"):
        annotate(root, LEGACY["token"], "prior-engine", tmp_path, expected="0" * 64)
    assert annotate(root, LEGACY["token"], "prior-engine", tmp_path)["status"] == "unchanged"


def test_a_concurrent_update_inside_the_lock_invalidates_the_reviewed_preimage(tmp_path):
    root = tmp_path / "admission"
    index = seed(root, [dict(LEGACY)])
    reviewed = raw_sha(root)
    outcome = {}

    def annotator():
        try:
            outcome["result"] = annotate(root, LEGACY["token"], "prior-engine", tmp_path, expected=reviewed)
        except runner.ValidationError as error:
            outcome["error"] = str(error)

    with runner.locked(root / "index.lock"):
        thread = threading.Thread(target=annotator)
        thread.start()
        time.sleep(0.3)  # the annotator is waiting on the same lock with the old preimage in hand
        value = runner.read_private(index)
        value["entries"].append({"token": "newer-claim", "class": "cheap", "state": "unknown",
                                 "created": 3.0, "target": "other"})
        runner.write_private(index, value)
        changed = index.read_bytes()
    thread.join(timeout=10)
    assert outcome == {"error": "annotation_preimage_changed"}
    assert index.read_bytes() == changed and receipts(tmp_path) == []


def restore(root, receipt, tmp_path, *, phrase=None, expected=None):
    data = runner.read_private(Path(receipt))
    return runner.admission_restore(
        receipt, phrase if phrase is not None else f"RESTORE {data['token']} {data['target']}",
        expected_sha256=expected if expected is not None else raw_sha(root), root=root,
        receipt_dir=tmp_path / "annotations")


def test_restore_returns_exact_prior_bytes_and_keeps_every_receipt(tmp_path):
    root = tmp_path / "admission"
    index = seed(root, [dict(LEGACY)])
    before = index.read_bytes()
    receipt = annotate(root, LEGACY["token"], "prior-engine", tmp_path)["receipt"]
    annotated = index.read_bytes()
    result = restore(root, receipt, tmp_path)
    assert result["status"] == "restored" and index.read_bytes() == before
    names = receipts(tmp_path)
    assert len(names) == 2 and Path(receipt).name in names
    record = runner.read_private(Path(result["receipt"]))
    assert record["kind"] == "cv-admission-restore-v1"
    assert record["from_sha256"] == hashlib.sha256(annotated).hexdigest()
    assert record["to_sha256"] == hashlib.sha256(before).hexdigest()
    assert runner.read_private(Path(receipt))["before"].encode() == before


@pytest.mark.parametrize("case", ["drifted", "wrong_expected", "wrong_phrase", "no_receipt", "tampered_receipt"])
def test_restore_refusals_change_nothing(tmp_path, case):
    root = tmp_path / "admission"
    index = seed(root, [dict(LEGACY)])
    receipt = annotate(root, LEGACY["token"], "prior-engine", tmp_path)["receipt"]
    kwargs = {}
    if case == "drifted":
        with runner.locked(root / "index.lock"):
            value = runner.read_private(index)
            value["entries"].append({"token": "newer-claim", "class": "cheap", "state": "unknown",
                                     "created": 3.0, "target": "other"})
            runner.write_private(index, value)
    elif case == "wrong_expected":
        kwargs["expected"] = "0" * 64
    elif case == "wrong_phrase":
        kwargs["phrase"] = "RESTORE nothing"
    elif case == "no_receipt":
        receipt = str(tmp_path / "annotations/missing.json")
    elif case == "tampered_receipt":
        data = runner.read_private(Path(receipt))
        data["before"] = data["before"].replace("cheap", "expensive")
        runner.write_private(Path(receipt), data)
    current, listing = index.read_bytes(), receipts(tmp_path)
    data = runner.read_private(Path(receipt)) if Path(receipt).exists() else {"token": "x", "target": "y"}
    with pytest.raises(runner.ValidationError):
        runner.admission_restore(receipt, kwargs.get("phrase", f"RESTORE {data['token']} {data['target']}"),
                                 expected_sha256=kwargs.get("expected", raw_sha(root)), root=root,
                                 receipt_dir=tmp_path / "annotations")
    assert index.read_bytes() == current and receipts(tmp_path) == listing


def test_restore_checks_its_preimage_inside_the_lock(tmp_path):
    root = tmp_path / "admission"
    index = seed(root, [dict(LEGACY)])
    receipt = annotate(root, LEGACY["token"], "prior-engine", tmp_path)["receipt"]
    reviewed, outcome = raw_sha(root), {}

    def restorer():
        try:
            outcome["result"] = restore(root, receipt, tmp_path, expected=reviewed)
        except runner.ValidationError as error:
            outcome["error"] = str(error)

    with runner.locked(root / "index.lock"):
        thread = threading.Thread(target=restorer)
        thread.start()
        time.sleep(0.3)
        value = runner.read_private(index)
        value["entries"].append({"token": "newer-claim", "class": "cheap", "state": "unknown",
                                 "created": 3.0, "target": "other"})
        runner.write_private(index, value)
        changed = index.read_bytes()
    thread.join(timeout=10)
    assert outcome == {"error": "restore_state_changed"}
    assert index.read_bytes() == changed and len(receipts(tmp_path)) == 1


def test_cli_requires_the_expected_preimage_and_exposes_restore(tmp_path, monkeypatch, capsys):
    root = tmp_path / "state/admission"
    seed(root, [dict(LEGACY)])
    monkeypatch.setattr(runner, "budget_root", lambda: root)
    monkeypatch.setattr(runner, "default_state_root", lambda: tmp_path / "state")
    phrase = f"ANNOTATE {LEGACY['token']} prior-engine"
    with pytest.raises(SystemExit):  # argparse: the preimage is mandatory
        runner.main(["admission-annotate", "--token", LEGACY["token"], "--target", "prior-engine", "--approval", phrase])
    capsys.readouterr()
    assert runner.main(["admission-annotate", "--token", LEGACY["token"], "--target", "prior-engine",
                        "--expected-index-sha256", "0" * 64, "--approval", phrase]) == 2
    assert not (tmp_path / "state/admission-annotations").exists()
    capsys.readouterr()
    assert runner.main(["admission-annotate", "--token", LEGACY["token"], "--target", "prior-engine",
                        "--expected-index-sha256", raw_sha(root), "--approval", phrase]) == 0
    receipt = json.loads(capsys.readouterr().out)["receipt"]
    assert runner.main(["admission-restore", "--receipt", receipt, "--expected-index-sha256", raw_sha(root),
                        "--approval", f"RESTORE {LEGACY['token']} prior-engine"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "restored"
    assert entries(root) == [LEGACY]


def test_restore_only_reads_retained_receipts_of_this_state_root(tmp_path):
    root = tmp_path / "admission"
    index = seed(root, [dict(LEGACY)])
    receipt = annotate(root, LEGACY["token"], "prior-engine", tmp_path)["receipt"]
    outside = tmp_path / "elsewhere" / Path(receipt).name
    outside.parent.mkdir(mode=0o700)
    outside.write_bytes(Path(receipt).read_bytes())
    outside.chmod(0o600)
    link = Path(receipt).with_name("linked.json")
    link.symlink_to(receipt)
    current = index.read_bytes()
    for candidate in (outside, link):
        with pytest.raises(runner.ValidationError, match="restore_receipt_invalid"):
            runner.admission_restore(str(candidate), f"RESTORE {LEGACY['token']} prior-engine",
                                     expected_sha256=raw_sha(root), root=root, receipt_dir=tmp_path / "annotations")
    assert index.read_bytes() == current


@pytest.mark.parametrize("forged_index", [
    {"schema_version": 1, "limits": LIMITS, "entries": []},
    {"schema_version": 1, "limits": LIMITS, "entries": [{**LEGACY, "extra": 1}]},
    {"schema_version": 1, "limits": {"max_running": 0, "max_expensive": 0}, "entries": [dict(LEGACY)]},
])
def test_restore_refuses_a_forged_receipt_that_matches_only_the_digest(tmp_path, forged_index):
    root = tmp_path / "admission"
    index = seed(root, [dict(LEGACY)])
    annotate(root, LEGACY["token"], "prior-engine", tmp_path)
    forged_before = runner.private_record_bytes(forged_index)
    forged = {"schema_version": 1, "kind": "cv-admission-annotation-v1", "token": LEGACY["token"],
              "target": "prior-engine", "before_sha256": hashlib.sha256(forged_before).hexdigest(),
              "before": forged_before.decode(), "after_sha256": raw_sha(root)}
    path = tmp_path / "annotations/forged.json"
    runner.write_private(path, forged)
    current, listing = index.read_bytes(), receipts(tmp_path)
    with pytest.raises(runner.ValidationError, match="restore_receipt_invalid|admission_(inventory|limits)_invalid"):
        runner.admission_restore(str(path), f"RESTORE {LEGACY['token']} prior-engine", expected_sha256=raw_sha(root),
                                 root=root, receipt_dir=tmp_path / "annotations")
    assert index.read_bytes() == current and receipts(tmp_path) == listing


def test_restore_requires_the_live_entry_to_still_carry_the_receipts_target(tmp_path):
    root = tmp_path / "admission"
    index = seed(root, [dict(LEGACY)])
    receipt = annotate(root, LEGACY["token"], "prior-engine", tmp_path)["receipt"]
    data = runner.read_private(Path(receipt))
    value = runner.read_private(index)
    value["entries"][0]["state"] = "queued"  # same digest cannot be forged, so craft a matching receipt
    runner.write_private(index, value)
    data["after_sha256"] = raw_sha(root)
    runner.write_private(Path(receipt), data)
    with pytest.raises(runner.ValidationError, match="restore_state_changed"):
        restore(root, receipt, tmp_path)


def test_receipts_are_never_silently_replaced(tmp_path):
    root = tmp_path / "admission"
    seed(root, [dict(LEGACY)])
    first = annotate(root, LEGACY["token"], "prior-engine", tmp_path)["receipt"]
    restore(root, first, tmp_path)
    again = annotate(root, LEGACY["token"], "prior-engine", tmp_path)["receipt"]
    assert again == first and runner.read_private(Path(first))["target"] == "prior-engine"  # identical content
    restore(root, again, tmp_path)
    Path(first).write_bytes(Path(first).read_bytes().replace(b"prior-engine", b"someone-else"))
    with pytest.raises(runner.ValidationError, match="receipt_collision"):
        annotate(root, LEGACY["token"], "prior-engine", tmp_path)
