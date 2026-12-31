"""Shared result model for the 6.x lab kernel."""
from dataclasses import dataclass, asdict, field
from typing import Any

@dataclass
class CheckResult:
    check_id: str
    status: str
    severity: str = "info"
    message: str = ""
    fix_steps: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)

@dataclass
class ProjectContext:
    path: str
    project_id: str | None = None
    display_name: str | None = None
    governance_version: str | None = None
    visibility: str | None = None

    def to_dict(self):
        return asdict(self)
