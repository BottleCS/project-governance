"""Safe restic facade. It never prints repository passwords or secret values."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from tool_locator import resolve_private_binary

LOCAL_ROOT = Path.home() / ".codex" / "tools" / "restic"


def resolve_binary(requested=None):
    """Resolve an explicit binary, PATH entry, or private local install."""
    requested = requested or os.environ.get("RESTIC_BIN", "restic")
    return resolve_private_binary(requested, LOCAL_ROOT, ("restic.exe", "restic"))


def run(args):
    repository = args.repository or os.environ.get("RESTIC_REPOSITORY")
    if not repository:
        raise SystemExit("RESTIC_REPOSITORY or --repository is required")
    binary = resolve_binary()
    if not binary:
        print(f"restic is not installed or is not available. Install under {LOCAL_ROOT} or set RESTIC_BIN.", file=sys.stderr)
        return 127
    base = [str(binary), "-r", repository]
    if args.action == "create":
        if not args.source:
            raise SystemExit("--source is required for create")
        cmd = base + ["backup", str(Path(args.source).resolve()), "--tag", "project-governance"]
    elif args.action == "list":
        cmd = base + ["snapshots", "--json"]
    elif args.action == "restore":
        if not args.snapshot or not args.target:
            raise SystemExit("--snapshot and --target are required for restore")
        cmd = base + ["restore", args.snapshot, "--target", str(Path(args.target).resolve())]
    else:
        if not args.snapshot or not args.target:
            raise SystemExit("--snapshot and --target are required for drill")
        cmd = base + ["restore", args.snapshot, "--target", str(Path(args.target).resolve()), "--verify"]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.stdout:
        print(result.stdout.replace(repository, "<repository>"))
    if result.returncode and result.stderr:
        print(result.stderr.replace(repository, "<repository>"), end="")
    return result.returncode

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["create", "list", "restore", "drill"])
    parser.add_argument("path", nargs="?")
    parser.add_argument("--repository")
    parser.add_argument("--source")
    parser.add_argument("--snapshot")
    parser.add_argument("--target")
    args = parser.parse_args()
    return run(args)

if __name__ == "__main__":
    raise SystemExit(main())
