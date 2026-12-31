"""Policy loading with optional YAML dependency and safe fallback."""
from pathlib import Path
from .yaml_compat import safe_load

def load_policy(path):
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig")
    try:
        value = safe_load(text)
    except Exception as exc:
        raise ValueError(f"Invalid policy: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("Policy must be a mapping")
    return value
