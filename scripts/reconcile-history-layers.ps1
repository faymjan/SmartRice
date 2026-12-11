[CmdletBinding()]
param(
    [ValidateSet('DryRun', 'Apply')][string]$Mode = 'DryRun',
    [string]$Output
)

$ErrorActionPreference = 'Stop'
$Root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'local-secret-store.ps1')
$Python = Join-Path $Root 'rice-algorithms-server\.venv\Scripts\python.exe'
$Cli = Join-Path $Root 'scripts\reconcile-history-layers.py'

function Import-LocalSecret([string]$Name, [string]$File) {
    Import-SmartRiceLocalSecret -ProjectRoot $Root -Alias $Name -FileName $File | Out-Null
}

$loaded = @('RICE_ALGORITHMS_DB_PASSWORD', 'GEOSERVER_PASSWORD')
Import-LocalSecret 'RICE_ALGORITHMS_DB_PASSWORD' 'RICE_ALGORITHMS_DB_PASSWORD.dpapi.clixml'
Import-LocalSecret 'GEOSERVER_PASSWORD' 'GEOSERVER_LOCAL_PASSWORD.dpapi.clixml'
$env:GEOSERVER_BASE_URL = 'http://127.0.0.1:8080/geoserver'
$env:GEOSERVER_USER = 'admin'
$env:GEOSERVER_WORKSPACE = 'rice_algorithm_server'
$env:RICE_ALGORITHMS_DB_HOST = '127.0.0.1'
try {
    $args = @()
    if ($Output) { $args += @('--output', [IO.Path]::GetFullPath($Output)) }
    if ($Mode -eq 'Apply') {
        $loaded += 'SMART_RICE_ADMIN_QA_PASSWORD'
        Import-LocalSecret 'SMART_RICE_ADMIN_QA_PASSWORD' '..\phase4a-admin-auth-close\20260823-175815\ADMIN_LOCAL_QA_PASSWORD.dpapi.clixml'
        & node (Join-Path $Root 'scripts\reconcile-history-layers-auth.mjs') @args
    }
    else {
        & $Python $Cli '--dry-run' @args
    }
    if ($LASTEXITCODE -ne 0) { throw "Reconciliation exited with code $LASTEXITCODE" }
}
finally {
    foreach ($name in $loaded) { Remove-Item "Env:$name" -ErrorAction SilentlyContinue }
    Remove-Item Env:GEOSERVER_BASE_URL, Env:GEOSERVER_USER, Env:GEOSERVER_WORKSPACE, Env:RICE_ALGORITHMS_DB_HOST -ErrorAction SilentlyContinue
}
