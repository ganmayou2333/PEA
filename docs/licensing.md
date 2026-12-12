# 许可证与第三方引入政策

> 本文是硬约束。任何与本文冲突的做法都是 bug。

## 1. 白名单（唯一允许）

| 许可证 | SPDX | 允许用作依赖 | 允许二次改写 |
|---|---|---|---|
| MIT | `MIT` | ✅ | ✅ |
| Apache-2.0 | `Apache-2.0` | ✅ | ✅（需保留 NOTICE） |
| BSD-2-Clause | `BSD-2-Clause` | ✅ | ✅ |
| BSD-3-Clause | `BSD-3-Clause` | ✅ | ✅ |
| ISC | `ISC` | ✅ | ✅ |
| 0BSD | `0BSD` | ✅ | ✅ |
| Unlicense | `Unlicense` | ✅ | ✅ |
| Python Software Foundation | `PSF-2.0` | ✅ | ✅ |

## 2. 黑名单（一律不碰，作为依赖也不行）

| 许可证 | 为什么禁 |
|---|---|
| GPL-2.0 / GPL-3.0 | 传染性，分发即要求开源整个作品 |
| AGPL-3.0 | 更严格，网络服务也算分发。**注意：`dissect` 套件是 AGPL-3.0** |
| LGPL-2.1 / LGPL-3.0 | 「动态链接就行」的边界最容易出错，一律回避 |
| SSPL / BUSL / Elastic License | 非 OSI，商业限制不明确 |
| 无许可证（No license） | 默认保留所有权利，不可用 |
| CC-BY-NC / CC-BY-SA | 非商业或共享相同方式，不适合代码 |
| MPL-2.0 | 文件级 copyleft，白名单外，默认不用 |

## 3. star 与活跃度门槛

- **star ≥ 1000**；或
- **star ≥ 300 且近 180 天内有提交**；
- **archived 仓库不选**；
- 例外：**≤200 行的独立算法片段**不卡 star，只查许可证与溯源（例如火焰图布局算法）。

## 4. 复用形式（三档优先）

1. **原样依赖**：pip 包或被调用的外部可执行文件，一行不改。首选。
2. **fork 到 `vendor/<name>/`**：必须改时使用，pin 到具体 commit，写清改了什么、如何跟上上游。
3. **禁止**：把第三方代码直接贴进 `src/pea/` 主包——这会让溯源与升级同时失控。

## 5. 非开源的外部工具

部分 Toolkit 不是 GitHub 开源项目，而是系统组件或厂商工具。它们不适用本文的白名单，但必须单独标注：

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
2. 跑 scripts/check_licenses.py 验证许可证在白名单内（待建）
3. 人工审核通过（用户明确同意）
4. 落地：依赖写进 pyproject 的 dependencies 或 dev 组；fork 写进 vendor/ 并在 THIRD_PARTY_NOTICES.md 加条目
5. CI（后续）校验：依赖树里不存在黑名单许可证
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

| 候选 | 许可证 | 结论 |
|---|---|---|
| `fox-it/dissect`（ETW/注册表取证解析） | AGPL-3.0 | ❌ 禁用 |
| `pdbparse`（PDB 解析） | GPL-2.0 | ❌ 禁用 |
| `hypothesis`（属性测试） | MPL-2.0 | ❌ 白名单外（dev 依赖也不用） |
| `wpaexporter` | 专有（ADK） | ⚠️ 可调用，不可分发 |
| `procdump` | 专有（Sysinternals EULA） | ⚠️ 可调用，不可分发 |
