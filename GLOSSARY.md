# PEA — Performance Engineering Assistant

PEA 把 Windows 上可观察的性能现象变成**可引用、可复现的证据**，并在证据之上给出**可追溯的判定**。它不自己实现采集内核，只驱动已有的采集器，把它们输出的结构化数据变成证据。

## Language

### 分析对象

**Target**:
一次会话中被绑定的唯一分析对象。四类：活进程、性能产物文件、本机、游戏会话记录。
_Avoid_: 目标进程（太窄）、被分析物、对象

**Live Process**:
当前正在运行、可被采样或附加的进程。
_Avoid_: 运行中程序、目标程序

**Artifact File**:
已经存在的性能产物文件（.etl / .nettrace / .csv / dump / benchmark 输出），PEA 只读不改。
_Avoid_: trace（trace 是其中一种）

**Machine**:
本机整体，作为仅提供整机指标与历史的 Target。
_Avoid_: 系统、host、本机环境

**Game Session**:
GamePP 记录的一场游戏，含逐帧采样。它是历史数据，不对应任何活进程。
_Avoid_: 对局、game、match

### 会话与资源

**Session**:
一个 Target 的一次绑定周期，登记其全部采集、证据、资源句柄与产物；关闭时必须交代残留。
_Avoid_: 任务、run、上下文、context

**Capture**:
一次有明确起止的测量行为，产出一个原始 Artifact。
_Avoid_: 采样（采样只是 Capture 的一种）、录制、抓取

**Artifact**:
落盘的原始测量文件及其元数据（目标指纹、机器指纹、参数、起止时间、校验和）。
_Avoid_: 档案、profile

**Profile**:
从 Artifact 解析出的结构化结果（热点、帧时间序列、线程时间线）。
_Avoid_: 报告、报表

### 证据

**Evidence**:
一次工具调用产生的一条带 ID 的可引用观察，含参数、结果、来源 Artifact、Coverage 与局限。
_Avoid_: 数据、日志、结果集

**Coverage**:
一次观察实际覆盖到的范围（采样时长占比、符号解析率、时间轴缺口）。
_Avoid_: 完整度、准确率、置信度

**Unknown**:
被明确记录为「未测量 / 不可判定」的项，与「测得为零」严格区分。
_Avoid_: 缺失、未实现、空白

**Verdict**:
由 Rule 产出、引用 Evidence ID 的判定；证据不足时必须输出「证据不足」，不得降级为猜测。
_Avoid_: 结论、建议、诊断（作名词时）

**Rule**:
判定层的一条内置规则，声明其 ID、所需 Evidence 项、阈值与结论模板。
_Avoid_: 检查项、启发式、策略

### 采集与路由

**Provider**:
针对某类 Target 提供采集或解析能力的适配器。
_Avoid_: 后端、驱动、插件、引擎

**Toolkit**:
被 Provider 驱动的外部采集器（wpr、wpaexporter、PresentMon、dotnet-trace、PerfView、py-spy、procdump 等）。PEA 不解析 .etl，只驱动 Toolkit 输出结构化文本。
_Avoid_: 依赖、组件、工具链

**Upstream**（上游服务）:
本机已经存在、PEA 作为 MCP 客户端连接的只读服务：argus（整机）、asus（硬件 EC）、nvidia-app（GPU/游戏）。GamePP 不走 MCP，是直接读文件的例外。
_Avoid_: 依赖、插件、外部服务

**Workflow**（剧本）:
给 agent 的一组有序建议——该按什么顺序调用哪些工具；本身不做分析，也不产生 Evidence。
_Avoid_: 流程、流水线、pipeline

**Tuning Check**（调优检查项）:
一条只读的调优观察（由 `tuning_audit` 评估；`tuning_catalog` 只列定义与出处）：读一个（组）注册表值，或只读探测电源计划 / 自启动项，与建议值比较得到 `ok` / `differs`；没有建议期望值的只报告（`info`），读不到或探测失败标为 `unknown` 且不下结论（记入 Evidence 的 `unknowns`；自启动项探测部分来源读不到时仍为 `info`，但标注结果可能不完整）。知识来自预选开源项目；PEA 只报告并给文字建议，不写系统。
_Avoid_: 优化、修复（PEA 不执行应用）；Rule、Verdict（Tuning Check 不是判定规则，不产生判定结论）

### 第三方来源

**Dependency**:
原样使用的第三方包（pip 依赖或被调用的外部工具），PEA 不改其源码。
_Avoid_: 库、第三方

**Vendored Project**:
被 fork 进 `vendor/` 并二次改写的第三方项目，pin 到具体 commit。
_Avoid_: 依赖、副本站、fork（作名词时）
