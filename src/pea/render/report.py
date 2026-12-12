"""报告渲染：Markdown 与自包含 HTML（不依赖 matplotlib，见 licensing.md）。

HTML 版会内联 SVG 图（帧时间曲线、热点条形图），因为性能结论离开图几乎无法判断。
Markdown 版保持纯文本，供粘贴到别处。
"""

from __future__ import annotations

import html as html_lib
from datetime import datetime
from typing import Any

from pea.evidence import Evidence
from pea.render import charts


def _esc(text: object) -> str:
    return html_lib.escape(str(text), quote=True)


def _pct(value: object) -> str:
    return f"{float(value):.1f}%" if isinstance(value, (int, float)) else "—"


# ---------- Markdown ----------


def markdown(
    *,
    session_id: str,
    target: dict[str, Any] | None,
    evidence: list[Evidence],
    verdicts: list[dict[str, Any]],
    skipped: list[dict[str, Any]],
    inconclusive: list[dict[str, Any]] | None = None,
) -> str:
    lines = [
        "# PEA 诊断报告",
        "",
        f"- 会话：`{session_id}`",
        f"- 生成时间：{datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"- 目标：`{target}`" if target else "- 目标：未绑定",
        "",
        "## 判定",
        "",
    ]
    if verdicts:
        for v in verdicts:
            lines.append(f"- **{v['rule_id']}** — {v['conclusion']}")
            lines.append(f"  - 证据：{', '.join(f'`{i}`' for i in v['evidence_ids']) or '（无）'}")
    else:
        lines.append("_本次没有命中任何规则。_")

    if skipped:
        lines += ["", "## 证据不足，未判定的规则", ""]
        for item in skipped:
            lines.append(f"- `{item['rule_id']}` 缺少：{', '.join(item['missing_evidence'])}")

    if inconclusive:
        lines += ["", "## 跑了但没下结论的规则", ""]
        for item in inconclusive:
            lines.append(
                f"- `{item['rule_id']}`（{item.get('title', '')}）—— 条件不成立或时间窗不重叠，"
                "不能在证据不支持时给结论"
            )

    lines += ["", f"## 证据（{len(evidence)} 条）", ""]
    if evidence:
        lines.append("| id | kind | tool | 时间 |")
        lines.append("|---|---|---|---|")
        for ev in evidence:
            lines.append(f"| `{ev.id}` | {ev.kind} | {ev.tool} | {ev.created_at} |")
    else:
        lines.append("_没有证据。_")
    lines.append("")
    return "\n".join(lines)


# ---------- HTML ----------

_CSS = """
:root { color-scheme: light dark; }
body { font-family: -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif;
       max-width: 980px; margin: 2rem auto; padding: 0 1.2rem; line-height: 1.7;
       color: #222; background: #fff; }
@media (prefers-color-scheme: dark) {
  body { color: #e8e8e8; background: #16181c; }
  .card { background: #1f2329 !important; border-color: #2c3138 !important; }
  table th { background: #1f2329 !important; }
  text { fill: #ccc; }
}
h1 { font-size: 1.5rem; margin-bottom: .2rem; }
h2 { font-size: 1.05rem; margin-top: 2rem; border-bottom: 1px solid #8883; padding-bottom: .3rem; }
.meta { color: #888; font-size: .85rem; }
.card { border: 1px solid #e3e3e3; border-radius: 10px; padding: .8rem 1rem;
        margin: .7rem 0; background: #fafafa; }
.rule { font-family: Consolas, monospace; font-size: .8rem; color: #2a7ae2; }
.ev { font-family: Consolas, monospace; font-size: .76rem; color: #888; word-break: break-all; }
table { border-collapse: collapse; width: 100%; font-size: .82rem; }
th, td { text-align: left; padding: .3rem .5rem; border-bottom: 1px solid #8882; }
th { background: #f2f2f2; font-weight: 600; }
.muted { color: #888; }
svg { max-width: 100%; height: auto; margin: .5rem 0; }
"""


def _find(evidence: list[Evidence], kind: str) -> Evidence | None:
    for item in evidence:
        if item.kind == kind:
            return item
    return None


def _verdict_cards(verdicts: list[dict[str, Any]]) -> str:
    if not verdicts:
        return '<p class="muted">本次没有命中任何规则。</p>'
    cards = []
    for verdict in verdicts:
        ids = "".join(f'<div class="ev">{_esc(i)}</div>' for i in verdict.get("evidence_ids", []))
        cards.append(
            '<div class="card">'
            f'<div class="rule">{_esc(verdict["rule_id"])}'
            f" · 置信度 {_esc(verdict.get('confidence', 'observed'))}</div>"
            f"<div>{_esc(verdict['conclusion'])}</div>"
            f'<div class="muted" style="font-size:.78rem;margin-top:.4rem">引用证据</div>{ids}'
            "</div>"
        )
    return "".join(cards)


def _charts_html(evidence: list[Evidence]) -> str:
    blocks: list[str] = []

    frames = _find(evidence, "frames.stats")
    if frames:
        series = (frames.result or {}).get("series") or {}
        stats = (frames.result or {}).get("stats") or {}
        frametime = stats.get("frametime_ms") or {}
        points = series.get("points") or []
        blocks.append(
            charts.frametime_curve_svg(
                points,
                p50=frametime.get("p50"),
                p99=frametime.get("p99"),
                title=f"帧时间曲线 · {stats.get('session', {}).get('game', '')}".strip(" ·"),
            )
        )

        hardware = stats.get("hardware") or {}
        if hardware:
            rows = "".join(
                f"<tr><td>{_esc(k)}</td><td>{_esc(v)}</td></tr>" for k, v in hardware.items()
            )
            blocks.append(
                f'<div class="card"><div class="muted">同场硬件</div><table>{rows}</table></div>'
            )

    spots = _find(evidence, "cpu.hotspots")
    if spots:
        items = (spots.result or {}).get("items") or []
        if items and "self_pct" in (items[0] if items else {}):
            blocks.append(
                charts.hotspot_bars_svg(
                    items[:12], title=f"热点占比（{spots.result.get('unit', '')}）"
                )
            )
        elif items and "self" in items[0]:
            total = sum(float(i.get("self") or 0) for i in items) or 1.0
            converted = [
                {"name": i["name"], "self_pct": 100 * float(i.get("self") or 0) / total}
                for i in items
            ]
            blocks.append(charts.hotspot_bars_svg(converted[:12], title="热点占比（self）"))

    return "".join(blocks)


def html_report(
    *,
    session_id: str,
    target: dict[str, Any] | None,
    evidence: list[Evidence],
    verdicts: list[dict[str, Any]],
    skipped: list[dict[str, Any]],
    inconclusive: list[dict[str, Any]] | None = None,
) -> str:
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    target_line = (
        f"<b>{_esc(target.get('game') or target.get('name') or target.get('hostname') or '')}</b>"
        f" · <span class='meta'>{_esc(target.get('kind'))}</span>"
        if target
        else '<span class="meta">未绑定目标</span>'
    )

    evidence_rows = "".join(
        f"<tr><td><code>{_esc(ev.id)}</code></td><td>{_esc(ev.kind)}</td>"
        f"<td>{_esc(ev.tool)}</td><td class='meta'>{_esc(ev.created_at)}</td></tr>"
        for ev in evidence
    )

    skipped_html = ""
    if skipped:
        items = "".join(
            f"<li><code>{_esc(s['rule_id'])}</code> 缺少证据："
            f"{_esc(', '.join(s['missing_evidence']))}</li>"
            for s in skipped
        )
        skipped_html = f'<h2>证据不足，未判定的规则</h2><ul class="muted">{items}</ul>'

    inconclusive_html = ""
    if inconclusive:
        items = "".join(
            f"<li><code>{_esc(i['rule_id'])}</code> {_esc(i.get('title', ''))}"
            " —— 条件不成立或时间窗不重叠，不下结论</li>"
            for i in inconclusive
        )
        inconclusive_html = f'<h2>跑了但没下结论</h2><ul class="muted">{items}</ul>'

    unknowns = [u for ev in evidence for u in (ev.unknowns or [])]
    unknowns_html = ""
    if unknowns:
        items = "".join(
            f"<li>{_esc(u.get('what') or u.get('kind'))}"
            f" <span class='meta'>— {_esc(u.get('why', ''))}</span></li>"
            for u in unknowns[:20]
        )
        unknowns_html = f'<h2>未知项</h2><ul class="muted">{items}</ul>'

    return f"""<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>PEA 诊断报告 · {_esc(session_id)}</title>
<style>{_CSS}</style></head>
<body>
<h1>PEA 诊断报告</h1>
<div class="meta">会话 <code>{_esc(session_id)}</code> · 生成于 {_esc(now)}</div>
<div style="margin:.6rem 0">{target_line}</div>

<h2>判定</h2>
{_verdict_cards(verdicts)}

<h2>图表</h2>
{_charts_html(evidence) or '<p class="muted">本次没有可作图的数据。</p>'}

{skipped_html}
{inconclusive_html}
{unknowns_html}

<h2>证据（{len(evidence)} 条）</h2>
<table><thead><tr><th>id</th><th>kind</th><th>tool</th><th>时间</th></tr></thead>
<tbody>{evidence_rows or '<tr><td colspan="4" class="muted">没有证据</td></tr>'}</tbody></table>
</body></html>"""
