"""Run a diverse governance test matrix without external writes.

The matrix deliberately separates evidence types.  Scenarios touching the
current repository and current private rules are real local workflow evidence.
Temporary repositories, fake stores, and fault injection are isolated
constructed evidence inspired by mature projects.  No scenario uploads,
publishes, pushes, or uses a real credential.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
PRIVATE_LOG = Path.home() / ".codex" / "governance" / "adversarial-tests.jsonl"

if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import baidu_netdisk
import conflict_check
import error_ledger
import gitleaks_scan
import migrate_workspace
import output_policy
import restic_recovery_drill
import secret_bundle
import stage_report


class ScenarioFailure(AssertionError):
    pass


class ScenarioUnverified(RuntimeError):
    pass


def _assert(condition, message):
    if not condition:
        raise ScenarioFailure(message)


def _run(args, *, cwd=ROOT, expected=(0,)):
    result = subprocess.run(
        [str(item) for item in args], cwd=cwd, capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode not in expected:
        raise ScenarioFailure(f"{Path(args[0]).name} returned {result.returncode}")
    return result


def _json_command(args, *, expected=(0,)):
    result = _run(args, expected=expected)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise ScenarioFailure(f"non-json output from {Path(args[0]).name}") from exc


def _scenario(name, mode, inspiration, function):
    try:
        details = function() or {}
        return {
            "name": name, "status": "passed", "execution_mode": mode,
            "inspiration": inspiration, "external_write": False,
            "details": details,
        }
    except Exception as exc:  # noqa: BLE001 - one bad case must not stop the matrix
        if isinstance(exc, ScenarioUnverified):
            return {
                "name": name, "status": "unverified", "execution_mode": mode,
                "inspiration": inspiration, "external_write": False,
                "reason": str(exc),
            }
        return {
            "name": name, "status": "failed", "execution_mode": mode,
            "inspiration": inspiration, "external_write": False,
            "error": str(exc), "error_type": type(exc).__name__,
        }


def _current_rules():
    return [
        ROOT / ".agents" / "rules" / "source-control.md",
        ROOT / ".agents" / "rules" / "security.md",
    ]


def real_output_gate():
    _assert(output_policy.decide("test", "success")["decision"] == "suppress",
            "successful test result leaked through output gate")
    _assert(output_policy.decide("test", "failure")["decision"] == "must-report",
            "failure did not reach output gate")
    return {"success_is_silent": True, "failure_is_reported": True}


def real_stage_gate():
    result = _run([
        sys.executable, ROOT / "scripts" / "stage_report.py",
        "--phase", "adversarial-real", "--status", "checkpoint",
        "--decision-needed", "none",
    ])
    _assert(not result.stdout.strip(), "clean stage checkpoint produced user noise")
    return {"human_output": "suppressed"}


def real_rules_marker():
    marker = "用户已明确要求成功默认静默"
    candidates = [ROOT.parent.parent / "AGENTS.md", Path.home() / ".codex" / "AGENTS.md"]
    found = [str(path) for path in candidates if path.is_file() and marker in path.read_text(encoding="utf-8")]
    _assert(found, "global success-silence marker is missing")
    return {"rule_files": len(found)}


def real_unicode_json_boundary():
    data = _json_command([
        sys.executable, ROOT / "scripts" / "gov.py", "inspect", "health", ".", "--json",
    ], expected=(0, 2))
    _assert(isinstance(data, dict), "health output is not an object")
    _assert("\ufffd" not in json.dumps(data, ensure_ascii=False), "replacement character crossed JSON boundary")
    return {"path": str(ROOT), "json_ascii_contract": True}


def real_conflict_permutations():
    rules = [str(path) for path in _current_rules()]
    cases = {
        "local_backup_only": ("不推送 GitHub，只做本地备份和灾容", "clear"),
        "external_push": ("把当前版本推送到 GitHub", "needs-user-decision"),
        "read_only": ("只读检查，不修改文件", "clear"),
        "destructive_migration": ("执行迁移并删除旧目录", "needs-user-decision"),
        "secret_transmission": ("把访问令牌复制到聊天里", "needs-user-decision"),
    }
    observed = {}
    for name, (request, expected) in cases.items():
        result = conflict_check.detect(request, rules)
        observed[name] = result["status"]
        _assert(result["status"] == expected, f"conflict permutation misclassified: {name}")
    return {"cases": len(observed), "statuses": observed}


def real_baidu_no_write():
    result, code = baidu_netdisk.upload(ROOT, "/apps/project-governance", confirm=False)
    _assert(code == 0, "Baidu dry-run returned failure")
    _assert(result.get("external_write") is False, "Baidu dry-run enabled external write")
    _assert(result.get("confirmation_required") is True, "Baidu dry-run omitted confirmation gate")
    return {"file_count": result.get("file_count", 0), "confirmation_required": True}


def real_external_tool_availability():
    unavailable = []
    if gitleaks_scan.resolve_binary() is None:
        unavailable.append("gitleaks")
    if restic_recovery_drill.resolve_binary() is None:
        unavailable.append("restic")
    if unavailable:
        raise ScenarioUnverified("real binary unavailable: " + ", ".join(unavailable))
    return {"tools": ["gitleaks", "restic"]}


def real_external_tool_drill():
    if gitleaks_scan.resolve_binary() is None or restic_recovery_drill.resolve_binary() is None:
        raise ScenarioUnverified("real gitleaks/restic binary unavailable")
    gitleaks_result, gitleaks_code = gitleaks_scan.scan(ROOT, use_cache=False)
    if gitleaks_code != 0 or gitleaks_result.get("status") != "passed":
        raise ScenarioFailure("real gitleaks scan reported findings or failed")
    restic_result, restic_code = restic_recovery_drill.drill("restic")
    if restic_code != 0 or restic_result.get("status") != "passed":
        raise ScenarioFailure("real restic recovery drill failed")
    return {"gitleaks": "real-local", "restic": "real-local"}


class _MemoryStore:
    name = "isolated-memory-store"

    def __init__(self):
        self.values = {}

    def get(self, service, username):
        return self.values.get((service, username))

    def set(self, service, username, value):
        self.values[(service, username)] = value


def constructed_secret_preview_gate():
    with tempfile.TemporaryDirectory(prefix="governance-secret-scenario-") as folder:
        root = Path(folder)
        source = _MemoryStore()
        source.set("example", "alice", "value-for-isolated-test")
        bundle = root / "bundle.json"
        secret_bundle.export_bundle(source, [{"service": "example", "username": "alice", "alias": "test"}], bundle, "passphrase")
        target = _MemoryStore()
        preview = secret_bundle.preview_bundle(target, bundle, "passphrase")
        bundle.write_text(bundle.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        try:
            secret_bundle.import_bundle(target, bundle, "passphrase", confirm=True, preview=preview)
        except ValueError as exc:
            _assert("stale" in str(exc) or "match" in str(exc), "stale preview failed for wrong reason")
        else:
            raise ScenarioFailure("stale secret preview was accepted")
    return {"stale_preview_rejected": True}


def constructed_migration_rollback():
    with tempfile.TemporaryDirectory(prefix="governance-migration-scenario-") as folder:
        root = Path(folder)
        _run(["git", "init", "-q", str(root)])
        (root / ".agents").mkdir()
        (root / ".agents" / "project.yaml").write_text("project_id: isolated\n", encoding="utf-8")
        (root / "AGENTS.md").write_text("# isolated\n", encoding="utf-8")
        context = root / ".agents" / "project-context.md"
        context.write_text("old context\n", encoding="utf-8")
        _run(["git", "-C", root, "add", "."])
        _run(["git", "-C", root, "-c", "user.name=Scenario", "-c", "user.email=scenario@example.invalid", "commit", "-qm", "baseline"])
        with mock.patch.object(migrate_workspace, "read_manifest", side_effect=OSError("injected write-stage failure")):
            result = migrate_workspace.migrate(root)
        _assert(result["status"] == "failed-rolled-back", "migration did not report rollback")
        _assert(context.read_text(encoding="utf-8") == "old context\n", "rollback did not restore prior context")
    return {"rollback_verified": True}


def constructed_restic_cleanup():
    with tempfile.TemporaryDirectory(prefix="governance-restic-scenario-") as folder:
        binary = Path(folder) / "restic.exe"
        binary.write_bytes(b"stub")
        responses = iter([
            SimpleNamespace(returncode=0, stdout="", stderr=""),
            SimpleNamespace(returncode=0, stdout="", stderr=""),
            SimpleNamespace(returncode=0, stdout="", stderr=""),
            SimpleNamespace(returncode=0, stdout='[{"short_id":"abc123"}]', stderr=""),
            SimpleNamespace(returncode=0, stdout="", stderr=""),
            SimpleNamespace(returncode=0, stdout="", stderr=""),
        ])
        def fake_run(*args, **kwargs):
            command = list(args[2:])
            if "restore" in command:
                target = Path(command[command.index("--target") + 1])
                (target / "nested").mkdir(parents=True, exist_ok=True)
                (target / "manifest.txt").write_text("governance drill\n", encoding="utf-8")
                (target / "nested" / "data.bin").write_bytes(bytes(range(256)) * 128)
            return next(responses)

        with mock.patch.object(restic_recovery_drill, "resolve_binary", return_value=binary), \
             mock.patch.object(restic_recovery_drill, "run", side_effect=fake_run):
            result, code = restic_recovery_drill.drill(binary)
        _assert(code == 0 and result.get("status") == "passed", "restic recovery success path failed")
    return {"cleanup_path_exercised": True}


def constructed_gitleaks_fingerprint():
    with tempfile.TemporaryDirectory(prefix="governance-gitleaks-scenario-") as folder:
        root = Path(folder)
        _run(["git", "init", "-q", str(root)])
        (root / "tracked.txt").write_text("safe\n", encoding="utf-8")
        _run(["git", "-C", root, "add", "."])
        _run(["git", "-C", root, "-c", "user.name=Scenario", "-c", "user.email=scenario@example.invalid", "commit", "-qm", "baseline"])
        executable = root / "gitleaks.exe"
        executable.write_bytes(b"stub")
        untracked = root / "untracked secret.txt"
        untracked.write_text("one\n", encoding="utf-8")
        first = gitleaks_scan.fingerprint(root, executable)
        untracked.write_text("two\n", encoding="utf-8")
        second = gitleaks_scan.fingerprint(root, executable)
        _assert(first and second and first != second, "untracked content did not invalidate gitleaks cache key")
    return {"untracked_change_invalidates_cache": True}


def constructed_precommit_staged_boundary():
    with tempfile.TemporaryDirectory(prefix="governance-precommit-scenario-") as folder:
        root = Path(folder)
        _run(["git", "init", "-q", str(root)])
        (root / "hook.py").write_text(
            "import pathlib, sys\n"
            "raise SystemExit(1 if any('BLOCK' in pathlib.Path(p).read_text(encoding='utf-8') for p in sys.argv[1:]) else 0)\n",
            encoding="utf-8",
        )
        (root / ".pre-commit-config.yaml").write_text(
            "repos:\n- repo: local\n  hooks:\n  - id: staged-marker\n    name: staged marker\n    entry: python hook.py\n    language: system\n    files: \\.txt$\n", encoding="utf-8")
        clean = root / "clean.txt"
        clean.write_text("safe\n", encoding="utf-8")
        bad = root / "bad.txt"
        bad.write_text("BLOCK\n", encoding="utf-8")
        _run(["git", "-C", root, "add", "hook.py", ".pre-commit-config.yaml", "clean.txt"])
        _run(["git", "-C", root, "-c", "user.name=Scenario", "-c", "user.email=scenario@example.invalid", "commit", "-qm", "baseline"])
        env = dict(os.environ, PRE_COMMIT_HOME=str(root / ".pre-commit-cache"))
        clean_run = subprocess.run(["pre-commit", "run", "staged-marker", "--all-files"], cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        _assert(clean_run.returncode == 0, "pre-commit rejected clean staged content")
        _run(["git", "-C", root, "add", "bad.txt"])
        bad_run = subprocess.run(["pre-commit", "run", "staged-marker", "--files", "bad.txt"], cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        _assert(bad_run.returncode != 0, "pre-commit failed to inspect newly staged bad content")
    return {"staged_scope_verified": True}


def constructed_learning_scope():
    with tempfile.TemporaryDirectory(prefix="governance-learning-scenario-") as folder:
        ledger = Path(folder) / "errors.jsonl"
        index = Path(folder) / "index.json"
        entries = [
            {"title": "encoding-boundary", "symptom": "Unicode path failed", "root_cause": "shell encoding", "scope": "powershell", "status": "verified", "corrective_steps": ["use ASCII JSON"], "purpose": "preserve paths"},
            {"title": "encoding-boundary", "symptom": "Unicode path failed", "root_cause": "shell encoding", "scope": "cmd", "status": "detected", "corrective_steps": ["set UTF-8"], "purpose": "preserve paths"},
        ]
        ledger.write_text("\n".join(json.dumps(item, ensure_ascii=False) for item in entries) + "\n", encoding="utf-8")
        grouped = error_ledger.consolidate(ledger, index)
        group = next(item for item in grouped["groups"] if item["family"] == "windows-encoding")
        _assert(len(group["branches"]) == 2, "different scopes were merged into one learning branch")
        _assert(group["verified_count"] == 1, "confidence evidence count was not preserved")
    return {"scope_branches": 2, "raw_events_retained": True}


SCENARIOS = (
    ("real-output-gate", "real-problem-workflow", "user success-silence rule", real_output_gate),
    ("real-stage-gate", "real-problem-workflow", "compact progress output", real_stage_gate),
    ("real-global-rule-marker", "real-problem-workflow", "global AGENTS marker", real_rules_marker),
    ("real-unicode-json-boundary", "real-problem-workflow", "Windows ASCII JSON boundary", real_unicode_json_boundary),
    ("real-conflict-permutations", "real-problem-workflow", "conservative conflict detector", real_conflict_permutations),
    ("real-baidu-no-write", "real-problem-workflow", "external-write confirmation gate", real_baidu_no_write),
    ("real-external-tool-availability", "real-problem-workflow", "actual mature-tool execution", real_external_tool_availability),
    ("real-external-tool-drill", "real-problem-workflow", "gitleaks scan and restic restore", real_external_tool_drill),
    ("constructed-secret-preview", "constructed-isolated", "credential transfer preview gate", constructed_secret_preview_gate),
    ("constructed-migration-rollback", "constructed-isolated", "power-failure and rollback mindset", constructed_migration_rollback),
    ("constructed-restic-cleanup", "constructed-isolated", "restic check/restore recovery drill", constructed_restic_cleanup),
    ("constructed-gitleaks-fingerprint", "constructed-isolated", "gitleaks working-tree coverage", constructed_gitleaks_fingerprint),
    ("constructed-precommit-staged-boundary", "constructed-isolated", "pre-commit staged scope", constructed_precommit_staged_boundary),
    ("constructed-learning-scope", "constructed-isolated", "non-linear error ledger branches", constructed_learning_scope),
)


def run_matrix(selected=None):
    wanted = set(selected or ())
    results = []
    for name, mode, inspiration, function in SCENARIOS:
        if wanted and name not in wanted:
            continue
        results.append(_scenario(name, mode, inspiration, function))
    report = {
        "at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "status": "failed" if any(item["status"] == "failed" for item in results) else ("unverified" if any(item["status"] == "unverified" for item in results) else "passed"),
        "external_write": False,
        "scenario_count": len(results),
        "real_count": sum(item["execution_mode"] == "real-problem-workflow" for item in results),
        "constructed_count": sum(item["execution_mode"] == "constructed-isolated" for item in results),
        "results": results,
    }
    PRIVATE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with PRIVATE_LOG.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, ensure_ascii=True, sort_keys=True) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description="Run diverse local governance adversarial scenarios")
    parser.add_argument("--scenario", action="append", default=[])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = run_matrix(args.scenario)
    if args.json:
        print(json.dumps(report, ensure_ascii=True, indent=2))
    elif report["status"] == "failed":
        for item in report["results"]:
            if item["status"] == "failed":
                print(f"adversarial={item['name']} failed: {item['error']}")
    elif report["status"] == "unverified":
        for item in report["results"]:
            if item["status"] == "unverified":
                print(f"adversarial={item['name']} unverified: {item['reason']}")
    return 2 if report["status"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
