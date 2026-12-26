"""Bounded CI accepts only complete, matching, genuinely attempted partitions.

Synthetic receipts exercise reconciliation, not native execution qualification.
The hosted run remains the authority for actual test execution and timing.
"""

import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest
from hypothesis import given, strategies as st


ROOT = Path(__file__).parents[1]


@pytest.fixture(scope="module")
def core():
    spec = importlib.util.spec_from_file_location("ci_shard_under_test", ROOT / "tests/ci_shard.py")
    assert spec is not None and spec.loader is not None, "CI helper must have an executable module spec"
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def artifact(root, identity, shard):
    return root / f"pytest-{identity['python_version']}-{identity['worktrunk_version']}-{shard}"


def write_manifest(root, identity, manifest):
    target = artifact(root, identity, manifest["shard"]) / "manifest.json"
    target.write_text(json.dumps(manifest), encoding="utf-8")


def write_junit(root, identity, manifest):
    skip_counts = {node: 0 for node in manifest["selected"]}
    for report in [*manifest["reports"], *manifest["subtests"]]:
        if report["outcome"] == "skipped":
            skip_counts[report["nodeid"]] += 1
    suites = ET.Element("testsuites")
    suite = ET.SubElement(
        suites, "testsuite", name="pytest",
        tests=str(len(manifest["selected"]) + len(manifest["subtests"])),
        errors="0", failures="0", skipped=str(sum(skip_counts.values())),
    )
    for nodeid in manifest["selected"]:
        case = ET.SubElement(suite, "testcase", classname="synthetic", name=nodeid)
        properties = ET.SubElement(case, "properties")
        ET.SubElement(properties, "property", name="ci_nodeid", value=nodeid)
        for _ in range(skip_counts[nodeid]):
            ET.SubElement(case, "skipped", message="Existing synthetic skip")
    ET.ElementTree(suites).write(artifact(root, identity, manifest["shard"]) / "junit.xml",
                                encoding="utf-8", xml_declaration=True)


@pytest.fixture
def receipts(tmp_path, core):
    identity = {
        "repository": "example/project", "commit": "a" * 40, "tree": "b" * 40,
        "run_id": "123456", "attempt": "1", "python_version": "3.14",
        "worktrunk_version": "0.83.0",
        "authority": {"tests/ci_shard.py": "c" * 64, ".github/workflows/test.yml": "d" * 64,
                      "tests/ci_shard_allocation.json": "e" * 64},
    }
    nodes = [
        "tests/test_initiative_authority_amendment.py::test_existing_setup_skip",
        "tests/test_lineage_recovery.py::test_existing_call_skip",
        "tests/test_lineage_recovery.py::test_literal_parameter[<tag>::雪]",
        *[f"tests/test_sample_{index}.py::test_passes[value-{index}]" for index in range(40)],
    ]
    manifests = []
    for shard in range(core.PARTITIONS):
        selected = [node for node in nodes if core.partition(node) == shard]
        assert selected, "Synthetic collection must exercise every worker"
        reports = []
        for node in selected:
            reports.append({"nodeid": node, "when": "setup", "outcome": "skipped" if node == nodes[0] else "passed"})
            if node != nodes[0]:
                reports.append({"nodeid": node, "when": "call", "outcome": "skipped" if node == nodes[1] else "passed"})
            reports.append({"nodeid": node, "when": "teardown", "outcome": "passed"})
        manifest = {
            "schema_version": 2, "identity": copy.deepcopy(identity), "shard": shard,
            "collected": list(nodes), "selected": selected, "reports": reports, "subtests": [],
            "collection_reports": [], "collection_complete": True,
            "exit_code": 0, "python_full": "3.14.10",
        }
        artifact(tmp_path, identity, shard).mkdir()
        write_manifest(tmp_path, identity, manifest)
        write_junit(tmp_path, identity, manifest)
        manifests.append(manifest)
    return tmp_path, identity, manifests, nodes


def test_module_assignment_preserves_affinity_and_measured_allocation(core):
    assert core.PARTITIONS == 8
    assert set(core.MODULE_SHARDS.values()) == set(range(core.PARTITIONS))
    pinned_module = "tests/test_continuous_validation.py"
    expected_shard = core.MODULE_SHARDS[pinned_module]
    for suffix in ("test_one", "TestCase::test_two[one::two]", "test_unicode[雪]"):
        assert core.partition(f"{pinned_module}::{suffix}") == expected_shard
    pinned_method = next(key for key in core.MODULE_SHARDS if "::" in key)
    method_shard = core.MODULE_SHARDS[pinned_method]
    assert 0 <= method_shard < core.PARTITIONS
    assert core.partition(pinned_method) == method_shard
    assert core.partition(f"{pinned_method}[alpha]") == method_shard
    assert core.partition(f"{pinned_method}[beta::gamma]") == method_shard
    unpinned_split = "tests/test_lineage_recovery.py::test_unpinned_method"
    assert core.partition(f"{unpinned_split}[a]") == core.partition(f"{unpinned_split}[雪]")
    allocations = {
        core.partition(f"tests/test_sample_{index}.py::test_one") for index in range(60)
    }
    assert allocations == set(range(core.PARTITIONS))
    for index in range(60):
        module = f"tests/test_sample_{index}.py"
        assert core.partition(module + "::test_one") == core.partition(module + "::TestCase::test_two[雪]")


def test_hosted_selection_keeps_exact_early_order_and_disjoint_coverage(core):
    early = [
        "tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers",
        "tests/test_opencode_control_plane.py::test_instruction",
        "tests/test_dbsctr_lifecycle.py::test_lifecycle",
        "tests/test_dbsctrctl.py::DbsctrctlTest::test_evidence_descendants_cannot_write_original_paths",
        "tests/test_dbsctrctl.py::DbsctrctlTest::test_formatter_cannot_pass_by_rewriting_the_validation_candidate",
    ]
    remaining = [
        "tests/test_portable_distribution.py::test_other",
        "tests/test_dbsctrctl.py::DbsctrctlTest::test_fixture[one::two]",
        "tests/test_dbsctrctl.py::DbsctrctlTest::test_fixture[three]",
        *[f"tests/test_sample_{index}.py::test_example" for index in range(150)],
    ]
    collected = list(reversed(early + remaining))
    selections = [core.select_partition(collected, shard, hosted=True)
                  for shard in range(core.HOSTED_PARTITIONS)]
    assert selections[0] == early
    assert sorted(node for group in selections for node in group) == sorted(collected)
    assert core.partition(remaining[1], hosted=True) == core.partition(remaining[2], hosted=True)
    with pytest.raises(ValueError, match="missing early publication"):
        core.select_partition(collected[0:-1], 0, hosted=True)


def test_hosted_method_pins_keep_parameters_together_and_reject_invalid_selectors(core):
    pinned_method = next(key for key in core.HOSTED_MODULE_SHARDS if "::" in key)
    pinned_shard = core.HOSTED_MODULE_SHARDS[pinned_method]
    assert 1 <= pinned_shard < core.HOSTED_PARTITIONS
    assert core.partition(pinned_method, hosted=True) == pinned_shard
    assert core.partition(f"{pinned_method}[alpha]", hosted=True) == pinned_shard
    assert core.partition(f"{pinned_method}[beta::gamma]", hosted=True) == pinned_shard
    assert core.HOSTED_PARTITIONS == 16
    assert set(core.HOSTED_MODULE_SHARDS.values()) == set(range(1, core.HOSTED_PARTITIONS))

    base_hosted = {f"tests/test_worker_{index}.py": index for index in range(1, core.HOSTED_PARTITIONS)}
    for bad in (
        {**base_hosted, "tests/test_unsplit.py::test_method": 1},
        {**base_hosted, "tests/test_dbsctrctl.py::DbsctrctlTest::test_param[a]": 1},
        {**base_hosted, "tests/test_dbsctrctl.py::": 1},
        {**base_hosted, "tests/test_dbsctrctl.py": 1},
        {**base_hosted, "tests/test_dbsctr_lifecycle.py": 1},
        {**base_hosted, "tests/test_out_of_range.py": 0},
        {**base_hosted, "tests/test_out_of_range.py": core.HOSTED_PARTITIONS},
    ):
        with pytest.raises(ValueError):
            core.validate_allocation(bad, range(1, core.HOSTED_PARTITIONS), allow_methods=True, hosted=True)
    base_local = {f"tests/test_worker_{index}.py": index for index in range(core.PARTITIONS)}
    # Baseline shards cover the full union, so early selectors are permitted when hosted=False.
    allowed_baseline = {
        **base_local,
        "tests/test_dbsctr_lifecycle.py": 0,
        "tests/test_dbsctrctl.py::DbsctrctlTest::test_evidence_descendants_cannot_write_original_paths": 1,
    }
    assert core.validate_allocation(allowed_baseline, range(core.PARTITIONS), allow_methods=True, hosted=False) == allowed_baseline
    for bad in (
        {**base_local, "tests/test_unsplit.py::test_method": 0},
        {**base_local, "tests/test_dbsctrctl.py::DbsctrctlTest::test_param[a]": 0},
        {**base_local, "tests/test_dbsctrctl.py::": 0},
        {**base_local, "tests/test_dbsctrctl.py": 0},
        {**base_local, "tests/test_out_of_range.py": core.PARTITIONS},
    ):
        with pytest.raises(ValueError):
            core.validate_allocation(bad, range(core.PARTITIONS), allow_methods=True, hosted=False)
    with pytest.raises(ValueError):
        core.validate_allocation(
            {**base_local, "tests/test_dbsctrctl.py::test_only_hosted": 0},
            range(core.PARTITIONS),
        )


@pytest.mark.parametrize("hosted", [False, True])
def test_split_modules_reject_non_function_fixtures_in_both_lanes(core, hosted):
    plugin = core.PartitionPlugin(0, {"tests/test_dbsctrctl.py"}, hosted=hosted)
    fixturedef = SimpleNamespace(
        baseid="tests/test_dbsctrctl.py", scope="module",
        argname="shared_state", func=SimpleNamespace(__module__="tests.test_dbsctrctl"),
    )
    with pytest.raises(pytest.UsageError, match="shared fixture requires keeping the split module together"):
        plugin.pytest_fixture_setup(fixturedef, SimpleNamespace(cls=None))


def test_hosted_verifier_reconciles_early_execution_once(core, receipts):
    root, expected, manifests, nodes = receipts
    for entry in root.iterdir():
        shutil.rmtree(entry)
    nodes = [*core.EARLY_SELECTION, *nodes,
             *[f"tests/test_hosted_{index}.py::test_example" for index in range(150)]]
    nodes = [node if "::" in node else node + "::test_example" for node in nodes]
    for shard in range(core.HOSTED_PARTITIONS):
        selected = core.select_partition(nodes, shard, hosted=True)
        manifest = dict(manifests[0], shard=shard, collected=nodes, selected=selected,
                        reports=[{"nodeid": nodeid, "when": phase, "outcome": "passed"}
                                 for nodeid in selected for phase in ("setup", "call", "teardown")])
        artifact(root, expected, shard).mkdir()
        write_manifest(root, expected, manifest)
        write_junit(root, expected, manifest)
    assert core.verify(root, expected, "success", hosted=True)["selected"] == len(nodes)
    early = artifact(root, expected, 0) / "manifest.json"
    manifest = json.loads(early.read_text())
    manifest["reports"].reverse()
    write_manifest(root, expected, manifest)
    with pytest.raises(ValueError, match="early publication execution order"):
        core.verify(root, expected, "success", hosted=True)


@pytest.mark.parametrize("nodeid", ["", "/tmp/tests/test_x.py::test_x", "../tests/test_x.py::test_x", "tests/../test_x.py::test_x"])
def test_partition_refuses_unsafe_or_empty_node_ids(core, nodeid):
    with pytest.raises(ValueError):
        core.partition(nodeid)


def test_complete_union_preserves_existing_setup_and_call_skips(core, receipts):
    root, expected, _, nodes = receipts
    result = core.verify(root, expected, "success")
    assert result["selected"] == len(nodes)
    assert result["passed"] == len(nodes) - 2
    assert result["skipped"] == 2


@pytest.mark.parametrize("python_version", ["3.14"])
def test_complete_union_accepts_each_selected_python_runtime(core, receipts, python_version):
    root, expected, manifests, nodes = receipts
    expected["python_version"] = python_version
    for manifest in manifests:
        original = artifact(root, manifest["identity"], manifest["shard"])
        manifest["identity"] = copy.deepcopy(expected)
        manifest["python_full"] = python_version + ".1"
        target = artifact(root, expected, manifest["shard"])
        if original != target:
            original.rename(target)
        write_manifest(root, expected, manifest)
    result = core.verify(root, expected, "success")
    assert result["selected"] == len(nodes)
    assert result["passed"] == len(nodes) - 2
    assert result["skipped"] == 2


@pytest.mark.parametrize("python_version", ["3.11", "3.12", "3.13", "3.15", "3.16", "3.14t", "3.14.10"])
def test_complete_union_rejects_unselected_python_runtime(core, receipts, python_version):
    root, expected, _, _ = receipts
    expected["python_version"] = python_version
    with pytest.raises(ValueError, match="invalid execution identity"):
        core.verify(root, expected, "success")


@pytest.mark.parametrize("workers_result", ["failure", "cancelled", "skipped", "pending", ""])
def test_native_worker_failure_blocks_even_complete_receipts(core, receipts, workers_result):
    root, expected, _, _ = receipts
    with pytest.raises(ValueError):
        core.verify(root, expected, workers_result)


@pytest.mark.parametrize("field,value", [
    ("repository", "example/other"), ("commit", "e" * 40), ("tree", "f" * 40),
    ("run_id", "123455"), ("attempt", "2"), ("python_version", "3.13"),
    ("worktrunk_version", "0.80.0"),
    ("authority", {"tests/ci_shard.py": "0" * 64, ".github/workflows/test.yml": "d" * 64,
                      "tests/ci_shard_allocation.json": "e" * 64}),
])
def test_stale_or_wrong_lane_identity_refuses(core, receipts, field, value):
    root, expected, manifests, _ = receipts
    manifests[0]["identity"][field] = value
    write_manifest(root, expected, manifests[0])
    with pytest.raises(ValueError):
        core.verify(root, expected, "success")


@pytest.mark.parametrize("rerun", [None, 1])
def test_receipts_from_earlier_attempts_of_the_run_verify(core, receipts, rerun):
    # "Re-run failed jobs" keeps the artifacts of the jobs that did not re-run.
    root, expected, manifests, _ = receipts
    before = core.verify(root, expected, "success")
    if rerun is not None:
        manifests[rerun]["identity"]["attempt"] = "2"
        write_manifest(root, expected, manifests[rerun])
    expected["attempt"] = "2"
    assert core.verify(root, expected, "success") == before


@pytest.mark.parametrize("attempt", ["3", "0", "02", "x", "1000000"])
def test_receipt_attempt_beyond_the_verifying_attempt_refuses(core, receipts, attempt):
    root, expected, manifests, _ = receipts
    manifests[1]["identity"]["attempt"] = attempt
    write_manifest(root, expected, manifests[1])
    expected["attempt"] = "2"
    with pytest.raises(ValueError):
        core.verify(root, expected, "success")


@pytest.mark.parametrize("receipt, verifying, accepted", [("9", "10", True), ("10", "9", False)])
def test_attempts_compare_as_numbers(core, receipts, receipt, verifying, accepted):
    # "9" is below "10" as a number and above it as text.
    root, expected, manifests, _ = receipts
    manifests[1]["identity"]["attempt"] = receipt
    write_manifest(root, expected, manifests[1])
    expected["attempt"] = verifying
    if accepted:
        assert core.verify(root, expected, "success")
    else:
        with pytest.raises(ValueError):
            core.verify(root, expected, "success")


@pytest.mark.parametrize("version,accepted", [
    ("0.80.0", True), ("0.81.0", True), ("0.83.0", True),
    ("0.82.0", False), ("0.84.0", False), ("0.83", False), ("0.83.0.0", False),
])
def test_verifier_accepts_only_the_qualified_worktrunk_lane_versions(core, receipts, version, accepted):
    _, identity, _, _ = receipts
    selected = {**identity, "worktrunk_version": version}
    if accepted:
        core.check_identity(selected)
        return
    with pytest.raises(ValueError, match="invalid execution identity"):
        core.check_identity(selected)


@pytest.mark.parametrize("change", ["missing_worker", "extra_worker", "extra_file", "malformed_json", "duplicate_json_key", "manifest_link", "junit_link"])
def test_incomplete_or_unsafe_artifact_set_refuses(core, receipts, tmp_path, change):
    root, expected, _, _ = receipts
    directory = artifact(root, expected, 0)
    if change == "missing_worker":
        (directory / "manifest.json").unlink()
    elif change == "extra_worker":
        (root / f"pytest-3.14-0.83.0-{core.PARTITIONS}").mkdir()
    elif change == "extra_file":
        (directory / "unexplained.json").write_text("{}")
    elif change == "malformed_json":
        (directory / "manifest.json").write_text("{broken")
    elif change == "duplicate_json_key":
        path = directory / "manifest.json"
        path.write_text(path.read_text().replace('"schema_version": 2', '"schema_version": 0, "schema_version": 2'))
    else:
        path = directory / ("manifest.json" if change == "manifest_link" else "junit.xml")
        outside = tmp_path.parent / (tmp_path.name + "-retained-preimage")
        outside.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(outside)
    with pytest.raises(ValueError):
        core.verify(root, expected, "success")


@pytest.mark.parametrize("field,value", [
    ("schema_version", 1), ("schema_version", True), ("shard", True),
    ("collection_complete", False), ("collection_complete", 1),
    ("exit_code", 1), ("exit_code", True), ("python_full", "3.13.16"),
    ("python_full", "3.14.11"),
    ("unrecognized", "ignored fields must not qualify"),
])
def test_receipt_requires_exact_schema_and_terminal_success(core, receipts, field, value):
    root, expected, manifests, _ = receipts
    manifests[0][field] = value
    # Keep the artifact's trusted name unchanged even when its claimed shard changes.
    (artifact(root, expected, 0) / "manifest.json").write_text(json.dumps(manifests[0]))
    with pytest.raises(ValueError):
        core.verify(root, expected, "success")


@pytest.mark.parametrize("change", ["different_universe", "duplicate_collected", "duplicate_selected", "omitted_execution", "duplicate_phase", "failed_setup", "failed_teardown", "missing_teardown", "foreign_report"])
def test_population_and_observed_phase_corruption_refuses(core, receipts, change):
    root, expected, manifests, nodes = receipts
    manifest = manifests[1]
    if change == "different_universe":
        manifest["collected"] = manifest["collected"][:-1]
    elif change == "duplicate_collected":
        manifest["collected"].append(nodes[0])
    elif change == "duplicate_selected":
        manifest["selected"].append(manifest["selected"][0])
    elif change == "omitted_execution":
        omitted = manifest["selected"][0]
        manifest["reports"] = [report for report in manifest["reports"] if report["nodeid"] != omitted]
    elif change == "duplicate_phase":
        manifest["reports"].append(copy.deepcopy(manifest["reports"][0]))
    elif change in {"failed_setup", "failed_teardown"}:
        when = change.removeprefix("failed_")
        next(report for report in manifest["reports"] if report["when"] == when)["outcome"] = "failed"
    elif change == "missing_teardown":
        manifest["reports"].pop()
    else:
        manifest["reports"].append({"nodeid": nodes[0], "when": "call", "outcome": "passed"})
    write_manifest(root, expected, manifest)
    with pytest.raises(ValueError):
        core.verify(root, expected, "success")


def test_complete_union_cannot_launder_wrong_partition_assignment(core, receipts):
    root, expected, manifests, _ = receipts
    source, destination = manifests[0], manifests[1]
    moved = source["selected"].pop()
    destination["selected"].append(moved)
    moved_reports = [report for report in source["reports"] if report["nodeid"] == moved]
    source["reports"] = [report for report in source["reports"] if report["nodeid"] != moved]
    destination["reports"].extend(moved_reports)
    for manifest in (source, destination):
        write_manifest(root, expected, manifest)
        write_junit(root, expected, manifest)
    with pytest.raises(ValueError):
        core.verify(root, expected, "success")


@pytest.mark.parametrize("change", ["failure", "error", "missing_id", "duplicate_id", "wrong_id", "lost_skip", "invented_skip", "invalid_xml"])
def test_junit_must_match_exact_attempts_and_skips(core, receipts, change):
    root, expected, _, nodes = receipts
    path = artifact(root, expected, core.partition(nodes[0])) / "junit.xml"
    document = ET.parse(path)
    case = document.find(".//testcase")
    assert case is not None, "Synthetic JUnit must contain a testcase to corrupt"
    properties = case.find("properties")
    assert properties is not None, "Synthetic testcase must carry identity properties"
    prop = properties.find("property")
    assert prop is not None, "Synthetic testcase must carry its exact node ID"
    nodeid = prop.get("value")
    assert nodeid is not None, "Synthetic node ID property must have a value"
    if change in {"failure", "error"}:
        ET.SubElement(case, change, message="Real failure cannot be hidden by exit code")
    elif change == "missing_id":
        case.remove(properties)
    elif change == "duplicate_id":
        ET.SubElement(properties, "property", name="ci_nodeid", value=nodeid)
    elif change == "wrong_id":
        prop.set("value", "tests/test_foreign.py::test_unknown")
    elif change == "lost_skip":
        skipped = case.find("skipped")
        assert skipped is not None, "Synthetic skipped testcase must contain its skipped outcome"
        case.remove(skipped)
    elif change == "invented_skip":
        ET.SubElement(document.findall(".//testcase")[1], "skipped", message="Unobserved skip")
    else:
        path.write_text("<broken")
    if change != "invalid_xml":
        document.write(path, encoding="utf-8", xml_declaration=True)
    with pytest.raises(ValueError):
        core.verify(root, expected, "success")


def collection_skip_evidence(root, expected, manifests):
    """Create the same ordinary module-level skip each real worker would report."""
    nodeid = "tests/test_optional.py"
    for manifest in manifests:
        manifest["collection_reports"] = [{"nodeid": nodeid, "outcome": "skipped"}]
        write_manifest(root, expected, manifest)
        path = artifact(root, expected, manifest["shard"]) / "junit.xml"
        document = ET.parse(path)
        suite = document.find("testsuite")
        assert suite is not None, "Synthetic JUnit must contain its testsuite"
        tests = suite.get("tests")
        skipped = suite.get("skipped")
        assert tests is not None and tests.isdecimal(), "Synthetic suite must contain a numeric test count"
        assert skipped is not None and skipped.isdecimal(), "Synthetic suite must contain a numeric skip count"
        suite.set("tests", str(int(tests) + 1))
        suite.set("skipped", str(int(skipped) + 1))
        case = ET.SubElement(suite, "testcase", classname="", name="tests.test_optional")
        ET.SubElement(case, "skipped", message="collection skipped")
        document.write(path, encoding="utf-8", xml_declaration=True)


def test_collection_skip_is_preserved_separately_from_executed_items(core, receipts):
    root, expected, manifests, nodes = receipts
    collection_skip_evidence(root, expected, manifests)
    assert core.verify(root, expected, "success") == {
        "selected": len(nodes), "passed": len(nodes) - 2, "skipped": 2, "collection_skipped": 1, "subtests_passed": 0, "subtests_skipped": 0,
    }


@pytest.mark.parametrize("change", ["collector_mismatch", "missing_junit", "duplicate_junit", "wrong_message", "wrong_module", "collector_failure"])
def test_collection_skip_requires_matching_collector_and_junit_evidence(core, receipts, change):
    root, expected, manifests, _ = receipts
    collection_skip_evidence(root, expected, manifests)
    manifest = manifests[0]
    path = artifact(root, expected, 0) / "junit.xml"
    document = ET.parse(path)
    suite = document.find("testsuite")
    assert suite is not None, "Synthetic JUnit must contain its testsuite"
    case = suite.findall("testcase")[-1]
    if change == "collector_mismatch":
        manifest["collection_reports"] = []
    elif change == "missing_junit":
        suite.remove(case)
    elif change == "duplicate_junit":
        suite.append(copy.deepcopy(case))
    elif change == "wrong_message":
        skipped = case.find("skipped")
        assert skipped is not None, "Synthetic collection skip must contain its skipped outcome"
        skipped.set("message", "This is not a collection skip")
    elif change == "wrong_module":
        case.set("name", "tests.test_unobserved")
    else:
        manifest["collection_reports"][0]["outcome"] = "failed"
    write_manifest(root, expected, manifest)
    document.write(path, encoding="utf-8", xml_declaration=True)
    with pytest.raises(ValueError):
        core.verify(root, expected, "success")


@pytest.fixture
def native_checkout(tmp_path):
    """Real pytest, Git and installed Worktrunk; only the test population is synthetic."""
    binary = shutil.which("wt")
    if binary is None:
        pytest.skip("Native Worktrunk is unavailable")
    environment = {
        key: value for key, value in os.environ.items()
        if not key.startswith("GIT_") and key not in {"PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONPATH"}
    }
    environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    version = subprocess.run([binary, "--version"], env=environment, capture_output=True,
                             text=True, check=True, timeout=30).stdout.strip()
    assert version in {"wt v0.80.0", "wt v0.81.0", "wt v0.83.0"}, "Installed Worktrunk must match a lane the verifier accepts"
    repository = tmp_path / "source"
    (repository / "tests").mkdir(parents=True)
    (repository / ".github/workflows").mkdir(parents=True)
    shutil.copyfile(ROOT / "tests/ci_shard.py", repository / "tests/ci_shard.py")
    shutil.copyfile(ROOT / "tests/ci_shard_allocation.json", repository / "tests/ci_shard_allocation.json")
    shutil.copyfile(ROOT / ".github/workflows/test.yml", repository / ".github/workflows/test.yml")
    (repository / "pyproject.toml").write_text('[tool.pytest.ini_options]\ntestpaths = ["tests"]\n')
    (repository / "tests/test_initiative_authority_amendment.py").write_text(
        'import pytest\n\n'
        'def test_pass():\n    assert 2 + 2 == 4\n\n'
        '@pytest.mark.skip(reason="Existing setup skip")\n'
        'def test_setup_skip():\n    raise AssertionError("must remain skipped")\n'
    )
    (repository / "tests/test_lineage_recovery.py").write_text(
        'import pytest\n\n'
        'def test_pass():\n    assert "native".upper() == "NATIVE"\n\n'
        'def test_call_skip():\n    pytest.skip("Existing call skip")\n\n'
        '@pytest.mark.xfail(strict=True, reason="Existing expected failure")\n'
        'def test_xfail():\n    assert False\n'
    )
    for index in range(32):
        (repository / f"tests/test_sample_{index}.py").write_text(
            f'def test_pass():\n    assert {index} == {index}\n'
        )
    (repository / "tests/test_optional_dependency.py").write_text(
        'import pytest\n'
        'pytest.importorskip("ci_shard_deliberately_absent_dependency_e763f9")\n'
    )

    def git(*arguments):
        return subprocess.run(["git", *arguments], cwd=repository, env=environment,
                              capture_output=True, text=True, check=True, timeout=30).stdout.strip()

    git("init", "-b", "main")
    git("config", "user.name", "Synthetic CI")
    git("config", "user.email", "synthetic@example.invalid")
    git("config", "commit.gpgsign", "false")

    def commit():
        git("add", ".")
        git("commit", "-m", "Synthetic CI execution authority")
        return git("rev-parse", "HEAD")

    commit()
    output = tmp_path / "evidence"

    class Invoke:
        """Run the helper inside the fixture repository on the qualified lane."""

        def __init__(self):
            # Snapshot tests reuse the fixture's Git, environment and Worktrunk lane.
            self.git = git
            self.environment = environment
            self.worktrunk_version = version.removeprefix("wt v")

        def __call__(self, mode, *, shard=None, workers_result=None):
            arguments = [
                sys.executable, str(repository / "tests/ci_shard.py"), mode,
                "--repository", "example/project", "--commit", git("rev-parse", "HEAD"),
                "--python-version", f"{sys.version_info.major}.{sys.version_info.minor}",
                "--worktrunk-version", version.removeprefix("wt v"),
                "--run-id", "987654", "--attempt", "1",
            ]
            if shard is None:
                target = output
            else:
                target = output / f"pytest-{sys.version_info.major}.{sys.version_info.minor}-{version.removeprefix('wt v')}-{shard}"
                arguments += ["--shard", str(shard)]
            arguments += ["--output", str(target)]
            if workers_result is not None:
                arguments += ["--workers-result", workers_result]
            completed = subprocess.run(arguments, cwd=repository, env=environment,
                                       capture_output=True, text=True, timeout=45)
            return completed, target

    return repository, commit, Invoke(), output


def test_native_execution_all_partitions_and_cli_verification(native_checkout, core):
    repository, _, invoke, _ = native_checkout
    populations = []
    attempted = []
    for shard in range(core.PARTITIONS):
        result, output = invoke("run", shard=shard)
        assert result.returncode == 0, result.stdout + result.stderr
        receipt = json.loads((output / "manifest.json").read_text())
        assert receipt["collection_complete"] is True and receipt["exit_code"] == result.returncode
        assert receipt["identity"]["python_version"] == f"{sys.version_info.major}.{sys.version_info.minor}"
        assert receipt["python_full"] == f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        populations.append(receipt["collected"])
        attempted.extend(receipt["selected"])
    assert all(population == populations[0] for population in populations)
    assert len(attempted) == len(set(attempted)) == 37
    assert set(attempted) == set(populations[0])
    verified, _ = invoke("verify", workers_result="success")
    assert verified.returncode == 0, verified.stdout + verified.stderr
    assert json.loads(verified.stdout) == {
        "selected": 37, "passed": 34, "skipped": 3, "collection_skipped": 1, "subtests_passed": 0, "subtests_skipped": 0,
    }
    assert (repository / "tests/test_lineage_recovery.py").is_file()


@pytest.mark.parametrize("failure", ["assertion", "collection"])
def test_native_test_or_collection_failure_never_qualifies(native_checkout, core, failure):
    repository, commit, invoke, _ = native_checkout
    target = repository / "tests/test_initiative_authority_amendment.py"
    target.write_text('def test_failure():\n    assert False\n' if failure == "assertion" else 'def test_broken(\n')
    commit()
    results = []
    for shard in range(core.PARTITIONS):
        result, output = invoke("run", shard=shard)
        results.append(result.returncode)
        receipt = json.loads((output / "manifest.json").read_text())
        assert receipt["exit_code"] == result.returncode
    failing_shard = core.partition("tests/test_initiative_authority_amendment.py::test_failure")
    assert results[failing_shard] != 0
    # Even an incorrect provider-success claim cannot launder actual red receipts.
    verified, _ = invoke("verify", workers_result="success")
    assert verified.returncode != 0


@pytest.mark.parametrize("selection", ['-k test_pass', '--ignore=tests/test_sample_0.py'])
def test_native_common_config_filter_is_rejected(native_checkout, selection):
    repository, commit, invoke, _ = native_checkout
    (repository / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\ntestpaths = ["tests"]\n' + f'addopts = "{selection}"\n'
    )
    commit()
    result, output = invoke("run", shard=0)
    assert result.returncode != 0
    receipt = json.loads((output / "manifest.json").read_text())
    assert receipt["exit_code"] == result.returncode and receipt["collection_complete"] is False
    assert "must not select or exclude tests" in result.stdout + result.stderr


def test_native_collection_hook_cannot_remove_common_population(native_checkout):
    repository, commit, invoke, _ = native_checkout
    (repository / "tests/conftest.py").write_text(
        'def pytest_collection_modifyitems(items):\n    items.pop()\n'
    )
    commit()
    result, output = invoke("run", shard=0)
    assert result.returncode != 0
    receipt = json.loads((output / "manifest.json").read_text())
    assert receipt["exit_code"] == result.returncode and receipt["collection_complete"] is False
    assert "filtered or rewritten" in result.stdout + result.stderr


def test_native_ignore_hook_cannot_remove_module_before_item_collection(native_checkout):
    repository, commit, invoke, _ = native_checkout
    (repository / "tests/conftest.py").write_text(
        'def pytest_ignore_collect(collection_path, config):\n'
        '    return collection_path.name == "test_sample_0.py"\n'
    )
    commit()
    result, output = invoke("run", shard=0)
    assert result.returncode != 0
    receipt = json.loads((output / "manifest.json").read_text())
    assert receipt["exit_code"] == result.returncode and receipt["collection_complete"] is False


def test_native_zero_exit_with_partial_execution_is_rejected(native_checkout, core):
    repository, commit, invoke, _ = native_checkout
    (repository / "tests/conftest.py").write_text(
        'import pytest\n\n'
        '@pytest.hookimpl(tryfirst=True)\n'
        'def pytest_runtestloop(session):\n'
        '    for item in session.items[:1]:\n'
        '        item.ihook.pytest_runtest_protocol(item=item, nextitem=None)\n'
        '    pytest.exit("Synthetic incomplete execution", returncode=0)\n'
    )
    commit()
    partial = False
    for shard in range(core.PARTITIONS):
        result, output = invoke("run", shard=shard)
        assert result.returncode == 0, result.stdout + result.stderr
        receipt = json.loads((output / "manifest.json").read_text())
        assert receipt["collection_complete"] is True and receipt["exit_code"] == 0
        if len(receipt["selected"]) >= 2:
            assert len({report["nodeid"] for report in receipt["reports"]}) == 1
            partial = True
    assert partial
    verified, _ = invoke("verify", workers_result="success")
    assert verified.returncode != 0


@pytest.mark.parametrize("outcomes", [[], ["passed"], ["passed"] * 16,
                                    ["skipped"] * 2, ["passed", "skipped", "passed"]])
def test_explicit_subtest_occurrences_preserve_parent_and_child_totals(core, receipts, outcomes):
    root, expected, manifests, nodes = receipts
    manifest = manifests[1]
    parent = manifest["selected"][-1]
    manifest["subtests"] = [
        {"nodeid": parent, "index": i, "outcome": outcome}
        for i, outcome in enumerate(outcomes, 1)
    ]
    write_manifest(root, expected, manifest)
    write_junit(root, expected, manifest)
    assert core.verify(root, expected, "success") == {
        "selected": len(nodes), "passed": len(nodes) - 2, "skipped": 2,
        "collection_skipped": 0, "subtests_passed": outcomes.count("passed"),
        "subtests_skipped": outcomes.count("skipped"),
    }


@pytest.mark.parametrize("change", [
    "failed", "unknown_outcome", "unknown_field", "bool_index", "zero_index",
    "gap", "duplicate", "foreign_parent", "setup_skipped_parent", "missing_parent",
    "duplicate_parent_call", "missing_child", "missing_child_list", "nonlist_children",
    "wrong_junit_total", "lost_junit_skip", "invented_junit_skip", "wrong_junit_skip_total",
    "missing_junit_counter", "noninteger_junit_counter", "nested_junit_suite",
])
def test_subtest_corruption_never_qualifies_a_successful_parent(core, receipts, change):
    root, expected, manifests, nodes = receipts
    manifest = manifests[1]
    parent = manifest["selected"][-1]
    manifest["subtests"] = [
        {"nodeid": parent, "index": 1, "outcome": "passed"},
        {"nodeid": parent, "index": 2, "outcome": "skipped"},
    ]
    write_junit(root, expected, manifest)
    child = manifest["subtests"][0]
    if change == "failed":
        child["outcome"] = "failed"
    elif change == "unknown_outcome":
        child["outcome"] = "unknown"
    elif change == "unknown_field":
        child["context"] = "Arbitrary object representations are not evidence"
    elif change == "bool_index":
        child["index"] = True
    elif change == "zero_index":
        child["index"] = 0
    elif change == "gap":
        manifest["subtests"][1]["index"] = 3
    elif change == "duplicate":
        manifest["subtests"][1]["index"] = 1
    elif change == "foreign_parent":
        child["nodeid"] = nodes[0]
    elif change == "setup_skipped_parent":
        manifest = manifests[core.partition(nodes[0])]
        manifest["subtests"] = [{"nodeid": nodes[0], "index": 1, "outcome": "passed"}]
        write_junit(root, expected, manifest)
    elif change == "missing_parent":
        manifest["reports"] = [r for r in manifest["reports"] if not (r["nodeid"] == parent and r["when"] == "call")]
    elif change == "duplicate_parent_call":
        manifest["reports"].append(next(r.copy() for r in manifest["reports"] if r["nodeid"] == parent and r["when"] == "call"))
    elif change == "missing_child":
        manifest["subtests"].pop(0)
        manifest["subtests"][0]["index"] = 1
    elif change == "missing_child_list":
        manifest.pop("subtests")
    elif change == "nonlist_children":
        manifest["subtests"] = {}
    else:
        path = artifact(root, expected, manifest["shard"]) / "junit.xml"
        document = ET.parse(path)
        suite = document.find("testsuite")
        assert suite is not None
        cases = {prop.get("value"): candidate for candidate in suite.findall("testcase")
                 for prop in candidate.findall("./properties/property")}
        case = cases[parent]
        if change == "wrong_junit_total":
            suite.set("tests", str(len(manifest["selected"])))
        elif change == "lost_junit_skip":
            skipped_child = case.find("skipped")
            assert skipped_child is not None
            case.remove(skipped_child)
        elif change == "invented_junit_skip":
            ET.SubElement(case, "skipped", message="Unobserved child")
        elif change == "wrong_junit_skip_total":
            suite.set("skipped", "0")
        elif change == "missing_junit_counter":
            del suite.attrib["tests"]
        elif change == "noninteger_junit_counter":
            suite.set("tests", "True")
        else:
            ET.SubElement(suite, "testsuite", tests="0", skipped="0", errors="0", failures="0")
        document.write(path, encoding="utf-8", xml_declaration=True)
    write_manifest(root, expected, manifest)
    with pytest.raises(ValueError):
        core.verify(root, expected, "success")


def test_subtest_population_is_bounded_independently(core, receipts):
    _, _, manifests, _ = receipts
    manifest = manifests[1]
    manifest["subtests"] = [{"nodeid": manifest["selected"][-1], "index": 1, "outcome": "passed"}] * 100_001
    with pytest.raises(ValueError):
        core.execution_counts(manifest, manifest["selected"])


def test_native_subtests_preserve_repeated_nested_and_skipped_occurrences(native_checkout, core):
    repository, commit, invoke, output = native_checkout
    (repository / "tests/test_initiative_authority_amendment.py").write_text(
        'import unittest\nimport pytest\n\n'
        'class TestChildren(unittest.TestCase):\n'
        '    def test_repeated(self):\n'
        '        for _ in range(2):\n'
        '            with self.subTest(value=1):\n                self.assertTrue(True)\n'
        '    def test_nested(self):\n'
        '        with self.subTest(value=1):\n'
        '            for _ in range(2):\n'
        '                with self.subTest(value=1):\n                    self.assertTrue(True)\n'
        '    def test_child_skips(self):\n'
        '        for _ in range(2):\n'
        '            with self.subTest(value=1):\n                self.skipTest("Existing child skip")\n'
        '    def test_child_then_parent_skip(self):\n'
        '        with self.subTest(value=1):\n            self.skipTest("Existing child skip")\n'
        '        self.skipTest("Existing parent skip")\n\n'
        'def test_fixture_children(subtests):\n'
        '    with subtests.test(msg="same"):\n        assert True\n'
        '    with subtests.test(msg="same"):\n        pytest.skip("Existing fixture child skip")\n'
    )
    commit()
    for shard in range(core.PARTITIONS):
        result, _ = invoke("run", shard=shard)
        assert result.returncode == 0, result.stdout + result.stderr
    # This real aggregate rejected duplicate ordinary call phases before the repair.
    verified, _ = invoke("verify", workers_result="success")
    assert verified.returncode == 0, verified.stdout + verified.stderr
    assert json.loads(verified.stdout) == {
        "selected": 40, "passed": 37, "skipped": 3, "collection_skipped": 1,
        "subtests_passed": 6, "subtests_skipped": 4,
    }
    receipts = [json.loads(p.read_text()) for p in output.glob("*/manifest.json")]
    assert all(r["schema_version"] == 2 for r in receipts)
    children = [c for r in receipts for c in r["subtests"]]
    assert len(children) == 10
    assert all(set(c) == {"nodeid", "index", "outcome"} for c in children)


@pytest.mark.parametrize("kind", ["unittest", "fixture"])
def test_native_failed_subtest_never_qualifies_even_when_parent_passes(native_checkout, core, kind):
    repository, commit, invoke, evidence = native_checkout
    if kind == "unittest":
        content = ('import unittest\nclass TestChild(unittest.TestCase):\n'
                   '    def test_child(self):\n'
                   '        with self.subTest(value=1):\n            self.assertTrue(False)\n')
        failing_node = "tests/test_initiative_authority_amendment.py::TestChild::test_child"
    else:
        content = ('def test_child(subtests):\n'
                   '    with subtests.test(msg="failure"):\n        assert False\n')
        failing_node = "tests/test_initiative_authority_amendment.py::test_child"
    (repository / "tests/test_initiative_authority_amendment.py").write_text(content)
    commit()
    failing_shard = core.partition(failing_node)
    result, output = invoke("run", shard=failing_shard)
    assert result.returncode != 0
    receipt = json.loads((output / "manifest.json").read_text())
    assert any(c["outcome"] == "failed" for c in receipt["subtests"])
    if kind == "unittest":
        assert next(r for r in receipt["reports"] if r["nodeid"] == failing_node and r["when"] == "call")["outcome"] == "passed"
    for shard in range(core.PARTITIONS):
        if shard == failing_shard:
            continue
        other, _ = invoke("run", shard=shard)
        assert other.returncode == 0, other.stdout + other.stderr
    # No native result can be manufactured from these failed worker receipts.
    verified, _ = invoke("verify", workers_result="success")
    assert verified.returncode != 0
    # A forged successful exit and ordinary parent cannot conceal the failed child.
    receipt["exit_code"] = 0
    receipt["reports"] = [
        {"nodeid": nodeid, "when": phase, "outcome": "passed"}
        for nodeid in receipt["selected"]
        for phase in ("setup", "call", "teardown")
    ]
    (output / "manifest.json").write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="failed or invalid subtest occurrence"):
        core.verify(evidence, receipt["identity"], "success")


def test_context_looking_ordinary_report_never_gains_subtest_privileges(core):
    parent = "tests/test_sample.py::test_parent"
    plugin = core.PartitionPlugin(core.partition(parent), {"tests/test_sample.py"})
    for when in ["setup", "call", "call", "teardown"]:
        report = pytest.TestReport(parent, ("tests/test_sample.py", 0, "test_parent"),
                                   {}, "passed", None, when)
        setattr(report, "context", {"not": "a native SubtestReport"})
        plugin.pytest_runtest_logreport(report)
    assert plugin.subtests == []
    with pytest.raises(ValueError):
        core.execution_counts({"reports": plugin.reports, "subtests": []}, [parent])


@given(st.lists(st.sampled_from(["passed", "skipped"]), max_size=64))
def test_child_outcomes_cannot_replace_parent_coverage(core, outcomes):
    parent = "tests/test_sample.py::test_parent"
    receipt = {
        "reports": [{"nodeid": parent, "when": when, "outcome": "passed"}
                    for when in ["setup", "call", "teardown"]],
        "subtests": [{"nodeid": parent, "index": index, "outcome": outcome}
                     for index, outcome in enumerate(outcomes, 1)],
    }
    counts = core.execution_counts(receipt, [parent])
    assert counts.passed == 1 and counts.skipped == set()
    assert counts.subtests_passed + counts.subtests_skipped == len(outcomes)
    assert counts.junit_skips[parent] == outcomes.count("skipped")
    receipt["reports"].pop()
    with pytest.raises(ValueError, match="incomplete test execution"):
        core.execution_counts(receipt, [parent])


def test_native_teardown_skips_preserve_event_counts_and_parent_totals(native_checkout, core):
    repository, commit, invoke, _ = native_checkout
    (repository / "tests/test_initiative_authority_amendment.py").write_text(
        'import pytest\n\n'
        '@pytest.fixture\n'
        'def skipped_teardown():\n'
        '    yield\n    pytest.skip("Existing teardown skip")\n\n'
        'def test_pass_then_teardown_skip(skipped_teardown):\n    assert True\n\n'
        '@pytest.fixture\n'
        'def skipped_setup_and_teardown(request):\n'
        '    request.addfinalizer(lambda: pytest.skip("Existing teardown skip"))\n'
        '    pytest.skip("Existing setup skip")\n\n'
        'def test_two_skipped_phases(skipped_setup_and_teardown):\n'
        '    raise AssertionError("Skipped setup must not execute call")\n'
    )
    commit()
    for shard in range(core.PARTITIONS):
        result, _ = invoke("run", shard=shard)
        assert result.returncode == 0, result.stdout + result.stderr
    verified, _ = invoke("verify", workers_result="success")
    assert verified.returncode == 0, verified.stdout + verified.stderr
    assert json.loads(verified.stdout) == {
        "selected": 37, "passed": 33, "skipped": 4, "collection_skipped": 1,
        "subtests_passed": 0, "subtests_skipped": 0,
    }


def test_summary_qualifies_portable_verifier_with_linux_native_workers():
    workflow = (ROOT / ".github/workflows/test.yml").read_text()
    workers, summary = workflow.split("\n  test:\n", 1)
    assert "    runs-on: ubuntu-24.04\n" in workers
    assert "    timeout-minutes: 150\n" in workers
    assert "macos-" not in workflow
    assert "    runs-on: ubuntu-24.04\n" in summary
    assert "    needs: [test-early, test-shard]\n" in summary
    assert "    if: ${{ always() }}\n" in summary
    assert "      - name: Qualify portable artifact verifier\n" in summary
    qualification, verification = summary.split("      - name: Verify complete lane coverage\n", 1)
    assert 'uv run --frozen --python "${{ matrix.python-version }}" --group test pytest tests/test_ci_shard.py -q' in qualification
    assert "needs.test-early.result == 'success' && needs.test-shard.result" in verification
    assert "--hosted" in verification
    assert '--workers-result "$CI_WORKERS_RESULT"' in verification
    assert "test (" in summary


def ci_worktrunk_step(workflow):
    return workflow.split("      - name: Install qualified Worktrunk\n", 1)[1].split("\n      - ", 1)[0]


def ci_asset_selection(step, version, machine, shim):
    """Run the workflow's own asset selection for one lane version and machine."""
    lines = step.splitlines(keepends=True)
    start = next(i for i, line in enumerate(lines) if line.startswith('          case "$WORKTRUNK_VERSION'))
    end = next(i for i, line in enumerate(lines) if line.rstrip() == "          esac")
    (shim / "uname").write_text(f"#!/bin/sh\necho {machine}\n")
    (shim / "uname").chmod(0o755)
    return subprocess.run(
        ["bash", "-c", "".join(lines[start:end + 1]) + 'printf "%s %s\\n" "$target" "$sha256"\n'],
        env={"PATH": f"{shim}:/usr/bin:/bin", "WORKTRUNK_VERSION": version},
        text=True, capture_output=True, timeout=10)


def test_workflow_installs_the_pinned_worktrunk_lane_for_each_architecture(tmp_path):
    workflow = (ROOT / ".github/workflows/test.yml").read_text()
    installer = (ROOT / "run_onchange_after_install-00-workstation-tools.sh.tmpl").read_text()
    # One axis per job, and the release the workstation installer pins.
    pinned = re.search(r"(?m)^version=([0-9.]+)$", installer)
    assert pinned is not None, "the workstation installer pins one Worktrunk version"
    version = pinned.group(1)
    axes = re.findall(r"(?m)^        worktrunk-version: (\[[^\n]*\])\s*$", workflow)
    assert len(axes) == 3 and all(json.loads(axis) == [version] for axis in axes)
    pins = dict(re.findall(
        r"asset=worktrunk-([a-z0-9_]+)-unknown-linux-musl\n\s+sha256=([0-9a-f]{64})", installer))
    assert set(pins) == {"x86_64", "aarch64"}
    step = ci_worktrunk_step(workflow)
    for machine, digest in pins.items():
        selected = ci_asset_selection(step, version, machine, tmp_path)
        assert selected.returncode == 0, selected.stderr
        assert selected.stdout.split() == [f"{machine}-unknown-linux-musl", digest]
        # The retired lane is no longer selectable: one axis, not two.
        refused = ci_asset_selection(step, "0.81.0", machine, tmp_path)
        assert refused.returncode == 1, refused.stdout + refused.stderr
        assert "Unsupported Worktrunk CI architecture" in refused.stderr
    assert "releases/download/v$WORKTRUNK_VERSION/worktrunk-$target.tar.xz" in step
    ordered = [step.index(needle) for needle in
               ("| sha256sum --check", "tar -xJf", '= "wt v$WORKTRUNK_VERSION"')]
    assert ordered == sorted(ordered)


def test_workflow_hardens_checkout_credentials_and_verifies_both_chezmoi_architectures():
    workflow = (ROOT / ".github/workflows/test.yml").read_text()
    checkouts = re.findall(r"uses: actions/checkout@[0-9a-f]{40}.*?(?=\n      - )", workflow, re.DOTALL)
    assert len(checkouts) == 2
    assert all("persist-credentials: false" in block for block in checkouts)
    chezmoi_step = workflow.split("      - name: Install pinned chezmoi\n", 1)[1].split("\n      - ", 1)[0]
    assert "x86_64)" in chezmoi_step and "aarch64)" in chezmoi_step
    assert "ae01c66b1a6dbf563667c63fbbd9986b3cfa3c98dd266ddee732f63e8af2e9d1" in chezmoi_step
    assert "8c62619c4303770342e7c7e75d168b6cc6efee4ad5e4b994980de7cf794d68e2" in chezmoi_step


# ---- Snapshot identity: a committed tree proven without a Git checkout ----

UNSET = object()
SNAPSHOT_FIELDS = {"schema_version", "repository", "commit", "tree", "parents", "base", "base_tree", "files"}


def add_executable(native_checkout):
    repository, _, invoke, _ = native_checkout
    script = repository / "dot_local/bin/executable_sample"
    script.parent.mkdir(parents=True)
    script.write_text("#!/bin/sh\nexit 0\n")
    script.chmod(0o755)
    invoke.git("add", ".")
    invoke.git("commit", "-m", "Add an executable file")


def snapshot_tools(native_checkout, tmp_path, *, directory="snapshot"):
    """Export the fixture commit, then address the tree exactly as a container would.

    A failing `git` stub leads PATH: neither the snapshot runner nor `run`/`verify`
    may consult Git once a manifest is supplied.
    """
    repository, _, invoke, _ = native_checkout
    target = tmp_path / directory
    shadow = tmp_path / f"{directory}-shadow"
    shadow.mkdir(parents=True, exist_ok=True)
    stub = shadow / "git"
    stub.write_text("#!/bin/sh\necho 'git must not be consulted by a snapshot' >&2\nexit 90\n")
    stub.chmod(0o755)
    environment = {**invoke.environment, "PATH": f"{shadow}:{invoke.environment['PATH']}"}
    summary = subprocess.run([
        sys.executable, str(repository / "tests/ci_shard.py"), "snapshot",
        "--repository", "example/project", "--commit", invoke.git("rev-parse", "HEAD"),
        "--output", str(target),
    ], cwd=repository, env=invoke.environment, capture_output=True, text=True, timeout=45)
    report = json.loads(summary.stdout) if summary.returncode == 0 else {}
    manifest = target / "snapshot.json"
    source = target / "source"

    def artifact(evidence, shard):
        return evidence / f"pytest-{sys.version_info.major}.{sys.version_info.minor}-{invoke.worktrunk_version}-{shard}"

    def lane(mode, output, *, shard=None, workers_result=None, digest=UNSET, commit=None,
             snapshot=True, cwd=None):
        arguments = [
            sys.executable, str(source / "tests/ci_shard.py"), mode,
            "--repository", "example/project", "--commit", commit or report.get("commit", "0" * 40),
            "--python-version", f"{sys.version_info.major}.{sys.version_info.minor}",
            "--worktrunk-version", invoke.worktrunk_version,
            "--run-id", "987654", "--attempt", "1",
        ]
        if shard is not None:
            arguments += ["--shard", str(shard)]
        arguments += ["--output", str(output)]
        if workers_result is not None:
            arguments += ["--workers-result", workers_result]
        if snapshot:
            arguments += ["--snapshot", str(manifest), "--snapshot-sha256",
                          report["snapshot_sha256"] if digest is UNSET else digest]
        return subprocess.run(arguments, cwd=cwd or source, env=environment,
                              capture_output=True, text=True, timeout=45)

    return SimpleNamespace(summary=summary, report=report, manifest=manifest, source=source,
                           lane=lane, artifact=artifact, environment=environment)


def test_snapshot_exports_the_committed_tree_without_a_git_checkout(native_checkout, tmp_path):
    repository, _, invoke, _ = native_checkout
    add_executable(native_checkout)
    tools = snapshot_tools(native_checkout, tmp_path)
    assert tools.summary.returncode == 0, tools.summary.stdout + tools.summary.stderr
    report, manifest = tools.report, json.loads(tools.manifest.read_bytes())
    assert hashlib.sha256(tools.manifest.read_bytes()).hexdigest() == report["snapshot_sha256"]
    assert set(manifest) == SNAPSHOT_FIELDS and manifest["schema_version"] == 1
    head = invoke.git("rev-parse", "HEAD")
    assert manifest["repository"] == "example/project"
    assert manifest["commit"] == head == report["commit"]
    assert manifest["tree"] == invoke.git("rev-parse", "HEAD^{tree}") == report["tree"]
    assert manifest["parents"] == invoke.git("rev-list", "--parents", "-n", "1", "HEAD").split()[1:]
    assert manifest["base"] is None and manifest["base_tree"] is None
    assert not (tools.source / ".git").exists()
    assert not (repository / "snapshot.json").exists(), "export stays outside the worktree"
    paths = [entry["path"] for entry in manifest["files"]]
    assert paths == sorted(paths) and len(paths) == len(set(paths))
    assert {"tests/ci_shard.py", "dot_local/bin/executable_sample"} <= set(paths)
    assert report["files"] == len(paths)
    for entry in manifest["files"]:
        data = (tools.source / entry["path"]).read_bytes()
        assert set(entry) == {"path", "mode", "size", "sha256"}
        assert entry["mode"] in {"100644", "100755"}
        assert entry["size"] == len(data)
        assert entry["sha256"] == hashlib.sha256(data).hexdigest()
        assert ((tools.source / entry["path"]).stat().st_mode & 0o111 != 0) == (entry["mode"] == "100755")


def test_snapshot_records_the_requested_base_and_reads_the_commit_not_the_worktree(native_checkout, tmp_path):
    repository, _, invoke, _ = native_checkout
    invoke.git("commit", "--allow-empty", "-m", "Base")
    base = invoke.git("rev-parse", "HEAD")
    (repository / "docs").mkdir()
    (repository / "docs/note.md").write_text("committed\n")
    invoke.git("add", ".")
    invoke.git("commit", "-m", "Add a document")
    target = tmp_path / "with-base"
    summary = subprocess.run([
        sys.executable, str(repository / "tests/ci_shard.py"), "snapshot",
        "--repository", "example/project", "--commit", "HEAD", "--base", base,
        "--output", str(target),
    ], cwd=repository, env=invoke.environment, capture_output=True, text=True, timeout=45)
    assert summary.returncode == 0, summary.stdout + summary.stderr
    manifest = json.loads((target / "snapshot.json").read_bytes())
    assert manifest["base"] == base
    assert manifest["base_tree"] == invoke.git("rev-parse", f"{base}^{{tree}}") != manifest["tree"]
    committed = (target / "source/docs/note.md").read_bytes()
    (repository / "docs/note.md").write_text("uncommitted edit\n")
    (repository / "untracked.txt").write_text("never committed\n")
    again = snapshot_tools(native_checkout, tmp_path / "again")
    repeated = snapshot_tools(native_checkout, tmp_path / "repeated")
    for tools in (again, repeated):
        assert tools.summary.returncode == 0, tools.summary.stdout + tools.summary.stderr
        assert tools.report["commit"] == manifest["commit"]
        assert (tools.source / "docs/note.md").read_bytes() == committed
        assert not (tools.source / "untracked.txt").exists()
    assert again.report["snapshot_sha256"] == repeated.report["snapshot_sha256"], "export is deterministic"


def test_snapshot_refuses_links_and_an_existing_output(native_checkout, tmp_path):
    repository, _, invoke, _ = native_checkout
    os.symlink("pyproject.toml", repository / "linked.toml")
    invoke.git("add", ".")
    invoke.git("commit", "-m", "Add a link")
    linked = snapshot_tools(native_checkout, tmp_path)
    assert linked.summary.returncode == 1
    assert "unsupported" in linked.summary.stderr and not linked.manifest.exists()
    (repository / "linked.toml").unlink()
    invoke.git("add", ".")
    invoke.git("commit", "-m", "Remove the link")
    tools = snapshot_tools(native_checkout, tmp_path / "clean")
    assert tools.summary.returncode == 0, tools.summary.stdout + tools.summary.stderr
    repeat = snapshot_tools(native_checkout, tmp_path / "clean")
    assert repeat.summary.returncode == 1 and "exists" in repeat.summary.stderr
    assert hashlib.sha256(tools.manifest.read_bytes()).hexdigest() == tools.report["snapshot_sha256"]


def test_committed_paths_read_git_in_a_checkout_and_the_manifest_in_a_staged_tree(core, tmp_path, native_checkout, monkeypatch):
    """The commit's file list, wherever a test asks whether a path is committed."""
    repository, _, invoke, _ = native_checkout
    expected = sorted(invoke.git("ls-files").splitlines())
    monkeypatch.delenv("CI_SNAPSHOT_MANIFEST", raising=False)
    assert core.committed_paths(repository) == expected, "a checkout lists its index"
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(subprocess.CalledProcessError):
        core.committed_paths(plain)
    tools = snapshot_tools(native_checkout, tmp_path / "staged")
    source = tools.source
    with pytest.raises(subprocess.CalledProcessError):
        core.committed_paths(source)
    monkeypatch.setenv("CI_SNAPSHOT_MANIFEST", str(tools.manifest))
    monkeypatch.setenv("CI_SNAPSHOT_SHA256", tools.report["snapshot_sha256"])
    assert core.committed_paths(source) == expected, "the verified manifest lists exactly the commit"
    (source / "tests/__pycache__").mkdir()
    (source / "tests/__pycache__/generated.pyc").write_bytes(b"cache")
    assert core.committed_paths(source) == expected, "framework caches are not inputs"
    (source / "stray.txt").write_text("unlisted input")
    with pytest.raises(ValueError):
        core.committed_paths(source)
    (source / "stray.txt").unlink()
    (source / "pyproject.toml").write_text("# changed after the manifest was trusted\n")
    with pytest.raises(ValueError):
        core.committed_paths(source)
    monkeypatch.setenv("CI_SNAPSHOT_SHA256", "0" * 64)
    with pytest.raises(ValueError):
        core.committed_paths(source)


def test_snapshot_run_and_verify_need_no_git_and_match_the_committed_identity(native_checkout, tmp_path, core):
    tools = snapshot_tools(native_checkout, tmp_path)
    assert tools.summary.returncode == 0, tools.summary.stdout + tools.summary.stderr
    evidence = tmp_path / "evidence"
    populations, attempted = [], []
    for shard in range(core.PARTITIONS):
        result = tools.lane("run", tools.artifact(evidence, shard), shard=shard)
        assert result.returncode == 0, result.stdout + result.stderr
        receipt = json.loads((tools.artifact(evidence, shard) / "manifest.json").read_text())
        assert receipt["identity"]["commit"] == tools.report["commit"]
        assert receipt["identity"]["tree"] == tools.report["tree"]
        assert receipt["identity"]["authority"] == {
            path: hashlib.sha256((tools.source / path).read_bytes()).hexdigest() for path in core.AUTHORITIES}
        assert set(receipt) == core.RECEIPT_FIELDS
        populations.append(receipt["collected"])
        attempted.extend(receipt["selected"])
    assert all(population == populations[0] for population in populations)
    assert len(attempted) == len(set(attempted)) == 37
    verified = tools.lane("verify", evidence, workers_result="success")
    assert verified.returncode == 0, verified.stdout + verified.stderr
    assert json.loads(verified.stdout)["selected"] == 37
    stale = tools.lane("verify", evidence, workers_result="success", commit="f" * 40)
    assert stale.returncode == 1 and "CI evidence rejected" in stale.stderr


@pytest.mark.parametrize("change", [
    "changed_bytes", "missing_file", "extra_file", "lost_exec_bit", "link", "output_inside_source",
])
def test_snapshot_run_refuses_a_source_that_differs_from_its_manifest(native_checkout, tmp_path, change):
    add_executable(native_checkout)
    tools = snapshot_tools(native_checkout, tmp_path)
    assert tools.summary.returncode == 0, tools.summary.stdout + tools.summary.stderr
    victim, executable = tools.source / "tests/test_sample_0.py", tools.source / "dot_local/bin/executable_sample"
    output = tmp_path / "evidence"
    if change == "changed_bytes":
        victim.write_text("def test_pass():\n    assert False\n")
    elif change == "missing_file":
        victim.unlink()
    elif change == "extra_file":
        (tools.source / "stray.txt").write_text("not in the manifest\n")
    elif change == "lost_exec_bit":
        executable.chmod(0o644)
    elif change == "link":
        victim.unlink()
        os.symlink("test_sample_1.py", victim)
    else:
        output = tools.source / "evidence"
    result = tools.lane("run", output, shard=0)
    assert result.returncode == 1 and "CI evidence rejected" in result.stderr
    assert not (output / "manifest.json").exists()


@pytest.mark.parametrize("change", [
    "wrong_digest", "wrong_commit", "reformatted_manifest", "duplicate_path", "escaping_path",
    "unsupported_mode", "missing_digest", "absolute_path",
])
def test_snapshot_run_binds_the_trusted_digest_and_a_well_formed_manifest(native_checkout, tmp_path, core, change):
    tools = snapshot_tools(native_checkout, tmp_path)
    assert tools.summary.returncode == 0, tools.summary.stdout + tools.summary.stderr
    digest, commit = tools.report["snapshot_sha256"], None
    if change == "wrong_digest":
        digest = "0" * 64
    elif change == "wrong_commit":
        commit = "f" * 40
    elif change == "reformatted_manifest":
        # Same content, different bytes: the manifest is only trusted in its canonical encoding.
        tools.manifest.write_text(json.dumps(json.loads(tools.manifest.read_bytes()), indent=1))
    else:
        manifest = copy.deepcopy(json.loads(tools.manifest.read_bytes()))
        if change == "duplicate_path":
            manifest["files"].append(dict(manifest["files"][0]))
        elif change == "escaping_path":
            manifest["files"][0]["path"] = "../" + manifest["files"][0]["path"]
        elif change == "unsupported_mode":
            manifest["files"][0]["mode"] = "120000"
        else:
            manifest["files"][0]["path"] = "/" + manifest["files"][0]["path"]
        tools.manifest.write_bytes(core.canonical(manifest))
        digest = "0" * 64 if change == "missing_digest" else hashlib.sha256(core.canonical(manifest)).hexdigest()
    output = tmp_path / "evidence"
    result = tools.lane("run", output, shard=0, digest=digest, commit=commit)
    assert result.returncode == 1 and "CI evidence rejected" in result.stderr
    assert not (output / "manifest.json").exists()


def test_snapshot_run_tolerates_only_generated_caches_written_by_the_tests(native_checkout, tmp_path, core):
    repository, _, invoke, _ = native_checkout
    root = "    root = Path(__file__).resolve().parents[1]\n"
    caches = (
        "    (root / 'tests/__pycache__').mkdir(exist_ok=True)\n"
        "    (root / 'tests/__pycache__/generated.pyc').write_bytes(b'cache')\n"
        "    (root / 'private_dot_config/dotfiles-ai/__pycache__').mkdir(parents=True, exist_ok=True)\n"
        "    (root / 'private_dot_config/dotfiles-ai/__pycache__/precompiled.cpython-314.pyc').write_bytes(b'cache')\n"
        "    (root / '.pytest_cache').mkdir(exist_ok=True)\n"
        "    (root / '.pytest_cache/generated').write_text('cache')\n"
        # Hypothesis writes its example database at the project root and ignores it itself.
        "    (root / '.hypothesis/constants').mkdir(parents=True, exist_ok=True)\n"
        "    (root / '.hypothesis/constants/159c4e20').write_bytes(b'database')\n"
        "    (root / '.hypothesis/examples').mkdir(parents=True, exist_ok=True)\n"
        "    (root / '.hypothesis/examples/x').write_bytes(b'example')\n"
    )
    (repository / "tests/test_generated.py").write_text(
        "from pathlib import Path\n\n"
        "def test_writes_generated_caches():\n" + root + caches)
    # A stray file poisons every later shard too, so the writer belongs to the last one.
    stray = next(f"test_stray_{index}.py" for index in range(100)
                 if core.partition(f"tests/test_stray_{index}.py") == core.PARTITIONS - 1)
    (repository / "tests" / stray).write_text(
        "from pathlib import Path\n\n"
        "def test_writes_a_stray_file():\n" + root + caches +
        "    (root / 'stray.txt').write_text('unlisted input')\n")
    invoke.git("add", ".")
    invoke.git("commit", "-m", "Add cache and stray writers")
    tools = snapshot_tools(native_checkout, tmp_path)
    assert tools.summary.returncode == 0, tools.summary.stdout + tools.summary.stderr
    evidence = tmp_path / "evidence"
    results = [tools.lane("run", tools.artifact(evidence, shard), shard=shard) for shard in range(core.PARTITIONS)]
    assert [result.returncode for result in results] == [0] * (core.PARTITIONS - 1) + [1], [
        result.stdout + result.stderr for result in results]
    assert (tools.source / ".pytest_cache/generated").is_file(), "generated caches really were written"
    assert (tools.source / "private_dot_config/dotfiles-ai/__pycache__/precompiled.cpython-314.pyc").is_file()
    codes = [result.returncode for result in results]
    failed = tools.artifact(evidence, codes.index(1))
    assert (failed / "junit.xml").is_file() and not (failed / "manifest.json").exists()
    assert all((tools.artifact(evidence, shard) / "manifest.json").is_file()
               for shard in range(core.PARTITIONS) if shard != codes.index(1))


def test_checkout_mode_never_falls_back_when_git_is_unavailable(native_checkout, tmp_path):
    tools = snapshot_tools(native_checkout, tmp_path)
    assert tools.summary.returncode == 0, tools.summary.stdout + tools.summary.stderr
    result = tools.lane("run", tmp_path / "evidence", shard=0, snapshot=False)
    assert result.returncode == 1 and "CI evidence rejected" in result.stderr
    assert "git must not be consulted" in result.stderr


def test_publication_inventory_comes_from_a_verified_snapshot_or_git(native_checkout, tmp_path, core, monkeypatch):
    repository, _, invoke, _ = native_checkout
    # Under the staged lane these name the real staged tree for the whole process.
    monkeypatch.delenv("CI_SNAPSHOT_MANIFEST", raising=False)
    monkeypatch.delenv("CI_SNAPSHOT_SHA256", raising=False)
    shutil.copyfile(ROOT / "tests/test_portable_distribution.py", repository / "tests/test_portable_distribution.py")
    invoke.git("add", ".")
    invoke.git("commit", "-m", "Add the publication authority")
    tools = snapshot_tools(native_checkout, tmp_path)
    assert tools.summary.returncode == 0, tools.summary.stdout + tools.summary.stderr

    def load(path):
        spec = importlib.util.spec_from_file_location("publication_under_test", path)
        assert spec is not None and spec.loader is not None, "Publication authority must load"
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    expected = sorted(invoke.git("ls-files").splitlines())
    checkout = load(repository / "tests/test_portable_distribution.py")._public_tree()
    assert sorted(path.relative_to(repository).as_posix() for path in checkout) == expected
    publication = load(tools.source / "tests/test_portable_distribution.py")
    monkeypatch.setenv("CI_SNAPSHOT_MANIFEST", str(tools.manifest))
    monkeypatch.setenv("CI_SNAPSHOT_SHA256", tools.report["snapshot_sha256"])
    listed = publication._public_tree()
    assert sorted(path.relative_to(tools.source).as_posix() for path in listed) == expected
    monkeypatch.setenv("CI_SNAPSHOT_SHA256", "0" * 64)
    with pytest.raises(ValueError):
        publication._public_tree()
    monkeypatch.setenv("CI_SNAPSHOT_SHA256", tools.report["snapshot_sha256"])
    (tools.source / "pyproject.toml").write_text("# tampered after the manifest was trusted\n")
    with pytest.raises(ValueError):
        publication._public_tree()
    monkeypatch.delenv("CI_SNAPSHOT_MANIFEST")
    monkeypatch.delenv("CI_SNAPSHOT_SHA256")
    with pytest.raises(subprocess.CalledProcessError):
        publication._public_tree()


# ---- Planned coverage verification (--plan FILE) ----


def _cutover_plan(
    *,
    mode: str = "selective_hosted_uncovered",
    reason: str = "selective_reuse_uncovered_obligations",
    verified_checks: list[str] | None = None,
    uncovered_checks: list[str] | None = None,
    hosted_shards_to_run: list[int] | None = None,
    hold_integration: bool = False,
    decision_digest: str | None = None,
    **overrides,
) -> dict:
    shards = [3, 11] if hosted_shards_to_run is None else hosted_shards_to_run
    uncovered = [f"shard-{s}" for s in shards] if uncovered_checks is None else uncovered_checks
    verified = (
        [f"shard-{s}" for s in range(16) if f"shard-{s}" not in uncovered]
        if verified_checks is None
        else verified_checks
    )
    payload = {
        "schema_version": 1,
        "required_context": "test (3.14)",
        "producer_app_id": 15368,
        "mode": mode,
        "reason": reason,
        "verified_checks": verified,
        "uncovered_checks": uncovered,
        "hosted_shards_to_run": shards,
        "hold_integration": hold_integration,
        "decision_digest": decision_digest,
    }
    payload.update(overrides)
    return payload


def _hosted_receipts(root: Path, core, expected: dict, shards: list[int]) -> tuple[list[str], dict[int, list[str]]]:
    nodes = [
        *core.EARLY_SELECTION,
        "tests/test_initiative_authority_amendment.py::test_existing_setup_skip",
        "tests/test_lineage_recovery.py::test_existing_call_skip",
        *[f"tests/test_hosted_{index}.py::test_example" for index in range(160)],
    ]
    nodes = [node if "::" in node else node + "::test_example" for node in nodes]
    by_shard: dict[int, list[str]] = {}
    for shard in shards:
        selected = core.select_partition(nodes, shard, hosted=True)
        assert selected, f"Synthetic hosted population must cover shard {shard}"
        manifest = {
            "schema_version": 2,
            "identity": copy.deepcopy(expected),
            "shard": shard,
            "collected": list(nodes),
            "selected": selected,
            "reports": [
                {"nodeid": nodeid, "when": phase, "outcome": "passed"}
                for nodeid in selected
                for phase in ("setup", "call", "teardown")
            ],
            "subtests": [],
            "collection_reports": [],
            "collection_complete": True,
            "exit_code": 0,
            "python_full": "3.14.10",
        }
        artifact(root, expected, shard).mkdir(parents=True)
        write_manifest(root, expected, manifest)
        write_junit(root, expected, manifest)
        by_shard[shard] = selected
    return nodes, by_shard


def test_verify_with_plan_accepts_exact_subset_and_refuses_missing_or_extra_shard(core, receipts, tmp_path):
    _, expected, _, _ = receipts
    plan = _cutover_plan(hosted_shards_to_run=[3, 11])

    exact_root = tmp_path / "exact"
    exact_root.mkdir()
    _, by_shard = _hosted_receipts(exact_root, core, expected, [3, 11])
    result = core.verify(exact_root, expected, "success", hosted=True, plan=plan)
    assert result == {
        "selected": len(by_shard[3]) + len(by_shard[11]),
        "passed": len(by_shard[3]) + len(by_shard[11]),
        "skipped": 0,
        "collection_skipped": 0,
        "subtests_passed": 0,
        "subtests_skipped": 0,
    }

    # Earlier attempt within the same run still verifies via reused per-shard checks.
    expected_retry = {**expected, "attempt": "2"}
    assert core.verify(exact_root, expected_retry, "success", hosted=True, plan=plan) == result

    # Extra shard 7 present alongside planned 3 and 11 must be refused.
    extra_root = tmp_path / "extra"
    extra_root.mkdir()
    _hosted_receipts(extra_root, core, expected, [3, 7, 11])
    with pytest.raises(ValueError, match="missing or unexpected partition evidence"):
        core.verify(extra_root, expected, "success", hosted=True, plan=plan)

    # Missing either planned shard (only 3 present) must be refused.
    missing_root = tmp_path / "missing"
    missing_root.mkdir()
    _hosted_receipts(missing_root, core, expected, [3])
    with pytest.raises(ValueError, match="missing or unexpected partition evidence"):
        core.verify(missing_root, expected, "success", hosted=True, plan=plan)

    # Per-shard JUnit/identity tampering inside a planned shard must still be refused.
    tampered_junit = artifact(exact_root, expected, 11) / "junit.xml"
    tampered_junit.write_text("<broken", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid JUnit"):
        core.verify(exact_root, expected, "success", hosted=True, plan=plan)


def test_verify_with_zero_execution_plan_passes_empty_and_refuses_stray_evidence(core, receipts, tmp_path):
    _, expected, _, _ = receipts
    plan = _cutover_plan(
        mode="verified_zero_execution",
        reason="all_obligations_verified",
        verified_checks=[f"shard-{s}" for s in range(16)],
        uncovered_checks=[],
        hosted_shards_to_run=[],
        decision_digest="a" * 64,
    )
    empty_root = tmp_path / "empty"
    empty_root.mkdir()
    zero = {
        "selected": 0,
        "passed": 0,
        "skipped": 0,
        "collection_skipped": 0,
        "subtests_passed": 0,
        "subtests_skipped": 0,
    }
    assert core.verify(empty_root, expected, "skipped", hosted=True, plan=plan) == zero
    assert core.verify(empty_root, expected, "success", hosted=True, plan=plan) == zero
    assert core.verify(tmp_path / "absent", expected, "skipped", hosted=True, plan=plan) == zero

    for bad_status in ("failure", "cancelled", ""):
        with pytest.raises(ValueError):
            core.verify(empty_root, expected, bad_status, hosted=True, plan=plan)

    stray_root = tmp_path / "stray"
    stray_root.mkdir()
    _hosted_receipts(stray_root, core, expected, [0])
    with pytest.raises(ValueError, match="missing or unexpected partition evidence"):
        core.verify(stray_root, expected, "success", hosted=True, plan=plan)


def test_verify_with_full_plan_requires_all_sixteen_shards(core, receipts, tmp_path):
    _, expected, _, _ = receipts
    full_root = tmp_path / "full"
    full_root.mkdir()
    nodes, _ = _hosted_receipts(full_root, core, expected, list(range(16)))
    for mode, reason in (
        ("cold_hosted_full", "cutover_disabled_by_operator"),
        ("hosted_dagger_full", "local_unavailable_ownership_settled"),
    ):
        plan = _cutover_plan(
            mode=mode,
            reason=reason,
            verified_checks=[],
            uncovered_checks=[f"shard-{s}" for s in range(16)],
            hosted_shards_to_run=list(range(16)),
        )
        result = core.verify(full_root, expected, "success", hosted=True, plan=plan)
        assert result["selected"] == len(nodes)
        with pytest.raises(ValueError):
            core.verify(full_root, expected, "skipped", hosted=True, plan=plan)


@pytest.mark.parametrize(
    "overrides",
    [
        {"mode": "refused", "reason": "digest_mismatch", "hosted_shards_to_run": [], "verified_checks": [], "uncovered_checks": []},
        {"hold_integration": True},
        {"required_context": "other (3.14)"},
        {"producer_app_id": 999},
        {"schema_version": 2},
        {"hosted_shards_to_run": [3, 3]},
        {"hosted_shards_to_run": [True]},
        {"hosted_shards_to_run": [16]},
        {"unexpected_key": "nope"},
        {"mode": "verified_zero_execution", "hosted_shards_to_run": [0], "uncovered_checks": [], "verified_checks": [f"shard-{s}" for s in range(16)], "decision_digest": "a" * 64},
        {"mode": "cold_hosted_full", "reason": "cutover_disabled_by_operator", "hosted_shards_to_run": [0, 1], "verified_checks": [], "uncovered_checks": [f"shard-{s}" for s in range(16)]},
        {"mode": "selective_hosted_uncovered", "hosted_shards_to_run": [], "verified_checks": [f"shard-{s}" for s in range(16)], "uncovered_checks": []},
    ],
)
def test_verify_with_plan_refuses_non_executable_or_malformed_plan(core, receipts, tmp_path, overrides):
    _, expected, _, _ = receipts
    empty_root = tmp_path / "empty"
    empty_root.mkdir()
    bad_plan = _cutover_plan(**overrides)
    with pytest.raises(ValueError):
        core.verify(empty_root, expected, "success", hosted=True, plan=bad_plan)


def test_cli_verify_with_plan_and_run_rejects_plan(native_checkout, tmp_path, core):
    repository, _, invoke, _ = native_checkout
    tools = snapshot_tools(native_checkout, tmp_path)
    assert tools.summary.returncode == 0, tools.summary.stdout + tools.summary.stderr

    # Zero-execution plan passes via CLI with an empty evidence directory.
    zero_plan_path = tmp_path / "zero_plan.json"
    zero_plan_path.write_text(
        json.dumps(
            _cutover_plan(
                mode="verified_zero_execution",
                reason="all_obligations_verified",
                verified_checks=[f"shard-{s}" for s in range(16)],
                uncovered_checks=[],
                hosted_shards_to_run=[],
                decision_digest="a" * 64,
            )
        ),
        encoding="utf-8",
    )
    empty_evidence = tmp_path / "empty-evidence"
    empty_evidence.mkdir()
    base_cmd = [
        sys.executable,
        str(tools.source / "tests/ci_shard.py"),
        "verify",
        "--hosted",
        "--plan",
        str(zero_plan_path),
        "--repository",
        "example/project",
        "--commit",
        tools.report["commit"],
        "--python-version",
        f"{sys.version_info.major}.{sys.version_info.minor}",
        "--worktrunk-version",
        invoke.worktrunk_version,
        "--run-id",
        "987654",
        "--attempt",
        "1",
        "--workers-result",
        "skipped",
        "--output",
        str(empty_evidence),
        "--snapshot",
        str(tools.manifest),
        "--snapshot-sha256",
        tools.report["snapshot_sha256"],
    ]
    verified = subprocess.run(base_cmd, cwd=tools.source, env=tools.environment, capture_output=True, text=True, timeout=45)
    assert verified.returncode == 0, verified.stdout + verified.stderr
    assert json.loads(verified.stdout)["selected"] == 0

    # Refused plan fails closed via CLI.
    refused_plan_path = tmp_path / "refused_plan.json"
    refused_plan_path.write_text(
        json.dumps(
            _cutover_plan(
                mode="refused",
                reason="integration_window_held",
                verified_checks=[],
                uncovered_checks=[],
                hosted_shards_to_run=[],
                hold_integration=True,
            )
        ),
        encoding="utf-8",
    )
    refused_cmd = list(base_cmd)
    refused_cmd[refused_cmd.index("--plan") + 1] = str(refused_plan_path)
    refused = subprocess.run(refused_cmd, cwd=tools.source, env=tools.environment, capture_output=True, text=True, timeout=45)
    assert refused.returncode == 1

    # run mode must reject --plan.
    run_cmd = [
        sys.executable,
        str(tools.source / "tests/ci_shard.py"),
        "run",
        "--hosted",
        "--shard",
        "0",
        "--plan",
        str(zero_plan_path),
        "--repository",
        "example/project",
        "--commit",
        tools.report["commit"],
        "--python-version",
        f"{sys.version_info.major}.{sys.version_info.minor}",
        "--worktrunk-version",
        invoke.worktrunk_version,
        "--run-id",
        "987654",
        "--attempt",
        "1",
        "--output",
        str(tmp_path / "run-out"),
        "--snapshot",
        str(tools.manifest),
        "--snapshot-sha256",
        tools.report["snapshot_sha256"],
    ]
    run_result = subprocess.run(run_cmd, cwd=tools.source, env=tools.environment, capture_output=True, text=True, timeout=45)
    assert run_result.returncode == 1
