"""游戏会话目标：GamePP 记录的一场游戏（历史数据，ADR-0004）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pea.errors import TARGET_NOT_FOUND, PeaError
from pea.providers import gamepp
from pea.targets.base import Target


@dataclass
class GameSessionTarget(Target):
    kind: str = "game_session"
    spec: str = ""
    db_path: str = ""
    session: gamepp.SessionRow | None = None

    def describe(self) -> dict[str, Any]:
        if self.session is None:
            raise PeaError(TARGET_NOT_FOUND, "游戏会话未解析")
        described = self.session.to_dict()
        described["kind"] = self.kind
        described["database"] = self.db_path
        described["opened_at"] = self.opened_at
        if self.session.has_table:
            con = gamepp.open_db()
            try:
                count = con.execute(f'select count(*) from "{self.session.table}"').fetchone()[0]
            finally:
                con.close()
            described["samples"] = int(count)
        else:
            described["samples"] = 0
        return described

    def fingerprint(self) -> str:
        return f"game_session:{self.session.table if self.session else self.spec}"


def resolve(spec: str) -> GameSessionTarget:
    path = gamepp.db_path()
    if path is None:
        raise PeaError(TARGET_NOT_FOUND, "未检测到 GamePP 数据（可能未安装游戏加加）")
    con = gamepp.open_db()
    try:
        session = gamepp.resolve_session(con, spec)
    finally:
        con.close()
    return GameSessionTarget(
        spec=str(spec or "").strip(),
        db_path=str(path),
        session=session,
        opened_at=datetime.now().astimezone().isoformat(timespec="seconds"),
    )
