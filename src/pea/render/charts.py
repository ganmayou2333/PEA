"""自包含 SVG 图表（不依赖 matplotlib，见 licensing.md）。

只做两类图，因为它们是性能分析里真正能「一眼看出问题」的：
1. 帧时间曲线 —— 看右尾、看尖刺、看是否周期性
2. 热点条形图 —— 看占比排序

所有图都是内联 SVG，不带外部资源，可直接嵌进 HTML 报告。
"""

from __future__ import annotations

import html
from typing import Any

_W = 860
_H = 260
_PAD_L = 52
_PAD_R = 16
_PAD_T = 18
_PAD_B = 34


def _esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def _truncate(text: str, limit: int = 54) -> str:
    text = str(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def frametime_curve_svg(
    points: list[dict[str, Any]],
    *,
    p50: float | None = None,
    p99: float | None = None,
    title: str = "帧时间曲线",
    width: int = _W,
    height: int = _H,
) -> str:
    """把 (i, frametime_ms) 序列画成折线，并标出 p50/p99 参考线。"""
    values = [float(p["frametime_ms"]) for p in points if p.get("frametime_ms") is not None]
    if len(values) < 2:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="80" '
            f'role="img" aria-label="{_esc(title)}：数据不足">'
            f'<text x="12" y="42" font-size="13" fill="#888">{_esc(title)}：数据不足，无法作图</text>'
            "</svg>"
        )

    top = max(values)
    if p99:
        top = max(top, float(p99))
    top = max(top * 1.08, 1.0)

    inner_w = width - _PAD_L - _PAD_R
    inner_h = height - _PAD_T - _PAD_B

    def x_at(index: int) -> float:
        return _PAD_L + inner_w * (index / (len(values) - 1))

    def y_at(value: float) -> float:
        return _PAD_T + inner_h * (1 - value / top)

    coords = " ".join(f"{x_at(i):.1f},{y_at(v):.1f}" for i, v in enumerate(values))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{_esc(title)}">',
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="transparent"/>',
        f'<text x="{_PAD_L}" y="13" font-size="12" fill="#666">{_esc(title)}'
        f"（{len(values)} 点，峰值 {top:.1f}ms）</text>",
    ]

    # 网格与 y 轴刻度
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        value = top * frac
        y = y_at(value)
        parts.append(
            f'<line x1="{_PAD_L}" y1="{y:.1f}" x2="{width - _PAD_R}" y2="{y:.1f}" '
            f'stroke="#888" stroke-opacity="0.18" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{_PAD_L - 8}" y="{y + 4:.1f}" font-size="10" fill="#888" '
            f'text-anchor="end">{value:.0f}</text>'
        )

    # 参考线
    for value, label, color in ((p50, "p50", "#2a7ae2"), (p99, "p99", "#d9534f")):
        if not value:
            continue
        y = y_at(float(value))
        parts.append(
            f'<line x1="{_PAD_L}" y1="{y:.1f}" x2="{width - _PAD_R}" y2="{y:.1f}" '
            f'stroke="{color}" stroke-width="1" stroke-dasharray="4 3"/>'
        )
        parts.append(
            f'<text x="{width - _PAD_R}" y="{y - 4:.1f}" font-size="10" fill="{color}" '
            f'text-anchor="end">{label} {float(value):.1f}ms</text>'
        )

    # 曲线
    parts.append(
        f'<polyline points="{coords}" fill="none" stroke="#2a7ae2" stroke-width="1.2" '
        f'stroke-linejoin="round"/>'
    )

    # 卡顿尖刺：超过 max(2×p50, 33.3ms) 的点标红
    threshold = max((p50 or 0) * 2, 33.3)
    for i, value in enumerate(values):
        if value > threshold:
            parts.append(
                f'<circle cx="{x_at(i):.1f}" cy="{y_at(value):.1f}" r="2" fill="#d9534f"/>'
            )

    parts.append(
        f'<text x="{_PAD_L}" y="{height - 8}" font-size="10" fill="#888">'
        "红点 = 超过 max(2×p50, 33.3ms) 的卡顿帧</text>"
    )
    parts.append("</svg>")
    return "".join(parts)


def hotspot_bars_svg(
    items: list[dict[str, Any]],
    *,
    title: str = "热点占比",
    width: int = _W,
    bar_h: int = 20,
) -> str:
    """按 self 占比画水平条形图。"""
    rows = [row for row in items if row.get("name")]
    if not rows:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="80" '
            f'role="img" aria-label="{_esc(title)}：无数据">'
            f'<text x="12" y="42" font-size="13" fill="#888">{_esc(title)}：无数据</text>'
            "</svg>"
        )

    label_w = 470
    bar_x = 12 + label_w
    bar_max = width - bar_x - 56
    height = 30 + bar_h * len(rows) + 10
    peak = max(float(r.get("self_pct") or 0) for r in rows) or 1.0

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{_esc(title)}">',
        f'<text x="12" y="18" font-size="12" fill="#666">{_esc(title)}</text>',
    ]
    for index, row in enumerate(rows):
        y = 30 + index * bar_h
        pct = float(row.get("self_pct") or 0)
        bar_w = max(1.0, bar_max * pct / peak)
        label = _truncate(str(row["name"]), 58)
        parts.append(
            f'<text x="12" y="{y + bar_h * 0.7:.1f}" font-size="11" fill="#333" '
            f'font-family="Consolas, monospace">{_esc(label)}</text>'
        )
        parts.append(
            f'<rect x="{bar_x}" y="{y + 4}" width="{bar_w:.1f}" height="{bar_h - 8}" '
            f'rx="2" fill="#2a7ae2" fill-opacity="0.75"/>'
        )
        parts.append(
            f'<text x="{bar_x + bar_w + 6:.1f}" y="{y + bar_h * 0.7:.1f}" font-size="10" '
            f'fill="#666">{pct:.1f}%</text>'
        )
    parts.append("</svg>")
    return "".join(parts)
