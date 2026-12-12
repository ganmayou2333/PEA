"""同步 MCP stdio 客户端。

为什么不用 `mcp` SDK 的异步客户端：PEA 的工具是同步函数，运行在 server 的事件循环里，
在同步工具内部 `asyncio.run()` 会和已经在跑的事件循环冲突。上游调用是「一次请求一次响应」
的低频操作，同步实现更简单也更可控。

协议是换行分隔的 JSON-RPC（MCP stdio）。
"""

from __future__ import annotations

import contextlib
import json
import queue
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Any


class UpstreamError(Exception):
    def __init__(self, message: str, **details: Any) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


@dataclass
class StdioMcpClient:
    command: str
    args: list[str] = field(default_factory=list)
    name: str = "upstream"
    env: dict[str, str] | None = None
    timeout: float = 60.0

    _proc: subprocess.Popen[str] | None = None
    _lines: queue.Queue[str] = field(default_factory=queue.Queue)
    _stderr: list[str] = field(default_factory=list)
    _next_id: int = 0
    _tools: list[str] = field(default_factory=list)

    # ---------- 生命周期 ----------

    def start(self) -> None:
        if self.alive():
            return
        import os

        environment = dict(os.environ)
        environment.setdefault("PYTHONUTF8", "1")
        if self.env:
            environment.update(self.env)

        self._proc = subprocess.Popen(
            [self.command, *self.args],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=environment,
        )
        self._lines = queue.Queue()
        threading.Thread(target=self._pump_stdout, daemon=True).start()
        threading.Thread(target=self._pump_stderr, daemon=True).start()
        self._handshake()

    def _pump_stdout(self) -> None:
        proc = self._proc
        if proc is None or proc.stdout is None:
            return
        for line in proc.stdout:
            self._lines.put(line)

    def _pump_stderr(self) -> None:
        proc = self._proc
        if proc is None or proc.stderr is None:
            return
        for line in proc.stderr:
            self._stderr.append(line.rstrip())
            if len(self._stderr) > 400:
                del self._stderr[:200]

    def alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def close(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        try:
            if proc.stdin:
                proc.stdin.close()
        except OSError:
            pass
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.wait(timeout=8)
            return
        proc.kill()
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.wait(timeout=5)

    # ---------- 协议 ----------

    def _write(self, payload: dict[str, Any]) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise UpstreamError(f"{self.name} 未启动")
        try:
            self._proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self._proc.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise UpstreamError(f"{self.name} 写入失败：{exc}") from exc

    def _read_until(self, want_id: int, timeout: float) -> dict[str, Any]:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                line = self._lines.get(timeout=max(0.05, deadline - time.time()))
            except queue.Empty:
                break
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue
            if message.get("id") == want_id:
                return message
        raise UpstreamError(
            f"{self.name} 响应超时（{timeout}s）",
            stderr=self.stderr_tail(),
        )

    def _request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._next_id += 1
        request_id = self._next_id
        payload: dict[str, Any] = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            payload["params"] = params
        self._write(payload)
        message = self._read_until(request_id, self.timeout)
        if "error" in message:
            error = message["error"]
            raise UpstreamError(
                f"{self.name} 返回错误：{error.get('message')}",
                code=error.get("code"),
                data=error.get("data"),
            )
        return message.get("result") or {}

    def _notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self._write(payload)

    def _handshake(self) -> None:
        result = self._request(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "pea", "version": "0.1"},
            },
        )
        self._notify("notifications/initialized", {})
        server = result.get("serverInfo") or {}
        self.server_info = {
            "name": server.get("name"),
            "version": server.get("version"),
            "protocolVersion": result.get("protocolVersion"),
        }
        self._tools = [
            tool.get("name") for tool in (self._request("tools/list").get("tools") or [])
        ]

    # ---------- 对外 ----------

    @property
    def tools(self) -> list[str]:
        return list(self._tools)

    def stderr_tail(self, limit: int = 800) -> str:
        return "\n".join(self._stderr[-20:])[-limit:]

    def call(self, tool: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        result = self._request("tools/call", {"name": tool, "arguments": arguments or {}})
        return _unwrap(result)


def _unwrap(result: dict[str, Any]) -> dict[str, Any]:
    """MCP 工具结果 → 结构化字典。

    优先 structuredContent；否则把第一个 text 内容当 JSON 解析；再不行就原样返回文本。
    """
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        return structured

    for item in result.get("content") or []:
        if item.get("type") == "text":
            text = item.get("text") or ""
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                return {"text": text}
            if isinstance(parsed, dict):
                return parsed
            return {"value": parsed}
    return {}
