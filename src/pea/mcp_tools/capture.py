"""采集工具：CPU 采样剖析。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.types import ToolAnnotations

from pea import artifacts
from pea.analysis import collapse
from pea.app import App
from pea.errors import INVALID_ARGUMENT, PROVIDER_UNSUPPORTED, TARGET_NOT_FOUND, PeaError
from pea.mcp_tools._util import ok, safe
from pea.providers import sampling

_COLLECT = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
)


def _cpu(app: App, seconds: int, source: str, symbols: str) -> dict[str, Any]:
    target = app.session.require_target()
    if target.kind != "live_process":
        raise PeaError(
            PROVIDER_UNSUPPORTED,
            "capture_cpu_profile 只支持 live_process 目标",
            target_kind=target.kind,
        )
    if not 1 <= seconds <= 300:
        raise PeaError(INVALID_ARGUMENT, "seconds 必须在 1..300 之间", got=seconds)

    pid = int(getattr(target, "pid", 0))
    workdir = app.workdir / f"capture-{artifacts.now_iso().replace(':', '')}"
    outcome = sampling.capture(pid, seconds, workdir, source)

    started = artifacts.now_iso()
    artifact_id = artifacts.new_artifact_id(
        target.fingerprint(), outcome.toolkit, {"seconds": seconds, "source": source}
    )

    stack_total = outcome.stackset.total if outcome.stackset else 0
    profile = {
        "artifact_id": artifact_id,
        "toolkit": outcome.toolkit,
        "seconds": seconds,
        "symbols": symbols,
        "unit": outcome.stackset.unit if outcome.stackset else None,
        "stacks": outcome.stackset.count if outcome.stackset else 0,
        "total_weight": round(stack_total, 2),
        "coverage": outcome.coverage,
        "notes": outcome.notes,
        "topn": outcome.topn,
    }
    meta = artifacts.ArtifactMeta(
        artifact_id=artifact_id,
        kind="cpu_profile",
        target_fingerprint=target.fingerprint(),
        toolkit=outcome.toolkit,
        params={"seconds": seconds, "source": source, "symbols": symbols},
        started_at=started,
        finished_at=artifacts.now_iso(),
        notes=outcome.notes,
        unknowns=outcome.unknowns,
    )
    locked = app.session.track("artifact", str(workdir), "采样临时目录")
    try:
        artifacts.write(
            meta,
            raw=outcome.raw_path,
            collapsed=outcome.stackset.to_collapsed() if outcome.stackset else None,
            profile=profile,
        )
    finally:
        app.session.untrack(locked.id)
    app.session.artifacts.append(artifact_id)

    evidence = app.record(
        "cpu.profile" if outcome.stackset else "cpu.capture",
        "capture_cpu_profile",
        params={"seconds": seconds, "source": source, "pid": pid},
        result={"artifact_id": artifact_id, "toolkit": outcome.toolkit, "profile": profile},
        artifact_id=artifact_id,
        coverage=outcome.coverage,
        unknowns=outcome.unknowns
        + ([] if stack_total else [{"kind": "no_stacks", "what": "没有解析出调用栈"}]),
    )

    payload: dict[str, Any] = {
        "artifact_id": artifact_id,
        "toolkit": outcome.toolkit,
        "seconds": seconds,
        "profile": profile,
    }
    if outcome.stackset is not None and stack_total:
        payload["top"] = collapse.hotspots(outcome.stackset, top=5)["items"]
    return ok(payload, evidence)


def _import_etl(app: App, path: str, seconds: int) -> dict[str, Any]:
    """把已存在的 ETL 导成 CPU 剖析（不需要提权，也不需要绑定目标）。"""
    etl = Path(path)
    if not str(path).strip():
        raise PeaError(INVALID_ARGUMENT, "path 必填：指向一个 .etl 文件")
    if not etl.exists() or etl.suffix.lower() != ".etl":
        raise PeaError(TARGET_NOT_FOUND, f"找不到 ETL 文件：{path}")

    workdir = app.workdir / f"import-{artifacts.now_iso().replace(':', '')}"
    outcome = sampling.export_etl(etl, workdir, seconds)

    target_fp = "etl:" + str(etl.resolve())
    started = artifacts.now_iso()
    artifact_id = artifacts.new_artifact_id(target_fp, outcome.toolkit, {"path": str(etl)})
    stack_total = outcome.stackset.total if outcome.stackset else 0
    profile = {
        "artifact_id": artifact_id,
        "toolkit": outcome.toolkit,
        "seconds": seconds,
        "source_etl": str(etl),
        "unit": outcome.stackset.unit if outcome.stackset else None,
        "stacks": outcome.stackset.count if outcome.stackset else 0,
        "total_weight": round(stack_total, 2),
        "coverage": outcome.coverage,
        "notes": outcome.notes,
    }
    meta = artifacts.ArtifactMeta(
        artifact_id=artifact_id,
        kind="cpu_profile",
        target_fingerprint=target_fp,
        toolkit=outcome.toolkit,
        params={"path": str(etl), "seconds": seconds},
        started_at=started,
        finished_at=artifacts.now_iso(),
        notes=outcome.notes,
        unknowns=outcome.unknowns,
    )
    locked = app.session.track("artifact", str(workdir), "ETL 导入临时目录")
    try:
        artifacts.write(
            meta,
            raw=outcome.raw_path,
            collapsed=outcome.stackset.to_collapsed() if outcome.stackset else None,
            profile=profile,
        )
    finally:
        app.session.untrack(locked.id)
    app.session.artifacts.append(artifact_id)

    evidence = app.record(
        "cpu.profile" if outcome.stackset else "cpu.capture",
        "import_cpu_profile",
        params={"path": str(etl), "seconds": seconds},
        result={"artifact_id": artifact_id, "toolkit": outcome.toolkit, "profile": profile},
        artifact_id=artifact_id,
        coverage=outcome.coverage,
        unknowns=outcome.unknowns,
    )
    payload: dict[str, Any] = {
        "artifact_id": artifact_id,
        "toolkit": outcome.toolkit,
        "level": outcome.coverage.get("level"),
        "profile": profile,
    }
    if outcome.stackset is not None and stack_total:
        payload["top"] = collapse.hotspots(outcome.stackset, top=5)["items"]
    return ok(payload, evidence)


def register(server, app: App) -> None:
    @server.tool(name="capture_cpu_profile", annotations=_COLLECT)
    def capture_cpu_profile(
        seconds: int = 30, source: str = "auto", symbols: str = "local"
    ) -> dict[str, Any]:
        """对当前目标做一次 CPU 采样剖析，产出 Artifact 与一条 Evidence。

        Args:
            seconds: 采样时长，默认 30，上限 300
            source: auto | dotnet | pyspy | etw（auto 按运行时选择）
            symbols: local（仅本地 PDB）| none（不解析符号）
        """
        return safe(_cpu, app, seconds, source, symbols)

    @server.tool(name="import_cpu_profile", annotations=_COLLECT)
    def import_cpu_profile(path: str, seconds: int = 0) -> dict[str, Any]:
        """导入一个已采集的 .etl（提权采集的产物），导出 CSV 并产出 CPU 剖析。

        不需要管理员权限：wpr 采集需要提权，导出与解析不需要。
        有调用栈时给函数级热点；没有时退回逐进程 CPU 占比，并在 unknowns 里说明。

        Args:
            path: .etl 文件的绝对路径
            seconds: 采集时长（来自辅助脚本，可省略；仅用于元数据）
        """
        return safe(_import_etl, app, path, seconds)
