[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)][int]$FrontendPort = 16539,
    [ValidateRange(1024, 65535)][int]$BackendPort = 12653
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local-runtime-process.ps1')

$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$webRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot 'web'))

function Test-BackendReady {
    try {
        $response = Invoke-RestMethod -Uri "http://127.0.0.1:$BackendPort/health/ready" -TimeoutSec 3
        $data = Get-UnwrappedResponseData $response
        return $data.ok -eq $true -and [string]$data.status -eq 'READY'
    }
    catch { return $false }
}

$backendReadyBefore = Test-BackendReady
$listener = Get-LocalPortListener -Port $FrontendPort
if (-not $listener) {
    Write-Host "FRONTEND_$($FrontendPort)_STOP_GATE=PASS (already stopped)"
    Write-Host 'FRONTEND_STOPPED=PASS'
    if ($backendReadyBefore) { Write-Host 'BACKEND_STACK_STILL_READY=PASS' }
    else { Write-Host 'BACKEND_STACK_STATE=NOT_READY_UNCHANGED' }
    return
}

$listenerPid = [int]$listener.OwningProcess
$chain = @(Get-LocalProcessChain -StartProcessId $listenerPid)
Assert-ProcessChainMarkers -ProcessChain $chain `
    -Markers @($webRoot, 'vite', [string]$FrontendPort) `
    -FailureMessage "Frontend port $FrontendPort is occupied by an unknown process; nothing was stopped."
Stop-LocalVerifiedProcesses -ProcessChain $chain -ListenerProcessId $listenerPid `
    -OwnershipMarkers @($webRoot, "FrontendPort $FrontendPort", "--port $FrontendPort")
Wait-LocalPortClosed -Port $FrontendPort
Write-Host "FRONTEND_$($FrontendPort)_STOP_GATE=PASS"
Write-Host 'FRONTEND_STOPPED=PASS'
if ($backendReadyBefore -and (Test-BackendReady)) {
    Write-Host 'BACKEND_STACK_STILL_READY=PASS'
}
elseif ($backendReadyBefore) {
    throw 'Frontend stop changed a ready Backend Stack to not-ready.'
}
else {
    Write-Host 'BACKEND_STACK_STATE=NOT_READY_UNCHANGED'
}
