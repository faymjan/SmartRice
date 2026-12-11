[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))

function Assert-Contract {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
}

. (Join-Path $root 'scripts\runtime-instance-contract.ps1')
Import-Module (Join-Path $root 'scripts\runtime-control-plane.psm1') -Force

$rootDirty = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $root
$rootIdentityMode = if($rootDirty.RelevantDirty){'DIRTY_FINGERPRINT_BOUND'}else{'CLEAN_HEAD_BOUND'}
$first = Get-RuntimeInstanceContract -ProjectRoot $root -BackendPort 19980 -FrontendPort 19981 -AdapterPort 19982 -ObjectStoragePort 19983 -ObjectStorageConsolePort 19984 -GeoServerPort 19985 -RuntimeIdentityMode $rootIdentityMode
$second = Get-RuntimeInstanceContract -ProjectRoot $root -BackendPort 19980 -FrontendPort 19981 -AdapterPort 19982 -ObjectStoragePort 19983 -ObjectStorageConsolePort 19984 -GeoServerPort 19985 -RuntimeIdentityMode $rootIdentityMode
Assert-Contract ($first.runtime_instance_id -eq $second.runtime_instance_id) 'Runtime instance identity is not deterministic.'
Assert-Contract ($first.runtime_instance_id -match '^qa-[0-9a-f]{12}$') 'Runtime instance id exposes an invalid identity.'
Assert-Contract ($first.storage_bucket -eq "smart-rice-$($first.runtime_instance_id)") 'Storage bucket is not instance scoped.'
Assert-Contract ($first.storage_namespace -eq "qa/$($first.runtime_instance_id)") 'Storage namespace is not instance scoped.'
Assert-Contract ($first.shared_external_components -contains 'postgres' -and $first.shared_external_components -contains 'redis') 'Shared service classification changed.'
Assert-Contract ($first.data_geoserver_identity.required_2026_layers.Count -eq 6) 'GeoServer six-layer identity contract is incomplete.'
Assert-Contract ([double]$first.data_geoserver_identity.yield_native_east_boundary -eq 121.9742374) 'Yield native east boundary changed.'
Assert-Contract ([double]$first.data_geoserver_identity.yield_declared_compatibility_east -eq 122.1129373) 'Yield compatibility east boundary changed.'

$temp = Join-Path ([IO.Path]::GetTempPath()) "smart-rice-runtime-contract-$([Guid]::NewGuid().ToString('N'))"
New-Item -ItemType Directory -Path $temp | Out-Null
try {
    $fixture = $first | ConvertTo-Json -Depth 8 | ConvertFrom-Json
    $fixture.manifest_path = Join-Path $temp 'runtime-instance.json'
    Save-RuntimeInstanceContract -Contract $fixture | Out-Null
    $collision = $first | ConvertTo-Json -Depth 8 | ConvertFrom-Json
    $collision.manifest_path = $fixture.manifest_path
    $collision.storage_bucket = 'smart-rice-collision'
    $rejected = $false
    try { Save-RuntimeInstanceContract -Contract $collision | Out-Null } catch { $rejected = $_.Exception.Message -match 'collision' }
    Assert-Contract $rejected 'Namespace collision was not rejected.'
}
finally {
    Remove-Item -LiteralPath $temp -Recurse -Force
}

$registry = @(Get-RuntimeControlRegistry -ProjectRoot $root -BackendPort 19980 -FrontendPort 19981 -AdapterPort 19982 -ObjectStoragePort 19983 -GeoServerPort 19985)
Assert-Contract (($registry | Where-Object Name -eq 'postgres').LifecycleCapability -eq 'PRESERVE_ONLY') 'Postgres can be stopped by the isolated runtime.'
Assert-Contract (($registry | Where-Object Name -eq 'redis').LifecycleCapability -eq 'PRESERVE_ONLY') 'Redis can be stopped by the isolated runtime.'
$externalGeoContract = Get-RuntimeInstanceContract -ProjectRoot $root -GeoServerPort 19985 `
    -GeoServerDataRoot (Join-Path $root '.runtime\external-geoserver\data') `
    -GeoServerOwnership SHARED_EXTERNAL_READ_ONLY -RuntimeIdentityMode $rootIdentityMode
$externalGeo = Get-RuntimeControlRegistry -ProjectRoot $root -GeoServerPort 19985 -RuntimeContract $externalGeoContract |
    Where-Object Name -eq 'geoserver'
Assert-Contract ($externalGeo.Ownership -eq 'SHARED_EXTERNAL' -and $externalGeo.LifecycleCapability -eq 'PRESERVE_ONLY') `
    'Explicit read-only GeoServer reuse must be preserved by teardown.'

$ensureText = Get-Content -Raw -LiteralPath (Join-Path $root 'scripts\ensure-local-infrastructure.ps1')
$stopText = Get-Content -Raw -LiteralPath (Join-Path $root 'scripts\stop-local-infrastructure.ps1')
$controlText = Get-Content -Raw -LiteralPath (Join-Path $root 'scripts\runtime-control-plane.psm1')
$contractText = Get-Content -Raw -LiteralPath (Join-Path $root 'scripts\runtime-instance-contract.ps1')
$launcherText = Get-Content -Raw -LiteralPath (Join-Path $root 'SMART_RICE_START_LOCAL_SECURE.ps1')
foreach ($marker in @('com.smart-rice.runtime-instance','com.smart-rice.source-identity','com.smart-rice.storage-namespace','com.smart-rice.storage-bucket')) {
    Assert-Contract ($contractText.Contains($marker)) "Ownership marker is missing: $marker"
}
Assert-Contract ($ensureText.Contains('Get-RuntimeObjectStorageIdentityAssessment') -and $stopText.Contains('Get-RuntimeObjectStorageIdentityAssessment')) 'Startup and teardown must share object-storage identity assessment.'
Assert-Contract ($ensureText -match 'identity/ownership mismatch; nothing was stopped') 'Ownership mismatch does not fail closed.'
Assert-Contract ($stopText -match 'REDIS_6379=REUSED_SHARED_NOT_STOPPED') 'Redis preservation evidence is missing.'
Assert-Contract ($stopText -match 'POSTGRES_5432=REUSED_SHARED_NOT_STOPPED') 'Postgres preservation evidence is missing.'
Assert-Contract ($stopText -match 'if \(\$geoListener -and -not \$preserveExternalGeoServer\)') 'Read-only shared GeoServer can enter the managed stop path.'
Assert-Contract ($controlText -match 'object_storage\.ownership' -and $controlText -match 'object_storage\.namespace') 'Object-storage doctor divergences are incomplete.'
Assert-Contract ($controlText -match 'backend\.identity' -and $controlText -match 'sourceCommit' -and $controlText -match 'actualRoot') 'Stale backend identity cannot be rejected.'
Assert-Contract ($controlText -match 'geoserver\.data_identity') 'GeoServer data identity divergence is missing.'
Assert-Contract ($controlText -match 'adapter\.venv\.manifest\.missing') 'Adapter manifest divergence is missing.'
Assert-Contract ($launcherText -match 'SMART_RICE_RUNTIME_INSTANCE_ID') 'Backend runtime instance propagation is missing.'

$serialized = $first | ConvertTo-Json -Depth 8
Assert-Contract ($serialized -notmatch '(?i)password|secret|token|cookie|private.?key') 'Runtime contract contains secret-shaped fields.'
$trace = New-RuntimeTimingTrace -Component 'runtime-isolation-test'
[void](Add-RuntimeTimingStep -Trace $trace -Step 'identity' -ReuseDecision 'MISS' -CacheDecision 'MISS' -Action { $true })
Assert-Contract ($trace.steps[0].PSObject.Properties.Name -contains 'duration_ms' -and $trace.steps[0].PSObject.Properties.Name -contains 'identity_match' -and $trace.steps[0].PSObject.Properties.Name -contains 'readiness_result') 'Timing trace schema is incomplete.'

$healthyComponents = @(
    [pscustomobject]@{ component='object-storage'; firstDivergence='' },
    [pscustomobject]@{ component='backend'; firstDivergence='' },
    [pscustomobject]@{ component='postgres' }
)
Assert-Contract ($null -eq (Select-RuntimeFirstDivergence -Components $healthyComponents)) 'A healthy component set must not emit or throw a first divergence.'
$backendDivergence = @(
    [pscustomobject]@{ component='backend'; firstDivergence='backend.readiness' },
    [pscustomobject]@{ component='frontend'; firstDivergence='frontend.readiness' }
)
Assert-Contract ((Select-RuntimeFirstDivergence -Components $backendDivergence) -eq 'backend.readiness') 'First-divergence priority changed.'

$status = Get-RuntimeControlPlaneStatus -ProjectRoot $root -BackendPort 19980 -FrontendPort 19981 -AdapterPort 19982 -ObjectStoragePort 19983 -GeoServerPort 19985
foreach ($field in @('runtime_instance_id','source_identity','source_root','storage_namespace','storage_owner','storage_bucket','backend_identity','geoserver_data_identity','readiness','reusable','first_divergence')) {
    Assert-Contract ($status.PSObject.Properties.Name -contains $field) "Isolated status field is missing: $field"
}
$storageStatus = $status.components | Where-Object component -eq 'object-storage' | Select-Object -First 1
if ($storageStatus.firstDivergence) {
    if($status.contract_validation -eq 'PASS') {
        Assert-Contract ($status.first_divergence -eq 'object_storage.ownership') 'Doctor first divergence must prioritize object-storage ownership before startup.'
    } else {
        Assert-Contract ($status.first_divergence -match '^(source\.|runtime_instance)') 'Invalid source manifest must report its source divergence before component startup.'
    }
} else {
    Assert-Contract ($storageStatus.reusable -eq $true) 'A running isolated object-storage instance must pass ownership before later divergences are reported.'
}

Write-Host 'QA_RUNTIME_ISOLATION_V1_CONTRACT=PASS'
Write-Host 'OBJECT_STORAGE_OWNERSHIP_FAIL_CLOSED=PASS'
Write-Host 'SHARED_POSTGRES_REDIS_PRESERVATION=PASS'
Write-Host 'GEOSERVER_DATA_IDENTITY_CONTRACT=PASS'
Write-Host 'SECRET_REDACTION_CONTRACT=PASS'
