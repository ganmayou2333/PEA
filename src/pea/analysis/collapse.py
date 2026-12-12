"""调用栈折叠：把不同采样器的输出变成同一种结构（hotspots / call_tree 的唯一输入）。

两种真实输入：

1. **collapsed**（py-spy `-f raw`）：每行 `a;b;c 12`，权重是采样次数。
2. **speedscope**（dotnet-trace `--format speedscope`）：可能有两种 profile：
   - `sampled`：samples + weights，直接就是栈 + 权重
   - `evented`：`["O"|"C", frameIndex, time]` 事件流，必须回放成调用栈区间
     （dotnet-trace 用的是这种）

不假设单位：`sampled` 记为样本数，`evented` 记为毫秒。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# 采样器/运行时插入的伪帧，不应出现在热点榜首
_PSEUDO_PREFIXES = ("Process64 ", "Process32 ", "(Non-Activities)", "Threads", "Thread (", "<")
_PSEUDO_EXACT = {"(root)", "root", "[unknown]"}


@dataclass
class StackSet:
    """一组带权重的调用栈。"""

    stacks: list[tuple[tuple[str, ...], float]] = field(default_factory=list)
    unit: str = "samples"
    source: str = "unknown"

    @property
    def total(self) -> float:
        return sum(w for _, w in self.stacks)

    @property
    def count(self) -> int:
        return len(self.stacks)

    def to_collapsed(self) -> str:
        """序列化成 collapsed 文本（落盘用，比 JSON 紧凑得多）。"""
        return "\n".join(f"{';'.join(frames)} {weight:g}" for frames, weight in self.stacks)


def is_pseudo(name: str) -> bool:
    text = name.strip()
    if not text:
        return True
    if text in _PSEUDO_EXACT:
        return True
    return text.startswith(_PSEUDO_PREFIXES)


def strip_pseudo(stack: tuple[str, ...]) -> tuple[str, ...]:
    """去掉首尾的伪帧（保留中间的，它们是真实调用路径的一部分）。"""
    start, end = 0, len(stack)
    while start < end and is_pseudo(stack[start]):
        start += 1
    while end > start and is_pseudo(stack[end - 1]):
        end -= 1
    return stack[start:end]


# ---------- collapsed ----------


def from_collapsed(text: str) -> StackSet:
    """解析 `frame;frame;frame weight` 格式。"""
    stacks: list[tuple[tuple[str, ...], float]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        head, _, tail = line.rpartition(" ")
        if not head or not tail:
            continue
        try:
            weight = float(tail)
        except ValueError:
            continue
        frames = strip_pseudo(tuple(f for f in head.split(";") if f))
        if frames:
            stacks.append((frames, weight))
    return StackSet(stacks=stacks, unit="samples", source="collapsed")


# ---------- speedscope ----------


def _frame_names(shared: dict[str, Any]) -> list[str]:
    return [str(f.get("name", "?")) for f in shared.get("frames", [])]


def _from_sampled(
    profile: dict[str, Any], frames: list[str]
) -> list[tuple[tuple[str, ...], float]]:
    out: list[tuple[tuple[str, ...], float]] = []
    samples = profile.get("samples") or []
    weights = profile.get("weights") or [1.0] * len(samples)
    for sample, weight in zip(samples, weights, strict=False):
        names = tuple(frames[i] for i in sample if 0 <= i < len(frames))
        names = strip_pseudo(names)
        if names:
            out.append((names, float(weight)))
    return out


def _from_evented(
    profile: dict[str, Any], frames: list[str]
) -> list[tuple[tuple[str, ...], float]]:
    """回放 O/C 事件，得到每个叶子帧的完整调用栈与持续时长。

    speedscope 的 evented 事件有两种写法：`["O", frameIndex, at]` 和
    `{"type": "O", "frame": frameIndex, "at": at}`（dotnet-trace 用后者），都要支持。
    """
    out: list[tuple[tuple[str, ...], float]] = []
    open_stack: list[tuple[int, float]] = []
    for event in profile.get("events") or []:
        if isinstance(event, dict):
            kind = event.get("type")
            frame_index = event.get("frame")
            at = event.get("at")
        elif isinstance(event, (list, tuple)) and len(event) >= 3:
            kind, frame_index, at = event[0], event[1], event[2]
        else:
            continue
        if kind not in ("O", "C") or frame_index is None or at is None:
            continue
        at = float(at)
        if kind == "O":
            open_stack.append((int(frame_index), at))
        else:
            if not open_stack:
                continue
            index, started = open_stack.pop()
            duration = at - started
            if duration < 0:
                continue
            path = [frames[i] for i, _ in open_stack] + [frames[index]]
            names = strip_pseudo(tuple(path))
            if names:
                out.append((names, duration))
    return out


def from_speedscope(data: dict[str, Any]) -> StackSet:
    frames = _frame_names(data.get("shared") or {})
    stacks: list[tuple[tuple[str, ...], float]] = []
    unit = "samples"
    for profile in data.get("profiles") or []:
        kind = profile.get("type")
        if kind == "sampled":
            stacks.extend(_from_sampled(profile, frames))
        elif kind == "evented":
            stacks.extend(_from_evented(profile, frames))
            unit = "ms"
    return StackSet(stacks=stacks, unit=unit, source="speedscope")


def load(text: str) -> StackSet:
    """按内容自动识别格式。"""
    stripped = text.lstrip()
    if stripped.startswith("{"):
        import json

        return from_speedscope(json.loads(text))
    return from_collapsed(text)


# ---------- 聚合 ----------


def module_of(frame: str) -> str:
    """从帧名推出归属：.NET 是 `module!method`，原生是 `mod+0x...`，Python 是文件路径。"""
    if "!" in frame:
        return frame.split("!", 1)[0]
    if "`" in frame:
        return frame.split("`", 1)[0]
    if ":\\" in frame or "/" in frame:
        return frame.rsplit(":", 1)[0][-60:]
    return "(unknown)"


def _key(frame: str, group_by: str) -> str:
    return module_of(frame) if group_by == "module" else frame


def hotspots(stacks: StackSet, top: int = 20, group_by: str = "function") -> dict[str, Any]:
    """热点：self（叶子）与 total（包含）双口径。"""
    self_time: dict[str, float] = {}
    total_time: dict[str, float] = {}
    for frames, weight in stacks.stacks:
        if not frames:
            continue
        key = _key(frames[-1], group_by)
        self_time[key] = self_time.get(key, 0.0) + weight
        for name in set(frames):
            other = _key(name, group_by)
            total_time[other] = total_time.get(other, 0.0) + weight

    total = stacks.total or 1.0
    items = []
    for name, self_value in sorted(self_time.items(), key=lambda kv: kv[1], reverse=True):
        items.append(
            {
                "name": name,
                "self": round(self_value, 2),
                "self_pct": round(100 * self_value / total, 2),
                "total": round(total_time.get(name, 0.0), 2),
                "total_pct": round(100 * total_time.get(name, 0.0) / total, 2),
            }
        )
    items.sort(key=lambda i: i["self"], reverse=True)
    return {
        "unit": stacks.unit,
        "group_by": group_by,
        "stacks": stacks.count,
        "total": round(stacks.total, 2),
        "items": items[: max(1, top)],
    }


def call_tree(stacks: StackSet, focus: str = "", depth: int = 3) -> dict[str, Any]:
    """从某帧往下展开调用树（按总时长排序）。"""
    root: dict[str, Any] = {"total": 0.0, "children": {}}

    for frames, weight in stacks.stacks:
        if not frames:
            continue
        start = 0
        if focus:
            if focus not in frames:
                continue
            start = frames.index(focus)
        node = root
        node["total"] += weight
        for name in frames[start:]:
            child = node["children"].setdefault(name, {"total": 0.0, "children": {}})
            child["total"] += weight
            node = child

    def render(node: dict[str, Any], level: int) -> list[dict[str, Any]]:
        if level >= depth:
            return []
        total = node["total"] or 1.0
        out = []
        for name, child in sorted(
            node["children"].items(), key=lambda kv: kv[1]["total"], reverse=True
        ):
            out.append(
                {
                    "name": name,
                    "total": round(child["total"], 2),
                    "pct": round(100 * child["total"] / total, 2),
                    "children": render(child, level + 1),
                }
            )
        return out[:50]

    return {
        "unit": stacks.unit,
        "focus": focus or "(root)",
        "depth": depth,
        "total": round(root["total"], 2),
        "children": render(root, 0),
    }
