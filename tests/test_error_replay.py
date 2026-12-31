import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("error_replay", ROOT / "scripts" / "error_replay.py")
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)


class ErrorReplayTests(TestCase):
    def test_dry_run_only_plans_registered_scenarios(self):
        result = replay.run(selected=["governance-rules", "testing"], dry_run=True)
        self.assertEqual(result["status"], "planned")
        self.assertEqual(result["execution_mode"], "planned-no-execution")
        self.assertFalse(result["external_write"])
        self.assertEqual([item["family"] for item in result["scenarios"]], ["governance-rules", "testing"])

    def test_conflict_replay_uses_bilingual_matrix_without_exposing_request(self):
        result = replay.replay_conflict()
        self.assertEqual(result["cases"], 3)
        self.assertIn("矩阵", result["evidence"])

    def test_learning_replay_reopens_failed_case(self):
        result = replay.replay_learning()
        self.assertIn("降低置信度", result["evidence"])

    def test_failed_adapter_is_recorded_and_external_write_stays_false(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "replays.jsonl"
            with patch.object(replay, "REPLAY_LOG", path), patch.dict(replay.ADAPTERS, {"testing": lambda: (_ for _ in ()).throw(RuntimeError("fixture failure"))}, clear=False):
                result = replay.run(selected=["testing"])
            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["execution_mode"], "constructed-isolated-scenario")
            self.assertFalse(result["external_write"])
            self.assertIn('"status": "failed"', path.read_text(encoding="utf-8"))
