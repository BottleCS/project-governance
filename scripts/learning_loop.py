"""Closed-loop error, solution, practice, confidence and review workflow."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import confidence
import error_ledger

EVENTS_PATH = Path.home() / ".codex" / "governance" / "learning-loop.jsonl"


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _append(event: dict, path: Path = EVENTS_PATH) -> dict:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    event = dict(event)
    event["at"] = _now()
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
    return event


def _events(case_id: str, path: Path = EVENTS_PATH) -> list[dict]:
    if not Path(path).is_file():
        return []
    result = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if item.get("case_id") == case_id:
            result.append(item)
    return result


def start_case(case_id: str, purpose: str, original_problem: str, solution: str,
               corrective_steps: list[str], scope: str, confidence_value: float = 0.4,
               path: Path = EVENTS_PATH) -> dict:
    if not case_id or not purpose or not original_problem or not solution or not corrective_steps or not scope:
        raise ValueError("case_id, purpose, original_problem, solution, corrective_steps and scope are required")
    if _events(case_id, path):
        raise ValueError(f"learning case already exists: {case_id}")
    error_ledger.record({
        "title": case_id,
        "symptom": original_problem,
        "root_cause": "待实践验证",
        "purpose": purpose,
        "original_problem": original_problem,
        "corrective_steps": corrective_steps,
        "scope": scope,
        "status": "detected",
        "source": "learning-loop",
        "solution": solution,
        "confidence": confidence_value,
    })
    confidence.register(f"case:{case_id}", "workflow", purpose, original_problem, scope, confidence_value)
    return _append({
        "case_id": case_id, "event": "started", "purpose": purpose,
        "original_problem": original_problem, "solution": solution,
        "corrective_steps": corrective_steps, "scope": scope,
        "confidence": confidence_value, "outcome": "needs-practice",
    }, path)


def practice_case(case_id: str, outcome: str, expected: str, actual: str, evidence: str,
                  scope: str | None = None, path: Path = EVENTS_PATH) -> dict:
    if outcome not in {"verified", "failed", "inconclusive"}:
        raise ValueError("outcome must be verified, failed or inconclusive")
    events = _events(case_id, path)
    if not events:
        raise ValueError(f"unknown learning case: {case_id}")
    evidence_hash = hashlib.sha256(evidence.encode("utf-8")).hexdigest()
    if any(item.get("evidence_hash") == evidence_hash for item in events):
        return {"status": "duplicate-evidence", "case_id": case_id, "value_exposed": False}
    latest = events[-1]
    base = next((item for item in events if item.get("event") == "started"), latest)
    practice_scope = scope or latest.get("scope") or base.get("scope")
    previous = confidence._load().get("items", {}).get(f"case:{case_id}", {})
    status = "verified" if outcome == "verified" else "reopened" if outcome == "failed" else "triaging"
    error_ledger.record({
        "title": case_id,
        "symptom": actual,
        "root_cause": "实践结果与预期存在差异" if outcome != "verified" else "实践结果符合预期",
        "purpose": base.get("purpose"),
        "original_problem": base.get("original_problem"),
        "corrective_steps": base.get("corrective_steps", []),
        "scope": practice_scope,
        "status": status,
        "source": "learning-loop-practice",
        "expected": expected,
        "actual": actual,
        "verification": evidence,
        "confidence": previous.get("confidence"),
    })
    item = confidence.practice(f"case:{case_id}", outcome, evidence)
    error_ledger.extract_rules()
    family = error_ledger.family_for({"title": case_id, "symptom": actual, "scope": practice_scope})
    rule_id = family
    try:
        error_ledger.practice_rule(rule_id, outcome, evidence, branch_id_value=error_ledger.branch_id(family, practice_scope))
    except ValueError:
        pass
    return _append({
        "case_id": case_id, "event": "practice", "purpose": base.get("purpose"),
        "original_problem": base.get("original_problem"), "solution": base.get("solution"),
        "scope": practice_scope, "expected": expected, "actual": actual,
        "outcome": outcome, "evidence_hash": evidence_hash,
        "confidence": item.get("confidence"), "goal_status": item.get("goal_status"),
        "next_action": "扩大场景验证" if outcome == "verified" else "重新分析根因和方案" if outcome == "failed" else "补充证据后再判断",
    }, path)


def review_case(case_id: str, path: Path = EVENTS_PATH) -> dict:
    events = _events(case_id, path)
    if not events:
        raise ValueError(f"unknown learning case: {case_id}")
    latest = events[-1]
    confidence_data = confidence._load()
    confidence_item = confidence_data.get("items", {}).get(f"case:{case_id}", {})
    return {
        "case_id": case_id,
        "purpose": latest.get("purpose"),
        "original_problem": latest.get("original_problem"),
        "solution": latest.get("solution"),
        "practice_count": sum(item.get("event") == "practice" for item in events),
        "latest_outcome": latest.get("outcome"),
        "latest_expected": latest.get("expected"),
        "latest_actual": latest.get("actual"),
        "confidence": confidence_item.get("confidence"),
        "goal_status": confidence_item.get("goal_status"),
        "next_action": latest.get("next_action", "开始真实场景实践"),
        "value_exposed": False,
    }


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Closed-loop learning workflow")
    sub = parser.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start")
    start.add_argument("--id", required=True)
    start.add_argument("--purpose", required=True)
    start.add_argument("--original-problem", required=True)
    start.add_argument("--solution", required=True)
    start.add_argument("--step", action="append", required=True)
    start.add_argument("--scope", required=True)
    start.add_argument("--confidence", type=float, default=0.4)
    practice = sub.add_parser("practice")
    practice.add_argument("--id", required=True)
    practice.add_argument("--outcome", choices=("verified", "failed", "inconclusive"), required=True)
    practice.add_argument("--expected", required=True)
    practice.add_argument("--actual", required=True)
    practice.add_argument("--evidence", required=True)
    practice.add_argument("--scope")
    review = sub.add_parser("review")
    review.add_argument("--id", required=True)
    args = parser.parse_args(argv)
    if args.command == "start":
        result = start_case(args.id, args.purpose, args.original_problem, args.solution, args.step, args.scope, args.confidence)
    elif args.command == "practice":
        result = practice_case(args.id, args.outcome, args.expected, args.actual, args.evidence, args.scope)
    else:
        result = review_case(args.id)
    print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
