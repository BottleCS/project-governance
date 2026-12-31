"""Check GitHub Actions references for immutable commit pins."""
import argparse
import json
import re
from pathlib import Path


USES = re.compile(r"^\s*-?\s*uses:\s*([^@\s]+)@([^\s#]+)")
SHA = re.compile(r"^[0-9a-fA-F]{40}$")


def check(root):
    root = Path(root).resolve()
    workflow_dir = root / ".github" / "workflows"
    findings = []
    files = sorted(workflow_dir.glob("*.y*ml")) if workflow_dir.is_dir() else []
    for path in files:
        for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            match = USES.match(line)
            if not match or match.group(1).startswith("./"):
                continue
            ref = match.group(2)
            if not SHA.fullmatch(ref):
                findings.append({"file": str(path.relative_to(root)), "line": line_no,
                                 "action": match.group(1), "ref": ref, "risk": "unpinned-action"})
    return {"valid": not findings, "workflows": [str(p.relative_to(root)) for p in files],
            "findings": findings, "scope": "Third-party GitHub Actions must use a 40-character commit SHA"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = check(args.root)
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else
          ("workflow-pins=PASS" if result["valid"] else "workflow-pins=FAIL"))
    return 0 if result["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
