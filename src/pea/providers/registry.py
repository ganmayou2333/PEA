"""按 Target 类型路由到 Provider，并给出能力表。"""

from __future__ import annotations

from pea.providers.base import Capability
from pea.targets.base import Target
from pea.toolkits import detect


def probe(target: Target) -> list[Capability]:
    kind = target.kind
    tools = detect.toolkit_status()
    up = detect.upstream_status()

    def cap(name: str, provider: str, tool_key: str | None = None, note: str = "") -> Capability:
        if tool_key is None:
            return Capability(name=name, provider=provider, available=True)
        status = tools.get(tool_key) or up.get(tool_key)
        if status is None:
            return Capability(name=name, provider=provider, available=False, reason="未配置")
        return Capability(
            name=name,
            provider=provider,
            available=bool(status.get("available")),
            requires=[status.get("path") or tool_key],
            reason=None if status.get("available") else (status.get("reason") or note or "不可用"),
        )

    if kind == "live_process":
        caps = [
            cap("process_metrics", "PsutilProvider"),
            cap("cpu_profile_etw", "EtwProvider", "wpr"),
            cap("cpu_profile_dotnet", "DotnetProvider", "dotnet-trace"),
            cap("cpu_profile_python", "PySpyProvider", "py-spy"),
        ]
        caps.append(
            Capability(
                name="cpu_profile",
                provider="Router",
                available=True,
                requires=[],
                reason="里程碑 3 接通采集链路",
            )
        )
        return caps

    if kind == "machine":
        return [
            cap("machine_metrics", "PsutilProvider"),
            cap("machine_history", "ArgusProvider", "argus"),
            cap("hardware_sensors", "AsusProvider", "asus"),
            cap("gpu_state", "NvidiaProvider", "nvidia-app"),
        ]

    if kind == "artifact_file":
        return [
            cap("artifact_inspect", "ArtifactProvider"),
            cap("parse_etw", "EtwProvider", "wpaexporter"),
            cap("parse_dotnet", "DotnetProvider", "dotnet-trace"),
        ]

    if kind == "game_session":
        return [
            cap("gamepp_library", "GameppProvider", "gamepp"),
            Capability(
                name="session_stats",
                provider="GameppProvider",
                available=False,
                requires=[],
                reason="里程碑 2 实现",
            ),
        ]

    return []
