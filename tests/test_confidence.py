import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('confidence', ROOT / 'scripts/confidence.py')
confidence = importlib.util.module_from_spec(spec); spec.loader.exec_module(confidence)


class ConfidenceTests(TestCase):
    def test_plan_confidence_requires_real_practice(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'confidence.json'
            item = confidence.register('backup-plan', 'plan', 'prevent source loss', 'local files can be lost', 'local workspace', path=path)
            self.assertEqual(item['goal_status'], 'needs-practice')
            before = item['confidence']
            checked = confidence.practice('backup-plan', 'verified', 'restore drill matched hashes', path)
            self.assertGreater(checked['confidence'], before)
            self.assertEqual(checked['goal_status'], 'achieved')

    def test_failed_practice_lowers_confidence_and_requires_review(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'confidence.json'
            confidence.register('encoding-plan', 'plan', 'keep text readable', 'Windows output may corrupt paths', 'PowerShell', 0.6, path)
            checked = confidence.practice('encoding-plan', 'failed', 'replacement character reappeared', path)
            self.assertLess(checked['confidence'], 0.6)
            self.assertEqual(checked['goal_status'], 'needs-review')
