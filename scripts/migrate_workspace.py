"""Local-only migration of adopted projects to the current lab structure."""
import argparse, json, os, shutil, subprocess, tempfile
from datetime import datetime, timezone
from pathlib import Path

PRIVATE_LOG = Path.home() / ".codex" / "governance" / "migrations"


def linked(path):
    try:
        return path.is_symlink() or bool(getattr(path.lstat(), "st_file_attributes", 0) & 0x400)
    except OSError:
        return True

def git(root, *args):
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout.strip() if result.returncode == 0 else None

def candidate(root):
    root = Path(root).resolve()
    git_root = git(root, "rev-parse", "--show-toplevel")
    if not git_root:
        return False, "not-git-root"
    if Path(git_root).resolve() != root:
        return False, "not-repository-root"
    state = root / ".agents" / "governance.json"
    manifest = root / ".agents" / "project.yaml"
    if not (state.is_file() or manifest.is_file()):
        return False, "missing-governance-state"
    if not (root / "AGENTS.md").is_file():
        return False, "missing-AGENTS.md"
    for rel in ["AGENTS.md", ".agents", ".agents/project.yaml", ".agents/governance.json", ".agents/project-context.md"]:
        path = root / rel
        if os.path.lexists(path) and linked(path):
            return False, "linked-governance-path"
    status = git(root, "status", "--porcelain")
    if status:
        return False, "uncommitted-work"
    return True, "high-confidence"

def snapshot(root):
    vault = Path.home() / ".codex" / "governance-migration-snapshots"
    vault.mkdir(parents=True, exist_ok=True)
    prefix = f"{root.name}-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}-"
    target = Path(tempfile.mkdtemp(prefix=prefix, dir=vault))
    for rel in ["AGENTS.md", ".agents/project.yaml", ".agents/governance.json", ".agents/project-context.md"]:
        source = root / rel
        if source.is_file():
            destination = target / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
    return target

def read_manifest(root):
    data = {}
    path = root / ".agents" / "project.yaml"
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if ":" in line and not line.lstrip().startswith("#"):
                key, value = line.split(":", 1)
                data[key.strip()] = value.strip().strip('"\'')
    return data

def migrate(root):
    root = Path(root).resolve()
    ok, reason = candidate(root)
    record = {"path": str(root), "status": "skipped", "reason": reason}
    if not ok:
        return record
    snap = snapshot(root)
    context = root / ".agents" / "project-context.md"
    try:
        data = read_manifest(root)
        context.parent.mkdir(exist_ok=True)
        context.write_text("""# Project Context\n\nThis file contains sanitized project context. Personal preferences, error logs and session summaries remain local-only.\n\n- project_id: {project_id}\n- display_name: {display_name}\n- governance_version: {governance_version}\n- visibility: {visibility}\n""".format(**{key: data.get(key, "") for key in ["project_id", "display_name", "governance_version", "visibility"]}), encoding="utf-8")
        record.update({"status": "migrated", "snapshot": str(snap), "project_id": data.get("project_id")})
    except Exception as exc:
        snapshot_context = snap / ".agents" / "project-context.md"
        # A failed write may leave a partial file.  Remove only that file and
        # preserve a pre-existing directory or other non-file path untouched.
        if context.is_file():
            context.unlink()
        if snapshot_context.is_file():
            context.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(snapshot_context, context)
        record.update({"status": "failed-rolled-back", "snapshot": str(snap), "error": str(exc)})
    return record

def discover(workspace):
    results = []
    seen = set()
    for git_dir in Path(workspace).rglob(".git"):
        if git_dir.is_dir() or git_dir.is_file():
            root = git_dir.parent.resolve()
            if root not in seen:
                seen.add(root)
                results.append(migrate(root))
    return results

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        records = []
        seen = set()
        for marker in Path(args.workspace).rglob(".git"):
            if not (marker.is_dir() or marker.is_file()):
                continue
            path = marker.parent.resolve()
            if path in seen:
                continue
            seen.add(path)
            ok, reason = candidate(path)
            records.append({"path": str(path), "status": "candidate" if ok else "skipped", "reason": reason})
    else:
        records = discover(args.workspace)
    PRIVATE_LOG.mkdir(parents=True, exist_ok=True)
    path = PRIVATE_LOG / f"migration-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    path.write_text(json.dumps({"workspace": str(Path(args.workspace).resolve()), "dry_run": args.dry_run, "records": records}, ensure_ascii=False, indent=2), encoding="utf-8")
    output = {"log": str(path), "dry_run": args.dry_run, "total": len(records), "candidates": sum(r["status"] == "candidate" for r in records), "migrated": sum(r["status"] == "migrated" for r in records), "skipped": sum(r["status"] == "skipped" for r in records), "records": records}
    print(json.dumps(output, ensure_ascii=True, indent=2) if args.json else f"migrated={output['migrated']} skipped={output['skipped']} log={path}")

if __name__ == "__main__":
    main()
