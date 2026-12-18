"""MCP stdio 协议冒烟测试：真的起一个 server 子进程，走一遍完整调用序列。

用法：
    PYTHONPATH=src python scripts/proto_smoke.py
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Client:
    def __init__(self) -> None:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT / "src")
        env["PYTHONUTF8"] = "1"
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "pea", "mcp"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
            env=env,
        )
        self.lines: queue.Queue[str] = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()
        self.next_id = 0

    def _pump(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self.lines.put(line)

    def send(self, method: str, params: dict | None = None, *, notify: bool = False):
        payload = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        if not notify:
            self.next_id += 1
            payload["id"] = self.next_id
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()
        if notify:
            return None
        return self._await(self.next_id)

    def _await(self, want_id: int, timeout: float = 60.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                line = self.lines.get(timeout=max(0.05, deadline - time.time()))
            except queue.Empty:
                break
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            if msg.get("id") == want_id:
                return msg
        raise TimeoutError(f"等响应 id={want_id} 超时")

    def call(self, name: str, args: dict | None = None):
        return self.send("tools/call", {"name": name, "arguments": args or {}})

    def close(self) -> str:
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        assert self.proc.stderr is not None
        return self.proc.stderr.read()


def main() -> int:
    client = Client()
    failures = []

    def check(label: str, condition: bool, detail: object = "") -> None:
        print(
            f"{'PASS' if condition else 'FAIL'}  {label}" + (f"  {detail}" if not condition else "")
        )
        if not condition:
            failures.append(label)

    try:
        init = client.send(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "proto-smoke", "version": "0.0.1"},
            },
        )
        check("initialize", "result" in init, init)
        client.send("notifications/initialized", {}, notify=True)

        tools = client.send("tools/list", {})
        names = {t["name"] for t in tools["result"]["tools"]}
        check("tools/list = 22", len(names) == 22, sorted(names))
        check("import_cpu_profile 已注册", "import_cpu_profile" in names, sorted(names))

        doc = client.call("doctor")["result"]["structuredContent"]
        check("doctor（无目标也可用）", doc.get("ok") is True, doc)
        check(
            "doctor 的 ETW 查询不崩",
            doc.get("ok") is True and doc["data"]["etw"].get("ok") in (True, False),
            doc.get("code"),
        )

        tun = client.call("tuning_audit", {"category": "gaming"})["result"]["structuredContent"]
        check(
            "tuning_audit（只读，无目标也可用）",
            tun.get("ok") is True and tun["data"].get("read_only") is True,
            tun.get("code"),
        )
        check("tuning_audit 产生证据", bool(tun.get("evidence_id")))
        check("tuning_audit 不写系统", tun["data"]["policy"]["writes_performed"] is False)

        opened = client.call("open_target", {"kind": "machine"})
        payload = opened["result"]["structuredContent"]
        check("open_target(machine)", payload.get("ok") is True, payload)
        ev1 = payload.get("evidence_id")
        check("open_target 产生证据", bool(ev1), payload)

        info = client.call("target_info")["result"]["structuredContent"]
        check("target_info", info.get("ok") is True)
        caps = {c["name"]: c["available"] for c in info["data"]["capabilities"]}
        print("     能力表：", caps)

        listed = client.call("list_evidence", {"limit": 10})["result"]["structuredContent"]
        check("list_evidence", listed["data"]["total"] >= 2, listed["data"])

        read = client.call("read_evidence", {"evidence_id": ev1})["result"]["structuredContent"]
        check("read_evidence", read.get("ok") is True)

        diag = client.call("diagnose")["result"]["structuredContent"]
        check("diagnose 诚实空判定", diag.get("ok") is True and diag["data"]["verdicts"] == [])

        report = client.call("export_report", {"format": "html"})["result"]["structuredContent"]
        path = report["data"]["path"]
        check("export_report", Path(path).exists(), path)

        closed = client.call("close_target")["result"]["structuredContent"]
        check("close_target 无残留", closed.get("ok") is True and closed["data"]["leaked"] == [])

        guarded = client.call("machine_history", {"metric": "cpu", "top": 3})["result"][
            "structuredContent"
        ]
        check("machine_history 走 argus 上游", guarded.get("ok") is True, guarded)
        if guarded.get("ok"):
            procs = guarded["data"].get("processes", [])
            print(
                f"     CPU 排名前 {len(procs)} 个进程"
                + (
                    f"，第一是 {procs[0]['name']} ({procs[0]['cpuAveragePercent']}%)"
                    if procs
                    else ""
                )
            )

        # ---------- 里程碑 2：GamePP 真实数据 ----------
        sessions = client.call("game_sessions", {"limit": 5})["result"]["structuredContent"]
        rows = sessions["data"]["sessions"]
        check("game_sessions 读出真实会话", sessions.get("ok") is True and len(rows) > 0, sessions)
        if rows:
            dur = rows[0]["duration_seconds"]
            print(
                f"     最近一场：{rows[0]['game']} @ {rows[0]['started_at']} "
                f"({dur if dur is not None else '未结束'}s)"
            )

        opened2 = client.call("open_target", {"kind": "game_session"})
        body2 = opened2["result"]["structuredContent"]
        check("open_target(game_session)", body2.get("ok") is True, body2)

        stats = client.call("game_session_stats")["result"]["structuredContent"]
        check("game_session_stats", stats.get("ok") is True, stats)
        if stats.get("ok"):
            ft = stats["data"]["stats"]["frametime_ms"]
            hw = stats["data"]["stats"]["hardware"]
            print(
                f"     帧时间 p50={ft['p50']}ms p99={ft['p99']}ms "
                f"1%low={ft['fps_1pct_low']}fps | GPU {hw.get('gpu_temp_max')}°C "
                f"{hw.get('gpu_load_avg')}%"
            )

        frames = client.call("frames_summary")["result"]["structuredContent"]
        check("frames_summary", frames.get("ok") is True, frames)

        diag2 = client.call("diagnose")["result"]["structuredContent"]
        ok_diag = diag2.get("ok") is True
        verdicts = diag2["data"]["verdicts"] if ok_diag else []
        check("diagnose 在真实证据上跑规则", ok_diag and diag2["data"]["rules_total"] >= 1, diag2)
        print(f"     判定：{len(verdicts)} 条命中，{len(diag2['data']['skipped'])} 条因缺证据跳过")
        for v in verdicts:
            print(f"       · {v['rule_id']}: {v['conclusion'][:60]}… → {v['evidence_ids']}")

        closed2 = client.call("close_target")["result"]["structuredContent"]
        check("close_target(游戏会话) 无残留", closed2.get("ok") is True, closed2)
    finally:
        stderr = client.close()

    if failures:
        print("\n失败项：", failures)
        if stderr.strip():
            print("\nserver stderr 尾部：\n" + stderr[-2000:])
        return 1
    print("\n协议冒烟测试全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
