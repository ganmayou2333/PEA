"""外部工具与上游服务的可用性探测（只读，不启动任何采集）。"""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
import socket
from datetime import datetime
from pathlib import Path
from typing import Any

from pea.toolkits import runner

# ETW 会话名：ASCII 标识符。用来过滤 logman 的提示语（如「命令成功结束。」）
_SESSION_NAME = re.compile(r"^\s*([A-Za-z0-9_.\-][A-Za-z0-9_.\- ]{1,60}?)\s{2,}")


# 上游服务的安装位置：**不写死本机路径**（仓库是公开的）。
# 解析顺序：显式环境变量 → PATH → 当前目录下的同名位置。
# 本机用法见 README「上游服务路径」一节。
def _resolve(var: str, name: str) -> Path:
    raw = os.environ.get(var)
    if raw:
        return Path(raw)
    found = shutil.which(name)
    return Path(found) if found else Path(name)


ARGUS_EXE = _resolve("PEA_ARGUS_EXE", "argus")
NEKOTAGGER_ROOT = _resolve("PEA_NEKOTAGGER_ROOT", "nekotagger")
ASUS_ROOT = _resolve("PEA_ASUS_ROOT", "asus-readonly-mcp")
ASUS_VENV_PY = ASUS_ROOT / ".venv" / "Scripts" / "python.exe"
NVIDIA_ENDPOINT = ("127.0.0.1", 13508)

TOOL_NAMES = (
    "wpr",
    "wpaexporter",
    "xperf",
    "dotnet-trace",
    "dotnet-counters",
    "py-spy",
    "procdump",
    "PresentMon",
)

# 每个工具缺了该怎么装——不要给一句笼统的「装 ADK」
INSTALL_HINTS = {
    "wpr": "wpr.exe 属 Windows 系统组件（System32），缺失说明系统异常",
    "wpaexporter": "安装 Windows ADK 的 Windows Performance Toolkit 组件",
    "xperf": "安装 Windows ADK 的 Windows Performance Toolkit 组件",
    "dotnet-trace": "dotnet tool install -g dotnet-trace",
    "dotnet-counters": "dotnet tool install -g dotnet-counters",
    "py-spy": "pip install py-spy（或 pipx install py-spy）",
    "procdump": "从 Sysinternals 下载 procdump（可选，仅抓 dump 用）",
    "PresentMon": "从 GitHub GameTechDev/PresentMon 下载（v0.2 才需要）",
}


def _find(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    # ADK 常见安装位置
    for base in (
        Path(r"C:\Program Files (x86)\Windows Kits\10\Windows Performance Toolkit"),
        Path(r"C:\Program Files\Windows Kits\10\Windows Performance Toolkit"),
    ):
        for candidate in (base / f"{name}.exe", base / name):
            if candidate.exists():
                return str(candidate)
    return None


def toolkit_status() -> dict[str, dict[str, Any]]:
    status: dict[str, dict[str, Any]] = {}
    for name in TOOL_NAMES:
        path = _find(name)
        status[_key(name)] = {
            "name": name,
            "available": path is not None,
            "path": path,
            "reason": None if path else INSTALL_HINTS.get(name, f"未找到 {name}"),
        }
    return status


def _key(name: str) -> str:
    return name.lower().replace("-", "")


def _port_open(host: str, port: int, timeout: float = 0.4) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def upstream_status() -> dict[str, dict[str, Any]]:
    local = os.environ.get("LOCALAPPDATA")
    gamepp = Path(local) / "GamePP" / "common" / "Data" / "GamePP5.dll" if local else None
    nvidia_up = _port_open(*NVIDIA_ENDPOINT)
    # 源码目录与已安装的包都算「能找到」，不要求用户一定设环境变量
    nekotagger_ok = (NEKOTAGGER_ROOT / "nekotagger").is_dir() or (
        importlib.util.find_spec("nekotagger") is not None
    )

    return {
        "argus": {
            "name": "argus",
            "transport": "stdio",
            "available": ARGUS_EXE.exists(),
            "path": str(ARGUS_EXE) if ARGUS_EXE.exists() else None,
            "reason": None if ARGUS_EXE.exists() else "找不到 argus.exe",
        },
        "nekotagger": {
            "name": "nekotagger",
            "transport": "stdio",
            "available": nekotagger_ok,
            "path": str(NEKOTAGGER_ROOT),
            "reason": None
            if nekotagger_ok
            else "找不到 nekotagger 包（设 PEA_NEKOTAGGER_ROOT 或用 pip 安装）",
        },
        "asus": {
            "name": "asus",
            "transport": "stdio",
            "available": ASUS_VENV_PY.exists(),
            "path": str(ASUS_ROOT),
            "reason": None if ASUS_VENV_PY.exists() else "找不到 asus-readonly-mcp 的 venv",
        },
        "nvidia-app": {
            "name": "nvidia-app",
            "transport": "streamable-http",
            "available": nvidia_up,
            "path": f"http://{NVIDIA_ENDPOINT[0]}:{NVIDIA_ENDPOINT[1]}/mcp",
            "reason": None if nvidia_up else "13508 端口未监听（NVIDIA App 未运行？）",
        },
        "gamepp": {
            "name": "gamepp",
            "transport": "file",
            "available": bool(gamepp and gamepp.exists()),
            "path": str(gamepp) if gamepp else None,
            "reason": None if (gamepp and gamepp.exists()) else "找不到 GamePP5.dll",
        },
    }


def etw_sessions() -> dict[str, Any]:
    """列出当前活动的 ETW 会话（只读查询）。用于检测遗留泄漏。"""
    result = runner.run(["logman", "query", "-ets"], timeout=15)
    if result.error:
        return {"ok": False, "reason": result.error}
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "logman 返回非零").strip()
        return {"ok": False, "reason": detail[:300]}

    names: list[str] = []
    for raw_line in result.stdout.splitlines():
        text_line = raw_line.rstrip()
        if not text_line.strip() or set(text_line.strip()) <= {"-", "—"}:
            continue
        if text_line.strip().startswith(
            ("名称", "Name", "Data Collector Set", "数据收集器集", "已", "root")
        ):
            continue
        # logman 用多空格对齐列；会话名本身可以含空格（如 "NT Kernel Logger"）。
        # 无活动会话时会打印「命令成功结束。」这类中文提示，正则自然排除。
        match = _SESSION_NAME.match(text_line)
        if match:
            names.append(match.group(1).strip())
    return {"ok": True, "sessions": sorted(set(names))}


def summary() -> dict[str, Any]:
    return {
        "checked_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "toolkits": toolkit_status(),
        "upstreams": upstream_status(),
        "etw_sessions": etw_sessions(),
    }


def is_admin() -> bool:
    """当前进程是否提权。ETW 采样（wpr -start）需要管理员。"""
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        return False


def elevation_report() -> dict[str, Any]:
    admin = is_admin()
    return {
        "is_admin": admin,
        "etw_available": admin and (_find("wpr") is not None),
        "hint": None
        if admin
        else "原生程序采样（ETW）需要管理员权限；.NET 目标可用 dotnet-trace，无需提权",
    }
