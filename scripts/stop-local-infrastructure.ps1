[CmdletBinding()]
param(
    [string]$ProjectRoot = '',
    [switch]$ValidateOnly,
    [string]$ObjectStorageContainer = 'smart-rice-local-minio',
    [ValidateRange(1024, 65535)][int]$ObjectStoragePort = 19000,
    [string]$ObjectStorageDataDir,
    [string]$RuntimeInstanceId,
    [ValidateRange(1024, 65535)][int]$GeoServerPort = 8080,
    [switch]$IsolatedRuntime
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local-runtime-process.ps1')
. (Join-Path $PSScriptRoot 'runtime-instance-contract.ps1')

$projectRoot = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) { [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..')) } else { [IO.Path]::GetFullPath($ProjectRoot) }
$contract = Read-RuntimeInstanceContract -ProjectRoot $projectRoot
$preserveExternalGeoServer = $false
if ($IsolatedRuntime) {
    if (-not $contract) { throw 'Isolated runtime manifest is missing; nothing was stopped.' }
    Assert-RuntimeInstanceContract -Contract $contract -ProjectRoot $projectRoot | Out-Null
    if ($RuntimeInstanceId -and $RuntimeInstanceId -ne $contract.runtime_instance_id) { throw 'Runtime instance id mismatch; nothing was stopped.' }
    $RuntimeInstanceId = [string]$contract.runtime_instance_id
    $ObjectStorageContainer = [string]$contract.storage_container
    $ObjectStoragePort = ([uri]$contract.storage_endpoint).Port
    $ObjectStorageDataDir = [string]$contract.storage_root
    $GeoServerPort = [int]$contract.data_geoserver_identity.port
    $preserveExternalGeoServer = [string]$contract.data_geoserver_identity.ownership -eq 'SHARED_EXTERNAL_READ_ONLY'
}
$geoRuntimeRoot = if ($contract -and $contract.data_geoserver_identity.data_root) {
    Split-Path -Parent ([IO.Path]::GetFullPath([string]$contract.data_geoserver_identity.data_root))
} else {
    [IO.Path]::GetFullPath((Join-Path $projectRoot '.runtime\geoserver\2.28.5'))
}

$geoListener = Get-LocalPortListener -Port $GeoServerPort
$geoChain = @()
if ($geoListener -and -not $preserveExternalGeoServer) {
    $geoChain = @(Get-LocalProcessChain -StartProcessId ([int]$geoListener.OwningProcess))
    Assert-ProcessChainMarkers -ProcessChain $geoChain -Markers @($geoRuntimeRoot, 'start.jar') `
        -FailureMessage "GeoServer port $GeoServerPort identity mismatch; nothing was stopped."
}

$raw = @(& docker inspect $ObjectStorageContainer 2>$null)
$inspection = if ($LASTEXITCODE -eq 0 -and $raw.Count -gt 0) { @(ConvertFrom-Json ($raw -join "`n"))[0] } else { $null }
$storageListener = Get-LocalPortListener -Port $ObjectStoragePort
if ($inspection) {
    if ($IsolatedRuntime) {
        $assessment = Get-RuntimeObjectStorageIdentityAssessment -Inspection $inspection -Contract $contract
        if (-not $assessment.IdentityMatch) {
            throw "Object-storage container identity/ownership mismatch ($($assessment.UpgradeReason)); nothing was stopped."
        }
    }
    $binding = @($inspection.HostConfig.PortBindings.'9000/tcp')
    $runtimePrefixes = @(Get-LocalRuntimeOwnershipPrefixes -ProjectRoot $projectRoot)
    $ownedMount = @($inspection.Mounts | Where-Object {
        $source = [IO.Path]::GetFullPath([string]$_.Source).TrimEnd('\','/')
        $_.Type -eq 'bind' -and (
            ($IsolatedRuntime -and $source -eq [IO.Path]::GetFullPath($ObjectStorageDataDir).TrimEnd('\','/')) -or
            (-not $IsolatedRuntime -and @($runtimePrefixes | Where-Object { $source.StartsWith($_, [StringComparison]::OrdinalIgnoreCase) }).Count -gt 0)
        )
    })
    if ($inspection.Name -ne "/$ObjectStorageContainer" -or $binding.Count -ne 1 -or
        [string]$binding[0].HostIp -ne '127.0.0.1' -or
        [string]$binding[0].HostPort -ne [string]$ObjectStoragePort -or $ownedMount.Count -eq 0) {
        throw 'Object-storage container identity/ownership mismatch; nothing was stopped.'
    }
}
if ($storageListener -and (-not $inspection -or -not $inspection.State.Running)) {
    throw 'Object-storage port 19000 is occupied by an unknown process; nothing was stopped.'
}

if ($ValidateOnly) {
    Write-Host 'LOCAL_INFRASTRUCTURE_STOP_PREFLIGHT=PASS'
    return
}

if ($geoListener -and -not $preserveExternalGeoServer) {
    $listenerPid = [int]$geoListener.OwningProcess
    Stop-LocalVerifiedProcesses -ProcessChain $geoChain -ListenerProcessId $listenerPid `
        -OwnershipMarkers @($geoRuntimeRoot, 'start.jar')
    Wait-LocalPortClosed -Port $GeoServerPort -TimeoutSeconds 20
    Write-Host "GEOSERVER_$($GeoServerPort)_STOP_GATE=PASS"
}
elseif ($preserveExternalGeoServer) { Write-Host "GEOSERVER_$($GeoServerPort)=SHARED_EXTERNAL_READ_ONLY_PRESERVED" }
else { Write-Host "GEOSERVER_$($GeoServerPort)_STOP_GATE=PASS (already stopped)" }

if ($inspection -and $inspection.State.Running) {
    & docker stop --time 20 $ObjectStorageContainer | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Owned object-storage container failed to stop.' }
    Wait-LocalPortClosed -Port $ObjectStoragePort -TimeoutSeconds 30
    Write-Host "OBJECT_STORAGE_$($ObjectStoragePort)_STOP_GATE=PASS"
}
else { Write-Host "OBJECT_STORAGE_$($ObjectStoragePort)_STOP_GATE=PASS (already stopped)" }

Write-Host 'REDIS_6379=REUSED_SHARED_NOT_STOPPED'
Write-Host 'POSTGRES_5432=REUSED_SHARED_NOT_STOPPED'
Write-Host 'LOCAL_INFRASTRUCTURE_STOP_GATE=PASS'
