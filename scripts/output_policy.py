"""Decide which workflow information should reach the user."""
import argparse
import json
from pathlib import Path


POLICY_FILE = Path.home() / ".codex" / "governance" / "output-policy.json"
MUST_REPORT = {"failure", "conflict", "security", "external-write", "data-loss", "unverified", "rollback", "decision-needed", "blocked"}
JUDGMENT = {"milestone", "performance", "first-real-use", "scope-change"}
SUCCESS_SILENT_BY_DEFAULT = True

def _load(path=POLICY_FILE):
    path = Path(path)
    if not path.is_file():
        return {"preferences": {}}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"preferences": {}}


def set_preference(name, value, path=POLICY_FILE):
    data = _load(path)
    data.setdefault("preferences", {})[name] = value
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


def decide(kind, status="success", risk="low", external=False, decision_needed=False, changed=False, first_use=False, path=POLICY_FILE):
    preferences = _load(path).get("preferences", {})
    if decision_needed or external or kind in MUST_REPORT or risk in {"high", "critical"}:
        decision = "must-report"
        reason = "safety-or-decision-boundary"
    elif status != "success":
        decision = "must-report"
        reason = "non-success"
    elif status == "success" and SUCCESS_SILENT_BY_DEFAULT:
        decision = "suppress"
        reason = "user-success-silence-preference"
    elif kind in JUDGMENT or changed or first_use:
        decision = "assistant-judgment"
        reason = "meaningful-change"
    else:
        decision = "suppress" if status == "success" else "assistant-judgment"
        reason = "default-success" if status == "success" else "non-success"
    preference_key = f"{kind}:{status}"
    if preference_key in preferences:
        decision = preferences[preference_key]
        reason = "explicit-user-preference"
    return {"decision": decision, "reason": reason, "kind": kind, "status": status, "raw_content_exposed": False}


def semantic_summary(kind, status="success"):
    if status != "success":
        return f"{kind} 未完成，需要处理当前问题。"
    return None


def main():
    parser = argparse.ArgumentParser(description="Apply the compact workflow output policy")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check")
    check.add_argument("--kind", required=True)
    check.add_argument("--status", default="success")
    check.add_argument("--risk", default="low")
    check.add_argument("--external", action="store_true")
    check.add_argument("--decision-needed", action="store_true")
    check.add_argument("--changed", action="store_true")
    check.add_argument("--first-use", action="store_true")
    check.add_argument("--json", action="store_true")
    preference = sub.add_parser("set-preference")
    preference.add_argument("--name", required=True)
    preference.add_argument("--value", choices=("must-report", "suppress", "assistant-judgment"), required=True)
    preference.add_argument("--json", action="store_true")
    summary = sub.add_parser("summary")
    summary.add_argument("--kind", required=True)
    summary.add_argument("--status", default="success")
    summary.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.command == "set-preference":
        result = set_preference(args.name, args.value)
    elif args.command == "summary":
        decision = decide(args.kind, args.status)
        result = {"summary": semantic_summary(args.kind, args.status) if decision["decision"] != "suppress" else None,
                  "kind": args.kind, "status": args.status, "decision": decision["decision"]}
    else:
        result = decide(args.kind, args.status, args.risk, args.external, args.decision_needed, args.changed, args.first_use)
    if args.json:
        print(json.dumps(result, ensure_ascii=True, separators=(",", ":")))
    elif args.command == "check":
        print(result["decision"])
    elif args.command == "summary":
        if args.status != "success":
            print("required work did not complete")
    else:
        print("saved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
