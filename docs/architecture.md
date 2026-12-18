# PEA 架构

## 1. 分层

```
┌──────────────────────────────────────────────────────────────┐
│ MCP 层（stdio）                                                │
│   工具：open_target / close_target / capture_* / hotspots /    │
│         diagnose / export_report / workflow_*                 │
└───────────────┬──────────────────────────────────────────────┘
                │ 全部工具只依赖下面三个核心对象
┌───────────────▼──────────────────────────────────────────────┐
│ 会话层  Session                                                  │
│   Target（唯一）· 资源账本 · Evidence 仓库 · Artifact 绑定       │
└───────────────┬──────────────────────────────────────────────┘
                │
┌───────────────▼──────────────────────────────────────────────┐
│ Provider 层（按 Target 类型路由）                                │
│   LiveProcessProvider · ArtifactProvider · MachineProvider      │
│   GameSessionProvider                                           │
│   每个 Provider 负责：能力探测 → 采集/解析 → Profile              │
└───────────────┬──────────────────────────────────────────────┘
                │
┌───────────────▼──────────────────────────────────────────────┐
│ Toolkit 层（外部进程，PEA 不解析二进制格式）                      │
│   wpr / wpaexporter · PresentMon · dotnet-trace · PerfView      │
│   py-spy · procdump                                             │
├──────────────────────────────────────────────────────────────┤
│ 上游服务层（本机已存在；PEA 作为 MCP 客户端连接）                  │
│   argus(stdio) · asus(stdio)                              │
│   nvidia-app(streamable-http :13508)                            │
│   GamePP（不走 MCP，直读 SQLite）                                │
└──────────────────────────────────────────────────────────────┘
```

## 2. 数据流

```
capture_cpu_profile(seconds=30)
  → Provider 选择采样参数
  → 启动 wpr 会话（登记到资源账本）
  → 等待
  → 停止 wpr 会话，产出 .etl
  → 调 wpaexporter 转 CSV（不自己读 .etl）
  → 解析 CSV → Profile（热点、调用栈折叠）
  → 写 Artifact（原始 .etl + .csv + profile.json + meta.json）
  → 产生 Evidence（一条，含 Coverage 与 Unknown）
  → 释放资源，从账本移除
  → 返回 Evidence ID + 摘要 + 分页入口
```

关键点：**返回给 LLM 的永远不是 200 MB 的 CSV**。每个工具都返回「摘要 + Evidence ID + 分页游标」。

## 3. 目录结构

```
pea/
├── GLOSSARY.md
├── pyproject.toml
├── README.md
├── THIRD_PARTY_NOTICES.md
├── docs/
│   ├── design.md
│   ├── architecture.md
│   ├── tools.md
│   ├── licensing.md
│   ├── third-party-inventory.md
│   ├── tuning-oss-candidates.md  调优预选/排除清单
│   └── adr/
├── src/pea/
│   ├── __main__.py            命令行入口（pea mcp / pea doctor / pea selftest）
│   ├── server.py              MCP server 装配
│   ├── session.py             会话与资源账本
│   ├── targets/               四类 Target
│   ├── providers/             按 Target 类型路由
│   ├── toolkits/              外部采集器驱动（纯子进程封装）
│   ├── evidence.py            Evidence 仓库与 ID
│   ├── artifacts.py           Artifact 落盘与元数据
│   ├── analysis/              折栈、聚合、统计（纯函数，可离线测）
│   ├── rules/                 Rule 与 Verdict
│   ├── tuning.py              系统调优只读检查（14 项，不写系统）
│   ├── render/                SVG/HTML 与标准格式导出
│   └── mcp_tools/             工具定义（一域一文件）
├── vendor/                    仅在需要改写第三方时创建
├── tests/
│   ├── fixtures/              真实样本（.csv/.nettrace/GamePP 库切片）
│   └── unit/
└── scripts/
    └── check_licenses.py      依赖许可证检查（待建）
```

## 4. Provider 路由表

| Target 类型 | 首选 Provider | 依赖 Toolkit / 上游 | v0.1 |
|---|---|---|---|
| Live Process（.NET） | DotnetProvider | dotnet-trace / dotnet-counters | ✅ |
| Live Process（Python） | PySpyProvider | py-spy | ✅ |
| Live Process（原生） | EtwProvider | wpr + wpaexporter | ✅ |
| Live Process（通用计数） | PsutilProvider | 无（进程内） | ✅ |
| Game Session | GameppProvider（已实现） | 无（直读 SQLite，`mode=ro&immutable=1`） | ✅ |
| Machine | ArgusProvider（已实现） | argus(stdio，惰性启动 + atexit 收尾) | ✅ |
| Machine（硬件子源） | AsusProvider | asus(stdio)，只读 10 工具 | ✅ |
| Machine（GPU 子源） | NvidiaProvider | nvidia-app(http)，只用 6 个只读工具 | ✅ |
| Artifact File | ArtifactProvider（按扩展名再路由） | 无 | ✅ |
| 未知运行时 | 降级到 PsutilProvider + 标记 Unknown | — | ✅ |

**上游降级规则**：asus 缺失 → 温度/功耗相关字段进 `Unknown`；nvidia-app 缺失 → 游戏识别退回进程名；argus 缺失 → `machine_history` 直接报 `toolkit_missing`，不猜。

**上游写操作白名单**：nvidia-app 的 12 个工具里只有 6 个是只读的（`get_status`、`get_current_game_info`、`client_get_applications`、`client_get_driver_status`、`client_get_driver_release_notes`、`client_get_laptop_features`）。另外 6 个会改状态（`capture`、`configure_filters`、`configure_stats`、`launch_application`、`set_game_optimization`、`set_laptop_feature`），PEA **一律不调用**。asus 的 `get_fan_curve` 需管理员授权，默认不请求。

「未知运行时」的降级是有意的：**宁可给粗粒度的确定答案，也不假装能剖析**。

## 5. 资源账本

会话内每项资源都是一条记录：

```
Resource { id, kind, owner(pid|session_name|path), started_at, expected_stop, release_command }
```

`kind` ∈ {`etw_session`, `child_process`, `temp_file`, `launched_process`, `mcp_child`}。

- `close_target` 逐项释放，逐项验证（ETW 会话要 `wpr -cancel` 后复查会话列表）。
- 释放失败 → 返回 `resource_leaked` + 残留清单，**不静默**。
- `pea doctor` 扫描：遗留 ETW 会话、PEA 启动但未结束的子进程、超过 24h 未封口的 Artifact 目录。

## 6. 存储布局

```
%LOCALAPPDATA%\PEA\profiles\<artifact-id>\
├── meta.json          目标指纹、机器指纹、参数、起止时间、工具版本、校验和
├── raw\               原始产物（.etl / .nettrace / .csv / .dmp）
├── profile.json       解析结果（结构化，可被工具重新加载）
├── evidence.jsonl     该 Artifact 产生的 Evidence 记录
└── export\            SVG / HTML / speedscope.json / chrome-trace.json
```

`<artifact-id>` = `sha256(target_fingerprint + tool + params + started_at)` 前 16 位，可复现、可寻址、天然去重。

## 7. 权限与副作用

| 分类 | 工具 | MCP annotation |
|---|---|---|
| 纯读 | `hotspots` `thread_states` `compare_profiles` `diagnose` · `tuning_catalog` `tuning_audit` | `readOnlyHint: true` |
| 改系统状态但可回收 | `capture_*` `open_target(launch=…)` | `readOnlyHint: false`, `destructiveHint: false` |
| 释放资源 | `close_target` | `readOnlyHint: false`, `destructiveHint: false` |

**不存在** `destructiveHint: true` 的工具。这是设计约束，不是遗漏。

## 8. 失败模式

| 场景 | 行为 |
|---|---|
| 采集器不存在 | `toolkit_missing`，附安装指引（wpr 属 Windows ADK / 系统组件） |
| 采集器超时 | 先 `wpr -cancel`，再报 `toolkit_failed` + stderr 尾部 |
| 目标进程中途退出 | 保留已采部分，标 `coverage.partial=true`，`unknown` 记「进程在采样中退出」 |
| 符号全失败 | 不报错，降级到 `module!+offset`，`coverage.symbolized_ratio=0` |
| 同一目标被重复 open | `target_busy`，不隐式复用 |
| 会话崩溃 | 下次启动时 `pea doctor` 报告残留，不自动清理（避免误杀别人的 ETW 会话） |

### 8.1 外部工具的输出编码（真实踩过的坑）

MCP stdio 要求 PEA 以 UTF-8 运行（`PYTHONUTF8=1`），于是 `subprocess.run(text=True)`
也会用 UTF-8 解码；但 `logman`、`wpr`、`wpaexporter` 按控制台代码页（本机 GBK）输出。
后果极其隐蔽：解码在 reader 线程内失败，异常不回传，`result.stdout` **静默变成 None**，
调用方拿到 `AttributeError: 'NoneType' object has no attribute 'splitlines'`。

规则：**永不使用 `text=True` 读外部工具输出**。一律走 `pea.toolkits.runner.run()`，
它以 bytes 收取，再按 `mbcs → utf-8 → latin-1` 顺序解码。

### 8.2 采样后端能力矩阵（实测 2026-12-12）

| 后端 | 目标运行时 | 需要管理员 | 输出 | 本机实测结果 |
|---|---|---|---|---|
| `dotnet-trace` | .NET | 否 | `.nettrace` + `.speedscope.json` + `topN` 报告 | ✅ 10.0.750501；热点取自 `topN`（`P.Hot` 93.6%），调用树取自 speedscope |
| `py-spy` | Python | 否 | collapsed 文本 | ⚠️ 0.4.4 **不支持 Python 3.14**（`Failed to find python version`），如实报错并给替代方案 |
| `wpr`(ETW) | 原生 | **是** | `.etl` | ✅ 2026-12-12 补通：`pea etw-capture`（或 `scripts/etw_capture.ps1` 自弹 UAC）提权采集 → `import_cpu_profile` 用 `wpaexporter` 导 CSV。**栈帧实测为 `[Root]` / `n/a`（未解析），因此当前给的是逐进程 CPU 占比**，`unknowns.stack_level_unavailable` 如实标注；要函数级请用 dotnet-trace / py-spy |

两个真实教训：

1. `dotnet-trace` 的 speedscope 是 **evented** 格式（`{"type":"O","frame":i,"at":t}`），回放后粒度很粗
   （5s 只有 6 个栈、热点 33%）；同一条 trace 的 `report topN` 才是真实占比（93.6%）。
   所以 .NET 的热点走 topN，调用树走 speedscope —— 两者互补，不是冗余。
2. 运行时识别不能只看进程名：自己编译的 .NET 程序叫 `dnbusy.exe`，按名字会被判成 native，
   一旦走到 ETW 就直接撞上管理员权限需求。正确做法是查**已加载模块**（`coreclr.dll` / `python3xx.dll`）。
