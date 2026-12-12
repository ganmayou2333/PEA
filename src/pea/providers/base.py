"""能力探测：这个 Target 现在到底能做什么。

Provider 路由的对外表现就是这张能力表——缺什么、为什么缺，必须说清楚。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Capability:
    name: str
    provider: str
    available: bool
    requires: list[str] = field(default_factory=list)
    reason: str | None = None

    def to_dict(self) -> dict:
        payload = {
            "name": self.name,
            "provider": self.provider,
            "available": self.available,
            "requires": self.requires,
        }
        if not self.available and self.reason:
            payload["reason"] = self.reason
        return payload
