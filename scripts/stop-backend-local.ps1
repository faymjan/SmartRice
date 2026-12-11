[CmdletBinding()]
param(
    [string]$ProjectRoot = '',
    [ValidateRange(1024, 65535)][int]$BackendPort = 12653,
    [ValidateRange(1024, 65535)][int]$AdapterPort = 18088,
    [ValidateRange(1024, 65535)][int]$GeoServerPort = 8080,
    [switch]$IsolatedRuntime
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local-runtime-process.ps1')

$projectRoot = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) { [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..')) } else { [IO.Path]::GetFullPath($ProjectRoot) }
$backendRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot 'server\smart-rice-server'))
$adapterRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot 'rice-algorithms-server'))
$operations = @()

$backendListener = Get-LocalPortListener -Port $BackendPort
if ($backendListener) {
    $backendPid = [int]$backendListener.OwningProcess
    $backendChain = @(Get-LocalProcessChain -StartProcessId $backendPid)
    Assert-BackendProcessOwnership -ProcessChain $backendChain -BackendRoot $backendRoot `
        -FailureMessage "Backend port $BackendPort is occupied by an unknown process; nothing was stopped."
    $operations += [pscustomobject]@{ Name='BACKEND'; Port=$BackendPort; PID=$backendPid; Chain=$backendChain; Markers=@($backendRoot, "BackendPort $BackendPort") }
}

$adapterListener = Get-LocalPortListener -Port $AdapterPort
if ($adapterListener) {
    $adapterPid = [int]$adapterListener.OwningProcess
    $adapterChain = @(Get-LocalProcessChain -StartProcessId $adapterPid)
    Assert-ProcessChainMarkers -ProcessChain $adapterChain `
        -Markers @($adapterRoot, 'uvicorn', [string]$AdapterPort) `
        -FailureMessage "Adapter port $AdapterPort is occupied by an unknown process; nothing was stopped."
    $operations += [pscustomobject]@{ Name='ADAPTER'; Port=$AdapterPort; PID=$adapterPid; Chain=$adapterChain; Markers=@($adapterRoot, "--port $AdapterPort") }
}

# Validate every managed listener before the first stop. A single unknown or
# mismatched component leaves the whole stack untouched.
if (-not $IsolatedRuntime) {
    & (Join-Path $PSScriptRoot 'stop-canonical-local-runtimes.ps1') -ValidateOnly
}
& (Join-Path $PSScriptRoot 'stop-local-infrastructure.ps1') -ProjectRoot $projectRoot -GeoServerPort $GeoServerPort -ValidateOnly -IsolatedRuntime:$IsolatedRuntime

foreach ($operation in $operations) {
    Stop-LocalVerifiedProcesses -ProcessChain $operation.Chain -ListenerProcessId $operation.PID -OwnershipMarkers $operation.Markers
}
foreach ($operation in $operations) { Wait-LocalPortClosed -Port $operation.Port }

if (-not $backendListener) { Write-Host "BACKEND_$($BackendPort)_STOP_GATE=PASS (already stopped)" }
else { Write-Host "BACKEND_$($BackendPort)_STOP_GATE=PASS" }
if (-not $adapterListener) { Write-Host "ADAPTER_$($AdapterPort)_STOP_GATE=PASS (already stopped)" }
else { Write-Host "ADAPTER_$($AdapterPort)_STOP_GATE=PASS" }

if (-not $IsolatedRuntime) {
    & (Join-Path $PSScriptRoot 'stop-canonical-local-runtimes.ps1')
} else {
    Write-Host 'CANONICAL_ALGORITHMS=SHARED_ACCEPTED_RUNTIME_PRESERVED'
}
& (Join-Path $PSScriptRoot 'stop-local-infrastructure.ps1') -ProjectRoot $projectRoot -GeoServerPort $GeoServerPort -IsolatedRuntime:$IsolatedRuntime
$objectStoragePort = 19000
$preserveExternalGeoServer = $false
if ($IsolatedRuntime) {
    . (Join-Path $PSScriptRoot 'runtime-instance-contract.ps1')
    $contract = Read-RuntimeInstanceContract -ProjectRoot $projectRoot
    if ($contract) {
        $objectStoragePort = ([uri]$contract.storage_endpoint).Port
        $preserveExternalGeoServer = [string]$contract.data_geoserver_identity.ownership -eq 'SHARED_EXTERNAL_READ_ONLY'
    }
}
$managedPorts = @($BackendPort, $AdapterPort, $objectStoragePort)
if (-not $preserveExternalGeoServer) { $managedPorts += $GeoServerPort }
if (-not $IsolatedRuntime) { $managedPorts += @(18001, 18255, 18256, 24255) }
$orphanCount = @($managedPorts | Where-Object {
    $null -ne (Get-LocalPortListener -Port ([int]$_))
}).Count
if ($orphanCount -ne 0) {
    throw "Managed Backend Stack listeners remain after stop: $orphanCount"
}
Write-Host 'BACKEND_STACK_STOPPED=PASS'
Write-Host "ORPHAN_MANAGED_PROCESS_COUNT=$orphanCount"
