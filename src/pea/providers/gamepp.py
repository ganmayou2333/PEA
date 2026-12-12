"""GamePP 数据源：直读 SQLite（ADR-0004）。

库结构（实测 2026-12-12，GamePP 5.6.63.420）：

    GamePP_BaseInfo         每场游戏一行：id(自增), processpath(exe), exec_path(盘符PII),
                            starttime(Unix 秒), endtime, gametime, resolutions, dx_version
    "<starttime>"           每场一张采样表，列：fps, fps1, fps01, frametime(ms),
                            cpuload, gpuload, 温度/频率/功耗/内存 ...（部分值带 "|" 后缀）

要点：
- **表名是 starttime，不是 BaseInfo.id**。
- 采样不是 1Hz：2400s 的会话有 6548 行（≈2.7Hz），所以采样间隔按 (end-start)/行数 估算，
  估不出来就进 Unknown，绝不假装知道。
- 只读打开（mode=ro&immutable=1），不碰 UserData / Apps。
"""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from pea.errors import TARGET_NOT_FOUND, PeaError

BASE_INFO = "GamePP_BaseInfo"


def db_path() -> Path | None:
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return None
    path = Path(local) / "GamePP" / "common" / "Data" / "GamePP5.dll"
    return path if path.exists() else None


def open_db() -> sqlite3.Connection:
    path = db_path()
    if path is None:
        raise PeaError(TARGET_NOT_FOUND, "找不到 GamePP 数据库（common\\Data\\GamePP5.dll）")
    uri = f"file:{path.as_posix()}?mode=ro&immutable=1"
    con = sqlite3.connect(uri, uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    return con


# ---------- 值解析 ----------


def _num(value: Any) -> float | None:
    """解析可能带 '|' 后缀、可能为空的数值。"""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().strip("|")
    if not text:
        return None
    head = text.split("|")[0].strip()
    try:
        return float(head)
    except ValueError:
        return None


def _ints(value: Any) -> list[int]:
    if value is None:
        return []
    out: list[int] = []
    for part in str(value).split("|"):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(int(float(part)))
        except ValueError:
            continue
    return out


def _iso(ts: Any) -> str | None:
    try:
        return datetime.fromtimestamp(int(ts)).astimezone().isoformat(timespec="seconds")
    except (TypeError, ValueError, OSError):
        return None


# ---------- 会话 ----------


@dataclass
class SessionRow:
    base_id: int
    table: str
    game: str
    start_ts: int
    end_ts: int | None
    gametime: int | None
    resolution: str | None
    dx_version: str | None
    has_table: bool = True
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def duration_seconds(self) -> int | None:
        if self.end_ts and self.start_ts:
            return max(0, int(self.end_ts) - int(self.start_ts))
        return int(self.gametime) if self.gametime else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.table,
            "base_id": self.base_id,
            "game": self.game,
            "started_at": _iso(self.start_ts),
            "ended_at": _iso(self.end_ts) if self.end_ts else None,
            "duration_seconds": self.duration_seconds,
            "resolution": self.resolution,
            "dx_version": self.dx_version,
            "has_samples": self.has_table,
        }


def _table_names(con: sqlite3.Connection) -> set[str]:
    return {row[0] for row in con.execute("select name from sqlite_master where type='table'")}


def list_sessions(con: sqlite3.Connection, limit: int = 20) -> list[SessionRow]:
    tables = _table_names(con)
    rows = con.execute(
        f"""select id, processpath, starttime, endtime, gametime, resolutions, dx_version
            from {BASE_INFO} order by starttime desc"""
    ).fetchall()
    out: list[SessionRow] = []
    for row in rows:
        start = row["starttime"]
        if start is None:
            continue
        table = str(int(start))
        out.append(
            SessionRow(
                base_id=int(row["id"]),
                table=table,
                game=str(row["processpath"] or "?"),
                start_ts=int(start),
                end_ts=int(row["endtime"]) if row["endtime"] else None,
                gametime=int(row["gametime"]) if row["gametime"] else None,
                resolution=row["resolutions"],
                dx_version=row["dx_version"],
                has_table=table in tables,
            )
        )
        if len(out) >= limit:
            break
    return out


def resolve_session(con: sqlite3.Connection, spec: str | None) -> SessionRow:
    """spec 可为空（最近一场）、表名(starttime)、或 BaseInfo.id。"""
    if not spec:
        sessions = list_sessions(con, limit=1)
        if not sessions:
            raise PeaError(TARGET_NOT_FOUND, "GamePP 库里没有任何游戏会话")
        return sessions[0]

    text = str(spec).strip()
    tables = _table_names(con)
    if not text.isdigit():
        raise PeaError(TARGET_NOT_FOUND, f"会话 id 必须是数字：{text}")

    # 先按表名（starttime）找
    row = con.execute(
        f"""select id, processpath, starttime, endtime, gametime, resolutions, dx_version
            from {BASE_INFO} where starttime = ? limit 1""",
        (int(text),),
    ).fetchone()
    if row is None:
        # 再按 BaseInfo.id 找
        row = con.execute(
            f"""select id, processpath, starttime, endtime, gametime, resolutions, dx_version
                from {BASE_INFO} where id = ? limit 1""",
            (int(text),),
        ).fetchone()
    if row is None:
        raise PeaError(TARGET_NOT_FOUND, f"GamePP 里没有会话 {text}")

    table = str(int(row["starttime"]))
    return SessionRow(
        base_id=int(row["id"]),
        table=table,
        game=str(row["processpath"] or "?"),
        start_ts=int(row["starttime"]),
        end_ts=int(row["endtime"]) if row["endtime"] else None,
        gametime=int(row["gametime"]) if row["gametime"] else None,
        resolution=row["resolutions"],
        dx_version=row["dx_version"],
        has_table=table in tables,
    )


# ---------- 采样序列 ----------


def _quantile(sorted_values: list[float], q: float) -> float:
    if not sorted_values:
        return float("nan")
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = q * (len(sorted_values) - 1)
    low = int(pos)
    high = min(low + 1, len(sorted_values) - 1)
    frac = pos - low
    return sorted_values[low] * (1 - frac) + sorted_values[high] * frac


def read_frames(con: sqlite3.Connection, session: SessionRow) -> list[dict[str, Any]]:
    """按 id 顺序读全部采样行，转成干净的数值字典。"""
    if not session.has_table:
        return []
    cur = con.execute(
        f"""select id, fps, fps1, fps01, frametime, cpuload, gpuload,
                   cputemperature, gputemperature, cpuclockAVG, gpupower, cpupower, memory
            from "{session.table}" order by id"""
    )
    frames: list[dict[str, Any]] = []
    for row in cur:
        frames.append(
            {
                "i": int(row["id"]),
                "fps": _num(row["fps"]),
                "fps1": _num(row["fps1"]),
                "fps01": _num(row["fps01"]),
                "frametime": _num(row["frametime"]),
                "cpu_load": _num(row["cpuload"]),
                "gpu_load": _num(row["gpuload"]),
                "cpu_temp": _num(row["cputemperature"]),
                "gpu_temp": _num(row["gputemperature"]),
                "cpu_clock": _num(row["cpuclockAVG"]),
                "cpu_power": _num(row["cpupower"]),
                "gpu_power": _num(row["gpupower"]),
                "memory": _num(row["memory"]),
            }
        )
    return frames


def session_stats(session: SessionRow, frames: list[dict[str, Any]]) -> dict[str, Any]:
    """一场游戏的帧时间与硬件统计。"""
    frametimes = sorted(f["frametime"] for f in frames if f["frametime"] is not None)
    fps_values = [f["fps"] for f in frames if f["fps"] is not None]

    interval = None
    if frames and session.duration_seconds:
        interval = round(session.duration_seconds / len(frames), 3)

    stats: dict[str, Any] = {
        "session": session.to_dict(),
        "samples": len(frames),
        "duration_seconds": session.duration_seconds,
        "sample_interval_s": interval,
        "fps": {},
        "frametime_ms": {},
        "hardware": {},
        "stutters": [],
        "gamepp_rolling_lows": {},
    }
    if not frames:
        return stats

    if fps_values:
        stats["fps"] = {
            "avg": round(sum(fps_values) / len(fps_values), 1),
            "min": round(min(fps_values), 1),
            "max": round(max(fps_values), 1),
        }

    if frametimes:
        p50 = _quantile(frametimes, 0.50)
        p95 = _quantile(frametimes, 0.95)
        p99 = _quantile(frametimes, 0.99)
        p999 = _quantile(frametimes, 0.999)
        stats["frametime_ms"] = {
            "p50": round(p50, 2),
            "p95": round(p95, 2),
            "p99": round(p99, 2),
            "p99_9": round(p999, 2),
            "max": round(max(frametimes), 2),
            # 「1% low」标准定义：1000 / p99 帧时间
            "fps_1pct_low": round(1000 / p99, 1) if p99 > 0 else None,
            "fps_0p1pct_low": round(1000 / p999, 1) if p999 > 0 else None,
        }

        # 卡顿帧：超过 2×p50 且绝对值超过 33.3ms（低于 30fps 的帧）
        threshold = max(p50 * 2, 33.3)
        for frame in frames:
            value = frame["frametime"]
            if value is not None and value > threshold:
                seconds = round((frame["i"] - 1) * interval, 1) if interval is not None else None
                stats["stutters"].append(
                    {
                        "at_seconds": seconds,
                        "frametime_ms": round(value, 1),
                        "fps": round(frame["fps"], 1) if frame["fps"] else None,
                    }
                )
        stats["stutters"].sort(key=lambda s: s["frametime_ms"], reverse=True)
        stats["stutter_count"] = len(stats["stutters"])
        stats["stutters"] = stats["stutters"][:10]
        stats["stutter_threshold_ms"] = round(threshold, 1)

    for key, column in (
        ("cpu_load_avg", "cpu_load"),
        ("gpu_load_avg", "gpu_load"),
        ("cpu_temp_max", "cpu_temp"),
        ("gpu_temp_max", "gpu_temp"),
        ("cpu_clock_avg_mhz", "cpu_clock"),
        ("cpu_power_avg_w", "cpu_power"),
        ("gpu_power_avg_w", "gpu_power"),
        ("memory_avg_pct", "memory"),
    ):
        values = [f[column] for f in frames if f.get(column) is not None]
        if values:
            if key.endswith(("_max",)):
                stats["hardware"][key] = round(max(values), 1)
            else:
                stats["hardware"][key] = round(sum(values) / len(values), 1)

    for key, column in (("fps1_min", "fps1"), ("fps01_min", "fps01")):
        values = [f[column] for f in frames if f.get(column) is not None]
        if values:
            stats["gamepp_rolling_lows"][key] = round(min(values), 1)

    return stats


def frame_series(
    session: SessionRow, frames: list[dict[str, Any]], max_points: int = 300
) -> dict[str, Any]:
    """降采样后的帧时间序列，供画图或长窗口对比。"""
    points = [f for f in frames if f["frametime"] is not None]
    if not points:
        return {"points": [], "downsample": None}
    step = max(1, len(points) // max_points)
    sampled = points[::step]
    return {
        "downsample": step,
        "points": [
            {
                "i": p["i"],
                "frametime_ms": round(p["frametime"], 2),
                "fps": round(p["fps"], 1) if p["fps"] else None,
            }
            for p in sampled
        ],
    }


def coverage(session: SessionRow, frames: list[dict[str, Any]]) -> dict[str, Any]:
    cov: dict[str, Any] = {
        "samples": len(frames),
        "expected_duration_seconds": session.duration_seconds,
    }
    if frames and session.duration_seconds:
        cov["sample_interval_s"] = round(session.duration_seconds / len(frames), 3)
    else:
        cov["sample_interval_s"] = None
    return cov


def unknowns(session: SessionRow, frames: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if session.end_ts is None:
        out.append(
            {
                "kind": "incomplete_session",
                "what": "会话没有 endtime",
                "why": "游戏可能异常退出或仍在进行，时长按采样数推断不可靠",
            }
        )
    if not session.has_table:
        out.append(
            {
                "kind": "missing_samples",
                "what": f"缺少采样表 {session.table}",
                "why": "GamePP 未写入逐帧数据（可能是极短会话）",
            }
        )
    if frames and session.duration_seconds:
        interval = session.duration_seconds / len(frames)
        if interval <= 0 or interval > 5:
            out.append(
                {
                    "kind": "sample_interval_unreliable",
                    "what": f"采样间隔估算为 {interval:.2f}s",
                    "why": "超出合理范围（0–5s），卡顿帧的时间定位不可靠",
                }
            )
    return out
