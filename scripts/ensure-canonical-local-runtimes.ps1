[CmdletBinding()]
param(
    [switch]$PassThru,
    [string]$ContractPath = (Join-Path $PSScriptRoot 'canonical-local-runtime-contract.psd1'),
    [string]$PythonPath,
    [string]$ProjectRoot = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local-runtime-process.ps1')
. (Join-Path $PSScriptRoot 'canonical-runtime-pins.ps1')

$projectRoot = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
} else {
    [IO.Path]::GetFullPath($ProjectRoot)
}
$contract = Import-CanonicalLocalRuntimeContract -ContractPath $ContractPath
$timeoutSeconds = [int]$contract.StartupTimeoutSeconds
$logRoot = Join-Path $projectRoot '.runtime\canonical-local'
New-Item -ItemType Directory -Force -Path $logRoot | Out-Null

function Resolve-CanonicalPython {
    if (-not [string]::IsNullOrWhiteSpace($PythonPath)) {
        $candidate = [IO.Path]::GetFullPath($PythonPath)
        if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            throw "Configured Canonical Python is missing: $candidate"
        }
        return $candidate
    }
    foreach ($candidateValue in $contract.PythonCandidates) {
        $candidate = [IO.Path]::GetFullPath([string]$candidateValue)
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { return $candidate }
    }
    return (Get-Command python -ErrorAction Stop).Source
}

function Assert-AcceptedRuntimeSource {
    param([hashtable]$Service)

    $runtimeRoot = [IO.Path]::GetFullPath([string]$Service.RuntimeRoot)
    $moduleRoot = [IO.Path]::GetFullPath((Join-Path $runtimeRoot ([string]$Service.ModuleDirectory)))
    $entrypoint = [IO.Path]::GetFullPath((Join-Path $runtimeRoot ([string]$Service.EntryPoint).Replace('/', [IO.Path]::DirectorySeparatorChar)))
    if (-not (Test-Path -LiteralPath $runtimeRoot -PathType Container) -or
        -not (Test-Path -LiteralPath $moduleRoot -PathType Container) -or
        -not (Test-Path -LiteralPath $entrypoint -PathType Leaf)) {
        throw "Canonical $($Service.Name) accepted runtime is incomplete: $runtimeRoot"
    }
    $head = (& git -C $runtimeRoot rev-parse HEAD 2>$null).Trim()
    if ($LASTEXITCODE -ne 0 -or $head -ne [string]$Service.SourceCommit) {
        throw "Canonical $($Service.Name) accepted runtime commit mismatch: actual=$head expected=$($Service.SourceCommit)"
    }
    $dirty = @(& git -C $runtimeRoot status --porcelain 2>$null)
    if ($LASTEXITCODE -ne 0 -or $dirty.Count -ne 0) {
        throw "Canonical $($Service.Name) accepted runtime is dirty: $runtimeRoot"
    }
    return [pscustomobject]@{ RuntimeRoot = $runtimeRoot; ModuleRoot = $moduleRoot }
}

function Assert-CanonicalServiceIdentity {
    param(
        [hashtable]$Service,
        [string]$ExpectedModuleRoot,
        [int]$ExpectedProcessId = 0
    )

    $base = "http://127.0.0.1:$($Service.Port)"
    $health = Get-UnwrappedResponseData (Invoke-RestMethod -Uri "$base/api/health" -TimeoutSec 5)
    $version = Get-UnwrappedResponseData (Invoke-RestMethod -Uri "$base/api/version" -TimeoutSec 5)
    $manifest = Get-UnwrappedResponseData (Invoke-RestMethod -Uri "$base/api/manifest" -TimeoutSec 5)
    if ($health.ok -ne $true) { throw 'health.ok is not true' }
    if ([string]$version.id -ne [string]$Service.ServiceId) { throw 'service id mismatch' }
    if ([string]$version.source_repo.TrimEnd('/') -ne [string]$contract.SourceRepo) { throw 'source repo mismatch' }
    if ([string]$version.source_commit -ne [string]$Service.SourceCommit) { throw 'source commit mismatch' }
    if ($version.source_worktree_dirty -ne $false) { throw 'source worktree dirty or unverifiable' }
    if (([string]$version.entrypoint).Replace('\', '/') -ne [string]$Service.EntryPoint) { throw 'entrypoint mismatch' }
    if (-not [string]::IsNullOrWhiteSpace($ExpectedModuleRoot) -and
        [IO.Path]::GetFullPath([string]$version.process_cwd) -ne [IO.Path]::GetFullPath($ExpectedModuleRoot)) {
        throw 'runtime process cwd mismatch'
    }
    if ($ExpectedProcessId -gt 0 -and [int]$version.process_id -ne $ExpectedProcessId) {
        throw 'runtime process id mismatch'
    }
    if ([string]$manifest.id -ne [string]$Service.ServiceId) { throw 'manifest service id mismatch' }
    if ([string]$manifest.algorithm_key -ne [string]$Service.AlgorithmKey) { throw 'algorithm key mismatch' }
    if ([string]$manifest.manifest_contract_sha256 -ne [string]$Service.ManifestFingerprint) {
        throw 'manifest fingerprint mismatch'
    }
    return $version
}

$python = Resolve-CanonicalPython
$results = @()
foreach ($serviceValue in $contract.Services) {
    $service = [hashtable]$serviceValue
    Write-Host "CANONICAL_$($service.Label)_$($service.Port)_ENSURE=STARTED"
    $source = Assert-AcceptedRuntimeSource -Service $service
    $listener = Get-LocalPortListener -Port ([int]$service.Port)
    $startedProcess = $null
    $state = 'REUSED'
    if ($listener) {
        $listenerPid = [int]$listener.OwningProcess
        $process = Get-CimInstance Win32_Process -Filter "ProcessId = $listenerPid" -ErrorAction Stop
        $commandLine = [string]$process.CommandLine
        try {
            [void](Assert-CanonicalServiceIdentity -Service $service `
                -ExpectedModuleRoot $source.ModuleRoot -ExpectedProcessId $listenerPid)
        }
        catch { throw "Canonical $($service.Name) port $($service.Port) identity mismatch; nothing was stopped. $($_.Exception.Message)" }
        if ($commandLine -notmatch [regex]::Escape([string]$service.ProcessMarker) -or
            $commandLine -notmatch [regex]::Escape([string]$service.Port)) {
            throw "Canonical $($service.Name) port $($service.Port) process identity mismatch; nothing was stopped."
        }
    }
    else {
        $state = 'STARTED'
        $serviceLogRoot = Join-Path $logRoot "$($service.Name)-$($service.Port)"
        New-Item -ItemType Directory -Force -Path $serviceLogRoot | Out-Null
        $startedProcess = Start-Process -FilePath $python -WorkingDirectory $source.ModuleRoot `
            -ArgumentList @(
                '-m', 'uvicorn', [string]$service.App,
                '--app-dir', $source.ModuleRoot,
                '--host', '127.0.0.1',
                '--port', [string]$service.Port,
                '--log-level', 'info'
            ) `
            -WindowStyle Hidden `
            -RedirectStandardOutput (Join-Path $serviceLogRoot 'service.out.log') `
            -RedirectStandardError (Join-Path $serviceLogRoot 'service.err.log') `
            -PassThru
        $deadline = (Get-Date).AddSeconds($timeoutSeconds)
        $nextHeartbeat = (Get-Date).AddSeconds(2)
        $attempt = 0
        $identityReady = $false
        do {
            $attempt++
            Start-Sleep -Milliseconds 500
            try {
                [void](Assert-CanonicalServiceIdentity -Service $service -ExpectedModuleRoot $source.ModuleRoot)
                $identityReady = $true
            }
            catch { $identityReady = $false }
            if (-not $identityReady -and (Get-Date) -ge $nextHeartbeat) {
                Write-Host "CANONICAL_$($service.Label)_$($service.Port)_WAITING health=starting attempt=$attempt"
                $nextHeartbeat = (Get-Date).AddSeconds(2)
            }
        } while (-not $identityReady -and (Get-Date) -lt $deadline)
        if (-not $identityReady) {
            if ($startedProcess -and -not $startedProcess.HasExited) {
                Stop-Process -Id $startedProcess.Id -Force -ErrorAction SilentlyContinue
            }
            $newListener = Get-LocalPortListener -Port ([int]$service.Port)
            if ($newListener) {
                $newProcess = Get-CimInstance Win32_Process -Filter "ProcessId = $($newListener.OwningProcess)" -ErrorAction SilentlyContinue
                if ($newProcess -and ([string]$newProcess.CommandLine).Contains($source.ModuleRoot)) {
                    Stop-Process -Id ([int]$newListener.OwningProcess) -Force -ErrorAction SilentlyContinue
                }
            }
            throw "Canonical $($service.Name) failed accepted identity gate after startup. Logs: $serviceLogRoot"
        }
        $listener = Get-LocalPortListener -Port ([int]$service.Port)
        if (-not $listener) { throw "Canonical $($service.Name) has no listener after successful health." }
        $listenerPid = [int]$listener.OwningProcess
        [void](Assert-CanonicalServiceIdentity -Service $service `
            -ExpectedModuleRoot $source.ModuleRoot -ExpectedProcessId $listenerPid)
    }
    Write-Host "CANONICAL_$($service.Label)_$($service.Port)=$state"
    $results += [pscustomobject]@{
        Name = $service.Name
        Port = [int]$service.Port
        Status = 'PASS'
        State = $state
        PID = $listenerPid
        SourceCommit = [string]$service.SourceCommit
        RuntimeRoot = $source.RuntimeRoot
    }
}

if ($PassThru) { return $results }
