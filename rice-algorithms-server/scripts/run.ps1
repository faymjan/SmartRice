#Requires -Version 5.1
# Start unified algorithm server (single process)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$ProjectRoot = Split-Path -Parent $Root
Set-Location $Root

. (Join-Path $ProjectRoot "scripts\local-secret-store.ps1")

$MainPy = Join-Path $Root "src\main.py"
if (-not (Test-Path -LiteralPath $MainPy)) {
    Write-Error "Missing src/main.py. Run from rice-algorithms-server root."
    exit 1
}

$PythonExe = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $PythonExe)) {
    Write-Host "Missing .venv. Run: scripts\install.ps1"
    exit 1
}

if (-not $env:ALLOW_LOCAL_TASK_STORE) {
    $env:ALLOW_LOCAL_TASK_STORE = "1"
}

# 卫星/UAV 重活默认同进程线程（对齐 RGB zip；代码默认，无需再设 USE_INPROCESS）。
# 拆 RQ：USE_SATELLITE_RQ=1 + scripts\run-satellite-rq-worker.ps1
#        USE_UAV_RQ=1 + scripts\run-uav-rq-worker.ps1

$Port = 18088
if ($env:RICE_ALGORITHMS_PORT) {
    $Port = [int]$env:RICE_ALGORITHMS_PORT
}

$AdapterDbPasswordVariable = "RICE_ALGORITHMS_DB_PASSWORD"
$AdapterDbUserVariable = "RICE_ALGORITHMS_DB_USER"
$GeoServerPasswordVariable = "GEOSERVER_PASSWORD"
$ObjectStorageSecretVariables = @("RGB_S3_ACCESS_KEY", "RGB_S3_SECRET_KEY")
$env:PYTHONPATH = "src"

try {
    [Environment]::SetEnvironmentVariable($AdapterDbUserVariable, "smart_rice_app", "Process")
    # The adapter reads RICE_ALGORITHMS_DB_PASSWORD, while Smart Rice keeps the
    # authoritative local application credential under the shared durable alias.
    # Reload it on every process start so a rotated credential cannot be inherited
    # from a long-lived parent shell.
    Import-SmartRiceLocalSecret `
        -ProjectRoot $ProjectRoot `
        -Alias $AdapterDbPasswordVariable `
        -FileName "SMART_RICE_DB_PASSWORD.dpapi.clixml" `
        -Required $true | Out-Null

    # GeoServer is a local-only, loopback-bound runtime dependency.  Its
    # password is stored under the established durable local alias rather than
    # inherited from a stale parent shell or the insecure application default.
    Import-SmartRiceLocalSecret `
        -ProjectRoot $ProjectRoot `
        -Alias $GeoServerPasswordVariable `
        -FileName "GEOSERVER_LOCAL_PASSWORD.dpapi.clixml" `
        -Required $true | Out-Null

    # ZIP/GeoTIFF publication uses the adapter's RGB_S3 aliases, not the
    # backend's SMART_RICE_MINIO aliases. Reload the shared durable credentials.
    foreach ($ObjectStorageVariable in $ObjectStorageSecretVariables) {
        Import-SmartRiceLocalSecret `
            -ProjectRoot $ProjectRoot `
            -Alias $ObjectStorageVariable `
            -FileName "$ObjectStorageVariable.dpapi.clixml" `
            -Required $true | Out-Null
    }

    & $PythonExe (Join-Path $PSScriptRoot "check_db_readiness.py")
    if ($LASTEXITCODE -ne 0) {
        throw "Adapter PostgreSQL readiness failed."
    }

    Write-Host "Rice Algorithms Unified Server -> http://127.0.0.1:$Port/system/health"

    & $PythonExe -m uvicorn main:app --host 0.0.0.0 --port $Port --workers 1
}
finally {
    foreach ($ObjectStorageVariable in $ObjectStorageSecretVariables) {
        [Environment]::SetEnvironmentVariable($ObjectStorageVariable, $null, "Process")
    }
    [Environment]::SetEnvironmentVariable($AdapterDbPasswordVariable, $null, "Process")
    [Environment]::SetEnvironmentVariable($AdapterDbUserVariable, $null, "Process")
    [Environment]::SetEnvironmentVariable($GeoServerPasswordVariable, $null, "Process")
    [Environment]::SetEnvironmentVariable("PYTHONPATH", $null, "Process")
}
