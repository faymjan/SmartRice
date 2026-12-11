#Requires -Version 5.1
# 卫星 auto_rx RQ SimpleWorker — 与 scripts/run.ps1 并行，消费 smart_crop 队列
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$PythonExe = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $PythonExe)) {
    Write-Host "Missing .venv. Run: scripts\install.ps1"
    exit 1
}

# RQ 路径：显式 opt-in（对齐 USE_RGB_ZIP_RQ）
$env:USE_SATELLITE_RQ = "1"
$env:PYTHONPATH = Join-Path $Root "src"

$Queue = if ($env:SMART_CROP_QUEUE) { $env:SMART_CROP_QUEUE } else { "smart_crop" }

Write-Host "Satellite RQ SimpleWorker -> queue=$Queue"
Write-Host "Tip: terminal 1 = scripts\run.ps1; terminal 2 = this script (when not using in-process)"

& $PythonExe -m bootstrap.satellite_rq_worker
