"""里程碑 1 冒烟测试：工具注册、目标绑定、证据、报告导出。"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from pea.evidence import Evidence
from pea.server import build_server


def _tools():
    server = build_server()
    result = server.list_tools()
    if asyncio.iscoroutine(result):
        return asyncio.run(result)
    return result


def test_tools_registered():
    tools = _tools()
    names = {t.name for t in tools}
    expected = {
        "open_target",
        "target_info",
        "close_target",
        "capture_cpu_profile",
        "hotspots",
        "call_tree",
        "frames_summary",
        "machine_history",
        "game_sessions",
        "game_session_stats",
        "diagnose",
        "rules_list",
        "list_evidence",
        "read_evidence",
        "export_report",
        "workflow_list",
        "workflow_render",
        "doctor",
        "tuning_catalog",
        "tuning_audit",
    }
    assert expected <= names, f"缺少工具：{expected - names}"


def test_evidence_id_is_stable():
    a = Evidence(
        kind="k", tool="t", params={"x": 1}, result={"y": 2}, created_at="2026-01-01T00:00:00+08:00"
    )
    b = Evidence(
        kind="k", tool="t", params={"x": 1}, result={"y": 2}, created_at="2026-01-01T00:00:00+08:00"
    )
    assert a.id == b.id
    assert a.id.startswith("ev_")


def test_workflows_present():
    from pea import workflows

    ids = {w["id"] for w in workflows.list_workflows()}
    assert {"stutter", "startup", "leak", "regression"} <= ids


def test_rules_registered_and_runnable():
    from pea import rules

    assert len(rules.list_rules()) >= 1
    out = rules.run({})
    assert out["verdicts"] == []
    # 没有证据时必须全部进 skipped，而不是猜一个结论
    assert {s["rule_id"] for s in out["skipped"]} == {r.id for r in rules.list_rules()}


def test_runner_decodes_gbk_not_none():
    """回归：PYTHONUTF8=1 下 logman 的 GBK 输出必须能解，且绝不返回 None。"""
    from pea.toolkits.runner import _decode

    assert _decode("中文".encode("gbk")) == "中文"
    assert _decode(b"\xd6\xd0\xce\xc4") == "中文"
    assert _decode(None) == ""


def test_runner_missing_binary_is_not_an_exception():
    from pea.toolkits.runner import run

    result = run(["pea_no_such_binary_xyz"], timeout=5)
    assert result.ok is False
    assert result.stdout == ""
    assert "找不到" in (result.error or "")


def test_etw_sessions_never_raises():
    from pea.toolkits import detect

    outcome = detect.etw_sessions()
    assert isinstance(outcome, dict)
    assert isinstance(outcome.get("sessions", []), list)


def test_doctor_tool_runs():
    from pea.app import App
    from pea.mcp_tools import maintenance

    app = App()
    out = maintenance._doctor(app, False)
    assert out["ok"] is True, out
    assert "toolkits" in out["data"]
    assert out["data"]["etw"]["ok"] is True or "reason" in out["data"]["etw"]


# ---------------- 里程碑 2：GamePP ----------------


def _gamepp_available():
    return os.path.exists(os.path.expandvars(r"%LOCALAPPDATA%\GamePP\common\Data\GamePP5.dll"))


def test_gamepp_sessions_readable():
    if not _gamepp_available():
        return
    from pea.providers import gamepp

    con = gamepp.open_db()
    try:
        sessions = gamepp.list_sessions(con, 5)
    finally:
        con.close()
    assert sessions, "GamePP 库里应有会话"
    for s in sessions:
        assert s.table.isdigit()
        assert s.game


def test_gamepp_stats_shape():
    if not _gamepp_available():
        return
    from pea.analysis.game import stats_for

    outcome = stats_for(None)
    stats = outcome["stats"]
    assert stats["samples"] > 0
    assert "p50" in stats["frametime_ms"]
    assert stats["frametime_ms"]["p50"] > 0
    assert "sample_interval_s" in outcome["coverage"]


def test_rule_stutter_fires_on_synthetic_evidence():
    from pea import rules
    from pea.evidence import Evidence

    ev = Evidence(
        kind="frames.stats",
        tool="t",
        result={
            "stats": {
                "frametime_ms": {"p50": 16.7, "p99": 60.0, "fps_1pct_low": 16.7},
                "stutter_count": 12,
            }
        },
    )
    outcome = rules.run({"frames.stats": ev})
    hit = [v for v in outcome["verdicts"] if v["rule_id"] == "stutter_tail"]
    assert hit, outcome
    assert hit[0]["evidence_ids"] == [ev.id]


def test_rule_stutter_skipped_without_evidence():
    from pea import rules

    outcome = rules.run({})
    skipped = {s["rule_id"]: s for s in outcome["skipped"]}
    assert "stutter_tail" in skipped
    assert skipped["stutter_tail"]["missing_evidence"] == ["frames.stats"]


# ---------------- 里程碑 3：解析层 ----------------

FIXTURE = Path(__file__).parent / "fixtures" / "speedscope_evented.json"


def test_speedscope_evented_matches_real_trace():
    """fixture 来自真实的 dotnet-trace 输出（evented 格式），不是手写样例。"""
    import json

    from pea.analysis import collapse

    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert data["profiles"][0]["type"] == "evented", "fixture 必须是 evented 格式"
    stacks = collapse.from_speedscope(data)
    assert stacks.count > 0
    assert stacks.unit == "ms"
    assert stacks.total > 0
    # 伪帧（Process64/Threads/Thread）必须被剥掉
    for frames, _ in stacks.stacks[:200]:
        assert not frames[0].startswith("Process64")
        assert not frames[0].startswith("Thread")


def test_hotspots_percentages_are_sane():
    import json

    from pea.analysis import collapse

    stacks = collapse.from_speedscope(json.loads(FIXTURE.read_text(encoding="utf-8")))
    result = collapse.hotspots(stacks, top=10)
    assert result["items"]
    self_sum = sum(i["self"] for i in result["items"])
    assert 0 < self_sum <= stacks.total * 1.001
    first = result["items"][0]
    assert first["self_pct"] >= 0 and first["total_pct"] <= 100.001


def test_call_tree_and_roundtrip():
    import json

    from pea.analysis import collapse

    stacks = collapse.from_speedscope(json.loads(FIXTURE.read_text(encoding="utf-8")))
    tree = collapse.call_tree(stacks, focus="", depth=2)
    assert tree["children"]

    text = stacks.to_collapsed()
    again = collapse.from_collapsed(text)
    assert again.count == stacks.count
    assert abs(again.total - stacks.total) < 0.01


def test_pseudo_frames_are_stripped():
    from pea.analysis import collapse

    ss = collapse.from_collapsed("Process64 foo (1) Args:  \nThreads;Thread (9);real_fn;inner 10\n")
    assert ss.stacks, "带空帧的行也必须能被剥出真实栈"
    assert ss.stacks[0][0][0] == "real_fn"


def test_topn_parser_on_real_output():
    from pea.analysis import topn

    sample = """Top 5 Functions (Exclusive)                                                  Inclusive           Exclusive
1. dnbusy!P.Hot(int32)                                                       93.6%               93.6%
2. AppContext.Setup(wchar**,wchar**,int32)                                   1.47%               0.76%
3. Guid.TryFormatCore(value class System.Span`1<!!0>,int32&)                 0.63%               0.46%
"""
    rows = topn.parse(sample)
    assert len(rows) == 3
    assert rows[0]["name"] == "dnbusy!P.Hot(int32)"
    assert rows[0]["exclusive_pct"] == 93.6
    assert rows[1]["inclusive_pct"] == 1.47


# ---------------- 里程碑 4：argus 上游 ----------------


def _argus_available():
    from pea.toolkits import detect

    return detect.ARGUS_EXE.exists()


def test_thermal_rule_fires_on_synthetic_evidence():
    from pea import rules
    from pea.evidence import Evidence

    ev = Evidence(
        kind="machine.history",
        tool="t",
        result={
            "events": [
                {
                    "kind": "highUsage",
                    "resource": "cpuTemperature",
                    "from": "2026-12-12T15:08:00+08:00",
                    "to": "2026-12-12T15:24:39+08:00",
                    "peak": 95.8,
                    "unit": "°C",
                    "topProgram": {"name": "MiniMax Code.exe", "sharePercent": 26.3},
                }
            ]
        },
    )
    outcome = rules.run({"machine.history": ev})
    hits = [v for v in outcome["verdicts"] if v["rule_id"] == "thermal_peak"]
    assert hits
    assert "95.8" in hits[0]["conclusion"]
    assert hits[0]["evidence_ids"] == [ev.id]


def test_thermal_rule_quiet_below_threshold():
    from pea import rules
    from pea.evidence import Evidence

    ev = Evidence(
        kind="machine.history",
        tool="t",
        result={"events": [{"resource": "cpuTemperature", "peak": 72.0, "unit": "°C"}]},
    )
    outcome = rules.run({"machine.history": ev})
    assert not [v for v in outcome["verdicts"] if v["rule_id"] == "thermal_peak"]


def test_argus_upstream_lists_tools():
    if not _argus_available():
        return
    from pea.upstream import argus

    try:
        info = argus.server_info()
        assert info["available"] is True
        assert "get_overview" in info["tools"]
        assert "get_history_processes" in info["tools"]
    finally:
        argus.close()


def test_machine_history_tool_reads_real_argus():
    if not _argus_available():
        return
    from pea.app import App
    from pea.mcp_tools import history
    from pea.upstream import argus

    try:
        app = App()
        out = history._machine_history(app, "", "", "", 3)
        assert out["ok"] is True, out
        assert "events" in out["data"]
        assert out["evidence_id"].startswith("ev_")
    finally:
        argus.close()


def test_profiles_root_has_no_doubled_layer():
    """回归：platformdirs 传 appauthor 会拼成 PEA\\PEA，路径里不能出现重复层。"""
    from pea import paths

    root = paths.profiles_root()
    assert root.name == "profiles"
    assert root.parent.name == "PEA"
    assert root.parent.parent.name.lower() != "pea"


# ---------------- 里程碑 5：时间窗关联 ----------------


def _frames_ev(start, end, p50=16.7, p99=60.0):
    from pea.evidence import Evidence

    return Evidence(
        kind="frames.stats",
        tool="t",
        result={
            "stats": {
                "session": {"game": "X.exe", "started_at": start, "ended_at": end},
                "duration_seconds": None,
                "frametime_ms": {"p50": p50, "p99": p99},
            }
        },
    )


def _machine_ev(from_at, to_at, peak=95.0):
    from pea.evidence import Evidence

    return Evidence(
        kind="machine.history",
        tool="t",
        result={
            "events": [
                {
                    "kind": "highUsage",
                    "resource": "cpuTemperature",
                    "from": from_at,
                    "to": to_at,
                    "peak": peak,
                    "unit": "°C",
                }
            ]
        },
    )


def test_correlation_fires_only_when_windows_overlap():
    from pea import rules

    over = rules.run(
        {
            "frames.stats": _frames_ev("2026-12-12T12:00:00+08:00", "2026-12-12T12:40:00+08:00"),
            "machine.history": _machine_ev(
                "2026-12-12T12:10:00+08:00", "2026-12-12T12:20:00+08:00"
            ),
        }
    )
    assert [v for v in over["verdicts"] if v["rule_id"] == "stutter_with_heat"]

    apart = rules.run(
        {
            "frames.stats": _frames_ev("2026-12-12T12:00:00+08:00", "2026-12-12T12:40:00+08:00"),
            "machine.history": _machine_ev(
                "2026-12-12T15:08:00+08:00", "2026-12-12T15:26:00+08:00"
            ),
        }
    )
    assert not [v for v in apart["verdicts"] if v["rule_id"] == "stutter_with_heat"]
    assert "stutter_with_heat" in {i["rule_id"] for i in apart["inconclusive"]}


def test_correlation_needs_closed_window():
    """会话未结束且没有时长 → 无法判断窗口，不得下结论。"""
    from pea import rules

    ev = _frames_ev("2026-12-12T12:00:00+08:00", None)
    out = rules.run(
        {
            "frames.stats": ev,
            "machine.history": _machine_ev(
                "2026-12-12T12:10:00+08:00", "2026-12-12T12:20:00+08:00"
            ),
        }
    )
    assert not [v for v in out["verdicts"] if v["rule_id"] == "stutter_with_heat"]


def test_tool_entrypoints_exist():
    """回归：曾经把 _frames 的函数头吃掉，工具直到调用时才 NameError。"""
    from pea.mcp_tools import (
        analysis,
        capture,
        export,
        history,
        maintenance,
        targets,
        tuning,
        verdict,
        workflow,
    )

    for module, names in (
        (analysis, ("_hotspots", "_call_tree", "_frames", "_compare", "_hotspot_items")),
        (targets, ("_open", "_info", "_close")),
        (capture, ("_cpu",)),
        (history, ("_machine_history", "_game_sessions", "_game_session_stats")),
        (verdict, ("_diagnose",)),
        (export, ("_export",)),
        (workflow, ("_render",)),
        (maintenance, ("_doctor",)),
        (tuning, ("_catalog", "_audit")),
    ):
        for name in names:
            assert callable(getattr(module, name, None)), f"{module.__name__}.{name} 缺失"


def test_etw_sessions_filters_logman_noise(monkeypatch):
    """回归：无活动会话时 logman 打印「命令成功结束。」，不能被当成会话名。"""
    from pea.toolkits import detect
    from pea.toolkits.runner import ToolResult

    def fake(output: str):
        return ToolResult(argv=["logman"], returncode=0, stdout=output, stderr="")

    monkeypatch.setattr(
        detect.runner,
        "run",
        lambda *a, **k: fake("名称                        类型        状态\n---\n命令成功结束。\n"),
    )
    assert detect.etw_sessions()["sessions"] == []

    monkeypatch.setattr(
        detect.runner,
        "run",
        lambda *a, **k: fake(
            "名称                        类型        状态\n---\n"
            "PEA-cpu-1                   Trace       Running\n"
            "NT Kernel Logger            Kernel      Running\n"
        ),
    )
    assert detect.etw_sessions()["sessions"] == ["NT Kernel Logger", "PEA-cpu-1"]


# ---------------- 里程碑 7：环境归因规则 ----------------


def _frames_with_hardware(start="2026-12-12T12:05:52+08:00", **hardware):
    """用真实一局（Endfield 12-12）的形状造证据：p50 19.5 / p99 58.4。"""
    from pea.evidence import Evidence

    return Evidence(
        kind="frames.stats",
        tool="t",
        result={
            "stats": {
                "session": {"game": "Endfield.exe", "started_at": start, "ended_at": None},
                "frametime_ms": {
                    "p50": 19.5,
                    "p99": 58.4,
                    "max": 77.2,
                    "fps_1pct_low": 17.1,
                },
                "stutter_count": 10,
                "hardware": hardware,
            }
        },
    )


def test_memory_pressure_rule_fires_on_real_shape():
    from pea import rules

    ev = _frames_with_hardware(memory_avg_pct=97.3, gpu_load_avg=19.8, cpu_load_avg=37.8)
    outcome = rules.run({"frames.stats": ev})
    hits = [v for v in outcome["verdicts"] if v["rule_id"] == "memory_pressure_stall"]
    assert hits, outcome
    assert hits[0]["evidence_ids"] == [ev.id]
    assert "97.3" in hits[0]["conclusion"]
    assert hits[0]["confidence"] == "derived"


def test_gpu_headroom_rule_fires_when_gpu_idle():
    from pea import rules

    ev = _frames_with_hardware(gpu_load_avg=19.8, memory_avg_pct=60.0, cpu_load_avg=40.0)
    outcome = rules.run({"frames.stats": ev})
    hits = [v for v in outcome["verdicts"] if v["rule_id"] == "gpu_headroom_stall"]
    assert hits, outcome
    assert hits[0]["evidence_ids"] == [ev.id]


def test_cpu_bound_rule_needs_high_cpu():
    from pea import rules

    busy = _frames_with_hardware(cpu_load_avg=95.0, gpu_load_avg=70.0, memory_avg_pct=60.0)
    assert [
        v
        for v in rules.run({"frames.stats": busy})["verdicts"]
        if v["rule_id"] == "cpu_bound_stall"
    ]

    idle = _frames_with_hardware(cpu_load_avg=37.8, gpu_load_avg=70.0, memory_avg_pct=60.0)
    assert not [
        v
        for v in rules.run({"frames.stats": idle})["verdicts"]
        if v["rule_id"] == "cpu_bound_stall"
    ]


def test_environment_rules_are_quiet_without_stutter_shape():
    """帧时间是平的（p99 ≈ p50）时，三个环境阈值一个都不该开火。"""
    from pea import rules
    from pea.evidence import Evidence

    ev = Evidence(
        kind="frames.stats",
        tool="t",
        result={
            "stats": {
                "frametime_ms": {"p50": 16.7, "p99": 18.0},
                "hardware": {
                    "memory_avg_pct": 99.0,
                    "gpu_load_avg": 10.0,
                    "cpu_load_avg": 99.0,
                },
            }
        },
    )
    outcome = rules.run({"frames.stats": ev})
    fired = {v["rule_id"] for v in outcome["verdicts"]}
    assert not ({"memory_pressure_stall", "gpu_headroom_stall", "cpu_bound_stall"} & fired)


def test_all_rules_registered_count():
    from pea import rules

    ids = {r.id for r in rules.list_rules()}
    assert {
        "stutter_tail",
        "thermal_peak",
        "stutter_with_heat",
        "memory_pressure_stall",
        "gpu_headroom_stall",
        "cpu_bound_stall",
    } <= ids
