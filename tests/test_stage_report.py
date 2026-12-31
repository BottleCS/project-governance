import importlib.util
import io
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from contextlib import redirect_stdout
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('stage_report', ROOT / 'scripts/stage_report.py')
stages = importlib.util.module_from_spec(spec); spec.loader.exec_module(stages)


class StageReportTests(TestCase):
    def test_checkpoint_is_compact_and_structured(self):
        event = stages.build('verification', 'checkpoint', ['compile'], ['tests'], [], ['backup'], 1.5, 'none')
        self.assertEqual(event['phase'], 'verification')
        self.assertEqual(event['completed'], ['compile'])
        self.assertEqual(event['next'], ['backup'])
        self.assertEqual(event['decision_needed'], 'none')
        self.assertEqual(event['risks'], [])
        self.assertEqual(event['unverified'], [])

    def test_checkpoint_log_is_private_json_lines(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'stages.jsonl'
            event = stages.build('backup', 'completed', ['snapshot'], [], [], [], 2)
            stages.write_log(event, path)
            self.assertEqual(len(path.read_text(encoding='utf-8').splitlines()), 1)
            self.assertIn('backup', path.read_text(encoding='utf-8'))

    def test_checkpoint_can_carry_a_readable_conclusion(self):
        event = stages.build('verification', 'completed', summary='预览阻断未确认写入')
        self.assertEqual(event['summary'], '预览阻断未确认写入')

    def test_clean_human_output_is_silent(self):
        output = io.StringIO()
        with patch.object(sys, 'argv', ['stage_report.py', '--phase', 'verify', '--status', 'checkpoint', '--running', 'tests', '--next', 'backup']), redirect_stdout(output):
            self.assertEqual(stages.main(), 0)
        self.assertEqual(output.getvalue(), '')

    def test_none_decision_is_silent(self):
        output = io.StringIO()
        with patch.object(sys, 'argv', ['stage_report.py', '--phase', 'verify', '--status', 'checkpoint', '--decision-needed', 'none']), redirect_stdout(output):
            self.assertEqual(stages.main(), 0)
        self.assertEqual(output.getvalue(), '')

    def test_human_output_shows_attention_items(self):
        output = io.StringIO()
        with patch.object(sys, 'argv', ['stage_report.py', '--phase', 'verify', '--status', 'blocked', '--issue', 'restore failed']), redirect_stdout(output):
            self.assertEqual(stages.main(), 0)
        self.assertIn('restore failed', output.getvalue())
