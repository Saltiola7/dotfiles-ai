import importlib.util
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("audit_dependency_lanes", HERE / "audit-dependency-lanes.py")
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


class DependencyLaneTests(unittest.TestCase):
    def test_declared_workflow_remains_reviewable(self):
        self.assertFalse(any("UNREVIEWED" in finding
                             for finding in audit.audit(HERE.parents[1])))

    def test_event_axis_resolves_weekly_runtime_without_mixing_profiles(self):
        axis = """${{ fromJSON((github.event_name == 'schedule' || github.event_name == 'workflow_dispatch') && '["3.12", "3.14"]' || '["3.14"]') }}"""
        self.assertEqual(audit.axis_values(axis, "pull_request"), ["3.14"])
        self.assertEqual(audit.axis_values(axis, "schedule"), ["3.12", "3.14"])

    def test_pin_combinations_cannot_hide_behind_shards(self):
        rows = audit.matrix_rows({"lib": ["1.0", "2.0"], "shard": [0, 1]}, "push")
        self.assertEqual(audit.duplicate_profiles(rows, ["lib"], ["shard"], []), [
            ((), [(("lib", "1.0"),), (("lib", "2.0"),)]),
        ])

    def test_shards_do_not_create_duplicate_lanes(self):
        rows = audit.matrix_rows({"lib": ["2.0"], "shard": [0, 1, 2, 3]}, "push")
        self.assertEqual(audit.duplicate_profiles(rows, ["lib"], ["shard"], []), [])

    def test_pins_on_distinct_platforms_or_runtime_profiles_are_separate(self):
        rows = [
            {"os": "linux", "runtime": "3.13", "lib": "1.0"},
            {"os": "linux", "runtime": "3.14", "lib": "2.0"},
            {"os": "mac", "runtime": "3.14", "lib": "1.0"},
        ]
        self.assertEqual(audit.duplicate_profiles(rows, ["lib"], [], ["os", "runtime"]), [])

    def test_include_creates_a_pin_lane_and_exclude_removes_a_matrix_cell(self):
        matrix = {
            "lib": ["2.0"], "os": ["linux", "mac"], "shard": [0, 1],
            "exclude": [{"os": "mac", "shard": 1}],
            "include": [{"os": "linux", "lib": "1.0", "shard": 0}],
        }
        rows = audit.matrix_rows(matrix, "push")
        self.assertEqual(len(rows), 4)
        findings = audit.duplicate_profiles(rows, ["lib"], ["shard"], ["os"])
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0][0], (("os", "linux"),))

    def test_unsupported_expression_is_not_counted_as_a_pass(self):
        with self.assertRaisesRegex(ValueError, "unsupported dynamic axis"):
            audit.matrix_rows({"lib": "${{ inputs.pins }}"}, "push")

    def test_unclassified_axis_is_manual_review_even_when_excluded(self):
        matrix = {"lib": ["2"], "new-pin": ["x"], "exclude": [{"new-pin": "x"}]}
        with self.assertRaisesRegex(ValueError, "unclassified matrix axes: new-pin"):
            audit.check_classification(matrix, ["lib"], [], [])

    def test_include_only_axis_is_unclassified(self):
        matrix = {"lib": ["2"], "include": [{"new-pin": "unused"}]}
        with self.assertRaisesRegex(ValueError, "unclassified matrix axes: new-pin"):
            audit.check_classification(matrix, ["lib"], [], [])

    def test_matrix_expansion_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "row limit"):
            audit.matrix_rows({"lib": list(range(26)), "runtime": list(range(10))}, "push")

    def test_include_rejects_unknown_expression(self):
        matrix = {"lib": ["2"], "include": [{"lib": "${{ inputs.pin }}"}]}
        with self.assertRaisesRegex(ValueError, "literal mappings"):
            audit.matrix_rows(matrix, "push")

    def test_manifest_drift_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".github/ci").mkdir(parents=True)
            (root / ".github/ci/dependency-lanes.toml").write_text("""
[[full_suite]]
workflow = ".github/workflows/test.yml"
job = "moved"
events = ["push"]
dependency_axes = ["lib"]
shard_axes = []
profile_axes = []
""")
            self.assertTrue(audit.audit(root)[0].startswith("UNREVIEWED"))


if __name__ == "__main__":
    unittest.main()
