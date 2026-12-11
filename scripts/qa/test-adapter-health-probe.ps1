#Requires -Version 7.0

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ProjectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
. (Join-Path $ProjectRoot 'scripts\adapter-health-probe.ps1')
. (Join-Path $ProjectRoot 'scripts\canonical-runtime-pins.ps1')
$Contract = Import-AdapterLocalRuntimeContract
$ExpectedSourceCommit = 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'

function Assert-Equal {
    param($Expected, $Actual, [string]$Name)
    if ($Expected -ne $Actual) {
        throw "$Name expected=[$Expected] actual=[$Actual]"
    }
}

function New-HealthyEnvelope {
    param([string]$Uri)
    if ($Uri -like '*/system/identity') {
        return [pscustomobject]@{
            code = 200
            data = [pscustomobject]@{
                ok = $true
                service_id = 'rice-algorithms-server'
                source_commit = $ExpectedSourceCommit
                source_worktree_dirty = $false
                source_global_worktree_dirty = $true
            }
        }
    }
    if ($Uri -like '*/system/ready') {
        return [pscustomobject]@{ code = 200; data = [pscustomobject]@{ ok = $true } }
    }
    if ($Uri -like '*/cultivation/health') {
        return [pscustomobject]@{
            code = 200
            data = [pscustomobject]@{
                ok = $true
                canonical_execution = [pscustomobject]@{
                    source_commit = $Contract.Cultivation.SourceCommit
                    contract_fingerprint = $Contract.Cultivation.ContractFingerprint
                }
            }
        }
    }
    return [pscustomobject]@{
        code = 200
        data = [pscustomobject]@{
            ok = $true
            persistence = [pscustomobject]@{ ok = $true }
            progress = [pscustomobject]@{ ok = $true; backend = 'redis' }
        }
    }
}

function Assert-FailureClass {
    param([scriptblock]$Action, [string]$ExpectedClass, [string]$Name)
    try { & $Action; throw "$Name did not fail" }
    catch {
        $actual = [string]$_.Exception.Data['AdapterErrorClass']
        Assert-Equal $ExpectedClass $actual $Name
        Assert-Equal $false ($_.Exception.Message -match 'port .* identity mismatch') "$Name legacy-wrapper"
    }
}

$noSleep = { param([int]$Seconds) }
$healthy = { param([string]$Uri, [int]$Timeout) New-HealthyEnvelope $Uri }
$result = Invoke-AdapterHealthProbe -Port 18088 -Contract $Contract `
    -ExpectedSourceCommit $ExpectedSourceCommit `
    -RequestInvoker $healthy -SleepInvoker $noSleep
Assert-Equal 1 $result.AttemptCount 'healthy reuse'

foreach ($timeoutsBeforeSuccess in 1, 2) {
    $state = @{ systemCalls = 0; timeouts = $timeoutsBeforeSuccess }
    $transient = {
        param([string]$Uri, [int]$Timeout)
        if ($Uri -like '*/system/ready') {
            $state.systemCalls++
            if ($state.systemCalls -le $state.timeouts) {
                throw [TimeoutException]::new('simulated timeout')
            }
        }
        New-HealthyEnvelope $Uri
    }
    $result = Invoke-AdapterHealthProbe -Port 18088 -Contract $Contract `
        -ExpectedSourceCommit $ExpectedSourceCommit `
        -RequestInvoker $transient -SleepInvoker $noSleep
    Assert-Equal ($timeoutsBeforeSuccess + 1) $result.AttemptCount "transient-$timeoutsBeforeSuccess"
}

$persistentState = @{ calls = 0 }
$persistent = {
    param([string]$Uri, [int]$Timeout)
    $persistentState.calls++
    throw [TimeoutException]::new('simulated persistent timeout')
}.GetNewClosure()
Assert-FailureClass {
    Invoke-AdapterHealthProbe -Port 18088 -Contract $Contract `
        -ExpectedSourceCommit $ExpectedSourceCommit `
        -RequestInvoker $persistent -SleepInvoker $noSleep
} 'ADAPTER_HEALTH_PROBE_TIMEOUT' 'persistent timeout'
Assert-Equal 3 $persistentState.calls 'persistent timeout attempts'

$connection = {
    param([string]$Uri, [int]$Timeout)
    throw [Net.Http.HttpRequestException]::new('simulated connection refused')
}
Assert-FailureClass {
    Invoke-AdapterHealthProbe -Port 18088 -Contract $Contract `
        -ExpectedSourceCommit $ExpectedSourceCommit `
        -RequestInvoker $connection -SleepInvoker $noSleep
} 'ADAPTER_HEALTH_CONNECTION_ERROR' 'connection error'

$identityState = @{ calls = 0 }
$identity = {
    param([string]$Uri, [int]$Timeout)
    $identityState.calls++
    $response = New-HealthyEnvelope $Uri
    if ($Uri -like '*/cultivation/health') {
        $response.data.canonical_execution.source_commit = '0000000000000000000000000000000000000000'
    }
    $response
}
Assert-FailureClass {
    Invoke-AdapterHealthProbe -Port 18088 -Contract $Contract `
        -ExpectedSourceCommit $ExpectedSourceCommit `
        -RequestInvoker $identity -SleepInvoker $noSleep
} 'ADAPTER_IDENTITY_MISMATCH' 'true identity mismatch'
Assert-Equal 3 $identityState.calls 'identity mismatch no retry'

$adapterIdentityState = @{ calls = 0 }
$adapterIdentityMismatch = {
    param([string]$Uri, [int]$Timeout)
    $adapterIdentityState.calls++
    $response = New-HealthyEnvelope $Uri
    if ($Uri -like '*/system/identity') {
        $response.data.source_worktree_dirty = $true
    }
    $response
}
Assert-FailureClass {
    Invoke-AdapterHealthProbe -Port 18088 -Contract $Contract `
        -ExpectedSourceCommit $ExpectedSourceCommit `
        -RequestInvoker $adapterIdentityMismatch -SleepInvoker $noSleep
} 'ADAPTER_IDENTITY_MISMATCH' 'Adapter source identity mismatch'
Assert-Equal 1 $adapterIdentityState.calls 'Adapter identity mismatch no retry'

$rgbState = @{ calls = 0 }
$rgbMismatch = {
    param([string]$Uri, [int]$Timeout)
    $rgbState.calls++
    $response = New-HealthyEnvelope $Uri
    if ($Uri -like '*/rgb/health') { $response.data.progress.backend = 'memory' }
    $response
}
Assert-FailureClass {
    Invoke-AdapterHealthProbe -Port 18088 -Contract $Contract `
        -ExpectedSourceCommit $ExpectedSourceCommit `
        -RequestInvoker $rgbMismatch -SleepInvoker $noSleep
} 'ADAPTER_HEALTH_NOT_OK' 'RGB contract mismatch'
Assert-Equal 4 $rgbState.calls 'RGB mismatch no retry'

$systemFailure = {
    param([string]$Uri, [int]$Timeout)
    [pscustomobject]@{ code = 503; data = [pscustomobject]@{ ok = $false } }
}
Assert-FailureClass {
    Invoke-AdapterHealthProbe -Port 18088 -Contract $Contract `
        -ExpectedSourceCommit $ExpectedSourceCommit `
        -RequestInvoker $systemFailure -SleepInvoker $noSleep
} 'ADAPTER_HEALTH_NOT_OK' 'system health failure'

$malformedState = @{ calls = 0 }
$malformed = {
    param([string]$Uri, [int]$Timeout)
    $malformedState.calls++
    '{not-json'
}
Assert-FailureClass {
    Invoke-AdapterHealthProbe -Port 18088 -Contract $Contract `
        -ExpectedSourceCommit $ExpectedSourceCommit `
        -RequestInvoker $malformed -SleepInvoker $noSleep
} 'ADAPTER_HEALTH_NOT_OK' 'malformed response'
Assert-Equal 1 $malformedState.calls 'malformed response no retry'

$nullResponseState = @{ calls = 0 }
$nullResponse = {
    param([string]$Uri, [int]$Timeout)
    $nullResponseState.calls++
    return $null
}
Assert-FailureClass {
    Invoke-AdapterHealthProbe -Port 18088 -Contract $Contract `
        -ExpectedSourceCommit $ExpectedSourceCommit `
        -RequestInvoker $nullResponse -SleepInvoker $noSleep
} 'ADAPTER_HEALTH_NOT_OK' 'null response'
Assert-Equal 1 $nullResponseState.calls 'null response no retry'

$missingIdentityShape = {
    param([string]$Uri, [int]$Timeout)
    [pscustomobject]@{ code = 200; data = [pscustomobject]@{ ok = $true } }
}
Assert-FailureClass {
    Invoke-AdapterHealthProbe -Port 18088 -Contract $Contract `
        -ExpectedSourceCommit $ExpectedSourceCommit `
        -RequestInvoker $missingIdentityShape -SleepInvoker $noSleep
} 'ADAPTER_IDENTITY_MISMATCH' 'missing identity shape'

Write-Host 'ADAPTER_HEALTHY_REUSE=PASS'
Write-Host 'ADAPTER_TRANSIENT_TIMEOUT_RETRY=PASS'
Write-Host 'ADAPTER_MULTI_RETRY_SUCCESS=PASS'
Write-Host 'ADAPTER_PERSISTENT_TIMEOUT_FAIL_CLOSED=PASS'
Write-Host 'ADAPTER_HEALTH_CONNECTION_ERROR_CLASSIFICATION=PASS'
Write-Host 'ADAPTER_TRUE_IDENTITY_MISMATCH_FAIL_CLOSED=PASS'
Write-Host 'ADAPTER_COMPONENT_IDENTITY_FAIL_CLOSED=PASS'
Write-Host 'RETRY_ON_TRUE_IDENTITY_MISMATCH=NO'
Write-Host 'ADAPTER_RGB_HEALTH_CONTRACT_FAIL_CLOSED=PASS'
Write-Host 'ADAPTER_SYSTEM_HEALTH_FAIL_CLOSED=PASS'
Write-Host 'ADAPTER_MALFORMED_RESPONSE_FAIL_CLOSED=PASS'
Write-Host 'ADAPTER_NULL_RESPONSE_FAIL_CLOSED=PASS'
Write-Host 'ADAPTER_MISSING_IDENTITY_SHAPE_FAIL_CLOSED=PASS'

