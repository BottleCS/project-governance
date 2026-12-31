"""Adapter boundary definitions. External services belong here."""
from dataclasses import dataclass
from typing import Protocol, Mapping, Any

class GovernanceAdapter(Protocol):
    name: str
    def detect(self, project: str) -> bool: ...
    def check(self, project: str) -> Mapping[str, Any]: ...
    def report(self, result: Mapping[str, Any]) -> Mapping[str, Any]: ...

@dataclass(frozen=True)
class AdapterInfo:
    name: str
    purpose: str
    enabled: bool = False

BUILTIN_ADAPTERS = (
    AdapterInfo("git", "版本和工作区检查", True),
    AdapterInfo("restic", "加密备份和恢复", True),
    AdapterInfo("github", "远程仓库和 CI 状态", False),
    AdapterInfo("baidu-netdisk", "百度网盘备份", True),
)
