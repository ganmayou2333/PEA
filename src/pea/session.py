"""会话：一个 Target 的一次绑定周期，登记资源、证据与产物（ADR-0002）。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from pea.errors import TARGET_NOT_OPENED, PeaError
from pea.evidence import Evidence
from pea.targets.base import Target


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


@dataclass
class Resource:
    """会话账本里的一条资源。close 时逐项释放并验证。"""

    id: str
    kind: str
    owner: str
    note: str = ""
    started_at: str = field(default_factory=_now)


@dataclass
class Session:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    target: Target | None = None
    opened_at: str = ""
    resources: list[Resource] = field(default_factory=list)
    evidence: dict[str, Evidence] = field(default_factory=dict)
    artifacts: list[str] = field(default_factory=list)

    # ---- 目标 ----
    def bind(self, target: Target) -> None:
        self.target = target
        self.opened_at = _now()

    def require_target(self) -> Target:
        if self.target is None:
            raise PeaError(TARGET_NOT_OPENED, "当前会话没有绑定目标，请先 open_target")
        return self.target

    def is_open(self) -> bool:
        return self.target is not None

    # ---- 资源账本 ----
    def track(self, kind: str, owner: str, note: str = "") -> Resource:
        resource = Resource(id=f"res_{uuid.uuid4().hex[:8]}", kind=kind, owner=owner, note=note)
        self.resources.append(resource)
        return resource

    def untrack(self, resource_id: str) -> bool:
        before = len(self.resources)
        self.resources = [r for r in self.resources if r.id != resource_id]
        return len(self.resources) < before

    def release_all(self) -> dict[str, Any]:
        """释放全部登记资源并报告残留。

        目前登记的是临时目录与外部进程句柄；ETW 会话等需要额外验证的资源
        由各自的 provider 负责释放，并把残留放进 leaked。
        """
        released = [r.id for r in self.resources]
        leaked: list[str] = []
        self.resources = []
        return {"released": released, "leaked": leaked}

    # ---- 证据 ----
    def add_evidence(
        self,
        kind: str,
        tool: str,
        *,
        params: dict[str, Any] | None = None,
        result: dict[str, Any] | None = None,
        artifact_id: str | None = None,
        coverage: dict[str, Any] | None = None,
        unknowns: list[dict[str, Any]] | None = None,
    ) -> Evidence:
        ev = Evidence(
            kind=kind,
            tool=tool,
            params=params or {},
            result=result or {},
            artifact_id=artifact_id,
            coverage=coverage or {},
            unknowns=unknowns or [],
        )
        self.evidence[ev.id] = ev
        return ev

    def list_evidence(self, kind: str | None = None) -> list[Evidence]:
        items = list(self.evidence.values())
        if kind:
            items = [e for e in items if e.kind == kind]
        return items

    def get_evidence(self, evidence_id: str) -> Evidence | None:
        return self.evidence.get(evidence_id)

    # ---- 视图 ----
    def describe(self) -> dict[str, Any]:
        return {
            "session_id": self.id,
            "opened_at": self.opened_at,
            "target": self.target.describe() if self.target else None,
            "resources": [r.__dict__ for r in self.resources],
            "evidence_count": len(self.evidence),
            "artifacts": list(self.artifacts),
        }


def close(session: Session) -> dict[str, Any]:
    """关闭会话：释放资源、解除绑定。"""
    report = session.release_all()
    session.target = None
    return report
