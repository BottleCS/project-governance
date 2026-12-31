import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

spec = importlib.util.spec_from_file_location("workflows", Path(__file__).resolve().parents[1] / "scripts/check_workflows.py")
workflows = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflows)


class WorkflowPinTests(TestCase):
    def test_repository_workflows_are_pinned(self):
        result = workflows.check(Path(__file__).resolve().parents[1])
        self.assertTrue(result["valid"], result)

    def test_unpinned_action_is_reported(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            workflow = root / ".github/workflows"
            workflow.mkdir(parents=True)
            (workflow / "ci.yml").write_text("steps:\n  - uses: actions/checkout@v4\n", encoding="utf-8")
            result = workflows.check(root)
            self.assertFalse(result["valid"])
            self.assertEqual(result["findings"][0]["risk"], "unpinned-action")
