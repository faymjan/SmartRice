[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)][int]$BackendPort = 12653,
    [ValidateRange(1, 300)][int]$TimeoutSeconds = 90,
    [ValidateRange(100, 5000)][int]$PollMilliseconds = 500,
    [ValidateRange(1, 15)][int]$RequestTimeoutSeconds = 5,
    [string]$ExpectedSourceCommit,
    [ValidateSet('CLEAN_HEAD_BOUND', 'DIRTY_FINGERPRINT_BOUND')]
    [string]$RuntimeIdentityMode = 'CLEAN_HEAD_BOUND',
    [string]$ExpectedDirtyFingerprint = 'CLEAN',
    [string]$RuntimeInstanceId = '',
    [string]$ProjectRoot = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local-runtime-process.ps1')
. (Join-Path $PSScriptRoot 'source-identity-scope.ps1')

$projectRoot = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
} else {
    [IO.Path]::GetFullPath($ProjectRoot)
}
$gitExitCode = 0
if ([string]::IsNullOrWhiteSpace($ExpectedSourceCommit)) {
    $ExpectedSourceCommit = (& git -C $projectRoot rev-parse HEAD 2>$null).Trim().ToLowerInvariant()
    $gitExitCode = $LASTEXITCODE
}
if ($gitExitCode -ne 0 -or $ExpectedSourceCommit -notmatch '^[0-9a-f]{40}$') {
    throw 'Expected Backend source commit could not be established.'
}
$sourceState = Get-SmartRiceGitDirtyState -ProjectRoot $projectRoot -Component Backend
$runtimeSourceIdentity = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $projectRoot -Component Runtime
if ($RuntimeIdentityMode -eq 'CLEAN_HEAD_BOUND' -and $sourceState.RelevantDirty) {
    Write-Host "BACKEND_$($BackendPort)_IDENTITY_MISMATCH=YES"
    throw 'Backend component-relevant source is dirty; startup/reuse is blocked.'
}
if ($RuntimeIdentityMode -eq 'DIRTY_FINGERPRINT_BOUND' -and
    (-not $runtimeSourceIdentity.RelevantDirty -or $ExpectedDirtyFingerprint -ne $runtimeSourceIdentity.DirtyFingerprint)) {
    Write-Host "BACKEND_$($BackendPort)_IDENTITY_MISMATCH=YES"
    throw 'Backend dirty-bound runtime fingerprint does not match the current source.'
}
Write-Host "ROOT_GLOBAL_WORKTREE_CLEAN=$(if ($sourceState.GlobalDirty) { 'NO' } else { 'YES' })"
Write-Host "BACKEND_COMPONENT_RELEVANT_DIRTY=$(if($sourceState.RelevantDirty){'YES'}else{'NO'})"

Write-Host "BACKEND_$($BackendPort)_WAITING=YES"
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$nextHeartbeat = (Get-Date).AddSeconds(2)
$attempt = 0
do {
    $attempt++
    $listener = Get-LocalPortListener -Port $BackendPort
    if ($listener -and (Test-LocalTcpPort -Port $BackendPort -TimeoutMilliseconds $PollMilliseconds)) {
        $identity = $null
        try {
            $identityResponse = Invoke-WebRequest -Uri "http://127.0.0.1:$BackendPort/health/identity" `
                -TimeoutSec $RequestTimeoutSeconds `
                -SkipHttpErrorCheck
            if ($identityResponse.Content) {
                $identity = Get-UnwrappedResponseData ($identityResponse.Content | ConvertFrom-Json)
            }
        }
        catch { $identity = $null }
        if ($identity) {
            if ([string]$identity.serviceId -ne 'smart-rice-backend' -or
                [string]$identity.sourceCommit -ne $ExpectedSourceCommit -or
                [bool]$identity.sourceWorktreeDirty -ne [bool]$sourceState.RelevantDirty) {
                Write-Host "BACKEND_$($BackendPort)_IDENTITY_MISMATCH=YES"
                throw "Backend $BackendPort source identity does not match the authorized commit and component dirty state."
            }
        }
        if ($identity -and -not [string]::IsNullOrWhiteSpace($RuntimeInstanceId)) {
            $owner = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)" -ErrorAction SilentlyContinue
            $commandLine = if($owner){[string]$owner.CommandLine}else{''}
            if (-not $commandLine.Contains("-Dsmart.rice.runtime.identityMode=$RuntimeIdentityMode", [StringComparison]::Ordinal) -or
                -not $commandLine.Contains("-Dsmart.rice.runtime.dirtyFingerprint=$ExpectedDirtyFingerprint", [StringComparison]::Ordinal) -or
                -not $commandLine.Contains("-Dsmart.rice.runtime.instanceId=$RuntimeInstanceId", [StringComparison]::Ordinal)) {
                Write-Host "BACKEND_$($BackendPort)_IDENTITY_MISMATCH=YES"
                throw 'Backend process is not bound to the expected runtime identity manifest.'
            }
        }
        $identityAccepted = $identity -and (
            $identity.ok -eq $true -or
            ($RuntimeIdentityMode -eq 'DIRTY_FINGERPRINT_BOUND' -and [bool]$identity.sourceWorktreeDirty)
        )
        if ($identityAccepted) {
            try {
                $readyResponse = Invoke-RestMethod -Uri "http://127.0.0.1:$BackendPort/health/ready" `
                    -TimeoutSec $RequestTimeoutSeconds
                $ready = Get-UnwrappedResponseData $readyResponse
                if ($ready.ok -eq $true -and [string]$ready.status -eq 'READY') {
                    Write-Host "BACKEND_$($BackendPort)_READY=YES"
                    Write-Host "BACKEND_SOURCE_COMMIT=$ExpectedSourceCommit"
                    Write-Host 'BACKEND_IDENTITY_GATE=PASS'
                    Write-Host "BACKEND_$($BackendPort)_IDENTITY_GATE=PASS"
                    Write-Host 'BACKEND_COMPONENT_IDENTITY=PASS'
                    return
                }
            }
            catch { }
        }
    }
    if ((Get-Date) -ge $nextHeartbeat) {
        Write-Host "BACKEND_$($BackendPort)_WAITING port=$BackendPort health=starting attempt=$attempt"
        $nextHeartbeat = (Get-Date).AddSeconds(2)
    }
    Start-Sleep -Milliseconds $PollMilliseconds
} while ((Get-Date) -lt $deadline)

Write-Host "BACKEND_$($BackendPort)_READY=NO"
Write-Host 'FRONTEND_START=BLOCKED_BACKEND_NOT_READY'
throw "Backend $BackendPort did not become ready within $TimeoutSeconds seconds."
