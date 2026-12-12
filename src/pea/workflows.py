"""引导剧本：只给「该按什么顺序调哪些工具」，本身不做分析（GLOSSARY: Workflow）。"""

from __future__ import annotations

from typing import Any

WORKFLOWS: list[dict[str, Any]] = [
    {
        "id": "stutter",
        "title": "游戏卡顿 / 帧时间不稳",
        "when": "你说「这游戏卡」「掉帧」「1% low 很低」，且 GamePP 里有对应对局记录",
        "steps": [
            {
                "tool": "game_sessions",
                "why": "先找到那场对局，拿到 session_id 与时间窗",
                "params": {"limit": 30},
            },
            {
                "tool": "open_target",
                "why": "绑定 game_session 目标（读 GamePP 的历史库）",
                "params": {"kind": "game_session", "spec": "<session_id>"},
            },
            {
                "tool": "game_session_stats",
                "why": "拿到 avg / 1% low / 0.1% low / 卡顿帧列表",
            },
            {
                "tool": "machine_history",
                "why": "取同一时间窗的整机状态（argus），看是否有别的进程在抢资源",
                "params": {"from": "<开场时间>", "to": "<结束时间>"},
            },
            {
                "tool": "diagnose",
                "why": "跑规则。它会明确告诉你缺哪些证据，再决定要不要补采",
            },
            {
                "tool": "export_report",
                "why": "产出带证据 ID 的 HTML 报告",
            },
            {"tool": "close_target", "why": "释放会话"},
        ],
    },
    {
        "id": "startup",
        "title": "程序启动慢",
        "when": "你说「开这个程序要等很久」「启动就卡十几秒」",
        "steps": [
            {
                "tool": "open_target",
                "why": "绑定 live_process，launch=true 让 PEA 拉起它并在第 0 毫秒开始采集",
                "params": {"kind": "live_process", "spec": "<可执行文件或 PID>", "launch": True},
            },
            {"tool": "capture_startup", "why": "抓启动阶段（里程碑 2）"},
            {"tool": "startup_breakdown", "why": "把启动时间拆成模块加载 / IO / 初始化"},
            {"tool": "diagnose", "why": "判定：是磁盘 IO、还是 DLL 加载、还是首次 JIT"},
            {"tool": "close_target", "why": "释放会话与 PEA 启动的子进程"},
        ],
    },
    {
        "id": "leak",
        "title": "内存或句柄持续增长",
        "when": "你说「用久了就卡」「内存越占越多」",
        "steps": [
            {
                "tool": "open_target",
                "why": "绑定疑似泄漏的进程",
                "params": {"kind": "live_process"},
            },
            {"tool": "capture_memory", "why": "采一段时间的分配/GC 活动（里程碑 2）"},
            {"tool": "gc_summary", "why": "看 GC 次数与暂停时间是否随运行时间恶化"},
            {"tool": "machine_history", "why": "用 argus 历史确认增长是持续的还是阶段性的"},
            {"tool": "diagnose", "why": "判定：托管堆泄漏 / 原生分配 / 句柄泄漏"},
        ],
    },
    {
        "id": "regression",
        "title": "改版之后变慢了",
        "when": "你说「更新完就变卡」「换了驱动之后帧数掉了」",
        "steps": [
            {"tool": "game_sessions", "why": "取版本变更前后的两场对局"},
            {
                "tool": "open_target",
                "why": "分别绑定两场（两次会话）",
                "params": {"kind": "game_session"},
            },
            {"tool": "compare_profiles", "why": "对比帧时间分布位移与热点迁移（里程碑 3）"},
            {"tool": "diagnose", "why": "判定：是否落在同一瓶颈上"},
        ],
    },
]

_BY_ID = {w["id"]: w for w in WORKFLOWS}


def list_workflows() -> list[dict[str, Any]]:
    return [
        {"id": w["id"], "title": w["title"], "when": w["when"], "step_count": len(w["steps"])}
        for w in WORKFLOWS
    ]


def render(workflow_id: str) -> dict[str, Any] | None:
    return _BY_ID.get(workflow_id)
