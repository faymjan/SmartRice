[CmdletBinding()]
param(
    [string]$ContractPath = (Join-Path $PSScriptRoot 'canonical-local-runtime-contract.psd1'),
    [switch]$ValidateOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local-runtime-process.ps1')
. (Join-Path $PSScriptRoot 'canonical-runtime-pins.ps1')

$contract = Import-CanonicalLocalRuntimeContract -ContractPath $ContractPath
$verified = @()
foreach ($serviceValue in $contract.Services) {
    $service = [hashtable]$serviceValue
    $listener = Get-LocalPortListener -Port ([int]$service.Port)
    if (-not $listener) {
        $verified += [pscustomobject]@{ Service=$service; Listener=$null; Chain=@(); Version=$null }
        continue
    }

    $runtimeRoot = [IO.Path]::GetFullPath([string]$service.RuntimeRoot)
    if (-not (Test-Path -LiteralPath $runtimeRoot -PathType Container)) {
        throw "Canonical $($service.Name) runtime root is missing; nothing was stopped."
    }
    $head = (& git -C $runtimeRoot rev-parse HEAD 2>$null).Trim()
    $dirty = @(& git -C $runtimeRoot status --porcelain 2>$null)
    if ($LASTEXITCODE -ne 0 -or $head -ne [string]$service.SourceCommit -or $dirty.Count -ne 0) {
        throw "Canonical $($service.Name) runtime source identity mismatch or dirty; nothing was stopped."
    }

    $base = "http://127.0.0.1:$($service.Port)"
    try {
        $health = Get-UnwrappedResponseData (Invoke-RestMethod "$base/api/health" -TimeoutSec 5)
        $version = Get-UnwrappedResponseData (Invoke-RestMethod "$base/api/version" -TimeoutSec 5)
        $manifest = Get-UnwrappedResponseData (Invoke-RestMethod "$base/api/manifest" -TimeoutSec 5)
    }
    catch { throw "Canonical $($service.Name) identity endpoint failed; nothing was stopped." }
    if ($health.ok -ne $true -or
        [string]$version.id -ne [string]$service.ServiceId -or
        [string]$version.source_repo.TrimEnd('/') -ne [string]$contract.SourceRepo -or
        [string]$version.source_commit -ne [string]$service.SourceCommit -or
        $version.source_worktree_dirty -ne $false -or
        ([string]$version.entrypoint).Replace('\', '/') -ne [string]$service.EntryPoint -or
        [IO.Path]::GetFullPath([string]$version.process_cwd) -ne
            [IO.Path]::GetFullPath((Join-Path $runtimeRoot ([string]$service.ModuleDirectory))) -or
        [string]$manifest.id -ne [string]$service.ServiceId -or
        [string]$manifest.algorithm_key -ne [string]$service.AlgorithmKey -or
        [string]$manifest.manifest_contract_sha256 -ne [string]$service.ManifestFingerprint) {
        throw "Canonical $($service.Name) accepted identity mismatch; nothing was stopped."
    }

    $listenerPid = [int]$listener.OwningProcess
    if ([int]$version.process_id -ne $listenerPid) {
        throw "Canonical $($service.Name) listener/version PID mismatch; nothing was stopped."
    }
    $chain = @(Get-LocalProcessChain -StartProcessId $listenerPid)
    Assert-ProcessChainMarkers -ProcessChain $chain `
        -Markers @([string]$service.ProcessMarker, [string]$service.Port) `
        -FailureMessage "Canonical $($service.Name) listener process identity mismatch; nothing was stopped."
    $verified += [pscustomobject]@{ Service=$service; Listener=$listener; Chain=$chain; Version=$version }
}

if ($ValidateOnly) {
    Write-Host 'CANONICAL_ALGORITHMS_STOP_PREFLIGHT=PASS'
    return
}

# All listeners are verified before the first stop, preventing partial shutdown
# when any occupied Canonical port has an unknown or mismatched identity.
foreach ($item in $verified) {
    $service = $item.Service
    if (-not $item.Listener) {
        Write-Host "CANONICAL_$($service.Label)_$($service.Port)_STOP_GATE=PASS (already stopped)"
        continue
    }
    $listenerPid = [int]$item.Listener.OwningProcess
    Stop-LocalVerifiedProcesses -ProcessChain $item.Chain -ListenerProcessId $listenerPid `
        -OwnershipMarkers @([string]$service.RuntimeRoot, "--port $($service.Port)", "SMART_PORT='$($service.Port)'")
    Wait-LocalPortClosed -Port ([int]$service.Port)
    Write-Host "CANONICAL_$($service.Label)_$($service.Port)_STOP_GATE=PASS"
}
Write-Host 'CANONICAL_ALGORITHMS_EXPLICIT_STOP_GATE=PASS'
