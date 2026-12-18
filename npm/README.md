# @ganmayou2333/pea

**PEA — Performance Engineering Assistant** 的 npm 启动器。

PEA 是 Windows 上的性能分析 MCP 服务器：把可观察的性能现象变成带 ID 的证据，
再在证据之上给出可追溯的判定（证据不足时明确说不足）。

- 官网：<https://ganmayou2333.github.io/PEA/>
- 仓库：<https://github.com/ganmayou2333/PEA>

> 这个 npm 包**只是启动器**（几十行 Node）。PEA 本体是 Python 包，
> 需要 Python 3.11+。启动器会找到带 `pea` 模块的解释器，然后把参数原样转交给
> `python -m pea ...`。

## 前置

1. Windows 10/11
2. Python 3.11+
3. 安装 PEA 本体：

```powershell
pip install "pea @ git+https://github.com/ganmayou2333/PEA"
# 或克隆仓库后： pip install -e <PEA 仓库目录>
```

4. Node.js 18+（`npx`）

## 用法

```powershell
# 起 MCP server（stdio），等价于 python -m pea mcp
npx -y @ganmayou2333/pea mcp

# 其他子命令原样转发
npx -y @ganmayou2333/pea doctor
npx -y @ganmayou2333/pea selftest
npx -y @ganmayou2333/pea version
```

把它配进 MCP 客户端（示例）：

```json
{
  "mcpServers": {
    "pea": {
      "command": "npx",
      "args": ["-y", "@ganmayou2333/pea", "mcp"]
    }
  }
}
```

## 环境变量

| 变量 | 作用 |
|---|---|
| `PEA_PYTHON` | 指定带 `pea` 模块的 Python 解释器（例如 `C:\...\python.exe`） |

找不到可用的 Python 时，启动器会以明确的中文提示退出，而不是静默失败。
