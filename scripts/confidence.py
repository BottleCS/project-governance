"""Generic confidence tracking for plans, rules and workflows."""
import argparse
import datetime as dt
import json
from pathlib import Path


STORE = Path.home() / ".codex" / "governance" / "confidence.json"
DELTAS = {"verified": 0.1, "failed": -0.15, "inconclusive": -0.03}


def _load(path=STORE):
    path = Path(path)
    if not path.is_file():
        return {"items": {}}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"items": {}}


def _save(data, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def register(item_id, kind, purpose, original_problem, scope, confidence=0.4, path=STORE):
    data = _load(path)
    data.setdefault("items", {})[item_id] = {
        "id": item_id,
        "kind": kind,
        "purpose": purpose,
        "original_problem": original_problem,
        "scope": scope,
        "confidence": round(max(0.1, min(0.95, confidence)), 3),
        "evidence_count": 0,
        "verified_practices": 0,
        "failed_practices": 0,
        "goal_status": "needs-practice",
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    _save(data, path)
    return data["items"][item_id]


def practice(item_id, outcome, evidence, path=STORE):
    if outcome not in DELTAS:
        raise ValueError("outcome must be verified, failed or inconclusive")
    data = _load(path)
    item = data.setdefault("items", {}).get(item_id)
    if item is None:
        raise ValueError(f"unknown confidence item: {item_id}")
    item["confidence"] = round(max(0.1, min(0.95, float(item.get("confidence", 0.4)) + DELTAS[outcome])), 3)
    item["evidence_count"] = int(item.get("evidence_count", 0)) + 1
    if outcome == "verified":
        item["verified_practices"] = int(item.get("verified_practices", 0)) + 1
        item["goal_status"] = "achieved"
    elif outcome == "failed":
        item["failed_practices"] = int(item.get("failed_practices", 0)) + 1
        item["goal_status"] = "needs-review"
    else:
        item["inconclusive_practices"] = int(item.get("inconclusive_practices", 0)) + 1
        item["goal_status"] = "unknown"
    item["last_outcome"] = outcome
    item["last_evidence"] = str(evidence)
    item["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    _save(data, path)
    return item


def main():
    parser = argparse.ArgumentParser(description="Track confidence for plans, rules and workflows")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("register")
    create.add_argument("--id", required=True)
    create.add_argument("--kind", choices=("plan", "rule", "workflow"), required=True)
    create.add_argument("--purpose", required=True)
    create.add_argument("--original-problem", required=True)
    create.add_argument("--scope", required=True)
    create.add_argument("--confidence", type=float, default=0.4)
    create.add_argument("--json", action="store_true")
    run = sub.add_parser("practice")
    run.add_argument("--id", required=True)
    run.add_argument("--outcome", choices=tuple(DELTAS), required=True)
    run.add_argument("--evidence", required=True)
    run.add_argument("--json", action="store_true")
    listing = sub.add_parser("list")
    listing.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.command == "register":
        result = register(args.id, args.kind, args.purpose, args.original_problem, args.scope, args.confidence)
    elif args.command == "practice":
        result = practice(args.id, args.outcome, args.evidence)
    else:
        result = _load()
    print(json.dumps(result, ensure_ascii=True, separators=(",", ":")) if args.json else json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
