"""游戏帧数据分析：从 GamePP 会话算出统计量。"""

from __future__ import annotations

from typing import Any

from pea.errors import TARGET_NOT_FOUND, PeaError
from pea.providers import gamepp


def stats_for(spec: str | None, bound_target: Any = None) -> dict[str, Any]:
    """按 spec / 当前绑定目标 / 最近一场 的优先级取会话并算统计。"""
    con = gamepp.open_db()
    try:
        if spec:
            session = gamepp.resolve_session(con, spec)
        elif bound_target is not None and getattr(bound_target, "kind", None) == "game_session":
            session = bound_target.session or gamepp.resolve_session(con, None)
        else:
            session = gamepp.resolve_session(con, None)

        frames = gamepp.read_frames(con, session)
        stats = gamepp.session_stats(session, frames)
        series = gamepp.frame_series(session, frames)
        return {
            "stats": stats,
            "series": series,
            "coverage": gamepp.coverage(session, frames),
            "unknowns": gamepp.unknowns(session, frames),
        }
    finally:
        con.close()


def require_session(spec: str | None, bound_target: Any = None) -> dict[str, Any]:
    outcome = stats_for(spec, bound_target)
    if not outcome["stats"]["samples"]:
        raise PeaError(
            TARGET_NOT_FOUND,
            "这场游戏在 GamePP 里没有逐帧采样（可能是极短会话）",
            session=outcome["stats"]["session"],
        )
    return outcome
