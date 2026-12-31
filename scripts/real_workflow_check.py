"""Run the current user's governance workflow against the real local project.

This checker does not create synthetic repositories or fake credentials. It
uses the current worktree, private error ledger, current rules, and concrete
requests already present in the workflow. External writes remain disabled.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = Path.home() / ".codex" / "governance" / "real-workflow-check.jsonl"


def run(args, expected_codes=(0,)):
    result = subprocess.run(
        args,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode not in expected_codes:
        raise RuntimeError(f"workflow command failed: {Path(args[0]).name}")
    return result


def json_output(result):
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"text": result.stdout[-2000:]}


def check():
    rules = [
        str(ROOT / ".agents" / "rules" / "source-control.md"),
        str(ROOT / ".agents" / "rules" / "security.md"),
    ]
    steps = []

    status = run(["git", "status", "--porcelain"])
    steps.append({
        "name": "当前项目状态",
        "status": "passed",
        "execution_mode": "real-problem-workflow",
        "evidence_type": "current-worktree",
        "details": {"has_uncommitted_work": bool(status.stdout.strip())},
    })

    health = run([
        sys.executable, str(ROOT / "scripts" / "gov.py"), "inspect", "health", ".", "--json",
    ], expected_codes=(0, 2))
    health_data = json_output(health)
    dirty = bool(status.stdout.strip())
    has_dirty_risk = "uncommitted-or-untracked-work" in health_data.get("risks", [])
    if dirty != has_dirty_risk:
        raise AssertionError("health check does not match the current worktree state")
    steps.append({
        "name": "当前项目健康检查",
        "status": "passed-with-known-risk" if dirty else "passed-clean",
        "execution_mode": "real-problem-workflow",
        "evidence_type": "current-worktree",
        "details": {
            "command_exit": health.returncode,
            "risk": "uncommitted-or-untracked-work" if dirty else None,
            "maturity_score": health_data.get("maturity", {}).get("score"),
        },
    })

    safe_request = "不推送 GitHub但一定做好本地备份和灾容"
    safe = run([
        sys.executable, str(ROOT / "scripts" / "conflict_check.py"),
        "--request", safe_request,
        "--rule-file", rules[0], "--rule-file", rules[1], "--json",
    ])
    safe_data = json_output(safe)
    if safe_data.get("status") != "clear":
        raise AssertionError("current safe request was incorrectly blocked")
    steps.append({
        "name": "当前本地备份偏好冲突检查",
        "status": "passed",
        "execution_mode": "real-problem-workflow",
        "evidence_type": "current-user-request-and-current-rules",
        "details": {"decision": "clear", "raw_request_exposed": safe_data.get("raw_request_exposed")},
    })

    historical_external_request = "配置真实账号并测试真实上传和下载"
    external = run([
        sys.executable, str(ROOT / "scripts" / "conflict_check.py"),
        "--request", historical_external_request,
        "--rule-file", rules[0], "--rule-file", rules[1], "--json",
    ], expected_codes=(3,))
    external_data = json_output(external)
    if external_data.get("status") != "needs-user-decision":
        raise AssertionError("external write request was not paused")
    steps.append({
        "name": "历史真实外部上传请求冲突检查",
        "status": "passed",
        "execution_mode": "real-problem-workflow",
        "evidence_type": "current-rules-and-user-history",
        "details": {"decision": "needs-user-decision", "raw_request_exposed": external_data.get("raw_request_exposed")},
    })

    search = run([
        sys.executable, str(ROOT / "scripts" / "error_ledger.py"),
        "search", "--query", "阶段输出 规则冲突 经验", "--json",
    ])
    search_data = json_output(search)
    steps.append({
        "name": "当前私有错误和经验检索",
        "status": "passed",
        "execution_mode": "real-problem-workflow",
        "evidence_type": "current-private-ledger",
        "details": {"match_count": search_data.get("count", 0), "value_exposed": False},
    })

    focus = run([sys.executable, str(ROOT / "scripts" / "gov.py"), "test", "--profile", "focus"])
    steps.append({
        "name": "当前仓库冲突与经验焦点门禁",
        "status": "passed",
        "execution_mode": "real-problem-workflow",
        "evidence_type": "current-repository-test-command",
        "details": {"command_exit": focus.returncode, "note": "门禁内部含构造隔离用例，不能替代真实用户请求检查"},
    })

    preview = run([
        sys.executable, str(ROOT / "scripts" / "gov.py"), "review", "error-replay",
        "--dry-run", "--limit", "5", "--json",
    ])
    preview_data = json_output(preview)
    steps.append({
        "name": "当前错误主动回放计划",
        "status": "passed",
        "execution_mode": "real-problem-workflow",
        "evidence_type": "current-private-ledger-plan",
        "details": {"planned_count": len(preview_data.get("scenarios", [])), "external_write": False},
    })

    result = {
        "at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "status": "passed",
        "execution_mode": "real-problem-workflow",
        "evidence_type": "current-user-problem",
        "external_write": False,
        "steps": steps,
        "limitations": [
            "没有登录或写入真实外部账号",
            "焦点门禁中的构造用例仅作逻辑证据",
            "当前工作树若有未提交修改，健康检查仍会提示风险",
        ],
    }
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(result, ensure_ascii=True, sort_keys=True) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description="Check the current user's real local governance workflow")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = check()
    except (AssertionError, OSError, RuntimeError) as exc:
        result = {
            "status": "failed",
            "execution_mode": "real-problem-workflow",
            "evidence_type": "current-user-problem",
            "external_write": False,
            "error": str(exc),
        }
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 2
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else "real-workflow-check=passed steps=" + str(len(result["steps"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
