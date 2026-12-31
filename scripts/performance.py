"""Measure governance command latency and store no project content."""
import argparse, json, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

HISTORY = Path.home() / ".codex" / "governance" / "performance.jsonl"
TOOL_ROOT = Path(__file__).resolve().parent.parent

COMMANDS = {
    "validate": ["config", "validate"],
    "portfolio": ["inspect", "portfolio"],
    "test": ["test"],
}

def measure(root, name):
    started = time.perf_counter()
    if name == "test":
        command = [sys.executable, "-m", "unittest", "discover", "-s", str(TOOL_ROOT / "tests"), "-p", "test_*.py", "-q"]
    elif name == "validate":
        command = [sys.executable, str(TOOL_ROOT / "scripts/gov.py"), "config", "validate", str(root), "--json"]
    else:
        command = [sys.executable, str(TOOL_ROOT / "scripts/catalog.py"), str(root), "--json"]
    result = subprocess.run(command, cwd=TOOL_ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return {"name": name, "seconds": round(time.perf_counter() - started, 4), "returncode": result.returncode}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    result = {"root": str(root), "measurements": [measure(root, name) for name in COMMANDS]}
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    with HISTORY.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), **result}, ensure_ascii=False) + "\n")
    result["history"] = str(HISTORY)
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else "\n".join(f"{x['name']}: {x['seconds']}s rc={x['returncode']}" for x in result["measurements"]))
    return 0 if all(x["returncode"] == 0 for x in result["measurements"]) else 2

if __name__ == "__main__":
    raise SystemExit(main())
