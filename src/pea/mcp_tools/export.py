"""产物导出：Markdown / 自包含 HTML。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from mcp.types import ToolAnnotations

from pea import rules
from pea.app import App
from pea.errors import INVALID_ARGUMENT, PeaError
from pea.mcp_tools._util import ok, safe
from pea.render import report as renderer

_WRITE = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)


def _export(app: App, fmt: str, include_verdicts: bool) -> dict[str, Any]:
    if fmt not in ("md", "html"):
        raise PeaError(INVALID_ARGUMENT, "format 只能是 md 或 html", got=fmt)

    by_kind: dict[str, Any] = {}
    for evidence in app.session.list_evidence():
        by_kind.setdefault(evidence.kind, evidence)
    outcome = rules.run(by_kind) if include_verdicts else {"verdicts": [], "skipped": []}

    target = None
    if app.session.is_open():
        try:
            target = app.session.require_target().describe()
        except PeaError:
            target = None

    if fmt == "html":
        text = renderer.html_report(
            session_id=app.session.id,
            target=target,
            evidence=app.session.list_evidence(),
            verdicts=outcome["verdicts"],
            skipped=outcome["skipped"],
            inconclusive=outcome.get("inconclusive"),
        )
    else:
        text = renderer.markdown(
            session_id=app.session.id,
            target=target,
            evidence=app.session.list_evidence(),
            verdicts=outcome["verdicts"],
            skipped=outcome["skipped"],
            inconclusive=outcome.get("inconclusive"),
        )

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = app.workdir / f"report-{stamp}.{fmt}"
    path.write_text(text, encoding="utf-8")

    evidence = app.record(
        "report.exported",
        "export_report",
        params={"format": fmt, "include_verdicts": include_verdicts},
        result={"path": str(path), "bytes": len(text.encode("utf-8"))},
    )
    return ok(
        {
            "path": str(path),
            "format": fmt,
            "bytes": len(text.encode("utf-8")),
            "evidence_count": len(app.session.list_evidence()),
        },
        evidence,
    )


def register(server, app: App) -> None:
    @server.tool(name="export_report", annotations=_WRITE)
    def export_report(format: str = "html", include_verdicts: bool = True) -> dict[str, Any]:
        """把当前会话的证据与判定导出成报告文件。

        Args:
            format: html | md
            include_verdicts: 是否在报告里跑并写入判定
        """
        return safe(_export, app, format, include_verdicts)
