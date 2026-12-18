# PEA 自身许可改为 GPL-3.0-or-later；第三方政策改为 GPL 兼容

- 日期：2026-12-18
- 状态：已采纳（用户决定）
- 取代：[ADR-0005](./0005-oss-whitelist-and-vendoring.md) 中的「许可证白名单」部分；star 门槛、复用三档、溯源要求继续有效。

## 决定

PEA 自身许可由 **MIT** 改为 **GPL-3.0-or-later**（GNU GPL v3.0 or later，SPDX `GPL-3.0-or-later`）。
第三方引入政策由「只准宽松白名单」改为「**与 GPL-3.0-or-later 兼容**」。

- 已发布的版本（源码历史、npm `@hikarifly/pea@0.2.0-dev.0 / 0.2.0-dev.1`）保持 MIT：已分发副本的授权不可撤回。
- 新版本（npm `0.2.0-dev.2` 起）为 GPL-3.0-or-later。

## 理由

1. **打开 GPL-3.0 生态**：此前被白名单挡住的 GPL-3.0 项目（Atlas-OS、g-helper、optimizer、optimizerDuck、memreduct、windhawk、bleachbit 等）现在可以合法组合/借用。
2. **copyleft 防白嫖**：别人分发修改版或做闭源工具时必须开源相应部分。
3. **选 GPL 而不是 AGPL**：PEA 是本地 stdio MCP server，GPLv3 的义务已经够用；AGPL §13 额外约束网络服务，会进一步缩小采用面（上次讨论的结论）。

## 影响

- 允许的第三方许可：MIT / Apache-2.0 / BSD-2 / BSD-3 / ISC / 0BSD / Unlicense / PSF-2.0 / **GPL-3.0(-or-later)** / LGPL-3.0。
- **需单独评审**：AGPL-3.0（组合会使整体按 AGPL-3.0 分发）、MPL-2.0（需确认无 “Incompatible With Secondary Licenses” 声明）。
- **仍禁止**：GPL-2.0-only、CDDL、PolyForm Shield、CC BY-NC-SA、SSPL/BUSL/Elastic、无许可证、许可不明。
- 仍是「读 GPL 项目了解接口事实 → 独立重写实现」的路线合法（先例：`asus-readonly-mcp` 参考 G-Helper 的公开 ACPI 知识，MIT 实现）。
- 文档同步：`LICENSE`、`pyproject.toml`、`npm/package.json`、`README.md`、`docs/index.html`、`docs/licensing.md`、`docs/design.md`（设计契约第 21 条）、`docs/third-party-inventory.md`、`docs/tuning-oss-candidates.md`。
- npm 旧版（0.2.0-dev.0 / dev.1）无法更改，仍是 MIT；`@hikarifly/pea` 新版本开始为 GPL-3.0-or-later。

## Consequences

- 任何新依赖仍走 `docs/licensing.md` 流程（登记 → 许可证检查 → 人工同意）。
- 引入 AGPL/MPL 需用户明确同意，并在 `licensing.md` 记录。
- 以后若接受外部贡献，需要 CLA/DCO 才能保留换许可或双许可的空间。
