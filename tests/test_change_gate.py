import importlib.util
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('change_gate', ROOT / 'scripts/change_gate.py')
gate = importlib.util.module_from_spec(spec); spec.loader.exec_module(gate)


class ChangeGateTests(TestCase):
    def test_direction_change_pauses_only_affected_branch(self):
        result = gate.classify('\u6539\u6210\u53d1\u5e03\u6b63\u5f0f\u4ed3\u5e93', '\u672c\u5730\u9a8c\u8bc1', 'verification')
        self.assertEqual(result['classification'], 'direction')
        self.assertEqual(result['action'], 'pause-affected-branch-and-ask')
        self.assertTrue(result['conflict_review_required'])
        self.assertFalse(result['raw_idea_exposed'])

    def test_scope_change_waits_for_checkpoint(self):
        result = gate.classify('\u8865\u5145\u4e00\u4e2a\u7f16\u7801\u6d4b\u8bd5', '\u672c\u5730\u9a8c\u8bc1', 'verification')
        self.assertEqual(result['classification'], 'scope')
        self.assertEqual(result['action'], 'merge-at-next-checkpoint')

    def test_record_only_idea_does_not_interrupt(self):
        result = gate.classify('\u4ee5\u540e\u7814\u7a76\u6210\u719f\u9879\u76ee', '\u672c\u5730\u9a8c\u8bc1', 'verification')
        self.assertEqual(result['action'], 'record-only')
