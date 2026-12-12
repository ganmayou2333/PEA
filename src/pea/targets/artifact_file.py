"""性能产物文件目标（.etl / .nettrace / .csv / dump）。"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from pea.errors import TARGET_NOT_FOUND, PeaError
from pea.targets.base import Target

# 超过这个大小不算 sha256（算一次要几十秒，且会把会话卡住）
_HASH_LIMIT = 64 * 1024 * 1024

_KIND_BY_SUFFIX = {
    ".etl": "etw_trace",
    ".nettrace": "dotnet_trace",
    ".csv": "tabular",
    ".json": "json",
    ".dmp": "dump",
    ".txt": "text",
}


@dataclass
class ArtifactFileTarget(Target):
    path: str = ""
    kind: str = "artifact_file"
    spec: str = ""

    def describe(self) -> dict:
        file = Path(self.path)
        if not file.exists():
            raise PeaError(TARGET_NOT_FOUND, f"文件不存在：{self.path}")
        stat = file.stat()
        info = {
            "kind": self.kind,
            "path": str(file),
            "size_mib": round(stat.st_size / (1024 * 1024), 2),
            "format": _KIND_BY_SUFFIX.get(file.suffix.lower(), "unknown"),
            "modified_at": datetime.fromtimestamp(stat.st_mtime)
            .astimezone()
            .isoformat(timespec="seconds"),
            "sha256": None,
            "opened_at": self.opened_at,
        }
        if stat.st_size <= _HASH_LIMIT:
            info["sha256"] = hashlib.sha256(file.read_bytes()).hexdigest()
        else:
            info["sha256_unknown"] = f"文件超过 {_HASH_LIMIT // (1024 * 1024)} MiB，未计算"
        return info

    def fingerprint(self) -> str:
        return f"artifact_file:{self.path}"


def resolve(spec: str) -> ArtifactFileTarget:
    path = Path(str(spec).strip())
    if not path.exists():
        raise PeaError(TARGET_NOT_FOUND, f"文件不存在：{path}")
    if path.is_dir():
        raise PeaError(TARGET_NOT_FOUND, f"这是目录，不是性能产物：{path}")
    return ArtifactFileTarget(
        path=str(path),
        spec=str(path),
        opened_at=datetime.now().astimezone().isoformat(timespec="seconds"),
    )
