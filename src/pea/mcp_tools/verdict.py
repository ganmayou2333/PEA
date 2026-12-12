"""判定工具：跑规则、列规则（ADR-0003）。"""

from __future__ import annotations

from typing import Any

from mcp.types import ToolAnnotations

from pea import rules
from pea.app import App
from pea.mcp_tools._util import ok, safe

_READ = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)


def _diagnose(app: App, aspect: str) -> dict[str, Any]:
    app.session.require_target()
    by_kind: dict[str, Any] = {}
    for evidence in app.session.list_evidence():
        by_kind.setdefault(evidence.kind, evidence)

    outcome = rules.run(by_kind)
    evidence = app.record(
        "verdict.run",
        "diagnose",
        params={"aspect": aspect},
        result=outcome,
        coverage={"rules_total": len(rules.list_rules())},
        unknowns=[]
        if outcome["verdicts"]
        else [{"kind": "no_verdict", "why": "没有规则命中；见 skipped 与 inconclusive"}],
    )
    return ok(
        {
            "verdicts": outcome["verdicts"],
            "skipped": outcome["skipped"],
            "inconclusive": outcome.get("inconclusive", []),
            "rules_total": len(rules.list_rules()),
        },
        evidence,
    )


def register(server, app: App) -> None:
    @server.tool(name="diagnose", annotations=_READ)
    def diagnose(aspect: str = "auto") -> dict[str, Any]:
        """在当前目标与已有证据上跑判定规则。

        每条判定都引用证据 ID；缺证据的规则会出现在 skipped 里并说明缺什么。
        三态结果：verdicts（有结论）/ skipped（缺证据）/ inconclusive（跑了但没结论）。

        Args:
            aspect: auto | cpu | memory | frames | startup
        """
        return safe(_diagnose, app, aspect)

    @server.tool(name="rules_list", annotations=_READ)
    def rules_list() -> dict[str, Any]:
        """列出全部判定规则及其所需证据。"""
        return safe(
            lambda: ok(
                {
                    "rules": [
                        {
                            "id": r.id,
                            "title": r.title,
                            "requires": list(r.requires),
                            "description": r.description,
                            "tags": list(r.tags),
                        }
                        for r in rules.list_rules()
                    ],
                    "count": len(rules.list_rules()),
                }
            )
        )
