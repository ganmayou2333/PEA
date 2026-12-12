"""维护工具：doctor。"""

from __future__ import annotations

import platform
from typing import Any

from mcp.types import ToolAnnotations

from pea.app import App
from pea.mcp_tools._util import ok, safe
from pea.toolkits import detect

_READ = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)

_REQUIRED_PY = (3, 11)


def _doctor(app: App, fix: bool) -> dict[str, Any]:
    summary = detect.summary()

    problems: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    py = platform.python_version_tuple()
    if tuple(int(x) for x in py[:2]) < _REQUIRED_PY:
        problems.append(
            {"check": "python_version", "detail": platform.python_version(), "need": ">=3.11"}
        )

    # 目录可写性
    try:
        probe = app.workdir / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        problems.append({"check": "profiles_writable", "detail": str(exc)})

    for key, status in summary["toolkits"].items():
        if not status["available"]:
            warnings.append({"check": f"toolkit:{key}", "detail": status["reason"]})

    for key, status in summary["upstreams"].items():
        if not status["available"]:
            warnings.append({"check": f"upstream:{key}", "detail": status["reason"]})

    etw = summary["etw_sessions"]
    leftover = []
    if etw.get("ok"):
        leftover = [s for s in etw.get("sessions", []) if s.upper().startswith("PEA")]

    elevation = detect.elevation_report()
    if not elevation["is_admin"]:
        warnings.append({"check": "elevation", "detail": elevation["hint"]})

    result = {
        "ok_overall": not problems,
        "fix_applied": False,
        "elevation": elevation,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "problems": problems,
        "warnings": warnings,
        "etw": etw,
        "leftover_etw_sessions": leftover,
        "toolkits": summary["toolkits"],
        "upstreams": summary["upstreams"],
    }
    if fix:
        result["fix_applied"] = False
        result["fix_note"] = "里程碑 1 不实现自动修复；残留清理在里程碑 2 提供"

    evidence = app.record(
        "doctor.run",
        "doctor",
        params={"fix": fix},
        result={
            "problems": len(problems),
            "warnings": len(warnings),
            "leftover_etw": leftover,
        },
        coverage={
            "toolkits_checked": len(summary["toolkits"]),
            "upstreams_checked": len(summary["upstreams"]),
        },
        unknowns=[{"kind": "unverified", "what": "nvidia-app 工具级可达性", "why": "只探测了端口"}],
    )
    return ok(result, evidence)


def register(server, app: App) -> None:
    @server.tool(name="doctor", annotations=_READ)
    def doctor(fix: bool = False) -> dict[str, Any]:
        """检查运行环境：外部工具、上游服务、ETW 遗留会话、目录可写性。

        Args:
            fix: 是否尝试修复（v0.1 只报告，不修复）
        """
        return safe(_doctor, app, fix)
