import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

spec = importlib.util.spec_from_file_location(
    "tool_locator", Path(__file__).resolve().parents[1] / "scripts/tool_locator.py"
)
tool_locator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool_locator)


class ToolLocatorTests(TestCase):
    def test_explicit_file_wins(self):
        with TemporaryDirectory() as folder:
            binary = Path(folder) / "tool.exe"
            binary.write_bytes(b"fixture")
            self.assertEqual(
                tool_locator.resolve_private_binary(binary, Path(folder) / "private", ("tool.exe",)),
                binary.resolve(),
            )

    def test_path_entry_is_used_before_private_install(self):
        with TemporaryDirectory() as folder:
            private = Path(folder) / "private" / "tool.exe"
            private.parent.mkdir()
            private.write_bytes(b"fixture")
            with mock.patch.object(tool_locator.shutil, "which", return_value=str(private)):
                self.assertEqual(
                    tool_locator.resolve_private_binary("tool", Path(folder) / "private", ("tool.exe",)),
                    private.resolve(),
                )

    def test_private_install_uses_reverse_parent_order(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            older = root / "1.0.0"
            newer = root / "2.0.0"
            older.mkdir()
            newer.mkdir()
            old_binary = older / "tool.exe"
            new_binary = newer / "tool.exe"
            old_binary.write_bytes(b"old")
            new_binary.write_bytes(b"new")
            with mock.patch.object(tool_locator.shutil, "which", return_value=None):
                self.assertEqual(
                    tool_locator.resolve_private_binary("tool", root, ("tool.exe",)),
                    new_binary,
                )

    def test_missing_root_returns_none(self):
        with TemporaryDirectory() as folder, mock.patch.object(tool_locator.shutil, "which", return_value=None):
            self.assertIsNone(tool_locator.resolve_private_binary("tool", Path(folder) / "missing", ("tool.exe",)))
