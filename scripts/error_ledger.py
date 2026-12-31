"""Private error ledger with actionable summaries.

The ledger is deliberately outside any project repository. Entries are
expected to be sanitized before recording and are redacted once more for
common token-shaped values.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re


LEDGER = Path.home() / ".codex" / "governance" / "errors.jsonl"
INDEX = Path.home() / ".codex" / "governance" / "errors-index.json"
RULES_INDEX = Path.home() / ".codex" / "governance" / "learning-rules.json"
PRACTICE_LOG = Path.home() / ".codex" / "governance" / "learning-practice.jsonl"
SECRET_PATTERNS = [
    re.compile(r"\bgho_[A-Za-z0-9_\-]+\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_\-]+\b"),
    re.compile(r"(?i)\b(password|passwd|token|secret|private[_-]?key)\s*[:=]\s*[^\s,;]+"),
]
FAMILY_PATTERNS = (
    ("windows-encoding", re.compile(r"(?i)(encoding|utf-8|mojibake|question mark|replacement character|powershell json)")),
    ("shell-boundary", re.compile(r"(?i)(powershell|shell|here-document|wildcard|pipeline|argument)")),
    ("backup-recovery", re.compile(r"(?i)(restic|restore|backup|timestamp)")),
    ("governance-rules", re.compile(r"(?i)(rule|agents|conflict|manifest|catalog)")),
    ("testing", re.compile(r"(?i)(test|assert|unittest|resourcewarning|harness)")),
    ("security-secrets", re.compile(r"(?i)(secret|token|gitleaks|credential|password)")),
    ("performance", re.compile(r"(?i)(performance|timing|slow|cache|scan)")),
)
FAMILY_PRIORITY = {
    "security-secrets": 100,
    "backup-recovery": 90,
    "governance-rules": 80,
    "windows-encoding": 70,
    "shell-boundary": 60,
    "testing": 50,
    "performance": 40,
    "other": 30,
}


def sanitize(value):
    if isinstance(value, dict):
        return {str(key): sanitize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    if not isinstance(value, str):
        return value
    for pattern in SECRET_PATTERNS:
        value = pattern.sub("<redacted>", value)
    return value


def learning_view(entry):
    """Add a compact learning record without exposing raw conversation data."""
    value = dict(entry)
    steps = value.get("corrective_steps") or []
    value["learning"] = {
        "purpose": value.get("purpose") or value.get("why_it_matters") or value.get("symptom"),
        "original_problem": value.get("original_problem") or value.get("symptom"),
        "why_it_matters": value.get("why_it_matters") or value.get("root_cause"),
        "reusable_lesson": value.get("reusable_lesson") or value.get("lesson") or (steps[0] if steps else None),
        "verification": value.get("verification") or "Re-run corrective_steps and compare acceptance evidence.",
        "applicability": value.get("applicability") or value.get("scope"),
        "confidence": float(value.get("confidence", 0.4)),
        "goal_status": value.get("goal_status") or ("achieved" if str(value.get("status", "")).lower() in {"resolved", "verified"} else "unknown"),
    }
    return value


def lifecycle_key(entry):
    """Group an error and its later resolution without deleting raw events."""
    return (str(entry.get("title") or ""), str(entry.get("scope") or ""))


def family_for(entry):
    text = " ".join(str(entry.get(key, "")) for key in ("title", "symptom", "root_cause", "scope"))
    for family, pattern in FAMILY_PATTERNS:
        if pattern.search(text):
            return family
    return "other"


def priority_for(group):
    """Rank practice candidates by impact, repetition and recent failure."""
    base = FAMILY_PRIORITY.get(group["family"], 30)
    frequency = min(20, int(group.get("count", 0)) * 2)
    regressions = min(25, int(group.get("failed_count", 0)) * 5)
    return min(100, base + frequency + regressions)


def branch_id(family, scope):
    digest = hashlib.sha256(str(scope).encode("utf-8")).hexdigest()[:8]
    return f"{family}-{digest}"


def consolidate(ledger=LEDGER, index=INDEX):
    """Build a private non-linear index while retaining the append-only ledger."""
    ledger = Path(ledger)
    index = Path(index)
    groups = {}
    entries = []
    if ledger.is_file():
        for line_number, line in enumerate(ledger.read_text(encoding="utf-8").splitlines(), 1):
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(entry, dict):
                continue
            entries.append(entry)
            family = family_for(entry)
            group = groups.setdefault(family, {
                "family": family,
                "count": 0,
                "records": [],
                "titles": [],
                "lessons": [],
                "latest": None,
                "verified_count": 0,
                "failed_count": 0,
                "purpose": None,
                "original_problem": None,
                "branches": {},
            })
            group["count"] += 1
            group["records"].append(line_number)
            if entry.get("title") and entry["title"] not in group["titles"]:
                group["titles"].append(entry["title"])
            lesson = learning_view(entry)["learning"].get("reusable_lesson")
            if lesson and lesson not in group["lessons"]:
                group["lessons"].append(lesson)
            group["latest"] = entry
            status = str(entry.get("status", "")).lower()
            if status in {"resolved", "verified"}:
                group["verified_count"] += 1
            if status in {"failed", "unresolved", "reopened"}:
                group["failed_count"] += 1
            view = learning_view(entry)["learning"]
            group["purpose"] = group["purpose"] or view["purpose"]
            group["original_problem"] = group["original_problem"] or view["original_problem"]
            scope = str(entry.get("scope") or "unspecified")
            branch = group["branches"].setdefault(scope, {
                "branch_id": branch_id(family, scope),
                "scope": scope,
                "count": 0,
                "records": [],
                "verified_count": 0,
                "failed_count": 0,
                "lessons": [],
                "purpose": view["purpose"],
                "original_problem": view["original_problem"],
            })
            branch["count"] += 1
            branch["records"].append(line_number)
            if status in {"resolved", "verified"}:
                branch["verified_count"] += 1
            if status in {"failed", "unresolved", "reopened"}:
                branch["failed_count"] += 1
            lesson = view["reusable_lesson"]
            if lesson and lesson not in branch["lessons"]:
                branch["lessons"].append(lesson)
    for group in groups.values():
        group["priority"] = priority_for(group)
        group["branches"] = sorted(group["branches"].values(), key=lambda item: item["scope"])
    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": str(ledger),
        "total_records": len(entries),
        "groups": sorted(groups.values(), key=lambda item: (-item["priority"], -item["count"], item["family"])),
    }
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def _read_json(path, default):
    path = Path(path)
    if not path.is_file():
        return default
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return default
    return value


def extract_rules(ledger=LEDGER, rules_path=RULES_INDEX):
    """Extract purpose-aware rule candidates from grouped private errors."""
    grouped = consolidate(ledger, Path(rules_path).with_name("errors-index.json"))
    previous = _read_json(rules_path, {"rules": {}})
    existing = previous.get("rules", {}) if isinstance(previous, dict) else {}
    rules = {}
    for group in grouped["groups"]:
        rule_id = group["family"]
        old = existing.get(rule_id, {})
        baseline = 0.35 + min(group["verified_count"], 5) * 0.05 - min(group["failed_count"], 3) * 0.1
        prior_confidence = old.get("confidence")
        if prior_confidence is not None and (old.get("verified_practices", 0) or old.get("last_outcome")):
            confidence = float(prior_confidence)
        else:
            confidence = max(0.1, min(0.6, baseline))
        extracted_branches = []
        lesson_counts = Counter()
        old_branches = old.get("branches", {}) if isinstance(old.get("branches", {}), dict) else {
            item.get("branch_id"): item for item in old.get("branches", [])
        }
        for branch in group.get("branches", []):
            previous_branch = old_branches.get(branch["branch_id"], {})
            branch_baseline = 0.35 + min(branch["verified_count"], 5) * 0.05 - min(branch["failed_count"], 3) * 0.1
            branch_confidence = float(previous_branch.get("confidence", max(0.1, min(0.6, branch_baseline))))
            for lesson in branch["lessons"]:
                lesson_counts[lesson] += 1
            extracted_branches.append({
                "branch_id": branch["branch_id"],
                "scope": branch["scope"],
                "purpose": previous_branch.get("purpose") or branch["purpose"],
                "original_problem": previous_branch.get("original_problem") or branch["original_problem"],
                "confidence": round(max(0.1, min(0.95, branch_confidence)), 3),
                "evidence_count": branch["count"],
                "verified_practices": int(previous_branch.get("verified_practices", 0)),
                "failed_practices": int(previous_branch.get("failed_practices", 0)),
                "goal_status": previous_branch.get("goal_status") or "needs-practice",
                "lessons": branch["lessons"][:10],
            })
        rules[rule_id] = {
            "rule_id": rule_id,
            "purpose": old.get("purpose") or group.get("purpose") or f"Reduce recurring {rule_id} failures.",
            "original_problem": old.get("original_problem") or group.get("original_problem"),
            "confidence": round(max(0.1, min(0.95, confidence)), 3),
            "evidence_count": group["count"],
            "verified_practices": int(old.get("verified_practices", 0)),
            "failed_practices": int(old.get("failed_practices", 0)),
            "goal_status": old.get("goal_status") if old.get("goal_status") not in {None, "unknown"} else ("needs-review" if group["failed_count"] else "needs-practice"),
            "applicability": old.get("applicability") or rule_id,
            "priority": group["priority"],
            "lessons": group["lessons"][:10],
            "common_steps": [lesson for lesson, count in lesson_counts.items() if count >= 2],
            "branches": extracted_branches,
        }
    result = {"updated_at": datetime.now(timezone.utc).isoformat(), "source": str(ledger), "rules": rules}
    rules_path = Path(rules_path)
    rules_path.parent.mkdir(parents=True, exist_ok=True)
    rules_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def practice_rule(rule_id, outcome, evidence, rules_path=RULES_INDEX, practice_log=PRACTICE_LOG, branch_id_value=None):
    """Adjust confidence only after a real scenario records its outcome."""
    if outcome not in {"verified", "failed", "inconclusive"}:
        raise ValueError("outcome must be verified, failed or inconclusive")
    data = _read_json(rules_path, None) or extract_rules(rules_path=rules_path)
    rules = data.setdefault("rules", {})
    if rule_id not in rules:
        raise ValueError(f"unknown rule: {rule_id}")
    rule = rules[rule_id]
    target = rule
    if branch_id_value:
        target = next((item for item in rule.get("branches", []) if item.get("branch_id") == branch_id_value), None)
        if target is None:
            raise ValueError(f"unknown branch: {branch_id_value}")
    delta = {"verified": 0.1, "failed": -0.15, "inconclusive": -0.03}[outcome]
    target["confidence"] = round(max(0.1, min(0.95, float(target.get("confidence", 0.4)) + delta)), 3)
    target["evidence_count"] = int(target.get("evidence_count", 0)) + 1
    key = "verified_practices" if outcome == "verified" else "failed_practices" if outcome == "failed" else None
    if key:
        target[key] = int(target.get(key, 0)) + 1
    target["goal_status"] = "achieved" if outcome == "verified" else "needs-review" if outcome == "failed" else "unknown"
    target["last_outcome"] = outcome
    target["last_evidence"] = sanitize(evidence)
    rule["last_practice_branch"] = branch_id_value
    data["updated_at"] = datetime.now(timezone.utc).isoformat()
    rules_path = Path(rules_path)
    rules_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    practice_log = Path(practice_log)
    practice_log.parent.mkdir(parents=True, exist_ok=True)
    event = {"at": data["updated_at"], "rule_id": rule_id, "branch_id": branch_id_value, "outcome": outcome,
             "confidence_delta": delta, "confidence": target["confidence"], "evidence": sanitize(evidence)}
    with practice_log.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
    return target


def record(entry, ledger=LEDGER):
    if not isinstance(entry, dict):
        raise ValueError("error entry must be an object")
    required = ["title", "symptom", "root_cause", "corrective_steps", "scope", "status", "source"]
    missing = [key for key in required if not entry.get(key)]
    if missing:
        raise ValueError("missing fields: " + ", ".join(missing))
    if not isinstance(entry["corrective_steps"], list):
        raise ValueError("corrective_steps must be a list")
    clean = sanitize(entry)
    clean["recorded_at"] = datetime.now(timezone.utc).isoformat()
    ledger = Path(ledger)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(clean, ensure_ascii=False, sort_keys=True) + "\n")
    return clean


def summarize(ledger=LEDGER):
    ledger = Path(ledger)
    entries = []
    malformed = 0
    if ledger.is_file():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                malformed += 1
                continue
            if isinstance(value, dict):
                entries.append(value)
            else:
                malformed += 1
    latest = {}
    for item in entries:
        latest[lifecycle_key(item)] = item
    unresolved = [item for item in latest.values() if str(item.get("status", "")).lower() not in {"resolved", "closed", "verified", "accepted", "obsolete"}]
    actionable = [item for item in entries if item.get("corrective_steps")]
    return {
        "ledger": str(ledger),
        "count": len(entries),
        "unresolved": len(unresolved),
        "actionable": len(actionable),
        "malformed": malformed,
        "latest": entries[-10:],
        "next_step": "Review unresolved entries, execute corrective_steps, then mark status resolved or verified.",
    }


def search(query, ledger=LEDGER, limit=10):
    """Return recent actionable records related to a new task or symptom."""
    ledger = Path(ledger)
    query_terms = [term for term in re.findall(r"[\w.-]+", str(query).lower()) if len(term) > 1]
    matches = []
    if ledger.is_file() and query_terms:
        for line in ledger.read_text(encoding="utf-8").splitlines():
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(entry, dict):
                continue
            haystack = json.dumps(entry, ensure_ascii=False).lower()
            score = sum(term in haystack for term in query_terms)
            if score:
                matches.append((score, learning_view(entry)))
    matches.sort(key=lambda item: (item[0], item[1].get("recorded_at", "")), reverse=True)
    return {"query": str(query), "count": len(matches), "matches": [entry for _, entry in matches[:limit]]}


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    record_parser = sub.add_parser("record")
    record_parser.add_argument("--json", required=True, dest="payload")
    record_parser.add_argument("--ledger", default=str(LEDGER))
    summary_parser = sub.add_parser("summary")
    summary_parser.add_argument("--ledger", default=str(LEDGER))
    summary_parser.add_argument("--json", action="store_true")
    search_parser = sub.add_parser("search")
    search_parser.add_argument("--query", required=True)
    search_parser.add_argument("--ledger", default=str(LEDGER))
    search_parser.add_argument("--limit", type=int, default=10)
    search_parser.add_argument("--json", action="store_true")
    consolidate_parser = sub.add_parser("consolidate")
    consolidate_parser.add_argument("--ledger", default=str(LEDGER))
    consolidate_parser.add_argument("--index", default=str(INDEX))
    consolidate_parser.add_argument("--json", action="store_true")
    extract_parser = sub.add_parser("extract")
    extract_parser.add_argument("--ledger", default=str(LEDGER))
    extract_parser.add_argument("--rules", default=str(RULES_INDEX))
    extract_parser.add_argument("--json", action="store_true")
    practice_parser = sub.add_parser("practice")
    practice_parser.add_argument("--rule-id", required=True)
    practice_parser.add_argument("--outcome", choices=("verified", "failed", "inconclusive"), required=True)
    practice_parser.add_argument("--evidence", required=True)
    practice_parser.add_argument("--branch")
    practice_parser.add_argument("--rules", default=str(RULES_INDEX))
    practice_parser.add_argument("--log", default=str(PRACTICE_LOG))
    practice_parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.command == "record":
        try:
            entry = json.loads(args.payload)
            result = record(entry, args.ledger)
        except (ValueError, json.JSONDecodeError) as exc:
            print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=True))
            return 2
        print(json.dumps({"status": "recorded", "entry": result}, ensure_ascii=True, indent=2))
        return 0
    if args.command == "summary":
        result = summarize(args.ledger)
        print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else
              f"errors={result['count']} unresolved={result['unresolved']} actionable={result['actionable']}")
        return 0 if not result["malformed"] else 2
    if args.command == "consolidate":
        result = consolidate(args.ledger, args.index)
        print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else
              f"groups={len(result['groups'])} records={result['total_records']}")
        return 0
    if args.command == "extract":
        result = extract_rules(args.ledger, args.rules)
        print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else
              f"rules={len(result['rules'])}")
        return 0
    if args.command == "practice":
        result = practice_rule(args.rule_id, args.outcome, args.evidence, args.rules, args.log, args.branch)
        print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else
              f"rule={result['rule_id']} confidence={result['confidence']} goal={result['goal_status']}")
        return 0
    result = search(args.query, args.ledger, max(1, args.limit))
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else
          f"matches={result['count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
