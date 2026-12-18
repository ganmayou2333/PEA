# 开源复用：许可证白名单 + vendor 三档

> **Status: superseded（许可证部分）by [ADR-0006](./0006-relicense-gpl-3.0-or-later.md)（2026-12-18）。** 本文保留当时的决定原文；star 门槛、复用三档、溯源要求继续有效。

PEA 允许基于 GitHub 开源项目二次改写，以减少重复造轮子。但复用必须可审计：

- **许可证一概白名单**：只准 MIT / Apache-2.0 / BSD-2 / BSD-3 / ISC / 0BSD / Unlicense / PSF。GPL / AGPL / LGPL / SSPL / BUSL / Elastic 一律不碰，**作为 pip 依赖也不行**。
- **star 门槛**：≥1000；或 ≥300 且近 180 天有提交；archived 不选。≤200 行的算法片段不卡 star，只查许可证与溯源。
- **复用形式三档**：能原样当依赖/子进程用就一行不改 → 必须改时 fork 进 `vendor/<name>/` 并 pin commit → 绝不把第三方代码直接贴进 `src/pea/` 主包。
- **溯源**：每个用到的项目在 `docs/third-party-inventory.md` 与 `THIRD_PARTY_NOTICES.md` 留 repo、commit、许可证、改动摘要。

「一概白名单」是为了消除判断成本：一旦允许「LGPL 只要动态链接就行」，每个新依赖都要重新论证边界，而边界恰恰是最容易出错的地方。代价是放弃一部分强力项目（例如 AGPL 的 `dissect` 套件），这是有意为之。

## Consequences

- 任何新依赖进入前必须过 `scripts/check_licenses.py`（待建）。
- 开发前必须先提交完整第三方清单并由人工审核通过（设计契约第 22 条）。
