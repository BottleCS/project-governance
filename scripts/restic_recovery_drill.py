"""Exercise a real restic backup, check, restore and content verification."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from tool_locator import resolve_private_binary


LOCAL_ROOT = Path.home() / ".codex" / "tools" / "restic"


def resolve_binary(requested="restic"):
    return resolve_private_binary(requested, LOCAL_ROOT, ("restic.exe", "restic"))


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def run(binary, repository, password, *args, cwd=None):
    env = os.environ.copy()
    env["RESTIC_REPOSITORY"] = str(repository)
    env["RESTIC_PASSWORD"] = password
    return subprocess.run(
        [str(binary), *args],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=cwd,
    )


def drill(binary):
    resolved = resolve_binary(binary)
    if not resolved:
        return {"status": "unavailable", "error": f"restic binary not found: {binary}",
                "install_hint": str(LOCAL_ROOT)}, 127
    binary = Path(resolved)
    root = Path(tempfile.mkdtemp(prefix="governance-restic-drill-"))
    repository = root / "repository"
    source = root / "source"
    restored = root / "restored"
    password = "governance-restic-drill-only"
    try:
        source.mkdir()
        (source / "nested").mkdir()
        (source / "manifest.txt").write_text("governance drill\n", encoding="utf-8")
        (source / "nested/data.bin").write_bytes(bytes(range(256)) * 128)
        expected = {path.relative_to(source).as_posix(): digest(path) for path in source.rglob("*") if path.is_file()}
        steps = []
        for name, args in [
            ("init", ("init",)),
            ("backup", ("backup", source.name, "--tag", "governance-drill", "--json")),
            ("check-before-restore", ("check",)),
        ]:
            result = run(binary, repository, password, *args, cwd=root if name == "backup" else None)
            steps.append({"name": name, "returncode": result.returncode})
            if result.returncode:
                return {"status": "failed", "stage": name, "steps": steps, "stderr": result.stderr[-1000:]}, 2
        snapshots = run(binary, repository, password, "snapshots", "--json")
        if snapshots.returncode:
            return {"status": "failed", "stage": "snapshots", "steps": steps, "stderr": snapshots.stderr[-1000:]}, 2
        try:
            snapshot_id = json.loads(snapshots.stdout)[-1]["short_id"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            return {"status": "failed", "stage": "snapshot-output", "steps": steps, "error": str(exc)}, 2
        restored.mkdir()
        restore = run(binary, repository, password, "restore", snapshot_id, "--target", str(restored), "--verify")
        steps.append({"name": "restore", "returncode": restore.returncode})
        if restore.returncode:
            return {"status": "failed", "stage": "restore", "steps": steps, "stderr": restore.stderr[-1000:]}, 2
        restored_files = list(restored.rglob("*") )
        actual = {}
        for path in restored_files:
            if path.is_file():
                relative = path.relative_to(restored).as_posix()
                if relative.startswith("source/"):
                    relative = relative[len("source/"):]
                actual[relative] = digest(path)
        if actual != expected:
            return {"status": "failed", "stage": "content-verify", "steps": steps,
                    "expected": expected, "actual": actual}, 2
        final_check = run(binary, repository, password, "check")
        steps.append({"name": "check-after-restore", "returncode": final_check.returncode})
        if final_check.returncode:
            return {"status": "failed", "stage": "check-after-restore", "steps": steps,
                    "stderr": final_check.stderr[-1000:]}, 2
        return {"status": "passed", "steps": steps, "snapshot": snapshot_id,
                "files_verified": len(expected),
                "scope": "Temporary local restic repository. No project upload or external credentials."}, 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--restic", default=os.environ.get("RESTIC_BIN", "restic"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result, code = drill(args.restic)
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else f"restic-recovery-drill={result['status']}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
