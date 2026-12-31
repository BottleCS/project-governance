import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('global_rules_check', ROOT / 'scripts/global_rules_check.py')
rules = importlib.util.module_from_spec(spec); spec.loader.exec_module(rules)


class GlobalRulesCheckTests(TestCase):
    def test_complete_rules_file_passes(self):
        content = """<!-- global-codex-rules-version: 2.3.4 -->
## \u5f53\u524d\u610f\u56fe\u4e0e\u6388\u6743
## \u89c4\u5219\u51b2\u7a81\u5904\u7406
## \u9519\u8bef\u8bb0\u5f55\u4e0e\u603b\u7ed3\u673a\u5236
## \u9519\u8bef\u8d26\u672c\u7ed3\u6784
## \u6267\u884c\u4e2d\u9700\u6c42\u53d8\u66f4
## \u8f93\u51fa\u89c4\u5219
\u7528\u6237\u5df2\u660e\u786e\u8981\u6c42\u6210\u529f\u9ed8\u8ba4\u9759\u9ed8
## \u65b9\u6848\u7f6e\u4fe1\u5ea6
## \u63d0\u4ea4\u54c8\u5e0c\u548c\u5feb\u7167\u7f16\u53f7\u8f93\u51fa
## \u9636\u6bb5\u6027\u8f93\u51fa\u4e0e\u5e76\u884c\u5de5\u4f5c\u6d41
## \u6309\u9700\u8bfb\u53d6
"""
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'AGENTS.md'
            path.write_text(content, encoding='utf-8')
            result = rules.check(path)
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(result['version'], '2.3.4')

    def test_missing_section_fails(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'AGENTS.md'
            path.write_text('<!-- global-codex-rules-version: 2.3.4 -->\n', encoding='utf-8')
            result = rules.check(path)
        self.assertEqual(result['status'], 'failed')
        self.assertIn('missing-required-section', result['issues'])
