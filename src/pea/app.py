"""应用上下文：持有会话、路径与通用动作。"""

from __future__ import annotations

from typing import Any

from pea import paths
from pea.evidence import Evidence
from pea.session import Session


class App:
    """一个 MCP server 实例对应一个 App，也就是一个会话。"""

    def __init__(self) -> None:
        self.session = Session()

    @property
    def workdir(self):
        return paths.session_dir(self.session.id)

    def record(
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
        return self.session.add_evidence(
            kind,
            tool,
            params=params,
            result=result,
            artifact_id=artifact_id,
            coverage=coverage,
            unknowns=unknowns,
        )
