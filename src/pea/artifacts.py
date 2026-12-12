"""Artifact 存储：原始产物 + 元数据 + 折叠后的调用栈。

布局（%LOCALAPPDATA%\\PEA\\profiles\\<artifact-id>\\）：

    meta.json         目标指纹、工具、参数、时间、文件清单
    raw/              原始产物（.speedscope.json / .raw.txt / .etl）
    stacks.collapsed  折叠后的调用栈（紧凑文本，可直接再解析）
    profile.json      摘要（样本数、单位、采集参数），不含全量栈
"""

from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from pea import paths


@dataclass
class ArtifactMeta:
    artifact_id: str
    kind: str
    target_fingerprint: str
    toolkit: str
    params: dict[str, Any] = field(default_factory=dict)
    started_at: str = ""
    finished_at: str = ""
    files: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    unknowns: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def new_artifact_id(target_fingerprint: str, toolkit: str, params: dict[str, Any]) -> str:
    blob = json.dumps(
        {"target": target_fingerprint, "toolkit": toolkit, "params": params},
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def artifact_dir(artifact_id: str) -> Path:
    path = paths.profiles_root() / artifact_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def write(
    meta: ArtifactMeta,
    *,
    raw: Path | None = None,
    collapsed: str | None = None,
    profile: dict[str, Any] | None = None,
) -> Path:
    root = artifact_dir(meta.artifact_id)
    (root / "raw").mkdir(exist_ok=True)

    if raw is not None and raw.exists():
        target = root / "raw" / raw.name
        shutil.copy2(raw, target)
        meta.files.append(f"raw/{target.name}")

    if collapsed is not None:
        (root / "stacks.collapsed").write_text(collapsed, encoding="utf-8")
        meta.files.append("stacks.collapsed")

    if profile is not None:
        (root / "profile.json").write_text(
            json.dumps(profile, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        meta.files.append("profile.json")

    (root / "meta.json").write_text(
        json.dumps(meta.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    meta.files.append("meta.json")
    return root


def read_meta(artifact_id: str) -> dict[str, Any] | None:
    path = paths.profiles_root() / artifact_id / "meta.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def read_collapsed(artifact_id: str) -> str | None:
    path = paths.profiles_root() / artifact_id / "stacks.collapsed"
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def read_profile(artifact_id: str) -> dict[str, Any] | None:
    path = paths.profiles_root() / artifact_id / "profile.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def list_artifacts(limit: int = 50) -> list[dict[str, Any]]:
    root = paths.profiles_root()
    rows: list[dict[str, Any]] = []
    for child in sorted(root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not child.is_dir() or child.name.startswith("_session_"):
            continue
        meta = read_meta(child.name)
        if meta:
            rows.append(meta)
        if len(rows) >= limit:
            break
    return rows


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")
