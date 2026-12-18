# PEA — Performance Engineering Assistant

Windows 上的性能分析 MCP 服务器。把可观察的性能现象变成**可引用、可复现的证据**，并在证据之上给出**可追溯的判定**。

> 在线页面：<https://ganmayou2333.github.io/PEA/>

与已有两层并列：

```
argus        监控层：整机指标 + 逐进程历史
rea          逆向层：二进制/托管/网页逆向
pea          分析层：性能证据与判定                    ← 本项目
```

## 状态

**里程碑 1 已完成（2026-12-12）**：可运行的骨架 + 完整会话/证据/资源账本。

| 门禁 | 状态 |
|---|---|
| 设计契约（26 条决策 + 5 项默认参数 + 调优增补 T1–T4） | ✅ 定稿 |
| GLOSSARY（21 个术语） | ✅ 定稿 |
| 6 份 ADR（ADR-0001–0006） | ✅ 定稿 |
| 第三方清单审核 | ✅ 通过（2026-12-12） |
| 里程碑 1：骨架 + 18 个工具 + doctor + 协议冒烟 | ✅ 完成 |
| 里程碑 2：GamePP SQLite 读取（会话列表 / 单场统计 / 帧分析 / 首条规则） | ✅ 完成 |
| 里程碑 3：CPU 采样链路（dotnet-trace / py-spy / wpr → 折叠 → hotspots / call_tree） | ✅ 完成（.NET 实测；ETW 待提权） |
| 里程碑 4：argus 上游客户端（`machine_history`）+ 第 2 条规则 `thermal_peak` | ✅ 完成 |
| 里程碑 5：跨证据时间窗关联（`stutter_with_heat`）+ `inconclusive` 三态判定 | ✅ 完成 |
| 里程碑 6：`compare_profiles` 基准对比 + 报告内联 SVG（帧时间曲线、热点条形图） | ✅ 完成 |
| 里程碑 7：ETW 提权采集链路（`etw-capture` / `import_cpu_profile`）+ 三条环境归因规则 | ✅ 完成（2026-12-12） |

**2026-12-18 增补（未发布）**：新增第 21、22 个工具 `tuning_catalog` / `tuning_audit`（只读系统调优检查，14 项 / 5 类）；只给检查结果与文字建议，不写注册表、不改服务或电源计划。

## 快速开始

```bash
# 安装（在仓库根目录执行；需要 Python 3.11+）
python -m pip install -e .

# 自检：工具注册、工作流、目标绑定
python -m pea selftest

# 体检：外部工具与上游服务可用性
python -m pea doctor

# 起 MCP server（stdio）
python -m pea mcp

# 协议冒烟测试（起真子进程走完整调用序列）
python scripts\proto_smoke.py

# 原生进程要函数级热点：提权采集一次 ETL（会自己弹 UAC；Python 不在 PATH 时加 -Python <路径>）
powershell -ExecutionPolicy Bypass -File scripts\etw_capture.ps1 -Seconds 10
# 然后把打印出来的 .etl 交给 import_cpu_profile 解析（这一步不需要管理员）
```

已注册进 `~/.dsh/cordis.patch.yml`（id `pea-mcp`），**重启 DSH 后**即可在会话里直接用 `open_target` 等工具。

### 上游服务路径（可选）

argus / asus 是**本机已装的独立服务**，PEA 不打包它们，也不写死安装路径。
默认按 `PATH` 和当前目录查找；装在别处时用环境变量指定：

| 变量 | 指向 | 缺省行为 |
|---|---|---|
| `PEA_ARGUS_EXE` | `argus.exe` 的完整路径 | `PATH` 里的 `argus` |
| `PEA_ASUS_ROOT` | asus-readonly-mcp 根目录（含 `.venv`） | `PATH`/当前目录 |
| `PEA_WPT_DIR` | Windows Performance Toolkit 目录 | 常见安装位置 |
| `PEA_WPA_PROFILE` | 含 CPU 表的 `.wpaProfile` | WPT `Catalog` 里的内置 profile |

## 目录

```
src/pea/
├── __main__.py       CLI：mcp / doctor / selftest / version
├── server.py         MCPServer 装配 + 给 LLM 的 instructions
├── session.py        会话与资源账本（Resource 登记/释放/残留上报）
├── evidence.py       Evidence（一次工具调用 = 一条证据）
├── artifacts.py      Artifact 元数据与目录布局
├── targets/          四类目标：活进程 / 产物文件 / 本机 / 游戏会话
├── providers/        能力探测与路由（缺什么、为什么缺，都要说清）
├── toolkits/detect.py 外部采集器与上游服务探测（含 ETW 遗留会话扫描）
├── rules/            判定规则注册表（现有 6 条规则）
├── etw.py            ETL → CSV → StackSet（只编外层，自己不解析 .etl）
├── render/report.py  Markdown + 自包含 HTML（不依赖 matplotlib）
├── workflows.py      4 个引导剧本
├── tuning.py         系统调优只读检查（14 项，读注册表/电源计划/启动项，不改系统）
└── mcp_tools/        22 个工具的实现（按领域分文件）
```

## 先读什么

按这个顺序读，三十分钟能理解全貌：

1. [`GLOSSARY.md`](./GLOSSARY.md) —— 术语先对齐，否则后面全是歧义
2. [`docs/design.md`](./docs/design.md) —— 26 条决策与理由 + §2.2.1 调优增补 T1–T4，唯一的决策事实来源
3. [`docs/architecture.md`](./docs/architecture.md) —— 分层、数据流、Provider 路由、资源账本
4. [`docs/tools.md`](./docs/tools.md) —— 工具面清单（已实现 + 计划）
5. [`docs/tools-inventory.md`](./docs/tools-inventory.md) —— **代码里实际注册的 22 个工具**（自动生成，可 `--check` 校验）
6. [`docs/adr/`](./docs/adr/) —— 6 份 ADR：「当时为什么这么选」
7. [`docs/licensing.md`](./docs/licensing.md) + [`docs/third-party-inventory.md`](./docs/third-party-inventory.md) —— 能引入什么、不能引入什么

## 不可协商的三条

1. **不自己解析 `.etl`**：一律让 wpaexporter/xperf 转 CSV/JSON。
2. **不做破坏性操作**：不杀进程、不挂起、不改优先级/亲和性、不注入、不改注册表。
3. **判定必须可追溯**：Verdict 引用 Evidence ID；证据不足就说证据不足。

## 计划

```
v0.1  open_target / close_target / capture_cpu_profile / hotspots / call_tree
      / frames_summary / machine_history / game_sessions / game_session_stats
      / diagnose / rules_list / list_evidence / read_evidence
      / export_report / workflow_* / doctor
      验收：用真实对局端到端跑通一次诊断，产出带 Evidence ID 的 HTML 报告
```

## 判定规则（6 条）

| 规则 | 依赖证据 | 何时成立 |
|---|---|---|
| `stutter_tail` | `frames.stats` | p99 帧时间 > 2×p50 且 > 33ms |
| `thermal_peak` | `machine.history` | 整机温度事件峰值 ≥ 90°C |
| `stutter_with_heat` | `frames.stats` + `machine.history` | 两者同时成立，**且时间窗真的重叠** |
| `memory_pressure_stall` | `frames.stats` | 单场内存均值 ≥ 90% 且帧时间右尾成立 |
| `gpu_headroom_stall` | `frames.stats` | GPU 均值 ≤ 60%（有余量）却仍在掉帧 |
| `cpu_bound_stall` | `frames.stats` | CPU 均值 ≥ 90% 且帧时间右尾成立 |

第三条是最容易说错的一条：如果这局发生在 12:05、而高温事件在 15:08（argus 从 13:27 才开始记录），
规则必须返回「无结论」而不是硬说因果。`diagnose` 因此返回三态：`verdicts` / `skipped` / `inconclusive`。

## 许可证

PEA 自身自 2026-12-18 起以 **[GPL-3.0-or-later](./LICENSE)**（GNU General Public License v3.0 or later）发布；
此前已发布的版本（含 npm 上的 `@hikarifly/pea@0.2.0-dev.0 / dev.1`）保持 MIT。
它调用的外部工具与上游服务保持各自的许可证，清单见 [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md) 与 [docs/licensing.md](./docs/licensing.md)。
