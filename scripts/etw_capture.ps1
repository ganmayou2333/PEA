# ETW 提权采集辅助脚本。
#
# 用途：MCP server 以普通用户运行，wpr 起 ETW 会话必须提权。
# 这个脚本自己弹 UAC，采集完成后把 .etl 路径打印出来，交给
# import_cpu_profile 解析（导出/解析不需要管理员）。
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts\etw_capture.ps1 -Seconds 30
#   powershell -ExecutionPolicy Bypass -File scripts\etw_capture.ps1 -Seconds 10 -Out "$env:TEMP\etw"

param(
    # 实测：wpr 的 CPU profile 约 95 MB/s（含上下文切换 + 栈），30s ≈ 3 GB。
    [int]$Seconds = 10,
    [string]$Out = "",
    # 装了多个 Python 时用 -Python 指定；默认取 PATH 里的 python
    [string]$Python = "python"
)

$ErrorActionPreference = 'Stop'
$self = $MyInvocation.MyCommand.Path

function Test-Admin {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    (New-Object Security.Principal.WindowsPrincipal($identity)).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator
    )
}

if (-not (Test-Admin)) {
    Write-Host "需要管理员权限，正在请求 UAC ..."
    $argList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$self`"",
                 '-Seconds', $Seconds, '-Python', "`"$Python`"")
    if ($Out) { $argList += @('-Out', "`"$Out`"") }
    $proc = Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList $argList -Wait -PassThru
    if ($proc.ExitCode -ne 0) { exit $proc.ExitCode }
    return
}

$python = (Get-Command $Python -ErrorAction SilentlyContinue).Source
if (-not $python) {
    Write-Error "找不到 Python 解释器：$Python（用 -Python 指定完整路径）"
    exit 1
}

$peaArgs = @('-m', 'pea', 'etw-capture', '--seconds', $Seconds)
if ($Out) { $peaArgs += @('--out', $Out) }

& $python @peaArgs
exit $LASTEXITCODE
