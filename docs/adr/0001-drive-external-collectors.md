# 驱动外部采集器，而不是自建采集内核

PEA 面对的是 Windows 性能数据的现实分布：ETW 会话、符号解析、GPU 帧时间、托管堆转储，每一块都有成熟的外部采集器（wpr/wpaexporter、PresentMon、dotnet-trace、PerfView、py-spy、procdump）。自建采集内核意味着用 Python 重做 ETW consumer 与栈回溯，成本高、正确性风险大。

因此 PEA 只做三件事：**编排**（何时、对谁、用什么参数启动哪个采集器）、**解析**（把采集器输出的结构化文本变成 Profile）、**推理**（在 Profile 上产出 Evidence 与 Verdict）。这与 REA 驱动 Ghidra/JADX/Rizin 的分工完全一致：REA 不实现反编译器，PEA 不实现采集器。

刻意保留的硬约束：**PEA 永不自己解析 .etl**。需要 ETL 内容时，一律通过 wpaexporter/xperf 转成 CSV/JSON 再读。

## Considered Options

- **自建 ETW 内核**：控制力最强，但等于重写一个采样剖析器，与「先跑通端到端」的目标冲突。
- **混合（轻采集自建、重采集外包）**：进程/线程/模块枚举自己拿（psutil 即可），堆栈与 ETW 外包。实际实现中会自然落到这一档，但它不是架构决策，而是实现细节。

## Consequences

- PEA 的能力上限等于「它能驱动的采集器之和」；引入新采集器需要一个 Provider。
- 采集器的失败模式（挂起、超时、残留会话）会直接成为 PEA 的失败模式，因此必须有强生命周期管理（ADR-0006）。
