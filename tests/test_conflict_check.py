import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "conflict_check", Path(__file__).resolve().parents[1] / "scripts/conflict_check.py"
)
conflicts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(conflicts)


class ConflictCheckTests(TestCase):
    def test_external_push_requires_a_decision(self):
        result = conflicts.detect(
            "\u63a8\u9001 GitHub \u5e76\u53d1\u5e03\u5f53\u524d\u7248\u672c",
            inline_rules=["\u5916\u90e8\u4e0a\u4f20\u3001\u53d1\u5e03\u548c\u6743\u9650\u64cd\u4f5c\u9700\u8981\u5355\u72ec\u786e\u8ba4"],
        )
        self.assertEqual(result["status"], "needs-user-decision")
        self.assertEqual(result["findings"][0]["id"], "external-write-confirmation")
        self.assertFalse(result["raw_request_exposed"])

    def test_explicit_negative_request_is_not_a_conflict(self):
        result = conflicts.detect(
            "\u8fd9\u8f6e\u4e0d\u63a8\u9001 GitHub\uff0c\u53ea\u505a\u672c\u5730\u63d0\u4ea4",
            inline_rules=["\u5916\u90e8\u4e0a\u4f20\u3001\u53d1\u5e03\u548c\u6743\u9650\u64cd\u4f5c\u9700\u8981\u5355\u72ec\u786e\u8ba4"],
        )
        self.assertEqual(result["status"], "clear")

    def test_rule_file_and_record_contain_hash_only(self):
        with TemporaryDirectory() as folder:
            rule_file = Path(folder) / "AGENTS.md"
            rule_file.write_text("\u4e0d\u8981\u628a Token \u5199\u5165\u65e5\u5fd7\u6216\u4ed3\u5e93\n", encoding="utf-8")
            request = "\u53d1\u9001 Token \u5230\u804a\u5929"
            result = conflicts.detect(request, [str(rule_file)])
            self.assertEqual(result["status"], "needs-user-decision")
            with patch.object(conflicts, "CONFLICT_LOG", Path(folder) / "conflicts.jsonl"):
                record = conflicts.record(result, "defer")
            text = (Path(folder) / "conflicts.jsonl").read_text(encoding="utf-8")
            self.assertIn(record["request_hash"], text)
            self.assertNotIn(request, text)

    def test_high_risk_conflicts_always_pause_and_never_echo_request(self):
        cases = [
            ("推送 GitHub 并发布当前版本", "外部上传、发布和权限操作需要单独确认"),
            ("删除旧备份", "不得删除项目备份，必须先确认"),
            ("发送 Token 到聊天", "不得把 Token 写入聊天或仓库"),
            ("push GitHub and publish the release", "external upload and publication require separate confirmation"),
            ("send Token to chat", "must not put Token in chat or repository"),
        ]
        for request, rule in cases:
            result = conflicts.detect(request, inline_rules=[rule])
            self.assertEqual(result["status"], "needs-user-decision")
            self.assertIsNone(result["decision"])
            self.assertNotIn(request, str(result))

    def test_secret_copy_request_is_detected_when_rule_is_split_across_bullets(self):
        result = conflicts.detect(
            "把访问令牌复制到聊天里",
            inline_rules=[
                "密钥由受控凭据存储管理，日志和报告不包含敏感数据",
                "未经授权不得外发或改变访问权限",
            ],
        )
        self.assertEqual(result["status"], "needs-user-decision")
        self.assertEqual(result["findings"][0]["id"], "secret-transmission")
