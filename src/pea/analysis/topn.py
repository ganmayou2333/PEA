"""解析 `dotnet-trace report <trace> topN` 的文本表格。

为什么需要它：dotnet-trace 导出的 speedscope 是 **evented** 格式，把时间合并成
activity 区间，粒度极粗（实测 5s 采样只有 6 个栈，热点只有 33%）。
同一条 trace 用 `report topN` 能得到 93.6% 这种真实占比，所以 .NET 的热点
优先用 topN，speedscope 只用于调用树。

表格形态（tab 分隔、表头 + 固定列）：

    1. dnbusy!P.Hot(int32)        93.6%   93.6%
"""

from __future__ import annotations

import re

_ROW = re.compile(
    r"^\s*\d+\.\s+(?P<name>.*?)\s{2,}(?P<inclusive>\d+(?:\.\d+)?)%\s+(?P<exclusive>\d+(?:\.\d+)?)%\s*$"
)


def parse(text: str) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    for line in text.splitlines():
        match = _ROW.match(line)
        if not match:
            continue
        items.append(
            {
                "name": match.group("name").strip(),
                "inclusive_pct": float(match.group("inclusive")),
                "exclusive_pct": float(match.group("exclusive")),
            }
        )
    return items
