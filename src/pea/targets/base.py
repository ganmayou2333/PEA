"""Target 基类。一个 Session 绑定一个 Target（ADR-0002）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Target:
    """被绑定的唯一分析对象。"""

    kind: str
    spec: str
    opened_at: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def describe(self) -> dict[str, Any]:
        """返回人类与 LLM 都能读的目标描述。"""
        return {"kind": self.kind, "spec": self.spec, "opened_at": self.opened_at}

    def fingerprint(self) -> str:
        """用于 Artifact 元数据的稳定指纹。"""
        return f"{self.kind}:{self.spec}"
