[CmdletBinding()]
param()
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))

function Assert-Contract { param([bool]$Condition, [string]$Message) if (-not $Condition) { throw $Message } }

$files = @(
    'scripts\runtime-instance-contract.ps1', 'scripts\runtime-control-plane.psm1', 'scripts\status-runtime.ps1',
    'scripts\doctor-runtime.ps1', 'scripts\logs-runtime.ps1',
    'scripts\runtime-orchestrator.ps1', 'scripts\ensure-adapter-local-venv.ps1'
)
foreach ($relative in $files) {
    $tokens = $null; $errors = $null
    [void][Management.Automation.Language.Parser]::ParseFile((Join-Path $root $relative), [ref]$tokens, [ref]$errors)
    Assert-Contract ($errors.Count -eq 0) "PowerShell parse failed: $relative"
}

Import-Module (Join-Path $root 'scripts\runtime-control-plane.psm1') -Force
$registry = @(Get-RuntimeControlRegistry -ProjectRoot $root -BackendPort 17653 -FrontendPort 17654 -AdapterPort 17655)
Assert-Contract ($registry.Name -contains 'backend') 'Backend registry entry is missing.'
Assert-Contract (@($registry | Where-Object Role -eq 'canonical algorithm').Count -eq 4) 'Canonical algorithm registry is incomplete.'
Assert-Contract (($registry | Where-Object Name -eq 'postgres').Ownership -eq 'SHARED_EXTERNAL') 'Postgres ownership must remain shared external.'
Assert-Contract (($registry | Where-Object Name -eq 'redis').Ownership -eq 'SHARED_EXTERNAL') 'Redis ownership must remain shared external.'
$snapshot = @(Get-RuntimeControlSnapshot -ProjectRoot $root -BackendPort 17653 -FrontendPort 17654 -AdapterPort 17655)
Assert-Contract ($snapshot.Count -ge 7) 'Runtime snapshot is incomplete.'
Assert-Contract (($snapshot | Where-Object component -eq 'backend').state -eq 'STOPPED') 'Unused backend test port must be stopped.'
Assert-Contract (($snapshot | Where-Object component -eq 'backend').lifecycleCapability -eq 'START_STOP') 'Stopped snapshot must retain lifecycle capability.'
$logRoot = Join-Path $root '.runtime\backend-local\17653'
New-Item -ItemType Directory -Force -Path $logRoot | Out-Null
$logFixture = Join-Path $logRoot 'backend.out.log'
[IO.File]::WriteAllText($logFixture, 'runtime-control-plane log fixture', [Text.UTF8Encoding]::new($false))
$logOutput = @(& (Join-Path $root 'scripts\logs-runtime.ps1') -Component backend -BackendPort 17653 -FrontendPort 17654 -AdapterPort 17655)
Assert-Contract ((@($logOutput -match 'runtime-control-plane log fixture').Count -gt 0)) 'Backend log resolver did not select the current-worktree log.'
$trace = New-RuntimeTimingTrace -Component 'test'
[void](Add-RuntimeTimingStep -Trace $trace -Step 'contract' -Action { 'ok' })
Assert-Contract ($trace.steps.Count -eq 1 -and $trace.steps[0].duration_ms -ge 0) 'Timing trace step schema is incomplete.'
$observedAt = Get-Date
Add-RuntimeTimingObservation -Trace $trace -Step 'observed' -StartTime $observedAt -DurationMilliseconds 1 -ReuseDecision 'REUSE'
Assert-Contract ($trace.steps[1].reuse_decision -eq 'REUSE' -and $trace.steps[1].start_time) 'Observed timing step schema is incomplete.'

$venvScript = Get-Content -LiteralPath (Join-Path $root 'scripts\ensure-adapter-local-venv.ps1') -Raw
Assert-Contract ($venvScript -match 'ADAPTER_VENV_FAST_PATH_FIRST_DIVERGENCE') 'Adapter fast-path first-divergence output is missing.'
Assert-Contract ($venvScript -match 'adapter\.venv\.fingerprint') 'Adapter fingerprint divergence is missing.'
Assert-Contract ($venvScript -match 'Assert-AdapterVenv') 'Adapter full validation must remain after a MISS.'
Assert-Contract ((Get-Content -LiteralPath (Join-Path $root 'scripts\start-backend-local-secure.ps1') -Raw) -match 'BACKEND_RUNTIME_TRACE') 'Backend entrypoint must write a timing trace.'
$orchestratorText = Get-Content -LiteralPath (Join-Path $root 'scripts\runtime-orchestrator.ps1') -Raw
Assert-Contract ($orchestratorText -match 'AdapterVenvPath' -and $orchestratorText -match 'backendArguments\.AdapterVenvPath') 'Runtime orchestrator must propagate the approved Adapter venv path.'

$reuseComponents = @('backend','adapter','geoserver','object-storage','postgres','redis','cultivation','m3m','rgb','satellite') |
    ForEach-Object { [pscustomobject]@{ component=$_; reusable=$true } }
$reuseStatus = [pscustomobject]@{ contract_validation='PASS'; components=$reuseComponents }
Assert-Contract (Test-RuntimeBackendReuseContract -Status $reuseStatus) 'A complete healthy isolated runtime must take the backend reuse fast path.'
($reuseStatus.components | Where-Object component -eq 'object-storage').reusable = $false
Assert-Contract (-not (Test-RuntimeBackendReuseContract -Status $reuseStatus)) 'Object-storage ownership/readiness failure must reject fast reuse.'
($reuseStatus.components | Where-Object component -eq 'object-storage').reusable = $true
$reuseStatus.components = @($reuseStatus.components | Where-Object component -ne 'satellite')
Assert-Contract (-not (Test-RuntimeBackendReuseContract -Status $reuseStatus)) 'A missing canonical dependency must reject fast reuse.'
$reuseStatus.contract_validation = 'FAIL'
Assert-Contract (-not (Test-RuntimeBackendReuseContract -Status $reuseStatus)) 'An invalid runtime contract must reject fast reuse.'
Write-Host 'RUNTIME_CONTROL_PLANE_V1_CONTRACT=PASS'
Write-Host 'SHARED_EXTERNAL_PRESERVATION_CONTRACT=PASS'
Write-Host 'ADAPTER_FAST_PATH_FIRST_DIVERGENCE_CONTRACT=PASS'
Write-Host 'ISOLATED_BACKEND_REUSE_CONTRACT=PASS'
