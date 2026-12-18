"""生成 docs/tools-inventory.md：从代码里**实际注册**的工具定义出清单。

为什么不手写：手写会和代码漂移（上一版就写着「19 个」「里程碑 1 尚无规则」）。
这里以 `build_server()` 的 `tools/list` 为准，类别与实现文件从各模块的 `register()` 反推。

用法：
    python scripts/gen_tools_doc.py            # 写 docs/tools-inventory.md
    python scripts/gen_tools_doc.py --check    # 只校验，不写文件（CI 用）
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "tools-inventory.md"

CATEGORY_TITLES = {
    "targets": "目标与会话",
    "capture": "采集",
    "analysis": "分析",
    "history": "历史",
    "verdict": "判定",
    "evidence_tools": "证据追溯",
    "export": "产物",
    "workflow": "剧本",
    "maintenance": "维护",
    "tuning": "系统调优",
}

ANNOTATION_LABELS = {
    "read_only_hint": "只读",
    "destructive_hint": "破坏性",
    "idempotent_hint": "幂等",
    "open_world_hint": "开放世界",
}


class _Recorder:
    """假的 MCPServer：只记录 `@server.tool(...)` 注册了谁。"""

    def __init__(self) -> None:
        self.names: list[str] = []

    def tool(self, *, name: str, **_kwargs: Any):
        def decorator(fn):
            self.names.append(name)
            return fn

        return decorator


def _ownership() -> dict[str, str]:
    """tool name → 注册它的模块名（用于分类）。"""
    from pea.app import App
    from pea.server import _MODULES

    owner: dict[str, str] = {}
    app = App()
    for module in _MODULES:
        recorder = _Recorder()
        module.register(recorder, app)
        for name in recorder.names:
            owner[name] = module.__name__.rsplit(".", 1)[-1]
    return owner


def _signature(schema: dict[str, Any]) -> str:
    props: dict[str, Any] = schema.get("properties") or {}
    required = set(schema.get("required") or [])
    parts: list[str] = []
    for name, spec in props.items():
        if name in required:
            parts.append(name)
            continue
        default = spec.get("default")
        if default is None:
            parts.append(f"{name}=None")
        elif isinstance(default, bool):
            parts.append(f"{name}={str(default).lower()}")
        elif isinstance(default, str):
            parts.append(f'{name}="{default}"')
        else:
            parts.append(f"{name}={default}")
    return "(" + ", ".join(parts) + ")"


def _summary(description: str) -> str:
    """取 `Args:` 之前的第一段，压成一行。"""
    head = str(description or "").split("Args:")[0].strip()
    line = " ".join(head.split())
    return line.replace("|", "／")


def _flags(annotations: Any) -> str:
    if annotations is None:
        return "—"
    labels: list[str] = []
    read_only = getattr(annotations, "read_only_hint", None)
    destructive = getattr(annotations, "destructive_hint", None)
    if read_only is True:
        labels.append("只读")
    if destructive is True:
        labels.append("破坏性")
    elif read_only is False:
        labels.append("会改状态")
    return "、".join(labels) or "—"


def build_markdown() -> str:
    from pea import __version__
    from pea.server import build_server

    server = build_server()
    tools = asyncio.run(server.list_tools())
    owner = _ownership()

    by_category: dict[str, list[Any]] = {}
    for tool in tools:
        category = owner.get(tool.name, "other")
        by_category.setdefault(category, []).append(tool)

    lines: list[str] = [
        "# PEA 工具清单",
        "",
        "> **自动生成，不要手改。** 重新生成：",
        ">",
        "> ```",
        "> python scripts/gen_tools_doc.py",
        "> ```",
        ">",
        f"> 版本：`pea {__version__}`　工具数：**{len(tools)}**　"
        "来源：`build_server().list_tools()`（代码里实际注册的定义，不是文档手写）",
        "",
        "签名一栏由 `input_schema` 反推：无默认值=必填，有默认值=可选。",
        "「标注」来自 MCP `ToolAnnotations`，客户端可据此决定是否提示用户。",
        "",
        "## 总览",
        "",
        "| 类别 | 数量 | 工具 |",
        "|---|---|---|",
    ]
    order = [*CATEGORY_TITLES, "other"]
    for category in order:
        items = by_category.get(category) or []
        if not items:
            continue
        names = "、".join(f"`{t.name}`" for t in items)
        lines.append(f"| {CATEGORY_TITLES.get(category, category)} | {len(items)} | {names} |")

    lines.append("")
    for category in order:
        items = by_category.get(category) or []
        if not items:
            continue
        lines += [
            f"## {CATEGORY_TITLES.get(category, category)}",
            "",
            "| 工具 | 签名 | 作用 | 标注 |",
            "|---|---|---|---|",
        ]
        for tool in items:
            schema = tool.input_schema or {}
            lines.append(
                f"| `{tool.name}` | `{_signature(schema)}` | {_summary(tool.description)} "
                f"| {_flags(tool.annotations)} |"
            )
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _documented_tools() -> tuple[set[str], set[str]]:
    """从 docs/tools.md 的表格里分出「已实现」与「计划中」两批工具名。

    计划中的工具（阶段列写着 v0.2/v0.3）本来就不该出现在代码里，
    把它们算成「文档提到不存在的工具」是噪音。
    """
    path = ROOT / "docs" / "tools.md"
    if not path.exists():
        return set(), set()
    implemented: set[str] = set()
    planned: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = [cells.strip() for cells in line.strip().strip("|").split("|")]
        if len(parts) < 2 or not parts[0].startswith("`"):
            continue
        name = parts[0].strip("`")
        if not re.fullmatch(r"[a-z][a-z0-9_]+", name):
            continue
        stage = parts[-1]
        (planned if re.search(r"v0\.[2-9]|计划", stage) else implemented).add(name)
    return implemented, planned


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="只校验是否最新")
    args = parser.parse_args(argv)

    markdown = build_markdown()
    from pea.server import build_server

    registered = {t.name for t in asyncio.run(build_server().list_tools())}
    implemented, planned = _documented_tools()
    documented = implemented | planned
    missing = sorted(registered - documented)
    stale = sorted(implemented - registered)

    if args.check:
        current = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
        problems = []
        if current != markdown:
            problems.append("docs/tools-inventory.md 不是最新（跑 gen_tools_doc.py）")
        if missing:
            problems.append(f"docs/tools.md 缺工具：{missing}")
        if stale:
            problems.append(f"docs/tools.md 提到不存在的工具：{stale}")
        for problem in problems:
            print(f"FAIL  {problem}")
        if not problems:
            print(f"OK  {len(registered)} 个工具，文档一致")
        return 0 if not problems else 1

    DOC.parent.mkdir(parents=True, exist_ok=True)
    DOC.write_text(markdown, encoding="utf-8")
    print(f"写出 {DOC}（{len(registered)} 个工具）")
    if missing:
        print(f"注意：docs/tools.md 缺 {missing}")
    if stale:
        print(f"注意：docs/tools.md 提到不存在的工具 {stale}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
