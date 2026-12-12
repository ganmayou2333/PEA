# PEA 工具面（v0.1）

约定：

- 工具名不加前缀，MCP server 名 `pea` 即命名空间（与 REA 的 `open_binary` 一致）。
- 每个工具返回 `{ ok, code?, data, evidence_id?, coverage?, unknowns[] }`；失败用 `code`（见 `design.md` §4），不用异常文本。
- 大数据一律「摘要 + Evidence ID + 分页游标」，绝不整块返回。
- 阶段列：`v0.1` 必做；`v0.2` 之后。

## 1. 目标与会话

| 工具 | 签名 | 说明 | 阶段 |
|---|---|---|---|
| `open_target` | `(kind, spec, launch?)` | 绑定唯一目标。`kind` ∈ `live_process`/`artifact_file`/`machine`/`game_session`。返回能力探测结果（哪些 Provider 可用、缺什么 Toolkit）。`launch` 仅对 `live_process` 有效。 | v0.1 |
| `target_info` | `()` | 当前目标、Provider、已产生的 Artifact 与 Evidence 一览。 | v0.1 |
| `close_target` | `()` | 逐项释放资源并验证；返回 `released[]` 与 `leaked[]`。 | v0.1 |

## 2. 采集（改系统状态，可回收）

| 工具 | 签名 | 说明 | 阶段 |
|---|---|---|---|
| `capture_cpu_profile` | `(seconds=30, source="auto", symbols="local")` | 按目标运行时路由：.NET→dotnet-trace，Python→py-spy，原生→wpr+wpaexporter。产出 Artifact。 | v0.1 |
| `import_cpu_profile` | `(path, seconds=0)` | 导入已采集的 `.etl`（提权采集的产物）：wpaexporter 导 CSV → 折叠。**不需要管理员**；有栈给函数级热点，没有则退回逐进程 CPU 占比并写入 unknowns。 | 2026-12-12 |
| `capture_threads` | `(seconds=15)` | ETW 线程状态/等待/上下文切换。 | v0.2 |
| `capture_memory` | `(seconds=30)` | 托管堆（GC 事件）或原生分配。 | v0.2 |
| `capture_startup` | `(cmdline, workdir?, env?)` | 先备采集再拉起进程，抓启动阶段。要求目标支持 launch。 | v0.2 |
| `capture_frames` | `(seconds=30)` | 实时帧时间（PresentMon）。GamePP 历史走 `game_session` 目标，不用本工具。 | v0.2 |

## 3. 分析（纯读，不产生新采集）

| 工具 | 签名 | 说明 | 阶段 |
|---|---|---|---|
| `hotspots` | `(artifact_id?, top=20, group_by="function")` | 按函数/模块聚合并排序。 | v0.1 |
| `call_tree` | `(artifact_id?, focus?, depth=3)` | 从某帧往下展开调用树。 | v0.1 |
| `thread_states` | `(artifact_id?)` | 线程状态时间线、阻塞占比。 | v0.2 |
| `gc_summary` | `(artifact_id?)` | GC 次数/暂停时间/代际。 | v0.2 |
| `startup_breakdown` | `(artifact_id?)` | 启动阶段时间分解。 | v0.2 |
| `frames_summary` | `(artifact_id?)` | avg / 1% low / 0.1% low / 帧时间分布 / 卡顿帧列表。 | v0.1 |

## 4. 历史（走 argus 与 GamePP）

| 工具 | 签名 | 说明 | 阶段 |
|---|---|---|---|
| `machine_history` | `(from?, to?, metric?, top=10)` | 透传 argus 历史，附 Evidence。 | v0.1 |
| `game_sessions` | `(limit=20)` | GamePP 历史会话列表（游戏、开始时间、时长、采样数）。 | v0.1 |
| `game_session_stats` | `(session_id?)` | 单场统计（省略=最近一场）。 | v0.1 |

## 5. 基准与回归 ✅

| 工具 | 签名 | 说明 | 阶段 |
|---|---|---|---|
| `compare_profiles` | `(baseline, candidate)` | 对比两次测量：GamePP 会话 id → 帧时间分布位移；Artifact id → 热点迁移。自动判断模式，两者必须同类。只报差值不解释原因。 | ✅ v0.1 |

## 6. 判定

| 工具 | 签名 | 说明 | 阶段 |
|---|---|---|---|
| `diagnose` | `(artifact_ids?, aspect="auto")` | 跑 Rule，返回三类结果：`verdicts`（引用证据 ID）、`skipped`（缺哪些证据）、`inconclusive`（跑了但条件不成立／时间窗不重叠，不下结论）。 | v0.1 |
| `rules_list` | `()` | 列出全部 Rule 及其所需 Evidence。 | v0.1 |

## 7. 证据追溯

| 工具 | 签名 | 说明 | 阶段 |
|---|---|---|---|
| `list_evidence` | `(artifact_id?, kind?, limit=50, cursor?)` | 分页列出 Evidence。 | v0.1 |
| `read_evidence` | `(evidence_id)` | 读单条 Evidence 的完整内容。 | v0.1 |

## 8. 产物

| 工具 | 签名 | 说明 | 阶段 |
|---|---|---|---|
| `export_report` | `(format="html", artifact_ids?, include_verdicts=true)` | 生成自包含 HTML/Markdown，含图与 Evidence 引用。 | v0.1 |
| `export_profile` | `(artifact_id, format="speedscope")` | 导出 speedscope / chrome-trace / collapsed stacks。 | v0.2 |

## 9. 剧本（只给建议，不做分析）

| 工具 | 签名 | 说明 | 阶段 |
|---|---|---|---|
| `workflow_list` | `()` | 列出可用剧本。 | v0.1 |
| `workflow_render` | `(id)` | 渲染一个剧本：目标、有序步骤、每步该调哪个工具、判断分支。 | v0.1 |

初版剧本：`stutter`（游戏卡顿）、`startup`（启动慢）、`leak`（内存/句柄泄漏）、`regression`（改版后变慢）。

## 10. 维护

| 工具 | 签名 | 说明 | 阶段 |
|---|---|---|---|
| `doctor` | `(fix=false)` | 检查 Toolkit 可用性、遗留 ETW 会话、孤儿进程、损坏 Artifact。`fix` 默认 false。 | v0.1 |

## 11. 工具清单（20 个）

**实现状态（2026-12-12）**：20 个工具全部实现。里程碑 2 完成 GamePP 读取，里程碑 3 完成 CPU 采样
（.NET 实测通过；Python 受 py-spy 版本限制；原生 ETW 需管理员权限），里程碑 4 完成 argus 上游客户端
（`machine_history` 惰性启动 `argus.exe --mcp`，退出时由 atexit 收尾，无孤儿进程）。
里程碑 7 补上 ETW 提权采集链路（`pea etw-capture` / `scripts/etw_capture.ps1`）与三条环境归因规则。


```
open_target  target_info  close_target
capture_cpu_profile
import_cpu_profile
hotspots  call_tree  frames_summary
machine_history  game_sessions  game_session_stats
diagnose  rules_list
list_evidence  read_evidence
export_report
workflow_list  workflow_render
doctor
```

## 12. 典型调用序列

```
story: 昨天某游戏那局卡

game_sessions(limit=30)                         → 找到那场 session_id
open_target("game_session", session_id)         → 读 GamePP SQLite
game_session_stats()                            → 1% low / 卡顿帧分布
capture_frames? 不适用（历史）
machine_history(from=该场开始, to=该场结束)      → argus 侧当时整机状态
diagnose()                                      → 判定（证据不足时明说缺什么）
export_report("html")                           → 带证据 ID 的报告
close_target()
```

```
story: 原生进程/游戏进程要函数级热点

scripts\etw_capture.ps1 -Seconds 30      → 自己弹 UAC，wpr 采集成 .etl
import_cpu_profile(path="…\\pea-….etl")  → 导出 CSV 并折叠（无管理员）
hotspots()                               → 有栈=函数级；无栈=逐进程占比（unknowns 里写明）
close_target()
```
