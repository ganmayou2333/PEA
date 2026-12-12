"""工具层公共件：统一返回结构、统一错误边界。"""

from __future__ import annotations

from typing import Any

from pea.errors import PeaError


def safe(fn, *args: Any, **kwargs: Any) -> dict[str, Any]:
    """执行工具体，把 PeaError 转成稳定 code 的返回；未预期异常也不裸抛。"""
    try:
        return fn(*args, **kwargs)
    except PeaError as exc:
        return exc.to_dict()
    except Exception as exc:
        return {
            "ok": False,
            "code": "internal_error",
            "message": f"{type(exc).__name__}: {exc}",
        }


def ok(data: Any = None, evidence: Any = None, **extra: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {"ok": True}
    if data is not None:
        payload["data"] = data
    if evidence is not None:
        payload["evidence_id"] = evidence.id
        payload["coverage"] = evidence.coverage
        payload["unknowns"] = evidence.unknowns
    payload.update(extra)
    return payload
