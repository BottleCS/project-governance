"""Personal review entry points. Records remain local and contain no secret values."""
import argparse, json
from pathlib import Path
from error_ledger import search, summarize

def review(kind, root, query=None):
    root = Path(root).resolve()
    locations = {
        "session": ["docs/session-summaries"],
        "errors": ["docs/incidents", "docs/lessons-learned.md"],
        "rules": [".agents/rules", "policies"],
        "workflow": [".agents/workflows", "docs/command-boundaries.md"],
        "context": [".agents/project-context.md", ".agents/continuity.json"],
    }
    found = []
    for rel in locations[kind]:
        path = root / rel
        if path.exists():
            found.append({"path": rel, "type": "directory" if path.is_dir() else "file"})
    result = {"kind": kind, "project": str(root), "found": found, "next_step": "Review records and promote only verified practices."}
    if kind == "errors":
        result["private_ledger"] = summarize()
        if query:
            result["related_errors"] = search(query)
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["session", "errors", "rules", "workflow", "context"])
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--record-json")
    parser.add_argument("--ledger")
    parser.add_argument("--query")
    args = parser.parse_args()
    if args.record_json:
        from error_ledger import record, LEDGER
        record(json.loads(args.record_json), args.ledger or LEDGER)
    result = review(args.kind, args.root, args.query)
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else result["next_step"])

if __name__ == "__main__":
    main()
