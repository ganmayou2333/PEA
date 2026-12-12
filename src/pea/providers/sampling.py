"""采样后端：dotnet-trace / py-spy / wpr（ETW）。

三者能力边界（实测 2026-12-12，本机）：

| 后端 | 目标 | 需要管理员 | 本机状态 |
|---|---|---|---|
| dotnet-trace | .NET | 否 | ✅ 10.0.750501 可用，已实测产出 speedscope |
| py-spy | Python | 否 | ⚠️ 0.4.4 不认识 Python 3.14（报 "Failed to find python version"） |
| wpr | 原生 | **是**（wpr -start 报 0xc5585011） | ✅ 已安装，但采样需提权 |

PEA 不隐瞒任何一条：能力探测会说清楚，采集失败会给出具体 code 与下一步。
"""

from __future__ import annotations

import shutil
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import psutil

from pea import etw
from pea.analysis import collapse
from pea.analysis import topn as topn_parser
from pea.errors import TOOLKIT_FAILED, TOOLKIT_MISSING, PeaError
from pea.toolkits import runner

ETW_NEEDS_ADMIN = "0xc5585011"


@dataclass
class CaptureOutcome:
    toolkit: str
    raw_path: Path
    stackset: collapse.StackSet | None
    seconds: int
    notes: list[str] = field(default_factory=list)
    unknowns: list[dict[str, Any]] = field(default_factory=list)
    coverage: dict[str, Any] = field(default_factory=dict)
    topn: dict[str, Any] | None = None


# ---------- 工具发现 ----------


def _candidates(name: str) -> list[Path]:
    out: list[Path] = []
    found = shutil.which(name)
    if found:
        out.append(Path(found))
    here = Path(sys.executable).parent
    out += [here / f"{name}.exe", here / "Scripts" / f"{name}.exe"]
    home = Path.home()
    out += [home / ".dotnet" / "tools" / f"{name}.exe"]
    return out


def find_tool(name: str) -> Path | None:
    for path in _candidates(name):
        if path.exists():
            return path
    return None


def tool_status() -> dict[str, dict[str, Any]]:
    pyspy = find_tool("py-spy")
    dotnet_trace = find_tool("dotnet-trace")
    wpr = find_tool("wpr")
    return {
        "py-spy": {"available": pyspy is not None, "path": str(pyspy) if pyspy else None},
        "dotnet-trace": {
            "available": dotnet_trace is not None,
            "path": str(dotnet_trace) if dotnet_trace else None,
        },
        "wpr": {"available": wpr is not None, "path": str(wpr) if wpr else None},
    }


# ---------- 运行时识别 ----------


def _loaded_modules(pid: int) -> list[str]:
    """列出进程已映射的模块路径（psutil 在 Windows 上也支持 memory_maps）。"""
    try:
        return [str(m.path).lower() for m in psutil.Process(pid).memory_maps()]
    except (psutil.NoSuchProcess, psutil.AccessDenied, OSError, NotImplementedError):
        return []


def detect_runtime(pid: int) -> str:
    """按「已加载模块」判断运行时，失败才退回名字启发式。

    只看进程名会把 `dnbusy.exe` 这种自己编译的 .NET 程序误判成 native，
    进而错误地走到需要管理员的 ETW 路径——这是实测踩过的坑。
    """
    modules = _loaded_modules(pid)
    if modules:
        if any("coreclr" in m or "clrjit" in m for m in modules):
            return "dotnet"
        if any("python3" in m and m.endswith(".dll") for m in modules):
            return "python"

    try:
        proc = psutil.Process(pid)
        name = (proc.name() or "").lower()
        cmdline = " ".join(proc.cmdline() or []).lower()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return "unknown"

    if name.startswith("python") or "python" in cmdline[:200]:
        return "python"
    if name.startswith("dotnet") or "dotnet" in cmdline[:200]:
        return "dotnet"
    return "native"


# ---------- 后端 ----------


def _capture_dotnet(pid: int, seconds: int, outdir: Path) -> CaptureOutcome:
    tool = find_tool("dotnet-trace")
    if tool is None:
        raise PeaError(
            TOOLKIT_MISSING,
            "找不到 dotnet-trace",
            hint="dotnet tool install -g dotnet-trace",
        )
    out_path = outdir / "trace.nettrace"
    result = runner.run(
        [
            str(tool),
            "collect",
            "--process-id",
            str(pid),
            "--duration",
            f"00:00:{seconds:02d}"
            if seconds < 60
            else f"00:{seconds // 60:02d}:{seconds % 60:02d}",
            "--format",
            "speedscope",
            "--output",
            str(out_path),
        ],
        timeout=seconds + 180,
    )
    if not result.ok:
        raise PeaError(
            TOOLKIT_FAILED,
            f"dotnet-trace 失败（exit={result.returncode}）",
            stderr_tail=(result.stderr or result.stdout)[-800:],
        )

    speedscope = outdir / "trace.speedscope.json"
    if not speedscope.exists():
        raise PeaError(
            TOOLKIT_FAILED,
            "dotnet-trace 没有产出 speedscope 文件",
            stderr_tail=result.stdout[-500:],
        )

    stackset = collapse.from_speedscope(_read_json(speedscope))

    # speedscope 粒度太粗；真正的热点用 topN 报告（同一条 trace，数据更准）
    topn = {"exclusive": [], "inclusive": []}
    for flag, key in (([], "exclusive"), (["--inclusive"], "inclusive")):
        report = runner.run(
            [str(tool), "report", str(out_path), "topN", "-n", "50", *flag],
            timeout=180,
        )
        if report.ok:
            topn[key] = topn_parser.parse(report.stdout)

    return CaptureOutcome(
        toolkit="dotnet-trace",
        raw_path=speedscope,
        stackset=stackset,
        seconds=seconds,
        coverage={
            "samples": stackset.count,
            "unit": stackset.unit,
            "symbolized": True,
            "topn_methods": len(topn["exclusive"]),
        },
        notes=["dotnet-trace 产出 speedscope（evented，已回放成调用栈）；热点优先用 topN 报告"],
        topn=topn if topn["exclusive"] else None,
        unknowns=[]
        if topn["exclusive"]
        else [{"kind": "no_topn", "what": "topN 报告为空", "why": "热点退回 speedscope 粒度"}],
    )


def _capture_pyspy(pid: int, seconds: int, outdir: Path) -> CaptureOutcome:
    tool = find_tool("py-spy")
    if tool is None:
        raise PeaError(TOOLKIT_MISSING, "找不到 py-spy", hint="pip install py-spy")
    out_path = outdir / "pyspy.raw.txt"
    result = runner.run(
        [
            str(tool),
            "record",
            "--format",
            "raw",
            "--duration",
            str(seconds),
            "--pid",
            str(pid),
            "--output",
            str(out_path),
        ],
        timeout=seconds + 120,
    )
    combined = (result.stderr or "") + (result.stdout or "")
    if "Failed to find python version" in combined:
        raise PeaError(
            TOOLKIT_FAILED,
            "py-spy 不认识目标进程的 Python 版本（本机 Python 3.14 尚不支持）",
            hint="换用 Python 3.12/3.13 目标，或等 py-spy 支持；.NET 目标请用 dotnet-trace",
            stderr_tail=combined[-400:],
        )
    if not result.ok or not out_path.exists():
        raise PeaError(
            TOOLKIT_FAILED,
            f"py-spy 失败（exit={result.returncode}）",
            stderr_tail=combined[-800:],
        )

    stackset = collapse.from_collapsed(out_path.read_text(encoding="utf-8", errors="replace"))
    return CaptureOutcome(
        toolkit="py-spy",
        raw_path=out_path,
        stackset=stackset,
        seconds=seconds,
        coverage={"samples": stackset.count, "unit": stackset.unit, "symbolized": True},
    )


def _capture_etw(pid: int, seconds: int, outdir: Path) -> CaptureOutcome:
    tool = find_tool("wpr")
    if tool is None:
        raise PeaError(TOOLKIT_MISSING, "找不到 wpr.exe（属 Windows 系统组件）")

    start = runner.run([str(tool), "-start", "CPU", "-filemode"], timeout=60)
    if not start.ok or ETW_NEEDS_ADMIN in (start.stdout + start.stderr):
        raise PeaError(
            TOOLKIT_FAILED,
            "wpr 无法启动 ETW 会话：需要管理员权限",
            needs_elevation=True,
            error_code=ETW_NEEDS_ADMIN,
            hint="以管理员身份重启 DSH，或用 dotnet-trace / py-spy 分析托管进程",
            stderr_tail=(start.stdout + start.stderr)[-400:],
        )

    try:
        time.sleep(max(1, seconds))
    finally:
        etl = outdir / "peacpu.etl"
        stop = runner.run([str(tool), "-stop", str(etl)], timeout=180)
        if not stop.ok or not etl.exists():
            raise PeaError(
                TOOLKIT_FAILED,
                "wpr 停止会话失败或未产出 ETL",
                stderr_tail=(stop.stdout + stop.stderr)[-600:],
            )

    return export_etl(etl, outdir, seconds)


def export_etl(etl: Path, outdir: Path, seconds: int = 0) -> CaptureOutcome:
    """把已落盘的 ETL 导成 CSV 并折叠成 StackSet（进程级或函数级，如实标注）。"""
    export_dir = Path(outdir) / "etw-export"
    unknowns: list[dict[str, Any]] = []
    stackset = None
    coverage: dict[str, Any] = {"unit": "ms", "level": "none"}
    notes = [f"ETL 已落盘（{etl.name}），wpaexporter 导出目录：{export_dir.name}"]
    try:
        export = etw.export_cpu(Path(etl), export_dir)
        notes.append(f"profile={Path(str(export['profile'])).name}, csv={len(export['files'])} 个")
        stackset, unknowns, coverage = etw.stackset_from_export(export_dir)
        if not export["ok"]:
            notes.append(f"导出不完整：{export['stderr_tail'][-200:]}")
    except PeaError as exc:
        unknowns.append(
            {
                "kind": "export_failed",
                "what": "ETL 导出为 CSV 失败",
                "why": f"{exc.code}: {exc}",
            }
        )

    return CaptureOutcome(
        toolkit="wpr",
        raw_path=Path(etl),
        stackset=stackset,
        seconds=seconds,
        coverage=coverage,
        unknowns=unknowns,
        notes=notes,
    )


_BACKENDS = {"dotnet": _capture_dotnet, "pyspy": _capture_pyspy, "etw": _capture_etw}


def _read_json(path: Path) -> dict[str, Any]:
    import json

    return json.loads(path.read_text(encoding="utf-8"))


def capture(pid: int, seconds: int, outdir: Path, source: str = "auto") -> CaptureOutcome:
    outdir.mkdir(parents=True, exist_ok=True)
    if source in ("", "auto"):
        runtime = detect_runtime(pid)
        source = {"dotnet": "dotnet", "python": "pyspy", "native": "etw"}.get(runtime, "etw")
        note_runtime = runtime
    else:
        note_runtime = source

    backend = _BACKENDS.get(source)
    if backend is None:
        raise PeaError(TOOLKIT_MISSING, f"未知的采样来源：{source}", allowed=sorted(_BACKENDS))
    outcome = backend(pid, seconds, outdir)
    outcome.notes.insert(0, f"runtime={note_runtime}, source={source}")
    return outcome
