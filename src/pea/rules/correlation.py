"""规则：卡顿与高温同时发生。

单看帧数据不知道环境，单看整机温度不知道影响。两个证据同时在场时，
才能说「这局的卡顿和散热压力落在同一个时间窗里」——但这仍然不是因果，
所以结论里写的是「先查散热」，并保留两条证据 ID 让人自己复核。
"""

from __future__ import annotations

from datetime import datetime

from pea.evidence import Evidence
from pea.rules.base import Rule, Verdict, register

STUTTER_RATIO = 2.0
STUTTER_MS = 33.0
HEAT_CELSIUS = 85.0


def _parse(value: object) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def _session_window(stats: dict) -> tuple[datetime | None, datetime | None]:
    session = stats.get("session") or {}
    start = _parse(session.get("started_at"))
    end = _parse(session.get("ended_at"))
    if start and end is None:
        duration = stats.get("duration_seconds") or session.get("duration_seconds")
        if duration:
            end = start.fromtimestamp(start.timestamp() + float(duration)).astimezone(start.tzinfo)
    return start, end


def _overlaps(
    start: datetime | None, end: datetime | None, from_at: datetime | None, to_at: datetime | None
) -> bool:
    if start is None or end is None or from_at is None or to_at is None:
        return False
    return start <= to_at and from_at <= end


def _stutter_with_heat(selected: dict[str, Evidence]) -> Verdict | None:
    frames_ev = selected["frames.stats"]
    machine_ev = selected["machine.history"]

    stats = (frames_ev.result or {}).get("stats") or {}
    frametime = stats.get("frametime_ms") or {}
    p50 = frametime.get("p50")
    p99 = frametime.get("p99")
    if not p50 or not p99:
        return None
    if p99 / p50 < STUTTER_RATIO or p99 < STUTTER_MS:
        return None

    session_start, session_end = _session_window(stats)
    if session_start is None or session_end is None:
        return None

    events = (machine_ev.result or {}).get("events") or []
    hottest = None
    for event in events:
        if "temperature" not in str(event.get("resource") or "").lower():
            continue
        peak = event.get("peak")
        if not isinstance(peak, (int, float)) or peak < HEAT_CELSIUS:
            continue
        # 必须真的与这局游戏时间窗重叠，否则不是「同一时段」
        if not _overlaps(
            session_start, session_end, _parse(event.get("from")), _parse(event.get("to"))
        ):
            continue
        if hottest is None or float(peak) > float(hottest["peak"]):
            hottest = event
    if hottest is None:
        return None

    session = stats.get("session") or {}
    return Verdict(
        rule_id="stutter_with_heat",
        conclusion=(
            f"{session.get('game', '这场游戏')} 的帧时间右尾很长（p50 {p50}ms → p99 {p99}ms），"
            f"同一时间窗内整机温度峰值 {hottest['peak']}{hottest.get('unit', '')}"
            f"（{hottest.get('from')} ~ {hottest.get('to')}）。"
            "两者同窗口出现，最可能的解释是散热/功耗限制导致的降频——"
            "先确认电源模式与风扇，再看是不是某段代码真在吃 CPU。"
        ),
        evidence_ids=(frames_ev.id, machine_ev.id),
        confidence="inferred",
    )


RULE = Rule(
    id="stutter_with_heat",
    title="卡顿与高温同时出现",
    requires=("frames.stats", "machine.history"),
    fn=_stutter_with_heat,
    description=(
        f"需要帧统计（p99/p50 ≥ {STUTTER_RATIO} 且 p99 ≥ {STUTTER_MS}ms）"
        f"与整机温度（≥ {HEAT_CELSIUS}°C）两类证据同时在场。"
    ),
    tags=("frames", "thermal", "correlation"),
)

register(RULE)
