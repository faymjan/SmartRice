[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)][int]$Port = 18088,
    [string]$VenvPath,
    [string]$ProjectRoot = '',
    [switch]$AttachLog
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local-runtime-process.ps1')
. (Join-Path $PSScriptRoot 'adapter-health-probe.ps1')
. (Join-Path $PSScriptRoot 'canonical-runtime-pins.ps1')
. (Join-Path $PSScriptRoot 'source-identity-scope.ps1')

$projectRoot = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) { [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..')) } else { [IO.Path]::GetFullPath($ProjectRoot) }
$expectedSourceCommit = (& git -C $projectRoot rev-parse HEAD 2>$null).Trim().ToLowerInvariant()
if ($LASTEXITCODE -ne 0 -or $expectedSourceCommit -notmatch '^[0-9a-f]{40}$') {
    throw 'Unable to resolve the current Smart Rice Adapter source commit.'
}
$adapterSource = [IO.Path]::GetFullPath((Join-Path $projectRoot 'rice-algorithms-server\src'))
$contract = Import-AdapterLocalRuntimeContract
$sourceState = Get-SmartRiceGitDirtyState -ProjectRoot $projectRoot -Component Adapter
if ($sourceState.RelevantDirty) {
    throw 'ADAPTER_IDENTITY_MISMATCH: Adapter component-relevant source is dirty; startup/reuse is blocked.'
}
$scopeText = $sourceState.ScopeText
Write-Host "ADAPTER_IDENTITY_SCOPE=$scopeText"
Write-Host "ROOT_GLOBAL_WORKTREE_CLEAN=$(if ($sourceState.GlobalDirty) { 'NO' } else { 'YES' })"
Write-Host 'ADAPTER_COMPONENT_RELEVANT_DIRTY=NO'
$listener = Get-LocalPortListener -Port $Port

if ($listener) {
    $listenerPid = [int]$listener.OwningProcess
    $chain = @(Get-LocalProcessChain -StartProcessId $listenerPid)
    try {
        Assert-ProcessChainMarkers -ProcessChain $chain `
            -Markers @($adapterSource, 'uvicorn', [string]$Port) `
            -FailureMessage "ADAPTER_UNKNOWN_PROCESS: Adapter port $Port is occupied by an unknown process; nothing was stopped."
    }
    catch { throw $_.Exception }
    Write-Host 'ADAPTER_PROCESS_IDENTITY=PASS'
    $health = Invoke-AdapterHealthProbe -Port $Port -Contract $contract `
        -ExpectedSourceCommit $expectedSourceCommit
    Write-Host 'ADAPTER_HEALTH_TRANSPORT=PASS'
    Write-Host 'ADAPTER_SYSTEM_HEALTH=PASS'
    Write-Host 'ADAPTER_COMPONENT_IDENTITY=PASS'
    Write-Host 'ADAPTER_CULTIVATION_HEALTH=PASS'
    Write-Host 'ADAPTER_CULTIVATION_IDENTITY=PASS'
    Write-Host 'ADAPTER_RGB_HEALTH=PASS'
    Write-Host 'ADAPTER_RGB_PERSISTENCE=PASS'
    Write-Host 'ADAPTER_RGB_PROGRESS=PASS'
    Write-Host "ADAPTER_HEALTH_ATTEMPTS=$($health.AttemptCount)"
    Write-Host "ADAPTER_$Port=REUSED"
    if ($AttachLog) {
        $logRoot = Join-Path $projectRoot ".runtime\adapter-local\$Port"
        Follow-LocalRuntimeLog -Path @((Join-Path $logRoot 'adapter.out.log'), (Join-Path $logRoot 'adapter.err.log')) -AttachGate 'ADAPTER_LOG_ATTACH'
    }
    return
}

$launcherArguments = @{ Port = $Port; ProjectRoot = $projectRoot }
if (-not [string]::IsNullOrWhiteSpace($VenvPath)) { $launcherArguments.VenvPath = $VenvPath }
& (Join-Path $PSScriptRoot 'start-adapter-local-secure.ps1') @launcherArguments
if ($LASTEXITCODE -ne 0) { throw "Secure Adapter launcher failed for port $Port." }
Write-Host "ADAPTER_$Port=STARTED"
if ($AttachLog) {
    $logRoot = Join-Path $projectRoot ".runtime\adapter-local\$Port"
    Follow-LocalRuntimeLog -Path @((Join-Path $logRoot 'adapter.out.log'), (Join-Path $logRoot 'adapter.err.log')) -AttachGate 'ADAPTER_LOG_ATTACH'
}
