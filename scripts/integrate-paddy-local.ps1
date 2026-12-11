[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][ValidateSet('Products','Fields')][string]$Scope,
    [string]$SourceAudit,
    [Parameter(Mandatory = $true)][string]$Output,
    [string]$Python = 'python',
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'local-secret-store.ps1')
$outputPath = [IO.Path]::GetFullPath($Output)
$runtimePrefix = (Join-Path $projectRoot '.runtime') + [IO.Path]::DirectorySeparatorChar
if (-not $outputPath.StartsWith($runtimePrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Integration evidence must be inside this repository .runtime directory.'
}
try {
    $env:PYTHONIOENCODING = 'utf-8'
    Import-SmartRiceLocalSecret -ProjectRoot $projectRoot -Alias SMART_RICE_DB_ADMIN_PASSWORD -FileName SMART_RICE_DB_ADMIN_PASSWORD.dpapi.clixml | Out-Null
    if ($Scope -eq 'Products') {
        if (-not $SourceAudit -or -not (Test-Path -LiteralPath $SourceAudit -PathType Leaf)) { throw 'The authoritative 16-source audit CSV is required.' }
        Import-SmartRiceLocalSecret -ProjectRoot $projectRoot -Alias GEOSERVER_LOCAL_PASSWORD -FileName GEOSERVER_LOCAL_PASSWORD.dpapi.clixml | Out-Null
        $arguments = @((Join-Path $PSScriptRoot 'integrate-paddy-products-local.py'), '--source-audit', $SourceAudit, '--output', $outputPath)
    } else {
        $arguments = @((Join-Path $PSScriptRoot 'repair-field-topology-local.py'), '--output', $outputPath)
    }
    if ($Apply) { $arguments += '--apply' }
    & $Python @arguments
    if ($LASTEXITCODE -ne 0) { throw "Local integration failed (exit $LASTEXITCODE). See evidence in $outputPath." }
} finally {
    Remove-Item Env:SMART_RICE_DB_ADMIN_PASSWORD,Env:GEOSERVER_LOCAL_PASSWORD -ErrorAction SilentlyContinue
}
