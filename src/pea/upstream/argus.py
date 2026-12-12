"""上游服务：argus（整机指标与历史）。

argus 是本机的 Windows 任务管理器（`argus.exe --mcp`，路径由 `PEA_ARGUS_EXE` 指定），提供 10 个只读工具。
PEA 惰性启动它、长驻复用，server 退出时关闭（design.md §2.0）。
"""

from __future__ import annotations

import atexit
from typing import Any

from pea.errors import UPSTREAM_UNAVAILABLE
from pea.toolkits import detect
from pea.upstream.stdio_client import StdioMcpClient, UpstreamError

_client: StdioMcpClient | None = None
_atexit_registered = False


def _register_atexit() -> None:
    """上游子进程是 server 级资源：PEA 退出时必须把它带走，否则留下孤儿进程。"""
    global _atexit_registered
    if not _atexit_registered:
        atexit.register(close)
        _atexit_registered = True


def client() -> StdioMcpClient:
    """惰性启动并复用；进程死了自动重启一次。"""
    global _client
    if _client is not None and _client.alive():
        return _client

    path = detect.ARGUS_EXE
    if not path.exists():
        raise UpstreamError(
            f"找不到 argus：{path}",
            reason="argus 未安装",
        )

    _client = StdioMcpClient(command=str(path), args=["--mcp"], name="argus", timeout=90)
    try:
        _client.start()
    except UpstreamError:
        _client = None
        raise
    _register_atexit()
    return _client


def call(tool: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    try:
        return client().call(tool, arguments)
    except UpstreamError as exc:
        raise _as_pea_error(exc) from exc


def _as_pea_error(exc: UpstreamError):
    from pea.errors import PeaError

    return PeaError(
        UPSTREAM_UNAVAILABLE,
        f"argus 调用失败：{exc.message}",
        upstream="argus",
        hint="确认 argus.exe 存在且未被占用（用 PEA_ARGUS_EXE 指路）；必要时运行 pea doctor",
        **exc.details,
    )


def close() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None


def server_info() -> dict[str, Any]:
    try:
        instance = client()
    except UpstreamError as exc:
        return {"available": False, "reason": exc.message}
    return {
        "available": True,
        "server": getattr(instance, "server_info", {}),
        "tools": instance.tools,
    }


# ---------- 语义化封装 ----------


def metrics() -> dict[str, Any]:
    return call("list_history_metrics")


def overview() -> dict[str, Any]:
    return call("get_overview")


def history_processes(
    *, sort_by: str = "cpu", since: str = "", until: str = "", limit: int = 10
) -> dict[str, Any]:
    args: dict[str, Any] = {"sortBy": sort_by, "limit": limit}
    if since:
        args["from"] = since
    if until:
        args["to"] = until
    return call("get_history_processes", args)


def history_series(
    keys: list[str], *, since: str = "", until: str = "", points: int = 60
) -> dict[str, Any]:
    args: dict[str, Any] = {"keys": keys, "points": points}
    if since:
        args["from"] = since
    if until:
        args["to"] = until
    return call("get_history_series", args)


def find_events(*, since: str = "", until: str = "", limit: int = 10) -> dict[str, Any]:
    args: dict[str, Any] = {"limit": limit}
    if since:
        args["from"] = since
    if until:
        args["to"] = until
    return call("find_history_events", args)
