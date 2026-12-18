# THIRD PARTY NOTICES

PEA 自身代码为本项目所有，自 **2026-12-18** 起以 **GPL-3.0-or-later** 发布（见 `LICENSE` / `docs/adr/0006`）。
它**调用**以下第三方工具，**使用**以下 Python 依赖，并按 `docs/licensing.md` 的许可证政策校验过（均为 GPL-3.0-or-later 兼容的宽松许可）。

**分发边界**：本项目只分发自己的源码。下列外部工具与上游服务由用户本机安装/运行，
不随本项目打包——这同时解决了许可证与体积问题。

## Python 运行时依赖

### mcp (MCP Python SDK)
- Repo: https://github.com/modelcontextprotocol/python-sdk
- License: MIT（已用 `importlib.metadata` 实测，v2.3.0）
- 用途: MCP server 与上游 MCP 客户端协议
- 复用形式: 依赖
- 改动: 无

### pydantic
- Repo: https://github.com/pydantic/pydantic
- License: MIT（实测 v2.14.2）
- 用途: 工具入参校验（`mcp` 的传递依赖）
- 复用形式: 依赖
- 改动: 无

### psutil
- Repo: https://github.com/giampaolo/psutil
- License: BSD-3-Clause（实测 v7.2.2）
- 用途: 进程/模块/内存枚举（进程内 API，不启动外部进程）
- 复用形式: 依赖
- 改动: 无

### pywin32
- Repo: https://github.com/mhammond/pywin32
- License: PSF（实测 v312）
- 用途: Win32 API（进程句柄、模块枚举、后续 DbgHelp 符号解析）
- 复用形式: 依赖
- 改动: 无

### platformdirs
- Repo: https://github.com/platformdirs/platformdirs
- License: MIT（实测 v4.14.10）
- 用途: 解析 `%LOCALAPPDATA%\PEA` 等用户目录
- 复用形式: 依赖
- 改动: 无

## 开发依赖（不进入分发包）

| 包 | License | 版本 |
|---|---|---|
| pytest | MIT | 9.2.0 |
| pytest-asyncio | Apache-2.0 | 1.5.0 |
| ruff | MIT | 0.17.7 |
| pyright | MIT | 1.1.414 |

## 外部 Toolkit（由用户本机安装，不打包分发）

| 工具 | 来源 | License | 本机实测 |
|---|---|---|---|
| wpr / wpaexporter / xperf | Windows ADK | 专有（系统组件） | ✅ 已安装（`PEA_WPT_DIR` 可指定位置） |
| dotnet-trace / dotnet-counters | https://github.com/dotnet/diagnostics | MIT | ✅ 10.0.750501 |
| py-spy | https://github.com/benfred/py-spy | MIT | ⚠️ 0.4.4，不支持 Python 3.14 |
| PresentMon | https://github.com/GameTechDev/PresentMon | MIT | 未安装（v0.2 才需要） |
| procdump | Sysinternals | 专有 EULA | 未安装（可选） |
| PerfView | https://github.com/microsoft/perfview | MIT | 未安装（备用） |

## 上游服务（本机已存在，PEA 只读连接）

| 服务 | 性质 | 说明 |
|---|---|---|
| argus | 内部项目（`argus.exe --mcp`，路径由 `PEA_ARGUS_EXE` 指定） | 整机指标与历史；PEA 作为 MCP 客户端连接 |
| asus-readonly-mcp | 内部项目（MIT） | 硬件 EC 遥测；规划中 |
| nvidia-app MCP | 厂商客户端（专有，`127.0.0.1:13508`） | GPU/游戏侧状态；规划中 |
| GamePP（游戏加加） | 第三方软件；PEA 只读其 SQLite 数据文件 | 不含任何 GamePP 代码或二进制 |

## 许可证已排除的候选（按 2026-12-18 前 MIT 政策 / 现行政策见 docs/licensing.md）

| 项目 | License | 结论 |
|---|---|---|
| fox-it/dissect | AGPL-3.0 | ⚠️ 未引入（GPL-3.0-or-later 下需单独评审） |
| pdbparse | GPL-2.0 | ❌ 禁用（GPL-2.0-only 与 GPL-3.0 不兼容） |
| hypothesis | MPL-2.0 | ❌ 未引入（MPL-2.0 需逐案确认兼容声明） |
| brendangregg/FlameGraph | 未检测到许可证 | ❌ 默认保留所有权利 |
| tjguk/wmi | 未检测到许可证 | ❌ 另加 star/活跃度不达标 |
| matplotlib | 自定义许可证 | ❌ 未引入（改用自写 SVG） |

## 系统调优知识来源（预选开源项目，未分发其代码）

`src/pea/tuning.py` 的检查项以 `docs/tuning-oss-candidates.md` 的预选项为蓝本——只借鉴 tweak 思路、注册表位置与只读探测方法，**不拷贝代码、不随 PEA 分发**，也不作为依赖。

`SOURCES` 登记全部 10 个项目（9 个 MIT + 1 个 Apache-2.0）；当前 14 个检查项只引用其中 7 个。「已引用」表示该项目的知识出现在对应检查项的 `sources` 中；「暂无检查项引用」的 3 个项目仅登记在 `SOURCES`，会出现在 `tuning_catalog` 的顶层 `sources` 元数据里，但不在任何检查项的 `sources` 中，也不会出现在 `tuning_audit` 的 `sources` 里。

| 项目 | License | 当前在检查项中的用途 |
|---|---|---|
| Raphire/Win11Debloat | MIT | 已引用：游戏模式、Game DVR、鼠标加速、透明效果、VisualFXSetting、窗口动画、后台应用、SysMain、DiagTrack |
| ChrisTitusTech/winutil | MIT | 已引用：Game DVR、透明效果、VisualFXSetting、窗口动画、后台应用、开机自启动项、DiagTrack |
| farag2/Sophia-Script-for-Windows | MIT | 已引用：Game DVR、透明效果、VisualFXSetting、后台应用、开机自启动项、DiagTrack |
| djdallmann/GamingPCSetup | MIT | 已引用：游戏模式、HAGS、鼠标加速、NetworkThrottlingIndex、当前电源计划、内存完整性 HVCI |
| zoicware/RemoveWindowsAI | MIT | 已登记在 `SOURCES`，暂无检查项引用（AI 组件清理不在当前 14 项内） |
| simeononsecurity/Windows-Optimize-Harden-Debloat | MIT | 已引用：SysMain、DiagTrack |
| builtbybel/Bloatynosy | MIT | 已引用：开机自启动项 |
| BCUninstaller/Bulk-Crap-Uninstaller | Apache-2.0 | 已登记在 `SOURCES`，暂无检查项引用（卸载/清理不在当前 14 项内） |
| Chuyu-Team/Dism-Multi-language（Dism++） | MIT | 已引用：开机自启动项 |
| Orbmu2k/nvidiaProfileInspector | MIT | 已登记在 `SOURCES`，暂无检查项引用（驱动 profile 不在当前 14 项内） |
