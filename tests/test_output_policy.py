import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('output_policy', ROOT / 'scripts/output_policy.py')
policy = importlib.util.module_from_spec(spec); spec.loader.exec_module(policy)


class OutputPolicyTests(TestCase):
    def test_failure_is_mandatory(self):
        result = policy.decide('failure', status='failed')
        self.assertEqual(result['decision'], 'must-report')

    def test_any_non_success_is_mandatory(self):
        result = policy.decide('routine-test', status='failed')
        self.assertEqual(result['decision'], 'must-report')

    def test_routine_success_is_suppressed(self):
        result = policy.decide('routine-test', status='success')
        self.assertEqual(result['decision'], 'suppress')

    def test_success_is_silent_even_when_changed(self):
        result = policy.decide('milestone', status='success', changed=True)
        self.assertEqual(result['decision'], 'suppress')

    def test_explicit_preference_overrides_default(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'output-policy.json'
            policy.set_preference('performance:success', 'must-report', path)
            result = policy.decide('performance', status='success', path=path)
            self.assertEqual(result['decision'], 'must-report')

    def test_opaque_identifiers_are_suppressed(self):
        result = policy.decide('snapshot-id', status='success')
        self.assertEqual(result['decision'], 'suppress')

    def test_success_summary_is_silent_and_failure_summary_is_available(self):
        self.assertIsNone(policy.semantic_summary('backup'))
        summary = policy.semantic_summary('backup', status='failed')
        self.assertIn('backup', summary)
