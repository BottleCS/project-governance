import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

spec = importlib.util.spec_from_file_location("error_ledger", Path(__file__).resolve().parents[1] / "scripts/error_ledger.py")
ledger = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ledger)


class ErrorLedgerTests(TestCase):
    def test_record_redacts_and_summary_counts_actionable_entries(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "errors.jsonl"
            result = ledger.record({
                "title": "token output",
                "symptom": "secret=abc123 appeared",
                "root_cause": "unredacted adapter output",
                "corrective_steps": ["redact output", "add regression test"],
                "scope": "backup adapter",
                "status": "resolved",
                "source": "unit-test",
            }, path)
            self.assertNotIn("abc123", json.dumps(result))
            summary = ledger.summarize(path)
            self.assertEqual(summary["count"], 1)
            self.assertEqual(summary["unresolved"], 0)
            self.assertEqual(summary["actionable"], 1)

    def test_search_reuses_related_error_steps(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "errors.jsonl"
            ledger.record({
                "title": "encoding gate",
                "symptom": "PowerShell showed mojibake",
                "root_cause": "console encoding mismatch",
                "corrective_steps": ["read files as UTF-8", "run encoding check"],
                "scope": "CLI",
                "status": "resolved",
                "source": "unit-test",
            }, path)
            result = ledger.search("PowerShell UTF-8", path)
            self.assertEqual(result["count"], 1)
            self.assertEqual(result["matches"][0]["title"], "encoding gate")
            self.assertEqual(result["matches"][0]["learning"]["applicability"], "CLI")
            self.assertEqual(result["matches"][0]["learning"]["why_it_matters"], "console encoding mismatch")
            self.assertIn("UTF-8", result["matches"][0]["learning"]["reusable_lesson"])

    def test_summary_uses_latest_lifecycle_state_without_deleting_events(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "errors.jsonl"
            base = {
                "title": "restore check",
                "symptom": "restore warning",
                "root_cause": "timestamp metadata was denied",
                "corrective_steps": ["compare restored file hashes"],
                "scope": "Windows restore",
                "source": "unit-test",
            }
            ledger.record(dict(base, status="detected"), path)
            ledger.record(dict(base, status="accepted", verification="content hashes match"), path)
            summary = ledger.summarize(path)
            self.assertEqual(summary["count"], 2)
            self.assertEqual(summary["unresolved"], 0)

    def test_consolidate_groups_related_errors_in_a_private_index(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "errors.jsonl"
            index = Path(folder) / "errors-index.json"
            for title in ("PowerShell JSON encoding", "UTF-8 redirection"):
                ledger.record({
                    "title": title,
                    "symptom": "PowerShell showed replacement characters",
                    "root_cause": "encoding mismatch",
                    "corrective_steps": ["run the UTF-8 check"],
                    "scope": "Windows CLI",
                    "status": "resolved",
                    "source": "unit-test",
                }, path)
            result = ledger.consolidate(path, index)
            groups = {item["family"]: item for item in result["groups"]}
            self.assertEqual(groups["windows-encoding"]["count"], 2)
            self.assertGreater(groups["windows-encoding"]["priority"], 0)
            self.assertTrue(index.is_file())

    def test_rule_confidence_moves_with_practice_and_keeps_purpose(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "errors.jsonl"
            rules_path = Path(folder) / "learning-rules.json"
            practice_path = Path(folder) / "practice.jsonl"
            ledger.record({
                "title": "encoding rule",
                "symptom": "replacement characters",
                "root_cause": "encoding mismatch",
                "purpose": "Keep CLI paths readable",
                "corrective_steps": ["run UTF-8 check"],
                "scope": "Windows CLI",
                "status": "resolved",
                "source": "unit-test",
            }, path)
            extracted = ledger.extract_rules(path, rules_path)
            rule_id = next(iter(extracted["rules"]))
            before = extracted["rules"][rule_id]["confidence"]
            verified = ledger.practice_rule(rule_id, "verified", "real scenario passed", rules_path, practice_path)
            self.assertGreater(verified["confidence"], before)
            self.assertEqual(verified["purpose"], "Keep CLI paths readable")
            failed = ledger.practice_rule(rule_id, "failed", "new scenario regressed", rules_path, practice_path)
            self.assertLess(failed["confidence"], verified["confidence"])
            self.assertEqual(failed["goal_status"], "needs-review")
