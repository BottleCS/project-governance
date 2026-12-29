"""Safe restic facade. It never prints repository passwords or secret values."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

def run(args):
    repository = args.repository or os.environ.get("RESTIC_REPOSITORY")
    if not repository:
        raise SystemExit("RESTIC_REPOSITORY or --repository is required")
    base = ["restic", "-r", repository]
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
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        print("restic 未安装或不在 PATH 中", file=sys.stderr)
        return 127
    if result.stdout:
        print(result.stdout)
    if result.returncode and result.stderr:
        print(result.stderr, end="")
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
