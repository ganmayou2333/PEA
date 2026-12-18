# 许可证与第三方引入政策

> 本文是硬约束。任何与本文冲突的做法都是 bug。
> **2026-12-18：PEA 自身从 MIT 改为 GPL-3.0-or-later**（见 [ADR-0006](./adr/0006-relicense-gpl-3.0-or-later.md)）。第三方引入政策随之由「宽松白名单」改为「GPL-3.0-or-later 兼容」。

## 0. PEA 自身的许可证

- 自 **2026-12-18** 起：**GPL-3.0-or-later**（GNU General Public License v3.0 or later），SPDX `GPL-3.0-or-later`；全文见 [`LICENSE`](../LICENSE)。
- 此前已发布的版本（源码历史、npm 上的 `@hikarifly/pea@0.2.0-dev.0 / 0.2.0-dev.1`）保持当时各自的 **MIT** —— 已分发副本的授权不可撤回。
- 新版本 / 新分发按 GPL-3.0-or-later 执行；修改后分发或提供网络服务时须遵守 GPLv3 的源码提供义务。

## 1. 可与 GPL-3.0-or-later 组合的第三方许可

| 许可证 | SPDX | 允许用作依赖 | 允许二次改写 | 备注 |
|---|---|---|---|---|
| MIT | `MIT` | ✅ | ✅ | 保留版权与许可声明 |
| Apache-2.0 | `Apache-2.0` | ✅ | ✅ | 保留 NOTICE |
| BSD-2-Clause | `BSD-2-Clause` | ✅ | ✅ | |
| BSD-3-Clause | `BSD-3-Clause` | ✅ | ✅ | |
| ISC | `ISC` | ✅ | ✅ | |
| 0BSD | `0BSD` | ✅ | ✅ | |
| Unlicense | `Unlicense` | ✅ | ✅ | |
| Python Software Foundation | `PSF-2.0` | ✅ | ✅ | |
| GPL-3.0 / GPL-3.0-or-later | `GPL-3.0-or-later` | ✅ | ✅ | 同类 copyleft；组合作品整体仍为 GPL-3.0-or-later |
| LGPL-3.0 | `LGPL-3.0` | ✅ | ✅ | 可按 GPLv3 使用；保留声明 |
| AGPL-3.0 | `AGPL-3.0` | ⚠️ 需单独评审 | ⚠️ | 可组合，但 **组合作品须整体按 AGPL-3.0 分发**（触发 §13 网络条款）——非经用户明确同意不得引入 |
| MPL-2.0 | `MPL-2.0` | ⚠️ 需单独评审 | ⚠️ | 与 GPLv3 兼容，前提是未声明 “Incompatible With Secondary Licenses”；逐案确认 |

## 2. 仍然禁止

| 许可证 | 为什么禁 |
|---|---|
| GPL-2.0-only（或无法确认 `or-later` 的 GPL-2.0） | 与 GPL-3.0 不兼容（例：ExplorerPatcher、CoreFreq、pdbparse） |
| CDDL | 与 GPL 不兼容（例：`jonhoo/inferno`） |
| SSPL / BUSL / Elastic License / PolyForm Shield | 非 OSI，使用/商业限制不明确（例：Winhance = PolyForm Shield） |
| 无许可证（No license）/ 自定义 “All rights reserved” | 默认保留所有权利，不可用（例：PC-Optimization-Hub、SophiApp、hotspot、FlameGraph） |
| CC-BY-NC / CC-BY-NC-SA | 非商业限制，不适合代码（例：CoreCycler） |
| 许可不明（只有 release 仓库、找不到 LICENSE） | 无法确认授权（例：FanControl.Releases） |

## 3. star 与活跃度门槛

- **star ≥ 1000**；或
- **star ≥ 300 且近 180 天内有提交**；
- **archived 仓库不选**；
- 例外：**≤200 行的独立算法片段**不卡 star，只查许可证与溯源（例如火焰图布局算法）。

## 4. 复用形式（三档优先）

1. **原样依赖**：pip 包或被调用的外部可执行文件，一行不改。首选。
2. **fork 到 `vendor/<name>/`**：必须改时使用，pin 到具体 commit，写清改了什么、如何跟上上游。
3. **禁止**：把第三方代码直接贴进 `src/pea/` 主包——这会让溯源与升级同时失控。

**先例（读 GPL 项目 ≠ 复制 GPL 代码）**：`asus-readonly-mcp` 参考 G-Helper（GPL-3.0）公开的 ASUS ACPI 接口事实（寄存器、IOCTL、数据布局）后用独立 Python 实现、以 MIT 发布，未拷贝源码，并在 `docs/PROTOCOL.md` 保留 provenance。沿此原则：**只取接口事实、重新实现、保留溯源**。

## 5. 非开源的外部工具

部分 Toolkit 不是 GitHub 开源项目，而是系统组件或厂商工具。它们不适用本文的许可证条款，但必须单独标注：

| 工具 | 性质 | 处理 |
|---|---|---|
| `wpr.exe` / `wpaexporter.exe` | Windows ADK / 系统组件 | 允许调用，不打包分发；缺失时 `toolkit_missing` 并给安装指引 |
| `procdump.exe` | Sysinternals，专有 EULA | 允许调用，不打包；文档注明许可 |
| `PresentMon.exe` | MIT（Intel） | 允许，且可考虑 fork |
| GamePP 的 `GamePP5.dll` | 用户本机数据（不是软件） | 只读用户自己的数据，不随项目分发 |

**原则**：PEA 分发的只有自己的源码；所有 Toolkit 由用户本机安装。这条同时解决许可证与体积问题。

## 6. 引入流程

```
1. 在 docs/third-party-inventory.md 登记候选（repo、许可证、star、最近提交、用途、复用形式）
2. 跑 scripts/check_licenses.py 验证许可证在允许清单内（待建）
3. 人工审核通过（用户明确同意）
4. 落地：依赖写进 pyproject 的 dependencies 或 dev 组；fork 写进 vendor/ 并在 THIRD_PARTY_NOTICES.md 加条目
5. CI（后续）校验：依赖树里不存在禁止类许可证
```

**第 3 步没有通过，第 4 步不许开始。** 这是设计契约第 25 条。

## 7. THIRD_PARTY_NOTICES.md 条目格式

```md
## <项目名>
- Repo: <url>
- Commit: <sha>（fork 时必填）
- License: <SPDX>
- 用途: <一句话>
- 复用形式: 依赖 / vendor-fork
- 改动: <无 / 具体改了什么>
```

## 8. 已知会被卡掉的候选（记录在案，避免反复讨论）

| 候选 | 许可证 | 结论（2026-12-18 起，GPL-3.0-or-later 政策） |
|---|---|---|
| `fox-it/dissect`（ETW/注册表取证解析） | AGPL-3.0 | ⚠️ 未引入——可组合，但组合作品将整体变为 AGPL-3.0（需单独评审） |
| `pdbparse`（PDB 解析） | GPL-2.0 | ❌ 禁用（GPL-2.0-only 与 GPL-3.0 不兼容）；PDB 走 `DbgHelp` 系统 API |
| `hypothesis`（属性测试） | MPL-2.0 | ❌ 未引入（MPL-2.0 需逐案确认兼容声明） |
| `wpaexporter` | 专有（ADK） | ⚠️ 可调用，不可分发 |
| `procdump` | 专有（Sysinternals EULA） | ⚠️ 可调用，不可分发 |
| `microsoft/krabsetw` | MIT（LICENSE 原文） | ✅ 合规但未引入（不自建 ETW consumer） |
| `seerge/g-helper` 等 GPL-3.0 调优工具 | GPL-3.0 | ✅ 现可组合（见 [`tuning-oss-candidates.md`](./tuning-oss-candidates.md)）；注意它们大多是 GUI |

## 9. 变更记录

- 2026-12-18：PEA 自身 MIT → GPL-3.0-or-later；白名单口径改为 GPL-3.0-or-later 兼容（本页）。历史 ADR-0005 仍保留为当时决定。
