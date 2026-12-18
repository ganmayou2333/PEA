# PEA 设计契约

> 状态：**已定稿**（2026-12-12，5 项未决项已确认；2026-12-18 增补 §2.2.1 调优决策 T1–T4）
> 本文是决策的单一事实来源。每条决策都注明「为什么」，不是「做什么」——做什么在 `architecture.md` 与 `tools.md`。
> 编号中带 † 的条目在对话中有过旧称，已统一编号。

## 1. 定位与非目标

PEA（Performance Engineering Assistant）是 Windows 上的**性能分析层**，与已有两层并列：

```
argus        监控层：整机指标 + 逐进程历史（二进制，无源码，只读）
rea          逆向层：二进制/托管/网页逆向
pea          分析层：把可观察现象变成可引用证据 + 可追溯判定      ← 本项目
```

**非目标**

- 不是任务管理器：不提供实时 UI、不做常驻托盘监控（那是 argus 的活）。
- 不是采集内核：不实现 ETW consumer、不实现栈回溯（见 ADR-0001）。
- 不是自动优化器：不杀进程、不改优先级、不注入、不「一键加速」。
- 不是数据仓库：不做长期指标存储与时序数据库（argus 已经有历史记录）。

## 2. 决策

### 2.0 上游服务（本机已经存在，PEA 不重造）

PEA 是分析层，它的数据来自这五个来源。**四种传输、两种形态**，其中 GamePP 是直接读文件而不走 MCP。

| 服务 | 传输 | 提供什么 | PEA 用它做什么 |
|---|---|---|---|
| **argus** | stdio：`argus.exe --mcp`（路径由 `PEA_ARGUS_EXE` 指定） | 整机指标、逐进程占用、历史记录 | CPU/内存/磁盘/GPU 占用与历史回溯；`Machine` 目标的主数据源 |
| **asus** | stdio：`python -m asus_readonly_mcp`（venv 由 `PEA_ASUS_ROOT` 指定） | 10 个只读 EC 工具：温度、CPU/GPU/系统风扇转速、风扇曲线、电源模式、GPU 模式、电池健康、充电上限、聚合快照 | **温度墙 / 功耗墙 / 风扇策略**归因——这是纯软件指标解释不了的 |
| **nvidia-app** | streamable-http：`http://127.0.0.1:13508/mcp` | 12 个工具：当前游戏（名称/PID/全屏）、驱动状态与更新建议、游戏库、Battery Boost / Whisper Mode、性能统计覆盖层开关 | 游戏进程识别、驱动侧因素、GPU 侧设置对性能的影响 |
| **GamePP** | 直读文件（不是 MCP）：`%LOCALAPPDATA%\GamePP\common\Data\GamePP5.dll` | 每场游戏的逐帧 FPS/帧时间/温度/频率/功耗 | 游戏历史帧时间、1% low、卡顿帧 |
| github / microsoft-learn | stdio / http | 代码搜索、微软文档 | **仅开发期研究**，不进运行时依赖 |

两个约束：

1. **asus 与 nvidia-app 只读使用**。asus 的 `get_fan_curve` 需要管理员授权，PEA 默认不请求；nvidia-app 有 6 个会改状态的工具（`set_game_optimization`、`launch_application`、`overlay_configure_*`），PEA **一律不调用**——违反第 11 条（破坏写全禁）。
2. **上游不可用时必须降级而不是失败**：asus 缺失 → 温度/功耗归因变成 `Unknown`；nvidia-app 缺失 → 游戏识别退回进程名匹配。

### 2.1 范围与形态

| # | 决策 | 为什么 |
|---|---|---|
| 1 | 范围三层全要：进程剖析 + 整机历史 + 产物离线分析，做成 REA 式平台 | 三层共享同一套 Target/Evidence/Verdict 骨架，分开做会重复三遍 |
| 2 | 只编外层：驱动 wpr/wpaexporter、PresentMon、dotnet-trace、PerfView、py-spy、procdump；自己只解析与推理。**永不自己解析 .etl** | 见 ADR-0001 |
| 3 | PEA 自己当 MCP 客户端：惰性 spawn `argus`、`asus`（stdio），连接 `nvidia-app`（streamable-http 127.0.0.1:13508），长驻、退出时关闭 | 一个 server 回答全部问题；避免让 agent 在多个 server 之间手工拼数据 |
| 4 | 会话：REA 式单目标绑定，Target 四类（活进程 / 产物文件 / 本机 / 游戏会话） | 见 ADR-0002 |
| 5 | Provider 按运行时/目标类型路由 | 类比 REA 按文件格式选 Ghidra/JADX；平台不预设用户分析什么 |

### 2.2 输出与判定

| # | 决策 | 为什么 |
|---|---|---|
| 6 | 双层输出：事实层（Evidence + Coverage + Unknown）+ 判定层（Rule → Verdict，必须引用 Evidence ID，证据不足必须明说） | 见 ADR-0003 |
| 7 | Rule 写成 Python 函数 + 声明式元数据（id、所需 Evidence、阈值、结论模板），不外置 YAML | 真实规则需要多证据交叉与时序，YAML 表达不出 |
| 8 | v0.1 覆盖能力域：CPU 采样 / 线程阻塞 / 内存 GC / GPU 帧时间 / 整机历史 / 启动 IO / 基准回归；**网络不做；功耗温度不设独立能力域**，但 `diagnose` 的 Rule 可以使用 argus（packageCelsius/packageWatts/thermalThrottling）与 asus（CPU/GPU 温度、风扇转速、电源模式）做温度墙/功耗墙/降频归因 | 温度墙是「游戏后半段越来越卡」的头号原因，但为它单开一个能力域不值得；它天然属于判定层的输入 |
| 9 | 可视化为自包含 SVG/HTML（火焰图、帧时间曲线、线程时间线），同时导出 speedscope / Chrome trace JSON | 性能结论离开图基本无法判断；标准格式让别人也能复查 |
| 10 | 数据源：游戏帧数据读 GamePP5.dll（SQLite），不自己采 | 见 ADR-0004 |

### 2.2.1 系统调优检查（只读，2026-12-18 增补）

| # | 决策 | 为什么 |
|---|---|---|
| T1 | 新增 `tuning_catalog` / `tuning_audit` 两个只读工具：只做「体检 + 文字建议」，**不提供一键应用/修复** | 第 11 条「破坏写全禁」；调优工具都会改系统状态，PEA 只当知识库与只读检查器 |
| T2 | 知识来源 = `docs/tuning-oss-candidates.md` 的预选项：`SOURCES` 登记 10 个 MIT / Apache-2.0 项目（9 MIT + 1 Apache-2.0）；当前 14 个检查项引用其中 7 个（Win11Debloat / winutil / Sophia Script / GamingPCSetup / simeononsecurity / Bloatynosy / Dism++），RemoveWindowsAI / BCUninstaller / nvidiaProfileInspector 已登记但暂无检查项引用；只借 tweak 思路、注册表位置与只读探测方法，不复制代码、不引入依赖 | 见 ADR-0006 的许可政策；预选清单已在 `THIRD_PARTY_NOTICES.md` 登记出处 |
| T3 | 四态（仅 `tuning_audit` 评估；catalog 不含实时读数）：`ok`（符合建议）/ `differs`（与建议不同 → 附 `advice`）/ `unknown`（注册表值读不到或探测失败/返回 `unknown` → 附 `unknown_reason`，不下结论，写入 Evidence 的 `unknowns`；自启动项部分来源读不到时仍为 `info`，但标注结果可能不完整）/ `info`（无建议期望值，仅报告、不判对错） | 同第 6 条：证据不足必须明说 |
| T4 | 每次有效的 `tuning_audit` 记一条 `tuning.audit` Evidence：result 含 `platform` / `category` / `read_only` / `summary` / `checks` / `sources` / `policy`，coverage 含 `checks_total` / `checks_readable` / `writes_performed=false`，status 为 `unknown` 的检查逐项登记进 `unknowns`（kind `tuning_check_unreadable`）；非法 `category` 返回 `invalid_argument`，不产生 Evidence；`tuning_catalog` 只列定义、不含实时读数，不记 Evidence | 同第 6 条：审计结果是可引用、可复查的事实层；静态目录不是一次观察 |

### 2.3 安全与资源

| # | 决策 | 为什么 |
|---|---|---|
| 11 | 采集写允许（开 ETW 会话、spawn 采集器、attach 采样、抓 dump），**破坏写全禁**（不杀进程、不挂起、不改优先级/亲和性、不注入、不改注册表） | 采集本身就必须改系统状态；但破坏性动作的收益远小于事故成本 |
| 12 | 所有会改状态的工具显式标注 effect；MCP annotations 用 readOnlyHint/destructiveHint 如实填写 | 客户端可据此决定是否提示用户 |
| 13 | 强生命周期：所有采集会话、子进程、临时文件登记在会话账本；close 时逐个确认释放并上报残留；启动时扫描上次崩溃遗留的 ETW 会话与孤儿进程 | ETW 会话泄漏会持续拖慢整机且下次同名会话开不起来 |
| 14 | 产物存储：`%LOCALAPPDATA%\PEA\profiles\<id>\`（原始文件 + 元数据 + 解析结果 + 图），可跨会话引用与 diff；根路径可用 `PEA_PROFILES_DIR` 覆盖 | 基准回归与事后复查都要求原始数据可回溯 |

### 2.4 工程

| # | 决策 | 为什么 |
|---|---|---|
| 15 | Python 3.11+，src 布局 + pyproject + ruff + pytest + pyright basic | 与本机已有四个 MCP 项目一致；编排+解析是 Python 的强项 |
| 16 | 集成：`python -m pea mcp`（stdio），登记进 `~/.dsh/cordis.patch.yml` | 与 argus 同构 |
| 17 | 命名：PEA / 包名 `pea` / 命令 `pea mcp` | 与 REA 只差一个字母，位置关系一眼可见 |
| 18 | v0.1 验收：用真实对局端到端跑通一次诊断，产出带 Evidence ID 的 HTML 报告 | 可观察、可复现，不是「工具能启动」这种自欺标准 |
| 19 | 测试：真实样本作 fixture，采集层可 mock；解析层与规则层全部离线可测 | 性能工具没有 oracle，只能把「可测的部分」与「不可测的部分」分开 |

### 2.5 开源复用 †

| # | 决策 | 为什么 |
|---|---|---|
| 20 †(17) | 允许基于 GitHub 开源项目二次改写 | 减少重复造轮子 |
| 21 †(18) | **（2026-12-18 修订）PEA 自身改为 GPL-3.0-or-later**。第三方只收与 GPL-3.0-or-later 兼容的许可：MIT / Apache-2.0 / BSD / ISC / 0BSD / Unlicense / PSF / GPL-3.0 / LGPL-3.0；AGPL-3.0、MPL-2.0 需单独评审；GPL-2.0-only、CDDL、PolyForm Shield、CC BY-NC-SA、无许可证 仍禁止 | 见 ADR-0006（取代 ADR-0005 的白名单部分） |
| 22 †(19) | star ≥ 1000；或 ≥ 300 且近 180 天有提交；archived 不选。≤200 行算法片段不卡 star，只查许可证与溯源 | 单一阈值会误杀小而精的工具 |
| 23 | 溯源：每个项目在 `docs/third-party-inventory.md` 与 `THIRD_PARTY_NOTICES.md` 留 repo + commit + 许可证 + 改动摘要 | 可审计 |
| 24 †(复用形式) | 三档优先：原样依赖/子进程 > fork 到 `vendor/<name>/` pin commit > 绝不贴进 `src/pea/` 主包 | 降低上游漂移与许可证污染风险 |
| 25 | **清单先行**：开发前先产出全部第三方清单交人工审核，通过后才允许写代码 | 用户明确要求 |
| 26 | **文档先行**：GLOSSARY + ADR + design + architecture + tools + licensing + inventory 定稿后才开始行动 | 用户明确要求 |

## 3. 默认参数（2026-12-12 定稿）

| 项 | 定稿值 | 为什么 |
|---|---|---|
| 27 | CPU 采样：默认 30s，上限 5min，采样率交给 wpr 预设 | 30s 足够暴露稳定热点；5min 上限防止一次采集吃掉磁盘与耐心 |
| 28 | 符号：默认仅本地 PDB；Microsoft/私有符号服务器需显式开关（联网+下载） | 默认联网会让一次普通调用变成不可预期的长时间阻塞 |
| 29 | launch 时默认录整个进程树（launcher + 主进程 + 反作弊） | 现代游戏单进程采样几乎必然漏掉真正的热点 |
| 30 | 工具名不加前缀，`pea` 即命名空间 | 与 REA 的 `open_binary` 一致；前缀在 22 个工具规模下只是噪音 |
| 31 | GamePP 严格只读，且只读 `common\Data\*.dll`，不碰 `UserData` / `Apps` | UserData 是浏览器 profile（含 Cookie），Apps 是应用包，都不该被分析工具触碰 |

## 4. 拒绝码约定（草案）

所有失败必须可机器判别，不得只返回人类可读字符串。

| code | 含义 |
|---|---|
| `target_not_opened` | 当前会话没有绑定目标 |
| `target_busy` | 目标已被其他会话或本会话的另一次采集占用 |
| `target_not_found` | 指定的目标不存在（PID 已退出、文件不存在、进程名不唯一） |
| `evidence_not_found` | 引用的 Evidence 不在当前会话里 |
| `provider_unsupported` | 该目标类型没有可用 Provider |
| `toolkit_missing` | 外部采集器未安装/不可执行 |
| `toolkit_failed` | 外部采集器执行失败（附退出码与 stderr 尾部） |
| `upstream_unavailable` | 上游服务（argus/asus/nvidia-app）连不上 |
| `insufficient_evidence` | 判定所需 Evidence 不足（附缺失项清单） |
| `artifact_not_found` | Artifact ID 不存在 |
| `invalid_argument` | 入参不合法（附 allowed 列表） |
| `not_implemented` | 工具已注册但实现未到（附 milestone） |
| `internal_error` | 未预期异常（边界层兜住，附 type 与 message） |
| `license_policy_blocked` | 拟引入的第三方项目违反许可证/star 政策 |
| `resource_leaked` | 会话关闭后仍有未释放资源（附残留清单） |
