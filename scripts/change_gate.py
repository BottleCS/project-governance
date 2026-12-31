"""Classify ideas that arrive while a workflow is running."""
import argparse
import datetime as dt
import hashlib
import json
import re
from pathlib import Path


CHANGE_LOG = Path.home() / ".codex" / "governance" / "change-gates.jsonl"
PATTERNS = {
    "direction": re.compile(r"(?i)(\u6539\u65b9\u5411|\u6539\u6210|\u6362\u65b9\u6848|\u653e\u5f03|\u8f6c\u4e3a|\u91cd\u6784|\u505c\u6b62\u5f53\u524d|change direction|switch approach)"),
    "scope": re.compile(r"(?i)(\u518d\u52a0|\u8865\u5145|\u540c\u65f6|\u589e\u52a0|\u6269\u5c55|add|include|extend)"),
    "record": re.compile(r"(?i)(\u8bb0\u5f55|\u4ee5\u540e|\u7814\u7a76|\u60f3\u6cd5|\u8003\u8651|later|idea|consider)"),
    "high_risk": re.compile(r"(?i)(\u4e0a\u4f20|\u53d1\u5e03|\u90e8\u7f72|\u5220\u9664|\u5bc6\u94a5|\u51ed\u636e|\u63a8\u9001|force|publish|deploy|secret|credential)"),
}


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def classify(idea, current_goal="", phase=""):
    kinds = [name for name, pattern in PATTERNS.items() if pattern.search(idea)]
    if "direction" in kinds or "high_risk" in kinds:
        action = "pause-affected-branch-and-ask"
        classification = "direction" if "direction" in kinds else "high-risk"
    elif "scope" in kinds:
        action = "merge-at-next-checkpoint"
        classification = "scope"
    elif "record" in kinds:
        action = "record-only"
        classification = "record"
    else:
        action = "merge-at-next-checkpoint"
        classification = "local"
    return {
        "classification": classification,
        "action": action,
        "phase": phase,
        "current_goal_hash": digest(current_goal) if current_goal else None,
        "idea_hash": digest(idea),
        "conflict_review_required": action == "pause-affected-branch-and-ask",
        "raw_idea_exposed": False,
    }


def record(result):
    entry = dict(result)
    entry["at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    CHANGE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with CHANGE_LOG.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(entry, ensure_ascii=True, sort_keys=True) + "\n")
    return entry


def main():
    parser = argparse.ArgumentParser(description="Classify a new idea received during a running workflow")
    parser.add_argument("--idea", required=True)
    parser.add_argument("--current-goal", default="")
    parser.add_argument("--phase", default="")
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = classify(args.idea, args.current_goal, args.phase)
    if args.record:
        result["record"] = record(result)
    print(json.dumps(result, ensure_ascii=True, separators=(",", ":")) if args.json else
          f"classification={result['classification']} action={result['action']}")
    return 3 if result["conflict_review_required"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
