"""Evidence：一次工具调用产生的、带 ID 的可引用观察。

粒度定义见 GLOSSARY.md：**一次工具调用 = 一条 Evidence**。
Evidence 不是原始数据（那是 Artifact），它记录「调用时看到了什么」。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


def _now() -> str:
    return datetime.now(UTC).astimezone().isoformat(timespec="seconds")


def make_id(kind: str, params: dict[str, Any], result: dict[str, Any], created_at: str) -> str:
    """Evidence ID = 内容的哈希前缀，天然去重且可复现。"""
    blob = json.dumps(
        {"kind": kind, "params": params, "result": result, "at": created_at},
        ensure_ascii=False,
        sort_keys=True,
        default=str,
    )
    return "ev_" + hashlib.sha256(blob.encode("utf-8")).hexdigest()[:20]


@dataclass
class Evidence:
    """一条可引用观察。"""

    kind: str
    tool: str
    params: dict[str, Any] = field(default_factory=dict)
    result: dict[str, Any] = field(default_factory=dict)
    artifact_id: str | None = None
    coverage: dict[str, Any] = field(default_factory=dict)
    unknowns: list[dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=_now)
    id: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            self.id = make_id(self.kind, self.params, self.result, self.created_at)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def summary(self) -> dict[str, Any]:
        """列表视图：不返回完整结果，避免把大对象塞进上下文。"""
        return {
            "id": self.id,
            "kind": self.kind,
            "tool": self.tool,
            "artifact_id": self.artifact_id,
            "created_at": self.created_at,
            "coverage": self.coverage,
            "unknown_count": len(self.unknowns),
        }
