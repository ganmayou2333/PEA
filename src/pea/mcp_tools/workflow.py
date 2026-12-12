"""引导剧本工具：只给建议，不做分析。"""

from __future__ import annotations

from typing import Any

from mcp.types import ToolAnnotations

from pea import workflows
from pea.app import App
from pea.errors import INVALID_ARGUMENT, PeaError
from pea.mcp_tools._util import ok, safe

_READ = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)


def _render(workflow_id: str) -> dict[str, Any]:
    rendered = workflows.render(workflow_id)
    if rendered is None:
        raise PeaError(
            INVALID_ARGUMENT,
            f"没有名为 {workflow_id} 的剧本",
            available=[w["id"] for w in workflows.list_workflows()],
        )
    return ok(rendered)


def register(server, app: App) -> None:
    @server.tool(name="workflow_list", annotations=_READ)
    def workflow_list() -> dict[str, Any]:
        """列出可用的引导剧本（每种性能问题该按什么顺序调哪些工具）。"""
        return safe(lambda: ok({"workflows": workflows.list_workflows()}))

    @server.tool(name="workflow_render", annotations=_READ)
    def workflow_render(id: str) -> dict[str, Any]:
        """渲染一个剧本：适用场景 + 有序步骤 + 每步该调哪个工具。

        Args:
            id: 剧本 id（见 workflow_list）
        """
        return safe(_render, id)
