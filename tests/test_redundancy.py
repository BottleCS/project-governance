import importlib.util
from pathlib import Path
from unittest import TestCase

spec = importlib.util.spec_from_file_location(
    "redundancy", Path(__file__).resolve().parents[1] / "scripts/redundancy.py"
)
redundancy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(redundancy)


class RedundancyTests(TestCase):
    def test_report_exposes_shared_boundaries(self):
        result = redundancy.report(Path(__file__).resolve().parents[1])
        self.assertEqual(result["canonical_entry"], "scripts/gov.py")
        helpers = {item["helper"]: item for item in result["shared_helpers"]}
        self.assertEqual(helpers["scripts/tool_locator.py"]["status"], "shared-implementation")
        self.assertEqual(len(helpers["scripts/invoke-gov.ps1"]["consumers"]), 5)
