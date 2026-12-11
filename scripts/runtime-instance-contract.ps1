#Requires -Version 7.0

Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'source-identity-scope.ps1')

function Get-RuntimeInstanceContract {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][string]$ProjectRoot,
        [int]$BackendPort = 12653,
        [int]$FrontendPort = 16539,
        [int]$AdapterPort = 18088,
        [int]$ObjectStoragePort = 19000,
        [int]$ObjectStorageConsolePort = 19001,
        [int]$GeoServerPort = 8080,
        [string]$GeoServerDataRoot = '',
        [ValidateSet('CLEAN_HEAD_BOUND', 'DIRTY_FINGERPRINT_BOUND')]
        [string]$RuntimeIdentityMode = 'CLEAN_HEAD_BOUND',
        [ValidateSet('QA_ISOLATED', 'PRODUCTION')]
        [string]$RuntimeMode = 'QA_ISOLATED',
        [ValidateSet('MANAGED_BY_THIS_WORKTREE', 'SHARED_EXTERNAL_READ_ONLY')]
        [string]$GeoServerOwnership = 'MANAGED_BY_THIS_WORKTREE'
    )

    $root = [IO.Path]::GetFullPath($ProjectRoot).TrimEnd('\', '/')
    $head = (& git -C $root rev-parse HEAD 2>$null).Trim().ToLowerInvariant()
    if ($LASTEXITCODE -ne 0 -or $head -notmatch '^[0-9a-f]{40}$') {
        throw "Unable to resolve Git source identity for runtime root: $root"
    }
    $branchOutput = @(& git -C $root branch --show-current 2>$null)
    $branch = ($branchOutput -join '').Trim()
    if ([string]::IsNullOrWhiteSpace($branch)) { $branch = 'detached' }
    $remoteOutput = @(& git -C $root config --get remote.origin.url 2>$null)
    $remote = ($remoteOutput -join '').Trim()
    if ([string]::IsNullOrWhiteSpace($remote)) { $remote = 'origin-unconfigured' }
    $dirtyIdentity = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $root -Component Runtime
    if ($RuntimeIdentityMode -eq 'DIRTY_FINGERPRINT_BOUND' -and $RuntimeMode -ne 'QA_ISOLATED') {
        throw 'DIRTY_FINGERPRINT_BOUND is authorized only for an explicit QA_ISOLATED runtime.'
    }

    $bytes = [Text.Encoding]::UTF8.GetBytes("$remote`n$root`n$branch")
    $digest = [Security.Cryptography.SHA256]::HashData($bytes)
    $identityHash = ([BitConverter]::ToString($digest) -replace '-', '').ToLowerInvariant()
    $short = $identityHash.Substring(0, 12)
    $runtimeId = "qa-$short"
    $container = "smart-rice-$runtimeId"
    $bucket = "smart-rice-$runtimeId"
    $namespace = "qa/$runtimeId"
    $runtimeRoot = Join-Path $root '.runtime'
    $storageRoot = Join-Path $runtimeRoot "object-storage\$runtimeId"
    $manifestPath = Join-Path $runtimeRoot 'runtime-control-plane\runtime-instance.json'
    $geoDataRoot = if ([string]::IsNullOrWhiteSpace($GeoServerDataRoot)) {
        Join-Path $runtimeRoot 'geoserver\2.28.5\data'
    } else {
        [IO.Path]::GetFullPath($GeoServerDataRoot)
    }
    $managed = @('backend', 'frontend', 'adapter', 'object-storage')
    $shared = @('postgres', 'redis')
    if ($GeoServerOwnership -eq 'MANAGED_BY_THIS_WORKTREE') { $managed += 'geoserver' } else { $shared += 'geoserver' }

    [pscustomobject]@{
        contract_version = 'QA_RUNTIME_INSTANCE_CONTRACT_V2'
        runtime_instance_id = $runtimeId
        repository_identity = 'faymjan/smart-rice'
        source_identity = "$remote|$root|$branch"
        branch = $branch
        source_root = $root
        source_head = $head
        worktree_identity = $short
        runtime_mode = $RuntimeMode
        runtime_identity_mode = $RuntimeIdentityMode
        runtime_scope_clean = [bool]$dirtyIdentity.RuntimeScopeClean
        runtime_dirty_fingerprint = [string]$dirtyIdentity.DirtyFingerprint
        runtime_dirty_file_count = [int]$dirtyIdentity.RelevantEntryCount
        runtime_dirty_files_digest = [string]$dirtyIdentity.DirtyFilesDigest
        storage_namespace = $namespace
        storage_ownership = 'MANAGED_BY_THIS_WORKTREE'
        storage_container = $container
        storage_endpoint = "http://127.0.0.1:$ObjectStoragePort"
        storage_console_endpoint = "http://127.0.0.1:$ObjectStorageConsolePort"
        storage_bucket = $bucket
        storage_root = $storageRoot
        backend_instance = [pscustomobject]@{ port = $BackendPort; source_scope = 'backend-runtime' }
        frontend_instance = [pscustomobject]@{ port = $FrontendPort; source_scope = 'web' }
        adapter_instance = [pscustomobject]@{ port = $AdapterPort; source_scope = 'adapter-runtime' }
        data_geoserver_identity = [pscustomobject]@{
            port = $GeoServerPort
            data_root = $geoDataRoot
            identity_mode = if ($GeoServerOwnership -eq 'MANAGED_BY_THIS_WORKTREE') { 'WORKTREE_DATA_DIRECTORY' } else { 'EXPLICIT_SHARED_READ_ONLY_DATA_DIRECTORY' }
            ownership = $GeoServerOwnership
            required_2026_layers = @(
                'paddy_2026_grainProteinContent',
                'paddy_2026_yield',
                'paddy_2026_jointingLai',
                'paddy_2026_bootingLai',
                'paddy_2026_jointingLna',
                'paddy_2026_bootingLna'
            )
            yield_native_east_boundary = 121.9742374
            yield_declared_compatibility_east = 122.1129373
        }
        managed_components = $managed
        shared_external_components = $shared
        qa_auth_mode = 'NORMAL_AUTHORIZED_QA_LOGIN_ONLY'
        created_at = (Get-Date).ToUniversalTime().ToString('o')
        manifest_path = $manifestPath
    }
}

function Get-RuntimeObjectStorageExpectedLabels {
    [CmdletBinding()]
    param([Parameter(Mandatory = $true)]$Contract)

    $identityMode = if ($Contract.PSObject.Properties['runtime_identity_mode']) { [string]$Contract.runtime_identity_mode } else { 'CLEAN_HEAD_BOUND' }
    $dirtyFingerprint = if ($Contract.PSObject.Properties['runtime_dirty_fingerprint']) { [string]$Contract.runtime_dirty_fingerprint } else { 'CLEAN' }
    $sourceHead = if ($Contract.PSObject.Properties['source_head']) { [string]$Contract.source_head } else { 'UNKNOWN' }
    $dirtyFilesDigest = if ($Contract.PSObject.Properties['runtime_dirty_files_digest']) { [string]$Contract.runtime_dirty_files_digest } else { 'UNKNOWN' }
    return [ordered]@{
        'com.smart-rice.runtime-instance' = [string]$Contract.runtime_instance_id
        'com.smart-rice.source-identity' = [string]$Contract.worktree_identity
        'com.smart-rice.component' = 'object-storage'
        'com.smart-rice.ownership' = 'MANAGED'
        'com.smart-rice.storage-namespace' = [string]$Contract.storage_namespace
        'com.smart-rice.storage-bucket' = [string]$Contract.storage_bucket
        'com.smart-rice.runtime-identity-mode' = $identityMode
        'com.smart-rice.dirty-fingerprint' = $dirtyFingerprint
        'com.smart-rice.source-head' = $sourceHead
        'com.smart-rice.dirty-files-digest' = $dirtyFilesDigest
        'com.smart-rice.managed-by' = 'smart-rice-runtime-control-plane'
    }
}

function Get-RuntimeObjectStorageIdentityAssessment {
    [CmdletBinding()]
    param(
        $Inspection,
        [Parameter(Mandatory = $true)]$Contract
    )

    if (-not $Inspection) {
        return [pscustomobject]@{
            IdentityMatch = $false; NamespaceMatch = $false; OwnershipMatch = $false
            LegacyContractDetected = $false; UpgradeEligible = $false
            UpgradeReason = 'CONTAINER_MISSING'; FirstDivergence = 'object_storage.ownership'
            DataMountMatch = $false; PortBindingMatch = $false; SourceRootMatch = $false
        }
    }

    $labels = $Inspection.Config.Labels
    $expected = Get-RuntimeObjectStorageExpectedLabels -Contract $Contract
    $legacyLabelNames = @(
        'com.smart-rice.runtime-instance', 'com.smart-rice.source-identity',
        'com.smart-rice.component', 'com.smart-rice.ownership',
        'com.smart-rice.storage-namespace', 'com.smart-rice.storage-bucket'
    )
    $ownershipLabelNames = @(
        'com.smart-rice.runtime-instance', 'com.smart-rice.source-identity',
        'com.smart-rice.component', 'com.smart-rice.ownership'
    )
    $v2LabelNames = @($expected.Keys | Where-Object { $_ -notin $legacyLabelNames })
    $binding = @($Inspection.HostConfig.PortBindings.'9000/tcp')
    $consoleBinding = @($Inspection.HostConfig.PortBindings.'9001/tcp')
    $expectedStorageRoot = [IO.Path]::GetFullPath([string]$Contract.storage_root).TrimEnd('\', '/')
    $expectedSourceRoot = [IO.Path]::GetFullPath([string]$Contract.source_root).TrimEnd('\', '/')
    $ownedMount = @($Inspection.Mounts | Where-Object {
        $_.Type -eq 'bind' -and
        [IO.Path]::GetFullPath([string]$_.Source).TrimEnd('\', '/') -eq $expectedStorageRoot -and
        [string]$_.Destination -eq '/data'
    })
    $sourceRootMatch = $expectedStorageRoot.StartsWith($expectedSourceRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)
    $portBindingMatch = $binding.Count -eq 1 -and [string]$binding[0].HostIp -eq '127.0.0.1' -and
        [string]$binding[0].HostPort -eq [string]([uri]$Contract.storage_endpoint).Port -and
        $consoleBinding.Count -eq 1 -and [string]$consoleBinding[0].HostIp -eq '127.0.0.1' -and
        [string]$consoleBinding[0].HostPort -eq [string]([uri]$Contract.storage_console_endpoint).Port
    $ownershipMatch = $Inspection.Name -eq "/$($Contract.storage_container)" -and $portBindingMatch -and
        $ownedMount.Count -eq 1 -and $sourceRootMatch -and
        @($ownershipLabelNames | Where-Object {
            -not $labels.PSObject.Properties[$_] -or [string]$labels.$_ -ne [string]$expected[$_]
        }).Count -eq 0
    $namespaceMatch = $labels.PSObject.Properties['com.smart-rice.storage-namespace'] -and
        $labels.PSObject.Properties['com.smart-rice.storage-bucket'] -and
        [string]$labels.'com.smart-rice.storage-namespace' -eq [string]$Contract.storage_namespace -and
        [string]$labels.'com.smart-rice.storage-bucket' -eq [string]$Contract.storage_bucket
    $presentV2Labels = @($v2LabelNames | Where-Object { $labels.PSObject.Properties[$_] })
    $v2IdentityMatch = @($v2LabelNames | Where-Object {
        -not $labels.PSObject.Properties[$_] -or [string]$labels.$_ -ne [string]$expected[$_]
    }).Count -eq 0
    $legacyDetected = $ownershipMatch -and $namespaceMatch -and $presentV2Labels.Count -eq 0
    $identityMatch = $ownershipMatch -and $namespaceMatch -and $v2IdentityMatch
    $running = [bool]$Inspection.State.Running
    $upgradeEligible = $legacyDetected -and -not $running
    $reason = if ($identityMatch) { 'CURRENT_CONTRACT_MATCH' }
        elseif ($legacyDetected -and $running) { 'LEGACY_RUNNING_AUTO_UPGRADE_FORBIDDEN' }
        elseif ($upgradeEligible) { 'STOPPED_LEGACY_OWNERSHIP_EXACT' }
        elseif (-not $ownershipMatch) { 'OWNERSHIP_MISMATCH' }
        elseif (-not $namespaceMatch) { 'NAMESPACE_OR_BUCKET_MISMATCH' }
        elseif ($presentV2Labels.Count -gt 0 -and $presentV2Labels.Count -lt $v2LabelNames.Count) { 'PARTIAL_V2_IDENTITY_LABELS' }
        else { 'RUNTIME_IDENTITY_MISMATCH' }
    $first = if ($legacyDetected) { 'object_storage.legacy_contract' }
        elseif (-not $ownershipMatch) { 'object_storage.ownership' }
        elseif (-not $namespaceMatch) { 'object_storage.namespace' }
        elseif (-not $v2IdentityMatch) { 'object_storage.runtime_identity' }
        else { '' }

    return [pscustomobject]@{
        IdentityMatch = $identityMatch
        NamespaceMatch = [bool]$namespaceMatch
        OwnershipMatch = $ownershipMatch
        LegacyContractDetected = $legacyDetected
        UpgradeEligible = $upgradeEligible
        UpgradeReason = $reason
        FirstDivergence = $first
        DataMountMatch = $ownedMount.Count -eq 1
        PortBindingMatch = $portBindingMatch
        SourceRootMatch = $sourceRootMatch
    }
}

function Get-RuntimeObjectStorageDataEvidence {
    [CmdletBinding()]
    param([Parameter(Mandatory = $true)][string]$DataRoot)

    $root = [IO.Path]::GetFullPath($DataRoot).TrimEnd('\', '/')
    if (-not (Test-Path -LiteralPath $root -PathType Container)) {
        throw "Object-storage data root does not exist: $root"
    }
    $entries = [Collections.Generic.List[string]]::new()
    $fileCount = 0
    [long]$totalBytes = 0
    foreach ($directory in @(Get-ChildItem -LiteralPath $root -Directory -Recurse -Force -ErrorAction Stop | Sort-Object FullName)) {
        $relative = [IO.Path]::GetRelativePath($root, $directory.FullName).Replace('\', '/')
        $entries.Add("D|$relative")
    }
    foreach ($file in @(Get-ChildItem -LiteralPath $root -File -Recurse -Force -ErrorAction Stop | Sort-Object FullName)) {
        $relative = [IO.Path]::GetRelativePath($root, $file.FullName).Replace('\', '/')
        try { $hash = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant() }
        catch { throw "Object-storage data evidence cannot hash: $relative" }
        $entries.Add("F|$relative|$($file.Length)|$hash")
        $fileCount++
        $totalBytes += $file.Length
    }
    $payload = [Text.Encoding]::UTF8.GetBytes(($entries -join "`n"))
    $digest = ([BitConverter]::ToString([Security.Cryptography.SHA256]::HashData($payload)) -replace '-', '').ToLowerInvariant()
    return [pscustomobject]@{
        DataRoot = $root
        EntryCount = $entries.Count
        FileCount = $fileCount
        TotalBytes = $totalBytes
        Digest = $digest
    }
}

function Test-RuntimeObjectStorageDataEvidenceMatch {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]$Before,
        [Parameter(Mandatory = $true)]$After
    )
    return [string]$Before.DataRoot -eq [string]$After.DataRoot -and
        [int]$Before.EntryCount -eq [int]$After.EntryCount -and
        [int]$Before.FileCount -eq [int]$After.FileCount -and
        [long]$Before.TotalBytes -eq [long]$After.TotalBytes -and
        [string]$Before.Digest -eq [string]$After.Digest
}

function Save-RuntimeInstanceContract {
    [CmdletBinding()]
    param([Parameter(Mandatory = $true)]$Contract)
    if ([string]$Contract.runtime_identity_mode -eq 'CLEAN_HEAD_BOUND' -and -not [bool]$Contract.runtime_scope_clean) {
        throw 'CLEAN_HEAD_BOUND runtime source must be clean.'
    }
    if ([string]$Contract.runtime_identity_mode -eq 'DIRTY_FINGERPRINT_BOUND') {
        if ([string]$Contract.runtime_mode -ne 'QA_ISOLATED') {
            throw 'DIRTY_FINGERPRINT_BOUND is authorized only for QA_ISOLATED.'
        }
        if ([bool]$Contract.runtime_scope_clean -or [string]$Contract.runtime_dirty_fingerprint -eq 'CLEAN') {
            throw 'DIRTY_FINGERPRINT_BOUND requires a known runtime-relevant dirty fingerprint.'
        }
    }
    $path = [string]$Contract.manifest_path
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $path) | Out-Null
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        try { $existing = Get-Content -Raw -LiteralPath $path | ConvertFrom-Json } catch { throw 'Existing runtime instance manifest is unreadable.' }
        foreach ($field in @('runtime_instance_id','source_root','branch','storage_root','storage_bucket')) {
            if ([string]$existing.$field -ne [string]$Contract.$field) {
                throw "Runtime instance manifest collision at $field; refusing overwrite."
            }
        }
    }
    Assert-RuntimeInstanceContract -Contract $Contract -ProjectRoot ([string]$Contract.source_root) | Out-Null
    $json = $Contract | ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($path, $json, [Text.UTF8Encoding]::new($false))
    return $path
}

function Read-RuntimeInstanceContract {
    [CmdletBinding()]
    param([Parameter(Mandatory = $true)][string]$ProjectRoot)
    $path = Join-Path ([IO.Path]::GetFullPath($ProjectRoot)) '.runtime\runtime-control-plane\runtime-instance.json'
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    try { return Get-Content -Raw -LiteralPath $path | ConvertFrom-Json } catch { return $null }
}

function Assert-RuntimeInstanceContract {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]$Contract,
        [Parameter(Mandatory = $true)][string]$ProjectRoot
    )
    $expected = Get-RuntimeInstanceContract -ProjectRoot $ProjectRoot `
        -BackendPort ([int]$Contract.backend_instance.port) `
        -FrontendPort ([int]$Contract.frontend_instance.port) `
        -AdapterPort ([int]$Contract.adapter_instance.port) `
        -ObjectStoragePort ([uri]$Contract.storage_endpoint).Port `
        -ObjectStorageConsolePort ([uri]$Contract.storage_console_endpoint).Port `
        -GeoServerPort ([int]$Contract.data_geoserver_identity.port) `
        -GeoServerDataRoot ([string]$Contract.data_geoserver_identity.data_root) `
        -GeoServerOwnership ([string]$Contract.data_geoserver_identity.ownership) `
        -RuntimeIdentityMode ([string]$Contract.runtime_identity_mode) `
        -RuntimeMode ([string]$Contract.runtime_mode)
    foreach ($field in @(
        'runtime_instance_id','source_root','source_head','worktree_identity','storage_container',
        'storage_bucket','storage_namespace','runtime_identity_mode','runtime_scope_clean',
        'runtime_dirty_fingerprint','runtime_dirty_file_count','runtime_dirty_files_digest'
    )) {
        if ([string]$Contract.$field -ne [string]$expected.$field) {
            throw "Runtime instance contract mismatch at $field."
        }
    }
    foreach ($field in @('data_root','identity_mode','ownership','port')) {
        if ([string]$Contract.data_geoserver_identity.$field -ne [string]$expected.data_geoserver_identity.$field) {
            throw "Runtime instance GeoServer contract mismatch at $field."
        }
    }
    return $true
}
