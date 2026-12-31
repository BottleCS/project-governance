"""Check repository text files for inconsistent or mojibake encodings."""
import argparse
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
TEXT_SUFFIXES = {
    ".py", ".md", ".yaml", ".yml", ".json", ".toml", ".txt", ".cfg", ".ini", ".ps1", ".sh"
}
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "build", "dist"}
MOJIBAKE_MARKERS = (
    "\ufffd",
    "\u951f\u65a4\u62f7",
    "\u6d93\ufffd",
    "\u93ba\ufffd",
    "\u93c2\ufffd",
    "\u00c3",
    "\u00c2",
    "\u00e2",
)


def candidate_files(root=ROOT):
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-co", "--exclude-standard"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode == 0:
        paths = [root / line for line in result.stdout.splitlines() if line.strip()]
    else:
        paths = [path for path in root.rglob("*") if path.is_file()]
    return sorted(
        path for path in paths
        if path.suffix.lower() in TEXT_SUFFIXES
        and not any(part in SKIP_DIRS for part in path.relative_to(root).parts)
    )


def scan(root=ROOT):
    issues = []
    checked = 0
    for path in candidate_files(root):
        checked += 1
        relative = str(path.relative_to(root)).replace("\\", "/")
        raw = path.read_bytes()
        if raw.startswith((b"\xff\xfe", b"\xfe\xff", b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
            issues.append({"path": relative, "kind": "utf16-or-utf32-bom"})
            continue
        if b"\x00" in raw:
            issues.append({"path": relative, "kind": "nul-byte"})
            continue
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            issues.append({"path": relative, "kind": "invalid-utf8", "offset": exc.start})
            continue
        if "\ufffd" in text:
            issues.append({"path": relative, "kind": "replacement-character"})
        markers = [marker for marker in MOJIBAKE_MARKERS if marker in text]
        if markers:
            issues.append({"path": relative, "kind": "mojibake-marker", "markers": markers})
    return {"status": "passed" if not issues else "failed", "checked": checked, "issues": issues}


def main():
    parser = argparse.ArgumentParser(description="Check repository text files for UTF-8 and mojibake issues")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = scan()
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else
          f"encoding={result['status']} checked={result['checked']} issues={len(result['issues'])}")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
