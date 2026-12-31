"""Validate the direct-dependency and pinned-lock split without third parties."""
import argparse
import json
import re
from pathlib import Path

PINNED = re.compile(r"^([A-Za-z0-9_.-]+)==([^#\s]+)(?:\s+#.*)?$")


def read_requirements(path):
    entries = {}
    errors = []
    if not path.is_file():
        return entries, [f"missing:{path}"]
    for line_no, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = PINNED.match(line)
        if not match:
            errors.append(f"{path.name}:{line_no}:unfixed:{line}")
            continue
        name, version = match.groups()
        key = name.lower()
        if key in entries:
            errors.append(f"{path.name}:{line_no}:duplicate:{name}")
        entries[key] = {"name": name, "version": version, "line": line_no}
    return entries, errors


def check(root):
    root = Path(root).resolve()
    direct, direct_errors = read_requirements(root / "requirements-test.in")
    locked, locked_errors = read_requirements(root / "requirements-test.txt")
    errors = [*direct_errors, *locked_errors]
    missing = []
    for key, item in direct.items():
        if key not in locked:
            missing.append(item["name"])
        elif locked[key]["version"] != item["version"]:
            errors.append(f"version-drift:{item['name']}:{item['version']}!={locked[key]['version']}")
    return {
        "valid": not errors and not missing,
        "direct": sorted(item["name"] for item in direct.values()),
        "locked": sorted(item["name"] for item in locked.values()),
        "missing_from_lock": sorted(missing),
        "errors": errors,
        "scope": "Direct test requirements versus the pinned test lock file",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = check(args.root)
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else
          ("dependency-lock=PASS" if result["valid"] else "dependency-lock=FAIL"))
    return 0 if result["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
