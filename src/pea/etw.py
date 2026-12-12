r"""ETL → CSV：只编外层，永不自己解析 .etl（design.md 决策 2 / ADR-0001）。

实测事实（2026-12-12，本机 WPT 11.7）：

- `wpr -start CPU -filemode` **必须提权**，否则返回 `0xc5585011`。
- 提权采到的 ETL 可以用 `wpaexporter -profile <wpaProfile>` 导出 CSV；
  WPT 自带目录里没有独立的 "CPU Usage" profile，但 `Catalog\HtmlResponsivenessAnalysis.wpaprofile`
  同时含 `CPU Usage (Sampled)` 与 `CPU Usage (Precise)` 两张表，导出时会一并产出。
- 该 profile 会为缺失的表打印 "No data in table ..."，但**仍会写出已有的 CSV**，
  退出码仍是 0 —— 所以判断成功与否要看文件，不看退出码。
- 截至本次实测，**Stack 列是空的**：wpr 的 CPU profile 没有带 stackwalk，
  因此 ETW 目前只能给到「逐进程 CPU 占比」，给不到函数级热点。
  这条能力缺口进 Unknown，不假装有栈。

对外只暴露两个函数：`export_cpu()` 与 `stackset_from_export()`。
"""

from __future__ import annotations

import csv
import os
import shutil
from pathlib import Path
from typing import Any

from pea.analysis.collapse import StackSet, strip_pseudo
from pea.errors import TOOLKIT_MISSING, PeaError
from pea.toolkits import runner

# 逐进程 CPU 占比：只要有 SampledProfile 就一定会有
PROCESS_CSV = "CPU_Usage_(Precise)_By_Process.csv"
PROCESS_CSV_ALT = "CPU_Usage_(Sampled)_Breakdown_by_Process,_Thread,_Activity,_Stack.csv"


def _wpt_dirs() -> list[Path]:
    dirs: list[Path] = []
    env = os.environ.get("PEA_WPT_DIR")
    if env:
        dirs.append(Path(env))
    found = shutil.which("wpaexporter")
    if found:
        dirs.append(Path(found).parent)
    dirs += [
        Path(r"C:\Program Files (x86)\Windows Kits\10\Windows Performance Toolkit"),
        Path(r"C:\Program Files\Windows Kits\10\Windows Performance Toolkit"),
    ]
    return dirs


def find_tool(name: str) -> Path | None:
    for directory in _wpt_dirs():
        candidate = directory / f"{name}.exe"
        if candidate.exists():
            return candidate
    found = shutil.which(name)
    return Path(found) if found else None


def find_profile() -> Path | None:
    """挑一个含 CPU Usage 表的 .wpaProfile（可用 PEA_WPA_PROFILE 覆盖）。"""
    env = os.environ.get("PEA_WPA_PROFILE")
    if env and Path(env).exists():
        return Path(env)
    for directory in _wpt_dirs():
        for name in (
            "HtmlResponsivenessAnalysis.wpaprofile",
            "PresetsForComparativeAnalysis.wpaProfile",
        ):
            candidate = directory / "Catalog" / name
            if candidate.exists():
                return candidate
        for candidate in directory.glob("Catalog/*.wpaProfile*"):
            return candidate
    return None


def _num(text: Any) -> float | None:
    """CSV 里的数字带千分位与引号，也可能是空的。"""
    if text is None:
        return None
    value = str(text).strip().strip('"').replace(",", "")
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _process_name(cell: str) -> str:
    """`GamePP.exe (28004)` → `GamePP.exe`；没有 pid 时原样返回。"""
    text = str(cell or "").strip()
    if text.endswith(")") and " (" in text:
        head, _, tail = text.rpartition(" (")
        if tail[:-1].isdigit():
            return head.strip()
    return text


def export_cpu(
    etl: Path, outdir: Path, *, symbols: bool = False, timeout: float = 900
) -> dict[str, Any]:
    """把 ETL 导成 CSV。返回 {ok, outdir, files, error, stderr_tail}。永不抛异常。"""
    wpaexporter = find_tool("wpaexporter")
    if wpaexporter is None:
        raise PeaError(
            TOOLKIT_MISSING,
            "找不到 wpaexporter（属 Windows Performance Toolkit）",
            hint="安装 Windows ADK 的 Windows Performance Toolkit，或设 PEA_WPT_DIR",
        )
    profile = find_profile()
    if profile is None:
        raise PeaError(
            TOOLKIT_MISSING,
            "找不到可用于导出 CPU 表的 .wpaProfile",
            hint="用 PEA_WPA_PROFILE 指定一个含 CPU Usage 表的 profile",
        )

    outdir.mkdir(parents=True, exist_ok=True)
    argv = [
        str(wpaexporter),
        "-i",
        str(etl),
        "-profile",
        str(profile),
        "-outputfolder",
        str(outdir),
    ]
    if symbols:
        argv.append("-symbols")

    result = runner.run(argv, timeout=timeout)
    files = sorted(p.name for p in outdir.glob("*.csv"))
    # 注意：profile 里缺失的表只能打日志，退出码仍是 0，所以以文件为准
    ok = bool(files) and (Path(outdir) / PROCESS_CSV).exists()
    return {
        "ok": ok,
        "outdir": str(outdir),
        "files": files,
        "profile": str(profile),
        "symbols": symbols,
        "exit_code": result.returncode,
        "error": result.error,
        "stderr_tail": (result.stderr or result.stdout or "")[-800:],
    }


def stackset_from_export(
    outdir: Path,
) -> tuple[StackSet | None, list[dict[str, Any]], dict[str, Any]]:
    """从导出目录构造 StackSet。

    有栈就用栈；没有栈就退回「逐进程 CPU 占比」——并把这件事写进 unknowns，
    绝不把进程级占比冒充函数级热点。
    """
    unknowns: list[dict[str, Any]] = []
    stack_csv = next(iter(sorted(outdir.glob("*Stack*.csv"))), None)
    stacks = _read_stack_csv(stack_csv) if stack_csv else None
    if stacks is not None and stacks.count:
        return (
            stacks,
            unknowns,
            {"unit": stacks.unit, "stacks": stacks.count, "level": "function"},
        )

    process_csv = outdir / PROCESS_CSV
    if not process_csv.exists():
        process_csv = outdir / PROCESS_CSV_ALT
    process_stacks = _read_process_csv(process_csv) if process_csv.exists() else None
    if process_stacks is None or not process_stacks.count:
        unknowns.append(
            {
                "kind": "no_cpu_rows",
                "what": "导出目录里没有可用的 CPU 表",
                "why": "wpaexporter 没有产出 CPU Usage 相关 CSV（profile 与 ETL 不匹配？）",
            }
        )
        return None, unknowns, {"unit": None, "stacks": 0, "level": "none"}

    unknowns.append(
        {
            "kind": "stack_level_unavailable",
            "what": "只有进程级 CPU 占比，没有函数级调用栈",
            "why": "导出的 Stack 列在，但帧名是 [Root] / n/a（回溯或符号未解析）；"
            "要函数级热点请用 dotnet-trace / py-spy，或换成带符号解析的采集参数",
        }
    )
    return (
        process_stacks,
        unknowns,
        {"unit": process_stacks.unit, "stacks": process_stacks.count, "level": "process"},
    )


def _read_process_csv(path: Path) -> StackSet | None:
    try:
        with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as handle:
            rows = list(csv.DictReader(handle))
    except OSError:
        return None

    # 两种表的列名不同：Precise 用 `% CPU Usage`，Sampled 用 `Weight (in view) (ms)`
    weight_key = None
    for key in ("% CPU Usage", "Weight (in view) (ms)", "Weight (ms)"):
        if rows and key in rows[0]:
            weight_key = key
            break
    if weight_key is None:
        return None

    totals: dict[str, float] = {}
    for row in rows:
        name = _process_name(row.get("New Process") or row.get("Process") or "")
        value = _num(row.get(weight_key))
        if not name or value is None or value <= 0:
            continue
        totals[name] = totals.get(name, 0.0) + value

    stacks = [((name,), round(weight, 3)) for name, weight in totals.items()]
    stacks.sort(key=lambda item: item[1], reverse=True)
    unit = "%" if "%" in weight_key else str(weight_key).strip()
    return StackSet(stacks=stacks, unit=unit, source="etw-process")


def _read_stack_csv(path: Path) -> StackSet | None:
    """WPA 的 Stack 单元格格式未实测成功，这里只在真的有栈时才用。

    实测（2026-12-12）：wpr 的 CPU profile 导出的 Stack 列**有值但不可用**，
    帧名是 `[Root]` / `n/a`（栈数据在，符号/回溯没解析）。
    这种情况下必须返回 `None` 让上层退回进程级——把 `[Root]` 当函数名
    会直接污染 hotspots 榜首，是典型的「看起来有结论」的假象。
    """
    try:
        with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as handle:
            rows = list(csv.DictReader(handle))
    except OSError:
        return None

    unresolved = {"[root]", "n/a", "?", "unknown", "<unknown>", "(root)"}
    stacks: list[tuple[tuple[str, ...], float]] = []
    total_rows = 0
    unresolved_rows = 0
    for row in rows:
        cell = str(row.get("Stack") or "").strip()
        weight = _num(row.get("Weight (in view) (ms)"))
        if not cell or weight is None or weight <= 0:
            continue
        total_rows += 1
        frames = tuple(part.strip() for part in cell.split("\n") if part.strip())
        frames = strip_pseudo(frames)
        real = tuple(f for f in frames if f.lower() not in unresolved)
        if not real:
            unresolved_rows += 1
            continue
        stacks.append((real, weight))

    # 超过一半的行都没解析出真实帧 → 这份栈不可信，交给进程级兜底
    if not stacks or (total_rows and unresolved_rows / total_rows > 0.5):
        return None
    return StackSet(stacks=stacks, unit="ms", source="etw-stack")
