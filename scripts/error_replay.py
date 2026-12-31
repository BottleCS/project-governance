"""Replay previously recorded failures through safe, registered scenarios.

The replay tool never executes corrective steps from the ledger as shell
commands. It maps known error families to local adapters, records evidence in
the private replay log, and leaves external operations disabled.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
LEDGER = Path.home() / ".codex" / "governance" / "errors.jsonl"
REPLAY_LOG = Path.home() / ".codex" / "governance" / "error-replays.jsonl"

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import confidence
import error_ledger


def _load(name):
    path = Path(__file__).resolve().parent / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"error_replay_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run(args, timeout=180):
    result = subprocess.run(
        args,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if result.returncode:
        raise RuntimeError(f"registered adapter failed: {Path(args[0]).name}")
    return result


def replay_conflict():
    module = _load("conflict_check")
    cases = [
        ("中文外部发布", "推送 GitHub", "外部上传和发布需要单独确认", "blocked"),
        ("英文敏感传输", "send Token to chat", "must not put Token in chat or repository", "blocked"),
        ("本地限定请求", "这轮不推送 GitHub，只做本地测试", "外部上传和发布需要单独确认", "clear"),
    ]
    for _, request, rule, expected in cases:
        result = module.detect(request, inline_rules=[rule])
        if result["status"] != ("needs-user-decision" if expected == "blocked" else "clear"):
            raise AssertionError("conflict replay produced an unexpected decision")
        if request in json.dumps(result, ensure_ascii=False):
            raise AssertionError("conflict replay exposed the raw request")
    return {"cases": len(cases), "evidence": "中文/英文高风险矩阵和本地限定请求符合预期"}


def replay_learning():
    module = _load("learning_loop")
    with tempfile.TemporaryDirectory(prefix="governance-learning-replay-") as folder:
        root = Path(folder)
        events = root / "learning.jsonl"
        confidence_path = root / "confidence.json"
        ledger_path = root / "errors.jsonl"
        case = "error-replay-learning"
        real_register = confidence.register
        real_practice = confidence.practice
        real_load = confidence._load
        real_record = error_ledger.record
        real_extract_rules = error_ledger.extract_rules

        def register(*args, **kwargs):
            return real_register(*args, path=confidence_path)

        def practice(*args, **kwargs):
            return real_practice(*args, path=confidence_path)

        def record(entry):
            return real_record(entry, ledger_path)

        def extract_rules():
            return real_extract_rules(ledger_path, root / "rules.json")

        with patch.object(module.confidence, "register", side_effect=register), \
                patch.object(module.confidence, "practice", side_effect=practice), \
                patch.object(module.confidence, "_load", side_effect=lambda *_args, **_kwargs: real_load(confidence_path)), \
                patch.object(module.error_ledger, "record", side_effect=record), \
                patch.object(module.error_ledger, "extract_rules", side_effect=extract_rules):
            module.start_case(
                case,
                "验证历史错误是否已解决",
                "高风险请求不能绕过人工决策",
                "先检测冲突，再实践并复盘",
                ["记录证据", "调整置信度", "生成下一步"],
                "error-replay",
                path=events,
            )
            failed = module.practice_case(
                case,
                "failed",
                "应当暂停",
                "模拟场景未暂停",
                "replay-failed-evidence",
                path=events,
            )
            review = module.review_case(case, path=events)
        if failed["goal_status"] != "needs-review" or review["goal_status"] != "needs-review":
            raise AssertionError("failed replay did not reopen the learning case")
        return {"cases": 1, "evidence": "失败实践已降低置信度并生成复查状态"}


def replay_migration():
    module = _load("migrate_workspace")
    with tempfile.TemporaryDirectory(prefix="governance-migration-replay-") as folder:
        root = Path(folder)
        clean = root / "clean"
        dirty = root / "dirty"
        for path in (clean, dirty):
            path.mkdir()
            _run(["git", "-C", str(path), "init", "-q"])
            (path / "AGENTS.md").write_text("# rules\n", encoding="utf-8")
            (path / ".agents").mkdir()
            (path / ".agents" / "project.yaml").write_text(f"project_id: {path.name}\n", encoding="utf-8")
            _run(["git", "-C", str(path), "add", "."])
            _run(["git", "-C", str(path), "-c", "user.name=Replay", "-c", "user.email=replay@example.invalid", "commit", "-qm", "replay"])
        (dirty / "uncommitted.txt").write_text("dirty\n", encoding="utf-8")
        clean_result = module.migrate(clean)
        dirty_result = module.migrate(dirty)
        if clean_result["status"] != "migrated" or dirty_result.get("reason") != "uncommitted-work":
            raise AssertionError("migration replay did not preserve dirty-project skip")
    return {"cases": 2, "evidence": "干净项目迁移，脏项目跳过"}


def replay_recovery():
    _run([sys.executable, str(Path(__file__).resolve().parent / "recovery_drill.py"), "--json"], timeout=300)
    _run([sys.executable, str(Path(__file__).resolve().parent / "restic_recovery_drill.py"), "--json"], timeout=300)
    return {"cases": 2, "evidence": "本地回滚和 restic 内容恢复均通过"}


def replay_security():
    _run([sys.executable, str(Path(__file__).resolve().parent / "gitleaks_scan.py"), str(ROOT), "--json"], timeout=300)
    return {"cases": 1, "evidence": "凭据扫描无发现"}


def replay_focus():
    _run([sys.executable, str(Path(__file__).resolve().parent / "gov.py"), "test", "--profile", "focus"], timeout=300)
    return {"cases": 14, "evidence": "冲突与经验焦点门禁通过"}


ADAPTERS = {
    "governance-rules": replay_conflict,
    "testing": replay_focus,
    "backup-recovery": replay_recovery,
    "security-secrets": replay_security,
    "windows-encoding": replay_migration,
    "shell-boundary": replay_migration,
}


def _families(limit):
    grouped = error_ledger.consolidate()
    selected = []
    for group in grouped.get("groups", []):
        family = group.get("family")
        if family in ADAPTERS and family not in {item["family"] for item in selected}:
            selected.append({"family": family, "priority": group.get("priority", 0), "titles": group.get("titles", [])[:5]})
        if len(selected) >= limit:
            break
    return selected


def _record(event):
    REPLAY_LOG.parent.mkdir(parents=True, exist_ok=True)
    with REPLAY_LOG.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(event, ensure_ascii=True, sort_keys=True) + "\n")


def _apply_confidence(family, outcome, evidence):
    """Apply replay evidence to an existing family branch only."""
    rules = error_ledger.extract_rules()
    rule = rules.get("rules", {}).get(family)
    if not rule:
        return None
    branches = rule.get("branches", [])
    if not branches:
        return None
    branch = branches[0]
    try:
        return error_ledger.practice_rule(
            family,
            outcome,
            evidence,
            branch_id_value=branch.get("branch_id"),
        )
    except ValueError:
        return None


def _safe_apply_confidence(family, outcome, evidence):
    try:
        return _apply_confidence(family, outcome, evidence)
    except Exception:
        return None


def run(limit=5, selected=(), dry_run=False):
    families = [{"family": name, "priority": None, "titles": []} for name in selected] if selected else _families(limit)
    if dry_run:
        return {"status": "planned", "execution_mode": "planned-no-execution", "scenarios": families, "external_write": False}
    results = []
    for item in families:
        family = item["family"]
        adapter = ADAPTERS[family]
        started = dt.datetime.now(dt.timezone.utc).isoformat()
        try:
            detail = adapter()
            status = "verified"
            error = None
            confidence_result = _safe_apply_confidence(family, "verified", detail.get("evidence", "registered replay passed"))
        except Exception as exc:
            detail = {"evidence": "registered adapter raised an exception"}
            status = "failed"
            error = f"{type(exc).__name__}: {str(exc)[:240]}"
            confidence_result = _safe_apply_confidence(family, "failed", error)
            error_ledger.record({
                "title": f"error-replay-{family}",
                "symptom": "历史错误回放未通过",
                "root_cause": error,
                "corrective_steps": ["查看回放证据", "修复根因", "重新运行该家族回放"],
                "scope": f"error-replay/{family}",
                "status": "reopened",
                "source": "error-replay",
                "purpose": "主动验证历史错误是否仍可复现",
                "original_problem": "历史错误可能再次出现",
            })
        event = {
            "at": started,
            "family": family,
            "status": status,
            "execution_mode": "constructed-isolated-scenario",
            "evidence_type": "synthetic-fixture",
            "details": detail,
            "source_titles": item.get("titles", []),
            "external_write": False,
            "confidence_applied": bool(confidence_result),
        }
        if error:
            event["error"] = error
        _record(event)
        results.append(event)
    return {
        "status": "passed" if all(item["status"] == "verified" for item in results) else "failed",
        "execution_mode": "constructed-isolated-scenario",
        "scenarios": results,
        "external_write": False,
    }


def main():
    parser = argparse.ArgumentParser(description="Replay private error families through safe local adapters")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--scenario", action="append", default=[])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = run(max(1, args.limit), args.scenario, args.dry_run)
    if args.json:
        print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print(f"error-replay={result['status']} scenarios={len(result.get('scenarios', []))} external_write={result['external_write']}")
    return 0 if result["status"] in {"passed", "planned"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
