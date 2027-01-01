from dataclasses import replace
from datetime import date
from pathlib import Path
import runpy
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "private_dot_config/dotfiles-ai"))


@pytest.fixture
def index():
    from engineering_ticket_upkeep.github_status_index import IndexRow, render_status_index

    rows = (
        IndexRow(450, "Tracker | rollout", "Active", "Inventory pending", "Review tracker", (555,)),
        IndexRow(451, "Recovery", "Closed", "Resolved", "None"),
        IndexRow(452, "Shared landing", "Parked", "Wait for tracker", "Review scope"),
        IndexRow(453, "CI reuse", "Parked", "Wait for tracker", "Review evidence"),
        IndexRow(454, "Worker overlap", "Blocked", "Owner review", "Review capacity"),
        IndexRow("remaining-work", "Uncovered group", "Parked", "Wait for tracker", "Review group"),
    )
    authority = runpy.run_path(str(ROOT / "dot_local/bin/executable_dbsctrctl"))
    patterns = authority["publication_identifier_patterns"]()

    def render(entries=rows, **options):
        return render_status_index(date(2026, 12, 31), entries, publication_patterns=patterns, **options)

    return rows, render, patterns


def test_status_index_is_deterministic_and_preserves_closed_issue(index):
    rows, render, _ = index
    comment = render()
    assert comment == render(tuple(reversed(rows)))
    assert "2026-12-31" in comment
    assert "[#451](https://github.com/Saltiola7/dotfiles-ai/issues/451) | Recovery | Closed" in comment
    assert "https://github.com/Saltiola7/dotfiles-ai/pull/555" in comment
    assert "Tracker &#124; rollout" in comment
    assert comment.count("status-index-sha256:") == 1
    assert comment.splitlines()[-1] != render((*rows[:-1], replace(rows[-1], title="Changed"))).splitlines()[-1]


def test_status_index_refuses_bad_scope_and_publication_input(index):
    rows, render, patterns = index
    for change in ({"reference": 439}, {"reference": 450}, {"status": "Active"},
                   {"note": "/home/example/private"}, {"note": "look at `ses_example`"},
                   {"note": "https://private.example.invalid/"}, {"note": "two\nlines"},
                   {"note": patterns[0][0]}, {"note": patterns[1][0].upper()}):
        with pytest.raises(ValueError):
            render((*rows[:-1], replace(rows[-1], **change)))
    with pytest.raises(ValueError):
        render((replace(rows[0], status="Parked"), *rows[1:]))
    with pytest.raises(ValueError):
        render((rows[0], replace(rows[1], status="Parked"), *rows[2:]))
    with pytest.raises(ValueError):
        render(replace_description=True)
    assert render((*rows[:-1], replace(rows[-1], status="Active")), max_active=2)
