import importlib.util
from pathlib import Path
from unittest import TestCase


spec = importlib.util.spec_from_file_location("clipboard_secret", Path(__file__).resolve().parents[1] / "scripts/clipboard_secret.py")
clipboard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clipboard)


class FakeClipboard:
    def __init__(self):
        self.value = None
        self.calls = 0
        self.cleared = False

    def set_text(self, text):
        self.value = text

    def sequence(self):
        self.calls += 1
        return 1 if self.calls == 1 else 2

    def clear(self):
        self.value = None
        self.cleared = True


class ClipboardSecretTests(TestCase):
    def test_content_change_clears_clipboard_without_exposing_value(self):
        fake = FakeClipboard()
        result = clipboard.copy_with_countdown("secret-value", seconds=5, clipboard=fake, sleep=lambda _: None)
        self.assertEqual(result["clear_reason"], "clipboard-changed")
        self.assertTrue(fake.cleared)
        self.assertFalse(result["value_exposed"])

    def test_countdown_range_is_restricted(self):
        with self.assertRaises(ValueError):
            clipboard.copy_with_countdown("x", seconds=0, clipboard=FakeClipboard(), sleep=lambda _: None)
