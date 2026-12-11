[CmdletBinding()]
param([string]$ProjectRoot = '', [int]$BackendPort = 12653, [int]$FrontendPort = 16539, [int]$AdapterPort = 18088, [int]$ObjectStoragePort = 19000, [int]$GeoServerPort = 8080, [switch]$Json)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) { [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..')) } else { [IO.Path]::GetFullPath($ProjectRoot) }
Import-Module (Join-Path $PSScriptRoot 'runtime-control-plane.psm1') -Force
$status = Get-RuntimeControlPlaneStatus -ProjectRoot $root -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort
if ($Json) { $status | ConvertTo-Json -Depth 8; exit 0 }
$status | Select-Object runtime_identity_mode,source_head,runtime_scope_clean,runtime_dirty_fingerprint,runtime_dirty_file_count,source_identity_match,runtime_instance_id,storage_namespace,storage_owner,storage_bucket,legacy_contract_detected,legacy_runtime_upgrade_eligible,legacy_runtime_upgrade_reason,reusable,contract_validation,first_divergence | Format-List
$status.components | Select-Object component,state,ownership,pid,port,identityMatch,readiness,runtimeInstance,legacyContractDetected,upgradeEligible,firstDivergence,reusable | Format-Table -AutoSize
if (-not $status.reusable) { exit 2 }
