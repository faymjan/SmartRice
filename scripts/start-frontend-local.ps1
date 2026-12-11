[CmdletBinding()]
param(
    [string]$ProjectRoot = '',
    [ValidateRange(1024, 65535)][int]$FrontendPort = 16539,
    [ValidateRange(1024, 65535)][int]$BackendPort = 12653,
    [ValidateRange(1, 300)][int]$BackendReadyTimeoutSeconds = 90,
    [ValidateRange(1, 300)][int]$FrontendReadyTimeoutSeconds = 60,
    [ValidateSet('CLEAN_HEAD_BOUND', 'DIRTY_FINGERPRINT_BOUND')]
    [string]$RuntimeIdentityMode = 'CLEAN_HEAD_BOUND',
    [string]$RuntimeDirtyFingerprint = 'CLEAN',
    [string]$RuntimeInstanceId = '',
    [switch]$NoLogAttach
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local-runtime-process.ps1')
. (Join-Path $PSScriptRoot 'runtime-instance-contract.ps1')

$controllerRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$projectRoot = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $controllerRoot
} else {
    [IO.Path]::GetFullPath($ProjectRoot)
}
$webRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot 'web'))
$logRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot ".runtime\frontend-local\$FrontendPort"))
$stdoutLog = Join-Path $logRoot 'frontend.out.log'
$stderrLog = Join-Path $logRoot 'frontend.err.log'
$totalTimer = [Diagnostics.Stopwatch]::StartNew()
$backendWaitIdentityArguments = @{}
if (-not [string]::IsNullOrWhiteSpace($RuntimeInstanceId)) {
    $contract = Read-RuntimeInstanceContract -ProjectRoot $projectRoot
    if (-not $contract) { throw 'Runtime instance manifest is required for an isolated frontend.' }
    Assert-RuntimeInstanceContract -Contract $contract -ProjectRoot $projectRoot | Out-Null
    if ([string]$contract.runtime_instance_id -ne $RuntimeInstanceId -or
        [string]$contract.runtime_identity_mode -ne $RuntimeIdentityMode -or
        [string]$contract.runtime_dirty_fingerprint -ne $RuntimeDirtyFingerprint) {
        throw 'Frontend runtime identity does not match the authorized manifest.'
    }
    $backendWaitIdentityArguments = @{
        RuntimeIdentityMode = $RuntimeIdentityMode
        ExpectedDirtyFingerprint = $RuntimeDirtyFingerprint
        RuntimeInstanceId = $RuntimeInstanceId
    }
}

Write-Host 'FRONTEND_START_STAGE=PORT_OWNERSHIP_CHECK'
$progress = Start-LocalProgressHeartbeat -Message 'FRONTEND_START_PROGRESS stage=PORT_OWNERSHIP_CHECK'
try {
    $listener = Get-LocalPortListener -Port $FrontendPort
    if ($listener) {
        $chain = @(Get-LocalProcessChain -StartProcessId ([int]$listener.OwningProcess))
        Assert-ProcessChainMarkers -ProcessChain $chain `
            -Markers @($webRoot, 'vite', [string]$FrontendPort) `
            -FailureMessage "Frontend port $FrontendPort is occupied by an unknown process; nothing was stopped."
    }
}
finally { $progress.Dispose() }

if ($listener) {
    Write-Host 'FRONTEND_START_STAGE=BACKEND_DEPENDENCY_READINESS'
    $backendTimer = [Diagnostics.Stopwatch]::StartNew()
    $progress = Start-LocalProgressHeartbeat -Message 'FRONTEND_START_PROGRESS stage=BACKEND_DEPENDENCY_READINESS'
    try {
        & (Join-Path $PSScriptRoot 'wait-backend-local-ready.ps1') `
            -ProjectRoot $projectRoot -BackendPort $BackendPort -TimeoutSeconds $BackendReadyTimeoutSeconds `
            @backendWaitIdentityArguments
    }
    finally { $progress.Dispose() }
    $backendTimer.Stop()
    Write-Host "BACKEND_DEPENDENCY_WAIT_SECONDS=$([Math]::Round($backendTimer.Elapsed.TotalSeconds, 3))"
    Write-Host 'FRONTEND_BACKEND_DEPENDENCY_GATE=PASS'

    Write-Host 'FRONTEND_START_STAGE=FRONTEND_READINESS'
    $readinessTimer = [Diagnostics.Stopwatch]::StartNew()
    $progress = Start-LocalProgressHeartbeat -Message 'FRONTEND_START_PROGRESS stage=FRONTEND_READINESS'
    try {
        & (Join-Path $PSScriptRoot 'wait-frontend-local-ready.ps1') `
            -FrontendPort $FrontendPort -TimeoutSeconds $FrontendReadyTimeoutSeconds
    }
    finally { $progress.Dispose() }
    $readinessTimer.Stop()
    Write-Host 'FRONTEND_PROCESS_START_SECONDS=0'
    Write-Host "FRONTEND_READINESS_SECONDS=$([Math]::Round($readinessTimer.Elapsed.TotalSeconds, 3))"
    Write-Host 'FRONTEND_START_GATE=PASS'

    Write-Host 'FRONTEND_START_STAGE=DEPENDENCY_ENSURE'
    $dependencyTimer = [Diagnostics.Stopwatch]::StartNew()
    $progress = Start-LocalProgressHeartbeat -Message 'FRONTEND_START_PROGRESS stage=DEPENDENCY_ENSURE'
    try {
        & (Join-Path $PSScriptRoot 'frontend-dependency-fast-path.ps1') -ProjectRoot $projectRoot -AlreadyRunning
    }
    finally { $progress.Dispose() }
    $dependencyTimer.Stop()
    Write-Host "FRONTEND_DEPENDENCY_ENSURE_SECONDS=$([Math]::Round($dependencyTimer.Elapsed.TotalSeconds, 3))"
    Write-Host "FRONTEND_$FrontendPort=REUSED"
    Write-Host 'FRONTEND_READY=PASS'
    $totalTimer.Stop()
    Write-Host "FRONTEND_START_TOTAL_SECONDS=$([Math]::Round($totalTimer.Elapsed.TotalSeconds, 3))"
    if ($NoLogAttach) {
        Write-Host 'FRONTEND_LOG_ATTACH=SKIPPED_FOR_AUTOMATION'
        return
    }
    Follow-LocalRuntimeLog -Path @($stdoutLog, $stderrLog) -AttachGate 'FRONTEND_LOG_ATTACH'
    return
}

Write-Host 'FRONTEND_START_STAGE=BACKEND_DEPENDENCY_READINESS'
$backendTimer = [Diagnostics.Stopwatch]::StartNew()
$progress = Start-LocalProgressHeartbeat -Message 'FRONTEND_START_PROGRESS stage=BACKEND_DEPENDENCY_READINESS'
try {
    & (Join-Path $PSScriptRoot 'wait-backend-local-ready.ps1') `
        -ProjectRoot $projectRoot -BackendPort $BackendPort -TimeoutSeconds $BackendReadyTimeoutSeconds `
        @backendWaitIdentityArguments
}
finally { $progress.Dispose() }
$backendTimer.Stop()
Write-Host "BACKEND_DEPENDENCY_WAIT_SECONDS=$([Math]::Round($backendTimer.Elapsed.TotalSeconds, 3))"
Write-Host 'FRONTEND_BACKEND_DEPENDENCY_GATE=PASS'
Write-Host 'FRONTEND_START_STAGE=DEPENDENCY_ENSURE'
$dependencyTimer = [Diagnostics.Stopwatch]::StartNew()
$progress = Start-LocalProgressHeartbeat -Message 'FRONTEND_START_PROGRESS stage=DEPENDENCY_ENSURE'
try { & (Join-Path $PSScriptRoot 'frontend-dependency-fast-path.ps1') -ProjectRoot $projectRoot }
finally { $progress.Dispose() }
$dependencyTimer.Stop()
Write-Host "FRONTEND_DEPENDENCY_ENSURE_SECONDS=$([Math]::Round($dependencyTimer.Elapsed.TotalSeconds, 3))"

Write-Host "FRONTEND_$FrontendPort=STARTING"
New-Item -ItemType Directory -Force -Path $logRoot | Out-Null
$launcher = Join-Path $controllerRoot 'SMART_RICE_START_LOCAL_SECURE.ps1'
Write-Host 'FRONTEND_START_STAGE=PROCESS_START'
$processTimer = [Diagnostics.Stopwatch]::StartNew()
$launcherArguments = @(
        '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $launcher,
        '-Component', 'Frontend', '-FrontendPort', [string]$FrontendPort,
        '-BackendPort', [string]$BackendPort, '-SourceRoot', $projectRoot
    )
if (-not [string]::IsNullOrWhiteSpace($RuntimeInstanceId)) {
    $launcherArguments += @(
        '-RuntimeInstanceId', $RuntimeInstanceId,
        '-RuntimeIdentityMode', $RuntimeIdentityMode,
        '-RuntimeDirtyFingerprint', $RuntimeDirtyFingerprint
    )
}
$process = Start-Process -FilePath 'pwsh.exe' -WorkingDirectory $projectRoot `
    -ArgumentList $launcherArguments -WindowStyle Hidden -RedirectStandardOutput $stdoutLog `
    -RedirectStandardError $stderrLog -PassThru
$processTimer.Stop()
Write-Host "FRONTEND_PROCESS_START_SECONDS=$([Math]::Round($processTimer.Elapsed.TotalSeconds, 3))"
try {
    Write-Host 'FRONTEND_START_STAGE=READINESS'
    $readinessTimer = [Diagnostics.Stopwatch]::StartNew()
    $progress = Start-LocalProgressHeartbeat -Message 'FRONTEND_START_PROGRESS stage=READINESS'
    try {
        & (Join-Path $PSScriptRoot 'wait-frontend-local-ready.ps1') `
            -FrontendPort $FrontendPort -TimeoutSeconds $FrontendReadyTimeoutSeconds
    }
    finally { $progress.Dispose() }
    $readinessTimer.Stop()
    Write-Host "FRONTEND_READINESS_SECONDS=$([Math]::Round($readinessTimer.Elapsed.TotalSeconds, 3))"
    Write-Host 'FRONTEND_START_GATE=PASS'
}
catch {
    Write-Host "FRONTEND_START_FAILURE_LOG=$stderrLog"
    throw
}
Write-Host "FRONTEND_LAUNCH_PID=$($process.Id)"
Write-Host "FRONTEND_$FrontendPort=STARTED"
Write-Host 'FRONTEND_READY=PASS'
$totalTimer.Stop()
Write-Host "FRONTEND_START_TOTAL_SECONDS=$([Math]::Round($totalTimer.Elapsed.TotalSeconds, 3))"
if ($NoLogAttach) {
    Write-Host 'FRONTEND_LOG_ATTACH=SKIPPED_FOR_AUTOMATION'
    return
}
Follow-LocalRuntimeLog -Path @($stdoutLog, $stderrLog) -AttachGate 'FRONTEND_LOG_ATTACH'
