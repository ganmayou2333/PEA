"""历史查询工具（argus / GamePP）。"""

from __future__ import annotations

from typing import Any

from mcp.types import ToolAnnotations

from pea import analysis, upstream
from pea.app import App
from pea.errors import INVALID_ARGUMENT, PeaError
from pea.mcp_tools._util import ok, safe
from pea.providers import gamepp

_READ = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)


def _machine_history(app: App, since: str, until: str, metric: str, top: int) -> dict[str, Any]:
    """整机历史：走 argus 上游（惰性启动、长驻复用）。"""
    allowed = {"", "cpu", "memory", "disk", "network", "gpu"}
    metric = (metric or "").strip().lower()
    if metric not in allowed:
        raise PeaError(INVALID_ARGUMENT, f"未知的 metric：{metric}", allowed=sorted(allowed - {""}))
    if not 1 <= top <= 100:
        raise PeaError(INVALID_ARGUMENT, "top 必须在 1..100 之间")

    unknowns: list[dict[str, Any]] = []

    # 绑定的是游戏会话时，把「没给时间」解释成「这局游戏的时间窗」。
    # 否则 thermal_peak 之类只看 machine.history 的规则，会把几小时后才出现的
    # 高温事件算到这局头上——那是错的，且很容易误导人。
    bound = app.session.target
    window_from_target = False
    if bound is not None and getattr(bound, "kind", None) == "game_session":
        described = getattr(bound, "session", None)
        described = described.to_dict() if described is not None else {}
        if not since and described.get("started_at"):
            since = str(described["started_at"])
            window_from_target = True
        if not until and described.get("ended_at"):
            until = str(described["ended_at"])
            window_from_target = True
        if not until:
            unknowns.append(
                {
                    "kind": "session_end_unknown",
                    "what": "这局游戏没有 endtime",
                    "why": "整机事件只按开始时间过滤，之后的事件也可能被算进来；"
                    "判断「同一时段」请显式传 until",
                }
            )

    payload: dict[str, Any] = {
        "range": {"since": since or "(默认 24h)", "until": until or "(现在)"},
    }
    payload["range"]["resolved_from_target"] = window_from_target

    if metric:
        payload["metric"] = metric
        payload["processes"] = upstream.argus.history_processes(
            sort_by=metric, since=since, until=until, limit=top
        ).get("processes", [])
    else:
        payload["metric"] = "all"
        payload["metrics"] = upstream.argus.metrics()
        payload["events"] = upstream.argus.find_events(since=since, until=until, limit=top).get(
            "events", []
        )
        overview = upstream.argus.overview()
        history = (overview or {}).get("history") or {}
        payload["upstream_range"] = {
            "from": history.get("from"),
            "to": history.get("to"),
            "recording": history.get("recording"),
        }
        if since and history.get("from") and str(since) < str(history["from"]):
            unknowns.append(
                {
                    "kind": "range_not_covered",
                    "what": f"请求从 {since} 开始",
                    "why": f"argus 的记录只从 {history['from']} 开始，更早的时间没有数据",
                }
            )
        unknowns.append(
            {
                "kind": "aggregate_only",
                "what": "未指定 metric",
                "why": "返回可用指标与峰值事件；要逐进程排名请指定 metric",
            }
        )

    evidence = app.record(
        "machine.history",
        "machine_history",
        params={"since": since, "until": until, "metric": metric, "top": top},
        result=payload,
        coverage={"upstream": "argus", "requested_top": top},
        unknowns=unknowns,
    )
    return ok(payload, evidence)


def _game_sessions(app: App, limit: int) -> dict[str, Any]:
    limit = max(1, min(int(limit), 200))
    con = gamepp.open_db()
    try:
        sessions = [s.to_dict() for s in gamepp.list_sessions(con, limit)]
    finally:
        con.close()

    evidence = app.record(
        "gamepp.sessions",
        "game_sessions",
        params={"limit": limit},
        result={"sessions": sessions},
        coverage={"returned": len(sessions)},
        unknowns=[] if sessions else [{"kind": "no_sessions", "what": "GamePP 库里没有会话"}],
    )
    return ok({"sessions": sessions, "count": len(sessions)}, evidence)


def _game_session_stats(app: App, session_id: str) -> dict[str, Any]:
    bound = app.session.target
    outcome = analysis.game.require_session(session_id or None, bound)
    stats = outcome["stats"]

    evidence = app.record(
        "frames.stats",
        "game_session_stats",
        params={"session_id": session_id or None},
        result={"stats": stats, "series": outcome["series"]},
        coverage=outcome["coverage"],
        unknowns=outcome["unknowns"],
    )
    return ok({"stats": stats, "series": outcome["series"]}, evidence)


def register(server, app: App) -> None:
    @server.tool(name="machine_history", annotations=_READ)
    def machine_history(
        since: str = "", until: str = "", metric: str = "", top: int = 10
    ) -> dict[str, Any]:
        """查询本机历史指标（数据来自 argus）。

        Args:
            since: 起始时间（ISO 8601，省略=24 小时前）
            until: 结束时间（省略=现在）
            metric: cpu | memory | disk | network | gpu（省略=全部）
            top: 返回前 N 个进程/事件
        """
        return safe(_machine_history, app, since, until, metric, top)

    @server.tool(name="game_sessions", annotations=_READ)
    def game_sessions(limit: int = 20) -> dict[str, Any]:
        """列出 GamePP 记录的历史游戏会话。

        Args:
            limit: 返回最近 N 场
        """
        return safe(_game_sessions, app, limit)

    @server.tool(name="game_session_stats", annotations=_READ)
    def game_session_stats(session_id: str = "") -> dict[str, Any]:
        """单场游戏的帧时间与硬件统计（avg / 1% low / 0.1% low / 卡顿帧）。

        Args:
            session_id: GamePP 会话 id（starttime 或 BaseInfo.id），省略=最近一场
        """
        return safe(_game_session_stats, app, session_id)
