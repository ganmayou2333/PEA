"""命令行入口：pea mcp | doctor | selftest | etw-capture | version。"""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys

from pea import __version__


def _force_utf8() -> None:
    """MCP stdio 必须 UTF-8。Windows 控制台默认 GBK，会把中文协议帧写坏。"""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            with contextlib.suppress(OSError):
                stream.reconfigure(encoding="utf-8", errors="replace")


def _print(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))


def _doctor() -> int:
    import platform

    from pea.toolkits import detect

    summary = detect.summary()
    problems = [
        {"check": f"toolkit:{k}", "detail": v["reason"]}
        for k, v in summary["toolkits"].items()
        if not v["available"]
    ]
    problems += [
        {"check": f"upstream:{k}", "detail": v["reason"]}
        for k, v in summary["upstreams"].items()
        if not v["available"]
    ]
    _print(
        {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "missing": problems,
            **summary,
        }
    )
    return 0


def _selftest() -> int:
    import asyncio

    checks: list[dict[str, object]] = []

    server = __import__("pea.server", fromlist=["build_server"]).build_server()
    tools = asyncio.run(server.list_tools())
    checks.append({"check": "tools_registered", "count": len(tools), "pass": len(tools) == 20})

    from pea import workflows
    from pea.rules import list_rules

    checks.append({"check": "workflows", "count": len(workflows.list_workflows()), "pass": True})
    checks.append({"check": "rules", "count": len(list_rules()), "pass": True})

    from pea.session import Session
    from pea.targets import machine

    session = Session()
    session.bind(machine.resolve(""))
    checks.append({"check": "bind_machine", "pass": session.is_open()})
    report = session.release_all()
    checks.append({"check": "release", "pass": report["leaked"] == []})

    failed = [c for c in checks if not c.get("pass")]
    _print({"ok": not failed, "checks": checks, "version": __version__})
    return 0 if not failed else 1


def _is_admin() -> bool:
    import ctypes

    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        return False


def _etw_capture(argv: list[str]) -> int:
    """提权采集一次系统级 CPU ETW 会话，落盘成 .etl（供 import_cpu_profile 解析）。

    这是 PEA 唯一需要管理员的一步；MCP server 本身仍然以普通用户运行。
    """
    import argparse
    import time
    from pathlib import Path

    from pea.providers import sampling
    from pea.toolkits import runner

    parser = argparse.ArgumentParser(prog="pea etw-capture")
    parser.add_argument(
        "--seconds",
        type=int,
        default=10,
        help="采样时长（1..300）。实测 ETL 约 95 MB/s，30s 会产出约 3 GB，别随手开长",
    )
    parser.add_argument("--out", default="", help="ETL 输出目录，默认 %%LOCALAPPDATA%%\\PEA\\etw")
    parser.add_argument("--pid", type=int, default=0, help="仅记录元数据，当前实现是整机采样")
    args = parser.parse_args(argv)

    seconds = max(1, min(int(args.seconds), 300))
    outdir = (
        Path(args.out) if args.out else Path(os.environ.get("LOCALAPPDATA", ".")) / "PEA" / "etw"
    )
    outdir.mkdir(parents=True, exist_ok=True)
    etl = outdir / f"pea-{int(time.time())}.etl"

    if not _is_admin():
        _print(
            {
                "ok": False,
                "code": "needs_elevation",
                "message": "ETW 采集需要管理员权限",
                "hint": "用管理员 PowerShell 运行同一条命令；或调用 scripts/etw_capture.ps1（会自己弹 UAC）",
                "command": f'pea etw-capture --seconds {seconds} --out "{outdir}"',
            }
        )
        return 1

    wpr = sampling.find_tool("wpr")
    if wpr is None:
        _print({"ok": False, "code": "toolkit_missing", "message": "找不到 wpr.exe"})
        return 1

    start = runner.run([str(wpr), "-start", "CPU", "-filemode"], timeout=60)
    if not start.ok or sampling.ETW_NEEDS_ADMIN in (start.stdout + start.stderr):
        _print(
            {
                "ok": False,
                "code": "toolkit_failed",
                "message": "wpr 无法启动 ETW 会话",
                "stderr_tail": (start.stdout + start.stderr)[-400:],
            }
        )
        return 1

    time.sleep(seconds)
    stop = runner.run([str(wpr), "-stop", str(etl)], timeout=180)
    if not stop.ok or not etl.exists():
        _print(
            {
                "ok": False,
                "code": "toolkit_failed",
                "message": "wpr 停止会话失败或未产出 ETL",
                "stderr_tail": (stop.stdout + stop.stderr)[-600:],
            }
        )
        return 1

    size_mb = round(etl.stat().st_size / 1024 / 1024, 1)
    payload: dict[str, object] = {
        "ok": True,
        "etl": str(etl),
        "seconds": seconds,
        "size_mb": size_mb,
        "next": 'import_cpu_profile("' + str(etl) + '")',
    }
    if size_mb > 2048:
        payload["warning"] = "ETL 超过 2 GB：wpr 的 CPU profile 含上下文切换+栈，约 95 MB/s"
    _print(payload)
    return 0


def main(argv: list[str] | None = None) -> int:
    _force_utf8()
    args = list(sys.argv[1:] if argv is None else argv)
    command = args[0] if args else "mcp"

    if command == "mcp":
        from pea.server import build_server

        build_server().run("stdio")
        return 0
    if command == "doctor":
        return _doctor()
    if command == "selftest":
        return _selftest()
    if command == "etw-capture":
        return _etw_capture(args[1:])
    if command in ("version", "--version", "-V"):
        print(f"pea {__version__}")
        return 0

    print(
        f"未知命令：{command}\n用法：pea [mcp|doctor|selftest|etw-capture|version]", file=sys.stderr
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
