"""Unified command facade for project-governance 4.x.
The legacy governance.py interface remains supported for compatibility.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLI = ROOT / "governance.py"
GROUPS = {
    "project": {"init", "check", "update", "rollback"},
    "config": {"validate"},
    "inspect": {"source", "health", "portfolio", "conflicts"},
    "security": {"secrets"},
    "backup": {"verify"},
}

def main():
    parser = argparse.ArgumentParser(description="Unified project governance commands")
    parser.add_argument("group", choices=[*GROUPS, "test"])
    parser.add_argument("action", nargs="?")
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--recursive", action="store_true")
    args, extra = parser.parse_known_args()
    if args.group == "test":
        cmd = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"]
        return subprocess.call(cmd, cwd=CLI.parent.parent)
    if args.action not in GROUPS[args.group]:
        parser.error(f"action must be one of: {', '.join(sorted(GROUPS[args.group]))}")
    if not args.paths:
        args.paths = ["."]
    paths = args.paths
    if args.recursive and args.action == "portfolio":
        root = Path(paths[0]).resolve()
        paths = sorted({str(p.parent.parent) for p in root.rglob(".agents/project.yaml")})
        if not paths:
            paths = [str(root)]
    cmd = [sys.executable, str(CLI), args.action]
    if args.json:
        cmd.append("--json")
    cmd.extend(extra)
    cmd.append("--")
    cmd.extend(paths)
    return subprocess.call(cmd, cwd=CLI.parent.parent)

if __name__ == "__main__":
    raise SystemExit(main())
