#Requires -Version 7.0
[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)]
    [int]$Port,

    [ValidateRange(5, 300)]
    [int]$StartupTimeoutSeconds,

    [string]$VenvPath,

    [string]$ProjectRoot = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ProjectRoot = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) { [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot)) } else { [IO.Path]::GetFullPath($ProjectRoot) }
$AdapterRoot = Join-Path $ProjectRoot 'rice-algorithms-server'
$AdapterSource = Join-Path $AdapterRoot 'src'
$ContractPath = Join-Path $PSScriptRoot 'adapter-local-runtime-contract.psd1'
. (Join-Path $PSScriptRoot 'canonical-runtime-pins.ps1')
$Contract = Import-AdapterLocalRuntimeContract -ContractPath $ContractPath
if ($Port -eq 0) { $Port = [int]$Contract.DefaultPort }
if ($StartupTimeoutSeconds -eq 0) { $StartupTimeoutSeconds = [int]$Contract.StartupTimeoutSeconds }
if ([string]::IsNullOrWhiteSpace($VenvPath)) {
    $VenvPath = Join-Path $ProjectRoot $Contract.VenvRelativePath
}
$VenvPath = [IO.Path]::GetFullPath($VenvPath)
$Python = Join-Path $VenvPath 'Scripts\python.exe'
$SecretHelper = Join-Path $PSScriptRoot 'local-secret-store.ps1'
$VenvHelper = Join-Path $PSScriptRoot 'ensure-adapter-local-venv.ps1'
$LogDirectory = Join-Path $ProjectRoot ".runtime\adapter-local\$Port"
. (Join-Path $PSScriptRoot 'adapter-health-probe.ps1')
. (Join-Path $PSScriptRoot 'source-identity-scope.ps1')

function Get-PortOwner {
    param([Parameter(Mandatory = $true)][int]$LocalPort)

    $listener = Get-NetTCPConnection -State Listen -LocalPort $LocalPort -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if (-not $listener) { return $null }
    $listenerPid = [int]$listener.OwningProcess
    return Get-CimInstance Win32_Process -Filter "ProcessId = $listenerPid" -ErrorAction SilentlyContinue
}

function Assert-PortAvailable {
    param([Parameter(Mandatory = $true)][int]$LocalPort)

    $owner = Get-PortOwner -LocalPort $LocalPort
    if (-not $owner) { return }
    Write-Host "PORT_${LocalPort}_OCCUPIED=YES" -ForegroundColor Red
    Write-Host "PID=$($owner.ProcessId) ProcessName=$($owner.Name) ExecutablePath=$($owner.ExecutablePath)"
    throw "Adapter port $LocalPort is already occupied; no process was stopped."
}

function Clear-AdapterEnvironment {
    param([string[]]$Names)
    foreach ($name in $Names) {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
}

function Invoke-HealthRequest {
    param([Parameter(Mandatory = $true)][string]$Uri, [int]$TimeoutSeconds = 10)
    return Invoke-RestMethod -Uri $Uri -TimeoutSec $TimeoutSeconds
}

function Stop-StartedAdapter {
    param([Parameter(Mandatory = $true)][int]$LocalPort, [object]$StartedProcess)

    $owner = Get-PortOwner -LocalPort $LocalPort
    if ($owner -and $owner.CommandLine -and
        $owner.CommandLine -match 'uvicorn' -and
        $owner.CommandLine -match "--port\s+$LocalPort" -and
        $owner.CommandLine.Contains($AdapterSource)) {
        Stop-Process -Id $owner.ProcessId -Force -ErrorAction SilentlyContinue
    }
    if ($StartedProcess -and -not $StartedProcess.HasExited) {
        Stop-Process -Id $StartedProcess.Id -Force -ErrorAction SilentlyContinue
    }
}

Write-Host 'ADAPTER_START_STAGE=VENV_GATE'
Assert-PortAvailable -LocalPort $Port
& $VenvHelper -ProjectRoot $ProjectRoot -VenvPath $VenvPath
if ($LASTEXITCODE -ne 0) { throw 'Formal Adapter venv validation failed.' }
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Formal Adapter Python is missing: $Python"
}
if (-not (Test-Path -LiteralPath $AdapterSource -PathType Container)) {
    throw "Formal Adapter source is missing: $AdapterSource"
}

. $SecretHelper
$environmentNames = @($Contract.Secrets | ForEach-Object { [string]$_.Variable }) +
    @($Contract.Environment.Keys | ForEach-Object { [string]$_ }) +
    @('SMART_RICE_SOURCE_COMMIT', 'SMART_RICE_SOURCE_DIRTY',
      'SMART_RICE_SOURCE_GLOBAL_DIRTY', 'SMART_RICE_SOURCE_SCOPE')
$startedProcess = $null
New-Item -ItemType Directory -Force -Path $LogDirectory | Out-Null
try {
    foreach ($secret in $Contract.Secrets) {
        Import-SmartRiceLocalSecret `
            -ProjectRoot $ProjectRoot `
            -Alias ([string]$secret.Variable) `
            -FileName ([string]$secret.File) `
            -Required $true | Out-Null
    }
    foreach ($entry in $Contract.Environment.GetEnumerator()) {
        [Environment]::SetEnvironmentVariable([string]$entry.Key, [string]$entry.Value, 'Process')
    }

    $gitHead = (& git -C $ProjectRoot rev-parse HEAD 2>$null).Trim().ToLowerInvariant()
    if ($LASTEXITCODE -ne 0 -or $gitHead -notmatch '^[0-9a-f]{40}$') {
        throw 'Unable to resolve the current Smart Rice Adapter source commit.'
    }
    $sourceState = Get-SmartRiceGitDirtyState -ProjectRoot $ProjectRoot -Component Adapter
    [Environment]::SetEnvironmentVariable('SMART_RICE_SOURCE_COMMIT', $gitHead, 'Process')
    [Environment]::SetEnvironmentVariable(
        'SMART_RICE_SOURCE_DIRTY', $(if ($sourceState.RelevantDirty) { 'true' } else { 'false' }), 'Process')
    [Environment]::SetEnvironmentVariable(
        'SMART_RICE_SOURCE_GLOBAL_DIRTY', $(if ($sourceState.GlobalDirty) { 'true' } else { 'false' }), 'Process')
    [Environment]::SetEnvironmentVariable('SMART_RICE_SOURCE_SCOPE', $sourceState.ScopeText, 'Process')
    Write-Host "ADAPTER_SOURCE_COMMIT=$gitHead"
    Write-Host "ADAPTER_IDENTITY_SCOPE=$($sourceState.ScopeText)"
    Write-Host "ROOT_GLOBAL_WORKTREE_CLEAN=$(if ($sourceState.GlobalDirty) { 'NO' } else { 'YES' })"
    Write-Host "ADAPTER_COMPONENT_RELEVANT_DIRTY=$(if ($sourceState.RelevantDirty) { 'YES' } else { 'NO' })"

    Write-Host 'ADAPTER_START_STAGE=PROCESS_ENSURE'
    $startedProcess = Start-Process `
        -FilePath $Python `
        -WorkingDirectory $AdapterRoot `
        -ArgumentList @(
            '-X', 'utf8', '-m', 'uvicorn', 'main:app',
            '--app-dir', $AdapterSource,
            '--host', '0.0.0.0',
            '--port', [string]$Port,
            '--workers', '1'
        ) `
        -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $LogDirectory 'adapter.out.log') `
        -RedirectStandardError (Join-Path $LogDirectory 'adapter.err.log') `
        -PassThru
}
finally {
    Clear-AdapterEnvironment -Names $environmentNames
}

try {
    Write-Host 'ADAPTER_START_STAGE=READINESS'
    $deadline = (Get-Date).AddSeconds($StartupTimeoutSeconds)
    $nextHeartbeat = (Get-Date).AddSeconds(2)
    $attempt = 0
    $system = $null
    do {
        $attempt++
        Start-Sleep -Milliseconds 500
        try { $system = Invoke-HealthRequest -Uri "http://127.0.0.1:$Port/system/health" -TimeoutSeconds 3 }
        catch { $system = $null }
        if (((-not $system) -or $system.code -ne 200 -or $system.data.ok -ne $true) -and
            (Get-Date) -ge $nextHeartbeat) {
            Write-Host "ADAPTER_$($Port)_WAITING health=starting attempt=$attempt"
            $nextHeartbeat = (Get-Date).AddSeconds(2)
        }
    }
    while (((-not $system) -or $system.code -ne 200 -or $system.data.ok -ne $true) -and
        (Get-Date) -lt $deadline)
    if ((-not $system) -or $system.code -ne 200 -or $system.data.ok -ne $true) {
        throw "Formal Adapter on port $Port failed to become healthy. Logs: $LogDirectory"
    }

    $health = Invoke-AdapterHealthProbe -Port $Port -Contract $Contract `
        -ExpectedSourceCommit $gitHead

    $canonicalRgbVersion = Invoke-HealthRequest -Uri "$($Contract.Environment.CANONICAL_RGB_URL)/api/version"
    $canonicalRgbManifest = Invoke-HealthRequest -Uri "$($Contract.Environment.CANONICAL_RGB_URL)/api/manifest"
    $versionData = if ($canonicalRgbVersion.data) { $canonicalRgbVersion.data } else { $canonicalRgbVersion }
    $manifestData = if ($canonicalRgbManifest.data) { $canonicalRgbManifest.data } else { $canonicalRgbManifest }
    if ([string]$versionData.source_commit -ne [string]$Contract.CanonicalRgb.SourceCommit -or
        $versionData.source_worktree_dirty -ne $false -or
        [string]$manifestData.manifest_contract_sha256 -ne [string]$Contract.CanonicalRgb.ManifestFingerprint) {
        throw 'Canonical RGB current-baseline identity gate failed.'
    }

    $owner = Get-PortOwner -LocalPort $Port
    if (-not $owner -or -not $owner.CommandLine -or
        $owner.CommandLine -notmatch 'uvicorn' -or
        $owner.CommandLine -notmatch "--port\s+$Port") {
        throw 'Adapter listener process identity gate failed.'
    }

    Write-Host "ADAPTER_LAUNCH_PID=$($startedProcess.Id)"
    Write-Host "ADAPTER_LISTENER_PID=$($owner.ProcessId)"
    Write-Host 'SYSTEM_HEALTH_GATE=PASS'
    Write-Host 'ADAPTER_COMPONENT_IDENTITY=PASS'
    Write-Host 'CULTIVATION_HEALTH_GATE=PASS'
    Write-Host 'RGB_HEALTH_GATE=PASS'
    Write-Host "ADAPTER_HEALTH_ATTEMPTS=$($health.AttemptCount)"
    Write-Host 'CANONICAL_RGB_CURRENT_BASELINE_GATE=PASS'
    Write-Host 'ADAPTER_PARENT_ENV_SECRET_CLEANUP=PASS'
    Write-Host "FORMAL_ADAPTER_${Port}_GATE=PASS"
}
catch {
    Stop-StartedAdapter -LocalPort $Port -StartedProcess $startedProcess
    throw
}
