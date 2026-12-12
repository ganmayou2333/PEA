"""外部工具执行器。

为什么不能简单用 `subprocess.run(text=True)`：
PEA 必须以 UTF-8 运行（MCP stdio 协议要求），但 Windows 原生命令行工具
（logman、wpr、wpaexporter）按控制台代码页（本机是 GBK）输出。
`text=True` 会用 UTF-8 解码 GBK 字节，在 reader 线程里抛 UnicodeDecodeError，
而该异常不会传回调用方——`result.stdout` 会静默变成 None。

因此这里一律以 **bytes** 收，再按 mbcs（Windows ANSI）→ utf-8 → replace 的顺序解码。
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass


@dataclass
class ToolResult:
    argv: list[str]
    returncode: int
    stdout: str
    stderr: str
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None and self.returncode == 0


def _decode(raw: bytes | None) -> str:
    if not raw:
        return ""
    for encoding in (("mbcs",) if os.name == "nt" else ()) + ("utf-8", "latin-1"):
        try:
            return raw.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def run(argv: list[str], *, timeout: float = 30.0) -> ToolResult:
    """跑一个外部工具，永不抛异常，永不返回 None 的 stdout。"""
    try:
        completed = subprocess.run(
            argv,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        return ToolResult(argv, -1, "", "", error=f"找不到可执行文件：{argv[0]}")
    except subprocess.TimeoutExpired:
        return ToolResult(argv, -2, "", "", error=f"执行超时（{timeout}s）：{argv[0]}")
    except OSError as exc:
        return ToolResult(argv, -1, "", "", error=f"{type(exc).__name__}: {exc}")

    return ToolResult(
        argv=argv,
        returncode=completed.returncode,
        stdout=_decode(completed.stdout),
        stderr=_decode(completed.stderr),
    )
