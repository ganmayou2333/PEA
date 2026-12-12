"""v0.1 验收：用真实对局跑通一次完整诊断，并产出带证据 ID 的报告。

流程：game_sessions → open_target(game_session) → game_session_stats
      → machine_history（同一时间窗） → diagnose → export_report → close_target

用法：
    python scripts/e2e_diagnose.py [--session <id>]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pea.app import App
from pea.mcp_tools import analysis, export, history, targets, verdict
from pea.upstream import argus


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", default="", help="GamePP 会话 id，省略=最近一场")
    args = parser.parse_args()

    app = App()
    try:
        listed = history._game_sessions(app, 5)
        if not listed.get("ok") or not listed["data"]["sessions"]:
            print("没有可用的游戏会话")
            return 1
        target_session = args.session or listed["data"]["sessions"][0]["session_id"]
        print(f"目标会话：{target_session}")

        opened = targets._open(app, "game_session", target_session, False)
        if not opened.get("ok"):
            print("open_target 失败:", json.dumps(opened, ensure_ascii=False))
            return 1
        desc = opened["data"]["target"]
        print(
            f"  {desc.get('game')} @ {desc.get('started_at')} "
            f"({desc.get('duration_seconds') if desc.get('duration_seconds') is not None else '未结束'}s, {desc.get('samples')} 采样)"
        )

        stats = analysis._frames(app, "")
        if not stats.get("ok"):
            print("frames_summary 失败:", json.dumps(stats, ensure_ascii=False))
            return 1
        ft = stats["data"]["stats"]["frametime_ms"]
        print(f"  帧时间 p50={ft['p50']}ms p99={ft['p99']}ms 1%low={ft['fps_1pct_low']}fps")

        since = desc.get("started_at") or ""
        machine = history._machine_history(app, since, "", "", 10)
        if machine.get("ok"):
            events = machine["data"].get("events") or []
            print(f"  整机事件 {len(events)} 条")
        else:
            print("  machine_history 失败（argus 不可用？）:", machine.get("code"))

        diag = verdict._diagnose(app, "auto")
        if not diag.get("ok"):
            print("diagnose 失败:", json.dumps(diag, ensure_ascii=False))
            return 1
        verdicts = diag["data"]["verdicts"]
        skipped = diag["data"]["skipped"]
        print(f"\n判定：{len(verdicts)} 条命中，{len(skipped)} 条因缺证据跳过")
        for v in verdicts:
            print(f"  · [{v['rule_id']}] {v['conclusion']}")
            print(f"    证据：{v['evidence_ids']}")
        for s in skipped:
            print(f"  · 跳过 [{s['rule_id']}] 缺 {s['missing_evidence']}")
        for item in diag["data"].get("inconclusive", []):
            print(f"  · 无结论 [{item['rule_id']}] 条件不成立或时间窗不重叠")

        report = export._export(app, "html", True)
        if report.get("ok"):
            path = Path(report["data"]["path"])
            print(f"\n报告：{path}  ({report['data']['bytes']} bytes)")
            print("  存在:", path.exists())
        else:
            print("报告导出失败:", json.dumps(report, ensure_ascii=False))

        closed = targets._close(app)
        print("close:", json.dumps(closed.get("data", {}), ensure_ascii=False))
        return 0
    finally:
        argus.close()


if __name__ == "__main__":
    sys.exit(main())
