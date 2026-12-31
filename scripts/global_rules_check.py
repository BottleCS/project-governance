"""Verify that the workspace global AGENTS.md contains active governance rules."""
import argparse
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
REQUIRED_SECTIONS = {
    "intent": "\u5f53\u524d\u610f\u56fe\u4e0e\u6388\u6743",
    "conflicts": "\u89c4\u5219\u51b2\u7a81\u5904\u7406",
    "errors": "\u9519\u8bef\u8bb0\u5f55\u4e0e\u603b\u7ed3\u673a\u5236",
    "error_structure": "\u9519\u8bef\u8d26\u672c\u7ed3\u6784",
    "change_gate": "\u6267\u884c\u4e2d\u9700\u6c42\u53d8\u66f4",
    "output_policy": "\u8f93\u51fa\u89c4\u5219",
    "success_silence": "\u7528\u6237\u5df2\u660e\u786e\u8981\u6c42\u6210\u529f\u9ed8\u8ba4\u9759\u9ed8",
    "confidence": "\u65b9\u6848\u7f6e\u4fe1\u5ea6",
    "output_semantics": "\u63d0\u4ea4\u54c8\u5e0c",
    "stage_output": "\u9636\u6bb5\u6027\u8f93\u51fa\u4e0e\u5e76\u884c\u5de5\u4f5c\u6d41",
    "read_on_demand": "\u6309\u9700\u8bfb\u53d6",
}


def default_rule_file():
    for parent in (ROOT, *ROOT.parents):
        candidate = parent / "AGENTS.md"
        if candidate.is_file():
            return candidate
    return ROOT / "AGENTS.md"


def check(path):
    path = Path(path).expanduser().resolve()
    result = {
        "status": "failed",
        "path": str(path),
        "utf8": False,
        "version": None,
        "required_sections": {},
        "missing_sections": [],
        "issues": [],
    }
    if not path.is_file():
        result["issues"].append("missing-file")
        return result
    raw = path.read_bytes()
    if b"\x00" in raw:
        result["issues"].append("nul-byte")
    try:
        text = raw.decode("utf-8-sig")
        result["utf8"] = True
    except UnicodeDecodeError as exc:
        result["issues"].append(f"invalid-utf8-at-{exc.start}")
        return result
    if "\ufffd" in text:
        result["issues"].append("replacement-character")
    match = re.search(r"global-codex-rules-version:\s*([0-9]+(?:\.[0-9]+)*)", text)
    if match:
        result["version"] = match.group(1)
    else:
        result["issues"].append("missing-version")
    result["required_sections"] = {
        key: marker in text for key, marker in REQUIRED_SECTIONS.items()
    }
    result["missing_sections"] = [
        key for key, present in result["required_sections"].items() if not present
    ]
    if result["missing_sections"]:
        result["issues"].append("missing-required-section")
    result["status"] = "passed" if not result["issues"] else "failed"
    return result


def main():
    parser = argparse.ArgumentParser(description="Check the active global AGENTS.md rules")
    parser.add_argument("--file", default=str(default_rule_file()))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = check(args.file)
    if args.json:
        print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print(f"global-rules={result['status']} version={result['version']} missing={len(result['missing_sections'])}")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
