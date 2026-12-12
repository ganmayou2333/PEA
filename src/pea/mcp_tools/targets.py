"""目标与会话工具。"""

from __future__ import annotations

from typing import Any

from mcp.types import ToolAnnotations

from pea.app import App
from pea.errors import TARGET_BUSY, PeaError, not_implemented
from pea.mcp_tools._util import ok, safe
from pea.providers.registry import probe

_READ = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)
_WRITE_SAFE = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
)


def _open(app: App, kind: str, spec: str, launch: bool) -> dict[str, Any]:
    if app.session.is_open():
        raise PeaError(
            TARGET_BUSY,
            "已有绑定目标，请先 close_target",
            current=app.session.target.fingerprint() if app.session.target else None,
        )
    if launch:
        raise not_implemented("launch（拉起目标进程）", "里程碑 2")

    from pea.targets import build

    target = build(kind, spec)
    described = target.describe()
    capabilities = [c.to_dict() for c in probe(target)]
    app.session.bind(target)

    evidence = app.record(
        "target.bound",
        "open_target",
        params={"kind": kind, "spec": spec},
        result={"target": described, "capabilities": capabilities},
        coverage={"target_described": True},
    )
    available = [c["name"] for c in capabilities if c["available"]]
    return ok(
        {"target": described, "capabilities": capabilities, "available": available},
        evidence,
        session_id=app.session.id,
    )


def _info(app: App) -> dict[str, Any]:
    target = app.session.require_target()
    described = target.describe()
    capabilities = [c.to_dict() for c in probe(target)]
    evidence = app.record(
        "target.info",
        "target_info",
        result={"target": described, "capabilities": capabilities},
    )
    return ok(
        {
            "target": described,
            "capabilities": capabilities,
            "evidence": [e.summary() for e in app.session.list_evidence()],
            "artifacts": list(app.session.artifacts),
            "resources": [r.__dict__ for r in app.session.resources],
        },
        evidence,
        session_id=app.session.id,
    )


def _close(app: App) -> dict[str, Any]:
    if not app.session.is_open():
        return ok({"released": [], "leaked": [], "note": "没有打开的目标"})
    target_repr = app.session.target.fingerprint() if app.session.target else None
    report = app.session.release_all()
    app.session.target = None
    evidence = app.record(
        "target.closed",
        "close_target",
        params={"target": target_repr},
        result=report,
    )
    leaked = report.get("leaked") or []
    return ok(
        {"released": report.get("released", []), "leaked": leaked},
        evidence,
        code=None if not leaked else "resource_leaked",
    )


def register(server, app: App) -> None:
    @server.tool(name="open_target", annotations=_WRITE_SAFE)
    def open_target(kind: str, spec: str = "", launch: bool = False) -> dict[str, Any]:
        """绑定一个分析目标（一个会话只能绑定一个）。

        Args:
            kind: live_process | artifact_file | machine | game_session
            spec: live_process 填 PID 或进程名；artifact_file 填文件路径；
                  machine 留空；game_session 填 GamePP 会话 id（留空=最近一场）
            launch: 仅 live_process 有效：由 PEA 拉起进程以便从第 0 毫秒开始采集
                    （v0.1 尚未实现，会返回 not_implemented）
        """
        return safe(_open, app, kind, spec, launch)

    @server.tool(name="target_info", annotations=_READ)
    def target_info() -> dict[str, Any]:
        """当前绑定目标的详情、能力表、已有证据与产物。"""
        return safe(_info, app)

    @server.tool(name="close_target", annotations=_WRITE_SAFE)
    def close_target() -> dict[str, Any]:
        """关闭当前会话：释放全部资源并上报残留。"""
        return safe(_close, app)
