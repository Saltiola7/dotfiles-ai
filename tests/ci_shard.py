"""Execute and reconcile complete pytest lanes without extending job deadlines."""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
from typing import NamedTuple
from unittest import TestCase
import xml.etree.ElementTree as ET

import pytest


PARTITIONS = 8
HOSTED_PARTITIONS = 16  # Publication precheck plus fifteen suite workers.
EARLY_SELECTION = (
    "tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers",
    "tests/test_opencode_control_plane.py",
    "tests/test_dbsctr_lifecycle.py",
    "tests/test_dbsctrctl.py::DbsctrctlTest::test_evidence_descendants_cannot_write_original_paths",
    "tests/test_dbsctrctl.py::DbsctrctlTest::test_formatter_cannot_pass_by_rewriting_the_validation_candidate",
)
HOSTED_SPLIT_MODULES = frozenset({
    "tests/test_completion_binding_cli.py",
    "tests/test_completion_segments.py",
    "tests/test_cross_repository_amendment.py",
    "tests/test_dbsctr_external_completion.py",
    "tests/test_dbsctr_forgejo_completion.py",
    "tests/test_dbsctrctl.py",
    "tests/test_draft_batch_enroll.py",
    "tests/test_draft_merge_completion.py",
    "tests/test_initiative_authority_amendment.py",
    "tests/test_lineage_recovery.py",
    "tests/test_post_delivery_receipts.py",
    "tests/test_published_feature_followup.py",
})
MAX_BYTES = 32 * 1024 * 1024
MAX_NODEID = 4 * 1024 * 1024
MAX_SUBTESTS = 100_000
ALLOCATION = "tests/ci_shard_allocation.json"
AUTHORITIES = ("tests/ci_shard.py", ".github/workflows/test.yml", ALLOCATION)
IDENTITY_FIELDS = {
    "repository", "commit", "tree", "run_id", "attempt", "python_version",
    "worktrunk_version", "authority",
}
RECEIPT_FIELDS = {
    "schema_version", "identity", "shard", "collected", "selected", "reports",
    "collection_complete", "collection_reports", "exit_code", "python_full", "subtests",
}
PLAN_FIELDS = {
    "schema_version", "required_context", "producer_app_id", "mode", "reason",
    "verified_checks", "uncovered_checks", "hosted_shards_to_run",
    "hold_integration", "decision_digest",
}
EXECUTABLE_PLAN_MODES = frozenset({
    "cold_hosted_full",
    "verified_zero_execution",
    "selective_hosted_uncovered",
    "hosted_dagger_full",
})
SNAPSHOT_MODES = {"100644": False, "100755": True}
SNAPSHOT_FIELDS = {"schema_version", "repository", "commit", "tree", "parents", "base",
                   "base_tree", "files"}
ENTRY_FIELDS = {"path", "mode", "size", "sha256"}
# Written by the test process itself at the project root; anything else that
# appears is a changed input. Hypothesis ships a `.gitignore` for its database.
GENERATED_DIRECTORIES = {"__pycache__", ".pytest_cache", ".hypothesis"}
MAX_FILES = 20_000


class ExecutionCounts(NamedTuple):
    passed: int
    skipped: set[str]
    junit_skips: dict[str, int]
    junit_tests: int
    subtests_passed: int
    subtests_skipped: int


def early_selector(nodeid: str) -> str:
    module = nodeid.split("::", 1)[0]
    return module if module in EARLY_SELECTION else nodeid


def partition(nodeid: str, *, hosted: bool = False) -> int:
    """Keep module fixtures together and spread unmeasured modules across all shards."""
    identifiers([nodeid])
    module = nodeid.split("::", 1)[0]
    if hosted:
        if early_selector(nodeid) in EARLY_SELECTION:
            return 0
        if module in HOSTED_SPLIT_MODULES:
            # Keep all parameters of an independent method together.
            method = nodeid.split("[", 1)[0]
            if method in HOSTED_MODULE_SHARDS:
                return HOSTED_MODULE_SHARDS[method]
            return 1 + int.from_bytes(hashlib.sha256(method.encode()).digest()[:4]) % (HOSTED_PARTITIONS - 1)
        if module in HOSTED_MODULE_SHARDS:
            return HOSTED_MODULE_SHARDS[module]
        return 1 + int.from_bytes(hashlib.sha256(module.encode()).digest()[:4]) % (HOSTED_PARTITIONS - 1)
    if module in HOSTED_SPLIT_MODULES:
        # Keep all parameters of an independent method together.
        method = nodeid.split("[", 1)[0]
        if method in MODULE_SHARDS:
            return MODULE_SHARDS[method]
        return int.from_bytes(hashlib.sha256(method.encode()).digest()[:4]) % PARTITIONS
    if module in MODULE_SHARDS:
        return MODULE_SHARDS[module]
    return hashlib.sha256(module.encode()).digest()[-1] % PARTITIONS


def select_partition(collected: list[str], shard: int, *, hosted: bool = False) -> list[str]:
    selected = [nodeid for nodeid in collected if partition(nodeid, hosted=hosted) == shard]
    if hosted and shard == 0:
        if {early_selector(nodeid) for nodeid in selected} != set(EARLY_SELECTION):
            raise ValueError("missing early publication test identity")
        selected.sort(key=lambda nodeid: EARLY_SELECTION.index(early_selector(nodeid)))
    return selected


def identifiers(value: object) -> list[str]:
    if not isinstance(value, list) or not 0 < len(value) <= 100_000:
        raise ValueError("invalid or empty test population")
    for nodeid in value:
        if (not isinstance(nodeid, str) or not 0 < len(nodeid) <= MAX_NODEID
                or any(ord(c) < 32 for c in nodeid)):
            raise ValueError("invalid test identifier")
        module = nodeid.split("::", 1)[0]
        path = PurePosixPath(module)
        if (not module.startswith("tests/") or not module.endswith(".py")
                or "\\" in module or ".." in path.parts or path.as_posix() != module):
            raise ValueError("invalid test module")
    if len(set(value)) != len(value):
        raise ValueError("duplicate test identifier")
    return value


def read_bounded(path: Path) -> bytes:
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as error:
        raise ValueError("evidence file cannot be safely opened") from error
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            raise ValueError("unsafe or oversized evidence file")
        content = stream.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise ValueError("oversized evidence file")
    return content


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    value: dict = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON field")
        value[key] = item
    return value


def validate_allocation(allocation: object, partitions: range, *, allow_methods: bool = False,
                        hosted: bool = False) -> dict[str, int]:
    if not isinstance(allocation, dict):
        raise ValueError("invalid shard allocation")
    entries = identifiers(list(allocation))
    for entry in entries:
        if "::" in entry:
            if (not allow_methods or "[" in entry or "]" in entry
                    or any(not part for part in entry.split("::"))
                    or entry.split("::", 1)[0] not in HOSTED_SPLIT_MODULES):
                raise ValueError("invalid shard allocation")
        elif allow_methods and entry in HOSTED_SPLIT_MODULES:
            raise ValueError("allocation overrides a split module")
        if hosted and early_selector(entry) in EARLY_SELECTION:
            raise ValueError("hosted allocation overrides an early selector")
    if (any(type(shard) is not int or shard not in partitions for shard in allocation.values())
            or set(allocation.values()) != set(partitions)):
        raise ValueError("invalid shard allocation")
    return allocation


def load_allocations() -> tuple[dict[str, int], dict[str, int]]:
    path = Path(__file__).with_name(Path(ALLOCATION).name)
    allocation = json.loads(read_bounded(path), object_pairs_hook=unique_object)
    if not isinstance(allocation, dict) or "hosted" not in allocation:
        raise ValueError("invalid shard allocation lanes")
    hosted = validate_allocation(allocation.pop("hosted"), range(1, HOSTED_PARTITIONS),
                                 allow_methods=True, hosted=True)
    baseline = validate_allocation(allocation, range(PARTITIONS), allow_methods=True, hosted=False)
    return baseline, hosted


MODULE_SHARDS, HOSTED_MODULE_SHARDS = load_allocations()


def check_identity(value: dict) -> None:
    if not isinstance(value, dict) or set(value) != IDENTITY_FIELDS:
        raise ValueError("invalid identity fields")
    patterns = {
        "repository": r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",
        "commit": r"[0-9a-f]{40}", "tree": r"[0-9a-f]{40}",
        "run_id": r"[1-9][0-9]{0,19}", "attempt": r"[1-9][0-9]{0,5}",
        "python_version": r"3\.14", "worktrunk_version": r"0\.(80|81|83)\.0",
    }
    for name, pattern in patterns.items():
        if not isinstance(value[name], str) or not re.fullmatch(pattern, value[name]):
            raise ValueError("invalid execution identity")
    authority = value["authority"]
    if (not isinstance(authority, dict) or set(authority) != set(AUTHORITIES)
            or any(not isinstance(v, str) or not re.fullmatch(r"[0-9a-f]{64}", v)
                   for v in authority.values())):
        raise ValueError("invalid source authority")


def execution_counts(receipt: dict, selected: list[str]) -> ExecutionCounts:
    reports = receipt["reports"]
    if not isinstance(reports, list) or len(reports) > 3 * len(selected):
        raise ValueError("invalid execution reports")
    phases: dict[str, dict[str, str]] = {nodeid: {} for nodeid in selected}
    for report in reports:
        if (not isinstance(report, dict) or set(report) != {"nodeid", "when", "outcome"}
                or not isinstance(report["nodeid"], str) or report["nodeid"] not in phases
                or report["when"] not in ("setup", "call", "teardown")
                or report["outcome"] not in ("passed", "skipped")):
            raise ValueError("failed or invalid test phase")
        node = phases[report["nodeid"]]
        if report["when"] in node:
            raise ValueError("duplicate test phase")
        node[report["when"]] = report["outcome"]
    skipped = set()
    for nodeid, node in phases.items():
        expected = {"setup", "teardown"} if node.get("setup") == "skipped" else {
            "setup", "call", "teardown",
        }
        if set(node) != expected:
            raise ValueError("incomplete test execution")
        if "skipped" in node.values():
            skipped.add(nodeid)
    children = receipt["subtests"]
    if not isinstance(children, list) or len(children) > MAX_SUBTESTS:
        raise ValueError("invalid subtest population")
    occurrences: dict[str, int] = {}
    junit_skips = {nodeid: sum(value == "skipped" for value in node.values())
                   for nodeid, node in phases.items()}
    children_passed = children_skipped = 0
    for child in children:
        if (not isinstance(child, dict) or set(child) != {"nodeid", "index", "outcome"}
                or not isinstance(child["nodeid"], str) or child["nodeid"] not in phases
                or type(child["index"]) is not int
                or child["index"] != occurrences.get(child["nodeid"], 0) + 1
                or child["outcome"] not in ("passed", "skipped")
                or phases[child["nodeid"]].get("setup") != "passed"):
            raise ValueError("failed or invalid subtest occurrence")
        nodeid = child["nodeid"]
        occurrences[nodeid] = child["index"]
        if child["outcome"] == "skipped":
            children_skipped += 1
            junit_skips[nodeid] += 1
        else:
            children_passed += 1
    junit_tests = (sum(node.get("call") == "passed" for node in phases.values())
                   + sum(junit_skips.values()) + children_passed)
    return ExecutionCounts(len(selected) - len(skipped), skipped, junit_skips, junit_tests,
                           children_passed, children_skipped)


def collection_skips(value: object) -> list[str]:
    if not isinstance(value, list) or len(value) > 100_000:
        raise ValueError("invalid collection reports")
    skipped = []
    for report in value:
        if (not isinstance(report, dict) or set(report) != {"nodeid", "outcome"}
                or report["outcome"] != "skipped"):
            raise ValueError("failed or invalid collection report")
        identifiers([report["nodeid"]])
        if "::" in report["nodeid"]:
            raise ValueError("unsupported skipped collector identity")
        skipped.append(report["nodeid"])
    if len(set(skipped)) != len(skipped):
        raise ValueError("duplicate collection skip")
    return skipped


def check_junit(path: Path, selected: list[str], skip_counts: dict[str, int],
                collectors: list[str], test_count: int) -> None:
    content = read_bounded(path)
    if b"<!DOCTYPE" in content.upper() or b"<!ENTITY" in content.upper():
        raise ValueError("unsafe JUnit declaration")
    try:
        tree = ET.fromstring(content)
    except ET.ParseError as error:
        raise ValueError("invalid JUnit") from error
    if tree.tag != "testsuites" or tree.findall(".//failure") or tree.findall(".//error"):
        raise ValueError("failed JUnit")
    suites = tree.findall("testsuite")
    if len(suites) != 1 or list(tree) != suites or suites[0].findall(".//testsuite"):
        raise ValueError("unexpected JUnit suite structure")
    expected_counts = {
        "tests": test_count + len(collectors),
        "skipped": sum(skip_counts.values()) + len(collectors), "errors": 0, "failures": 0,
    }
    for name, expected in expected_counts.items():
        value = suites[0].get(name)
        if (not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,5}", value)
                or int(value) != expected):
            raise ValueError("JUnit event counter mismatch")
    nodeids = []
    collector_ids = []
    for case in tree.findall(".//testcase"):
        properties = [p.get("value") for p in case.findall("./properties/property")
                      if p.get("name") == "ci_nodeid"]
        if not properties:
            # Pytest emits no user properties for module-level collection skips.
            # Their simple module paths have an explicit, unambiguous mapping.
            matches = [nodeid for nodeid in collectors
                       if case.get("classname") == ""
                       and case.get("name") == nodeid.replace("/", ".").removesuffix(".py")]
            skips = case.findall("skipped")
            if len(matches) != 1 or len(skips) != 1 or skips[0].get("message") != "collection skipped":
                raise ValueError("unidentified JUnit collection outcome")
            collector_ids.extend(matches)
            continue
        if len(properties) != 1 or not isinstance(properties[0], str):
            raise ValueError("JUnit lacks exact item identity")
        if len(case.findall("skipped")) != skip_counts.get(properties[0], 0):
            raise ValueError("JUnit skip outcome mismatch")
        nodeids.extend(properties)
    if len(nodeids) != len(selected) or set(nodeids) != set(selected):
        raise ValueError("JUnit population mismatch")
    if len(collector_ids) != len(collectors) or set(collector_ids) != set(collectors):
        raise ValueError("JUnit collection skip mismatch")


def same_execution(identity: dict, expected: dict) -> bool:
    """One run and source; the attempt may be earlier, as after a re-run of only the failed jobs."""
    try:
        check_identity(identity)
    except ValueError:
        return False
    return ({key: value for key, value in identity.items() if key != "attempt"}
            == {key: value for key, value in expected.items() if key != "attempt"}
            and int(identity["attempt"]) <= int(expected["attempt"]))


def read_plan(path: Path) -> dict:
    """Load a bounded CutoverExecutionPlan JSON object without duplicate keys."""
    value = json.loads(read_bounded(path), object_pairs_hook=unique_object)
    if not isinstance(value, dict):
        raise ValueError("invalid cutover execution plan")
    return value


def planned_shards(plan: object, *, hosted: bool) -> tuple[int, ...]:
    """Validate an executable CutoverExecutionPlan and return its hosted shard tuple."""
    if not isinstance(plan, dict) or set(plan) != PLAN_FIELDS:
        raise ValueError("invalid cutover execution plan")
    if (type(plan["schema_version"]) is not int or plan["schema_version"] != 1
            or plan["required_context"] != "test (3.14)"
            or type(plan["producer_app_id"]) is not int or plan["producer_app_id"] != 15368
            or not isinstance(plan["mode"], str) or plan["mode"] not in EXECUTABLE_PLAN_MODES
            or not isinstance(plan["reason"], str)
            or not re.fullmatch(r"[a-z][a-z0-9_]{0,127}", plan["reason"])
            or plan["hold_integration"] is not False):
        raise ValueError("non-executable or invalid cutover execution plan")
    digest = plan["decision_digest"]
    if digest is not None and (not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
        raise ValueError("invalid cutover execution plan")
    seen_checks: set[str] = set()
    for field in ("verified_checks", "uncovered_checks"):
        raw_checks = plan[field]
        if not isinstance(raw_checks, list):
            raise ValueError("invalid cutover execution plan")
        for item in raw_checks:
            if not isinstance(item, str) or not item or item != item.strip() or item in seen_checks:
                raise ValueError("invalid cutover execution plan")
            seen_checks.add(item)
    raw_shards = plan["hosted_shards_to_run"]
    if not isinstance(raw_shards, list):
        raise ValueError("invalid cutover execution plan")
    valid_range = range(HOSTED_PARTITIONS if hosted else PARTITIONS)
    shards: list[int] = []
    seen_shards: set[int] = set()
    for shard in raw_shards:
        if type(shard) is not int or shard not in valid_range or shard in seen_shards:
            raise ValueError("invalid cutover execution plan")
        seen_shards.add(shard)
        shards.append(shard)
    mode = plan["mode"]
    if mode == "verified_zero_execution" and shards:
        raise ValueError("verified zero-execution plan must name no shards")
    if mode in ("cold_hosted_full", "hosted_dagger_full") and seen_shards != set(valid_range):
        raise ValueError("full execution plan must cover every shard")
    if mode == "selective_hosted_uncovered" and not shards:
        raise ValueError("selective plan must name at least one shard")
    return tuple(shards)


def verify(root: Path, expected: dict, workers_result: str | None, *, hosted: bool = False,
           plan: dict | Path | None = None) -> dict:
    """Fail closed on native job failures or incomplete/unrelated evidence."""
    check_identity(expected)
    loaded_plan = read_plan(plan) if isinstance(plan, Path) else plan
    total_partitions = HOSTED_PARTITIONS if hosted else PARTITIONS
    if loaded_plan is None:
        shards: range | tuple[int, ...] = range(total_partitions)
        if workers_result != "success":
            raise ValueError("native worker jobs did not all succeed")
    else:
        shards = planned_shards(loaded_plan, hosted=hosted)
        if shards:
            if workers_result != "success":
                raise ValueError("native worker jobs did not all succeed")
        elif workers_result not in ("success", "skipped"):
            raise ValueError("native worker jobs did not all succeed")
    names = {f"pytest-{expected['python_version']}-{expected['worktrunk_version']}-{s}"
             for s in shards}
    if loaded_plan is not None and not shards and not root.is_symlink() and not root.exists():
        return {"selected": 0, "passed": 0, "skipped": 0, "collection_skipped": 0,
                "subtests_passed": 0, "subtests_skipped": 0}
    if root.is_symlink() or not root.is_dir() or {p.name for p in root.iterdir()} != names:
        raise ValueError("missing or unexpected partition evidence")
    universe = None
    full_runtime = None
    skipped_collectors = None
    covered: set[str] = set()
    passed = skipped = subtests_passed = subtests_skipped = 0
    for shard in shards:
        directory = root / f"pytest-{expected['python_version']}-{expected['worktrunk_version']}-{shard}"
        if (directory.is_symlink() or not directory.is_dir()
                or {p.name for p in directory.iterdir()} != {"manifest.json", "junit.xml"}):
            raise ValueError("unsafe or unexpected partition files")
        receipt = json.loads(read_bounded(directory / "manifest.json"), object_pairs_hook=unique_object)
        if (not isinstance(receipt, dict) or set(receipt) != RECEIPT_FIELDS
                or type(receipt["schema_version"]) is not int or receipt["schema_version"] != 2
                or type(receipt["shard"]) is not int or receipt["shard"] != shard
                or not same_execution(receipt["identity"], expected)
                or receipt["collection_complete"] is not True
                or type(receipt["exit_code"]) is not int or receipt["exit_code"] != 0
                or not isinstance(receipt["python_full"], str)
                or not re.fullmatch(re.escape(expected["python_version"]) + r"\.[0-9]+", receipt["python_full"])):
            raise ValueError("stale, nonterminal or invalid partition receipt")
        collectors = collection_skips(receipt["collection_reports"])
        if full_runtime is None:
            full_runtime = receipt["python_full"]
            skipped_collectors = collectors
        if receipt["python_full"] != full_runtime or collectors != skipped_collectors:
            raise ValueError("workers disagree about runtime or collection outcomes")
        collected = identifiers(receipt["collected"])
        selected = identifiers(receipt["selected"])
        if universe is None:
            universe = collected
        if collected != universe:
            raise ValueError("workers disagree about full collection")
        if selected != select_partition(collected, shard, hosted=hosted):
            raise ValueError("partition assignment mismatch")
        if covered.intersection(selected):
            raise ValueError("overlapping partition execution")
        covered.update(selected)
        counts = execution_counts(receipt, selected)
        if hosted and shard == 0 and selected != [
                item["nodeid"] for item in receipt["reports"] if item["when"] == "setup"]:
            raise ValueError("early publication execution order mismatch")
        if set(collectors).intersection(node.split("::", 1)[0] for node in collected):
            raise ValueError("skipped collector also contains executable items")
        check_junit(directory / "junit.xml", selected, counts.junit_skips, collectors,
                    counts.junit_tests)
        passed += counts.passed
        skipped += len(counts.skipped)
        subtests_passed += counts.subtests_passed
        subtests_skipped += counts.subtests_skipped
    if (loaded_plan is None or len(shards) == total_partitions) and covered != set(universe or []):
        raise ValueError("incomplete full-suite coverage")
    return {"selected": len(covered), "passed": passed, "skipped": skipped,
            "collection_skipped": len(skipped_collectors or []),
            "subtests_passed": subtests_passed, "subtests_skipped": subtests_skipped}


class PartitionPlugin:
    def __init__(self, shard: int, modules: set[str], *, hosted: bool = False):
        self.shard = shard
        self.modules = modules
        self.hosted = hosted
        self.visited: set[str] = set()
        self.collection_reports: list[dict[str, str]] = []
        self.collected: list[str] = []
        self.selected: list[str] = []
        self.reports: list[dict[str, str]] = []
        self.subtests: list[dict[str, str | int]] = []
        self.subtest_counts: dict[str, int] = {}
        self.complete = False

    def pytest_configure(self, config):
        selectors = ("keyword", "markexpr", "deselect", "ignore", "ignore_glob",
                     "collectonly", "lf", "ff", "stepwise", "stepwise_skip", "pyargs")
        if (config.args != ["tests"] or config.getini("python_files") != ["test_*.py", "*_test.py"]
                or any(getattr(config.option, key, None) for key in selectors)):
            raise pytest.UsageError("full-suite invocation must not select or exclude tests")

    def pytest_collectreport(self, report):
        if report.nodeid in self.modules:
            self.visited.add(report.nodeid)
        if not report.passed:
            self.collection_reports.append({"nodeid": report.nodeid, "outcome": report.outcome})

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_collection_modifyitems(self, config, items):
        self.collected = identifiers([item.nodeid for item in items])
        outcome = yield
        outcome.get_result()
        if [item.nodeid for item in items] != self.collected:
            raise pytest.UsageError("full-suite collection was filtered or rewritten")
        if not {node.split("::", 1)[0] for node in self.collected}.issubset(self.modules):
            raise pytest.UsageError("collected test module is outside the source inventory")
        self.selected = select_partition(self.collected, self.shard, hosted=self.hosted)
        identifiers(self.selected)
        by_id = {item.nodeid: item for item in items}
        selected_ids = set(self.selected)
        for item in items:
            if any(name == "ci_nodeid" for name, _ in item.user_properties):
                raise pytest.UsageError("reserved CI item identity already exists")
            item.user_properties.append(("ci_nodeid", item.nodeid))
        items[:] = [by_id[nodeid] for nodeid in self.selected]
        config.hook.pytest_deselected(items=[item for nodeid, item in by_id.items()
                                             if nodeid not in selected_ids])

    def pytest_fixture_setup(self, fixturedef, request):
        owner = fixturedef.baseid.split("::", 1)[0]
        if fixturedef.scope != "function" and owner in HOSTED_SPLIT_MODULES:
            # Pytest registers a class fixture even for unittest's no-op hooks.
            cls = request.cls
            if (fixturedef.func.__module__ == "_pytest.unittest"
                    and fixturedef.argname.startswith("_unittest_setUpClass_fixture_")
                    and cls is not None
                    and all(getattr(getattr(cls, name), "__func__", None)
                            is getattr(TestCase, name).__func__
                            for name in ("setUpClass", "tearDownClass"))):
                return
            raise pytest.UsageError("shared fixture requires keeping the split module together")

    def pytest_collection_finish(self, session):
        if self.visited != self.modules or [item.nodeid for item in session.items] != self.selected:
            raise pytest.UsageError("partition changed after selection")
        self.complete = True

    def pytest_runtest_logreport(self, report):
        if isinstance(report, pytest.SubtestReport):
            if report.when != "call" or len(self.subtests) >= MAX_SUBTESTS:
                raise pytest.UsageError("invalid or oversized native subtest population")
            index = self.subtest_counts.get(report.nodeid, 0) + 1
            self.subtest_counts[report.nodeid] = index
            self.subtests.append({"nodeid": report.nodeid, "index": index,
                                  "outcome": report.outcome})
            return
        self.reports.append({"nodeid": report.nodeid, "when": report.when, "outcome": report.outcome})


def checkout_identity(args: argparse.Namespace) -> dict:
    def git(*arguments):
        return subprocess.check_output(["git", *arguments], text=True, timeout=30).strip()

    value = {name: getattr(args, name) for name in IDENTITY_FIELDS - {"tree", "authority"}}
    value["tree"] = git("rev-parse", "HEAD^{tree}")
    value["authority"] = {p: hashlib.sha256(read_bounded(Path(p))).hexdigest() for p in AUTHORITIES}
    check_identity(value)
    if git("rev-parse", "HEAD") != value["commit"]:
        raise ValueError("checkout does not match workflow source")
    subprocess.run(["git", "diff", "--exit-code", "--quiet", "HEAD", "--"],
                   check=True, timeout=30)
    return value


def canonical(value: object) -> bytes:
    """The one encoding a snapshot manifest is trusted in."""
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def snapshot_path(value: object) -> str:
    if (not isinstance(value, str) or not 0 < len(value) <= 4096
            or "\\" in value or "\0" in value or any(ord(c) < 32 for c in value)):
        raise ValueError("invalid snapshot path")
    path = PurePosixPath(value)
    if path.is_absolute() or path.as_posix() != value or {"..", "."} & set(path.parts):
        raise ValueError("invalid snapshot path")
    return value


def check_snapshot(value: object) -> None:
    oid = r"[0-9a-f]{40}"
    if (not isinstance(value, dict) or set(value) != SNAPSHOT_FIELDS
            or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or not isinstance(value["repository"], str)
            or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", value["repository"])
            or any(not isinstance(value[key], str) or not re.fullmatch(oid, value[key])
                   for key in ("commit", "tree"))
            or not isinstance(value["parents"], list) or len(value["parents"]) > 64
            or any(not isinstance(parent, str) or not re.fullmatch(oid, parent)
                   or parent == value["commit"] for parent in value["parents"])
            or len(set(value["parents"])) != len(value["parents"])):
        raise ValueError("invalid snapshot manifest")
    for key in ("base", "base_tree"):
        if value[key] is not None and (not isinstance(value[key], str) or not re.fullmatch(oid, value[key])):
            raise ValueError("invalid snapshot manifest")
    if (value["base"] is None) != (value["base_tree"] is None):
        raise ValueError("invalid snapshot manifest")
    files = value["files"]
    if not isinstance(files, list) or not 0 < len(files) <= MAX_FILES:
        raise ValueError("invalid snapshot inventory")
    for entry in files:
        if (not isinstance(entry, dict) or set(entry) != ENTRY_FIELDS
                or entry["mode"] not in SNAPSHOT_MODES
                or type(entry["size"]) is not int or not 0 <= entry["size"] <= MAX_BYTES
                or not isinstance(entry["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])):
            raise ValueError("invalid snapshot inventory")
        snapshot_path(entry["path"])
    paths = [entry["path"] for entry in files]
    if paths != sorted(set(paths)):
        raise ValueError("snapshot inventory is not ordered and unique")


def read_snapshot(path: Path, expected_sha256: object) -> dict:
    """Load a manifest only in its canonical encoding and under the caller's digest."""
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("a trusted snapshot digest is required")
    raw = read_bounded(path)
    value = json.loads(raw, object_pairs_hook=unique_object)
    check_snapshot(value)
    if canonical(value) != raw or hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("snapshot is not the canonical manifest the caller digested")
    return value


def source_files(source: Path) -> set[str]:
    """Every regular file below the source root; links and special files refuse."""
    found: set[str] = set()
    pending = [source]
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                if entry.is_symlink():
                    raise ValueError("source contains a link")
                if entry.is_dir(follow_symlinks=False):
                    pending.append(Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    found.add(Path(entry.path).relative_to(source).as_posix())
                else:
                    raise ValueError("source contains a special file")
    return found


def verify_source(source: Path, snapshot: dict, *, final: bool) -> None:
    """Prove the source tree is exactly the committed tree, before and after a run."""
    present = source_files(source)
    expected = {entry["path"]: entry for entry in snapshot["files"]}
    if not expected.keys() <= present:
        raise ValueError("source lacks a snapshot file")
    if not final and present != expected.keys():
        raise ValueError("source holds files outside the snapshot")
    changed = "source identity changed during execution"
    for name, entry in expected.items():
        path = source / name
        details = path.lstat()
        if not stat.S_ISREG(details.st_mode) or details.st_size != entry["size"]:
            raise ValueError(changed if final else "snapshot file differs")
        if bool(details.st_mode & 0o111) is not SNAPSHOT_MODES[entry["mode"]]:
            raise ValueError(changed if final else "snapshot file mode differs")
        if hashlib.sha256(read_bounded(path)).hexdigest() != entry["sha256"]:
            raise ValueError(changed if final else "snapshot file differs")
    for name in present - expected.keys():
        if not (set(PurePosixPath(name).parts[:-1]) & GENERATED_DIRECTORIES or name.endswith(".pyc")):
            raise ValueError(changed)


def snapshot_identity(args: argparse.Namespace, snapshot: dict) -> dict:
    by_path = {entry["path"]: entry for entry in snapshot["files"]}
    value = {name: getattr(args, name) for name in IDENTITY_FIELDS - {"tree", "authority"}}
    value["tree"] = snapshot["tree"]
    value["authority"] = {path: by_path[path]["sha256"] for path in AUTHORITIES if path in by_path}
    check_identity(value)
    if value["repository"] != snapshot["repository"] or value["commit"] != snapshot["commit"]:
        raise ValueError("snapshot is not the requested source")
    return value


def snapshot_modules(snapshot: dict) -> set[str]:
    return {entry["path"] for entry in snapshot["files"]
            if entry["path"].startswith("tests/") and any(
                fnmatch.fnmatchcase(PurePosixPath(entry["path"]).name, pattern)
                for pattern in ("test_*.py", "*_test.py"))}


def committed_paths(root: Path) -> list[str]:
    """Paths of the tested commit's tree, sorted, wherever a test asks what is committed.

    A Git checkout lists its index. A staged tree has no Git checkout, so the same
    question is answered by the verified snapshot manifest, named with its trusted
    digest; the tree must still match it, and framework caches are not inputs.
    """
    root = Path(root)
    manifest = os.environ.get("CI_SNAPSHOT_MANIFEST")
    if manifest is None:
        tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=root, timeout=30)
        return sorted(os.fsdecode(name) for name in tracked.split(b"\0") if name)
    snapshot = read_snapshot(Path(manifest), os.environ.get("CI_SNAPSHOT_SHA256"))
    verify_source(root.resolve(strict=True), snapshot, final=True)
    return [entry["path"] for entry in snapshot["files"]]


def export_snapshot(repository: str, commit: str, base: str | None, output: Path) -> dict:
    """Write the committed tree and its manifest from Git objects; never read the worktree."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("invalid repository identity")

    def git(*arguments: str) -> bytes:
        result = subprocess.run(["git", *arguments], capture_output=True, timeout=120)
        if result.returncode:
            raise ValueError("Git object is unavailable")
        return result.stdout

    def resolve(revision: str | None, kind: str) -> str:
        if revision is None:
            return ""
        value = git("rev-parse", "--verify", "--end-of-options", f"{revision}^{{{kind}}}").decode().strip()
        if not re.fullmatch(r"[0-9a-f]{40}", value):
            raise ValueError("Git object is unavailable")
        return value

    commit = resolve(commit, "commit")
    tree = resolve(commit, "tree")
    parents = git("rev-list", "--parents", "-n", "1", commit).decode().split()[1:]
    base_commit = resolve(base, "commit")
    base_tree = resolve(base_commit or None, "tree")
    files, objects = [], []
    for record in git("ls-tree", "-r", "-z", "--full-tree", commit).split(b"\0"):
        if not record:
            continue
        meta, _, raw = record.partition(b"\t")
        fields = meta.split(b" ")
        try:
            path = snapshot_path(raw.decode("utf-8"))
        except UnicodeDecodeError:
            raise ValueError("unsupported Git entry") from None
        if len(fields) != 3 or fields[1] != b"blob" or os.fsdecode(fields[0]) not in SNAPSHOT_MODES:
            raise ValueError("unsupported Git entry")
        files.append({"path": path, "mode": os.fsdecode(fields[0]), "size": 0, "sha256": ""})
        objects.append(os.fsdecode(fields[2]))
    paths = [entry["path"] for entry in files]
    if not 0 < len(files) <= MAX_FILES or paths != sorted(set(paths)):
        raise ValueError("snapshot inventory is not ordered and unique")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("snapshot output already exists")
    source = output / "source"
    source.mkdir(parents=True)
    process = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    stdin, stdout = process.stdin, process.stdout
    if stdin is None or stdout is None:
        raise ValueError("Git object is unavailable")
    try:
        for entry, name in zip(files, objects):
            stdin.write((name + "\n").encode("ascii"))
            stdin.flush()
            header = stdout.readline().split()
            if len(header) != 3 or header[1] != b"blob":
                raise ValueError("Git object is unavailable")
            size = int(header[2])
            if size > MAX_BYTES:
                raise ValueError("snapshot file exceeds evidence budget")
            data = stdout.read(size)
            if len(data) != size or stdout.read(1) != b"\n":
                raise ValueError("Git object is unavailable")
            target = source / entry["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "xb") as stream:
                stream.write(data)
            target.chmod(0o755 if SNAPSHOT_MODES[entry["mode"]] else 0o644)
            entry.update(size=size, sha256=hashlib.sha256(data).hexdigest())
        stdin.close()
        if process.wait(timeout=60):
            raise ValueError("Git object is unavailable")
    finally:
        for stream in (process.stdin, process.stdout):
            if stream is not None and not stream.closed:
                stream.close()
        if process.poll() is None:
            process.kill()
            process.wait()
    payload = canonical({"schema_version": 1, "repository": repository, "commit": commit, "tree": tree,
                         "parents": parents, "base": base_commit or None, "base_tree": base_tree or None,
                         "files": files})
    (output / "snapshot.json").write_bytes(payload)
    return {"snapshot": str((output / "snapshot.json").resolve()),
            "snapshot_sha256": hashlib.sha256(payload).hexdigest(), "commit": commit, "tree": tree,
            "parents": parents, "files": len(files)}


def write_snapshot(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="ci_shard.py snapshot", description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--base")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = export_snapshot(args.repository, args.commit, args.base, args.output)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"CI snapshot rejected: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


def run(args: argparse.Namespace, identity: dict, snapshot: dict | None = None) -> int:
    if f"{sys.version_info.major}.{sys.version_info.minor}" != args.python_version:
        raise ValueError("actual Python runtime differs from selected lane")
    version = subprocess.check_output(["wt", "--version"], text=True, timeout=30).strip()
    if version != f"wt v{args.worktrunk_version}":
        raise ValueError("actual Worktrunk differs from selected lane")
    if os.environ.get("PYTEST_ADDOPTS") or os.environ.get("PYTEST_PLUGINS"):
        raise ValueError("ambient pytest selection/plugins are forbidden")
    args.output.mkdir(parents=True, exist_ok=False)
    if snapshot is None:
        tracked = subprocess.check_output(["git", "ls-files", "-z", "--", "tests"], timeout=30)
        modules = {os.fsdecode(p) for p in tracked.split(b"\0") if p and any(
            fnmatch.fnmatchcase(Path(os.fsdecode(p)).name, pattern)
            for pattern in ("test_*.py", "*_test.py")
        )}
    else:
        modules = snapshot_modules(snapshot)
    if not modules:
        raise ValueError("tracked full-suite module inventory is empty")
    plugin = PartitionPlugin(args.shard, modules, hosted=args.hosted)
    result = int(pytest.main([
        "--maxfail=1", "--durations=25", "-ra", f"--junitxml={args.output / 'junit.xml'}",
    ], plugins=[plugin]))
    if snapshot is None:
        if checkout_identity(args) != identity:
            raise ValueError("source identity changed during execution")
    else:
        verify_source(args.source, snapshot, final=True)
    receipt = {
        "schema_version": 2, "identity": identity, "shard": args.shard,
        "collected": plugin.collected, "selected": plugin.selected, "reports": plugin.reports,
        "collection_complete": plugin.complete, "exit_code": result,
        "collection_reports": plugin.collection_reports,
        "subtests": plugin.subtests,
        "python_full": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
    }
    payload = json.dumps(receipt, sort_keys=True).encode()
    if len(payload) > MAX_BYTES:
        raise ValueError("partition receipt exceeds evidence budget")
    (args.output / "manifest.json").write_bytes(payload + b"\n")
    return result


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] == "snapshot":
        return write_snapshot(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("run", "verify"))
    parser.add_argument("--python-version", required=True)
    parser.add_argument("--worktrunk-version", required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shard", type=int)
    parser.add_argument("--hosted", action="store_true", help="use the GitHub Actions allocation")
    parser.add_argument("--workers-result")
    parser.add_argument("--plan", type=Path, help="CutoverExecutionPlan JSON path for planned coverage")
    # A snapshot replaces every Git read: identity, tracked inventory and both rechecks.
    parser.add_argument("--snapshot", type=Path, help="canonical manifest of the committed tree")
    parser.add_argument("--snapshot-sha256", help="digest of that manifest from the trusted caller")
    parser.add_argument("--source", type=Path, help="exported tree to test (default: working directory)")
    args = parser.parse_args(argv)
    try:
        snapshot = None
        if args.snapshot is not None:
            if args.snapshot_sha256 is None:
                raise ValueError("--snapshot-sha256 is required with --snapshot")
            snapshot = read_snapshot(args.snapshot, args.snapshot_sha256)
            args.source = Path(args.source or ".").absolute()
            if args.source.is_symlink() or not args.source.is_dir():
                raise ValueError("snapshot source is not a directory")
            args.source = args.source.resolve(strict=True)
            if Path(args.output).absolute().is_relative_to(args.source):
                raise ValueError("evidence output must be outside the snapshot source")
            identity = snapshot_identity(args, snapshot)
        elif args.source is not None or args.snapshot_sha256 is not None:
            raise ValueError("--source and --snapshot-sha256 require --snapshot")
        else:
            identity = checkout_identity(args)
        if args.mode == "run":
            if (args.shard not in range(HOSTED_PARTITIONS if args.hosted else PARTITIONS)
                    or args.workers_result is not None or args.plan is not None):
                raise ValueError("run requires one partition in the selected lane and no aggregate result or plan")
            return run(args, identity, snapshot)
        if args.shard is not None:
            raise ValueError("verify does not select a partition")
        print(json.dumps(verify(args.output, identity, args.workers_result, hosted=args.hosted, plan=args.plan),
                         sort_keys=True))
        return 0
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"CI evidence rejected: {type(error).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
