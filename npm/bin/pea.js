#!/usr/bin/env node
'use strict';

/*
 * PEA npm 启动器。
 *
 * PEA 本体是 Python（Windows 专用）。这个包只做一件事：找到带 `pea` 模块的
 * Python 解释器，然后把参数原样转发给 `python -m pea ...`（MCP stdio 用 inherit）。
 *
 * 解释器查找顺序：
 *   1. 环境变量 PEA_PYTHON
 *   2. PATH 里的 python / python3 / py（Windows 用 py launcher 兜底）
 * 每个候选都用 `-c "import pea"` 探一下，确保真的能跑 PEA。
 */

const { spawn, spawnSync } = require('node:child_process');
const path = require('node:path');

const IS_WIN = process.platform === 'win32';
const CANDIDATES = IS_WIN ? ['python', 'python3', 'py'] : ['python3', 'python'];

function probe(cmd) {
  const result = spawnSync(cmd, ['-c', 'import pea'], {
    stdio: 'ignore',
    windowsHide: true,
  });
  return !result.error && result.status === 0;
}

function findPython() {
  const env = process.env.PEA_PYTHON;
  if (env) {
    return probe(env) ? env : null;
  }
  for (const cmd of CANDIDATES) {
    if (probe(cmd)) return cmd;
  }
  return null;
}

function fail(message) {
  process.stderr.write(message + '\n');
  process.exit(1);
}

if (!IS_WIN) {
  fail(
    [
      'pea: PEA 目前只支持 Windows（它依赖 ETW / Windows 性能工具链）。',
      '     你在 ' + process.platform + ' 上运行，无法启动。',
    ].join('\n')
  );
}

const python = findPython();
if (!python) {
  fail(
    [
      'pea: 找不到带 `pea` 模块的 Python 解释器。',
      '',
      'PEA 本体是 Python 包（需要 Python 3.11+ 与 Windows）。先安装它：',
      '',
      '    pip install "pea @ git+https://github.com/ganmayou2333/PEA"',
      '    # 或者克隆仓库后： pip install -e <PEA 仓库目录>',
      '',
      '若 Python 不在 PATH 里，设置环境变量 PEA_PYTHON 指向解释器路径，例如：',
      '    set PEA_PYTHON=C:\\Users\\you\\AppData\\Local\\Programs\\Python\\Python312\\python.exe',
      '',
      '然后重试：  npx -y @ganmayou2333/pea mcp',
    ].join('\n')
  );
}

const args = ['-m', 'pea', ...process.argv.slice(2)];
const env = Object.assign({}, process.env, { PYTHONUTF8: '1' });
const child = spawn(python, args, { stdio: 'inherit', windowsHide: true, env });

child.on('error', (err) => {
  fail('pea: 启动 Python 失败：' + err.message);
});
child.on('exit', (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal);
  } else {
    process.exit(code == null ? 1 : code);
  }
});
