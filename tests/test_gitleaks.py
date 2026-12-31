import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

spec = importlib.util.spec_from_file_location("gitleaks_scan", Path(__file__).resolve().parents[1] / "scripts/gitleaks_scan.py")
gitleaks_scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gitleaks_scan)


class GitleaksTests(TestCase):
    def test_json_output_escapes_non_ascii_paths_for_windows_shells(self):
        result = {"status": "passed", "root": r"C:\Users\lbd\Documents\宝钢\项目", "findings": 0}
        rendered = json.dumps(result, ensure_ascii=True, indent=2)
        self.assertNotIn("宝钢", rendered)
        self.assertIn("\\u5b9d\\u94a2", rendered)
        self.assertEqual(json.loads(rendered), result)

    def test_missing_binary_is_reported(self):
        with TemporaryDirectory() as folder:
            result, code = gitleaks_scan.scan(folder, str(Path(folder) / "missing-gitleaks"))
        self.assertEqual(code, 2)
        self.assertEqual(result["status"], "unavailable")

    def test_clean_scan_returns_redacted_summary(self):
        with TemporaryDirectory() as folder:
            executable = Path(folder) / "gitleaks.exe"
            executable.write_bytes(b"stub")
            process = mock.Mock(returncode=0, stdout="", stderr="")
            with mock.patch.object(gitleaks_scan.subprocess, "run", return_value=process) as run:
                result, code = gitleaks_scan.scan(folder, str(executable))
            self.assertEqual(code, 0)
            self.assertEqual(result["status"], "passed")
            self.assertTrue(result["redacted"])
            self.assertEqual(result["findings"], 0)
            self.assertEqual(run.call_args.args[0][1], "detect")

    def test_cache_reuses_redacted_result(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            executable = root / "gitleaks.exe"
            executable.write_bytes(b"stub")
            cache = root / "cache.json"
            process = mock.Mock(returncode=0, stdout="", stderr="")
            with mock.patch.object(gitleaks_scan, "fingerprint", return_value="stable"), \
                 mock.patch.object(gitleaks_scan.subprocess, "run", return_value=process) as run:
                first, first_code = gitleaks_scan.scan(root, str(executable), cache_path=cache)
                second, second_code = gitleaks_scan.scan(root, str(executable), cache_path=cache)
            self.assertEqual(first_code, 0)
            self.assertEqual(second_code, 0)
            self.assertEqual(first["cache"], "miss")
            self.assertEqual(second["cache"], "hit")
            self.assertEqual(run.call_count, 1)
