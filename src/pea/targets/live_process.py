"""活进程目标。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import psutil

from pea.errors import TARGET_NOT_FOUND, PeaError
from pea.targets.base import Target


@dataclass
class LiveProcessTarget(Target):
    pid: int = 0
    kind: str = "live_process"
    spec: str = ""
    cache: dict[str, Any] = field(default_factory=dict)

    def process(self) -> psutil.Process:
        try:
            return psutil.Process(self.pid)
        except psutil.NoSuchProcess as exc:
            raise PeaError(TARGET_NOT_FOUND, f"PID {self.pid} 已不存在") from exc

    def describe(self) -> dict[str, Any]:
        proc = self.process()
        info: dict[str, Any] = {
            "kind": self.kind,
            "pid": self.pid,
            "name": proc.name(),
            "opened_at": self.opened_at,
            "runtime_seconds": round(_uptime(proc), 1),
        }
        for key, getter in (
            ("exe", proc.exe),
            ("cmdline", proc.cmdline),
            ("username", proc.username),
            ("num_threads", proc.num_threads),
        ):
            try:
                info[key] = getter()
            except (psutil.AccessDenied, psutil.ZombieProcess, OSError):
                info[key] = None
        try:
            mem = proc.memory_info()
            info["memory_mib"] = round(mem.rss / (1024 * 1024), 1)
        except (psutil.AccessDenied, psutil.ZombieProcess):
            info["memory_mib"] = None
        return info

    def fingerprint(self) -> str:
        return f"live_process:pid={self.pid}"


def _uptime(proc: psutil.Process) -> float:
    try:
        created = proc.create_time()
    except (psutil.AccessDenied, psutil.NoSuchProcess):
        return 0.0
    return max(0.0, datetime.now().timestamp() - created)


def resolve(spec: str) -> LiveProcessTarget:
    """spec 接受 PID 或进程名（进程名必须唯一，或有唯一最大内存匹配）。"""
    text = str(spec).strip()
    if not text:
        raise PeaError(TARGET_NOT_FOUND, "spec 为空")

    if text.isdigit():
        pid = int(text)
        if not psutil.pid_exists(pid):
            raise PeaError(TARGET_NOT_FOUND, f"PID {pid} 不存在")
        return LiveProcessTarget(pid=pid, spec=text, opened_at=_now())

    wanted = text.lower()
    matches = []
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            name = (proc.info.get("name") or "").lower()
            if name == wanted or name == wanted + ".exe":
                matches.append(proc.info["pid"])
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    if not matches:
        raise PeaError(TARGET_NOT_FOUND, f"没有名为 {text} 的进程")
    if len(matches) > 1:
        raise PeaError(
            TARGET_NOT_FOUND,
            f"{text} 有 {len(matches)} 个进程，请直接用 PID",
            candidates=matches,
        )
    return LiveProcessTarget(pid=matches[0], spec=text, opened_at=_now())


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")
