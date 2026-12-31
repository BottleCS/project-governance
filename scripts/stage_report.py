"""Emit compact, structured progress checkpoints for long local workflows."""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path


STATUSES = ("started", "running", "checkpoint", "blocked", "completed")


def build(phase, status, completed=(), running=(), issues=(), next_steps=(), elapsed=None, decision_needed=None, goal=None, evidence=(), risks=(), unverified=(), summary=None):
    if status not in STATUSES:
        raise ValueError(f"unsupported status: {status}")
    return {
        "at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "phase": phase,
        "status": status,
        "completed": list(completed),
        "running": list(running),
        "issues": list(issues),
        "next": list(next_steps),
        "elapsed_seconds": elapsed,
        "decision_needed": decision_needed,
        "goal": goal,
        "evidence": list(evidence),
        "risks": list(risks),
        "unverified": list(unverified),
        "summary": summary,
    }


def write_log(event, path):
    if not path:
        return
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(event, ensure_ascii=True, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Emit one compact workflow checkpoint")
    parser.add_argument("--phase", required=True)
    parser.add_argument("--status", choices=STATUSES, default="checkpoint")
    parser.add_argument("--completed", action="append", default=[])
    parser.add_argument("--running", action="append", default=[])
    parser.add_argument("--issue", action="append", dest="issues", default=[])
    parser.add_argument("--next", action="append", dest="next_steps", default=[])
    parser.add_argument("--elapsed", type=float)
    parser.add_argument("--decision-needed")
    parser.add_argument("--goal")
    parser.add_argument("--evidence", action="append", default=[])
    parser.add_argument("--risk", action="append", dest="risks", default=[])
    parser.add_argument("--unverified", action="append", default=[])
    parser.add_argument("--summary")
    parser.add_argument("--log")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    event = build(args.phase, args.status, args.completed, args.running, args.issues, args.next_steps, args.elapsed, args.decision_needed, args.goal, args.evidence, args.risks, args.unverified, args.summary)
    write_log(event, args.log)
    if args.json:
        print(json.dumps(event, ensure_ascii=True, separators=(",", ":")))
    else:
        decision = args.decision_needed if args.decision_needed not in {None, "none", "无"} else None
        attention = bool(args.issues or args.risks or args.unverified or decision or args.status == "blocked")
        if not attention:
            return 0
        # Windows terminals may use a legacy code page while the project stores
        # documents as UTF-8.  Keep the human checkpoint readable at the shell
        # boundary without changing the machine-readable JSON contract.
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass
        print(f"阶段：{args.phase}")
        print(f"状态：{args.status}")
        if args.summary:
            print("本阶段结论：")
            print(f"- {args.summary}")
        upcoming = [*args.running, *args.next_steps]
        for label, values in (("已完成", args.completed), ("问题", args.issues), ("风险", args.risks), ("未验证", args.unverified), ("证据", args.evidence), ("下步", upcoming)):
            if values:
                print(f"{label}：")
                for value in values:
                    print(f"- {value}")
        if args.elapsed is not None:
            print(f"耗时：{args.elapsed:g} 秒")
        if args.decision_needed:
            print(f"需要决策：{args.decision_needed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
