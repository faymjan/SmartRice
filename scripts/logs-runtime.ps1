[CmdletBinding()]
param([string]$ProjectRoot = '', [string]$Component, [int]$BackendPort = 12653, [int]$FrontendPort = 16539, [int]$AdapterPort = 18088, [switch]$Follow)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) { [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..')) } else { [IO.Path]::GetFullPath($ProjectRoot) }
Import-Module (Join-Path $PSScriptRoot 'runtime-control-plane.psm1') -Force
$registry = @(Get-RuntimeControlRegistry -ProjectRoot $root -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort)
if ($Component) {
    $entries = @($registry | Where-Object Name -eq $Component)
    if (-not $entries) { throw "Unknown log component: $Component" }
} else {
    $entries = @($registry | Where-Object { $_.Ownership -eq 'MANAGED' } | ForEach-Object {
        $log = Get-RuntimeLogFile -Component $_
        if ($log) { [pscustomobject]@{ Entry=$_; Log=$log } }
    })
    if (-not $entries) { throw 'No current-worktree managed runtime logs were found.' }
}
if ($Component) { $entries = @($entries | ForEach-Object { [pscustomobject]@{ Entry=$_; Log=(Get-RuntimeLogFile -Component $_) } }) }
foreach ($item in $entries) {
    if (-not $item.Log) {
        if ($Component) { throw "No current-worktree log found for $Component at $($item.Entry.LogRoot)." }
        continue
    }
    Write-Host "RUNTIME_LOG_COMPONENT=$($item.Entry.Name)"
    Write-Host "RUNTIME_LOG_PATH=$($item.Log.FullName)"
    if ($Follow) { Get-Content -LiteralPath $item.Log.FullName -Tail 80 -Wait } else { Get-Content -LiteralPath $item.Log.FullName -Tail 80 }
}
