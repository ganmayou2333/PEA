"""工具装配：把各领域工具注册到一个 MCPServer 上。"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from pea import __version__
from pea.app import App
from pea.mcp_tools import (
    analysis,
    capture,
    evidence_tools,
    export,
    history,
    maintenance,
    targets,
    tuning,
    verdict,
    workflow,
)

_MODULES = (
    targets,
    capture,
    analysis,
    history,
    verdict,
    evidence_tools,
    export,
    workflow,
    maintenance,
    tuning,
)

INSTRUCTIONS = """PEA 是 Windows 性能分析服务器。工作方式：

1. 先 open_target 绑定一个目标（一个会话只能有一个），它会告诉你哪些能力可用、缺什么。
2. 采集用 capture_*，分析用 hotspots / call_tree / frames_summary，历史用 machine_history / game_sessions。
3. 判定用 diagnose：它只返回引用了证据 ID 的结论；证据不足时会列出缺哪些证据，不要臆测。
4. 不确定流程时用 workflow_list / workflow_render 取推荐步骤。
5. 结束时必须 close_target，它会报告有没有残留资源。

原生进程要函数级热点，先提权采集 ETL（scripts/etw_capture.ps1 或 pea etw-capture），
再用 import_cpu_profile 解析；没有栈时会退回逐进程 CPU 占比，并明确写在 unknowns 里。

系统调优用 tuning_catalog / tuning_audit：只读检查（注册表/电源计划/启动项）并给建议，
PEA 不会改任何设置；ok / differs / unknown / info 四态，读不到就是 unknown。

硬约束：不做破坏性操作（不杀进程、不挂起、不改优先级、不注入、不改注册表）；
不自己解析 .etl；证据不足就说证据不足。
"""


def build_server() -> MCPServer:
    server = MCPServer(
        name="pea",
        title="PEA — Performance Engineering Assistant",
        version=__version__,
        instructions=INSTRUCTIONS,
    )
    app = App()
    for module in _MODULES:
        module.register(server, app)
    return server
