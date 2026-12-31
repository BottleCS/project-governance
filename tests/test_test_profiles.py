import importlib.util
from pathlib import Path
from unittest import TestCase


spec = importlib.util.spec_from_file_location(
    "test_profiles", Path(__file__).resolve().parents[1] / "scripts/test_profiles.py"
)
profiles = importlib.util.module_from_spec(spec)
spec.loader.exec_module(profiles)


class TestProfileTests(TestCase):
    def test_auto_clean_tree_runs_full_suite(self):
        tests, mode = profiles.select_tests("auto", [])
        self.assertEqual(mode, "full-clean-tree")
        self.assertEqual(tests, profiles.ALL_TESTS)

    def test_auto_maps_changed_secret_tool_to_targeted_test(self):
        tests, mode = profiles.select_tests("auto", ["scripts/secret_tool.py"])
        self.assertEqual(mode, "targeted")
        self.assertEqual([path.name for path in tests], ["test_secret_tool.py"])

    def test_unknown_script_change_keeps_full_suite(self):
        tests, mode = profiles.select_tests("fast", ["scripts/new_runtime.py"])
        self.assertEqual(mode, "full-unknown-change")
        self.assertEqual(tests, profiles.ALL_TESTS)

    def test_standard_and_release_always_run_full_suite(self):
        for profile in ("standard", "release"):
            tests, mode = profiles.select_tests(profile, ["scripts/secret_tool.py"])
            self.assertEqual(mode, "full")
            self.assertEqual(tests, profiles.ALL_TESTS)

    def test_focus_profile_combines_conflict_and_learning_gates(self):
        selected, mode = profiles.select_tests("focus", [])
        names = {path.name for path in selected}
        self.assertEqual(mode, "conflict-learning-focus")
        self.assertTrue({"test_conflict_check.py", "test_learning_loop.py", "test_confidence_stateful.py"} <= names)