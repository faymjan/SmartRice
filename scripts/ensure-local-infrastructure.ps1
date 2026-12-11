[CmdletBinding()]
param(
    [string]$PostgresServiceName = $(if ($env:SMART_RICE_POSTGRES_SERVICE_NAME) { $env:SMART_RICE_POSTGRES_SERVICE_NAME } else { 'postgresql-x64-17' }),
    [string]$RedisServiceName = $(if ($env:SMART_RICE_REDIS_SERVICE_NAME) { $env:SMART_RICE_REDIS_SERVICE_NAME } else { 'Redis' }),
    [string]$ObjectStorageContainer = 'smart-rice-local-minio',
    [ValidateRange(1024, 65535)][int]$ObjectStoragePort = 19000,
    [ValidateRange(1024, 65535)][int]$ObjectStorageConsolePort = 19001,
    [string]$ObjectStorageDataDir,
    [string]$StorageBucket = 'smart-rice-images',
    [string]$RuntimeInstanceId,
    [ValidateSet('CLEAN_HEAD_BOUND', 'DIRTY_FINGERPRINT_BOUND')]
    [string]$RuntimeIdentityMode = 'CLEAN_HEAD_BOUND',
    [string]$ProjectRoot = '',
    [ValidateRange(1024, 65535)][int]$GeoServerPort = 8080,
    [string]$GeoServerDataRoot = '',
    [ValidateSet('MANAGED_BY_THIS_WORKTREE', 'SHARED_EXTERNAL_READ_ONLY')]
    [string]$GeoServerOwnership = 'MANAGED_BY_THIS_WORKTREE',
    [switch]$CreateIsolatedObjectStorage
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local-runtime-process.ps1')
. (Join-Path $PSScriptRoot 'runtime-instance-contract.ps1')
. (Join-Path $PSScriptRoot 'local-secret-store.ps1')

$projectRoot = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) { [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..')) } else { [IO.Path]::GetFullPath($ProjectRoot) }
$contract = Get-RuntimeInstanceContract -ProjectRoot $projectRoot -ObjectStoragePort $ObjectStoragePort -ObjectStorageConsolePort $ObjectStorageConsolePort -GeoServerPort $GeoServerPort -GeoServerDataRoot $GeoServerDataRoot -GeoServerOwnership $GeoServerOwnership -RuntimeIdentityMode $RuntimeIdentityMode
if (-not [string]::IsNullOrWhiteSpace($RuntimeInstanceId) -and $RuntimeInstanceId -ne $contract.runtime_instance_id) {
    throw "Runtime instance id does not match this worktree: $RuntimeInstanceId"
}
if ($CreateIsolatedObjectStorage) {
    $ObjectStorageContainer = [string]$contract.storage_container
    $StorageBucket = [string]$contract.storage_bucket
    $ObjectStorageDataDir = [string]$contract.storage_root
}
if ([string]::IsNullOrWhiteSpace($ObjectStorageDataDir)) {
    $ObjectStorageDataDir = Join-Path $projectRoot '.runtime\local-healthcheck\minio-data'
}

function Wait-InfrastructurePort {
    param([int]$Port, [int]$TimeoutSeconds = 60)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $nextHeartbeat = (Get-Date).AddSeconds(2)
    do {
        if (Test-LocalTcpPort -Port $Port) { return }
        if ((Get-Date) -ge $nextHeartbeat) {
            Write-Host "INFRASTRUCTURE_WAITING port=$Port"
            $nextHeartbeat = (Get-Date).AddSeconds(2)
        }
        Start-Sleep -Milliseconds 500
    } while ((Get-Date) -lt $deadline)
    throw "Infrastructure port $Port did not become ready within $TimeoutSeconds seconds."
}

function Wait-InfrastructureHttpReady {
    param([string]$Uri, [int]$TimeoutSeconds = 30)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $attempts = 0
    $nextHeartbeat = (Get-Date).AddSeconds(2)
    do {
        $attempts++
        try {
            $response = Invoke-WebRequest -Uri $Uri -TimeoutSec 3 -SkipHttpErrorCheck
            if ($response.StatusCode -eq 200) { return $attempts }
        }
        catch { }
        if ((Get-Date) -ge $nextHeartbeat) {
            Write-Host "INFRASTRUCTURE_HTTP_WAITING uri=$Uri attempt=$attempts"
            $nextHeartbeat = (Get-Date).AddSeconds(2)
        }
        Start-Sleep -Milliseconds 500
    } while ((Get-Date) -lt $deadline)
    throw "Infrastructure HTTP readiness timed out after $attempts attempts: $Uri"
}

function Ensure-WindowsServicePort {
    param([string]$Label, [string]$ServiceName, [int]$Port)

    Write-Host "INFRASTRUCTURE_STAGE=${Label}_SERVICE_CHECK"
    if ($ServiceName -notmatch '^[A-Za-z0-9_.-]+$') { throw "$Label service name is invalid." }
    $service = Get-CimInstance Win32_Service -Filter "Name='$ServiceName'" -ErrorAction SilentlyContinue
    if (-not $service) { throw "$Label Windows service is missing: $ServiceName" }
    $listener = Get-LocalPortListener -Port $Port
    if ($listener) {
        $chain = @(Get-LocalProcessChain -StartProcessId ([int]$listener.OwningProcess))
        if ($service.State -ne 'Running' -or
            -not ($chain | Where-Object { [int]$_.ProcessId -eq [int]$service.ProcessId })) {
            throw "$Label port $Port is occupied outside the configured shared service; nothing was stopped."
        }
        Write-Host "${Label}_${Port}=REUSED"
        Write-Host "${Label}_OWNERSHIP=SHARED_WINDOWS_SERVICE"
        return
    }
    if ($service.State -ne 'Running') {
        Start-Service -Name $ServiceName -ErrorAction Stop
        $state = 'STARTED'
    }
    else {
        $state = 'REUSED'
    }
    Wait-InfrastructurePort -Port $Port
    $listener = Get-LocalPortListener -Port $Port
    $service = Get-CimInstance Win32_Service -Filter "Name='$ServiceName'" -ErrorAction Stop
    $chain = @(Get-LocalProcessChain -StartProcessId ([int]$listener.OwningProcess))
    if (-not ($chain | Where-Object { [int]$_.ProcessId -eq [int]$service.ProcessId })) {
        throw "$Label listener identity mismatch after service startup."
    }
    Write-Host "${Label}_${Port}=$state"
    Write-Host "${Label}_OWNERSHIP=SHARED_WINDOWS_SERVICE"
}

function Get-ObjectStorageInspection {
    $raw = @(& docker inspect $ObjectStorageContainer 2>$null)
    if ($LASTEXITCODE -ne 0 -or $raw.Count -eq 0) { return $null }
    return @(ConvertFrom-Json ($raw -join "`n"))[0]
}

function Assert-ObjectStorageIdentity {
    param($Inspection)
    if (-not $Inspection) { throw "Smart Rice object-storage container is missing: $ObjectStorageContainer" }
    if ($CreateIsolatedObjectStorage) {
        $assessment = Get-RuntimeObjectStorageIdentityAssessment -Inspection $Inspection -Contract $contract
        if (-not $assessment.IdentityMatch) {
            throw "Object-storage container identity/ownership mismatch ($($assessment.UpgradeReason)); nothing was stopped."
        }
        return
    }
    $binding = @($Inspection.HostConfig.PortBindings.'9000/tcp')
    $expectedData = [IO.Path]::GetFullPath($ObjectStorageDataDir).TrimEnd('\', '/')
    $runtimePrefixes = @(Get-LocalRuntimeOwnershipPrefixes -ProjectRoot $projectRoot)
    $ownedMount = @($Inspection.Mounts | Where-Object {
        $source = [IO.Path]::GetFullPath([string]$_.Source).TrimEnd('\', '/')
        $_.Type -eq 'bind' -and (
            ($CreateIsolatedObjectStorage -and $source -eq $expectedData) -or
            (-not $CreateIsolatedObjectStorage -and @($runtimePrefixes | Where-Object { $source.StartsWith($_.TrimEnd('\', '/'), [StringComparison]::OrdinalIgnoreCase) }).Count -gt 0)
        )
    })
    if ($Inspection.Name -ne "/$ObjectStorageContainer" -or
        $binding.Count -ne 1 -or [string]$binding[0].HostIp -ne '127.0.0.1' -or
        [string]$binding[0].HostPort -ne [string]$ObjectStoragePort -or
        $ownedMount.Count -eq 0) {
        throw 'Object-storage container identity/ownership mismatch; nothing was stopped.'
    }
}

function Initialize-IsolatedObjectStorageBucket {
    if (-not $CreateIsolatedObjectStorage) { return }
    if ($StorageBucket -notmatch '^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$') {
        throw 'Isolated object-storage bucket name is invalid.'
    }
    $execArguments = @(
        'exec', $ObjectStorageContainer,
        'env', 'MC_CONFIG_DIR=/tmp/smart-rice-mc', "SMART_RICE_BUCKET=$StorageBucket",
        'sh', '-c',
        'mc alias set local http://127.0.0.1:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null 2>&1 && mc mb --ignore-existing "local/$SMART_RICE_BUCKET" >/dev/null 2>&1 && mc stat "local/$SMART_RICE_BUCKET" >/dev/null 2>&1'
    )
    & docker @execArguments
    if ($LASTEXITCODE -ne 0) { throw 'Isolated object-storage bucket initialization failed.' }
    Write-Host "OBJECT_STORAGE_BUCKET=$StorageBucket"
    Write-Host 'OBJECT_STORAGE_NAMESPACE=ISOLATED_VERIFIED'
    Write-Host 'BUCKET_READY=YES'
    Write-Host 'OBJECT_STORAGE_OWNERSHIP_GATE=PASS'
}

function New-IsolatedObjectStorageContainer {
    if (-not $CreateIsolatedObjectStorage) { return }
    $legacyEvidenceBefore = $null
    $legacyUpgrade = $false
    $existing = Get-ObjectStorageInspection
    if ($existing) {
        $assessment = Get-RuntimeObjectStorageIdentityAssessment -Inspection $existing -Contract $contract
        Write-Host "LEGACY_CONTRACT_DETECTED=$(if($assessment.LegacyContractDetected){'YES'}else{'NO'})"
        Write-Host "UPGRADE_ELIGIBLE=$(if($assessment.UpgradeEligible){'YES'}else{'NO'})"
        Write-Host "UPGRADE_REASON=$($assessment.UpgradeReason)"
        if ($assessment.IdentityMatch) {
            Write-Host 'UPGRADE_ACTION=NONE_CURRENT_CONTRACT_MATCH'
            return
        }
        if (-not $assessment.UpgradeEligible) {
            Write-Host 'UPGRADE_ACTION=REFUSED_FAIL_CLOSED'
            throw "Legacy object-storage upgrade refused: $($assessment.UpgradeReason)"
        }
        try {
            [void](Import-SmartRiceLocalSecret -ProjectRoot $projectRoot -Alias 'SMART_RICE_MINIO_ACCESS_KEY' -FileName 'RGB_S3_ACCESS_KEY.dpapi.clixml' -Required $true)
            [void](Import-SmartRiceLocalSecret -ProjectRoot $projectRoot -Alias 'SMART_RICE_MINIO_SECRET_KEY' -FileName 'RGB_S3_SECRET_KEY.dpapi.clixml' -Required $true)
        }
        finally {
            [Environment]::SetEnvironmentVariable('SMART_RICE_MINIO_ACCESS_KEY', $null, 'Process')
            [Environment]::SetEnvironmentVariable('SMART_RICE_MINIO_SECRET_KEY', $null, 'Process')
        }
        $legacyEvidenceBefore = Get-RuntimeObjectStorageDataEvidence -DataRoot $ObjectStorageDataDir
        Write-Host "DATA_ROOT_BEFORE=$($legacyEvidenceBefore.DataRoot)"
        Write-Host "BUCKET_BEFORE=$($contract.storage_bucket)"
        Write-Host "DATA_OBJECT_COUNT_BEFORE=$($legacyEvidenceBefore.FileCount)"
        Write-Host 'DATA_OBJECT_COUNT_EVIDENCE=DATA_ROOT_FILE_COUNT_AND_SHA256_TREE'
        & docker rm $ObjectStorageContainer | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Stopped owned object-storage container could not be replaced.' }
        $legacyUpgrade = $true
        Write-Host 'UPGRADE_ACTION=RECREATE_CONTAINER_PRESERVE_DATA_ROOT'
    }
    else {
        Write-Host 'LEGACY_CONTRACT_DETECTED=NO'
        Write-Host 'UPGRADE_ELIGIBLE=NO'
        Write-Host 'UPGRADE_REASON=CONTAINER_MISSING'
        Write-Host 'UPGRADE_ACTION=CREATE_NEW_CONTAINER'
        New-Item -ItemType Directory -Force -Path $ObjectStorageDataDir | Out-Null
    }
    [void](Import-SmartRiceLocalSecret -ProjectRoot $projectRoot -Alias 'SMART_RICE_MINIO_ACCESS_KEY' -FileName 'RGB_S3_ACCESS_KEY.dpapi.clixml' -Required $true)
    [void](Import-SmartRiceLocalSecret -ProjectRoot $projectRoot -Alias 'SMART_RICE_MINIO_SECRET_KEY' -FileName 'RGB_S3_SECRET_KEY.dpapi.clixml' -Required $true)
    try {
        $args = @('create', '--name', $ObjectStorageContainer)
        foreach ($label in (Get-RuntimeObjectStorageExpectedLabels -Contract $contract).GetEnumerator()) {
            $args += @('--label', "$($label.Key)=$($label.Value)")
        }
        $args += @('--publish', "127.0.0.1:$ObjectStoragePort`:9000",
            '--publish', "127.0.0.1:$ObjectStorageConsolePort`:9001",
            '--mount', "type=bind,source=$ObjectStorageDataDir,target=/data",
            '--env', "MINIO_ROOT_USER=$env:SMART_RICE_MINIO_ACCESS_KEY",
            '--env', "MINIO_ROOT_PASSWORD=$env:SMART_RICE_MINIO_SECRET_KEY",
            'minio/minio:RELEASE.2024-12-18T13-15-44Z', 'server', '/data', '--console-address', ':9001')
        & docker @args | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Isolated object-storage container creation failed.' }
        $created = Get-ObjectStorageInspection
        $createdAssessment = Get-RuntimeObjectStorageIdentityAssessment -Inspection $created -Contract $contract
        if (-not $createdAssessment.IdentityMatch) {
            throw "New object-storage container identity mismatch: $($createdAssessment.UpgradeReason)"
        }
        Write-Host 'CONTAINER_LABEL_IDENTITY_MATCH=YES'
        Write-Host 'MOUNT_MATCH=YES'
        Write-Host 'PORT_MATCH=YES'
        if ($legacyUpgrade) {
            $legacyEvidenceAfter = Get-RuntimeObjectStorageDataEvidence -DataRoot $ObjectStorageDataDir
            $evidenceMatch = Test-RuntimeObjectStorageDataEvidenceMatch -Before $legacyEvidenceBefore -After $legacyEvidenceAfter
            Write-Host "DATA_ROOT_AFTER=$($legacyEvidenceAfter.DataRoot)"
            Write-Host "DATA_ROOT_SAME=$(if($legacyEvidenceBefore.DataRoot -eq $legacyEvidenceAfter.DataRoot){'YES'}else{'NO'})"
            Write-Host "BUCKET_AFTER=$($contract.storage_bucket)"
            Write-Host 'BUCKET_SAME=YES'
            Write-Host "DATA_OBJECT_COUNT_AFTER=$($legacyEvidenceAfter.FileCount)"
            Write-Host "LEGACY_OBJECT_DATA_PRESERVED=$(if($evidenceMatch){'YES'}else{'NO'})"
            if (-not $evidenceMatch) { throw 'Legacy object-storage data evidence changed during container rebinding.' }
            Write-Host 'OBJECT_STORAGE_IDENTITY_REBIND=STOPPED_OWNED_CONTAINER_RECREATED'
        }
    }
    finally {
        [Environment]::SetEnvironmentVariable('SMART_RICE_MINIO_ACCESS_KEY', $null, 'Process')
        [Environment]::SetEnvironmentVariable('SMART_RICE_MINIO_SECRET_KEY', $null, 'Process')
    }
}

Ensure-WindowsServicePort -Label 'POSTGRES' -ServiceName $PostgresServiceName -Port 5432
Ensure-WindowsServicePort -Label 'REDIS' -ServiceName $RedisServiceName -Port 6379

$inspection = Get-ObjectStorageInspection
Write-Host 'INFRASTRUCTURE_STAGE=OBJECT_STORAGE_CHECK'
New-IsolatedObjectStorageContainer
$inspection = Get-ObjectStorageInspection
Assert-ObjectStorageIdentity -Inspection $inspection
$storageListener = Get-LocalPortListener -Port $ObjectStoragePort
if ($storageListener -and -not $inspection.State.Running) {
    throw "Object-storage port $ObjectStoragePort is occupied while the owned container is stopped; nothing was stopped."
}
if (-not $inspection.State.Running) {
    if ($storageListener) { throw "Object-storage port $ObjectStoragePort is occupied by an unknown process." }
    & docker start $ObjectStorageContainer | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Owned object-storage container failed to start.' }
    Wait-InfrastructurePort -Port $ObjectStoragePort
    $storageState = 'STARTED'
}
else {
    Wait-InfrastructurePort -Port $ObjectStoragePort
    $storageState = 'REUSED'
}
$storageHealthAttempts = Wait-InfrastructureHttpReady -Uri "http://127.0.0.1:$ObjectStoragePort/minio/health/live"
Initialize-IsolatedObjectStorageBucket
Write-Host "OBJECT_STORAGE_$ObjectStoragePort=$storageState"
Write-Host "OBJECT_STORAGE_HEALTH_ATTEMPTS=$storageHealthAttempts"

Write-Host 'INFRASTRUCTURE_STAGE=GEOSERVER_CHECK'
if ($GeoServerOwnership -eq 'SHARED_EXTERNAL_READ_ONLY') {
    $geoListener = Get-LocalPortListener -Port $GeoServerPort
    if (-not $geoListener) { throw "External read-only GeoServer has no listener on port $GeoServerPort." }
    $geoProcess = Get-CimInstance Win32_Process -Filter "ProcessId = $($geoListener.OwningProcess)" -ErrorAction Stop
    $geoRuntimeRoot = Split-Path -Parent ([IO.Path]::GetFullPath([string]$contract.data_geoserver_identity.data_root))
    if (-not ([string]$geoProcess.CommandLine).Contains($geoRuntimeRoot, [StringComparison]::OrdinalIgnoreCase) -or
        -not ([string]$geoProcess.CommandLine).Contains('start.jar', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'External read-only GeoServer process identity mismatch.'
    }
    $availableLayers = @(Get-ChildItem -LiteralPath $contract.data_geoserver_identity.data_root -Directory -Recurse -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name -Unique)
    $missingLayers = @($contract.data_geoserver_identity.required_2026_layers | Where-Object { $_ -notin $availableLayers })
    if ($missingLayers.Count -gt 0) { throw "External read-only GeoServer data identity is missing layers: $($missingLayers -join ', ')" }
    [void](Wait-InfrastructureHttpReady -Uri "http://127.0.0.1:$GeoServerPort/geoserver")
    Write-Host "GEOSERVER_$($GeoServerPort)=REUSED_SHARED_EXTERNAL_READ_ONLY"
} else {
    $geoWasRunning = $null -ne (Get-LocalPortListener -Port $GeoServerPort)
    $geo = & (Join-Path $PSScriptRoot 'start-geoserver-local.ps1') -ProjectRoot $projectRoot -Port $GeoServerPort -PassThru
    if (-not $geo -or $geo.Status -ne 'PASS') { throw 'GeoServer readiness failed.' }
    Write-Host "GEOSERVER_$($GeoServerPort)=$(if ($geoWasRunning) { 'REUSED' } else { 'STARTED' })"
}
Write-Host 'INFRASTRUCTURE_STACK_READY=PASS'
