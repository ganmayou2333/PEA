"""稳定拒绝码与内部异常。

所有失败都必须可机器判别（design.md §4），不得只返回人类可读字符串。
"""

from __future__ import annotations

from typing import Any

# 目标与会话
TARGET_NOT_OPENED = "target_not_opened"
TARGET_BUSY = "target_busy"
TARGET_NOT_FOUND = "target_not_found"
# 能力与外部工具
PROVIDER_UNSUPPORTED = "provider_unsupported"
TOOLKIT_MISSING = "toolkit_missing"
TOOLKIT_FAILED = "toolkit_failed"
UPSTREAM_UNAVAILABLE = "upstream_unavailable"
# 证据与判定
INSUFFICIENT_EVIDENCE = "insufficient_evidence"
# 资源与产物
RESOURCE_LEAKED = "resource_leaked"
ARTIFACT_NOT_FOUND = "artifact_not_found"
INVALID_ARGUMENT = "invalid_argument"
# 里程碑
NOT_IMPLEMENTED = "not_implemented"


class PeaError(Exception):
    """带稳定 code 的内部失败。工具层会在边界处转成 {ok: false, ...}。"""

    def __init__(self, code: str, message: str = "", **details: Any) -> None:
        super().__init__(message or code)
        self.code = code
        self.message = message
        self.details = details

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"ok": False, "code": self.code}
        if self.message:
            payload["message"] = self.message
        payload.update(self.details)
        return payload


def not_implemented(what: str, milestone: str) -> PeaError:
    """已注册但实现未完成：诚实报里程碑，不伪装成功。"""
    return PeaError(
        NOT_IMPLEMENTED,
        f"{what} 尚未实现（计划于 {milestone}）",
        milestone=milestone,
    )
