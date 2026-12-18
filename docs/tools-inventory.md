# PEA 工具清单

> **自动生成，不要手改。** 重新生成：
>
> ```
> python scripts/gen_tools_doc.py
> ```
>
> 版本：`pea 0.2.0.dev0`　工具数：**22**　来源：`build_server().list_tools()`（代码里实际注册的定义，不是文档手写）

签名一栏由 `input_schema` 反推：无默认值=必填，有默认值=可选。
「标注」来自 MCP `ToolAnnotations`，客户端可据此决定是否提示用户。

## 总览

| 类别 | 数量 | 工具 |
|---|---|---|
| 目标与会话 | 3 | `open_target`、`target_info`、`close_target` |
| 采集 | 2 | `capture_cpu_profile`、`import_cpu_profile` |
| 分析 | 4 | `hotspots`、`call_tree`、`frames_summary`、`compare_profiles` |
| 历史 | 3 | `machine_history`、`game_sessions`、`game_session_stats` |
| 判定 | 2 | `diagnose`、`rules_list` |
| 证据追溯 | 2 | `list_evidence`、`read_evidence` |
| 产物 | 1 | `export_report` |
| 剧本 | 2 | `workflow_list`、`workflow_render` |
| 维护 | 1 | `doctor` |
| 系统调优 | 2 | `tuning_catalog`、`tuning_audit` |

## 目标与会话

| 工具 | 签名 | 作用 | 标注 |
|---|---|---|---|
| `open_target` | `(kind, spec="", launch=false)` | 绑定一个分析目标（一个会话只能绑定一个）。 | 会改状态 |
| `target_info` | `()` | 当前绑定目标的详情、能力表、已有证据与产物。 | 只读 |
| `close_target` | `()` | 关闭当前会话：释放全部资源并上报残留。 | 会改状态 |

## 采集

| 工具 | 签名 | 作用 | 标注 |
|---|---|---|---|
| `capture_cpu_profile` | `(seconds=30, source="auto", symbols="local")` | 对当前目标做一次 CPU 采样剖析，产出 Artifact 与一条 Evidence。 | 会改状态 |
| `import_cpu_profile` | `(path, seconds=0)` | 导入一个已采集的 .etl（提权采集的产物），导出 CSV 并产出 CPU 剖析。 不需要管理员权限：wpr 采集需要提权，导出与解析不需要。 有调用栈时给函数级热点；没有时退回逐进程 CPU 占比，并在 unknowns 里说明。 | 会改状态 |

## 分析

| 工具 | 签名 | 作用 | 标注 |
|---|---|---|---|
| `hotspots` | `(artifact_id="", top=20, group_by="function")` | 按函数或模块聚合 CPU 采样热点（self 与 total 双口径）。 | 只读 |
| `call_tree` | `(artifact_id="", focus="", depth=3)` | 从指定函数往下展开调用树。 | 只读 |
| `frames_summary` | `(artifact_id="")` | 帧时间统计：avg / 1% low / 0.1% low / 卡顿帧列表。 | 只读 |
| `compare_profiles` | `(baseline, candidate)` | 对比两次测量（基准 vs 候选），报告差值而不是原因。 两个 id 可以是 GamePP 会话 id（对比帧时间分布），也可以是 Artifact id （对比热点迁移）。自动判断，两者必须同类。 | 只读 |

## 历史

| 工具 | 签名 | 作用 | 标注 |
|---|---|---|---|
| `machine_history` | `(since="", until="", metric="", top=10)` | 查询本机历史指标（数据来自 argus）。 | 只读 |
| `game_sessions` | `(limit=20)` | 列出 GamePP 记录的历史游戏会话。 | 只读 |
| `game_session_stats` | `(session_id="")` | 单场游戏的帧时间与硬件统计（avg / 1% low / 0.1% low / 卡顿帧）。 | 只读 |

## 判定

| 工具 | 签名 | 作用 | 标注 |
|---|---|---|---|
| `diagnose` | `(aspect="auto")` | 在当前目标与已有证据上跑判定规则。 每条判定都引用证据 ID；缺证据的规则会出现在 skipped 里并说明缺什么。 三态结果：verdicts（有结论）/ skipped（缺证据）/ inconclusive（跑了但没结论）。 | 只读 |
| `rules_list` | `()` | 列出全部判定规则及其所需证据。 | 只读 |

## 证据追溯

| 工具 | 签名 | 作用 | 标注 |
|---|---|---|---|
| `list_evidence` | `(kind="", limit=50, cursor="")` | 分页列出当前会话的 Evidence（不返回完整结果，只有摘要）。 | 只读 |
| `read_evidence` | `(evidence_id)` | 读取一条 Evidence 的完整内容（参数、结果、覆盖、未知项）。 | 只读 |

## 产物

| 工具 | 签名 | 作用 | 标注 |
|---|---|---|---|
| `export_report` | `(format="html", include_verdicts=true)` | 把当前会话的证据与判定导出成报告文件。 | 会改状态 |

## 剧本

| 工具 | 签名 | 作用 | 标注 |
|---|---|---|---|
| `workflow_list` | `()` | 列出可用的引导剧本（每种性能问题该按什么顺序调哪些工具）。 | 只读 |
| `workflow_render` | `(id)` | 渲染一个剧本：适用场景 + 有序步骤 + 每步该调哪个工具。 | 只读 |

## 维护

| 工具 | 签名 | 作用 | 标注 |
|---|---|---|---|
| `doctor` | `(fix=false)` | 检查运行环境：外部工具、上游服务、ETW 遗留会话、目录可写性。 | 只读 |

## 系统调优

| 工具 | 签名 | 作用 | 标注 |
|---|---|---|---|
| `tuning_catalog` | `(category="all")` | 列出 PEA 内置的系统调优检查项、出处与建议（只读，不含实时读数）。 每个检查项来自「预选开源项目」的 tweak 知识（Win11Debloat / winutil / Sophia-Script / GamingPCSetup 等）。PEA 只给建议，不会改注册表或服务。 | 只读 |
| `tuning_audit` | `(category="all")` | 只读审计当前 Windows 的调优状态并给建议（不修改任何设置）。 逐项状态：ok（已符合建议）/ differs（与建议不同，附文字建议）/ unknown（读不到，不下结论）/ info（仅报告，不判对错）。 每次调用产生一条 tuning.audit Evidence，可引用与追溯。 | 只读 |
