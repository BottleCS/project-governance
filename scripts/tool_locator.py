"""Shared resolution for optional local command-line tools."""
from __future__ import annotations

import shutil
from pathlib import Path


def resolve_private_binary(requested: str, local_root: str | Path, names: tuple[str, ...]) -> Path | None:
    """Resolve an explicit path, PATH entry, or private install."""
    requested = str(requested or "")
    candidate = Path(requested).expanduser()
    if candidate.is_file():
        return candidate.resolve()
    from_path = shutil.which(requested)
    if from_path:
        return Path(from_path).resolve()
    root = Path(local_root).expanduser()
    if not root.is_dir():
        return None
    candidates: list[Path] = []
    for folder in root.iterdir():
        if not folder.is_dir():
            continue
        for name in names:
            path = folder / name
            if path.is_file():
                candidates.append(path)
    return sorted(candidates, key=lambda path: str(path.parent), reverse=True)[0] if candidates else None
