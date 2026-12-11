[CmdletBinding()]
param(
    [string]$ProjectRoot = '',
    [ValidateRange(1024, 65535)][int]$BackendPort = 12653,
    [ValidateRange(1024, 65535)][int]$FrontendPort = 16539,
    [ValidateRange(1024, 65535)][int]$AdapterPort = 18088,
    [ValidateRange(1024, 65535)][int]$GeoServerPort = 8080,
    [string]$GeoServerDataRoot = '',
    [ValidateSet('MANAGED_BY_THIS_WORKTREE', 'SHARED_EXTERNAL_READ_ONLY')]
    [string]$GeoServerOwnership = 'MANAGED_BY_THIS_WORKTREE',
    [string]$AdapterVenvPath,
    [switch]$IsolateProjectClasspath,
    [switch]$IsolatedRuntime,
    [ValidateRange(1024, 65535)][int]$ObjectStoragePort = 19000,
    [ValidateRange(1024, 65535)][int]$ObjectStorageConsolePort = 19001,
    [string]$ObjectStorageContainer = 'smart-rice-local-minio',
    [string]$ObjectStorageDataDir,
    [string]$StorageBucket = 'smart-rice-images',
    [string]$RuntimeInstanceId,
    [ValidateSet('CLEAN_HEAD_BOUND', 'DIRTY_FINGERPRINT_BOUND')]
    [string]$RuntimeIdentityMode = 'CLEAN_HEAD_BOUND',
    [ValidateRange(1, 300)][int]$BackendReadyTimeoutSeconds = 120,
    [switch]$NoLogAttach
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local-runtime-process.ps1')
. (Join-Path $PSScriptRoot 'source-identity-scope.ps1')
Import-Module (Join-Path $PSScriptRoot 'runtime-control-plane.psm1') -Force
. (Join-Path $PSScriptRoot 'runtime-instance-contract.ps1')

$controllerRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$projectRoot = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $controllerRoot
} else {
    [IO.Path]::GetFullPath($ProjectRoot)
}
$backendRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot 'server\smart-rice-server'))
$runtimeContract = Get-RuntimeInstanceContract -ProjectRoot $projectRoot `
    -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort `
    -ObjectStoragePort $ObjectStoragePort -ObjectStorageConsolePort $ObjectStorageConsolePort `
    -GeoServerPort $GeoServerPort -GeoServerDataRoot $GeoServerDataRoot -GeoServerOwnership $GeoServerOwnership `
    -RuntimeIdentityMode $RuntimeIdentityMode
if ($RuntimeIdentityMode -eq 'DIRTY_FINGERPRINT_BOUND' -and -not $IsolatedRuntime) {
    throw 'DIRTY_FINGERPRINT_BOUND requires the explicit IsolatedRuntime QA contract.'
}
if ($IsolatedRuntime) {
    if ([string]::IsNullOrWhiteSpace($RuntimeInstanceId)) { $RuntimeInstanceId = [string]$runtimeContract.runtime_instance_id }
    if ($RuntimeInstanceId -ne $runtimeContract.runtime_instance_id) { throw 'Runtime instance identity does not match this worktree.' }
    $ObjectStorageContainer = [string]$runtimeContract.storage_container
    $ObjectStorageDataDir = [string]$runtimeContract.storage_root
    $StorageBucket = [string]$runtimeContract.storage_bucket
    Save-RuntimeInstanceContract -Contract $runtimeContract | Out-Null
}
$backendWaitIdentityArguments = @{}
if ($IsolatedRuntime) {
    $backendWaitIdentityArguments = @{
        RuntimeIdentityMode = $RuntimeIdentityMode
        ExpectedDirtyFingerprint = [string]$runtimeContract.runtime_dirty_fingerprint
        RuntimeInstanceId = [string]$runtimeContract.runtime_instance_id
    }
}
$logRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot ".runtime\backend-local\$BackendPort"))
$stdoutLog = Join-Path $logRoot 'backend.out.log'
$stderrLog = Join-Path $logRoot 'backend.err.log'
$totalTimer = [Diagnostics.Stopwatch]::StartNew()
$totalStartedAt = Get-Date
$timingTrace = New-RuntimeTimingTrace -Component 'backend'

function Add-BackendTimingObservation {
    param([string]$Step, [datetime]$StartedAt, [Diagnostics.Stopwatch]$Timer,
          [string]$ParentStep = 'backend.start', [string]$ReuseDecision = '')
    Add-RuntimeTimingObservation -Trace $timingTrace -Step $Step -ParentStep $ParentStep `
        -StartTime $StartedAt -DurationMilliseconds $Timer.Elapsed.TotalMilliseconds `
        -ReuseDecision $ReuseDecision
}

function Complete-BackendTimingTrace {
    param([string]$Result = 'PASS', [string]$Reason = '', [string]$ReuseDecision = '')
    if ($totalTimer.IsRunning) { $totalTimer.Stop() }
    Add-RuntimeTimingObservation -Trace $timingTrace -Step 'total' -StartTime $totalStartedAt `
        -DurationMilliseconds $totalTimer.Elapsed.TotalMilliseconds -Result $Result `
        -ReuseDecision $ReuseDecision -Reason $Reason
    $tracePath = Save-RuntimeTimingTrace -ProjectRoot $projectRoot -Trace $timingTrace
    Write-Host "BACKEND_RUNTIME_TRACE=$tracePath"
}

trap {
    Complete-BackendTimingTrace -Result 'FAIL' -Reason $_.Exception.Message
    throw
}

Write-Host 'BACKEND_START_STAGE=PORT_OWNERSHIP_CHECK'
$portStartedAt = Get-Date
$portTimer = [Diagnostics.Stopwatch]::StartNew()
$progress = Start-LocalProgressHeartbeat -Message 'BACKEND_START_PROGRESS stage=PORT_OWNERSHIP_CHECK'
try {
    $listener = Get-LocalPortListener -Port $BackendPort
    if ($listener) {
        $chain = @(Get-LocalProcessChain -StartProcessId ([int]$listener.OwningProcess))
        Assert-BackendProcessOwnership -ProcessChain $chain -BackendRoot $backendRoot `
            -FailureMessage "Backend port $BackendPort is occupied by an unknown process; nothing was stopped."
    }
}
finally { $progress.Dispose() }
$portTimer.Stop()
Add-BackendTimingObservation -Step 'port_ownership_check' -StartedAt $portStartedAt -Timer $portTimer

$adapterArguments = @{ Port = $AdapterPort; ProjectRoot = $projectRoot }
if (-not [string]::IsNullOrWhiteSpace($AdapterVenvPath)) { $adapterArguments.VenvPath = $AdapterVenvPath }
Write-Host 'BACKEND_START_STAGE=INFRASTRUCTURE_ENSURE'
$infraStartedAt = Get-Date
$infraTimer = [Diagnostics.Stopwatch]::StartNew()
$progress = Start-LocalProgressHeartbeat -Message 'BACKEND_START_PROGRESS stage=INFRASTRUCTURE_ENSURE'
try {
    $infraArguments = @{
        ObjectStorageContainer = $ObjectStorageContainer
        ObjectStoragePort = $ObjectStoragePort
        ObjectStorageConsolePort = $ObjectStorageConsolePort
        StorageBucket = $StorageBucket
        ProjectRoot = $projectRoot
        GeoServerPort = $GeoServerPort
        GeoServerDataRoot = $GeoServerDataRoot
        GeoServerOwnership = $GeoServerOwnership
        RuntimeIdentityMode = $RuntimeIdentityMode
    }
    if ($ObjectStorageDataDir) { $infraArguments.ObjectStorageDataDir = $ObjectStorageDataDir }
    if ($RuntimeInstanceId) { $infraArguments.RuntimeInstanceId = $RuntimeInstanceId }
    if ($IsolatedRuntime) { $infraArguments.CreateIsolatedObjectStorage = $true }
    & (Join-Path $PSScriptRoot 'ensure-local-infrastructure.ps1') @infraArguments
}
finally { $progress.Dispose() }
$infraTimer.Stop()
Add-BackendTimingObservation -Step 'infrastructure_ensure' -StartedAt $infraStartedAt -Timer $infraTimer
Write-Host "INFRA_ENSURE_SECONDS=$([Math]::Round($infraTimer.Elapsed.TotalSeconds, 3))"
Write-Host 'BACKEND_START_STAGE=CANONICAL_ENSURE'
$canonicalStartedAt = Get-Date
$canonicalTimer = [Diagnostics.Stopwatch]::StartNew()
$progress = Start-LocalProgressHeartbeat -Message 'BACKEND_START_PROGRESS stage=CANONICAL_ENSURE'
try { & (Join-Path $PSScriptRoot 'ensure-canonical-local-runtimes.ps1') -ProjectRoot $projectRoot }
finally { $progress.Dispose() }
$canonicalTimer.Stop()
Add-BackendTimingObservation -Step 'canonical_ensure' -StartedAt $canonicalStartedAt -Timer $canonicalTimer
Write-Host "CANONICAL_ENSURE_SECONDS=$([Math]::Round($canonicalTimer.Elapsed.TotalSeconds, 3))"
Write-Host 'BACKEND_START_STAGE=ADAPTER_ENSURE'
$adapterStartedAt = Get-Date
$adapterTimer = [Diagnostics.Stopwatch]::StartNew()
$progress = Start-LocalProgressHeartbeat -Message 'BACKEND_START_PROGRESS stage=ADAPTER_ENSURE'
try { & (Join-Path $PSScriptRoot 'ensure-adapter-local.ps1') @adapterArguments }
finally { $progress.Dispose() }
$adapterTimer.Stop()
Add-BackendTimingObservation -Step 'adapter_ensure' -StartedAt $adapterStartedAt -Timer $adapterTimer
Write-Host "ADAPTER_ENSURE_SECONDS=$([Math]::Round($adapterTimer.Elapsed.TotalSeconds, 3))"
Write-Host 'BACKEND_DEPENDENCY_IDENTITY_AND_READINESS_GATE=PASS'

$expectedSourceCommit = (& git -C $projectRoot rev-parse HEAD 2>$null).Trim().ToLowerInvariant()
if ($LASTEXITCODE -ne 0 -or $expectedSourceCommit -notmatch '^[0-9a-f]{40}$') {
    throw 'Current Backend source commit could not be established; existing process was preserved.'
}
$backendSourceState = Get-SmartRiceGitDirtyState -ProjectRoot $projectRoot -Component Backend
if ($RuntimeIdentityMode -eq 'CLEAN_HEAD_BOUND' -and $backendSourceState.RelevantDirty) {
    throw 'Backend component-relevant source is dirty; existing process was preserved.'
}
if ($RuntimeIdentityMode -eq 'DIRTY_FINGERPRINT_BOUND') {
    $runtimeSourceState = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $projectRoot -Component Runtime
    if (-not $runtimeSourceState.RelevantDirty -or
        $runtimeSourceState.DirtyFingerprint -ne [string]$runtimeContract.runtime_dirty_fingerprint) {
        throw 'Backend dirty-bound runtime fingerprint does not match; existing process was preserved.'
    }
}

if ($listener) {
    $identity = $null
    try {
        $identityResponse = Invoke-WebRequest -Uri "http://127.0.0.1:$BackendPort/health/identity" `
            -TimeoutSec 5 -SkipHttpErrorCheck
        if ($identityResponse.StatusCode -eq 200 -and $identityResponse.Content) {
            $identity = Get-UnwrappedResponseData ($identityResponse.Content | ConvertFrom-Json)
        }
    }
    catch { }
    $decision = if ($identity) {
        Get-BackendIdentityLifecycleDecision -Identity $identity `
            -ExpectedSourceCommit $expectedSourceCommit -ExpectedSourceDirty ([bool]$backendSourceState.RelevantDirty)
    } else { 'BLOCK' }
    if ($decision -eq 'BLOCK') {
        throw "Backend port $BackendPort identity is unavailable or untrusted; existing process was preserved. Inspect status-runtime.cmd and use stop-backend.cmd for verified manual recovery."
    }
    if ($decision -eq 'REPLACE') {
        $currentListener = Get-LocalPortListener -Port $BackendPort
        if (-not $currentListener -or [int]$currentListener.OwningProcess -ne [int]$listener.OwningProcess) {
            throw "Backend port $BackendPort ownership changed during identity check; nothing was stopped."
        }
        $backendProcess = Get-CimInstance Win32_Process -Filter "ProcessId = $($currentListener.OwningProcess)" -ErrorAction Stop
        Assert-BackendJavaListenerOwnership -Process $backendProcess -BackendRoot $backendRoot `
            -FailureMessage "Backend port $BackendPort listener is not a verified smart-rice Java backend; nothing was stopped."
        Write-Host "BACKEND_$($BackendPort)_STALE_IDENTITY=VERIFIED_REPLACE"
        Stop-Process -Id ([int]$currentListener.OwningProcess) -Force -ErrorAction Stop
        Wait-LocalPortClosed -Port $BackendPort
        Write-Host "BACKEND_$($BackendPort)_STALE_PROCESS_STOPPED=PASS"
        $listener = $null
    }
}

if ($listener) {
    # The aggregate Backend readiness omits independent M3M/Satellite Canonical
    # identities, so complete service ensures remain mandatory on reuse.
    Write-Host 'BACKEND_START_STAGE=BACKEND_READINESS'
    $readinessStartedAt = Get-Date
    $readinessTimer = [Diagnostics.Stopwatch]::StartNew()
    $progress = Start-LocalProgressHeartbeat -Message 'BACKEND_START_PROGRESS stage=BACKEND_READINESS'
    try {
        & (Join-Path $PSScriptRoot 'wait-backend-local-ready.ps1') `
            -ProjectRoot $projectRoot -BackendPort $BackendPort -TimeoutSeconds $BackendReadyTimeoutSeconds `
            @backendWaitIdentityArguments
    }
    finally { $progress.Dispose() }
    $readinessTimer.Stop()
    Add-BackendTimingObservation -Step 'backend_readiness' -StartedAt $readinessStartedAt -Timer $readinessTimer -ReuseDecision 'REUSE'
    Write-Host 'BACKEND_PROCESS_ENSURE_SECONDS=0'
    Write-Host "BACKEND_READINESS_SECONDS=$([Math]::Round($readinessTimer.Elapsed.TotalSeconds, 3))"
    Write-Host "BACKEND_$BackendPort=REUSED"
    Write-Host 'PHENOLOGY_BACKEND_STACK_STATUS=NOT_YET_INTEGRATED'
    Write-Host 'BACKEND_CONSOLE_LOG_OWNERSHIP=JAVA_BACKEND_PLUS_STACK_STATUS'
    Write-Host 'INTERNAL_COMPONENT_RAW_LOGS=RUNTIME_FILES'
    Write-Host 'LOG_INTERLEAVING_UNBOUNDED=NO'
    Write-Host 'BACKEND_STACK_READY=PASS'
    $totalTimer.Stop()
    Write-Host "BACKEND_START_TOTAL_SECONDS=$([Math]::Round($totalTimer.Elapsed.TotalSeconds, 3))"
    Complete-BackendTimingTrace -ReuseDecision 'REUSE'
    if ($NoLogAttach) {
        Write-Host 'BACKEND_LOG_ATTACH=SKIPPED_FOR_AUTOMATION'
        return
    }
    Follow-LocalRuntimeLog -Path @($stdoutLog, $stderrLog) -AttachGate 'BACKEND_LOG_ATTACH'
    return
}

Write-Host "BACKEND_$BackendPort=STARTING"
New-Item -ItemType Directory -Force -Path $logRoot | Out-Null
$launcher = Join-Path $controllerRoot 'SMART_RICE_START_LOCAL_SECURE.ps1'
$arguments = @(
    '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $launcher,
    '-Component', 'Backend', '-SourceRoot', $projectRoot,
    '-BackendPort', [string]$BackendPort, '-AdapterPort', [string]$AdapterPort,
    '-GeoServerPort', [string]$GeoServerPort
)
if ($IsolateProjectClasspath) { $arguments += '-IsolateProjectClasspath' }
if ($IsolatedRuntime) {
    $arguments += @(
        '-ObjectStorageEndpoint', "http://127.0.0.1:$ObjectStoragePort",
        '-ObjectStorageBucket', $StorageBucket,
        '-RuntimeInstanceId', $RuntimeInstanceId,
        '-RuntimeIdentityMode', $RuntimeIdentityMode,
        '-RuntimeDirtyFingerprint', $runtimeContract.runtime_dirty_fingerprint
    )
}
Write-Host 'BACKEND_START_STAGE=BACKEND_PROCESS_ENSURE'
$processStartedAt = Get-Date
$processTimer = [Diagnostics.Stopwatch]::StartNew()
$process = Start-Process -FilePath 'pwsh.exe' -ArgumentList $arguments `
    -WorkingDirectory $projectRoot -WindowStyle Hidden `
    -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog -PassThru
$processTimer.Stop()
Add-BackendTimingObservation -Step 'backend_process_ensure' -StartedAt $processStartedAt -Timer $processTimer -ReuseDecision 'START'
Write-Host "BACKEND_PROCESS_ENSURE_SECONDS=$([Math]::Round($processTimer.Elapsed.TotalSeconds, 3))"
try {
    Write-Host 'BACKEND_START_STAGE=BACKEND_READINESS'
    $readinessStartedAt = Get-Date
    $readinessTimer = [Diagnostics.Stopwatch]::StartNew()
    $progress = Start-LocalProgressHeartbeat -Message 'BACKEND_START_PROGRESS stage=BACKEND_READINESS'
    try {
        & (Join-Path $PSScriptRoot 'wait-backend-local-ready.ps1') `
            -ProjectRoot $projectRoot -BackendPort $BackendPort -TimeoutSeconds $BackendReadyTimeoutSeconds `
            @backendWaitIdentityArguments
    }
    finally { $progress.Dispose() }
    $readinessTimer.Stop()
    Add-BackendTimingObservation -Step 'backend_readiness' -StartedAt $readinessStartedAt -Timer $readinessTimer -ReuseDecision 'START'
    Write-Host "BACKEND_READINESS_SECONDS=$([Math]::Round($readinessTimer.Elapsed.TotalSeconds, 3))"
}
catch {
    Write-Host "BACKEND_START_FAILURE_LOG=$stderrLog"
    Complete-BackendTimingTrace -Result 'FAIL' -Reason $_.Exception.Message -ReuseDecision 'START'
    throw
}
Write-Host "BACKEND_LAUNCH_PID=$($process.Id)"
Write-Host "BACKEND_$BackendPort=STARTED"
Write-Host 'PHENOLOGY_BACKEND_STACK_STATUS=NOT_YET_INTEGRATED'
Write-Host 'BACKEND_CONSOLE_LOG_OWNERSHIP=JAVA_BACKEND_PLUS_STACK_STATUS'
Write-Host 'INTERNAL_COMPONENT_RAW_LOGS=RUNTIME_FILES'
Write-Host 'LOG_INTERLEAVING_UNBOUNDED=NO'
Write-Host 'BACKEND_STACK_READY=PASS'
$totalTimer.Stop()
Write-Host "BACKEND_START_TOTAL_SECONDS=$([Math]::Round($totalTimer.Elapsed.TotalSeconds, 3))"
Complete-BackendTimingTrace -ReuseDecision 'START'
if ($NoLogAttach) {
    Write-Host 'BACKEND_LOG_ATTACH=SKIPPED_FOR_AUTOMATION'
    return
}
Follow-LocalRuntimeLog -Path @($stdoutLog, $stderrLog) -AttachGate 'BACKEND_LOG_ATTACH'
