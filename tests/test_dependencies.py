import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import subprocess
import sys

spec = importlib.util.spec_from_file_location("dependencies", Path(__file__).resolve().parents[1] / "scripts/check_dependencies.py")
dependencies = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dependencies)


class DependencyTests(TestCase):
    def test_direct_requirements_match_pinned_lock(self):
        result = dependencies.check(Path(__file__).resolve().parents[1])
        self.assertTrue(result["valid"], result)

    def test_version_drift_is_rejected(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "requirements-test.in").write_text("demo==1.0\n", encoding="utf-8")
            (root / "requirements-test.txt").write_text("demo==2.0\n", encoding="utf-8")
            result = dependencies.check(root)
            self.assertFalse(result["valid"])
            self.assertTrue(any(item.startswith("version-drift:demo") for item in result["errors"]))

    def test_unified_config_command_runs_dependency_check(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, "scripts/gov.py", "config", "dependencies", str(root), "--json"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
