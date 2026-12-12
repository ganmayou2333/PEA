"""对比：两场游戏、两次采样之间的差异（基准与回归）。

两类对比：
- 帧对比：两场游戏会话的帧时间分布位移
- 热点对比：两个 CPU profile 的热点迁移

只报测量到的差值，不解释原因——原因归规则层。
"""

from __future__ import annotations

from typing import Any

# 差异小于这个比例视为噪音，不当作「变好/变差」
_NOISE_PCT = 3.0


def _pct_delta(baseline: float | None, candidate: float | None, *, higher_is_worse: bool) -> str:
    if baseline in (None, 0) or candidate is None:
        return "unknown"
    change = (float(candidate) - float(baseline)) / abs(float(baseline)) * 100
    if abs(change) < _NOISE_PCT:
        return "unchanged"
    worse = change > 0 if higher_is_worse else change < 0
    return "worse" if worse else "better"


def _delta_row(
    label: str,
    baseline: float | None,
    candidate: float | None,
    *,
    higher_is_worse: bool,
    unit: str = "",
) -> dict[str, Any]:
    if baseline is None or candidate is None or float(baseline) == 0:
        change_pct = None
    else:
        change_pct = round((float(candidate) - float(baseline)) / abs(float(baseline)) * 100, 2)
    return {
        "metric": label,
        "baseline": baseline,
        "candidate": candidate,
        "change_pct": change_pct,
        "unit": unit,
        "verdict": _pct_delta(baseline, candidate, higher_is_worse=higher_is_worse),
    }


def frames(base_stats: dict[str, Any], candidate_stats: dict[str, Any]) -> dict[str, Any]:
    base_ft = base_stats.get("frametime_ms") or {}
    cand_ft = candidate_stats.get("frametime_ms") or {}
    base_hw = base_stats.get("hardware") or {}
    cand_hw = candidate_stats.get("hardware") or {}

    rows = [
        _delta_row(
            "avg fps",
            (base_stats.get("fps") or {}).get("avg"),
            (candidate_stats.get("fps") or {}).get("avg"),
            higher_is_worse=False,
        ),
        _delta_row(
            "1% low fps",
            base_ft.get("fps_1pct_low"),
            cand_ft.get("fps_1pct_low"),
            higher_is_worse=False,
        ),
        _delta_row(
            "p50 帧时间", base_ft.get("p50"), cand_ft.get("p50"), higher_is_worse=True, unit="ms"
        ),
        _delta_row(
            "p99 帧时间", base_ft.get("p99"), cand_ft.get("p99"), higher_is_worse=True, unit="ms"
        ),
        _delta_row(
            "卡顿帧数",
            base_stats.get("stutter_count"),
            candidate_stats.get("stutter_count"),
            higher_is_worse=True,
        ),
        _delta_row(
            "GPU 平均占用",
            base_hw.get("gpu_load_avg"),
            cand_hw.get("gpu_load_avg"),
            higher_is_worse=True,
            unit="%",
        ),
        _delta_row(
            "GPU 最高温度",
            base_hw.get("gpu_temp_max"),
            cand_hw.get("gpu_temp_max"),
            higher_is_worse=True,
            unit="°C",
        ),
    ]

    changes = [r for r in rows if r["verdict"] in ("worse", "better")]
    summary = (
        f"{len(changes)} 项指标变化超出噪音阈值（{_NOISE_PCT}%）；"
        f"其中 {sum(1 for r in changes if r['verdict'] == 'worse')} 项变差。"
        if changes
        else f"所有指标变化都在噪音阈值（{_NOISE_PCT}%）以内。"
    )
    return {
        "mode": "frames",
        "baseline_session": (base_stats.get("session") or {}).get("session_id"),
        "candidate_session": (candidate_stats.get("session") or {}).get("session_id"),
        "rows": rows,
        "summary": summary,
    }


def hotspots(
    baseline_items: list[dict[str, Any]], candidate_items: list[dict[str, Any]]
) -> dict[str, Any]:
    base_map = {i["name"]: float(i.get("self_pct") or 0) for i in baseline_items}
    cand_map = {i["name"]: float(i.get("self_pct") or 0) for i in candidate_items}
    names = set(base_map) | set(cand_map)

    rows = []
    for name in names:
        before = base_map.get(name, 0.0)
        after = cand_map.get(name, 0.0)
        rows.append(
            {
                "name": name,
                "baseline_pct": round(before, 2),
                "candidate_pct": round(after, 2),
                "change_pp": round(after - before, 2),
            }
        )
    rows.sort(key=lambda r: abs(r["change_pp"]), reverse=True)

    newcomers = [r for r in rows if r["baseline_pct"] == 0 and r["candidate_pct"] > 0.5]
    vanished = [r for r in rows if r["candidate_pct"] == 0 and r["baseline_pct"] > 0.5]
    return {
        "mode": "hotspots",
        "rows": rows[:30],
        "newcomers": [r["name"] for r in newcomers[:10]],
        "vanished": [r["name"] for r in vanished[:10]],
        "summary": (
            f"占比变化最大的 {min(len(rows), 30)} 项已列出；"
            f"新出现 {len(newcomers)} 项，消失 {len(vanished)} 项。"
        ),
    }
