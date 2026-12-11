[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$runtimeRoot = Join-Path $projectRoot '.runtime\qa\local-runtime-two-entry'
New-Item -ItemType Directory -Force -Path $runtimeRoot | Out-Null

function Assert-Contract {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
}

function Wait-TestPort {
    param([int]$Port, [bool]$ExpectedOpen, [int]$TimeoutSeconds = 10)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        $open = $null -ne (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
        if ($open -eq $ExpectedOpen) { return }
        Start-Sleep -Milliseconds 200
    } while ((Get-Date) -lt $deadline)
    throw "Test port $Port did not reach expected open state $ExpectedOpen."
}

function Start-FakeCanonicalProcess {
    param([int]$Port)
    $python = (Get-Command python -ErrorAction Stop).Source
    return Start-Process -FilePath $python -WorkingDirectory $projectRoot `
        -ArgumentList @((Join-Path $PSScriptRoot 'fake-canonical-runtime.py'), [string]$Port) `
        -WindowStyle Hidden -PassThru
}

function Start-FakeBackendProcess {
    param([int]$Port, [string]$SourceCommit, [bool]$SourceDirty)
    $python = (Get-Command python -ErrorAction Stop).Source
    return Start-Process -FilePath $python -WorkingDirectory $projectRoot `
        -ArgumentList @((Join-Path $PSScriptRoot 'fake-canonical-runtime.py'), [string]$Port, 'backend', $SourceCommit, $SourceDirty.ToString().ToLowerInvariant()) `
        -WindowStyle Hidden -PassThru
}

$scripts = @(
    'scripts\local-runtime-process.ps1'
    'scripts\ensure-canonical-local-runtimes.ps1'
    'scripts\ensure-local-infrastructure.ps1'
    'scripts\start-geoserver-local.ps1'
    'scripts\local-runtime-jvm.ps1'
    'scripts\ensure-adapter-local.ps1'
    'scripts\start-backend-local-secure.ps1'
    'scripts\wait-backend-local-ready.ps1'
    'scripts\wait-frontend-local-ready.ps1'
    'scripts\start-frontend-local.ps1'
    'scripts\stop-backend-local.ps1'
    'scripts\stop-frontend-local.ps1'
    'scripts\stop-canonical-local-runtimes.ps1'
    'scripts\stop-local-infrastructure.ps1'
)
foreach ($relativePath in $scripts) {
    $path = Join-Path $projectRoot $relativePath
    $tokens = $null
    $errors = $null
    [void][Management.Automation.Language.Parser]::ParseFile($path, [ref]$tokens, [ref]$errors)
    Assert-Contract ($errors.Count -eq 0) "PowerShell parse failed: $relativePath"
}

$backendEntry = Get-Content -LiteralPath (Join-Path $projectRoot 'start-backend.cmd') -Raw
$frontendEntry = Get-Content -LiteralPath (Join-Path $projectRoot 'start-frontend.cmd') -Raw
$backendScript = Get-Content -LiteralPath (Join-Path $projectRoot 'scripts\start-backend-local-secure.ps1') -Raw
$frontendScript = Get-Content -LiteralPath (Join-Path $projectRoot 'scripts\start-frontend-local.ps1') -Raw
$canonicalScript = Get-Content -LiteralPath (Join-Path $projectRoot 'scripts\ensure-canonical-local-runtimes.ps1') -Raw
$adapterLauncher = Get-Content -LiteralPath (Join-Path $projectRoot 'scripts\start-adapter-local-secure.ps1') -Raw
$stopBackendScript = Get-Content -LiteralPath (Join-Path $projectRoot 'scripts\stop-backend-local.ps1') -Raw
$runtimeHelpers = Get-Content -LiteralPath (Join-Path $projectRoot 'scripts\local-runtime-process.ps1') -Raw
$backendWaitScript = Get-Content -LiteralPath (Join-Path $projectRoot 'scripts\wait-backend-local-ready.ps1') -Raw
$infrastructureScript = Get-Content -LiteralPath (Join-Path $projectRoot 'scripts\ensure-local-infrastructure.ps1') -Raw
$geoServerScript = Get-Content -LiteralPath (Join-Path $projectRoot 'scripts\start-geoserver-local.ps1') -Raw
$jvmContractScript = Get-Content -LiteralPath (Join-Path $projectRoot 'scripts\local-runtime-jvm.ps1') -Raw
$localBackendLauncher = Get-Content -LiteralPath (Join-Path $projectRoot 'SMART_RICE_START_LOCAL_SECURE.ps1') -Raw
$readme = Get-Content -LiteralPath (Join-Path $projectRoot 'README.md') -Raw
. (Join-Path $projectRoot 'scripts\canonical-runtime-pins.ps1')
Import-Module (Join-Path $projectRoot 'scripts\runtime-control-plane.psm1') -Force
$contract = Import-CanonicalLocalRuntimeContract

Assert-Contract ($backendEntry -match 'start-backend-local-secure\.ps1') 'Backend root entry does not own the governed lifecycle.'
Assert-Contract ($frontendEntry -match 'start-frontend-local\.ps1') 'Frontend root entry does not own the readiness lifecycle.'
Assert-Contract ($backendScript.IndexOf('ensure-local-infrastructure.ps1') -lt $backendScript.IndexOf('ensure-canonical-local-runtimes.ps1')) 'Infrastructure ensure must precede Canonical ensure.'
Assert-Contract ($infrastructureScript.IndexOf('start-geoserver-local.ps1') -lt $infrastructureScript.IndexOf('INFRASTRUCTURE_STACK_READY=PASS')) 'GeoServer readiness must precede infrastructure stack readiness.'
Assert-Contract ($backendScript.IndexOf('ensure-local-infrastructure.ps1') -lt $backendScript.IndexOf('BACKEND_START_STAGE=BACKEND_PROCESS_ENSURE')) 'GeoServer infrastructure readiness must precede backend process start.'
Assert-Contract ($backendScript.IndexOf('ensure-canonical-local-runtimes.ps1') -lt $backendScript.IndexOf('ensure-adapter-local.ps1')) 'Canonical ensure must precede Adapter ensure.'
Assert-Contract ($backendScript.IndexOf('ensure-adapter-local.ps1') -lt $backendScript.IndexOf('SMART_RICE_START_LOCAL_SECURE.ps1')) 'Adapter ensure must precede Backend start.'
Assert-Contract ($frontendScript.IndexOf('wait-backend-local-ready.ps1') -lt $frontendScript.IndexOf('SMART_RICE_START_LOCAL_SECURE.ps1')) 'Backend readiness must precede Vite foreground start.'
Assert-Contract ($frontendScript -match 'FRONTEND_BACKEND_DEPENDENCY_GATE=PASS' -and
    $frontendScript -match 'FRONTEND_START_GATE=PASS') 'Frontend dependency and start gates are missing.'
Assert-Contract ($backendScript -match 'BACKEND_\$BackendPort=REUSED' -and $backendScript -match 'Follow-LocalRuntimeLog') 'Backend reuse does not attach the formal log.'
Assert-Contract ($frontendScript -match 'FRONTEND_\$FrontendPort=REUSED' -and $frontendScript -match 'Follow-LocalRuntimeLog') 'Frontend reuse does not attach the formal log.'
Assert-Contract ($backendScript -match 'Start-Process' -and $frontendScript -match 'Start-Process') 'Daily launchers must detach service ownership from the log viewer.'
Assert-Contract ($backendScript -match 'Start-LocalProgressHeartbeat' -and
    $frontendScript -match 'Start-LocalProgressHeartbeat') 'Daily launchers do not provide independent progress heartbeats.'
Assert-Contract ($runtimeHelpers -match 'Start-LocalProgressHeartbeat' -and
    $runtimeHelpers -match 'Threading\.TimerCallback' -and
    $runtimeHelpers -match 'Delegate.+CreateDelegate') 'Disposable progress heartbeat helper is missing.'
Assert-Contract ($frontendScript -notmatch 'Start-ThreadJob') 'Frontend startup reintroduced ThreadJob orchestration.'
Assert-Contract ($backendScript -notmatch 'ALREADY_RUNNING' -and $frontendScript -notmatch 'ALREADY_RUNNING') 'Legacy immediate-exit reuse behavior remains.'
Assert-Contract ($backendScript -match 'LOG_INTERLEAVING_UNBOUNDED=NO') 'Backend console log separation gate is missing.'
Assert-Contract ($runtimeHelpers -match 'IO.StreamReader' -and $runtimeHelpers -match 'LOG_FOLLOW_MODE=LIVE') 'Concurrent runtime log attach helper is missing.'
foreach ($entryName in @('start-backend.cmd', 'start-frontend.cmd', 'start-adapter.cmd')) {
    $entryText = Get-Content -LiteralPath (Join-Path $projectRoot $entryName) -Raw
    Assert-Contract ($entryText -notmatch 'NoLogAttach|SKIPPED_FOR_AUTOMATION|CI=|NonInteractive') "$entryName must always attach logs."
}
Assert-Contract ($backendScript -match 'Path @\(\$stdoutLog, \$stderrLog\)' -and
    $frontendScript -match 'Path @\(\$stdoutLog, \$stderrLog\)') 'Both service streams must be followed.'
Assert-Contract ($runtimeHelpers -match 'Get-LocalRuntimeOwnershipPrefixes' -and
    $runtimeHelpers -match 'LinkType') 'Verified worktree runtime-junction ownership support is missing.'
Assert-Contract ($backendWaitScript -match '/health/identity' -and
    $backendWaitScript -match 'sourceCommit' -and
    $backendWaitScript -match 'sourceWorktreeDirty') 'Backend readiness does not enforce current clean source identity.'
Assert-Contract ($backendScript.IndexOf('ensure-adapter-local.ps1') -lt $backendScript.IndexOf('Get-BackendIdentityLifecycleDecision')) 'Adapter identity must pass before stale Backend replacement.'
Assert-Contract ($backendScript -match 'Assert-BackendJavaListenerOwnership' -and
    $backendScript -match 'Wait-LocalPortClosed') 'Stale Backend replacement lacks verified listener ownership or stop completion.'
Assert-Contract ($backendWaitScript -match 'RequestTimeoutSeconds = 5') 'Backend HTTP readiness timeout is not independently bounded.'
Assert-Contract ($infrastructureScript -match 'Wait-InfrastructureHttpReady' -and
    $infrastructureScript -match 'OBJECT_STORAGE_HEALTH_ATTEMPTS') 'Object-storage transient health retry is missing.'
Assert-Contract ($geoServerScript -notmatch '\$env:JAVA_HOME\s*=') 'GeoServer launcher pollutes the parent JAVA_HOME used by Maven.'
Assert-Contract ($geoServerScript -match 'Get-LocalRuntimeJvmArguments' -and
    $localBackendLauncher -match 'Get-LocalRuntimeJvmArguments' -and
    $jvmContractScript -match 'jdk\.net\.unixdomain\.tmpdir' -and
    $jvmContractScript -match 'java\.io\.tmpdir') 'Local JVM temp contract is not shared by both Java launchers.'
Assert-Contract ($geoServerScript -match '\$landing\s*=\s*\$null' -and
    $geoServerScript -match '\$null\s*-eq\s*\$landing\s*-or\s*\$landing\.StatusCode\s*-ne\s*200') 'GeoServer readiness must fail closed after an explicit bounded wait.'
Assert-Contract ($stopBackendScript -match 'stop-canonical-local-runtimes\.ps1' -and $stopBackendScript -match 'stop-local-infrastructure\.ps1') 'Backend stop does not own the full managed stack.'
Assert-Contract ($stopBackendScript -notmatch 'KEPT_RUNNING') 'Canonical runtimes are still excluded from Backend Stack stop.'
Assert-Contract ($readme -match '日常只需要两个控制域' -and $readme -match '维护 / 故障排查专用命令') 'README two-control operator contract is missing.'
Assert-Contract ($readme -match 'Frontend 属于独立控制域，不随 Backend Stack 自动关闭') 'Frontend behavior after Backend stop is not explicit.'
Assert-Contract ($canonicalScript -match 'RedirectStandardOutput' -and $canonicalScript -match 'RedirectStandardError') 'Canonical output is not redirected to runtime files.'
Assert-Contract ($adapterLauncher -match 'RedirectStandardOutput' -and $adapterLauncher -match 'RedirectStandardError') 'Adapter output is not redirected to runtime files.'
Assert-Contract ($contract.Services.Count -eq 4) 'Canonical service contract must contain exactly four services.'
$pins = Import-CanonicalRuntimePins -ProjectRoot $projectRoot
Assert-Contract (($contract.Services | Where-Object Name -eq 'rgb').SourceCommit -eq $pins.services.rgb.sourceCommit) 'Accepted RGB identity regressed.'

$timeoutBlocked = $false
try {
    & (Join-Path $projectRoot 'scripts\wait-backend-local-ready.ps1') -BackendPort 17653 -TimeoutSeconds 1 -PollMilliseconds 100
}
catch { $timeoutBlocked = $true }
Assert-Contract $timeoutBlocked 'Backend readiness timeout did not fail closed.'
Assert-Contract ($null -eq (Get-NetTCPConnection -LocalPort 17653 -State Listen -ErrorAction SilentlyContinue)) 'Frontend readiness test unexpectedly started a service.'

$currentHead = (& git -C $projectRoot rev-parse HEAD).Trim().ToLowerInvariant()
. (Join-Path $projectRoot 'scripts\local-runtime-process.ps1')
$matchingIdentity = [pscustomobject]@{ serviceId='smart-rice-backend'; sourceCommit=$currentHead; sourceWorktreeDirty=$false; ok=$true }
$staleIdentity = [pscustomobject]@{ serviceId='smart-rice-backend'; sourceCommit=('0' * 40); sourceWorktreeDirty=$false; ok=$true }
$foreignIdentity = [pscustomobject]@{ serviceId='other-backend'; sourceCommit=('0' * 40); sourceWorktreeDirty=$false; ok=$true }
Assert-Contract ((Get-BackendIdentityLifecycleDecision -Identity $matchingIdentity -ExpectedSourceCommit $currentHead -ExpectedSourceDirty $false) -eq 'REUSE') 'Matching Backend identity must be reused.'
Assert-Contract ((Get-BackendIdentityLifecycleDecision -Identity $staleIdentity -ExpectedSourceCommit $currentHead -ExpectedSourceDirty $false) -eq 'REPLACE') 'Verified stale Backend identity must be replaced.'
Assert-Contract ((Get-BackendIdentityLifecycleDecision -Identity $foreignIdentity -ExpectedSourceCommit $currentHead -ExpectedSourceDirty $false) -eq 'BLOCK') 'Foreign Backend identity must fail closed.'
$foreignListenerBlocked = $false
try {
    Assert-BackendJavaListenerOwnership -Process ([pscustomobject]@{ ExecutablePath='C:\Windows\System32\python.exe'; CommandLine='python fake-canonical-runtime.py 12653' }) `
        -BackendRoot (Join-Path $projectRoot 'server\smart-rice-server') -FailureMessage 'Unknown listener blocked.'
}
catch { $foreignListenerBlocked = $true }
Assert-Contract $foreignListenerBlocked 'Unknown Backend listener was authorized for replacement.'
. (Join-Path $projectRoot 'scripts\source-identity-scope.ps1')
$currentRuntimeIdentity = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $projectRoot
$currentBackendDirty = [bool](Get-SmartRiceGitDirtyState -ProjectRoot $projectRoot -Component Backend).RelevantDirty
$waitIdentityArguments = @{}
if($currentRuntimeIdentity.RelevantDirty) {
    $waitIdentityArguments.RuntimeIdentityMode = 'DIRTY_FINGERPRINT_BOUND'
    $waitIdentityArguments.ExpectedDirtyFingerprint = $currentRuntimeIdentity.DirtyFingerprint
}
$matchingBackendPort = 17655
$matchingBackend = Start-FakeBackendProcess -Port $matchingBackendPort -SourceCommit $currentHead -SourceDirty $currentBackendDirty
try {
    Wait-TestPort -Port $matchingBackendPort -ExpectedOpen $true
    $runtimeControlModule = Get-Module runtime-control-plane
    $controlPlaneIdentity = & $runtimeControlModule {
        param($Uri)
        Invoke-RuntimeControlHttpJson -Uri $Uri -AllowHttpError
    } "http://127.0.0.1:$matchingBackendPort/health/identity"
    Assert-Contract ($controlPlaneIdentity -and
        [string]$controlPlaneIdentity.sourceCommit -eq $currentHead -and
        [bool]$controlPlaneIdentity.sourceWorktreeDirty -eq $currentBackendDirty) `
        'Runtime control plane did not read an authorized dirty identity response body.'
    & (Join-Path $projectRoot 'scripts\wait-backend-local-ready.ps1') `
        -BackendPort $matchingBackendPort -TimeoutSeconds 2 -PollMilliseconds 100 `
        -ExpectedSourceCommit $currentHead @waitIdentityArguments
}
finally {
    Stop-Process -Id $matchingBackend.Id -Force -ErrorAction SilentlyContinue
    Wait-TestPort -Port $matchingBackendPort -ExpectedOpen $false
}

$mismatchedBackendPort = 17656
$mismatchedBackend = Start-FakeBackendProcess -Port $mismatchedBackendPort -SourceCommit ('0' * 40) -SourceDirty $currentBackendDirty
try {
    Wait-TestPort -Port $mismatchedBackendPort -ExpectedOpen $true
    $backendIdentityBlocked = $false
    try {
        & (Join-Path $projectRoot 'scripts\wait-backend-local-ready.ps1') `
            -BackendPort $mismatchedBackendPort -TimeoutSeconds 2 -PollMilliseconds 100 `
            -ExpectedSourceCommit $currentHead @waitIdentityArguments
    }
    catch { $backendIdentityBlocked = $_.Exception.Message -match 'source identity' }
    Assert-Contract $backendIdentityBlocked 'Backend source identity mismatch was not classified fail-closed.'
    Assert-Contract ($null -ne (Get-NetTCPConnection -LocalPort $mismatchedBackendPort -State Listen -ErrorAction SilentlyContinue)) 'Mismatched Backend fixture was killed.'
}
finally {
    Stop-Process -Id $mismatchedBackend.Id -Force -ErrorAction SilentlyContinue
    Wait-TestPort -Port $mismatchedBackendPort -ExpectedOpen $false
}

$unknownPort = 17639
$unknownProcess = Start-FakeCanonicalProcess -Port $unknownPort
try {
    Wait-TestPort -Port $unknownPort -ExpectedOpen $true
    $unknownBlocked = $false
    try { & (Join-Path $projectRoot 'scripts\stop-frontend-local.ps1') -FrontendPort $unknownPort }
    catch { $unknownBlocked = $true }
    Assert-Contract $unknownBlocked 'Unknown frontend-port process was not blocked.'
    Assert-Contract ($null -ne (Get-NetTCPConnection -LocalPort $unknownPort -State Listen -ErrorAction SilentlyContinue)) 'Unknown frontend-port process was killed.'
}
finally {
    Stop-Process -Id $unknownProcess.Id -Force -ErrorAction SilentlyContinue
    Wait-TestPort -Port $unknownPort -ExpectedOpen $false
}

$unknownBackendPort = 17654
$unknownBackendProcess = Start-FakeCanonicalProcess -Port $unknownBackendPort
try {
    Wait-TestPort -Port $unknownBackendPort -ExpectedOpen $true
    $backendUnknownBlocked = $false
    try {
        & (Join-Path $projectRoot 'scripts\start-backend-local-secure.ps1') `
            -BackendPort $unknownBackendPort -NoLogAttach -BackendReadyTimeoutSeconds 1
    }
    catch { $backendUnknownBlocked = $true }
    Assert-Contract $backendUnknownBlocked 'Unknown backend-port process was not blocked before stack startup.'
    Assert-Contract ($null -ne (Get-NetTCPConnection -LocalPort $unknownBackendPort -State Listen -ErrorAction SilentlyContinue)) 'Unknown backend-port process was killed.'
}
finally {
    Stop-Process -Id $unknownBackendProcess.Id -Force -ErrorAction SilentlyContinue
    Wait-TestPort -Port $unknownBackendPort -ExpectedOpen $false
}

$unknownAdapterPort = 18098
$unknownAdapterProcess = Start-FakeCanonicalProcess -Port $unknownAdapterPort
try {
    Wait-TestPort -Port $unknownAdapterPort -ExpectedOpen $true
    $adapterBlocked = $false
    try { & (Join-Path $projectRoot 'scripts\ensure-adapter-local.ps1') -Port $unknownAdapterPort }
    catch { $adapterBlocked = $true }
    Assert-Contract $adapterBlocked 'Unknown Adapter-port process was not blocked.'
    Assert-Contract ($null -ne (Get-NetTCPConnection -LocalPort $unknownAdapterPort -State Listen -ErrorAction SilentlyContinue)) 'Unknown Adapter-port process was killed.'
}
finally {
    Stop-Process -Id $unknownAdapterProcess.Id -Force -ErrorAction SilentlyContinue
    Wait-TestPort -Port $unknownAdapterPort -ExpectedOpen $false
}

$mismatchPort = 17601
$mismatchProcess = Start-FakeCanonicalProcess -Port $mismatchPort
$testContractPath = Join-Path $runtimeRoot 'canonical-identity-mismatch.psd1'
$acceptedCultivation = $contract.Services | Where-Object Name -eq 'cultivation'
$acceptedCultivationRoot = [string]$acceptedCultivation.RuntimeRoot
$testContract = @"
@{
    SourceRepo = 'https://github.com/faymjan/rice-algorithms'
    StartupTimeoutSeconds = 2
    PythonCandidates = @('G:\PL\Python\anaconda3\python.exe')
    Services = @(@{
        Name='cultivation'; Label='CULTIVATION'; Port=$mismatchPort
        RuntimeRoot='$acceptedCultivationRoot'; ModuleDirectory='cultivation_algorithm'
        App='main:app'; ProcessMarker='main'; EntryPoint='cultivation_algorithm/main.py'
        ServiceId='cultivation_algorithm'; AlgorithmKey='cultivation'
        SourceCommit='$($acceptedCultivation.SourceCommit)'
        ManifestFingerprint='$($acceptedCultivation.ManifestFingerprint)'
    })
}
"@
Set-Content -LiteralPath $testContractPath -Value $testContract -Encoding utf8NoBOM
try {
    Wait-TestPort -Port $mismatchPort -ExpectedOpen $true
    $identityBlocked = $false
    try { & (Join-Path $projectRoot 'scripts\ensure-canonical-local-runtimes.ps1') -ContractPath $testContractPath }
    catch { $identityBlocked = $true }
    Assert-Contract $identityBlocked 'Canonical identity mismatch did not fail closed.'
    Assert-Contract ($null -ne (Get-NetTCPConnection -LocalPort $mismatchPort -State Listen -ErrorAction SilentlyContinue)) 'Mismatched Canonical process was killed.'
}
finally {
    Stop-Process -Id $mismatchProcess.Id -Force -ErrorAction SilentlyContinue
    Wait-TestPort -Port $mismatchPort -ExpectedOpen $false
}

Write-Host 'BACKEND_ENTRYPOINT_CONTRACT=PASS'
Write-Host 'FRONTEND_ENTRYPOINT_CONTRACT=PASS'
Write-Host 'BACKEND_READY_TIMEOUT_FAIL_CLOSED=PASS'
Write-Host 'BACKEND_CURRENT_SOURCE_IDENTITY_CONTRACT=PASS'
Write-Host 'BACKEND_IDENTITY_LIFECYCLE_DECISION_CONTRACT=PASS'
Write-Host 'BACKEND_TRUE_IDENTITY_MISMATCH_FAIL_CLOSED=PASS'
Write-Host 'CANONICAL_IDENTITY_MISMATCH_FAIL_CLOSED=PASS'
Write-Host 'ADAPTER_UNKNOWN_PORT_FAIL_CLOSED=PASS'
Write-Host 'UNKNOWN_PROCESS_NOT_KILLED=PASS'
Write-Host 'BACKEND_ALREADY_RUNNING_LOG_ATTACH_CONTRACT=PASS'
Write-Host 'FRONTEND_ALREADY_RUNNING_LOG_ATTACH_CONTRACT=PASS'
Write-Host 'INDEPENDENT_PROGRESS_HEARTBEAT_CONTRACT=PASS'
Write-Host 'FRONTEND_THREADJOB_ORCHESTRATION=ABSENT'
Write-Host 'BACKEND_STACK_STOP_OWNERSHIP_CONTRACT=PASS'
Write-Host 'DAILY_OPERATOR_CONTROL_DOMAIN_COUNT=2'
Write-Host 'ADAPTER_CANONICAL_LOG_OWNERSHIP=RUNTIME_FILES_ONLY'
Write-Host 'LOCAL_RUNTIME_TWO_ENTRY_STATIC_GATE=PASS'
