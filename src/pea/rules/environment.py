"""规则：掉帧的环境归因（内存 / GPU / CPU）。

`stutter_tail` 只说「帧时间右尾长」，不说为什么。这三条规则各拿一个可观测的
硬件平均值去对撞同一个卡顿形状，把「哪一侧还有余量、哪一侧已经吃满」分开说：

- `memory_pressure_stall` 内存全程高位 → 换页制造的毫秒级空档
- `gpu_headroom_stall`   GPU 明显没吃满 → 掉帧不是显卡算力问题
- `cpu_bound_stall`      CPU 接近打满 → 先看线程/后台争抢

三条都只依赖 `frames.stats`（GamePP 单场数据里已经带了 cpuload/gpuload/memory
的逐帧样本，`gamepp.session_stats` 已聚合成 `hardware.*_avg`）。
平均值是整场的宏观量，因此结论用「derived」而不是「observed」：
它支持「先查哪一侧」，但不构成因果。
"""

from __future__ import annotations

from pea.evidence import Evidence
from pea.rules.base import Rule, Verdict, register

# 与 stutter_tail / stutter_with_heat 保持同一套「卡顿形状」阈值：
# 相对右尾 ≥ 2×p50，且绝对值确实低于 30fps（> 33ms）。
STUTTER_RATIO = 2.0
STUTTER_MS = 33.0

# 环境阈值（都可论证，不是拍脑袋调出来的魔法数）：
# - 内存 ≥ 90%：Windows 会开始压缩/换页，帧时间最先抖
# - GPU ≤ 60%：还有四成余量，说明瓶颈不在显卡
# - CPU ≥ 90%：剩余不到一个逻辑核，任何调度都会变成掉帧
MEMORY_PRESSURE_PCT = 90.0
GPU_HEADROOM_PCT = 60.0
CPU_BOUND_PCT = 90.0


def _stutter_shape(stats: dict) -> tuple[float, float, float] | None:
    """取 (p50, p99, ratio)；不构成卡顿时返回 None。"""
    frametime = stats.get("frametime_ms") or {}
    p50 = frametime.get("p50")
    p99 = frametime.get("p99")
    if not p50 or not p99:
        return None
    ratio = float(p99) / float(p50)
    if ratio < STUTTER_RATIO or float(p99) < STUTTER_MS:
        return None
    return float(p50), float(p99), ratio


def _common(evidence: Evidence) -> tuple[dict, tuple[float, float, float]] | None:
    result = evidence.result or {}
    stats = result.get("stats") or {}
    shape = _stutter_shape(stats)
    if shape is None:
        return None
    return stats, shape


def _memory_pressure_stall(selected: dict[str, Evidence]) -> Verdict | None:
    evidence = selected["frames.stats"]
    outcome = _common(evidence)
    if outcome is None:
        return None
    stats, (p50, p99, ratio) = outcome

    memory = (stats.get("hardware") or {}).get("memory_avg_pct")
    if memory is None or float(memory) < MEMORY_PRESSURE_PCT:
        return None

    stutters = stats.get("stutter_count", 0)
    return Verdict(
        rule_id="memory_pressure_stall",
        conclusion=(
            f"内存全程均值 {memory}%（≥ {MEMORY_PRESSURE_PCT:.0f}%），"
            f"同一场里帧时间 p50 {p50}ms → p99 {p99}ms（{ratio:.1f}×），卡顿帧 {stutters} 个。"
            "内存高位时 Windows 会压缩并换出内存页，每次换页都是一个几十毫秒的空档，"
            "这正是「平均帧不难看、1% low 却很低」的典型来源。"
            "先把常驻内存降下来（关后台程序、加内存），再怀疑游戏本身。"
        ),
        evidence_ids=(evidence.id,),
        confidence="derived",
    )


def _gpu_headroom_stall(selected: dict[str, Evidence]) -> Verdict | None:
    evidence = selected["frames.stats"]
    outcome = _common(evidence)
    if outcome is None:
        return None
    stats, (p50, p99, ratio) = outcome

    gpu = (stats.get("hardware") or {}).get("gpu_load_avg")
    if gpu is None or float(gpu) > GPU_HEADROOM_PCT:
        return None

    return Verdict(
        rule_id="gpu_headroom_stall",
        conclusion=(
            f"GPU 占用全程均值只有 {gpu}%（≤ {GPU_HEADROOM_PCT:.0f}%），仍有明显余量；"
            f"但帧时间 p50 {p50}ms → p99 {p99}ms（{ratio:.1f}×）确实在抖。"
            "这说明瓶颈不在显卡算力：优先查内存换页、后台进程争抢 CPU、"
            "以及每帧提交/等待（驱动、垂直同步、资源流送）。"
            "提高画质通常不会让这类掉帧更糟，先别急着降分辨率。"
        ),
        evidence_ids=(evidence.id,),
        confidence="derived",
    )


def _cpu_bound_stall(selected: dict[str, Evidence]) -> Verdict | None:
    evidence = selected["frames.stats"]
    outcome = _common(evidence)
    if outcome is None:
        return None
    stats, (p50, p99, ratio) = outcome

    cpu = (stats.get("hardware") or {}).get("cpu_load_avg")
    if cpu is None or float(cpu) < CPU_BOUND_PCT:
        return None

    top = stats.get("top_cpu_process")  # 可选：单场数据里若带主占用进程
    return Verdict(
        rule_id="cpu_bound_stall",
        conclusion=(
            f"CPU 占用全程均值 {cpu}%（≥ {CPU_BOUND_PCT:.0f}%），已经接近打满；"
            f"帧时间 p50 {p50}ms → p99 {p99}ms（{ratio:.1f}×）。"
            + (f"整场 CPU 占用最高的是 {top}。" if top else "")
            + "这类掉帧先看线程争抢：后台程序、反作弊、编译/渲染任务，"
            "再看游戏内是否有多线程瓶颈（降画质对这类掉帧帮助有限）。"
        ),
        evidence_ids=(evidence.id,),
        confidence="derived",
    )


RULES = (
    Rule(
        id="memory_pressure_stall",
        title="内存高位 + 帧时间右尾长",
        requires=("frames.stats",),
        fn=_memory_pressure_stall,
        description=(
            f"单场 hardware.memory_avg_pct ≥ {MEMORY_PRESSURE_PCT:.0f}% 且帧时间"
            f" p99/p50 ≥ {STUTTER_RATIO}、p99 ≥ {STUTTER_MS}ms 时成立。"
        ),
        tags=("frames", "memory", "environment"),
    ),
    Rule(
        id="gpu_headroom_stall",
        title="GPU 未吃满却仍在掉帧",
        requires=("frames.stats",),
        fn=_gpu_headroom_stall,
        description=(
            f"单场 hardware.gpu_load_avg ≤ {GPU_HEADROOM_PCT:.0f}% 且帧时间"
            f" p99/p50 ≥ {STUTTER_RATIO}、p99 ≥ {STUTTER_MS}ms 时成立。"
        ),
        tags=("frames", "gpu", "environment"),
    ),
    Rule(
        id="cpu_bound_stall",
        title="CPU 接近打满 + 帧时间右尾长",
        requires=("frames.stats",),
        fn=_cpu_bound_stall,
        description=(
            f"单场 hardware.cpu_load_avg ≥ {CPU_BOUND_PCT:.0f}% 且帧时间"
            f" p99/p50 ≥ {STUTTER_RATIO}、p99 ≥ {STUTTER_MS}ms 时成立。"
        ),
        tags=("frames", "cpu", "environment"),
    ),
)

for _rule in RULES:
    register(_rule)
