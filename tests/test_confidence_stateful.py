"""Stateful confidence checks inspired by Hypothesis rule-based testing."""
from pathlib import Path
from tempfile import TemporaryDirectory

from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

from scripts import confidence


class ConfidenceStateMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.folder = TemporaryDirectory()
        self.path = Path(self.folder.name) / "confidence.json"
        confidence.register(
            "stateful-case",
            "workflow",
            "验证经验是否达成目的",
            "经验可能只在一个场景有效",
            "stateful-test",
            0.5,
            self.path,
        )

    @rule(
        outcome=st.sampled_from(("verified", "failed", "inconclusive")),
        evidence=st.text(min_size=1, max_size=24),
    )
    def practice(self, outcome, evidence):
        before = confidence._load(self.path)["items"]["stateful-case"]
        after = confidence.practice("stateful-case", outcome, evidence, self.path)
        if outcome == "verified":
            assert after["confidence"] >= before["confidence"]
            assert after["goal_status"] == "achieved"
        elif outcome == "failed":
            assert after["confidence"] <= before["confidence"]
            assert after["goal_status"] == "needs-review"
        else:
            assert after["confidence"] <= before["confidence"]
            assert after["goal_status"] == "unknown"
        assert after["original_problem"] == "经验可能只在一个场景有效"

    @invariant()
    def evidence_count_matches_practices(self):
        item = confidence._load(self.path)["items"]["stateful-case"]
        assert item["evidence_count"] == item["verified_practices"] + item["failed_practices"] + item.get("inconclusive_practices", 0)

    def teardown(self):
        self.folder.cleanup()
        super().teardown()


TestConfidenceStateMachine = ConfidenceStateMachine.TestCase
