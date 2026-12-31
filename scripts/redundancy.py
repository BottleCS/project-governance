"""Report intentional overlaps between the unified CLI and compatibility wrappers."""
import argparse, json
from pathlib import Path

MAPPING = {
    "adopt-project-rules.ps1": ["project init", "project check", "project update", "project rollback"],
    "check-project-health.ps1": ["inspect health"],
    "check-rule-conflicts.ps1": ["inspect conflicts"],
    "check-source-safety.ps1": ["inspect source"],
    "verify-backup.ps1": ["backup verify"],
}
SHARED_HELPERS = {
    "scripts/tool_locator.py": ["backup.py", "gitleaks_scan.py", "restic_recovery_drill.py"],
    "scripts/invoke-gov.ps1": [
        "adopt-project-rules.ps1",
        "check-project-health.ps1",
        "check-rule-conflicts.ps1",
        "check-source-safety.ps1",
        "verify-backup.ps1",
    ],
}

def report(root):
    root = Path(root).resolve()
    wrappers = []
    for name, commands in MAPPING.items():
        path = root / "scripts" / name
        wrappers.append({"wrapper": name, "exists": path.is_file(), "delegates_to": commands, "status": "compatibility-wrapper"})
    helpers = []
    for helper, consumers in SHARED_HELPERS.items():
        path = root / helper
        helpers.append({
            "helper": helper,
            "exists": path.is_file(),
            "consumers": consumers,
            "status": "shared-implementation" if path.is_file() else "missing",
        })
    return {
        "root": str(root),
        "canonical_entry": "scripts/gov.py",
        "wrappers": wrappers,
        "shared_helpers": helpers,
        "boundary": "Wrappers only translate arguments. Shared helpers contain reusable discovery and process-launch behavior.",
        "recommendation": "Keep wrappers for compatibility and add new behavior only to gov.py or its modules.",
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = report(args.root)
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else result["recommendation"])

if __name__ == "__main__":
    main()
