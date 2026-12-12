"""分析工具（纯读）：热点、调用树、帧时间。"""

from __future__ import annotations

from typing import Any

from mcp.types import ToolAnnotations

from pea import analysis, artifacts
from pea.analysis import collapse
from pea.app import App
from pea.errors import ARTIFACT_NOT_FOUND, INVALID_ARGUMENT, PeaError, not_implemented
from pea.mcp_tools._util import ok, safe

_READ = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)


def _resolve_artifact(app: App, artifact_id: str) -> str:
    if artifact_id:
        return artifact_id
    if app.session.artifacts:
        return app.session.artifacts[-1]
    on_disk = artifacts.list_artifacts(limit=1)
    if on_disk:
        return str(on_disk[0]["artifact_id"])
    raise PeaError(ARTIFACT_NOT_FOUND, "还没有任何 Artifact，请先 capture_cpu_profile")


def _load(app: App, artifact_id: str) -> tuple[str, collapse.StackSet]:
    aid = _resolve_artifact(app, artifact_id)
    text = artifacts.read_collapsed(aid)
    if text is None:
        meta = artifacts.read_meta(aid)
        if meta is None:
            raise PeaError(ARTIFACT_NOT_FOUND, f"找不到 Artifact {aid}")
        raise PeaError(
            ARTIFACT_NOT_FOUND,
            f"Artifact {aid}（{meta.get('toolkit')}）没有可解析的调用栈",
            hint="该次采集没有产出栈；原生目标请用 etw-capture 提权采集后 import_cpu_profile，"
            "托管目标改用 dotnet-trace / py-spy",
        )
    return aid, collapse.from_collapsed(text)


def _hotspots(app: App, artifact_id: str, top: int, group_by: str) -> dict[str, Any]:
    if group_by not in ("function", "module"):
        raise PeaError(INVALID_ARGUMENT, "group_by 只能是 function 或 module", got=group_by)
    if not 1 <= top <= 500:
        raise PeaError(INVALID_ARGUMENT, "top 必须在 1..500 之间")

    aid = _resolve_artifact(app, artifact_id)
    profile = artifacts.read_profile(aid) or {}
    topn = [
        row
        for row in ((profile.get("topn") or {}).get("exclusive") or [])
        # topN 里会混进 (Non-Activities)/Threads 这类伪帧与 0% 噪音，热点榜不该有它们
        if not collapse.is_pseudo(str(row["name"])) and float(row.get("exclusive_pct") or 0) > 0
    ]

    if topn:
        # .NET：topN 是真实采样占比，优先于 speedscope 的粗粒度区间
        if group_by == "module":
            agg: dict[str, float] = {}
            incl: dict[str, float] = {}
            for row in topn:
                key = collapse.module_of(str(row["name"]))
                agg[key] = agg.get(key, 0.0) + float(row["exclusive_pct"])
                incl[key] = incl.get(key, 0.0) + float(row["inclusive_pct"])
            items = [
                {"name": k, "self_pct": round(v, 2), "total_pct": round(incl.get(k, 0.0), 2)}
                for k, v in sorted(agg.items(), key=lambda kv: kv[1], reverse=True)
            ]
        else:
            items = [
                {
                    "name": row["name"],
                    "self_pct": row["exclusive_pct"],
                    "total_pct": row["inclusive_pct"],
                }
                for row in topn
            ]
        result: dict[str, Any] = {
            "unit": "%",
            "source": "dotnet-trace topN（真实采样占比）",
            "group_by": group_by,
            "items": items[:top],
        }
        stacks = None
    else:
        stacks = _load(app, aid)[1]
        result = collapse.hotspots(stacks, top=top, group_by=group_by)

    evidence = app.record(
        "cpu.hotspots",
        "hotspots",
        params={"artifact_id": aid, "top": top, "group_by": group_by},
        result=result,
        artifact_id=aid,
        coverage={"unit": result["unit"], "stacks": stacks.count if stacks else None},
    )
    return ok(result, evidence, artifact_id=aid)


def _call_tree(app: App, artifact_id: str, focus: str, depth: int) -> dict[str, Any]:
    if not 1 <= depth <= 20:
        raise PeaError(INVALID_ARGUMENT, "depth 必须在 1..20 之间")
    aid, stacks = _load(app, artifact_id)
    result = collapse.call_tree(stacks, focus=focus, depth=depth)
    evidence = app.record(
        "cpu.call_tree",
        "call_tree",
        params={"artifact_id": aid, "focus": focus, "depth": depth},
        result=result,
        artifact_id=aid,
        coverage={"stacks": stacks.count, "unit": stacks.unit},
    )
    return ok(result, evidence, artifact_id=aid)


def _hotspot_items(aid: str) -> list[dict[str, Any]]:
    """从 Artifact 取出可用于对比的热点占比列表。"""
    profile = artifacts.read_profile(aid) or {}
    topn = (profile.get("topn") or {}).get("exclusive") or []
    if topn:
        return [
            {"name": row["name"], "self_pct": float(row["exclusive_pct"])}
            for row in topn
            if not collapse.is_pseudo(str(row["name"]))
        ]
    text = artifacts.read_collapsed(aid)
    if text is None:
        raise PeaError(ARTIFACT_NOT_FOUND, f"Artifact {aid} 没有可对比的热点数据")
    return collapse.hotspots(collapse.from_collapsed(text), top=50)["items"]


def _compare(app: App, baseline: str, candidate: str) -> dict[str, Any]:
    if not baseline or not candidate:
        raise PeaError(INVALID_ARGUMENT, "baseline 与 candidate 都必填")

    mode = ""
    unknowns: list[dict[str, Any]] = []
    result: dict[str, Any] | None = None

    # 先按「两场游戏会话」尝试
    try:
        base_out = analysis.game.require_session(baseline, None)
        cand_out = analysis.game.require_session(candidate, None)
    except PeaError as frames_error:
        # 再退回「两个 CPU profile」
        try:
            base_items = _hotspot_items(baseline)
            cand_items = _hotspot_items(candidate)
        except PeaError:
            raise PeaError(
                INVALID_ARGUMENT,
                f"无法把 {baseline} / {candidate} 解析成可对比的测量",
                frames_error=frames_error.code,
                hint="传 GamePP 会话 id，或已采集的 Artifact id",
            ) from frames_error
        result = analysis.compare.hotspots(base_items, cand_items)
        mode = "hotspots"
    else:
        result = analysis.compare.frames(base_out["stats"], cand_out["stats"])
        base_game = (base_out["stats"].get("session") or {}).get("game")
        cand_game = (cand_out["stats"].get("session") or {}).get("game")
        if base_game != cand_game:
            unknowns.append(
                {
                    "kind": "different_games",
                    "what": f"{base_game} vs {cand_game}",
                    "why": "两场不是同一个游戏，数字差异不能当作回归",
                }
            )
        mode = "frames"

    result["baseline"] = baseline
    result["candidate"] = candidate
    evidence = app.record(
        "compare.result",
        "compare_profiles",
        params={"baseline": baseline, "candidate": candidate},
        result=result,
        coverage={"mode": mode},
        unknowns=unknowns,
    )
    return ok(result, evidence)


def _frames(app: App, artifact_id: str) -> dict[str, Any]:
    """帧时间统计：优先用绑定的 game_session 目标。"""
    target = app.session.require_target()
    if target.kind != "game_session":
        raise not_implemented(
            "frames_summary 目前只支持 game_session 目标（CPU 采样的帧数据在后续里程碑）",
            "后续里程碑",
        )
    outcome = analysis.game.require_session(None, target)
    evidence = app.record(
        "frames.stats",
        "frames_summary",
        params={"artifact_id": artifact_id or None},
        result={"stats": outcome["stats"], "series": outcome["series"]},
        coverage=outcome["coverage"],
        unknowns=outcome["unknowns"],
    )
    return ok({"stats": outcome["stats"], "series": outcome["series"]}, evidence)


def register(server, app: App) -> None:
    @server.tool(name="hotspots", annotations=_READ)
    def hotspots(
        artifact_id: str = "", top: int = 20, group_by: str = "function"
    ) -> dict[str, Any]:
        """按函数或模块聚合 CPU 采样热点（self 与 total 双口径）。

        Args:
            artifact_id: 省略则用当前会话最近一次采集
            top: 返回前 N 项
            group_by: function | module
        """
        return safe(_hotspots, app, artifact_id, top, group_by)

    @server.tool(name="call_tree", annotations=_READ)
    def call_tree(artifact_id: str = "", focus: str = "", depth: int = 3) -> dict[str, Any]:
        """从指定函数往下展开调用树。

        Args:
            artifact_id: 省略则用当前会话最近一次采集
            focus: 起始函数名（省略=根）
            depth: 展开深度
        """
        return safe(_call_tree, app, artifact_id, focus, depth)

    @server.tool(name="frames_summary", annotations=_READ)
    def frames_summary(artifact_id: str = "") -> dict[str, Any]:
        """帧时间统计：avg / 1% low / 0.1% low / 卡顿帧列表。

        Args:
            artifact_id: 省略则用当前绑定目标的数据
        """
        return safe(_frames, app, artifact_id)

    @server.tool(name="compare_profiles", annotations=_READ)
    def compare_profiles(baseline: str, candidate: str) -> dict[str, Any]:
        """对比两次测量（基准 vs 候选），报告差值而不是原因。

        两个 id 可以是 GamePP 会话 id（对比帧时间分布），也可以是 Artifact id
        （对比热点迁移）。自动判断，两者必须同类。

        Args:
            baseline: 基准（旧）
            candidate: 候选（新）
        """
        return safe(_compare, app, baseline, candidate)
