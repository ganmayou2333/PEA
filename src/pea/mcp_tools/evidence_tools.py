"""证据追溯工具。"""

from __future__ import annotations

from typing import Any

from mcp.types import ToolAnnotations

from pea.app import App
from pea.errors import INVALID_ARGUMENT, PeaError
from pea.mcp_tools._util import ok, safe

_READ = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)


def _list(app: App, kind: str, limit: int, cursor: str) -> dict[str, Any]:
    if limit < 1 or limit > 500:
        raise PeaError(INVALID_ARGUMENT, "limit 必须在 1..500 之间")
    offset = int(cursor) if cursor else 0
    if offset < 0:
        raise PeaError(INVALID_ARGUMENT, "cursor 必须 >= 0")

    items = app.session.list_evidence(kind or None)
    page = items[offset : offset + limit]
    next_cursor = str(offset + limit) if offset + limit < len(items) else None
    return ok(
        {
            "items": [e.summary() for e in page],
            "total": len(items),
            "next_cursor": next_cursor,
        }
    )


def _read(app: App, evidence_id: str) -> dict[str, Any]:
    if not evidence_id:
        raise PeaError(INVALID_ARGUMENT, "evidence_id 不能为空")
    evidence = app.session.get_evidence(evidence_id)
    if evidence is None:
        raise PeaError(
            "evidence_not_found",
            f"会话里没有 {evidence_id}",
            available=len(app.session.evidence),
        )
    return ok(evidence.to_dict())


def register(server, app: App) -> None:
    @server.tool(name="list_evidence", annotations=_READ)
    def list_evidence(kind: str = "", limit: int = 50, cursor: str = "") -> dict[str, Any]:
        """分页列出当前会话的 Evidence（不返回完整结果，只有摘要）。

        Args:
            kind: 按证据种类过滤（省略=全部）
            limit: 每页条数，1..500
            cursor: 上一页返回的 next_cursor
        """
        return safe(_list, app, kind, limit, cursor)

    @server.tool(name="read_evidence", annotations=_READ)
    def read_evidence(evidence_id: str) -> dict[str, Any]:
        """读取一条 Evidence 的完整内容（参数、结果、覆盖、未知项）。"""
        return safe(_read, app, evidence_id)
