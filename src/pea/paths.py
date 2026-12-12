"""路径与运行时目录。"""

from __future__ import annotations

import os
from pathlib import Path

from platformdirs import user_data_dir


def data_root() -> Path:
    """PEA 的数据根目录（默认 %LOCALAPPDATA%\\PEA）。

    注意：platformdirs 在 Windows 上会拼成 `<LocalAppData>\\<appauthor>\\<appname>`，
    传 appauthor="PEA" 会得到 `PEA\\PEA`。这里必须显式关掉 appauthor。
    """
    root = Path(user_data_dir(appname="PEA", appauthor=False, roaming=False))
    return root


def profiles_root() -> Path:
    """Artifact 存储根。可用 PEA_PROFILES_DIR 覆盖。"""
    env = os.environ.get("PEA_PROFILES_DIR")
    root = Path(env) if env else data_root() / "profiles"
    root.mkdir(parents=True, exist_ok=True)
    return root


def session_dir(session_id: str) -> Path:
    """一次会话的临时目录（证据与导出物）。"""
    path = profiles_root() / f"_session_{session_id}"
    path.mkdir(parents=True, exist_ok=True)
    return path
