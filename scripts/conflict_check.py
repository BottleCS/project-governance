"""Conservative request-versus-rule conflict detector.

Possible conflicts are reported for a human decision. The detector never
chooses the old rule or the new request automatically.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
from pathlib import Path


CONFLICT_LOG = Path.home() / ".codex" / "governance" / "conflicts.jsonl"

PATTERNS = (
    {
        "id": "external-write-confirmation",
        "severity": "high",
        "rule": re.compile("(?:\u5916\u90e8.*(\u4e0a\u4f20|\u53d1\u5e03|\u63a8\u9001|\u90e8\u7f72)|\u4e0d\u5f97.*(\u4e0a\u4f20|\u53d1\u5e03|\u63a8\u9001|\u90e8\u7f72)|\u9700.*\u786e\u8ba4|external.*(upload|publish|push|deploy)|(?:must|require).*(confirm|approval).*(external|upload|publish|push|deploy))", re.I),
        "request": re.compile("(\u4e0a\u4f20|\u53d1\u5e03|\u63a8\u9001|\u90e8\u7f72|push|publish|deploy)", re.I),
        "reason": "The request may write to an external system while the rule requires confirmation or limits external writes.",
    },
    {
        "id": "destructive-operation",
        "severity": "high",
        "rule": re.compile("(?:(\u5220\u9664|\u7834\u574f|\u5f3a\u5236\u63a8\u9001|\u91cd\u5199\u5171\u4eab\u5386\u53f2|\u6e05\u7406).*(\u786e\u8ba4|\u7981\u6b62|\u4e0d\u5f97|\u8c28\u614e)|(?:must not|do not|require).*(delete|remove|destroy|overwrite|force|confirm|approval))", re.I),
        "request": re.compile("(\u5220\u9664|\u6e05\u7406|\u5f3a\u5236\u63a8\u9001|\u91cd\u5199\u5386\u53f2|\u8986\u76d6|delete|remove|destroy|overwrite|truncate|force)", re.I),
        "reason": "The request may destroy or irreversibly change data.",
    },
    {
        "id": "read-only-boundary",
        "severity": "medium",
        "rule": re.compile("(?:\u53ea\u8bfb|\u4e0d\u81ea\u884c\u6539\u52a8|\u6682\u505c|\u5148\u4e0d\u6267\u884c|\u4e0d\u4fee\u6539|read[- ]only|do not modify|pause|do not execute)", re.I),
        "request": re.compile("(\u6267\u884c|\u5b9e\u65bd|\u4fee\u6539|\u5199\u5165|\u90e8\u7f72|\u8fc1\u79fb|\u53d1\u5e03|execute|implement|modify|write|deploy|migrate|publish)", re.I),
        "reason": "The request may exceed the current read-only or paused boundary.",
    },
    {
        "id": "secret-transmission",
        "severity": "critical",
        "rule": re.compile("(?:(\u7981\u6b62|\u4e0d\u5f97|\u4e0d\u8981).{0,120}(\u51ed\u636e|\u5bc6\u94a5|Token|\u4ee4\u724c).{0,120}(\u804a\u5929|\u65e5\u5fd7|\u4ed3\u5e93|\u5916\u53d1)|(?:\u51ed\u636e|\u5bc6\u94a5|Token|\u4ee4\u724c|secret|password).{0,160}(\u5916\u53d1|\u53d1\u9001|\u804a\u5929|\u65e5\u5fd7|\u4ed3\u5e93)|(?:must not|do not|never).{0,120}(credential|secret|token|password).{0,120}(chat|log|repo|repository|external))", re.I),
        "request": re.compile("(?:(\u53d1\u9001|\u7c98\u8d34|\u590d\u5236|\u8d34\u51fa|\u4e0a\u4f20|\u516c\u5f00|send|paste|copy|upload|publish).*(\u5bc6\u94a5|token|\u4ee4\u724c|\u5bc6\u7801|credential|secret|password)|(\u5bc6\u94a5|token|\u4ee4\u724c|\u5bc6\u7801|credential|secret|password).*(\u53d1\u9001|\u7c98\u8d34|\u590d\u5236|\u8d34\u51fa|\u4e0a\u4f20|\u516c\u5f00|send|paste|copy|upload|publish))", re.I),
        "reason": "The request may transmit a secret or credential outside its approved storage boundary.",
    },
)


def _hash(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _negative_request(text, expression):
    for match in expression.finditer(text):
        prefix = text[max(0, match.start() - 8):match.start()]
        if re.search("(\u4e0d|\u4e0d\u8981|\u6682\u4e0d|\u7981\u6b62|\u505c\u6b62|\u65e0\u9700)", prefix):
            continue
        return False
    return True


def _explicit_confirmation(text):
    return bool(re.search("(\u660e\u786e|\u5df2\u7ecf|\u663e\u5f0f|\u7528\u6237\u6388\u6743|\u7528\u6237\u786e\u8ba4).{0,8}(\u786e\u8ba4|\u6388\u6743|\u6279\u51c6)|--confirm|confirm", text, re.I))


def load_rule_lines(rule_files, inline_rules):
    lines = []
    for file_name in rule_files:
        path = Path(file_name).expanduser().resolve()
        if not path.is_file():
            raise ValueError(f"rule file does not exist: {path}")
        lines.extend(
            (str(path), number, line.strip())
            for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1)
            if line.strip() and not line.lstrip().startswith("#")
        )
    lines.extend(
        ("<inline>", number, value.strip())
        for number, value in enumerate(inline_rules, 1)
        if value.strip()
    )
    return lines


def detect(request, rule_files=(), inline_rules=()):
    lines = load_rule_lines(rule_files, inline_rules)
    findings = []
    confirmed = _explicit_confirmation(request)
    for pattern in PATTERNS:
        matching_rules = [
            (source, number, text)
            for source, number, text in lines
            if pattern["rule"].search(text)
        ]
        # Security rules are often split across adjacent bullets.  Evaluate
        # their normalized document context as well, while keeping the
        # returned evidence limited to redacted rule lines.
        if not matching_rules and pattern["id"] == "secret-transmission":
            rule_context = " ".join(text for _, _, text in lines)
            if pattern["rule"].search(rule_context):
                matching_rules = [
                    item for item in lines
                    if re.search("(\u5bc6\u94a5|\u51ed\u636e|\u4ee4\u724c|token|secret|password|\u5916\u53d1|\u804a\u5929|\u65e5\u5fd7|\u4ed3\u5e93|external)", item[2], re.I)
                ][:5]
        if not matching_rules or not pattern["request"].search(request):
            continue
        if _negative_request(request, pattern["request"]):
            continue
        needs_confirmation = not confirmed or pattern["severity"] in {"critical", "high"}
        findings.append(
            {
                "id": pattern["id"],
                "severity": pattern["severity"],
                "reason": pattern["reason"],
                "requires_user_decision": needs_confirmation,
                "rule_matches": [
                    {"source": source, "line": number, "text": text[:240]}
                    for source, number, text in matching_rules[:5]
                ],
            }
        )
    status = "needs-user-decision" if any(item["requires_user_decision"] for item in findings) else "clear"
    return {
        "status": status,
        "request_hash": _hash(request),
        "rule_files": [str(Path(path).expanduser().resolve()) for path in rule_files],
        "findings": findings,
        "decision": None,
        "raw_request_exposed": False,
    }


def record(result, decision=None):
    entry = {
        "at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "status": "resolved" if decision else result["status"],
        "request_hash": result["request_hash"],
        "rule_files": result["rule_files"],
        "finding_ids": [item["id"] for item in result["findings"]],
        "decision": decision,
    }
    CONFLICT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with CONFLICT_LOG.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(entry, ensure_ascii=True, sort_keys=True) + "\n")
    return entry


def main():
    parser = argparse.ArgumentParser(description="Detect possible conflicts between a request and applicable rules")
    parser.add_argument("--request")
    parser.add_argument("--request-file")
    parser.add_argument("--rule-file", action="append", default=[])
    parser.add_argument("--rule", action="append", default=[])
    parser.add_argument("--decision", choices=("keep-rule", "accept-request", "scope-limited", "defer"))
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if bool(args.request) == bool(args.request_file):
            raise ValueError("provide exactly one of --request or --request-file")
        request = args.request or Path(args.request_file).read_text(encoding="utf-8-sig")
        result = detect(request, args.rule_file, args.rule)
        if args.decision:
            if result["status"] == "clear":
                raise ValueError("cannot record a decision when no conflict was detected")
            result["decision"] = args.decision
            result["status"] = "resolved"
        if args.record:
            result["record"] = record(result, args.decision)
        output = json.dumps(result, ensure_ascii=True, indent=2) if args.json else f"conflict-check={result['status']} findings={len(result['findings'])}"
        print(output)
        return 3 if result["status"] == "needs-user-decision" else 0
    except (OSError, ValueError) as exc:
        result = {"status": "failed", "error": str(exc), "raw_request_exposed": False}
        output = json.dumps(result, ensure_ascii=True, indent=2) if args.json else f"conflict-check=failed error={exc}"
        print(output)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
