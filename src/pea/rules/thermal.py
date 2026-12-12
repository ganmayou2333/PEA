"""规则：整机历史里的温度峰值。

温度墙是「游戏后半段越来越卡」的头号原因，而它只会出现在整机历史里
（GamePP 的单场帧数据看不到整机环境）。所以这条规则依赖 `machine.history`。
"""

from __future__ import annotations

from pea.evidence import Evidence
from pea.rules.base import Rule, Verdict, register

HOT_CELSIUS = 90.0


def _thermal_peak(selected: dict[str, Evidence]) -> Verdict | None:
    evidence = selected["machine.history"]
    result = evidence.result or {}
    events = result.get("events") or []

    hottest: dict | None = None
    for event in events:
        resource = str(event.get("resource") or "").lower()
        if "temperature" not in resource:
            continue
        peak = event.get("peak")
        if not isinstance(peak, (int, float)):
            continue
        if hottest is None or float(peak) > float(hottest["peak"]):
            hottest = event

    if hottest is None or float(hottest["peak"]) < HOT_CELSIUS:
        return None

    top = (hottest.get("topProgram") or {}).get("name")
    share = (hottest.get("topProgram") or {}).get("sharePercent")
    # 绑定的是「未结束的游戏会话」时，窗口没有右边界：这个高温事件
    # 完全可能发生在游戏结束之后。必须在结论里说清，不能让读者当成「游戏时的高温」。
    open_session = any(
        str(item.get("kind") or "") == "session_end_unknown" for item in (evidence.unknowns or [])
    )
    return Verdict(
        rule_id="thermal_peak",
        conclusion=(
            f"整机温度峰值 {hottest['peak']}{hottest.get('unit', '')}"
            f"（{hottest.get('from')} ~ {hottest.get('to')}）"
            + (f"，当时占用最高的是 {top}（{share}%）" if top else "")
            + (
                "。注意：这局游戏没有结束时间，无法确认该事件发生在游戏期间，"
                "要判断「游戏时的高温」请显式指定 until"
                if open_session
                else ""
            )
            + "。这个量级已经会触发降频；如果同一时段的帧时间同时恶化，先查散热与电源模式，再查代码。"
        ),
        evidence_ids=(evidence.id,),
        confidence="observed",
    )


RULE = Rule(
    id="thermal_peak",
    title="整机温度峰值超过阈值",
    requires=("machine.history",),
    fn=_thermal_peak,
    description=f"machine.history 里出现温度类事件的峰值 ≥ {HOT_CELSIUS}°C 时成立。",
    tags=("thermal", "machine"),
)

register(RULE)
