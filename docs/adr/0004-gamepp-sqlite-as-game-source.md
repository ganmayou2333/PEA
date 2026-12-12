# 游戏帧数据来自 GamePP 的 SQLite 库

`%LOCALAPPDATA%\GamePP\common\Data\GamePP5.dll` 实际上是 66 MB 的 SQLite 数据库（不是 DLL），保存每次游戏的逐帧 FPS、帧时间、温度、频率、功耗采样。它是**历史型**数据：每次游戏都留下记录，可事后回溯，且不与任何活进程绑定。

PresentMon 只能实时采，无法回答「昨天那局为什么卡」。两者定位不同，PEA 以 GamePP 库为一等数据源（Target 类型 `GameSession`），PresentMon 作为后续的实时补充。

已有的只读解析原型（`gamepp_readonly_mcp`）证明了 SQLite 可读且 schema 稳定；PEA **参考移植**其解析与诊断思路，但不跨项目 import（避免把两个项目的生命周期绑死）。

## Consequences

- GamePP 未安装或库为空时，`GameSession` 目标不可用，必须返回明确错误而非空结果。
- GamePP 库 schema 由厂商决定，可能随版本变化；需要 schema 探测与版本容错。
- 这台机器上 GamePP 有多个 `GamePP.exe` 进程（含提权），PEA 不启动、不干预它们，只读它们的数据库文件。
