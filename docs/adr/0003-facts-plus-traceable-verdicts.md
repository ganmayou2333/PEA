# 事实层 + 可追溯判定层

REA 刻意只交事实（Evidence + Coverage + Unknown），从不下「这是恶意软件」这类结论。性能分析不适合纯事实：LLM 面对 40 个热点函数和 3000 帧数据，很容易推出错误因果（把「GPU 占用高」直接等同于「GPU 受限」）。

因此 PEA 分两层：

1. **事实层**：工具返回带 ID 的 Evidence，附 Coverage 与 Unknown。
2. **判定层**：内置 Rule（Python 函数 + 声明式元数据），每条 Rule 声明它依赖哪些 Evidence 项；Verdict 必须引用 Evidence ID，缺证据时必须返回「证据不足，还需 X」。

规则内置于 Python 而不是外置 YAML，因为真实规则需要多证据交叉与时序判断，YAML 表达力不够。

## Considered Options

- **纯事实层**：最严谨，但 LLM 每次都重新推理，且容易推出不可复现的结论。
- **纯诊断层**：好用，但变成不可验证的黑箱。
- **外置 YAML 规则**：可热加载，但复杂条件写不出来。

## Consequences

每条 Rule 都是可单测的纯函数：输入 Evidence 集合，输出 Verdict 或「证据不足及缺项」。这让「分析得对不对」第一次有了 oracle 的一半。
