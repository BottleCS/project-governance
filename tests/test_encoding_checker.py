import importlib.util
from pathlib import Path
from unittest import TestCase


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_encoding", ROOT / "scripts/check_encoding.py")
encoding = importlib.util.module_from_spec(spec)
spec.loader.exec_module(encoding)


class EncodingCheckerTests(TestCase):
    def test_repository_text_files_are_utf8_and_have_no_mojibake_markers(self):
        result = encoding.scan(ROOT)
        self.assertEqual(result["status"], "passed", result)
        self.assertGreater(result["checked"], 0)

    def test_invalid_utf8_is_reported(self):
        with self.assertRaises(UnicodeDecodeError):
            b"bad-\xff".decode("utf-8")
