"""Offline declaration and Discovery binding with synthetic identities."""

from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_dot_config/dotfiles-ai"))
from engineering_ticket_upkeep.declaration import (
    Binding, Destination, DiscoveryApproval, Repository, VerifiedTarget, WorkScope,
    bind_approval, load_declaration,
)


REFERENCE = "The DBSCTR tracker declaration is [dbsctr-tracker.toml](dbsctr-tracker.toml).\n"


@pytest.mark.parametrize(("role", "system"), [
    ("linux_workstation", "omarchy"), ("remote_user_environment", "rhel"),
])
def test_repository_tracker_files_stay_out_of_home(tmp_path, role, system):
    root = Path(__file__).resolve().parents[1]
    for name in (".chezmoiignore", ".chezmoidata.toml", "AGENTS.md", "dbsctr-tracker.toml", "README.md"):
        shutil.copy(root / name, tmp_path / name)
    shutil.copytree(root / ".chezmoitemplates", tmp_path / ".chezmoitemplates")
    (tmp_path / "dot_visible").touch()
    data = tomllib.loads((root / ".chezmoidata.toml").read_text())
    data["chezmoi"] = {"os": "linux", "arch": "amd64", "osRelease": {"id": system}}
    data["dotfiles_ai"][role]["enabled"] = True
    managed = subprocess.check_output([
        "chezmoi", "-S", str(tmp_path), "--config", "/dev/null", "--config-format", "toml",
        "--override-data", json.dumps(data), "managed",
    ], text=True).splitlines()
    assert ".visible" in managed
    assert not {"AGENTS.md", "dbsctr-tracker.toml"}.intersection(managed)
    declaration = load_declaration(root)
    assert declaration.capabilities == {"issues"}
    assert declaration.managed_fields == (("description", "full"),)


SOURCE = Repository("github", "https://source.example.invalid", "synthetic/consumer")
JIRA = Destination("jira", "https://jira.example.invalid", project_id="10001")
ISSUES = VerifiedTarget("issues", JIRA)
PLANNING = VerifiedTarget("planning", replace(JIRA, board_id="20001"))
WORK = WorkScope("synthetic/work", "issues", frozenset({"description"}), "FAKE-1", True)

JIRA_DECLARATION = """
schema_version = 1
[repository]
provider = "github"
origin = "https://source.example.invalid"
repository = "synthetic/consumer"
[tracker]
provider = "jira"
origin = "https://jira.example.invalid"
project_id = "10001"
board_id = "20001"
[capabilities]
issues = true
planning = true
[managed_fields]
description = "full"
sprint = "customfield_10020"
[planning]
max_points_per_contributor_per_sprint = 8
[fallback]
path = "docs/tracker-pending"
"""


def write(root, text=JIRA_DECLARATION, reference=REFERENCE):
    (root / "AGENTS.md").write_text(reference)
    (root / "dbsctr-tracker.toml").write_text(text)
    return root


@pytest.fixture
def approved(tmp_path):
    root = write(tmp_path)
    return root, DiscoveryApproval(load_declaration(root), (WORK,))


def test_default_off_even_if_configuration_would_be_valid(approved):
    root, approval = approved
    assert bind_approval(root, SOURCE, (ISSUES,), approval, WORK) == Binding(reason="disabled")


def test_unchanged_approval_survives_replay_and_base_move(approved):
    root, approval = approved

    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
            cwd=root, text=True,
            env={key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
        ).strip()

    git("init", "-q")
    git("add", "AGENTS.md", "dbsctr-tracker.toml")
    git("commit", "-qm", "synthetic base")
    before = git("rev-parse", "HEAD")
    assert bind_approval(root, SOURCE, (ISSUES,), approval, WORK, enabled=True) == Binding(
        approval.declaration
    )
    write(root, "# equivalent declaration after base moves\n" + JIRA_DECLARATION)
    git("add", "dbsctr-tracker.toml")
    git("commit", "-qm", "synthetic base moves")
    assert git("rev-parse", "HEAD") != before
    for _ in range(2):
        assert bind_approval(root, SOURCE, (ISSUES,), approval, WORK, enabled=True) == Binding(
            approval.declaration
        )


@pytest.mark.parametrize("variant", [
    (), (ISSUES, ISSUES),
    (VerifiedTarget("issues", replace(JIRA, project_id="10002")),),
    (VerifiedTarget("issues", replace(JIRA, origin="https://other.example.invalid")),),
    (VerifiedTarget("issues", Destination("github", JIRA.origin, "synthetic/consumer")),),
])
def test_missing_ambiguous_or_wrong_target_fails_closed(approved, variant):
    root, approval = approved
    decision = bind_approval(root, SOURCE, variant, approval, WORK, enabled=True)
    assert decision == Binding(reason="missing_ambiguous_or_mismatched_target")


def test_issue_and_board_verification_are_independent(approved):
    root, approval = approved
    planning = WorkScope(
        WORK.work_id, "planning", frozenset({"sprint"}), WORK.issue_key,
        planning_values=(("sprint", "synthetic-sprint"),),
    )
    approval = replace(approval, scope=(WORK, planning))
    assert bind_approval(root, SOURCE, (ISSUES,), approval, WORK, enabled=True).declaration
    assert not bind_approval(root, SOURCE, (ISSUES,), approval, planning, enabled=True).declaration
    assert bind_approval(root, SOURCE, (ISSUES, PLANNING), approval, planning, enabled=True).declaration
    changed = replace(planning, planning_values=(("sprint", "unapproved-sprint"),))
    assert bind_approval(root, SOURCE, (ISSUES, PLANNING), approval, changed, enabled=True).reason == "scope_mismatch"


@pytest.mark.parametrize("repo", [
    replace(SOURCE, repository="different/consumer"),
    replace(SOURCE, provider="forgejo"),
    replace(SOURCE, origin="https://different.example.invalid"),
])
def test_source_repository_identity_must_match(approved, repo):
    root, approval = approved
    assert bind_approval(root, repo, (ISSUES,), approval, WORK, enabled=True) == Binding(
        reason="repository_mismatch"
    )


@pytest.mark.parametrize("request_scope", [
    replace(WORK, work_id="other/work"),
    replace(WORK, fields=frozenset({"sprint"})),
    replace(WORK, fields=frozenset({"status"})),
    replace(WORK, issue_key="FAKE-2"),
    replace(WORK, full_description=False),
])
def test_work_identity_fields_and_existing_issue_binding(approved, request_scope):
    root, approval = approved
    assert bind_approval(root, SOURCE, (ISSUES,), approval, request_scope, enabled=True) == Binding(
        reason="scope_mismatch"
    )


def test_missing_or_conflicting_approval(approved):
    root, approval = approved
    assert bind_approval(root, SOURCE, (ISSUES,), None, WORK, enabled=True).reason == "approval_mismatch"
    duplicate = replace(approval, scope=(WORK, WORK))
    assert bind_approval(root, SOURCE, (ISSUES,), duplicate, WORK, enabled=True).reason == "scope_mismatch"
    write(root, JIRA_DECLARATION.replace("customfield_10020", "customfield_10021"))
    assert bind_approval(root, SOURCE, (ISSUES,), approval, WORK, enabled=True).reason == "approval_mismatch"


@pytest.mark.parametrize(("text", "reference"), [
    (JIRA_DECLARATION.replace("schema_version = 1", "schema_version = true"), REFERENCE),
    (JIRA_DECLARATION.replace('project_id = "10001"', ""), REFERENCE),
    (JIRA_DECLARATION.replace('board_id = "20001"', ""), REFERENCE),
    (JIRA_DECLARATION.replace('description = "full"', 'description = "section"'), REFERENCE),
    (JIRA_DECLARATION.replace('path = "docs/tracker-pending"', 'path = "../outside"'), REFERENCE),
    (JIRA_DECLARATION.replace("= 8", "= 9"), REFERENCE),
    (JIRA_DECLARATION.replace("https://jira", "https://user@jira"), REFERENCE),
    (JIRA_DECLARATION + '\n[approval]\nauthorized = true\n', REFERENCE),
    (JIRA_DECLARATION, REFERENCE * 2),
    (JIRA_DECLARATION, REFERENCE.replace("dbsctr-tracker.toml)", "../dbsctr-tracker.toml)")),
    (JIRA_DECLARATION, ""),
])
def test_invalid_or_ambiguous_declaration_never_binds(approved, text, reference):
    root, approval = approved
    write(root, text, reference)
    assert bind_approval(root, SOURCE, (ISSUES,), approval, WORK, enabled=True).declaration is None


def test_missing_or_symlinked_declaration_never_binds(approved):
    root, approval = approved
    path = root / "dbsctr-tracker.toml"
    path.rename(root / "alternate.toml")
    assert not bind_approval(root, SOURCE, (ISSUES,), approval, WORK, enabled=True).declaration
    path.symlink_to("alternate.toml")
    assert not bind_approval(root, SOURCE, (ISSUES,), approval, WORK, enabled=True).declaration


@pytest.mark.parametrize("provider", ["github", "forgejo"])
def test_forge_repository_is_part_of_the_destination(approved, provider):
    root, _ = approved
    text = JIRA_DECLARATION.split("[planning]")[0].replace(
        'provider = "jira"', f'provider = "{provider}"'
    ).replace('project_id = "10001"\nboard_id = "20001"', 'repository = "synthetic/work"').replace(
        "planning = true", "planning = false"
    ).replace('sprint = "customfield_10020"\n', '')
    declaration = load_declaration(write(root, text))
    target = VerifiedTarget("issues", declaration.destination)
    approval = DiscoveryApproval(declaration, (WORK,))
    assert bind_approval(root, SOURCE, (target,), approval, WORK, enabled=True).declaration
    wrong = replace(target, destination=replace(target.destination, repository="synthetic/other"))
    assert not bind_approval(root, SOURCE, (wrong,), approval, WORK, enabled=True).declaration
