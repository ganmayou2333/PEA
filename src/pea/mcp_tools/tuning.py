"""系统调优检查工具（只读）：tuning_catalog / tuning_audit。

知识来源是 docs/tuning-oss-candidates.md 的预选项目；本模块只读系统，绝不写。
"""

from __future__ import annotations

from typing import Any

from mcp.types import ToolAnnotations

from pea import tuning
from pea.app import App
from pea.errors import INVALID_ARGUMENT, PeaError
from pea.mcp_tools._util import ok, safe

_READ = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)

_ALLOWED = ("all", *tuning.CATEGORIES)
_READABLE_STATUSES = ("ok", "differs", "info")


def _require_category(category: str) -> None:
    """工具层先校验 category：非法输入一律稳定返回 invalid_argument。"""
    if category not in _ALLOWED:
        raise PeaError(
            INVALID_ARGUMENT,
            f"未知的 category：{category}",
            allowed=list(_ALLOWED),
        )


def _catalog(category: str = "all") -> dict[str, Any]:
    _require_category(category)
    try:
        items = tuning.catalog(category)
    except ValueError as exc:
        # 核心层的校验与工具层不一致时，也归为参数错误而不是 internal_error。
        raise PeaError(INVALID_ARGUMENT, str(exc), allowed=list(_ALLOWED)) from exc
    return ok(
        {
            "count": len(items),
            "category": category,
            "categories": tuning.CATEGORIES,
            "checks": items,
            "sources": tuning.sources_meta(),
            "policy": tuning.POLICY,
        }
    )


def _audit(app: App, category: str = "all") -> dict[str, Any]:
    _require_category(category)
    try:
        result = tuning.audit(category)
    except ValueError as exc:
        raise PeaError(INVALID_ARGUMENT, str(exc), allowed=list(_ALLOWED)) from exc
    checks = result.get("checks") or []
    unknowns = [
        {
            "kind": "tuning_check_unreadable",
            "check": item["id"],
            "why": item.get("unknown_reason") or "读不到",
        }
        for item in checks
        if item.get("status") == "unknown"
    ]
    summary = result.get("summary") or {}
    readable = sum(1 for item in checks if item.get("status") in _READABLE_STATUSES)
    evidence = app.record(
        "tuning.audit",
        "tuning_audit",
        params={"category": category},
        result=result,
        coverage={
            "checks_total": summary.get("total", len(checks)),
            "checks_readable": readable,
            "writes_performed": False,
        },
        unknowns=unknowns,
    )
    return ok(result, evidence)


def register(server, app: App) -> None:
    @server.tool(name="tuning_catalog", annotations=_READ)
    def tuning_catalog(category: str = "all") -> dict[str, Any]:
        """列出 PEA 内置的系统调优检查项、出处与建议（只读，不含实时读数）。

        每个检查项来自「预选开源项目」的 tweak 知识（Win11Debloat / winutil /
        Sophia-Script / GamingPCSetup 等）。PEA 只给建议，不会改注册表或服务。

        Args:
            category: all | gaming | visual | system | services | security
        """
        return safe(_catalog, category)

    @server.tool(name="tuning_audit", annotations=_READ)
    def tuning_audit(category: str = "all") -> dict[str, Any]:
        """只读审计当前 Windows 的调优状态并给建议（不修改任何设置）。

        逐项状态：ok（已符合建议）/ differs（与建议不同，附文字建议）/
        unknown（读不到，不下结论）/ info（仅报告，不判对错）。
        每次调用产生一条 tuning.audit Evidence，可引用与追溯。

        Args:
            category: all | gaming | visual | system | services | security
        """
        return safe(_audit, app, category)
