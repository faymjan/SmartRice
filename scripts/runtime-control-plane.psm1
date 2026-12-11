Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'runtime-instance-contract.ps1')

function Get-RuntimeControlRegistry {
    param([Parameter(Mandatory = $true)][string]$ProjectRoot,
          [int]$BackendPort = 12653, [int]$FrontendPort = 16539, [int]$AdapterPort = 18088,
          [int]$ObjectStoragePort = 19000, [int]$GeoServerPort = 8080, $RuntimeContract = $null)

    $root = [IO.Path]::GetFullPath($ProjectRoot)
    $externalGeoServer = $RuntimeContract -and
        $RuntimeContract.data_geoserver_identity -and
        $RuntimeContract.data_geoserver_identity.PSObject.Properties['ownership'] -and
        [string]$RuntimeContract.data_geoserver_identity.ownership -eq 'SHARED_EXTERNAL_READ_ONLY'
    $registry = @(
        [pscustomobject]@{ Name='backend'; Role='API'; Ownership='MANAGED'; LifecycleCapability='START_STOP'; Port=$BackendPort; SourceRoot=(Join-Path $root 'server\smart-rice-server'); ExpectedIdentity='current Smart Rice commit'; Readiness='/health/ready'; Identity='/health/identity'; LogRoot=(Join-Path $root ".runtime\backend-local\$BackendPort"); StartController='scripts/start-backend-local-secure.ps1'; StopController='scripts/stop-backend-local.ps1'; ReusePolicy='IDENTITY_AND_READINESS' },
        [pscustomobject]@{ Name='frontend'; Role='UI'; Ownership='MANAGED'; LifecycleCapability='START_STOP'; Port=$FrontendPort; SourceRoot=(Join-Path $root 'web'); ExpectedIdentity='process command line contains current web root'; Readiness='/'; Identity=''; LogRoot=(Join-Path $root ".runtime\frontend-local\$FrontendPort"); StartController='scripts/start-frontend-local.ps1'; StopController='scripts/stop-frontend-local.ps1'; ReusePolicy='PROCESS_ROOT_AND_READINESS' },
        [pscustomobject]@{ Name='adapter'; Role='algorithm gateway'; Ownership='MANAGED'; LifecycleCapability='START_STOP'; Port=$AdapterPort; SourceRoot=(Join-Path $root 'rice-algorithms-server\src'); ExpectedIdentity='current Smart Rice adapter commit'; Readiness='/system/health'; Identity='/system/identity'; LogRoot=(Join-Path $root ".runtime\adapter-local\$AdapterPort"); StartController='scripts/ensure-adapter-local.ps1'; StopController='scripts/stop-backend-local.ps1'; ReusePolicy='IDENTITY_AND_READINESS' },
        [pscustomobject]@{ Name='geoserver'; Role='map server'; Ownership=if($externalGeoServer){'SHARED_EXTERNAL'}else{'MANAGED'}; LifecycleCapability=if($externalGeoServer){'PRESERVE_ONLY'}else{'START_STOP'}; Port=$GeoServerPort; SourceRoot=if($RuntimeContract){Split-Path -Parent ([string]$RuntimeContract.data_geoserver_identity.data_root)}else{(Join-Path $root '.runtime\geoserver\2.28.5')}; ExpectedIdentity='contract-bound GeoServer runtime and data directory'; Readiness='/geoserver/web/?wicket:bookmarkablePage=:org.geoserver.welcome.WelcomePage'; Identity=''; LogRoot=if($RuntimeContract){Join-Path ([string]$RuntimeContract.data_geoserver_identity.data_root) 'logs'}else{(Join-Path $root '.runtime\geoserver\2.28.5\data\logs')}; StartController=if($externalGeoServer){''}else{'scripts/start-geoserver-local.ps1'}; StopController=if($externalGeoServer){''}else{'scripts/stop-local-infrastructure.ps1'}; ReusePolicy='PROCESS_ROOT_DATA_IDENTITY_AND_READINESS' },
        [pscustomobject]@{ Name='object-storage'; Role='S3'; Ownership='MANAGED'; LifecycleCapability='START_STOP'; Port=$ObjectStoragePort; SourceRoot=(Join-Path $root '.runtime'); ExpectedIdentity='current worktree owned container mount'; Readiness='/minio/health/live'; Identity=''; LogRoot=(Join-Path $root '.runtime'); StartController='scripts/ensure-local-infrastructure.ps1'; StopController='scripts/stop-local-infrastructure.ps1'; ReusePolicy='OWNED_CONTAINER_AND_READINESS' },
        [pscustomobject]@{ Name='postgres'; Role='database'; Ownership='SHARED_EXTERNAL'; LifecycleCapability='PRESERVE_ONLY'; Port=5432; SourceRoot=''; ExpectedIdentity='configured shared Windows service'; Readiness=''; Identity=''; LogRoot=''; StartController=''; StopController=''; ReusePolicy='PRESERVE' },
        [pscustomobject]@{ Name='redis'; Role='cache/session'; Ownership='SHARED_EXTERNAL'; LifecycleCapability='PRESERVE_ONLY'; Port=6379; SourceRoot=''; ExpectedIdentity='configured shared Windows service'; Readiness=''; Identity=''; LogRoot=''; StartController=''; StopController=''; ReusePolicy='PRESERVE' }
    )
    . (Join-Path $PSScriptRoot 'canonical-runtime-pins.ps1')
    $canonical = Import-CanonicalLocalRuntimeContract
    foreach ($service in $canonical.Services) {
        $registry += [pscustomobject]@{ Name=[string]$service.Name; Role='canonical algorithm'; Ownership='SHARED_EXTERNAL'; LifecycleCapability='START_IF_MISSING_PRESERVE'; Port=[int]$service.Port; SourceRoot=[string]$service.RuntimeRoot; ExpectedIdentity=[string]$service.SourceCommit; Readiness='/api/health'; Identity='/api/version'; LogRoot=(Join-Path $root '.runtime\canonical-local'); StartController='scripts/ensure-canonical-local-runtimes.ps1'; StopController=''; ReusePolicy='PINNED_IDENTITY_AND_READINESS'; ExpectedServiceId=[string]$service.ServiceId }
    }
    return $registry
}

function Get-RuntimeControlListener {
    param([Parameter(Mandatory = $true)][int]$Port)
    Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -First 1
}

function Invoke-RuntimeControlHttpJson {
    param(
        [Parameter(Mandatory = $true)][string]$Uri,
        [switch]$AllowHttpError
    )
    try {
        if ($AllowHttpError) {
            $webResponse = Invoke-WebRequest -Uri $Uri -TimeoutSec 3 -SkipHttpErrorCheck
            if (-not $webResponse.Content) { return $null }
            $response = $webResponse.Content | ConvertFrom-Json
            if ($response.PSObject.Properties['data']) { return $response.data }
            return $response
        }
        $response = Invoke-RestMethod -Uri $Uri -TimeoutSec 3
        if ($response.PSObject.Properties['data']) { return $response.data }
        return $response
    } catch { return $null }
}

function Get-RuntimeComponentSnapshot {
    param([Parameter(Mandatory = $true)]$Component, [Parameter(Mandatory = $true)][string]$ExpectedCommit,
          [hashtable]$ListenerByPort, $RuntimeContract)

    $runtimeIdentityMode = if ($RuntimeContract.PSObject.Properties['runtime_identity_mode']) { [string]$RuntimeContract.runtime_identity_mode } else { 'CLEAN_HEAD_BOUND' }
    $runtimeDirtyFingerprint = if ($RuntimeContract.PSObject.Properties['runtime_dirty_fingerprint']) { [string]$RuntimeContract.runtime_dirty_fingerprint } else { 'CLEAN' }
    if ($Component.Name -eq 'object-storage') {
        $raw = @(& docker inspect "smart-rice-$($RuntimeContract.runtime_instance_id)" 2>$null)
        $inspection = if ($LASTEXITCODE -eq 0 -and $raw.Count -gt 0) { @(ConvertFrom-Json ($raw -join "`n"))[0] } else { $null }
        if (-not $inspection) {
            return [pscustomobject]@{ component='object-storage'; state='STOPPED'; ownership='MANAGED'; lifecycleCapability='START_STOP'; port=$Component.Port; pid=$null; sourceRoot=$Component.SourceRoot; actualSourceRoot=$null; processCommandLine=$null; expectedIdentity=$Component.ExpectedIdentity; identityMatch=$false; namespaceMatch=$false; readiness='NOT_PROBED'; runtimeInstance=$RuntimeContract.runtime_instance_id; logLocation=$Component.LogRoot; firstDivergence='object_storage.ownership'; reusable=$false; legacyContractDetected=$false; upgradeEligible=$false; upgradeReason='CONTAINER_MISSING' }
        }
        $assessment = Get-RuntimeObjectStorageIdentityAssessment -Inspection $inspection -Contract $RuntimeContract
        $mount = @($inspection.Mounts | Where-Object { $_.Type -eq 'bind' -and [IO.Path]::GetFullPath([string]$_.Source).TrimEnd('\','/') -eq [IO.Path]::GetFullPath([string]$RuntimeContract.storage_root).TrimEnd('\','/') })
        $identityMatch = [bool]$assessment.IdentityMatch
        $ready = if ($inspection.State.Running) { Invoke-RuntimeControlHttpJson -Uri "http://127.0.0.1:$($Component.Port)$($Component.Readiness)" } else { $null }
        $readinessOk = $inspection.State.Running -and $null -ne $ready
        $namespaceMatch = [bool]$assessment.NamespaceMatch
        if ($identityMatch -and $namespaceMatch -and $inspection.State.Running) {
            & docker exec $RuntimeContract.storage_container env 'MC_CONFIG_DIR=/tmp/smart-rice-status-mc' "SMART_RICE_BUCKET=$($RuntimeContract.storage_bucket)" sh -c 'mc alias set local http://127.0.0.1:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null 2>&1 && mc stat "local/$SMART_RICE_BUCKET" >/dev/null 2>&1' 2>$null
            $namespaceMatch = $LASTEXITCODE -eq 0
        }
        $first = if (-not $identityMatch) { [string]$assessment.FirstDivergence } elseif (-not $namespaceMatch) { 'object_storage.namespace' } elseif (-not $readinessOk) { 'object_storage.readiness' } else { '' }
        $state = if ($readinessOk -and $identityMatch) { 'READY' } elseif ($inspection.State.Running) { 'DEGRADED' } else { 'STOPPED' }
        if (-not $namespaceMatch -and $state -eq 'READY') { $state = 'DEGRADED' }
        return [pscustomobject]@{ component='object-storage'; state=$state; ownership='MANAGED'; lifecycleCapability='START_STOP'; port=$Component.Port; pid=$null; sourceRoot=$Component.SourceRoot; actualSourceRoot=if($mount){[string]$mount[0].Source}else{$null}; processCommandLine=$null; expectedIdentity=$Component.ExpectedIdentity; identityMatch=$identityMatch; namespaceMatch=$namespaceMatch; readiness=if($readinessOk){'PASS'}elseif($inspection.State.Running){'FAIL'}else{'NOT_PROBED'}; runtimeInstance=$RuntimeContract.runtime_instance_id; logLocation=$Component.LogRoot; firstDivergence=$first; reusable=($state -eq 'READY' -and $identityMatch -and $namespaceMatch); legacyContractDetected=[bool]$assessment.LegacyContractDetected; upgradeEligible=[bool]$assessment.UpgradeEligible; upgradeReason=[string]$assessment.UpgradeReason }
    }

    $listener = if ($null -ne $ListenerByPort) { $ListenerByPort[[int]$Component.Port] } else { Get-RuntimeControlListener -Port ([int]$Component.Port) }
    if (-not $listener) {
        return [pscustomobject]@{ component=$Component.Name; state='STOPPED'; ownership=$Component.Ownership; lifecycleCapability=$Component.LifecycleCapability; port=$Component.Port; pid=$null; sourceRoot=$Component.SourceRoot; actualSourceRoot=$null; processCommandLine=$null; expectedIdentity=$Component.ExpectedIdentity; identityMatch=$false; readiness='NOT_PROBED'; runtimeInstance=$null; logLocation=$Component.LogRoot; firstDivergence='process.listener'; reusable=$false }
    }
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)" -ErrorAction SilentlyContinue
    $commandLine = if ($process) { [string]$process.CommandLine } else { '' }
    $actualRoot = if ($commandLine -and $Component.SourceRoot -and $commandLine.Contains([string]$Component.SourceRoot, [StringComparison]::OrdinalIgnoreCase)) { $Component.SourceRoot } else { $null }
    $identity = $null
    if ($Component.Identity) {
        $identityArguments = @{ Uri = "http://127.0.0.1:$($Component.Port)$($Component.Identity)" }
        if ($Component.Name -eq 'backend' -and $runtimeIdentityMode -eq 'DIRTY_FINGERPRINT_BOUND') {
            $identityArguments.AllowHttpError = $true
        }
        $identity = Invoke-RuntimeControlHttpJson @identityArguments
    }
    $readinessOk = $true
    if ($Component.Readiness) {
        $ready = Invoke-RuntimeControlHttpJson -Uri "http://127.0.0.1:$($Component.Port)$($Component.Readiness)"
        if ($Component.Name -eq 'backend') { $readinessOk = $ready -and $ready.ok -eq $true -and [string]$ready.status -eq 'READY' }
        elseif ($Component.Name -eq 'adapter') { $readinessOk = $ready -and $ready.ok -eq $true }
        else { $readinessOk = $null -ne $ready }
    }
    $identityMatch = $true
    $first = ''
    if ($Component.Name -eq 'backend') {
        $backendProjectRoot = [IO.Path]::GetFullPath((Join-Path $Component.SourceRoot '..\..'))
        $expectedDirty = [bool](Get-SmartRiceGitDirtyState -ProjectRoot $backendProjectRoot -Component Backend).RelevantDirty
        $processIdentityMatch = $commandLine.Contains("-Dsmart.rice.runtime.identityMode=$runtimeIdentityMode", [StringComparison]::Ordinal) -and
            $commandLine.Contains("-Dsmart.rice.runtime.dirtyFingerprint=$runtimeDirtyFingerprint", [StringComparison]::Ordinal) -and
            $commandLine.Contains("-Dsmart.rice.runtime.instanceId=$($RuntimeContract.runtime_instance_id)", [StringComparison]::Ordinal)
        $identityMatch = $identity -and [string]$identity.serviceId -eq 'smart-rice-backend' -and
            [string]$identity.sourceCommit -eq $ExpectedCommit -and
            [bool]$identity.sourceWorktreeDirty -eq $expectedDirty -and
            $null -ne $actualRoot -and $processIdentityMatch
        if ($null -eq $actualRoot) { $first = 'process.source_root' }
        elseif (-not $processIdentityMatch) { $first = 'process.runtime_identity' }
        elseif (-not $identityMatch) { $first = 'backend.identity' }
    } elseif ($Component.Name -eq 'adapter') {
        $identityMatch = $identity -and [string]$identity.service_id -eq 'rice-algorithms-server' -and [string]$identity.source_commit -eq $ExpectedCommit -and $identity.source_worktree_dirty -eq $false
        if (-not $identityMatch) { $first = 'adapter.identity' }
        elseif (-not (Test-Path -LiteralPath (Join-Path ([IO.Path]::GetFullPath((Join-Path $Component.SourceRoot '..\..'))) '.runtime\adapter-local\venv-manifest.json') -PathType Leaf)) { $identityMatch = $false; $first = 'adapter.venv.manifest.missing' }
    } elseif ($Component.Name -eq 'geoserver') {
        $identityMatch = $null -ne $actualRoot
        if (-not $identityMatch) { $first = 'geoserver.ownership' }
    } elseif ($Component.Role -eq 'canonical algorithm') {
        $identityMatch = $identity -and [string]$identity.id -eq [string]$Component.ExpectedServiceId -and [string]$identity.source_commit -eq [string]$Component.ExpectedIdentity -and $identity.source_worktree_dirty -eq $false
        if (-not $identityMatch) { $first = "$($Component.Name).identity" }
    } elseif ($Component.Ownership -eq 'MANAGED') {
        $identityMatch = $null -ne $actualRoot
        if (-not $identityMatch) { $first = 'process.source_root' }
    }
    if (-not $readinessOk -and -not $first) { $first = "$($Component.Name).readiness" }
    if ($Component.Name -eq 'geoserver' -and $identityMatch) {
        $geoIdentity = Get-GeoServerDataIdentity -RuntimeContract $RuntimeContract
        if (-not $geoIdentity.identity_match) { $identityMatch = $false; $first = 'geoserver.data_identity' }
    }
    $state = if (-not $readinessOk) { 'DEGRADED' } elseif (-not $identityMatch) { 'DEGRADED' } else { 'READY' }
    [pscustomobject]@{ component=$Component.Name; state=$state; ownership=$Component.Ownership; lifecycleCapability=$Component.LifecycleCapability; port=$Component.Port; pid=[int]$listener.OwningProcess; sourceRoot=$Component.SourceRoot; actualSourceRoot=$actualRoot; processCommandLine=$commandLine; expectedIdentity=$Component.ExpectedIdentity; identityMatch=$identityMatch; readiness=if ($readinessOk) {'PASS'} else {'FAIL'}; runtimeInstance=if ($process) { "$($process.ProcessId):$($process.CreationDate)" } else { $null }; logLocation=$Component.LogRoot; firstDivergence=$first; reusable=($state -eq 'READY' -and $identityMatch) }
}

function Get-RuntimeControlSnapshot {
    param([Parameter(Mandatory = $true)][string]$ProjectRoot, [int]$BackendPort = 12653, [int]$FrontendPort = 16539, [int]$AdapterPort = 18088, [int]$ObjectStoragePort = 19000, [int]$GeoServerPort = 8080)
    $head = (& git -C $ProjectRoot rev-parse HEAD 2>$null).Trim().ToLowerInvariant()
    $contract = Read-RuntimeInstanceContract -ProjectRoot $ProjectRoot
    if (-not $contract) { $contract = Get-RuntimeInstanceContract -ProjectRoot $ProjectRoot -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort }
    if ($contract.storage_endpoint) { $ObjectStoragePort = ([uri]$contract.storage_endpoint).Port }
    if ($contract.data_geoserver_identity.port) { $GeoServerPort = [int]$contract.data_geoserver_identity.port }
    $registry = @(Get-RuntimeControlRegistry -ProjectRoot $ProjectRoot -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort -RuntimeContract $contract)
    $ports = @($registry | ForEach-Object { [int]$_.Port })
    $listenerByPort = @{}
    Get-NetTCPConnection -State Listen -LocalPort $ports -ErrorAction SilentlyContinue | ForEach-Object {
        if (-not $listenerByPort.ContainsKey([int]$_.LocalPort)) { $listenerByPort[[int]$_.LocalPort] = $_ }
    }
    foreach ($component in $registry) {
        Get-RuntimeComponentSnapshot -Component $component -ExpectedCommit $head -ListenerByPort $listenerByPort -RuntimeContract $contract
    }
}

function Get-GeoServerDataIdentity {
    param([Parameter(Mandatory = $true)]$RuntimeContract)
    $root = [IO.Path]::GetFullPath([string]$RuntimeContract.data_geoserver_identity.data_root)
    $files = @(if (Test-Path -LiteralPath $root -PathType Container) { Get-ChildItem -LiteralPath $root -File -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.Name -in @('global.xml','logging.xml','workspace.xml') } | Sort-Object FullName })
    $fingerprint = if ($files.Count -gt 0) { (Get-FileHash -LiteralPath $files.FullName -Algorithm SHA256 | ForEach-Object Hash) -join '' | ForEach-Object { $_.ToLowerInvariant() } } else { 'MISSING' }
    $required = @($RuntimeContract.data_geoserver_identity.required_2026_layers)
    $present = @(if (Test-Path -LiteralPath $root -PathType Container) { Get-ChildItem -LiteralPath $root -Directory -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.Name -in $required } | Select-Object -ExpandProperty Name -Unique })
    $missing = @($required | Where-Object { $_ -notin $present })
    [pscustomobject]@{ data_root=$root; data_root_exists=(Test-Path -LiteralPath $root -PathType Container); fingerprint=$fingerprint; required_2026_layers=$required; present_2026_layers=$present; missing_2026_layers=$missing; identity_match=($missing.Count -eq 0); yield_native_east_boundary=[double]$RuntimeContract.data_geoserver_identity.yield_native_east_boundary; yield_declared_compatibility_east=[double]$RuntimeContract.data_geoserver_identity.yield_declared_compatibility_east }
}

function Select-RuntimeFirstDivergence {
    param([Parameter(Mandatory = $true)][object[]]$Components)
    $priority = @('object-storage','backend','geoserver','adapter','frontend','cultivation','m3m','rgb','satellite')
    foreach ($name in $priority) {
        $component = $Components | Where-Object {
            $_.component -eq $name -and $_.PSObject.Properties['firstDivergence'] -and $_.firstDivergence
        } | Select-Object -First 1
        if ($component) { return [string]$component.firstDivergence }
    }
    return $null
}

function Get-RuntimeControlPlaneStatus {
    param([Parameter(Mandatory = $true)][string]$ProjectRoot, [int]$BackendPort = 12653, [int]$FrontendPort = 16539, [int]$AdapterPort = 18088, [int]$ObjectStoragePort = 19000, [int]$GeoServerPort = 8080)
    $contract = Read-RuntimeInstanceContract -ProjectRoot $ProjectRoot
    if (-not $contract) { $contract = Get-RuntimeInstanceContract -ProjectRoot $ProjectRoot -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort }
    $contractValid = $true; $contractError = ''; $sourceFirst = $null; $current = $null
    try {
        $mode = if ($contract.PSObject.Properties['runtime_identity_mode']) { [string]$contract.runtime_identity_mode } else { 'CLEAN_HEAD_BOUND' }
        $current = Get-RuntimeInstanceContract -ProjectRoot $ProjectRoot `
            -BackendPort ([int]$contract.backend_instance.port) -FrontendPort ([int]$contract.frontend_instance.port) `
            -AdapterPort ([int]$contract.adapter_instance.port) -ObjectStoragePort ([uri]$contract.storage_endpoint).Port `
            -ObjectStorageConsolePort ([uri]$contract.storage_console_endpoint).Port `
            -GeoServerPort ([int]$contract.data_geoserver_identity.port) `
            -GeoServerDataRoot ([string]$contract.data_geoserver_identity.data_root) `
            -GeoServerOwnership ([string]$contract.data_geoserver_identity.ownership) -RuntimeIdentityMode $mode
        if (-not $contract.PSObject.Properties['runtime_identity_mode']) { $sourceFirst = 'runtime_instance.contract_version' }
        elseif ([string]$contract.source_root -ne [string]$current.source_root) { $sourceFirst = 'source.root' }
        elseif ([string]$contract.source_head -ne [string]$current.source_head) { $sourceFirst = 'source.head' }
        elseif ([string]$contract.runtime_dirty_files_digest -ne [string]$current.runtime_dirty_files_digest) { $sourceFirst = 'source.runtime_dirty_file_set' }
        elseif ([string]$contract.runtime_dirty_fingerprint -ne [string]$current.runtime_dirty_fingerprint) { $sourceFirst = 'source.runtime_dirty_fingerprint' }
        elseif ([string]$contract.runtime_identity_mode -eq 'CLEAN_HEAD_BOUND' -and -not [bool]$current.runtime_scope_clean) { $sourceFirst = 'source.runtime_scope_clean' }
        if ($sourceFirst) { throw "Runtime source identity mismatch at $sourceFirst." }
        Assert-RuntimeInstanceContract -Contract $contract -ProjectRoot $ProjectRoot | Out-Null
    } catch { $contractValid = $false; $contractError = $_.Exception.Message }
    $components = @(Get-RuntimeControlSnapshot -ProjectRoot $ProjectRoot -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort)
    $backend = $components | Where-Object component -eq 'backend' | Select-Object -First 1
    $geo = $components | Where-Object component -eq 'geoserver' | Select-Object -First 1
    $storage = $components | Where-Object component -eq 'object-storage' | Select-Object -First 1
    $first = if (-not $contractValid) { if($sourceFirst){$sourceFirst}else{'runtime_instance'} } else { Select-RuntimeFirstDivergence -Components $components }
    [pscustomobject]@{
        runtime_instance_id=[string]$contract.runtime_instance_id
        source_identity=[string]$contract.source_identity
        source_root=[string]$contract.source_root
        runtime_identity_mode=if($contract.PSObject.Properties['runtime_identity_mode']){[string]$contract.runtime_identity_mode}else{'UNKNOWN'}
        source_head=[string]$contract.source_head
        runtime_scope_clean=if($contract.PSObject.Properties['runtime_scope_clean']){[bool]$contract.runtime_scope_clean}else{$null}
        runtime_dirty_fingerprint=if($contract.PSObject.Properties['runtime_dirty_fingerprint']){[string]$contract.runtime_dirty_fingerprint}else{'UNKNOWN'}
        runtime_dirty_file_count=if($contract.PSObject.Properties['runtime_dirty_file_count']){[int]$contract.runtime_dirty_file_count}else{-1}
        runtime_dirty_files_digest=if($contract.PSObject.Properties['runtime_dirty_files_digest']){[string]$contract.runtime_dirty_files_digest}else{'UNKNOWN'}
        source_identity_match=$contractValid
        identity_expected=if($contract.PSObject.Properties['runtime_dirty_fingerprint']){[string]$contract.runtime_dirty_fingerprint}else{'CONTRACT_V2'}
        identity_actual=if($current){[string]$current.runtime_dirty_fingerprint}else{'UNAVAILABLE'}
        storage_namespace=[string]$contract.storage_namespace
        storage_owner=[string]$contract.storage_ownership
        storage_bucket=[string]$contract.storage_bucket
        legacy_contract_detected=if($storage -and $storage.PSObject.Properties['legacyContractDetected']){[bool]$storage.legacyContractDetected}else{$false}
        legacy_runtime_upgrade_eligible=if($storage -and $storage.PSObject.Properties['upgradeEligible']){[bool]$storage.upgradeEligible}else{$false}
        legacy_runtime_upgrade_reason=if($storage -and $storage.PSObject.Properties['upgradeReason']){[string]$storage.upgradeReason}else{'UNAVAILABLE'}
        backend_identity=[pscustomobject]@{ expected_commit=(& git -C $ProjectRoot rev-parse HEAD 2>$null).Trim().ToLowerInvariant(); observed=if($backend){$backend.runtimeInstance}else{$null}; identity_match=if($backend){$backend.identityMatch}else{$false} }
        geoserver_data_identity=Get-GeoServerDataIdentity -RuntimeContract $contract
        readiness=[pscustomobject]@{ backend=if($backend){$backend.readiness}else{'NOT_PROBED'}; geoserver=if($geo){$geo.readiness}else{'NOT_PROBED'}; object_storage=($components | Where-Object component -eq 'object-storage' | Select-Object -ExpandProperty readiness -First 1) }
        reusable=($contractValid -and @($components | Where-Object { ($_.ownership -eq 'MANAGED' -or $_.component -eq 'geoserver') -and -not $_.reusable }).Count -eq 0)
        contract_validation=if($contractValid){'PASS'}else{'FAIL'}
        contract_error=$contractError
        first_divergence=if($first){$first}else{'NONE'}
        components=$components
    }
}

function Test-RuntimeBackendReuseContract {
    param([Parameter(Mandatory = $true)]$Status)

    if (-not $Status.PSObject.Properties['contract_validation'] -or
        [string]$Status.contract_validation -ne 'PASS' -or
        -not $Status.PSObject.Properties['components']) {
        return $false
    }

    $required = @(
        'backend', 'adapter', 'geoserver', 'object-storage', 'postgres', 'redis',
        'cultivation', 'm3m', 'rgb', 'satellite'
    )
    foreach ($name in $required) {
        $component = $Status.components | Where-Object component -eq $name | Select-Object -First 1
        if (-not $component -or -not $component.PSObject.Properties['reusable'] -or -not $component.reusable) {
            return $false
        }
    }
    return $true
}

function New-RuntimeTimingTrace {
    param([Parameter(Mandatory = $true)][string]$Component)
    [pscustomobject]@{ run_id=[Guid]::NewGuid().ToString('N'); component=$Component; started_at=(Get-Date).ToUniversalTime().ToString('o'); steps=@() }
}

function Add-RuntimeTimingStep {
    param([Parameter(Mandatory = $true)]$Trace, [Parameter(Mandatory = $true)][string]$Step, [string]$ParentStep = '', [Parameter(Mandatory = $true)][scriptblock]$Action, [string]$ReuseDecision = '', [string]$CacheDecision = '')
    $started = [Diagnostics.Stopwatch]::StartNew()
    $result = 'PASS'; $reason = ''; $value = $null
    try { $value = & $Action } catch { $result = 'FAIL'; $reason = $_.Exception.Message; throw } finally {
        $started.Stop()
        $Trace.steps += [pscustomobject]@{ step=$Step; parent_step=$ParentStep; start_time=(Get-Date).ToUniversalTime().ToString('o'); end_time=(Get-Date).ToUniversalTime().ToString('o'); duration_ms=[Math]::Round($started.Elapsed.TotalMilliseconds,3); result=$result; reuse_decision=$ReuseDecision; cache_decision=$CacheDecision; cache_hit=if ($CacheDecision -eq 'HIT') {$true} elseif ($CacheDecision -eq 'MISS') {$false} else {$null}; reason=$reason; identity_match=$null; readiness_result=$null }
    }
    return $value
}

function Add-RuntimeTimingObservation {
    param([Parameter(Mandatory = $true)]$Trace, [Parameter(Mandatory = $true)][string]$Step,
          [Parameter(Mandatory = $true)][datetime]$StartTime, [Parameter(Mandatory = $true)][double]$DurationMilliseconds,
          [string]$ParentStep = '', [string]$Result = 'PASS', [string]$ReuseDecision = '', [string]$CacheDecision = '',
          [string]$Reason = '', [Nullable[bool]]$IdentityMatch = $null, [string]$ReadinessResult = '')
    $endTime = $StartTime.ToUniversalTime().AddMilliseconds($DurationMilliseconds)
    $Trace.steps += [pscustomobject]@{ step=$Step; parent_step=$ParentStep; start_time=$StartTime.ToUniversalTime().ToString('o'); end_time=$endTime.ToString('o'); duration_ms=[Math]::Round($DurationMilliseconds,3); result=$Result; reuse_decision=$ReuseDecision; cache_decision=$CacheDecision; cache_hit=if ($CacheDecision -eq 'HIT') {$true} elseif ($CacheDecision -eq 'MISS') {$false} else {$null}; reason=$Reason; identity_match=$IdentityMatch; readiness_result=$ReadinessResult }
}

function Save-RuntimeTimingTrace {
    param([Parameter(Mandatory = $true)][string]$ProjectRoot, [Parameter(Mandatory = $true)]$Trace)
    $root = Join-Path $ProjectRoot '.runtime\runtime-control-plane\traces'
    New-Item -ItemType Directory -Force -Path $root | Out-Null
    $path = Join-Path $root "$($Trace.component)-$($Trace.run_id).json"
    [IO.File]::WriteAllText($path, ($Trace | ConvertTo-Json -Depth 8), [Text.UTF8Encoding]::new($false))
    $path
}

function Get-RuntimeLogFile {
    param([Parameter(Mandatory = $true)]$Component)
    if (-not (Test-Path -LiteralPath $Component.LogRoot -PathType Container)) { return $null }
    Get-ChildItem -LiteralPath $Component.LogRoot -File -Recurse -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '\.(out|err|log)$' } | Sort-Object LastWriteTime -Descending | Select-Object -First 1
}

Export-ModuleMember -Function Get-RuntimeControlRegistry,Get-RuntimeControlSnapshot,Get-RuntimeControlPlaneStatus,Test-RuntimeBackendReuseContract,Get-GeoServerDataIdentity,Select-RuntimeFirstDivergence,New-RuntimeTimingTrace,Add-RuntimeTimingStep,Add-RuntimeTimingObservation,Save-RuntimeTimingTrace,Get-RuntimeLogFile
