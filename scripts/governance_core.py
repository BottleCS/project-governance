"""Project governance 3.x. No dependency installation or Git writes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from datetime import datetime
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from project_governance.yaml_compat import safe_load, YAMLError

KIT = Path(__file__).resolve().parent.parent
VAULT = Path.home() / ".codex" / "governance-backups"
STATE = ".agents/governance.json"
ENTRY = "AGENTS.md"
VERSION = (KIT / "VERSION").read_text(encoding="utf-8").strip()
RULES = "README source-control security verification backup-recovery orca ai-collaboration requirements efficiency debugging learning continuity reuse"
FLOWS = "new-project github-setup feature-change bug-fix handover release incident-recovery"
FILES = {f".agents/{folder}/{name}.md": f".agents/{folder}/{name}.md"
         for folder, names in [("rules", RULES), ("workflows", FLOWS)] for name in names.split()}
FILES.update({f".agents/templates/{name}.md": f"templates/{name}.md"
              for name in "project-status decisions lessons-learned handover session-summary periodic-review".split()})
LEGACY = json.loads((KIT / "scripts" / "v1.1-hashes.json").read_text(encoding="utf-8"))
ALLOWED = set(FILES) | {ENTRY, STATE}
MANIFEST = ".agents/project.yaml"
SECRETS_INDEX = ".agents/secrets.index.yaml"
ALLOWED |= {MANIFEST, SECRETS_INDEX}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def linked(path):
    return path.is_symlink() or bool(getattr(path.lstat(), "st_file_attributes", 0) &
                                     stat.FILE_ATTRIBUTE_REPARSE_POINT)


def directory(value, create=False):
    path = Path(value).expanduser().absolute()
    if create and not path.exists():
        path.mkdir(parents=True)
    require(path.is_dir() and not linked(path), f"Expected existing plain directory: {path}")
    return path.resolve(strict=True)


def safe(root, rel):
    p = root
    for part in rel.split("/"):
        require(part and part not in (".", "..") and not re.search(r"[:\\]", part), "Invalid path")
        p = p / part
        if os.path.lexists(p):
            require(not linked(p), f"Link or junction refused: {p}")
            require(p.is_file() if p == root / rel else p.is_dir(), f"Wrong file type: {p}")
    return p


def read(root, rel):
    p = safe(root, rel)
    return p.read_bytes() if p.exists() else None


def sha(data):
    return None if data is None else hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode()


def valid_target(rel):
    return rel in ALLOWED or (rel.endswith(".new") and rel[:-4] in (ALLOWED - {STATE}))


def verify(folder):
    raw = read(folder, "manifest.json")
    require(raw and sha(raw) == (read(folder, "manifest.sha256") or b"").decode().strip(),
            "Missing or damaged backup manifest")
    manifest = json.loads(raw)
    require(manifest["schema"] == 1 and manifest["changes"], "Invalid backup")
    for rel, item in manifest["changes"].items():
        require(valid_target(rel), f"Unexpected path: {rel}")
        require(sha(read(folder, "before/" + rel)) == item["before"], f"Backup mismatch: {rel}")
    return manifest


def put(root, rel, before, after):
    path = safe(root, rel)
    require(sha(read(root, rel)) == sha(before), f"Changed concurrently: {rel}")
    if after is None:
        path.unlink()  # Only a file recorded as created, after the content check.
    else:
        path.parent.mkdir(exist_ok=True, parents=True)
        if before is None:
            with path.open("xb") as out:
                out.write(after)
        else:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
                tmp.write(after)
            try:
                require(read(root, rel) == before, f"Changed concurrently: {rel}")
                os.replace(tmp.name, path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
    require(read(root, rel) == after, f"Write verification failed: {rel}")


def commit_changes(root, changes):
    if not changes:
        return None
    VAULT.mkdir(parents=True, exist_ok=True)
    require(not linked(VAULT) and not VAULT.resolve().is_relative_to(root), "Unsafe backup location")
    folder = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=VAULT))
    manifest = {"schema": 1, "root": str(root), "version": VERSION, "changes": {}}
    for rel, (old, new) in changes.items():
        require(valid_target(rel) and read(root, rel) == old, f"Unexpected change: {rel}")
        if old is not None:
            copy = folder / "before" / rel
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(old)
        manifest["changes"][rel] = {"before": sha(old), "after": sha(new)}
    data = encode(manifest)
    (folder / "manifest.json").write_bytes(data)
    (folder / "manifest.sha256").write_text(sha(data), encoding="ascii")
    verify(folder)
    done = []
    try:
        for rel, (old, new) in changes.items():
            put(root, rel, old, new)
            done.append(rel)
    except Exception as exc:
        failed_path = rel
        failures = []
        for rel in reversed(done):
            try:
                put(root, rel, *reversed(changes[rel]))
            except Exception:
                failures.append(rel)
        raise ValueError(f"{exc}. Inspect {failed_path}, recovery copies: {folder}, undo failures: {failures}") from exc
    return str(folder)


def rollback(root, backup):
    folder = directory(backup)
    require(folder.parent == VAULT.resolve(), "Use a local governance snapshot")
    manifest = verify(folder)
    require(Path(manifest["root"]) == root, "Backup belongs to another project")
    changes = {}
    for rel, item in manifest["changes"].items():
        current = read(root, rel)
        require(sha(current) == item["after"], f"New local edits, rollback refused: {rel}")
        changes[rel] = current, read(folder, "before/" + rel)
    return {"restored": list(changes), "backup": commit_changes(root, changes)}, 0


def routed(data):
    text = (data or b"").decode("utf-8-sig", errors="replace").replace("\\", "/")
    return ".agents/rules/" in text and "project-governance-template-version: 1." not in text


def sync(root, args):
    mode = args.mode
    writing = mode in ("init", "update")
    require(not writing or (root != KIT and not KIT.is_relative_to(root / ".agents")
                            and not root.is_relative_to(KIT)), "Refusing to sync into template")
    raw = read(root, STATE)
    state = json.loads(raw) if raw is not None else {"schema": 1, "files": {}}
    require(state["schema"] == 1 and isinstance(state["files"], dict), "Unknown baseline format")
    hashes = state["files"].copy()
    changes, results = {}, []
    drift = False
    if mode == "init" and not args.modules_only:
        for rel, source in ((MANIFEST, "templates/project.yaml.template"),
                            (SECRETS_INDEX, "templates/secrets.index.yaml.template")):
            if read(root, rel) is None:
                new = read(KIT, source)
                require(new, f"Empty or missing source: {source}")
                changes[rel] = None, new
                results.append({"path": rel, "status": "created-template", "next": "fill project-specific values"})
    paths = dict(FILES)
    if not args.modules_only:
        paths[ENTRY] = "AGENTS.md.template"
    for rel, source in paths.items():
        new = read(KIT, source)
        require(new, f"Empty or missing source: {source}")
        old = read(root, rel)
        base = hashes.get(rel, LEGACY.get(rel))
        needs_review = False
        if old is None:
            status = "missing"
            if writing:
                changes[rel] = old, new
                status = "created"
        elif rel == ENTRY:
            status = "present" if routed(old) else "entry-needs-routing"
            needs_review = not routed(old)
        elif old == new:
            status = "current"
        elif base == sha(old) or (args.force and mode == "update"):
            status = "outdated"
            if mode == "update":
                changes[rel] = old, new
                status = "updated"
        else:
            status = "local" if base == sha(new) else "conflict" if base else "unknown"
            needs_review = True
        if rel != ENTRY and status in ("current", "created", "updated"):
            hashes[rel] = sha(new)
        if needs_review and mode == "update":
            candidate = rel + ".new"
            previous = read(root, candidate)
            if previous is None:
                changes[candidate] = None, new
                status += ":candidate-created"
            else:
                status += ":candidate-current" if previous == new else ":candidate-preserved"
        if status not in ("present", "current", "created", "updated"):
            drift = True
        results.append({"path": rel, "status": status})
    if writing:
        updated = encode({"schema": 1, "version": VERSION if not drift else state.get("version"),
                          "files": hashes})
        if updated != raw:
            changes[STATE] = raw, updated
    return {"templateVersion": VERSION, "results": results,
            "backup": commit_changes(root, changes)}, 2 if drift else 0

def git(root, *args):
    p = subprocess.run(["git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C",
                        str(root), *args], capture_output=True, timeout=30)
    return p.stdout.decode("utf-8", errors="replace").strip("\r\n") if p.returncode == 0 else None

def project_manifest(root):
    path = root / MANIFEST
    if not path.is_file():
        return {"present": False, "path": MANIFEST, "risks": ["missing-project-manifest"]}
    try:
        data = safe_load(path.read_text(encoding="utf-8-sig")) or {}
    except YAMLError as exc:
        return {"present": True, "path": MANIFEST, "data": {}, "risks": ["manifest-invalid-yaml"], "errors": [str(exc)]}
    if not isinstance(data, dict):
        return {"present": True, "path": MANIFEST, "data": {}, "risks": ["manifest-not-object"], "errors": ["manifest must be a mapping"]}
    required = ["schema_version", "project_id", "display_name", "visibility", "governance_version"]
    missing = [key for key in required if not data.get(key)]
    placeholders = [key for key in ("project_id", "display_name") if data.get(key) == "replace-me"]
    risks = []
    if missing:
        risks.append("manifest-missing-fields")
    if placeholders:
        risks.append("manifest-placeholder-values")
    return {"present": True, "path": MANIFEST, "data": data, "risks": risks, "missing": missing,
            "placeholders": placeholders}

def validate_manifest(root):
    result = project_manifest(root)
    if not result.get("present"):
        return result
    if result.get("risks"):
        return {"present": True, "valid": False, "errors": result.get("errors", result["risks"]), "data": result.get("data", {}), "path": MANIFEST}
    data = result["data"]
    allowed_visibility = {"private", "internal", "public"}
    errors = list(result.get("missing", []))
    if data.get("visibility") and data["visibility"] not in allowed_visibility:
        errors.append("visibility-invalid")
    if data.get("project_id") and not re.match(r"^[A-Za-z0-9._-]+$", data["project_id"]):
        errors.append("project-id-invalid")
    if data.get("governance_version") and not re.match(r"^\d+\.\d+\.\d+$", data["governance_version"]):
        errors.append("governance-version-invalid")
    return {"present": True, "valid": not errors, "errors": errors, "data": data, "path": MANIFEST}


def source_check(root):
    git_root = git(root, "rev-parse", "--show-toplevel")
    if not git_root or Path(git_root).resolve() != root:
        return {"risks": ["not-repository-root"], "gitRoot": git_root}
    head = git(root, "rev-parse", "--verify", "HEAD")
    status = git(root, "status", "--porcelain=v1", "-z", "--untracked-files=normal")
    remotes = git(root, "remote")
    risks = []
    if not head:
        risks.append("no-baseline")
    if not remotes:
        risks.append("no-confirmed-remote")
    remote_heads = git(root, "ls-remote", "--heads", "origin") if remotes and "origin" in remotes.splitlines() else None
    if remotes and "origin" in remotes.splitlines() and remote_heads is None:
        risks.append("remote-unreachable")
    if status is None:
        risks.append("status-unavailable")
    elif status:
        risks.append("uncommitted-or-untracked-work")
    tracked = git(root, "ls-files", "-z")
    if tracked is None:
        risks.append("index-unavailable")
    else:
        suspect = [p for p in tracked.split("\0") if re.search(
            r"(?i)(^|/)(\.env($|\.(?!example$|sample$|template$))|id_rsa$|id_ed25519$|node_modules/)|\.(pfx|key|p12|pem)$", p)]
        if suspect:
            risks.append("review-index-paths")
    return {"gitRoot": git_root, "branch": git(root, "branch", "--show-current"),
            "head": head, "remotes": (remotes or "").splitlines(),
            "reviewPaths": suspect[:20] if tracked is not None else [],
            "remoteHeadsChecked": remote_heads is not None,
            "risks": risks, "scope": "Local Git and path hints only. No secret content or remote verification."}


def mirror_check(source, backup):
    require(not (source.is_relative_to(backup) or backup.is_relative_to(source)),
            "Use separate, non-nested directories")

    def digest(path):
        with path.open("rb") as stream:
            h = hashlib.sha256()
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(block)
            return h.digest()

    def fail(error):
        raise error

    checked = 0
    issues = []
    for base, dirs, names in os.walk(source, onerror=fail, followlinks=False):
        for name in dirs + names:
            require(not linked(Path(base) / name), "Refusing links in mirror source")
        for name in names:
            p = Path(base) / name
            rel = p.relative_to(source).as_posix()
            target = safe(backup, rel)
            require(p.is_file(), "Expected regular source files")
            checked += 1
            if not target.exists() or digest(p) != digest(target):
                issues.append(rel)
    require(checked, "No source files to verify")
    return {"checked": checked, "mismatchCount": len(issues), "firstMismatches": issues[:20],
            "restoreRecordPresent": (backup / "docs/restore-drill.md").is_file(),
            "scope": "Source files only. Extra backup files, metadata and recoverability not assessed."}, 2 if issues else 0


def inspect(root, args):
    if args.mode == "secrets":
        result = secrets_index(root)
        return result, 2 if result.get("errors") else 0
    if args.mode == "validate":
        result = validate_manifest(root)
        return result, 0 if result.get("valid") else 2
    if args.mode == "portfolio":
        manifest = project_manifest(root)
        data = manifest.get("data", {})
        return {"project": str(root), "project_id": data.get("project_id"), "display_name": data.get("display_name"),
                "visibility": data.get("visibility"), "governance_version": data.get("governance_version"),
                "manifest": manifest}, 2 if manifest.get("risks") else 0
    if args.mode == "verify":
        if args.source:
            return mirror_check(directory(args.source), root)
        m = verify(root)
        return {"integrity": "passed", "project": m["root"], "entries": len(m["changes"]),
                "scope": "Pre-change snapshot only, not a restore drill"}, 0
    info = {}
    risks = []
    is_template = root == KIT
    if args.mode in ("health", "source"):
        info = source_check(root)
        risks = info["risks"]
    if args.mode in ("health", "conflicts"):
        result, code = sync(root, args)
        info["differences"] = [r for r in result["results"] if r["status"] not in ("current", "present")]
        if code and not is_template:
            risks.append("review-rules")
        if not args.modules_only and not is_template:
            entry = (read(root, ENTRY) or b"").decode("utf-8-sig", errors="replace")
            if "<项目资料>" in entry or "<one sentence>" in entry:
                risks.append("fill-project-facts")
            if entry.count("<!-- governance-router:") > 1:
                risks.append("duplicate-router")
            if (root / "AGENTS.override.md").exists():
                risks.append("review-entry-override")
            if re.search(r"必须先给结论|强制先给结论|report the result first", entry, re.I):
                risks.append("review-fixed-reply-order")
        leftovers = [p + ".new" for p in [*FILES, ENTRY] if (root / (p + ".new")).exists()]
        if leftovers and not is_template:
            info["candidates"] = leftovers
            risks.append("pending-candidates")
        info["ruleScope"] = ("Template source. Generated target modules are intentionally not installed into the lab template."
                              if is_template else "Structural and known policy hints only. Review semantics manually.")
    if args.mode == "health":
        info["projectManifest"] = project_manifest(root)
        risks.extend(info["projectManifest"].get("risks", []))
        info["manifests"] = [p.name for p in root.iterdir() if p.name in
            ("package.json", "pyproject.toml", "Cargo.toml", "go.mod", "pom.xml", "requirements.txt")
            or p.suffix == ".csproj"]
        info["records"] = {p: (root / p).is_file() for p in
                           ("docs/handover.md", "docs/runbook.md", "docs/restore-drill.md")}
        info["backup"] = "Independent backup and recoverability unverified"
        if not info["records"]["docs/restore-drill.md"]:
            risks.append("no-restore-record-at-default-path")
        info["maturity"] = maturity_checks(root, info, validate_manifest(root))
    info["risks"] = risks
    return info, 2 if risks else 0

def secrets_index(root):
    path = root / SECRETS_INDEX
    if not path.is_file():
        return {"present": False, "path": SECRETS_INDEX, "entries": []}
    try:
        entries = safe_load(path.read_text(encoding="utf-8-sig")) or []
    except YAMLError as exc:
        return {"present": True, "path": SECRETS_INDEX, "entries": [], "errors": [str(exc)]}
    if not isinstance(entries, list):
        return {"present": True, "path": SECRETS_INDEX, "entries": [], "errors": ["secret index must be a list"]}
    return {"present": True, "path": SECRETS_INDEX, "entries": entries}


def maturity_checks(root, source, manifest):
    """Return Scorecard-inspired evidence without adding a new hard gate."""
    data = manifest.get("data", {})
    checks = []

    def add(check_id, status, evidence):
        checks.append({"id": check_id, "status": status, "evidence": evidence})

    add("manifest", "pass" if manifest.get("valid") else "fail",
        "project.yaml validates" if manifest.get("valid") else manifest.get("errors", manifest.get("risks", [])))
    add("git-baseline", "pass" if source.get("head") else "fail",
        source.get("head") or "No committed HEAD was found")
    if source.get("remotes"):
        add("remote", "pass" if source.get("remoteHeadsChecked") else "unknown",
            source.get("remotes") if source.get("remoteHeadsChecked") else "Remote configured but unreachable")
    else:
        add("remote", "unknown", "No remote configured")
    workflows = root / ".github" / "workflows"
    ci_present = workflows.is_dir() and any(workflows.iterdir())
    add("ci", "pass" if ci_present else "unknown",
        "GitHub Actions workflows present" if ci_present else "No CI workflow detected")
    tests_present = (root / "tests").is_dir() or bool(data.get("test_command"))
    add("tests", "pass" if tests_present else "unknown",
        "Test directory or manifest test command present" if tests_present else "No test entry point detected")
    secrets = secrets_index(root)
    if secrets.get("errors"):
        add("secret-index", "fail", secrets["errors"])
    elif secrets.get("present"):
        add("secret-index", "pass", "Metadata-only secret index is valid")
    else:
        add("secret-index", "unknown", "No metadata-only secret index detected")
    backup = data.get("backup")
    backup_enabled = isinstance(backup, dict) and backup.get("enabled")
    add("backup-declared", "pass" if backup_enabled else "unknown",
        "Manifest declares enabled backup" if backup_enabled else "Backup declaration missing or disabled")
    restore = root / "docs" / "restore-drill.md"
    add("restore-evidence", "pass" if restore.is_file() else "unknown",
        str(restore.relative_to(root)) if restore.is_file() else "No restore drill record at docs/restore-drill.md")
    lock_names = {"uv.lock", "Pipfile.lock", "poetry.lock", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "Cargo.lock", "go.sum"}
    lock_files = [p.name for p in root.iterdir() if p.name in lock_names or (p.name.startswith("requirements") and p.suffix == ".txt")]
    add("dependency-lock", "pass" if lock_files else "unknown", lock_files or "No recognized dependency lockfile")
    precommit = root / ".pre-commit-config.yaml"
    add("pre-commit", "pass" if precommit.is_file() else "unknown",
        "pre-commit configuration present" if precommit.is_file() else "No pre-commit configuration detected")
    passed = sum(item["status"] == "pass" for item in checks)
    failed = sum(item["status"] == "fail" for item in checks)
    unknown = sum(item["status"] == "unknown" for item in checks)
    score = round(10 * passed / (passed + failed), 1) if passed + failed else None
    return {"checks": checks, "score": score, "passed": passed, "failed": failed, "unknown": unknown,
            "method": "Evidence checks inspired by OpenSSF Scorecard. Unknown means not evidenced, not pass."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", type=str.lower, choices=[
        "init", "check", "update", "rollback", "source", "health", "conflicts", "verify", "portfolio", "validate", "secrets"])
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--modules-only", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--backup")
    parser.add_argument("--source")
    parser.add_argument("paths", nargs="+")
    args = parser.parse_args()
    require(not args.source or args.mode == "verify", "Source is only used by Verify")
    require(not args.force or args.mode == "update", "Force requires Update")
    require(bool(args.backup) == (args.mode == "rollback"), "Backup is required only for Rollback")
    require(len(args.paths) == 1 or args.mode in ("health", "source", "conflicts", "check", "verify", "portfolio", "validate", "secrets"),
            "Batch writes are disabled")
    reports, rc = [], 0
    for path in args.paths:
        root = directory(path, create=args.mode == "init")
        if args.mode == "rollback":
            data, code = rollback(root, args.backup)
        elif args.mode in ("init", "check", "update"):
            data, code = sync(root, args)
        else:
            data, code = inspect(root, args)
        rc = max(rc, code)
        reports.append(dict(mode=args.mode, target=str(root), **data))
    print(json.dumps(reports[0] if len(reports) == 1 else reports, indent=None if args.json else 2,
                     ensure_ascii=True))
    return rc


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        print(f"Governance: {error}", file=sys.stderr)
        sys.exit(1)
