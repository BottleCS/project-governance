"""Run gitleaks locally while returning only redacted aggregate results."""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from tool_locator import resolve_private_binary


LOCAL_ROOT = Path.home() / ".codex" / "tools" / "gitleaks"
CACHE = Path.home() / ".codex" / "governance" / "cache" / "gitleaks.json"


def resolve_binary(explicit=None):
    if explicit:
        candidate = Path(explicit).expanduser()
        return candidate.resolve() if candidate.is_file() else None
    return resolve_private_binary("gitleaks", LOCAL_ROOT, ("gitleaks.exe", "gitleaks"))


def fingerprint(root, executable):
    """Return a content fingerprint for a cleanly addressable Git worktree."""
    base = ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(root)]
    head = subprocess.run([*base, "rev-parse", "HEAD"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=30)
    if head.returncode != 0:
        return None
    diff = subprocess.run([*base, "diff", "--binary", "HEAD"], capture_output=True, timeout=30)
    staged = subprocess.run([*base, "diff", "--binary", "--cached"], capture_output=True, timeout=30)
    untracked = subprocess.run([*base, "ls-files", "--others", "--exclude-standard", "-z"],
                               capture_output=True, timeout=30)
    digest = hashlib.sha256()
    digest.update(str(root).encode("utf-8"))
    digest.update(head.stdout.strip().encode("utf-8"))
    digest.update(diff.stdout.encode("utf-8") if isinstance(diff.stdout, str) else diff.stdout)
    digest.update(staged.stdout.encode("utf-8") if isinstance(staged.stdout, str) else staged.stdout)
    if untracked.returncode == 0:
        listing = untracked.stdout.encode("utf-8") if isinstance(untracked.stdout, str) else untracked.stdout
        for raw in listing.split(b"\0"):
            if not raw:
                continue
            path = root / raw.decode("utf-8", errors="surrogateescape")
            digest.update(raw)
            try:
                digest.update(hashlib.sha256(path.read_bytes()).digest())
            except OSError:
                return None
    try:
        stat = executable.stat()
        digest.update(str(stat.st_mtime_ns).encode("ascii"))
        digest.update(str(stat.st_size).encode("ascii"))
    except OSError:
        return None
    return digest.hexdigest()


def cached_result(cache_path, key):
    try:
        data = json.loads(Path(cache_path).read_text(encoding="utf-8"))
        value = data.get(key)
        return value if isinstance(value, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def save_result(cache_path, key, value):
    path = Path(cache_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, json.JSONDecodeError):
        pass
    data[key] = value
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def scan(root, binary=None, use_cache=True, cache_path=CACHE):
    root = Path(root).expanduser().resolve()
    if not root.is_dir():
        return {"status": "failed", "error": "scan root is not a directory", "root": str(root)}, 2
    executable = resolve_binary(binary)
    if executable is None:
        return {"status": "unavailable", "root": str(root),
                "error": "gitleaks binary not found", "install_hint": str(LOCAL_ROOT)}, 2
    key = fingerprint(root, executable) if use_cache else None
    if key:
        cached = cached_result(cache_path, key)
        if cached:
            result = dict(cached)
            result["cache"] = "hit"
            return result, 0 if result.get("status") == "passed" else 2
    with tempfile.TemporaryDirectory(prefix="governance-gitleaks-") as folder:
        report = Path(folder) / "report.json"
        command = [str(executable), "detect", "--source", str(root), "--no-banner",
                   "--redact", "--exit-code", "1", "--report-format", "json",
                   "--report-path", str(report)]
        result = subprocess.run(command, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=300)
        findings = []
        if report.is_file():
            try:
                value = json.loads(report.read_text(encoding="utf-8"))
                if isinstance(value, list):
                    findings = value
            except (OSError, json.JSONDecodeError):
                return {"status": "failed", "root": str(root),
                        "binary": str(executable), "error": "gitleaks report was invalid"}, 2
        if result.returncode == 0 and not findings:
            output = {"status": "passed", "root": str(root), "binary": str(executable),
                      "findings": 0, "redacted": True,
                      "scope": "gitleaks detect with repository history and working tree"}
            if key:
                save_result(cache_path, key, output)
                output["cache"] = "miss"
            else:
                output["cache"] = "disabled-or-unavailable"
            return output, 0
        if result.returncode == 1:
            output = {"status": "findings", "root": str(root), "binary": str(executable),
                      "findings": len(findings), "redacted": True,
                      "scope": "gitleaks detect with repository history and working tree"}
            if key:
                save_result(cache_path, key, output)
                output["cache"] = "miss"
            return output, 2
        return {"status": "failed", "root": str(root), "binary": str(executable),
                "error": f"gitleaks exited with code {result.returncode}",
                "redacted": True}, 2


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--gitleaks")
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result, code = scan(args.root, args.gitleaks, use_cache=not args.no_cache)
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else
          f"gitleaks={result['status']} findings={result.get('findings', 0)}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
