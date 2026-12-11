#Requires -Version 5.1
# UAV RQ SimpleWorker（L0.5）— 与 scripts/run.ps1 并行，消费 uav_rx 队列
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$PythonExe = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $PythonExe)) {
    Write-Host "Missing .venv. Run: scripts\install.ps1"
    exit 1
}

if (-not $env:REDIS_URL) {
    $env:REDIS_URL = "redis://127.0.0.1:6379/0"
}

# RQ 路径：关闭进程内线程回退（与 application.yml task.use-inprocess-queue 互斥）
$env:USE_INPROCESS_TASK_QUEUE = "0"

$env:PYTHONPATH = Join-Path $Root "src"
$Queue = if ($env:UAV_SMART_RICE_QUEUE) { $env:UAV_SMART_RICE_QUEUE } else { "uav_rx" }

Write-Host "UAV RQ SimpleWorker -> queue=$Queue redis=$($env:REDIS_URL)"
Write-Host "Tip: terminal 1 runs scripts\run.ps1 (set task.use-inprocess-queue: false for RQ)"

& $PythonExe -m bootstrap.uav_rq_worker
