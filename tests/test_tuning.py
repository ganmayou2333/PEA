"""系统调优只读检查（tuning_catalog / tuning_audit）的测试。"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from pea import tuning
from pea.app import App
from pea.errors import INVALID_ARGUMENT, PeaError
from pea.mcp_tools import tuning as tuning_tools
from pea.mcp_tools._util import safe
from pea.server import build_server
from pea.toolkits.runner import ToolResult


def _tools():
    result = build_server().list_tools()
    if asyncio.iscoroutine(result):
        return asyncio.run(result)
    return result


def test_tuning_tools_registered_and_read_only():
    tools = {t.name: t for t in _tools()}
    for name in ("tuning_catalog", "tuning_audit"):
        assert name in tools, f"缺少工具：{name}"
        ann = tools[name].annotations
        assert ann.read_only_hint is True
        assert ann.destructive_hint is False
        assert ann.idempotent_hint is True
        assert ann.open_world_hint is False


def test_catalog_lists_checks_with_sources():
    out = tuning_tools._catalog("all")
    assert out["ok"] is True
    checks = out["data"]["checks"]
    assert out["data"]["count"] == len(checks) == len(tuning.CHECKS)
    for check in checks:
        assert check["read_only"] is True
        for source in check["sources"]:
            assert source in tuning.SOURCES
    sources = out["data"]["sources"]
    assert len(sources) == len(tuning.SOURCES)
    assert all(s["url"].startswith("https://github.com/") and s["license"] for s in sources)
    # catalog 是静态目录，不产生 Evidence；probe 型检查项没有注册表位置/期望值。
    assert "evidence_id" not in out
    by_id = {c["id"]: c for c in checks}
    for probe_id in ("power_plan", "startup_entries"):
        assert probe_id in by_id
        assert by_id[probe_id]["registry"] == []
        assert by_id[probe_id]["expected"] is None


def test_audit_ok_differs_unknown_info_with_fake_reader():
    values = {
        ("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled"): 1,
        ("HKCU", r"System\GameConfigStore", "GameDVR_Enabled"): 0,
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled"): 0,
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode"): 2,
        ("HKCU", r"Control Panel\Mouse", "MouseSpeed"): "1",
        ("HKCU", r"Control Panel\Mouse", "MouseThreshold1"): "6",
        ("HKCU", r"Control Panel\Mouse", "MouseThreshold2"): "10",
        (
            "HKLM",
            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
            "NetworkThrottlingIndex",
        ): 10,
    }
    result = tuning.audit("gaming", reader=lambda root, path, name: values.get((root, path, name)))
    checks = {c["id"]: c for c in result["checks"]}
    assert checks["game_mode"]["status"] == "ok"
    assert checks["game_dvr"]["status"] == "ok"
    assert checks["hags"]["status"] == "ok"
    assert checks["mouse_acceleration"]["status"] == "differs"
    assert checks["mouse_acceleration"]["advice"]
    assert checks["network_throttling"]["status"] == "differs"
    assert result["read_only"] is True
    assert result["policy"]["writes_performed"] is False
    assert result["summary"]["total"] == len(result["checks"])


def test_audit_unknown_when_values_missing():
    result = tuning.audit("visual", reader=lambda root, path, name: None)
    statuses = {c["status"] for c in result["checks"]}
    assert statuses == {"unknown"}
    assert all("unknown_reason" in c for c in result["checks"])
    assert result["summary"]["unknown"] == len(result["checks"])


def test_audit_info_for_service_without_expectation():
    values = {("HKLM", r"SYSTEM\CurrentControlSet\Services\SysMain", "Start"): 2}
    result = tuning.audit(
        "services", reader=lambda root, path, name: values.get((root, path, name))
    )
    checks = {c["id"]: c for c in result["checks"]}
    assert checks["sysmain_service"]["status"] == "info"
    assert checks["sysmain_service"]["display"]["Start"] == "自动"
    assert checks["sysmain_service"]["advice"] is None
    assert checks["diagtrack_service"]["status"] == "unknown"


def test_tuning_audit_records_evidence_and_unknowns():
    app = App()
    out = tuning_tools._audit(app, "visual")
    assert out["ok"] is True
    assert out["evidence_id"].startswith("ev_")
    assert out["coverage"]["writes_performed"] is False
    recorded = [e for e in app.session.list_evidence() if e.kind == "tuning.audit"]
    assert len(recorded) == 1
    ev = recorded[0]
    assert ev.id == out["evidence_id"]
    assert ev.tool == "tuning_audit"
    assert ev.params == {"category": "visual"}
    assert ev.result == out["data"]
    assert ev.coverage == out["coverage"]
    assert ev.unknowns == out["unknowns"]
    assert ev.coverage["checks_total"] == 3
    assert ev.coverage["writes_performed"] is False
    # unknown 检查项 → unknowns[]，逐项带 check id 与原因；可读数不能混进 unknowns。
    check_unknowns = [c for c in out["data"]["checks"] if c["status"] == "unknown"]
    assert [u["check"] for u in ev.unknowns] == [c["id"] for c in check_unknowns]
    assert all(u["kind"] == "tuning_check_unreadable" for u in ev.unknowns)
    assert all(u["why"] for u in ev.unknowns)
    assert ev.coverage["checks_readable"] == 3 - len(check_unknowns)


def test_tuning_invalid_category_is_rejected():
    app = App()
    for bad in ("bogus", "", "Gaming", "visual ", None):
        with pytest.raises(PeaError) as catalog_exc:
            tuning_tools._catalog(bad)  # type: ignore[arg-type]
        assert catalog_exc.value.code == INVALID_ARGUMENT
        assert catalog_exc.value.details["allowed"] == ["all", *tuning.CATEGORIES]
        with pytest.raises(PeaError) as audit_exc:
            tuning_tools._audit(app, bad)  # type: ignore[arg-type]
        assert audit_exc.value.code == INVALID_ARGUMENT
        assert audit_exc.value.details["allowed"] == ["all", *tuning.CATEGORIES]

    out = safe(tuning_tools._catalog, "bogus")
    assert out["ok"] is False
    assert out["code"] == "invalid_argument"
    assert out["allowed"] == ["all", *tuning.CATEGORIES]
    out2 = safe(tuning_tools._audit, app, "bogus")
    assert out2["ok"] is False
    assert out2["code"] == "invalid_argument"
    assert out2["allowed"] == ["all", *tuning.CATEGORIES]
    # 非法调用不应留下 Evidence。
    assert app.session.list_evidence() == []


def test_tuning_catalog_filters_category():
    out = tuning_tools._catalog("visual")
    assert out["ok"] is True
    assert {c["category"] for c in out["data"]["checks"]} == {"visual"}
    assert out["data"]["count"] == 3


def test_tuning_catalog_filters_each_category():
    all_checks = tuning_tools._catalog("all")["data"]["checks"]
    assert len(all_checks) == len(tuning.CHECKS)
    for category in tuning.CATEGORIES:
        data = tuning_tools._catalog(category)["data"]
        checks = data["checks"]
        assert data["category"] == category
        assert (
            data["count"] == len(checks) == sum(1 for c in all_checks if c["category"] == category)
        )
        assert checks and {c["category"] for c in checks} == {category}
        assert [c["id"] for c in checks] == [
            c["id"] for c in all_checks if c["category"] == category
        ]


def _fake_result(category: str, checks: list[dict[str, Any]]) -> dict[str, Any]:
    summary = {"total": len(checks), "ok": 0, "differs": 0, "unknown": 0, "info": 0}
    for check in checks:
        summary[check["status"]] += 1
    return {
        "platform": "test",
        "category": category,
        "read_only": True,
        "summary": summary,
        "checks": checks,
        "sources": [],
        "policy": tuning.POLICY,
    }


def _fake_run(argv: list[str], timeout: float = 30.0) -> ToolResult:
    return ToolResult(
        argv=list(argv),
        returncode=0,
        stdout="Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced)\n",
        stderr="",
    )


def test_tuning_audit_filters_each_category_and_records_evidence(monkeypatch):
    monkeypatch.setattr(tuning, "_run", _fake_run)
    app = App()
    for category in ("all", *tuning.CATEGORIES):
        expected_ids = [c["id"] for c in tuning_tools._catalog(category)["data"]["checks"]]
        out = tuning_tools._audit(app, category)
        assert out["ok"] is True, out
        data = out["data"]
        assert data["category"] == category
        assert [c["id"] for c in data["checks"]] == expected_ids
        if category != "all":
            assert {c["category"] for c in data["checks"]} == {category}
        assert data["summary"]["total"] == len(data["checks"])
        ev = app.session.get_evidence(out["evidence_id"])
        assert ev is not None
        assert ev.kind == "tuning.audit"
        assert ev.tool == "tuning_audit"
        assert ev.params == {"category": category}
        assert ev.result == data
        assert ev.coverage == out["coverage"]
        assert ev.unknowns == out["unknowns"]
        assert ev.coverage["checks_total"] == len(data["checks"])
        assert ev.coverage["checks_readable"] == sum(
            1 for c in data["checks"] if c["status"] in {"ok", "differs", "info"}
        )
        assert ev.coverage["writes_performed"] is False
        assert [u["check"] for u in ev.unknowns] == [
            c["id"] for c in data["checks"] if c["status"] == "unknown"
        ]


def test_tuning_audit_maps_unknown_status_to_unknowns(monkeypatch):
    checks = [
        {"id": "readable_ok", "status": "ok", "unknown_reason": "不应进入 unknowns"},
        {"id": "readable_differs", "status": "differs"},
        {"id": "readable_info", "status": "info"},
        {"id": "lost_with_reason", "status": "unknown", "unknown_reason": "权限不足"},
        {"id": "lost_blank_reason", "status": "unknown", "unknown_reason": ""},
        {"id": "lost_without_reason", "status": "unknown"},
    ]
    result = _fake_result("gaming", checks)
    seen: list[str] = []

    def fake_audit(category: str = "all") -> dict[str, Any]:
        seen.append(category)
        return result

    monkeypatch.setattr(tuning, "audit", fake_audit)
    app = App()
    out = tuning_tools._audit(app, "gaming")
    assert seen == ["gaming"]
    assert out["ok"] is True
    assert out["data"] == result
    expected_unknowns = [
        {"kind": "tuning_check_unreadable", "check": "lost_with_reason", "why": "权限不足"},
        {"kind": "tuning_check_unreadable", "check": "lost_blank_reason", "why": "读不到"},
        {"kind": "tuning_check_unreadable", "check": "lost_without_reason", "why": "读不到"},
    ]
    assert out["unknowns"] == expected_unknowns
    assert out["coverage"] == {
        "checks_total": 6,
        "checks_readable": 3,
        "writes_performed": False,
    }
    ev = app.session.get_evidence(out["evidence_id"])
    assert ev is not None
    assert ev.kind == "tuning.audit"
    assert ev.tool == "tuning_audit"
    assert ev.params == {"category": "gaming"}
    assert ev.result == result
    assert ev.unknowns == expected_unknowns
    assert ev.coverage == out["coverage"]


def test_tuning_audit_without_unknowns_records_empty_list(monkeypatch):
    result = _fake_result(
        "all",
        [
            {"id": "a", "status": "ok"},
            {"id": "b", "status": "differs"},
            {"id": "c", "status": "info"},
        ],
    )
    monkeypatch.setattr(tuning, "audit", lambda category="all": result)
    app = App()
    out = tuning_tools._audit(app, "all")
    assert out["unknowns"] == []
    ev = app.session.get_evidence(out["evidence_id"])
    assert ev is not None
    assert ev.unknowns == []
    assert ev.coverage == {
        "checks_total": 3,
        "checks_readable": 3,
        "writes_performed": False,
    }


def test_backend_value_error_is_translated_to_invalid_argument(monkeypatch):
    def reject(*args: Any, **kwargs: Any) -> Any:
        raise ValueError("核心层拒绝该参数")

    monkeypatch.setattr(tuning, "catalog", reject)
    monkeypatch.setattr(tuning, "audit", reject)
    with pytest.raises(PeaError) as catalog_exc:
        tuning_tools._catalog("all")
    assert catalog_exc.value.code == INVALID_ARGUMENT
    assert catalog_exc.value.details["allowed"] == ["all", *tuning.CATEGORIES]

    app = App()
    with pytest.raises(PeaError) as audit_exc:
        tuning_tools._audit(app, "all")
    assert audit_exc.value.code == INVALID_ARGUMENT
    assert audit_exc.value.details["allowed"] == ["all", *tuning.CATEGORIES]
    assert app.session.list_evidence() == []

    out = safe(tuning_tools._audit, app, "all")
    assert out["ok"] is False
    assert out["code"] == "invalid_argument"
    assert app.session.list_evidence() == []


def test_unexpected_backend_error_is_internal_error_without_evidence(monkeypatch):
    def boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(tuning, "catalog", boom)
    monkeypatch.setattr(tuning, "audit", boom)
    out = safe(tuning_tools._catalog, "all")
    assert out["ok"] is False
    assert out["code"] == "internal_error"
    assert "RuntimeError: boom" in out["message"]

    app = App()
    out2 = safe(tuning_tools._audit, app, "all")
    assert out2["ok"] is False
    assert out2["code"] == "internal_error"
    assert "RuntimeError: boom" in out2["message"]
    assert app.session.list_evidence() == []


class _RecordingServer:
    """最小 MCP server 替身：捕获 register() 注册的处理函数与注解。"""

    def __init__(self) -> None:
        self.tools: dict[str, tuple[Any, Any]] = {}

    def tool(self, name: str, annotations: Any = None):
        def decorator(fn):
            self.tools[name] = (fn, annotations)
            return fn

        return decorator


def test_registered_handlers_use_safe_boundary_and_record_evidence(monkeypatch):
    server = _RecordingServer()
    app = App()
    tuning_tools.register(server, app)
    assert set(server.tools) == {"tuning_catalog", "tuning_audit"}
    catalog_fn, catalog_ann = server.tools["tuning_catalog"]
    audit_fn, audit_ann = server.tools["tuning_audit"]
    for ann in (catalog_ann, audit_ann):
        assert ann.read_only_hint is True
        assert ann.destructive_hint is False
        assert ann.idempotent_hint is True
        assert ann.open_world_hint is False

    # catalog 正常返回且不产生 Evidence。
    good_catalog = catalog_fn("visual")
    assert good_catalog["ok"] is True
    assert good_catalog["data"]["count"] == 3
    assert "evidence_id" not in good_catalog
    assert app.session.list_evidence() == []

    # 非法 category 经过注册的处理函数不裸抛，返回稳定 code。
    for fn in (catalog_fn, audit_fn):
        bad = fn("bogus")
        assert bad["ok"] is False
        assert bad["code"] == "invalid_argument"
        assert bad["allowed"] == ["all", *tuning.CATEGORIES]
    assert app.session.list_evidence() == []

    # 未预期异常也被 safe() 兜住，且不留半成品 Evidence。
    def boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("adapter down")

    monkeypatch.setattr(tuning, "catalog", boom)
    monkeypatch.setattr(tuning, "audit", boom)
    failed_catalog = catalog_fn("all")
    failed_audit = audit_fn("all")
    for failed in (failed_catalog, failed_audit):
        assert failed["ok"] is False
        assert failed["code"] == "internal_error"
        assert "RuntimeError: adapter down" in failed["message"]
    assert app.session.list_evidence() == []

    # 正常 audit 经注册的处理函数返回 evidence_id / coverage / unknowns。
    result = _fake_result(
        "services", [{"id": "lost", "status": "unknown", "unknown_reason": "读不到"}]
    )
    monkeypatch.setattr(tuning, "audit", lambda category="all": result)
    good_audit = audit_fn("services")
    assert good_audit["ok"] is True
    assert good_audit["evidence_id"].startswith("ev_")
    assert good_audit["coverage"] == {
        "checks_total": 1,
        "checks_readable": 0,
        "writes_performed": False,
    }
    assert good_audit["unknowns"] == [
        {"kind": "tuning_check_unreadable", "check": "lost", "why": "读不到"}
    ]
    ev = app.session.get_evidence(good_audit["evidence_id"])
    assert ev is not None
    assert ev.kind == "tuning.audit"
    assert ev.tool == "tuning_audit"
    assert ev.params == {"category": "services"}
    assert ev.result == result
    assert ev.unknowns == good_audit["unknowns"]
    assert ev.coverage == good_audit["coverage"]


@pytest.mark.parametrize(
    ("stdout", "expected_observed", "expected_scheme"),
    [
        (
            "Power Scheme GUID: 381B4222-F694-41F0-9685-FF5BB260DF2E  (Balanced)\r\n",
            {"guid": "381b4222-f694-41f0-9685-ff5bb260df2e", "scheme": "Balanced"},
            "Balanced",
        ),
        (
            "电源方案 GUID: 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c  （高性能）\r\n",
            {"guid": "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c", "scheme": "高性能"},
            "高性能",
        ),
    ],
)
def test_power_plan_probe_via_audit_is_info(
    monkeypatch, stdout, expected_observed, expected_scheme
):
    calls: list[tuple[list[str], float]] = []

    def fake_run(argv: list[str], timeout: float = 30.0) -> ToolResult:
        calls.append((list(argv), timeout))
        return ToolResult(argv=list(argv), returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(tuning, "_run", fake_run)
    app = App()
    out = tuning_tools._audit(app, "gaming")
    assert out["ok"] is True
    assert len(calls) == 1
    assert calls[0][0] == ["powercfg", "/getactivescheme"]
    checks = {c["id"]: c for c in out["data"]["checks"]}
    assert "startup_entries" not in checks
    plan = checks["power_plan"]
    assert plan["status"] == "info"
    assert plan["read_only"] is True
    assert plan["observed"] == expected_observed
    assert expected_scheme in plan["display"]
    assert expected_observed["guid"] in plan["display"]
    assert plan["advice"] is None
    assert "unknown_reason" not in plan
    assert "power_plan" not in {u["check"] for u in out["unknowns"]}
    ev = app.session.get_evidence(out["evidence_id"])
    assert ev is not None
    assert ev.result == out["data"]
    assert ev.unknowns == out["unknowns"]
    assert ev.coverage["checks_total"] == out["data"]["summary"]["total"]
    assert ev.coverage["checks_readable"] == sum(
        1 for c in out["data"]["checks"] if c["status"] in {"ok", "differs", "info"}
    )


def test_power_plan_probe_raw_output_falls_back_to_text(monkeypatch):
    raw = "当前电源计划：自定义（无 GUID）"
    monkeypatch.setattr(
        tuning,
        "_run",
        lambda argv, timeout=30.0: ToolResult(
            argv=list(argv), returncode=0, stdout=raw + "\n", stderr=""
        ),
    )
    out = tuning_tools._audit(App(), "gaming")
    plan = {c["id"]: c for c in out["data"]["checks"]}["power_plan"]
    assert plan["status"] == "info"
    assert plan["observed"] == {"raw": raw}
    assert plan["display"] == raw


def test_power_plan_probe_failure_is_unknown_and_listed_in_evidence(monkeypatch):
    monkeypatch.setattr(
        tuning,
        "_run",
        lambda argv, timeout=30.0: ToolResult(
            argv=list(argv), returncode=1, stdout="", stderr="拒绝访问"
        ),
    )
    app = App()
    out = tuning_tools._audit(app, "gaming")
    plan = {c["id"]: c for c in out["data"]["checks"]}["power_plan"]
    assert plan["status"] == "unknown"
    assert plan["observed"] == {}
    assert plan["advice"] is None
    assert plan["unknown_reason"] == "拒绝访问"
    expected_unknown = {"kind": "tuning_check_unreadable", "check": "power_plan", "why": "拒绝访问"}
    assert expected_unknown in out["unknowns"]
    ev = app.session.get_evidence(out["evidence_id"])
    assert ev is not None
    assert ev.unknowns == out["unknowns"]
    assert ev.coverage["checks_readable"] == sum(
        1 for c in out["data"]["checks"] if c["status"] in {"ok", "differs", "info"}
    )


def test_power_plan_probe_exception_is_unknown_and_listed_in_evidence(monkeypatch):
    def boom(argv: list[str], timeout: float = 30.0) -> ToolResult:
        raise RuntimeError("powercfg 崩了")

    monkeypatch.setattr(tuning, "_run", boom)
    app = App()
    out = tuning_tools._audit(app, "gaming")
    plan = {c["id"]: c for c in out["data"]["checks"]}["power_plan"]
    assert plan["status"] == "unknown"
    assert plan["observed"] == {}
    assert plan["advice"] is None
    assert plan["display"] == "无法运行 powercfg"
    assert "RuntimeError: powercfg 崩了" in plan["unknown_reason"]
    expected_unknown = {
        "kind": "tuning_check_unreadable",
        "check": "power_plan",
        "why": plan["unknown_reason"],
    }
    assert expected_unknown in out["unknowns"]
    ev = app.session.get_evidence(out["evidence_id"])
    assert ev is not None
    assert ev.unknowns == out["unknowns"]


def test_startup_entries_probe_via_audit_lists_run_keys_and_folders(monkeypatch):
    seen_keys: list[tuple[str, str]] = []

    def fake_enum_values(root: str, path: str) -> list[str]:
        seen_keys.append((root, path))
        if root == "HKCU":
            return ["OneDrive", "Steam"]
        if "WOW6432Node" in path:
            return ["LegacyStartup"]
        return ["SecurityHealth"]

    user_folder = r"C:\Users\demo\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup"
    common_folder = r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Startup"
    folder_files = {user_folder: ["clock.cmd"], common_folder: ["updater.lnk", "notes.txt"]}
    monkeypatch.setattr(tuning, "_enum_values", fake_enum_values)
    monkeypatch.setattr(tuning, "_startup_folders", lambda: (user_folder, common_folder))
    monkeypatch.setattr(
        tuning, "_startup_folder_files", lambda folder: folder_files.get(folder, [])
    )
    expected_names = [
        "HKCU\\Run: OneDrive",
        "HKCU\\Run: Steam",
        "HKLM\\Run: SecurityHealth",
        "HKLM\\WOW6432Node\\Run: LegacyStartup",
        "Startup 文件夹: clock.cmd",
        "Startup 文件夹: updater.lnk",
        "Startup 文件夹: notes.txt",
    ]
    app = App()
    out = tuning_tools._audit(app, "system")
    assert out["ok"] is True
    assert len(seen_keys) == len(tuning._RUN_KEYS) == 3
    assert {key[0] for key in seen_keys} == {"HKCU", "HKLM"}
    checks = {c["id"]: c for c in out["data"]["checks"]}
    assert set(checks) == {"background_apps", "startup_entries"}
    entries = checks["startup_entries"]
    assert entries["status"] == "info"
    assert entries["read_only"] is True
    assert entries["observed"] == {
        "count": len(expected_names),
        "names": expected_names,
        "truncated": False,
    }
    assert entries["display"] == f"{len(expected_names)} 项开机自启动"
    assert entries["advice"] is None
    assert "unknown_reason" not in entries
    assert "startup_entries" not in {u["check"] for u in out["unknowns"]}
    ev = app.session.get_evidence(out["evidence_id"])
    assert ev is not None
    assert ev.kind == "tuning.audit"
    assert ev.params == {"category": "system"}
    assert ev.result == out["data"]
    assert ev.unknowns == out["unknowns"]
    assert ev.coverage["checks_total"] == 2
    assert ev.coverage["checks_readable"] == sum(
        1 for c in out["data"]["checks"] if c["status"] in {"ok", "differs", "info"}
    )


def test_startup_entries_probe_truncates_at_fifty(monkeypatch):
    names = [f"App{i:02d}" for i in range(55)]
    monkeypatch.setattr(tuning, "_enum_values", lambda root, path: names if root == "HKCU" else [])
    monkeypatch.setattr(tuning, "_startup_folders", lambda: ())
    app = App()
    out = tuning_tools._audit(app, "system")
    entries = {c["id"]: c for c in out["data"]["checks"]}["startup_entries"]
    assert entries["status"] == "info"
    observed = entries["observed"]
    assert observed["count"] == 55
    assert observed["truncated"] is True
    assert len(observed["names"]) == 50
    assert observed["names"][0] == "HKCU\\Run: App00"
    assert observed["names"][-1] == "HKCU\\Run: App49"
    assert entries["display"] == "55 项开机自启动"
    ev = app.session.get_evidence(out["evidence_id"])
    assert ev is not None
    assert ev.result == out["data"]
    assert ev.coverage["checks_total"] == 2


def test_startup_entries_probe_exception_is_unknown_and_listed_in_evidence(monkeypatch):
    def boom(root: str, path: str) -> list[str]:
        raise RuntimeError("注册表枚举失败")

    monkeypatch.setattr(tuning, "_enum_values", boom)
    app = App()
    out = tuning_tools._audit(app, "system")
    entries = {c["id"]: c for c in out["data"]["checks"]}["startup_entries"]
    assert entries["status"] == "unknown"
    assert entries["advice"] is None
    assert entries["display"] == "探测失败"
    assert entries["unknown_reason"] == "RuntimeError: 注册表枚举失败"
    expected_unknown = {
        "kind": "tuning_check_unreadable",
        "check": "startup_entries",
        "why": "RuntimeError: 注册表枚举失败",
    }
    assert expected_unknown in out["unknowns"]
    ev = app.session.get_evidence(out["evidence_id"])
    assert ev is not None
    assert ev.unknowns == out["unknowns"]
    assert ev.coverage["checks_readable"] == sum(
        1 for c in out["data"]["checks"] if c["status"] in {"ok", "differs", "info"}
    )
