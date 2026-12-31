import importlib.util
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_docs_i18n", ROOT / "scripts" / "check_docs_i18n.py")
docs_i18n = importlib.util.module_from_spec(spec)
spec.loader.exec_module(docs_i18n)


class DocumentationI18nTests(TestCase):
    def test_bilingual_documentation_is_paired(self):
        result = docs_i18n.scan(ROOT)
        self.assertEqual(result["status"], "passed", result)
        self.assertEqual(result["english_documents"], result["chinese_documents"])
        self.assertGreaterEqual(result["paired_documents"], 19)
        self.assertEqual(result["warnings"], [])

    def test_code_fence_count_is_stable(self):
        english = (ROOT / "docs" / "en" / "command-boundaries.md").read_text(encoding="utf-8")
        chinese = (ROOT / "docs" / "zh-CN" / "command-boundaries.md").read_text(encoding="utf-8")
        self.assertEqual(docs_i18n.code_fence_count(english), docs_i18n.code_fence_count(chinese))
