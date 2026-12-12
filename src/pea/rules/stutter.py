"""样例规则：帧时间右尾过长。

这是第一条真实规则，用来验证「判定必须引用证据 ID」这条契约。
它只依赖 `frames.stats` 一种证据，缺了就会被 diagnose 列为 skipped。
"""

from __future__ import annotations

from pea.evidence import Evidence
from pea.rules.base import Rule, Verdict, register


def _stutter_tail(selected: dict[str, Evidence]) -> Verdict | None:
    evidence = selected["frames.stats"]
    stats = (evidence.result or {}).get("stats") or {}
    frametime = stats.get("frametime_ms") or {}

    p50 = frametime.get("p50")
    p99 = frametime.get("p99")
    if not p50 or not p99:
        return None

    ratio = p99 / p50
    # 两个条件都要满足：相对右尾长（>2×p50），且绝对值确实低于 30fps（>33ms）
    if ratio < 2.0 or p99 < 33.0:
        return None

    low = frametime.get("fps_1pct_low")
    stutters = stats.get("stutter_count", 0)
    return Verdict(
        rule_id="stutter_tail",
        conclusion=(
            f"帧时间右尾过长：p50 {p50}ms → p99 {p99}ms（{ratio:.1f}×），"
            f"1% low {low} fps，卡顿帧 {stutters} 个。"
            "平均帧可能不低，但体感会卡——这才是「掉帧」的真实形状。"
            "下一步查这些卡顿帧发生时 GPU 占用/温度/CPU 是否同时异常。"
        ),
        evidence_ids=(evidence.id,),
        confidence="derived",
    )


RULE = Rule(
    id="stutter_tail",
    title="帧时间右尾过长（1% low 远低于平均帧）",
    requires=("frames.stats",),
    fn=_stutter_tail,
    description="p99 帧时间超过 p50 的两倍且绝对值 > 33ms 时成立；需要 frames.stats 证据。",
    tags=("frames", "stutter"),
)

register(RULE)
