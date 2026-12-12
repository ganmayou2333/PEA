"""本机目标：只提供整机指标与历史（数据来自 argus）。"""

from __future__ import annotations

import platform
import socket
from dataclasses import dataclass
from datetime import datetime

import psutil

from pea.targets.base import Target


@dataclass
class MachineTarget(Target):
    kind: str = "machine"
    spec: str = "local"

    def describe(self) -> dict:
        mem = psutil.virtual_memory()
        return {
            "kind": self.kind,
            "hostname": socket.gethostname(),
            "os": f"{platform.system()} {platform.release()}",
            "cpu": platform.processor() or platform.machine(),
            "logical_cpus": psutil.cpu_count(logical=True),
            "physical_cpus": psutil.cpu_count(logical=False),
            "memory_total_mib": round(mem.total / (1024 * 1024), 1),
            "boot_time": datetime.fromtimestamp(psutil.boot_time())
            .astimezone()
            .isoformat(timespec="seconds"),
            "opened_at": self.opened_at,
        }

    def fingerprint(self) -> str:
        return f"machine:{socket.gethostname()}"


def resolve(spec: str | None = None) -> MachineTarget:
    return MachineTarget(
        spec="local",
        opened_at=datetime.now().astimezone().isoformat(timespec="seconds"),
    )
