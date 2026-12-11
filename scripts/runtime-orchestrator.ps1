[CmdletBinding()]
param([ValidateSet('Status','Doctor','StartBackend','StartFrontend','StopBackend')][string]$Action = 'Status', [string]$ProjectRoot = '', [int]$BackendPort = 12653, [int]$FrontendPort = 16539, [int]$AdapterPort = 18088, [string]$AdapterVenvPath = '', [int]$ObjectStoragePort = 19000, [int]$ObjectStorageConsolePort = 19001, [int]$GeoServerPort = 8080, [string]$GeoServerDataRoot = '', [ValidateSet('MANAGED_BY_THIS_WORKTREE','SHARED_EXTERNAL_READ_ONLY')][string]$GeoServerOwnership = 'MANAGED_BY_THIS_WORKTREE', [ValidateSet('CLEAN_HEAD_BOUND','DIRTY_FINGERPRINT_BOUND')][string]$RuntimeIdentityMode = 'CLEAN_HEAD_BOUND', [switch]$IsolatedRuntime, [switch]$Json)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) { [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..')) } else { [IO.Path]::GetFullPath($ProjectRoot) }
. (Join-Path $PSScriptRoot 'runtime-instance-contract.ps1')
Import-Module (Join-Path $PSScriptRoot 'runtime-control-plane.psm1') -Force
$trace = New-RuntimeTimingTrace -Component $Action.ToLowerInvariant()
try {
    switch ($Action) {
        'Status' { & (Join-Path $PSScriptRoot 'status-runtime.ps1') -ProjectRoot $root -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort -Json:$Json; [void](Add-RuntimeTimingStep -Trace $trace -Step 'snapshot' -Action { $true }) }
        'Doctor' { & (Join-Path $PSScriptRoot 'doctor-runtime.ps1') -ProjectRoot $root -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort -Json:$Json; [void](Add-RuntimeTimingStep -Trace $trace -Step 'diagnose' -Action { $true }) }
        'StartBackend' {
            $discovered = @(Add-RuntimeTimingStep -Trace $trace -Step 'discover' -Action {
                if ($IsolatedRuntime) {
                    Get-RuntimeControlPlaneStatus -ProjectRoot $root -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort
                }
                else {
                    Get-RuntimeControlSnapshot -ProjectRoot $root -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort
                }
            })
            $runtimeStatus = if ($IsolatedRuntime) { $discovered | Select-Object -First 1 } else { $null }
            $before = if ($IsolatedRuntime) { @($runtimeStatus.components) } else { @($discovered) }
            $backend = $before | Where-Object component -eq 'backend'
            $reuseContractPassed = $IsolatedRuntime -and (Test-RuntimeBackendReuseContract -Status $runtimeStatus)
            $decision = if ($reuseContractPassed -or (-not $IsolatedRuntime -and $backend.reusable)) { 'REUSE' } else { 'START' }
            [void](Add-RuntimeTimingStep -Trace $trace -Step 'classify' -ParentStep 'discover' -ReuseDecision $decision -Action { $true })
            if ($reuseContractPassed) {
                Write-Host 'RUNTIME_REUSE_CONTRACT=PASS'
                Write-Host "BACKEND_$($BackendPort)=REUSED"
                Write-Host 'BACKEND_IDENTITY_GATE=PASS'
                Write-Host 'BACKEND_COMPONENT_IDENTITY=PASS'
                Write-Host 'BACKEND_STACK_READY=PASS'
                [void](Add-RuntimeTimingStep -Trace $trace -Step 'reuse_contract' -ParentStep 'discover' -ReuseDecision $decision -Action { $true })
                $trace.steps | Where-Object step -eq 'reuse_contract' | Select-Object -Last 1 | ForEach-Object { $_.identity_match = $backend.identityMatch; $_.readiness_result = $backend.readiness }
            }
            else {
                $backendArguments = @{
                    ProjectRoot=$root; BackendPort=$BackendPort; FrontendPort=$FrontendPort; AdapterPort=$AdapterPort
                    GeoServerPort=$GeoServerPort; GeoServerDataRoot=$GeoServerDataRoot; GeoServerOwnership=$GeoServerOwnership
                    ObjectStoragePort=$ObjectStoragePort; ObjectStorageConsolePort=$ObjectStorageConsolePort
                    IsolatedRuntime=$IsolatedRuntime; NoLogAttach=$true
                    RuntimeIdentityMode=$RuntimeIdentityMode
                }
                if (-not [string]::IsNullOrWhiteSpace($AdapterVenvPath)) { $backendArguments.AdapterVenvPath = $AdapterVenvPath }
                & (Join-Path $PSScriptRoot 'start-backend-local-secure.ps1') @backendArguments
                $after = @(Add-RuntimeTimingStep -Trace $trace -Step 'verify' -ParentStep 'backend.controller' -ReuseDecision $decision -Action { Get-RuntimeControlSnapshot -ProjectRoot $root -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort })
                $verified = $after | Where-Object component -eq 'backend'
                $trace.steps | Where-Object step -eq 'verify' | Select-Object -Last 1 | ForEach-Object { $_.identity_match = $verified.identityMatch; $_.readiness_result = $verified.readiness }
            }
        }
        'StartFrontend' {
            [void](Add-RuntimeTimingStep -Trace $trace -Step 'discover' -Action { Get-RuntimeControlSnapshot -ProjectRoot $root -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort })
            $frontendArguments = @{ ProjectRoot=$root; BackendPort=$BackendPort; FrontendPort=$FrontendPort; NoLogAttach=$true }
            if ($IsolatedRuntime) {
                $frontendContract = Read-RuntimeInstanceContract -ProjectRoot $root
                if (-not $frontendContract) { throw 'Isolated frontend requires an existing runtime instance manifest.' }
                $frontendArguments.RuntimeIdentityMode = [string]$frontendContract.runtime_identity_mode
                $frontendArguments.RuntimeDirtyFingerprint = [string]$frontendContract.runtime_dirty_fingerprint
                $frontendArguments.RuntimeInstanceId = [string]$frontendContract.runtime_instance_id
            }
            & (Join-Path $PSScriptRoot 'start-frontend-local.ps1') @frontendArguments
            [void](Add-RuntimeTimingStep -Trace $trace -Step 'verify' -ParentStep 'frontend.controller' -Action { Get-RuntimeControlSnapshot -ProjectRoot $root -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort })
        }
        'StopBackend' {
            [void](Add-RuntimeTimingStep -Trace $trace -Step 'validate_managed_ownership' -Action { Get-RuntimeControlSnapshot -ProjectRoot $root -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort })
            & (Join-Path $PSScriptRoot 'stop-backend-local.ps1') -ProjectRoot $root -BackendPort $BackendPort -AdapterPort $AdapterPort -GeoServerPort $GeoServerPort -IsolatedRuntime:$IsolatedRuntime
            [void](Add-RuntimeTimingStep -Trace $trace -Step 'verify_shared_external_preserved' -ParentStep 'backend.stop' -Action { Get-RuntimeControlSnapshot -ProjectRoot $root -BackendPort $BackendPort -FrontendPort $FrontendPort -AdapterPort $AdapterPort -ObjectStoragePort $ObjectStoragePort -GeoServerPort $GeoServerPort })
        }
    }
}
finally {
    $tracePath = Save-RuntimeTimingTrace -ProjectRoot $root -Trace $trace
    Write-Host "RUNTIME_TRACE=$tracePath"
}
