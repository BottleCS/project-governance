"""Run a local, dependency-free governance snapshot and rollback drill."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def run(*args):
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/gov.py"), *args, "--json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result


def drill():
    root = Path(tempfile.mkdtemp(prefix="governance-recovery-drill-"))
    try:
        initialized = run("project", "init", str(root))
        if initialized.returncode != 0:
            return {"status": "failed", "stage": "init", "stderr": initialized.stderr.strip()}, 2
        try:
            first = json.loads(initialized.stdout)
            snapshot = first["backup"]
        except (ValueError, KeyError, TypeError) as exc:
            return {"status": "failed", "stage": "init-output", "error": str(exc)}, 2
        rolled_back = run("project", "rollback", str(root), "--backup", snapshot)
        remaining = [str(path.relative_to(root)) for path in root.rglob("*") if path.is_file()]
        if rolled_back.returncode != 0 or remaining:
            return {
                "status": "failed",
                "stage": "rollback",
                "rollback_returncode": rolled_back.returncode,
                "remaining": remaining,
                "stderr": rolled_back.stderr.strip(),
            }, 2
        try:
            second = json.loads(rolled_back.stdout)
            rollback_snapshot = second.get("backup")
        except ValueError:
            rollback_snapshot = None
        return {
            "status": "passed",
            "snapshot": snapshot,
            "rollback_snapshot": rollback_snapshot,
            "created_count": len(first.get("results", [])),
            "remaining": [],
            "scope": "Local governance files only. No external upload or restic repository access.",
        }, 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result, code = drill()
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else f"recovery-drill={result['status']}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
