import importlib.util
import tempfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, mock

spec = importlib.util.spec_from_file_location("backup", Path(__file__).resolve().parents[1] / "scripts/backup.py")
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)


class BackupTests(TestCase):
    def test_backup_output_redacts_repository_value(self):
        repository = "https://user:secret@example.invalid/repo"
        args = SimpleNamespace(action="list", repository=repository, source=None, snapshot=None, target=None)
        result = SimpleNamespace(returncode=0, stdout=f"connected to {repository}\n", stderr="")
        output = StringIO()
        with mock.patch.object(backup, "resolve_binary", return_value=Path("restic")), \
                mock.patch.object(backup.subprocess, "run", return_value=result):
            with redirect_stdout(output):
                code = backup.run(args)
        self.assertEqual(code, 0)
        self.assertNotIn(repository, output.getvalue())
        self.assertIn("<repository>", output.getvalue())

    def test_resolve_binary_finds_private_install(self):
        with tempfile.TemporaryDirectory() as root:
            local = Path(root) / "fixture"
            local.mkdir()
            private = local / "restic.exe"
            private.write_bytes(b"fixture")
            with mock.patch.object(backup, "LOCAL_ROOT", Path(root)), \
                    mock.patch.object(backup, "resolve_private_binary", return_value=private.resolve()) as resolver:
                self.assertEqual(backup.resolve_binary("restic"), private.resolve())
                resolver.assert_called_once_with("restic", Path(root), ("restic.exe", "restic"))
