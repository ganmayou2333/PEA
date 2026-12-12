"""四类 Target 的统一构造入口。"""

from __future__ import annotations

from pea.errors import INVALID_ARGUMENT, PeaError
from pea.targets import artifact_file, game_session, live_process, machine
from pea.targets.base import Target

KINDS = ("live_process", "artifact_file", "machine", "game_session")


def build(kind: str, spec: str = "") -> Target:
    kind = (kind or "").strip()
    if kind == "live_process":
        return live_process.resolve(spec)
    if kind == "artifact_file":
        return artifact_file.resolve(spec)
    if kind == "machine":
        return machine.resolve(spec)
    if kind == "game_session":
        return game_session.resolve(spec)
    raise PeaError(
        INVALID_ARGUMENT,
        f"未知的 target kind：{kind}",
        allowed=list(KINDS),
    )
