import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("learning_loop", Path(__file__).resolve().parents[1] / "scripts/learning_loop.py")
learning = importlib.util.module_from_spec(spec)
spec.loader.exec_module(learning)


class LearningLoopTests(TestCase):
    def test_multi_round_loop_tracks_purpose_confidence_and_review(self):
        with TemporaryDirectory() as folder:
            events = Path(folder) / "learning.jsonl"
            with patch.object(learning.error_ledger, "record"), patch.object(learning.confidence, "register"), \
                 patch.object(learning.error_ledger, "extract_rules"), patch.object(learning.error_ledger, "family_for", return_value="testing"), \
                 patch.object(learning.error_ledger, "branch_id", return_value="testing-branch"), \
                 patch.object(learning.error_ledger, "practice_rule"), \
                 patch.object(learning.confidence, "practice", side_effect=[
                     {"confidence": 0.5, "goal_status": "achieved"},
                     {"confidence": 0.35, "goal_status": "needs-review"},
                 ]), \
                 patch.object(learning.confidence, "_load", return_value={"items": {"case:encoding": {"confidence": 0.35, "goal_status": "needs-review"}}}):
                learning.start_case("encoding", "保留中文可读性", "终端显示乱码", "统一 UTF-8 边界", ["检查输入编码", "验证输出字节"], "Windows CLI", path=events)
                first = learning.practice_case("encoding", "verified", "文件可读", "文件可读", "scenario-a", path=events)
                duplicate = learning.practice_case("encoding", "verified", "文件可读", "文件可读", "scenario-a", path=events)
                second = learning.practice_case("encoding", "failed", "不会乱码", "重定向后乱码", "scenario-b", path=events)
                review = learning.review_case("encoding", path=events)
            self.assertEqual(first["confidence"], 0.5)
            self.assertEqual(duplicate["status"], "duplicate-evidence")
            self.assertEqual(second["confidence"], 0.35)
            self.assertEqual(review["practice_count"], 2)
            self.assertEqual(review["original_problem"], "终端显示乱码")
            self.assertEqual(review["goal_status"], "needs-review")

    def test_failed_practice_generates_reanalysis_next_action(self):
        with TemporaryDirectory() as folder:
            events = Path(folder) / "learning.jsonl"
            with patch.object(learning.error_ledger, "record"), patch.object(learning.confidence, "register"), \
                 patch.object(learning.error_ledger, "extract_rules"), patch.object(learning.error_ledger, "family_for", return_value="testing"), \
                 patch.object(learning.error_ledger, "branch_id", return_value="testing-branch"), \
                 patch.object(learning.error_ledger, "practice_rule"), \
                 patch.object(learning.confidence, "practice", return_value={"confidence": 0.25, "goal_status": "needs-review"}):
                learning.start_case("restore", "验证恢复", "恢复后文件可能丢失", "执行恢复并比较哈希", ["备份", "恢复", "核对哈希"], "restic", path=events)
                result = learning.practice_case("restore", "failed", "哈希一致", "恢复缺少文件", "restore-failed", path=events)
            self.assertEqual(result["next_action"], "重新分析根因和方案")
