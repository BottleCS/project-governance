import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location("restic_recovery", Path(__file__).resolve().parents[1] / "scripts/restic_recovery_drill.py")
restic_recovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(restic_recovery)


class ResticRecoveryTests(TestCase):
    def test_missing_binary_is_reported_without_running_external_commands(self):
        with TemporaryDirectory() as folder, mock.patch.object(restic_recovery, "LOCAL_ROOT", Path(folder)):
            result, code = restic_recovery.drill(Path("C:/does-not-exist/restic.exe"))
        self.assertEqual(code, 127)
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("install_hint", result)

    def test_private_tool_directory_is_discovered(self):
        with TemporaryDirectory() as folder:
            root = Path(folder) / "0.20.0"
            root.mkdir()
            binary = root / "restic.exe"
            binary.write_bytes(b"stub")
            with mock.patch.object(restic_recovery, "LOCAL_ROOT", Path(folder)), \
                 mock.patch.object(restic_recovery, "resolve_private_binary", return_value=binary) as resolver:
                self.assertEqual(restic_recovery.resolve_binary("restic"), binary)
                resolver.assert_called_once_with("restic", Path(folder), ("restic.exe", "restic"))

    def test_success_path_cleans_up_after_restore(self):
        with TemporaryDirectory() as folder:
            binary = Path(folder) / "restic.exe"
            binary.write_bytes(b"stub")
            responses = iter([
                SimpleNamespace(returncode=0, stdout="", stderr=""),
                SimpleNamespace(returncode=0, stdout="", stderr=""),
                SimpleNamespace(returncode=0, stdout="", stderr=""),
                SimpleNamespace(returncode=0, stdout=json.dumps([{"short_id": "abc123"}]), stderr=""),
                SimpleNamespace(returncode=0, stdout="", stderr=""),
                SimpleNamespace(returncode=0, stdout="", stderr=""),
            ])

            def fake_run(*args, **kwargs):
                command = list(args[2:])
                if "restore" in command:
                    target = Path(command[command.index("--target") + 1])
                    (target / "nested").mkdir(parents=True, exist_ok=True)
                    (target / "manifest.txt").write_text("governance drill\n", encoding="utf-8")
                    (target / "nested" / "data.bin").write_bytes(bytes(range(256)) * 128)
                return next(responses)

            with mock.patch.object(restic_recovery, "resolve_binary", return_value=binary), \
                 mock.patch.object(restic_recovery, "run", side_effect=fake_run):
                result, code = restic_recovery.drill(binary)
            self.assertEqual(code, 0)
            self.assertEqual(result["status"], "passed")
