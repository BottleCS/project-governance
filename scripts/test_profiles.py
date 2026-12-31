"""Run a safe test profile with automatic change-based selection."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
TEST_ROOT = ROOT / "tests"
ALL_TESTS = sorted(TEST_ROOT.glob("test_*.py"))
FOCUS_TESTS = [
    TEST_ROOT / "test_conflict_check.py",
    TEST_ROOT / "test_learning_loop.py",
    TEST_ROOT / "test_confidence.py",
    TEST_ROOT / "test_confidence_stateful.py",
    TEST_ROOT / "test_error_ledger.py",
]
TEST_MAP = {
    "baidu_netdisk.py": ["test_baidu_netdisk.py"],
    "catalog.py": ["test_catalog.py"],
    "check_dependencies.py": ["test_dependencies.py"],
    "check_workflows.py": ["test_workflows.py"],
    "check_encoding.py": ["test_encoding_checker.py"],
    "global_rules_check.py": ["test_global_rules.py"],
    "stage_report.py": ["test_stage_report.py"],
    "change_gate.py": ["test_change_gate.py"],
    "output_policy.py": ["test_output_policy.py"],
    "confidence.py": ["test_confidence.py"],
    "conflict_check.py": ["test_conflict_check.py"],
    "learning_loop.py": ["test_learning_loop.py", "test_confidence_stateful.py"],
    "error_ledger.py": ["test_error_ledger.py"],
    "gitleaks_scan.py": ["test_gitleaks.py"],
    "governance_core.py": ["test_governance.py", "test_cli_encoding.py"],
    "gov.py": ["test_governance.py", "test_cli_encoding.py"],
    "restic_recovery_drill.py": ["test_restic_recovery.py"],
    "recovery_drill.py": ["test_backup.py", "test_restic_recovery.py"],
    "backup.py": ["test_backup.py"],
    "secret_tool.py": ["test_secret_tool.py"],
}


def changed_files(root=ROOT):
    result = subprocess.run(
        ["git", "-C", str(root), "diff", "--name-only", "HEAD", "--", "."],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    files = {line.strip().replace("\\", "/") for line in result.stdout.splitlines() if line.strip()}
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--others", "--exclude-standard"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    files.update(line.strip().replace("\\", "/") for line in result.stdout.splitlines() if line.strip())
    return sorted(files)


def select_tests(profile, changed):
    if profile == "focus":
        return FOCUS_TESTS, "conflict-learning-focus"
    if profile in {"standard", "release"}:
        return ALL_TESTS, "full"
    if profile == "auto" and not changed:
        return ALL_TESTS, "full-clean-tree"
    selected = set()
    full = False
    for path in changed:
        normalized = path.lower()
        if normalized.startswith("tests/") and normalized.endswith(".py"):
            selected.add(ROOT / path)
        elif normalized.startswith("scripts/"):
            name = Path(path).name
            if name in TEST_MAP:
                selected.update(TEST_ROOT / item for item in TEST_MAP[name])
            else:
                full = True
        elif normalized.startswith((".github/", "templates/", "schemas/", "policies/", ".agents/")):
            selected.update(TEST_ROOT / item for item in ("test_governance.py", "test_catalog.py", "test_cli_encoding.py"))
        elif normalized.startswith(("requirements", "pyproject.toml", "setup.py")):
            full = True
    if full or not selected:
        return ALL_TESTS, "full-unknown-change"
    return sorted(selected), "targeted"


def run(profile="auto", root=ROOT):
    started = time.perf_counter()
    changed = changed_files(root)
    tests, mode = select_tests(profile, changed)
    modules = [str(path.relative_to(root)).replace("\\", "/").removesuffix(".py").replace("/", ".")
               for path in tests]
    command = [sys.executable, "-m", "unittest", *modules, "-q"]
    result = subprocess.run(command, cwd=root, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", check=False)
    return {
        "status": "passed" if result.returncode == 0 else "failed",
        "profile": profile,
        "mode": mode,
        "changed_files": len(changed),
        "tests": modules,
        "seconds": round(time.perf_counter() - started, 4),
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }, result.returncode


def main():
    parser = argparse.ArgumentParser(description="Run automatic or explicit governance test profiles")
    parser.add_argument("--profile", choices=("auto", "fast", "focus", "standard", "release"), default="auto")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result, code = run(args.profile)
    if args.json:
        print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print(f"tests={result['status']} profile={result['profile']} mode={result['mode']} seconds={result['seconds']}")
        if result["stdout"]:
            print(result["stdout"], end="")
        if result["stderr"]:
            print(result["stderr"], file=sys.stderr, end="")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
