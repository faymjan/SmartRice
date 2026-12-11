[CmdletBinding()]
param([switch]$PassThru)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'canonical-runtime-pins.ps1')
$contract = Import-CanonicalLocalRuntimeContract

function Unwrap-Data($response) {
    if ($null -ne $response.PSObject.Properties['data']) { return $response.data }
    return $response
}

$results = foreach ($service in $contract.Services) {
    $base = "http://127.0.0.1:$($service.Port)"
    try {
        $health = Unwrap-Data (Invoke-RestMethod "$base/api/health" -TimeoutSec 5)
        $version = Unwrap-Data (Invoke-RestMethod "$base/api/version" -TimeoutSec 5)
        $manifest = Unwrap-Data (Invoke-RestMethod "$base/api/manifest" -TimeoutSec 5)
        $openApi = Invoke-RestMethod "$base/openapi.json" -TimeoutSec 8
        if ($health.ok -ne $true -or
            [string]$version.id -ne [string]$service.ServiceId -or
            [string]$version.source_repo.TrimEnd('/') -ne [string]$contract.SourceRepo -or
            [string]$version.source_commit -ne [string]$service.SourceCommit -or
            $version.source_worktree_dirty -ne $false -or
            ([string]$version.entrypoint).Replace('\', '/') -ne [string]$service.EntryPoint -or
            [IO.Path]::GetFullPath([string]$version.process_cwd) -ne
                [IO.Path]::GetFullPath((Join-Path ([string]$service.RuntimeRoot) ([string]$service.ModuleDirectory))) -or
            [string]$manifest.id -ne [string]$service.ServiceId -or
            [string]$manifest.algorithm_key -ne [string]$service.AlgorithmKey -or
            [string]$manifest.contract_version -ne [string]$service.ContractVersion -or
            [string]$manifest.machine_rate_unit -ne [string]$service.MachineRateUnit -or
            [string]$manifest.manifest_contract_sha256 -ne [string]$service.ManifestFingerprint) {
            throw 'accepted identity mismatch'
        }
        if ($null -ne $service.RateSemantics -and
            [string]$manifest.rate_semantics -ne [string]$service.RateSemantics) {
            throw 'rate semantics mismatch'
        }
        foreach ($endpoint in $service.RequiredEndpoints) {
            $parts = ([string]$endpoint).Split(' ', 2)
            $method = $parts[0].ToLowerInvariant()
            $path = $parts[1]
            $pathNode = $openApi.paths.PSObject.Properties[$path].Value
            if ($null -eq $pathNode -or $null -eq $pathNode.PSObject.Properties[$method]) {
                throw "required endpoint missing: $endpoint"
            }
        }
        [pscustomobject]@{ Algorithm=$service.Name; URL=$base; BuildIdentity=$version.source_commit; Status='PASS'; Error=$null }
    }
    catch {
        [pscustomobject]@{ Algorithm=$service.Name; URL=$base; BuildIdentity=$null; Status='FAIL'; Error=$_.Exception.Message }
    }
}

$failed = @($results | Where-Object Status -ne 'PASS')
if ($failed.Count -ne 0) {
    $failed | Format-Table Algorithm,URL,Status,Error -AutoSize | Out-String | Write-Error
    throw "Canonical contract verification failed for $($failed.Count) service(s)."
}
if ($PassThru) { return $results }
$results | Format-Table Algorithm,URL,BuildIdentity,Status -AutoSize
