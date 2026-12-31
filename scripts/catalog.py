"""Project catalog scanner for the lab release."""
import argparse
import json
import os
from pathlib import Path

SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__",
             ".pytest_cache", ".tox", ".mypy_cache", ".ruff_cache", "build", "dist"}


def find_manifests(root):
    """Find project manifests without descending into generated or VCS trees."""
    root = Path(root).resolve()
    for base, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = sorted(name for name in dirs if name not in SKIP_DIRS)
        if ".agents" in dirs:
            manifest = Path(base) / ".agents" / "project.yaml"
            if manifest.is_file():
                yield manifest
            dirs.remove(".agents")
        elif Path(base).name == ".agents" and "project.yaml" in names:
            yield Path(base) / "project.yaml"


def read_manifest(path):
    data = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip().strip("\"'")
    return data


def scan(root):
    root = Path(root).resolve()
    files = list(find_manifests(root))
    projects = []
    for manifest in files:
        project = manifest.parent.parent
        data = read_manifest(manifest)
        projects.append({"path": str(project), "project_id": data.get("project_id"),
                         "display_name": data.get("display_name"),
                         "visibility": data.get("visibility"),
                         "governance_version": data.get("governance_version"),
                         "manifest": str(manifest)})
    risks = []
    seen = {}
    for project in projects:
        if not project.get("project_id"):
            risks.append({"path": project["path"], "risk": "missing-project-id"})
        if not project.get("governance_version"):
            risks.append({"path": project["path"], "risk": "missing-governance-version"})
        project_id = project.get("project_id")
        if project_id:
            if project_id in seen:
                risks.append({"path": project["path"], "risk": "duplicate-project-id",
                              "project_id": project_id, "other": seen[project_id]})
            else:
                seen[project_id] = project["path"]
    return {"root": str(root), "count": len(projects), "risk_count": len(risks),
            "risks": risks,
            "projects": sorted(projects, key=lambda item: item.get("project_id") or "")}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = scan(args.root)
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else
          "\n".join(f"{p['project_id']}	{p['display_name']}	{p['path']}"
                    for p in result["projects"]))


if __name__ == "__main__":
    main()
