# CHANGELOG

## 未发布 — 系统调优只读检查（tuning_catalog / tuning_audit）（2026-12-18）

按 `docs/tuning-oss-candidates.md` 的**预选开源项目**的 tweak 知识（`SOURCES` 登记 10 个 MIT / Apache-2.0 项目：9 MIT + 1 Apache-2.0；当前 14 个检查项引用其中 7 个，RemoveWindowsAI / BCUninstaller / NVIDIA Profile Inspector 已登记但暂无检查项引用），
新增第 21、22 个 MCP 工具 —— **只读检查 + 文字建议，不写注册表、不改服务**（遵守「破坏写全禁」）。

### 新增

- `src/pea/tuning.py`：14 个调优检查项（gaming 6 / visual 3 / system 2 / services 2 / security 1），风险等级 low 11 / medium 2 / high 1；四态 `ok` / `differs` / `unknown` / `info`（仅 `tuning_audit` 评估，`tuning_catalog` 只列定义、不含实时读数）。
  每项标注知识来源 id（`sources`；顶层 `sources` 给出 repo / url / license）、风险等级、注册表路径（`power_plan` / `startup_entries` 是只读探测项，没有注册表路径）；读不到或探测失败就是 `unknown`，不下结论（`startup_entries` 仅在全部来源都读不到时才是 `unknown`，部分来源读不到时仍为 `info`，但会标注结果可能不完整）。
  - gaming：Game Mode、Game DVR（后台录制）、HAGS、鼠标加速、NetworkThrottlingIndex、当前电源计划（info）
  - visual：透明效果、VisualFXSetting、MinAnimate
  - system：后台应用、开机自启动项（info，Run 键 + 启动文件夹）
  - services：SysMain、DiagTrack（均为 info：只报告启动类型，不判对错）
  - security：内存完整性 HVCI（info，高风险安全取舍，不建议关）
- `src/pea/mcp_tools/tuning.py`：`tuning_catalog(category="all")`（列检查项 + 出处 + 建议，不产生 Evidence）、`tuning_audit(category="all")`（只读审计，产生 `tuning.audit` Evidence，unknown 写入 unknowns，coverage 标 `writes_performed=false`）；均标注 `read_only_hint=true`，非法 `category` 返回 `invalid_argument`。
- 新增 `tests/test_tuning.py`（23 个测试，含 1 组参数化：注册与只读标注、catalog/audit 的 category 过滤、四态、unknown → unknowns、probe 分支与失败、异常边界）；`tests/test_smoke.py` 登记新工具。
- 文档同步：`docs/tools.md` 新增 §11 系统调优、`docs/tools-inventory.md` 重新生成（22 个工具）、`docs/design.md` §2.2.1、README、`docs/index.html`（22 个工具 + 调优两行）、GLOSSARY（Tuning Check）、THIRD_PARTY_NOTICES、`docs/tuning-oss-candidates.md` 标注已落地为知识来源。

### 本机实测

`tuning_audit("all")`：14 项 → `ok 4 / differs 3 / unknown 2 / info 5`（mouse_acceleration、transparency、window_animations 与建议不同；visual_fx、background_apps 读不到 → unknown）。

## 未发布 — 许可证变更为 GPL-3.0-or-later（2026-12-18）

- **PEA 自身许可从 MIT 改为 GPL-3.0-or-later**（GNU GPL v3 or later）。`LICENSE`（GPL-3.0 全文 + 版权声明）、`pyproject.toml`、`npm/package.json`、`README.md`、`docs/index.html` 徽章同步。
- 已发布的 `@hikarifly/pea@0.2.0-dev.0 / dev.1` 保持 MIT（已分发副本不可撤回）；npm 新版本 `0.2.0-dev.2` 起为 GPL-3.0-or-later。
- 第三方引入政策从「宽松白名单」改为「**GPL-3.0-or-later 兼容**」：新增可组合 GPL-3.0 / LGPL-3.0；AGPL-3.0、MPL-2.0 需单独评审；GPL-2.0-only、CDDL、PolyForm Shield、CC BY-NC-SA、无许可证、许可不明 仍禁止。见 `docs/licensing.md`、新增 `docs/adr/0006-relicense-gpl-3.0-or-later.md`（ADR-0005 标记 superseded）；`docs/design.md` 决策 21 修订。
- `docs/tuning-oss-candidates.md`：按新政策重算——GPL-3.0 的 11 个调优项目可组合（Atlas / g-helper / optimizer / optimizerDuck / memreduct / windhawk / bleachbit / LenovoLegionToolkit / sparkle / intel-undervolt / stutter-guard），AGPL-3.0 的 privacy.sexy 需整体按 AGPL；其余仍排除。

## 0.2.0.dev0 — ETW 提权链路与环境归因（2026-12-12）

主题：把「原生进程采不到」这件事从「需要管理员，算了」变成一条**能走通、且说实话**的链路，
并把掉帧归因从「帧时间右尾」扩到「内存 / GPU / CPU 哪一侧还有余量」。

### 新增

- **第 20 个工具 `import_cpu_profile(path, seconds=0)`**：把已采到的 `.etl` 导出成 CSV 并折叠。
  导出与解析**不需要管理员**，只有 wpr 采集需要。
  - 有可用调用栈 → 函数级热点；
  - 栈帧未解析（实测导出的是 `[Root]` / `n/a`）→ **退回逐进程 CPU 占比**，
    并在 `unknowns` 里写明 `stack_level_unavailable`，绝不把进程级占比冒充函数级热点。
- **CLI `pea etw-capture --seconds N --out DIR`** 与 **`scripts/etw_capture.ps1`**（自弹 UAC）：
  解决「MCP server 以普通用户运行，wpr 起不了 ETW 会话」的断点；采集完把 `.etl` 路径打印出来。
- **3 条环境归因规则**（都只依赖 `frames.stats`，confidence 一律 `derived`）：
  | 规则 | 阈值 | 说的事 |
  |---|---|---|
  | `memory_pressure_stall` | 内存均值 ≥ 90% + 帧时间右尾 | 换页在制造毫秒级空档 |
  | `gpu_headroom_stall` | GPU 均值 ≤ 60% + 帧时间右尾 | 瓶颈不在显卡算力 |
  | `cpu_bound_stall` | CPU 均值 ≥ 90% + 帧时间右尾 | 先查线程/后台争抢 |
- `src/pea/etw.py`：wpaexporter 调用、profile 发现（`PEA_WPA_PROFILE` 可覆盖）、
  CSV → `StackSet` 折叠，以及「栈不可用就降级」的判定。
- **工具清单自动生成**：`scripts/gen_tools_doc.py` 从 `build_server().list_tools()` 导出
  `docs/tools-inventory.md`（20 个工具，含签名 / 作用 / MCP 标注 / 分类）。
  `--check` 会同时校验清单是否最新、`docs/tools.md` 是否漏写或多写了工具（计划中的 v0.2 工具不计入）。

### 修复

- 仓库公开前脱敏：去掉写死的本机路径（argus / asus / WPT / Python），
  改为 `PEA_ARGUS_EXE` / `PEA_ASUS_ROOT` / `PEA_WPT_DIR` 环境变量解析，
  缺省走 `PATH` 与 WPT 常见安装位置；`etw_capture.ps1` 的 Python 解释器也改为 `-Python` 参数。
- 新增 [MIT LICENSE](./LICENSE)，`pyproject.toml` 补 `license` 与 classifiers。
- `machine_history` 绑定的是 `game_session` 时，未显式给时间就用**这局游戏的时间窗**；
  会话没结束则写入 `session_end_unknown`。此前会把几小时后才出现的高温事件算到这局头上。
- `thermal_peak` 在「会话未结束」时，结论里明确提示无法确认该事件发生在游戏期间。
- `diagnose` 的工具描述不再写「里程碑 1 尚无规则」；`hotspots` 的缺栈提示改为指向
  `etw-capture` / `import_cpu_profile`。
- ruff 排除 `.scratch/`（临时探针脚本），恢复仓库根目录 `ruff check .` 全通过。

### 实测

- 提权 `wpr -start CPU -filemode` 成功产出 ETL；`wpaexporter -profile Catalog\\HtmlResponsivenessAnalysis.wpaprofile`
  导出 `CPU Usage (Precise) By Process` 等 CSV。
- `import_cpu_profile` 在真实 ETL 上跑通：65 个进程、Idle 62.6% / MiniMax Code 9.1% / DSH 3.7%，
  `level=process`，`unknowns` 明确记录栈不可用。
- 端到端（Endfield 12-12 那局）：`diagnose` 4 条命中（`gpu_headroom_stall` / `memory_pressure_stall` /
  `stutter_tail` / `thermal_peak`）+ 2 条 inconclusive，HTML 报告 12 KB。

### 质量门禁

- `ruff check .` / `ruff format --check .` 全通过；`pyright` 0 errors
- `pytest` 31 passed；`proto_smoke` 全部通过（工具数 19 → 20）

## 0.1.0.dev0 — 预览版（2026-12-12）

首个可用的 PEA 预览。目标不是「功能齐全」，而是把**证据 → 判定 → 可追溯报告**这条路先跑通，
并且让每一条能力缺口都诚实可见。

### 新增

- **19 个 MCP 工具**（design 里的 v0.1 清单 + `compare_profiles`）
  - 目标/会话：`open_target` `target_info` `close_target`
  - 采集：`capture_cpu_profile`
  - 分析：`hotspots` `call_tree` `frames_summary` `compare_profiles`
  - 历史：`machine_history` `game_sessions` `game_session_stats`
  - 判定：`diagnose` `rules_list`
  - 证据：`list_evidence` `read_evidence`
  - 报告：`export_report`
  - 剧本：`workflow_list` `workflow_render`
  - 维护：`doctor`
- **3 条判定规则**：`stutter_tail`、`thermal_peak`、`stutter_with_heat`
- **三类数据源**：GamePP SQLite（游戏历史）、argus（整机历史，MCP 上游）、dotnet-trace（进程采样）
- **报告出图**：内联 SVG 的帧时间曲线（含 p50/p99 参考线与卡顿红点）与热点条形图；
  三态判定（`verdicts` / `skipped` / `inconclusive`）
- **强生命周期**：会话资源账本、`close_target` 残留上报、上游子进程 atexit 收尾、`doctor` 扫描遗留 ETW 会话

### 实测通过

- `selftest` 5/5、`pytest` 25/25、`proto_smoke` 19 PASS / 0 FAIL（真起子进程走完整 MCP 协议）
- `ruff check` + `ruff format --check` 全通过；`pyright` 0 errors
- 全部依赖许可证经 `importlib.metadata` 实测（mcp/pydantic MIT、psutil BSD-3、pywin32 PSF、platformdirs MIT；dev: pytest MIT、pytest-asyncio Apache-2.0、ruff/pyright MIT）
- 真实对局端到端：GamePP 会话 → 帧统计（p50 19.5ms / p99 58.4ms / 1% low 17.1fps）→ argus 历史 → 判定 → HTML 报告
- 真实进程采样：.NET 目标 → `dnbusy!P.Hot(int32)` 100% → 调用树 `P.Main()`

### 已知限制（都是实测出来的，不是猜测）

| 限制 | 原因 | 影响 |
|---|---|---|
| 原生程序 / 游戏进程无法采样 | ETW 需管理员，`wpr -start` 返回 `0xc5585011` | 原生目标的 `capture_cpu_profile` 返回 `needs_elevation` |
| Python 目标无法采样 | `py-spy 0.4.4` 不认识 Python 3.14 | 返回明确错误与替代方案 |
| ETL 解析未验证 | 需要管理员权限实测 wpaexporter profile 组合 | ETL 可落盘，但不产出调用栈 |
| 依赖 star 未全部取到 | GitHub API 限流 + 页面被中间设备截断 | 已装依赖的 star 取到即记录；license 以包元数据为准 |
| numpy / inferno 未独立核验 | 未引入（暂缓/不用） | 只记录上游声明，不是依赖 |
| GamePP 最近一场常为「未结束」 | 游戏未正常退出时 `endtime` 为空 | 时长与采样间隔进 `Unknown`，不做推断 |

### 质量门禁

- `ruff check` 与 `ruff format --check`：**全通过**
- `pyright`（basic）：**0 errors / 0 warnings**
- `doctor` 现在会报提权状态（`elevation.is_admin` / `etw_available`），ETW 缺口一眼可见

### 设计约束（不可协商）

1. 不自己解析 `.etl`
2. 不做破坏性操作（不杀进程、不挂起、不改优先级、不注入）
3. 判定必须引用证据 ID；证据不足或时间窗不重叠时，必须说「不下结论」
