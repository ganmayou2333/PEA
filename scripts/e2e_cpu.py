"""端到端：对一个活进程做 CPU 采样 → 热点 → 调用树。

用法：
    python scripts/e2e_cpu.py --pid 1234 --seconds 5 [--source auto]

需要一个真实的目标进程（推荐 .NET 控制台忙循环）。本脚本不负责拉起目标，
避免为了测试而引入进程管理复杂度。
"""

from __future__ import annotations

import argparse
import json
import sys

from pea.app import App
from pea.mcp_tools import analysis, capture, targets


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--seconds", type=int, default=5)
    parser.add_argument("--source", default="auto")
    args = parser.parse_args()

    app = App()

    opened = targets._open(app, "live_process", str(args.pid), False)
    print("open_target:", json.dumps(opened.get("data", {}).get("target", {}), ensure_ascii=False))
    if not opened.get("ok"):
        return 1

    print(f"\n采样 {args.seconds}s（source={args.source}）…")
    result = capture._cpu(app, args.seconds, args.source, "local")
    if not result.get("ok"):
        print("capture 失败:", json.dumps(result, ensure_ascii=False, indent=1))
        return 1

    data = result["data"]
    print("artifact:", data["artifact_id"], "| toolkit:", data["toolkit"])
    print("profile:", json.dumps(data["profile"], ensure_ascii=False)[:300])

    spots = analysis._hotspots(app, "", 8, "function")
    if not spots.get("ok"):
        print("hotspots 失败:", json.dumps(spots, ensure_ascii=False))
        return 1
    print("\n热点（self）:")
    for item in spots["data"]["items"]:
        print(f"  {item['self_pct']:6.2f}%  {item['name'][:78]}")

    tree = analysis._call_tree(app, "", "", 2)
    if tree.get("ok"):
        print("\n调用树第一层:")
        for node in tree["data"]["children"][:5]:
            print(f"  {node['pct']:6.2f}%  {node['name'][:70]}")

    closed = targets._close(app)
    print("\nclose:", json.dumps(closed.get("data", {}), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
