"""Unified command facade for project-governance 4.x.
The legacy governance.py interface remains supported for compatibility.
"""
import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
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
    parser.add_argument("--repository")
    parser.add_argument("--source")
    parser.add_argument("--snapshot")
    parser.add_argument("--target")
    args, extra = parser.parse_known_args()
    if args.group == "test":
        cmd = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"]
        return subprocess.call(cmd, cwd=CLI.parent.parent)
    if args.group == "backup" and args.action in {"create", "list", "restore", "drill"}:
        cmd = [sys.executable, str(ROOT / "backup.py"), args.action, *args.paths]
        for key in ("repository", "source", "snapshot", "target"):
            value = getattr(args, key)
            if value:
                cmd.extend([f"--{key}", value])
        cmd.extend(extra)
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
    if args.recursive and args.action == "portfolio" and len(paths) > 1:
        reports = []
        with ThreadPoolExecutor(max_workers=min(8, len(paths))) as pool:
            jobs = {pool.submit(subprocess.run, [*cmd, "--", path], cwd=CLI.parent.parent,
                                capture_output=True, text=True): path for path in paths}
            for job in as_completed(jobs):
                result = job.result()
                if result.stdout.strip():
                    reports.append(json.loads(result.stdout))
        print(json.dumps({"projects": reports, "count": len(reports)}, ensure_ascii=False, indent=2))
        return 0 if all(not item.get("manifest", {}).get("risks") for item in reports) else 2
    cmd.extend(paths)
    return subprocess.call(cmd, cwd=CLI.parent.parent)

if __name__ == "__main__":
    raise SystemExit(main())
