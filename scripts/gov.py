"""Unified command facade for project-governance 4.x.
The legacy PowerShell wrappers remain supported for compatibility.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from project_governance import load_policy
import catalog
import governance_core

CORE = ROOT / "governance_core.py"
GROUPS = {
    "project": {"init", "check", "update", "rollback"},
    "config": {"validate", "policy", "dependencies"},
    "inspect": {"source", "health", "portfolio", "conflicts", "request-conflicts"},
    "security": {"secrets", "workflows", "gitleaks"},
    "backup": {"verify", "restic-drill", "baidu-upload", "baidu-download"},
    "review": {"session", "errors", "rules", "workflow", "context", "performance", "redundancy", "error-replay", "real-workflow"},
    "learn": {"start", "practice", "review"},
}

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "learn":
        return subprocess.call([sys.executable, str(ROOT / "learning_loop.py"), *sys.argv[2:]], cwd=ROOT.parent)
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
    parser.add_argument("--restic")
    parser.add_argument("--gitleaks")
    parser.add_argument("--ondup", choices=["fail", "newcopy", "overwrite"])
    parser.add_argument("--confirm-external-write", action="store_true")
    parser.add_argument("--confirm-local-write", action="store_true")
    parser.add_argument("--overwrite-local", action="store_true")
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--profile", choices=["auto", "fast", "focus", "standard", "release"], default="auto")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--scenario", action="append", default=[])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--request")
    parser.add_argument("--request-file")
    parser.add_argument("--rule-file", action="append", default=[])
    parser.add_argument("--rule", action="append", default=[])
    parser.add_argument("--decision", choices=["keep-rule", "accept-request", "scope-limited", "defer"])
    parser.add_argument("--record-conflict", action="store_true")
    args, extra = parser.parse_known_args()
    if args.group == "test":
        cmd = [sys.executable, str(ROOT / "test_profiles.py"), "--profile", args.profile]
        if args.json:
            cmd.append("--json")
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.group == "inspect" and args.action == "request-conflicts":
        cmd = [sys.executable, str(ROOT / "conflict_check.py")]
        for key in ("request", "request_file"):
            value = getattr(args, key)
            if value:
                cmd.extend([f"--{key.replace('_', '-')}", value])
        for value in args.rule_file:
            cmd.extend(["--rule-file", value])
        for value in args.rule:
            cmd.extend(["--rule", value])
        if args.decision:
            cmd.extend(["--decision", args.decision])
        if args.record_conflict:
            cmd.append("--record")
        if args.json:
            cmd.append("--json")
        cmd.extend(extra)
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.group == "backup" and args.action in {"create", "list", "restore", "drill"}:
        cmd = [sys.executable, str(ROOT / "backup.py"), args.action, *args.paths]
        for key in ("repository", "source", "snapshot", "target"):
            value = getattr(args, key)
            if value:
                cmd.extend([f"--{key}", value])
        cmd.extend(extra)
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.group == "backup" and args.action == "restic-drill":
        cmd = [sys.executable, str(ROOT / "restic_recovery_drill.py")]
        if args.json:
            cmd.append("--json")
        if args.restic:
            cmd.extend(["--restic", args.restic])
        cmd.extend(extra)
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.group == "backup" and args.action == "baidu-upload":
        cmd = [sys.executable, str(ROOT / "baidu_netdisk.py"), "--mode", "upload"]
        if args.source:
            cmd.extend(["--source", args.source])
        if args.target:
            cmd.extend(["--target", args.target])
        if args.ondup:
            cmd.extend(["--ondup", args.ondup])
        if args.confirm_external_write:
            cmd.append("--confirm-external-write")
        if args.json:
            cmd.append("--json")
        cmd.extend(extra)
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.group == "backup" and args.action == "baidu-download":
        cmd = [sys.executable, str(ROOT / "baidu_netdisk.py"), "--mode", "download"]
        if args.source:
            cmd.extend(["--source", args.source])
        if args.target:
            cmd.extend(["--target", args.target])
        if args.confirm_local_write:
            cmd.append("--confirm-local-write")
        if args.overwrite_local:
            cmd.append("--overwrite-local")
        if args.json:
            cmd.append("--json")
        cmd.extend(extra)
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.group == "review" and args.action in {"performance", "redundancy"}:
        tool = "performance.py" if args.action == "performance" else "redundancy.py"
        cmd = [sys.executable, str(ROOT / tool), *args.paths]
        if args.json:
            cmd.append("--json")
        cmd.extend(extra)
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.group == "review" and args.action == "error-replay":
        cmd = [sys.executable, str(ROOT / "error_replay.py")]
        if args.json:
            cmd.append("--json")
        if args.limit is not None:
            cmd.extend(["--limit", str(args.limit)])
        for value in args.scenario:
            cmd.extend(["--scenario", value])
        if args.dry_run:
            cmd.append("--dry-run")
        cmd.extend(extra)
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.group == "review" and args.action == "real-workflow":
        cmd = [sys.executable, str(ROOT / "real_workflow_check.py")]
        if args.json:
            cmd.append("--json")
        cmd.extend(extra)
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.group == "review" and args.action in {"session", "errors", "rules", "workflow", "context"}:
        cmd = [sys.executable, str(ROOT / "review.py"), args.action, *(args.paths or ["."])]
        if args.json:
            cmd.append("--json")
        cmd.extend(extra)
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.group == "config" and args.action == "policy":
        policy_path = Path(args.paths[0] if args.paths else ROOT.parent / "policies/default.yaml")
        if not policy_path.is_absolute():
            policy_path = (ROOT.parent / policy_path).resolve()
        try:
            policy = load_policy(policy_path)
        except (OSError, ValueError) as exc:
            print(json.dumps({"status": "failed", "path": str(policy_path), "error": str(exc)}, ensure_ascii=True))
            return 2
        print(json.dumps({"status": "passed", "path": str(policy_path), "policy": policy}, ensure_ascii=True, indent=2))
        return 0
    if args.group == "config" and args.action == "dependencies":
        cmd = [sys.executable, str(ROOT / "check_dependencies.py"), *(args.paths or [str(ROOT.parent)])]
        if args.json:
            cmd.append("--json")
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.group == "security" and args.action == "workflows":
        cmd = [sys.executable, str(ROOT / "check_workflows.py"), *(args.paths or [str(ROOT.parent)])]
        if args.json:
            cmd.append("--json")
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.group == "security" and args.action == "gitleaks":
        cmd = [sys.executable, str(ROOT / "gitleaks_scan.py"), *(args.paths or ["."])]
        if args.json:
            cmd.append("--json")
        if args.gitleaks:
            cmd.extend(["--gitleaks", args.gitleaks])
        if args.no_cache:
            cmd.append("--no-cache")
        return subprocess.call(cmd, cwd=ROOT.parent)
    if args.action not in GROUPS[args.group]:
        parser.error(f"action must be one of: {', '.join(sorted(GROUPS[args.group]))}")
    if not args.paths:
        args.paths = ["."]
    paths = args.paths
    scan_root = Path(paths[0]).resolve()
    if args.recursive and args.action == "portfolio":
        paths = sorted({str(p.parent.parent) for p in catalog.find_manifests(scan_root)})
        if not paths:
            paths = [str(scan_root)]
    cmd = [sys.executable, str(CORE), args.action]
    if args.json:
        cmd.append("--json")
    cmd.extend(extra)
    cmd.append("--")
    if args.recursive and args.action == "portfolio" and len(paths) > 1:
        reports = []
        for path in paths:
            root = governance_core.directory(path)
            data, code = governance_core.inspect(root, SimpleNamespace(mode="portfolio"))
            reports.append({"mode": "portfolio", "target": str(root), **data, "_code": code})
        reports.sort(key=lambda item: item["target"])
        catalog_result = catalog.scan(scan_root)
        output = [{key: value for key, value in item.items() if key != "_code"} for item in reports]
        print(json.dumps({"projects": output, "count": len(output),
                          "catalog_risks": catalog_result.get("risks", [])},
                         ensure_ascii=True, indent=2))
        failed = catalog_result.get("risks") or any(item.get("_code") for item in reports)
        return 0 if not failed else 2
    cmd.extend(paths)
    return subprocess.call(cmd, cwd=ROOT.parent)

if __name__ == "__main__":
    raise SystemExit(main())
