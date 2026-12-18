# 第三方清单（待审核）

> 采样日期：2026-12-12。**2026-12-18 许可证变更注记**：PEA 自身改为 GPL-3.0-or-later，第三方政策改为 GPL 兼容（见 licensing.md / ADR-0006）。本表的“禁用/白名单外”判断是按当时 MIT 政策记录的；按新政策：AGPL-3.0 需单独评审（组合后整体 AGPL），GPL-2.0-only 仍禁用，MPL-2.0 需逐案确认。已引入的 A/B/C 组均为宽松许可，不受影响。
> 数据来源：GitHub 仓库页面实测（`stargazerCount` + 许可证字段 + commits atom）。
> 许可证以**已安装包的元数据**（`importlib.metadata`）为准；star 取自 GitHub 仓库页面。
> 未引入的项目（numpy/inferno）只记录上游声明，未做独立核验——它们不是依赖，不影响构建。
> **状态：✅ 已审核通过（2026-12-12）**。通过范围：A 组全部 5 个运行时依赖、B 组全部 4 个开发依赖、C 组全部 8 个外部 Toolkit 采纳；D 组暂缓；E 组禁用。⚠️ 4 个待核实字段不阻塞，网络恢复后补测并回填。

## A. Python 运行时依赖（将来会进 `pyproject.toml` 的 `dependencies`）

| 包 | Repo | 许可证 | star | 最近提交 | 门槛 | 核实 | 用途 |
|---|---|---|---|---|---|---|---|
| `mcp` | modelcontextprotocol/python-sdk | MIT | 25,129 | 2026-12-11 | ✅ | ✅ 实测 | MCP server/client SDK（既做 server 也做上游 client） |
| `pydantic` | pydantic/pydantic | MIT | 29,950 | 2026-12-11 | ✅ | ✅ 实测 | 工具入参校验（`mcp` 已传递依赖） |
| `psutil` | giampaolo/psutil | BSD-3-Clause | 11,353 | 2026-12-10 | ✅ | ✅ 实测 | 进程/线程/内存枚举（进程内，无外部进程） |
| `pywin32` | mhammond/pywin32 | PSF | 5,640 | 2026-12-10 | ✅ | ✅ 实测（包元数据 v312） | Win32 API：进程句柄、模块枚举、`DbgHelp` |
| `platformdirs` | platformdirs/platformdirs | MIT | 1,015 | 2026-12-10 | ✅ | ✅ 实测 | `%LOCALAPPDATA%\PEA` 路径解析 |

## B. 开发依赖（`dev` 组，不进入分发包）

| 包 | Repo | 许可证 | star | 最近提交 | 门槛 | 核实 |
|---|---|---|---|---|---|---|
| `pytest` | pytest-dev/pytest | MIT | 14,947 | 2026-12-09 | ✅ | ✅ 实测 |
| `pytest-asyncio` | pytest-dev/pytest-asyncio | Apache-2.0 | 1,673 | 2026-12-09 | ✅ | ✅ 实测 |
| `ruff` | astral-sh/ruff | MIT | 51,924 | 2026-12-12 | ✅ | ✅ 实测 |
| `pyright` | microsoft/pyright | MIT | 15,779 | 2026-12-10 | ✅ | ✅ 实测（包元数据 1.1.414） |

## C. 外部 Toolkit（**不随项目分发**，由用户本机安装；PEA 只调用）

| 工具 | Repo / 来源 | 许可证 | star | 最近提交 | 门槛 | 用途 |
|---|---|---|---|---|---|---|
| PresentMon | GameTechDev/PresentMon | MIT | 2,745 | 2026-12-08 | ✅ | 实时帧时间（v0.2） |
| PerfView | microsoft/perfview | MIT | 4,791 | 2026-12-10 | ✅ | ETL 聚合与堆分析（备用） |
| dotnet-trace / dotnet-counters | dotnet/diagnostics | MIT | 1,336 | 2026-12-11 | ✅ | .NET 运行时剖析 |
| py-spy | benfred/py-spy | MIT | 15,687 | 2026-11-19 | ✅ | Python 采样剖析 |
| wpr / wpaexporter | Windows ADK（非 GitHub） | 专有（系统组件） | — | — | 不适用 | ETW 会话与 ETL→CSV |
| procdump | Sysinternals（非 GitHub） | 专有 EULA | — | — | 不适用 | 抓 dump（可选） |
| **已安装并启用**：`py-spy` 0.4.4、`dotnet-trace` 10.0.750501（`~/.dotnet/tools`）、`wpr`/`wpaexporter`/`xperf`（Windows Performance Toolkit） | | | | | | 里程碑 3 实测通过（.NET） |
| argus | 本机已装的 `argus.exe`（`PEA_ARGUS_EXE`） | 内部项目 | — | — | 不适用 | 整机指标与历史（MCP 上游） |
| asus-readonly-mcp | 本机已装的 asus-readonly-mcp（`PEA_ASUS_ROOT`） | 内部项目（MIT） | — | — | 不适用 | 硬件 EC：温度/风扇/功耗模式/电池（MCP 上游，stdio） |
| nvidia-app MCP | NVIDIA App 客户端自带（`http://127.0.0.1:13508/mcp`） | 专有（厂商客户端，不打包） | — | — | 不适用 | 当前游戏识别、驱动状态、GPU 侧设置（MCP 上游，streamable-http） |

**开发期研究工具（不进运行时）**：`github`（GitHub 官方 MCP，stdio）用于查仓库许可证与 star；`microsoft-learn`（`https://learn.microsoft.com/api/mcp`）用于查 WPR/ETW/DbgHelp 文档。二者只在开发阶段使用，不写入 `pyproject.toml`，也不成为上游依赖。

`wpr` / `procdump` 是专有工具，但 PEA **不打包、不分发**，只在本机调用——这满足政策；缺失时报 `toolkit_missing` 并给安装指引。

## D. 候选但**暂不引入**（记录理由，避免反复讨论）

| 项目 | 许可证 | star | 结论 | 理由 |
|---|---|---|---|---|
| `pandas` | BSD-3-Clause | 50,750 | 暂缓 | 当前分析用标准库 + 自写聚合足够；引入 60MB 依赖不值得 |
| `polars` | MIT | 40,816 | 暂缓 | 同上；帧时间序列不大 |
| `numpy` | BSD-3-Clause（上游声明；未安装故未独立核验） | 33,629 | 暂缓 | 无矩阵运算需求 |
| `orjson` | Apache-2.0 | 8,306 | 暂缓 | 标准库 `json` 够用 |
| `duckdb` | ⚠️ 未取到 | — | 暂缓 | SQL 聚合需求可用 sqlite3 满足 |
| `matplotlib` | ⚠️ 自定义许可证（PSF 派生，**不在白名单**） | 23,562 | **不引入** | 改为自己生成 SVG/HTML，规避许可证问题 |
| `memray` | Apache-2.0 | 15,458 | 不适用 | 仅支持 Linux |
| `speedscope` | MIT | 6,793 | 不引入 | 只作为「用户点开看」的外部链接，不是依赖 |
| `inferno` | **CDDL**（`repos/jonhoo/inferno/license` 原文：Common Development and Distribution License；2026-12-18 核实） | 2,187 | ❌ 不引入 | 白名单外（此前误记为 MIT/Apache 双许可） |
| `krabsetw` | MIT（LICENSE 原文；GitHub 未自动识别） | 825 | 不引入 | 我们不自建 ETW consumer（2026-12-18 核实） |
| `memray` 之外的 Python 内存工具 | — | — | — | 见上 |

## E. 被政策**直接卡掉**

| 项目 | 许可证 | star | 结论 | 说明 |
|---|---|---|---|---|
| `fox-it/dissect` | **AGPL-3.0** | 高 | ⚠️ 未引入（新政策需单独评审） | ETW/注册表取证解析很强；GPL-3.0-or-later 下组合会使整体受 AGPL-3.0 约束 |
| `pdbparse` | **GPL-2.0** | — | ❌ 禁用（GPL-2.0-only 与 GPL-3.0 不兼容） | PDB 解析走 `DbgHelp` 系统 API 代替 |
| `brendangregg/FlameGraph` | ⚠️ **未检测到许可证** | 19,872 | ❌ 禁用 | 无许可证 = 默认保留所有权利；SVG 自己写 |
| `tjguk/wmi` | ⚠️ 未检测到许可证 | 129 | ❌ 禁用 | 另外 2020 年后无提交，star 也不达标 |
| `hypothesis` | MPL-2.0 | 高 | ❌ 禁用 | 不在白名单（dev 依赖也不用） |

## F. 审核要点（请你确认）

1. **A 组 5 个运行时依赖**是否全部同意？尤其是 `pywin32`（唯一一个「重」依赖，但 Win32 枚举与 DbgHelp 绕不开）。
2. **C 组外部 Toolkit** 里，`procdump`（专有 EULA）和 `wpr`（专有 ADK）是否允许调用？PEA 不打包它们。
3. **D 组「暂缓」**是否同意？我倾向先不引 pandas/numpy/polars，用标准库跑通再按需加。
4. **E 组禁用**是否认可？特别说明：`dissect` 若你愿意破例，需要单独签一条 ADR 推翻当前政策——我不建议。
5. ~~4 项待核实~~ 已收敛：pywin32=PSF、pyright=MIT（均由已安装包元数据实测）；numpy/inferno 未引入，仅记录上游声明。

## G. 复核命令（网络恢复后执行）

```bash
E:/Python314/python.exe .scratch/gh2.py     # 产出 gh2.json
E:/Python314/python.exe .scratch/gh3.py     # 补许可证
```

## H. 系统调优知识来源（2026-12-18；预选开源项目，未引入代码、非依赖）

`src/pea/tuning.py` 的 14 个只读检查项以 `docs/tuning-oss-candidates.md` §1 的预选项为知识蓝本（tweak 思路 + 注册表位置事实）；详尽出处见 `THIRD_PARTY_NOTICES.md`。

| 项目 | 许可证 | 状态 |
|---|---|---|
| Raphire/Win11Debloat | MIT | 已引用（gaming / visual / system / services 多项） |
| ChrisTitusTech/winutil | MIT | 已引用（game_dvr / transparency / visual_fx / window_animations / background_apps / diagtrack / startup） |
| farag2/Sophia-Script-for-Windows | MIT | 已引用（同上多项） |
| djdallmann/GamingPCSetup | MIT | 已引用（gaming 多项 / memory_integrity） |
| simeononsecurity/Windows-Optimize-Harden-Debloat | MIT | 已引用（services：SysMain / DiagTrack） |
| builtbybel/Bloatynosy | MIT | 已引用（startup_entries） |
| Chuyu-Team/Dism-Multi-language（Dism++） | MIT | 已引用（startup_entries） |
| zoicware/RemoveWindowsAI | MIT | 仅登记未引用（AI 组件清理，未纳入检查项） |
| BCUninstaller/Bulk-Crap-Uninstaller | Apache-2.0 | 仅登记未引用（卸载/清理） |
| Orbmu2k/nvidiaProfileInspector | MIT | 仅登记未引用（驱动 profile） |
