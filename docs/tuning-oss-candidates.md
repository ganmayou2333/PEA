# 系统调优 / 系统优化开源项目：预选与排除清单

> 采样日期：**2026-12-18**。star / license / 最近推送来自 GitHub API（`repos/{owner}/{repo}` 与 `/license` 原文核实）。
> **2026-12-18 更新**：PEA 自身许可已由 MIT 改为 **GPL-3.0-or-later**（ADR-0006）。§2.1 的放行列已按新政策重算；§1 预选项不变。
> **落地（2026-12-18）**：§1 的 10 个预选项目已登记为 PEA 的 `tuning_catalog` / `tuning_audit` 两个只读工具的知识来源（`SOURCES`；14 个检查项，当前引用其中 7 个——RemoveWindowsAI / BCUninstaller / nvidiaProfileInspector 已登记但暂无检查项引用；见 [`tools.md`](./tools.md) §11 与 `src/pea/tuning.py`）。只借 tweak 思路、注册表位置与只读探测方法，不复制代码、不引入依赖；PEA 不改系统。
> 目的：为 PEA 的「系统调优」方向建立候选池与排除记录。**这是候选清单，不是依赖清单**——目前没有采纳任何新依赖。
> 判定门槛沿用 [`licensing.md`](./licensing.md)：原按 MIT 时期的白名单（MIT / Apache-2.0 / BSD-2 / BSD-3 / ISC / 0BSD / Unlicense / PSF）登记；**2026-12-18 起 PEA 为 GPL-3.0-or-later，可组合的许可见 §2.1 第三列与 §4**；
> star ≥ 1000，或 ≥ 300 且近 180 天有推送；archived 不选。
> 额外维度：**MCP 契合度** —— 是否有 CLI / 可脚本化 / 已有 MCP 接口。
>
> ⚠️ 与 PEA 设计第 11 条的关系：调优工具几乎都会改系统状态（注册表 / 服务 / 计划任务 / 电源计划 / 驱动）。
> PEA 的约束是「破坏写全禁」，所以这些工具**只能作为只读检查 + 建议的知识来源**，不直接把它们的写操作包成工具。

---

## 1. 预选项（通过现政策 · 与 MCP 相关）

| 项目 | ★ | 许可证 | 语言 | 最近推送 | MCP 契合度 | 做什么 / 备注 |
|---|---:|---|---|---|---|---|
| [ChrisTitusTech/winutil](https://github.com/ChrisTitusTech/winutil) | 67,955 | MIT | PowerShell | 2026-12-16 | ⚠️ 半可脚本（WPF GUI + tweak 脚本） | 「Windows Utility」：装软件、应用 tweaks、修 Windows Update、性能/隐私调整 |
| [Raphire/Win11Debloat](https://github.com/Raphire/Win11Debloat) | 65,843 | MIT | PowerShell | 2026-12-17 | ✅ 参数化脚本 | 去预装应用、关遥测、调资源管理器/任务栏 |
| [BCUninstaller/Bulk-Crap-Uninstaller](https://github.com/BCUninstaller/Bulk-Crap-Uninstaller) | 23,379 | Apache-2.0 | C# | 2026-09-07 | ✅ 有 CLI | 批量卸载 + 清理残留 |
| [Chuyu-Team/Dism-Multi-language](https://github.com/Chuyu-Team/Dism-Multi-language) | 20,940 | MIT | HTML | 2026-10-09 | ⚠️ 需核实 | Dism++（清理 / 驱动 / 更新管理 / 优化）；此仓库定位为**多语言与 BUG 反馈**，源码是否在本仓库待确认 |
| [zoicware/RemoveWindowsAI](https://github.com/zoicware/RemoveWindowsAI) | 13,639 | MIT | PowerShell | 2026-12-17 | ✅ 脚本 | 强删 Copilot / Recall 等 AI 组件（顺带减负） |
| [farag2/Sophia-Script-for-Windows](https://github.com/farag2/Sophia-Script-for-Windows) | 10,051 | MIT | PowerShell | 2026-12-15 | ✅ PowerShell 模块 | 细粒度 Win11 / Win10 微调（GUI 版 SophiApp 无许可证） |
| [Orbmu2k/nvidiaProfileInspector](https://github.com/Orbmu2k/nvidiaProfileInspector) | 7,835 | MIT | C# | 2026-12-12 | ⚠️ GUI | NVIDIA 驱动 profile 调参（游戏性能 / 延迟）；可借鉴 .nip 配置知识 |
| [builtbybel/Bloatynosy](https://github.com/builtbybel/Bloatynosy) | 6,019 | MIT | C# | 2026-11-12 | ⚠️ GUI | The Windows debloater |
| [simeononsecurity/Windows-Optimize-Harden-Debloat](https://github.com/simeononsecurity/Windows-Optimize-Harden-Debloat) | 1,393 | MIT | PowerShell | 2025-04-25 | ✅ 脚本 | 安全 + 隐私 + 精简；推送较旧但 star 已过 1000 线 |
| [djdallmann/GamingPCSetup](https://github.com/djdallmann/GamingPCSetup) | 1,125 | MIT | PowerShell / 文档 | 2026-10-12 | 📖 参考 | 研究驱动的 gaming PC 设置方法 + 脚本（知识来源） |

**预选项小结**

- 可直接被 MCP 编排（有脚本/CLI）：`Win11Debloat`、`RemoveWindowsAI`、`Sophia-Script`、`simeononsecurity/…`、`BCUninstaller`。
- 只能当知识来源 / 借鉴：`GamingPCSetup`、`nvidiaProfileInspector`、`winutil`、`Bloatynosy`。
- 全部是 MIT 或 Apache-2.0；**在现行 GPL-3.0-or-later 政策下可合法借鉴/集成**（PEA 自身自 2026-12-18 起为 GPL-3.0-or-later，见 ADR-0006；借鉴/引用时仍须遵守各项目 MIT / Apache-2.0 的署名等条款）。

### 1.1 未达 star 门槛（可作参考，不作为依赖）

| 项目 | ★ | 许可证 | 说明 |
|---|---:|---|---|
| [flux1811/universal-x86-tuning-utility](https://github.com/flux1811/universal-x86-tuning-utility) | 226 | MIT | UXTU：AMD Ryzen / Intel 调压、功率限制、PBO（Windows） |
| [charlie754/Game-Optimizer-CPUs-Threads-Optimizer](https://github.com/charlie754/Game-Optimizer-CPUs-Threads-Optimizer) | 215 | MIT | 把游戏绑到正确的 CPU 缓存核 / 线程 |
| [SebastianBecker2/PowerPlanSwitcher](https://github.com/SebastianBecker2/PowerPlanSwitcher) | 139 | MIT | 托盘显示并自动切换电源计划 |
| [LocustWrinkle/process-lasso-alternative](https://github.com/LocustWrinkle/process-lasso-alternative) | 129 | MIT | 启动游戏时切优先级 / 电源计划，退出还原 |
| [Batlez/Batlez-Tweaks](https://github.com/Batlez/Batlez-Tweaks) | 113 | MIT | Win11 游戏优化批处理 |
| [NicholasBly/Windows-11-Latency-Optimization](https://github.com/NicholasBly/Windows-11-Latency-Optimization) | 67 | MIT | 延迟优化脚本集 |

---

## 2. 排除项

> 归类按登记时的 MIT 政策。2026-12-18 起 GPL-3.0 项在许可上已放开（见 §2.1 第三列 / §4）——但它们仍不在「预选项」，因为 MCP 可用性低（多为 GUI / 系统镜像）。

### 2.1 许可证不合规（按 2026-12-18 前的 MIT 政策排除；第三列是「**GPL-3.0-or-later 政策下**」的状态）

| 项目 | ★ | 许可证 | GPL-3.0-or-later 下 | 原因 / 备注 |
|---|---:|---|---|---|
| [Atlas-OS/Atlas](https://github.com/Atlas-OS/Atlas) | 22,660 | GPL-3.0 | ✅ 可组合 | 整套精简优化版 Windows 修改（不是可插入 MCP 的组件） |
| [hellzerg/optimizer](https://github.com/hellzerg/optimizer) | 18,823 | GPL-3.0 | ✅ 可组合 | C# GUI，The Optimizer |
| [seerge/g-helper](https://github.com/seerge/g-helper) | 16,524 | GPL-3.0 | ✅ 可组合 | 华硕笔记本 Armoury Crate 替代；**已有先例**：PEA 的上游 asus-readonly-mcp 正是参考其公开 ACPI 接口知识自行实现的（见 §2.1.1） |
| [itsfatduck/optimizerDuck](https://github.com/itsfatduck/optimizerDuck) | 14,434 | GPL-3.0 | ✅ 可组合 | 许可证文件正文为 GPL-3.0（GitHub 未自动识别） |
| [henrypp/memreduct](https://github.com/henrypp/memreduct) | 11,724 | GPL-3.0 | ✅ 可组合 | 内存清理托盘工具 |
| [ramensoftware/windhawk](https://github.com/ramensoftware/windhawk) | 10,622 | GPL-3.0 | ✅ 可组合 | Windows 程序定制平台 |
| [bleachbit/bleachbit](https://github.com/bleachbit/bleachbit) | 7,827 | GPL-3.0 | ✅ 可组合 | 系统清理（有 CLI） |
| [undergroundwires/privacy.sexy](https://github.com/undergroundwires/privacy.sexy) | 6,223 | AGPL-3.0 | ⚠️ 可组合，但整体须按 AGPL-3.0 分发 | 隐私 tweak 脚本生成器（Web） |
| [LenovoLegionToolkit-Team/LenovoLegionToolkit](https://github.com/LenovoLegionToolkit-Team/LenovoLegionToolkit) | 2,849 | GPL-3.0 | ✅ 可组合 | 联想拯救者工具（旧仓库已归档） |
| [thedogecraft/sparkle](https://github.com/thedogecraft/sparkle) | 2,204 | GPL-3.0 | ✅ 可组合 | Windows debloat + optimize（TS） |
| [kitsunyan/intel-undervolt](https://github.com/kitsunyan/intel-undervolt) | 1,110 | GPL-3.0 | ✅ 可组合 | Linux Intel 降压工具（与 Windows 无关） |
| [Kareem-Shabaka/stutter-guard](https://github.com/Kareem-Shabaka/stutter-guard) | 80 | GPL-3.0 | ✅ 可组合 | DPC 延迟 / 微卡顿优化 |
| [valinet/ExplorerPatcher](https://github.com/valinet/ExplorerPatcher) | 34,584 | GPL-2.0 | ❌ 仍不可（需确认 or-later） | Win11 工作环境增强 |
| [johnfanv2/LenovoLegionLinux](https://github.com/johnfanv2/LenovoLegionLinux) | 3,643 | GPL-2.0 | ❌ 仍不可（同上） | Linux 下 Legion 风扇 / 功耗 |
| [cyring/CoreFreq](https://github.com/cyring/CoreFreq) | 2,266 | GPL-2.0 | ❌ 仍不可（同上） | Linux CPU 监控 + 调频调压 |
| [VerySleepy/verysleepy](https://github.com/VerySleepy/verysleepy) | 1,244 | GPL-2.0 | ❌ 仍不可 | 采样剖析器（最后推送 2023-10，已不活跃） |
| [LibreHardwareMonitor/LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) | 9,683 | MPL-2.0 | ⚠️ 可能可以（需查兼容声明） | 硬件传感器监控（温/风扇/电压/功耗） |
| [memstechtips/Winhance](https://github.com/memstechtips/Winhance) | 15,791 | PolyForm Shield 1.0.0 | ❌ | 源可用但非 OSI；LICENSE.txt 原文为 PolyForm Shield |
| [sp00n/CoreCycler](https://github.com/sp00n/CoreCycler) | 1,363 | CC BY-NC-SA 4.0 | ❌ | 非商用限制；AMD PBO / Curve Optimizer 逐核稳定性测试 |
| [Rem0o/FanControl.Releases](https://github.com/Rem0o/FanControl.Releases) | 21,773 | other（不明） | ❌ | release 仓库，无标准 OSI 许可证文本 |
| [Diorser/LiteMonitor](https://github.com/Diorser/LiteMonitor) | 7,153 | 无 | ❌ | 硬件监控（taskbar / FPS / 内存清理） |
| [farag2/SophiApp-for-Windows](https://github.com/farag2/SophiApp-for-Windows) | 5,260 | 无 | ❌ | Sophia Script 的 GUI 版 |
| [BoringBoredom/PC-Optimization-Hub](https://github.com/BoringBoredom/PC-Optimization-Hub) | 1,322 | 无 | ❌（仅可阅读） | 输入延迟 / 性能优化资料集 |
| [jonhoo/inferno](https://github.com/jonhoo/inferno) | 2,187 | CDDL | ❌ 仍不可 | 非调优类（火焰图）；顺带更正此前「MIT/Apache」的误记 |

### 2.1.1 先例：asus-readonly-mcp 与 G-Helper 的关系

PEA 的 `hardware_sensors` 上游 `asus-readonly-mcp`（`G:\Ghelperwork\asus-readonly-mcp`）就是**围绕 G-Helper 的公开知识**开发的，其 `docs/PROTOCOL.md` §7「Provenance and clean-room notes」写明：

- 接口事实（设备路径、IOCTL、寄存器 ID、风扇曲线字节布局、模式枚举）是公开可观测的 ACPI/WMI 接口，
  交叉核对过 **G-Helper 的源码（`app/AsusACPI.cs`、`HardwareControl.cs`、`Battery/BatteryControl.cs`、`Gpu/GPUModeControl.cs`、`Fan/FanSensorControl.cs`，GPL-3.0）**、Linux 内核 `asus-wmi` 驱动与微软 Win32 电源/电池文档；
- 它是**独立的 Python 实现**：不包含、不拷贝、不翻译、不链接任何 G-Helper 源码，以 **MIT** 发布；
- 还读取 G-Helper 的只读 `config.json`（`g_helper.*` 字段、风扇曲线）作为「G-Helper 存储的设置」来源（不是 G-Helper 代码）。

**含义**

- 「读 GPL-3.0 项目理解硬件/系统接口事实 → 自己重写实现」这条路**已经走通一次**；这是先例，不是把 G-Helper 变成依赖。
- `seerge/g-helper` 本体仍是 GPL-3.0：2026-12-18 后许可证上可组合了，但 PEA 不直接连它，而是连 `asus-readonly-mcp` 的只读 MCP（§1 预选项不变）。
- 以后要借鉴其他 GPL 调优项目，也可以沿用同一原则：**只取接口事实，重新实现，不复制代码，文档保留 provenance**（GPL-3.0-or-later 之下直接组合也可行）。

### 2.2 归档 / 不活跃（即使许可证合规也排除）

| 项目 | ★ | 许可证 | 状态 |
|---|---:|---|---|
| [Sycnex/Windows10Debloater](https://github.com/Sycnex/Windows10Debloater) | 18,790 | MIT | 已归档（2023） |
| [LeDragoX/Win-Debloat-Tools](https://github.com/LeDragoX/Win-Debloat-Tools) | 6,327 | MIT | 已归档（2026-10） |
| [W4RH4WK/Debloat-Windows-10](https://github.com/W4RH4WK/Debloat-Windows-10) | 6,128 | Beerware | 已归档；许可证也不在白名单 |
| [petrroll/PowerSwitcher](https://github.com/petrroll/PowerSwitcher) | 466 | MIT | 已归档 |

---

## 3. MCP 邻域（全部不达 star 门槛 → 只作参考 / 先例）

按 18 组「调优 / 硬件 / 系统 + MCP」关键词搜索，MCP 相关的系统类项目只有 24 个命中，**最大的 8 星**：

| 项目 | ★ | 许可证 | 语言 | 说明 |
|---|---:|---|---|---|
| [RandyNorthrup/win32-mcp-server](https://github.com/RandyNorthrup/win32-mcp-server) | 8 | MIT | Python | Windows 自动化 MCP server |
| [Xiaobocai08/system-informer-mcp](https://github.com/Xiaobocai08/system-informer-mcp) | 7 | other | C | 原生 C 的 Windows 系统信息 MCP |
| [carterlasalle/system_information_mcp](https://github.com/carterlasalle/system_information_mcp) | 6 | MIT | Python | 开发环境信息 |
| [DrDexter6000/windows-agent-orchestrator](https://github.com/DrDexter6000/windows-agent-orchestrator) | 3 | Apache-2.0 | JavaScript | Windows 优化 MCP server + CLI |
| [Iwamoto-Ai/pc-system-info-mcp](https://github.com/Iwamoto-Ai/pc-system-info-mcp) | 1 | Apache-2.0 | PowerShell | CPU/GPU/RAM/风扇/磁盘 信息 MCP |
| [Iwamoto-Ai/HW_Monitor_MCP-Server](https://github.com/Iwamoto-Ai/HW_Monitor_MCP-Server) | 1 | Apache-2.0 | Python | 硬件监控 MCP |
| [inflearner0/SystemInformer-MCP-Server](https://github.com/inflearner0/SystemInformer-MCP-Server) | 1 | MIT | Python | 把 System Informer 暴露成 MCP |
| [abmorrill4/system-monitor](https://github.com/abmorrill4/system-monitor) | 0 | MIT | Rust | 本地系统/硬件监控 MCP |

**性能 MCP 先例**（上一轮扫到的，非调优类）：

| 项目 | ★ | 许可证 | 说明 |
|---|---:|---|---|
| [tooluse-labs/wpa-mcp](https://github.com/tooluse-labs/wpa-mcp) | 18 | Apache-2.0 | ETL（.etl）分析 MCP：CPU、调度等待、IO 等 |
| [graphsignal/graphsignal](https://github.com/graphsignal/graphsignal) | 279 | Apache-2.0 | GPU Profiler for AI agents |
| [lucifer1004/VeloQ](https://github.com/lucifer1004/VeloQ) | 132 | MIT | agent-friendly 的 GPU profile 查询 CLI |
| [Imanity-Software/spark-profiler-mcp](https://github.com/Imanity-Software/spark-profiler-mcp) | 8 | MIT（LICENSE 原文；GitHub 未识别） | Spark Profiler MCP |

**结论**：系统调优方向的 MCP 生态近乎空白，没有任何项目达到 300/1000 star 门槛；
没有现成可依赖的「调优 MCP」——这既是空白也是 PEA 的机会。

---

## 4. 许可证变更记录（2026-12-18：MIT → GPL-3.0-or-later）

- **决定**：PEA 自身由 MIT 改为 **GPL-3.0-or-later**（不是 AGPL；见 ADR-0006）。§2.1 第三列已按新政策更名为「GPL-3.0-or-later 下」。
- **放开**：§2.1 里 **GPL-3.0 的 11 个项目**（Atlas、hellzerg/optimizer、g-helper、optimizerDuck、memreduct、windhawk、bleachbit、LenovoLegionToolkit、sparkle、intel-undervolt、stutter-guard）现在可以合法组合；**AGPL-3.0 的 `privacy.sexy`** 可组合但整体须按 AGPL-3.0 分发（需单独评审）。
- **仍不可**：GPL-2.0-only（ExplorerPatcher、CoreFreq、LenovoLegionLinux、VerySleepy）；PolyForm Shield（Winhance）、CC BY-NC-SA（CoreCycler）、无许可证（LiteMonitor、SophiApp、PC-Optimization-Hub）、许可不明（FanControl）、CDDL（inferno）。MPL-2.0（LibreHardwareMonitor）需逐案确认。
- **许可放开 ≠ 适合 MCP**：这些 GPL-3.0 项目大多是大块 GUI / 系统镜像 / 托盘工具，不能直接变成 MCP 工具；MCP 可编排的仍是 §1 那批预选项目（以 MIT 的 PowerShell 脚本为主，另有 Apache-2.0 的 BCUninstaller；**预选项不变**）。
- 已发布的 `@hikarifly/pea@0.2.0-dev.0 / dev.1` 仍是 MIT（已分发副本不可撤回）；npm 新版本 **0.2.0-dev.2** 起为 GPL-3.0-or-later；`pyproject.toml` 的 Python 包许可同步改为 GPL-3.0-or-later。
- 注：PEA 已**间接**受益于 G-Helper 的知识（经 MIT 的 asus-readonly-mcp，见 §2.1.1）；那是「读 GPL 项目、独立重写」的先例，不是复制代码。

---

## 5. 数据来源与核实方式

- 搜索：`gh search repos "<关键词>" --sort stars --limit 25~30`（关键词与 topic：windows optimization / tweaks / debloat / gaming optimizer / undervolt / power plan / fan control / hardware monitor / ryzen / tuning …）。
- 核实：`gh api repos/{owner}/{repo}`（stars / license.spdx_id / language / archived / pushed_at），
  `NOASSERTION` 项用 `gh api repos/{owner}/{repo}/license` 读原文确认（Winhance→PolyForm Shield、optimizerDuck→GPL-3.0、CoreCycler→CC BY-NC-SA、W4RH4WK→Beerware、FanControl→other）。
- 原始抓取结果在本地 `.scratch/`（已被 `.gitignore` 忽略，不入库）。
