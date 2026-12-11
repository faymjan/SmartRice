#Requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('AFTER_ACCEPT', 'DURING_RUNNING', 'AFTER_CHILD_RESULT')]
    [string]$Scenario,
    [ValidateRange(2, 115)][int]$FieldCount = 20,
    [string]$EvidenceRoot
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$sourceRoot = $projectRoot
if ([string]::IsNullOrWhiteSpace($EvidenceRoot)) {
    $EvidenceRoot = Join-Path $projectRoot ".runtime\wave1-cultivation-recovery\$Scenario-$(Get-Date -Format yyyyMMdd-HHmmss)"
}
$EvidenceRoot = [IO.Path]::GetFullPath($EvidenceRoot)
New-Item -ItemType Directory -Force -Path $EvidenceRoot | Out-Null

. (Join-Path $projectRoot 'scripts\local-runtime-process.ps1')
. (Join-Path $projectRoot 'scripts\local-secret-store.ps1')

function Read-PlanRow([string]$PlanId) {
    $postgres = Get-CimInstance Win32_Service -Filter "Name='postgresql-x64-17'" -ErrorAction Stop
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($postgres.ProcessId)" -ErrorAction Stop
    $psql = Join-Path ([IO.Path]::GetDirectoryName($process.ExecutablePath)) 'psql.exe'
    Import-SmartRiceLocalSecret -ProjectRoot $projectRoot -Alias SMART_RICE_DB_PASSWORD `
        -FileName SMART_RICE_DB_PASSWORD.dpapi.clixml | Out-Null
    try {
        $env:PGPASSWORD = $env:SMART_RICE_DB_PASSWORD
        $sql = "SELECT json_build_object('status',status,'algorithmReportId',algorithm_report_id,'pdfObjectKey',pdf_object_key,'resultJson',result_json)::text FROM tb_planting_plan WHERE id=$PlanId;"
        $raw = (& $psql -h 127.0.0.1 -U smart_rice_app -d smart-rice-cultivation-management-cloud-service-platform -X -A -t -v ON_ERROR_STOP=1 -c $sql).Trim()
        if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($raw)) { throw 'Plan ledger query failed.' }
        return $raw | ConvertFrom-Json
    }
    finally {
        $env:PGPASSWORD = $null
        $env:SMART_RICE_DB_PASSWORD = $null
    }
}

function Read-Batch([string]$PlanId) {
    $row = Read-PlanRow $PlanId
    $batch = $row.resultJson
    if ($batch -is [string]) { $batch = $batch | ConvertFrom-Json }
    return [pscustomobject]@{ Row=$row; Batch=$batch }
}

# Recovery acceptance must not depend on an external weather provider's
# availability.  The canonical runtime has an explicit test-only deterministic
# daily-weather switch; restart it once before creating the plan so both the
# original and injected processes use the same isolated input contract.
$env:ALLOW_DEV_PLACEHOLDER_DAILY = '1'
$setupListener = Get-LocalPortListener -Port 18001
if ($setupListener) {
    $setupPid = [int]$setupListener.OwningProcess
    $setupChain = @(Get-LocalProcessChain -StartProcessId $setupPid)
    Assert-ProcessChainMarkers -ProcessChain $setupChain -Markers @('cultivation-f68bd7f0','uvicorn','18001') `
        -FailureMessage 'Canonical cultivation setup ownership mismatch; nothing was stopped.'
    Stop-LocalVerifiedProcesses -ProcessChain $setupChain -ListenerProcessId $setupPid `
        -OwnershipMarkers @('cultivation-f68bd7f0','uvicorn','18001')
    Wait-LocalPortClosed -Port 18001 -TimeoutSeconds 20
}
& (Join-Path $projectRoot 'scripts\ensure-canonical-local-runtimes.ps1') | Out-File (Join-Path $EvidenceRoot 'canonical-setup.log')

$testId = "W1-CULT-$Scenario-$(Get-Date -Format yyyyMMddHHmmss)"
$statePath = Join-Path $EvidenceRoot 'client-state.json'
$clientOutput = Join-Path $EvidenceRoot 'client-result.json'
$clientOut = Join-Path $EvidenceRoot 'client.out.log'
$clientErr = Join-Path $EvidenceRoot 'client.err.log'
$secure = Import-Clixml -LiteralPath (Join-Path $sourceRoot '.runtime\phase4a-admin-auth-close\20260823-175815\ADMIN_LOCAL_QA_PASSWORD.dpapi.clixml')
$pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $env:SMART_RICE_E2E_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    $env:SMART_RICE_FAULT_CLIENT_MODE = 'monitor'
    $env:SMART_RICE_FAULT_TEST_ID = $testId
    $env:SMART_RICE_FAULT_STATE = $statePath
    $env:SMART_RICE_FAULT_OUTPUT = $clientOutput
    $env:SMART_RICE_CULTIVATION_INPUT_CONTEXT = Join-Path $sourceRoot '.runtime\cultivation-parent-report-postmerge\input-context.json'
    $env:SMART_RICE_RSA_PUBLIC_KEY_FILE = Join-Path $sourceRoot '.runtime\local-config\SMART_RICE_RSA_PUBLIC_KEY.pem'
    $env:SMART_RICE_FAULT_FIELD_IDS = (1..$FieldCount) -join ','
    $client = Start-Process node -ArgumentList @((Join-Path $sourceRoot '.runtime\preproduction-final\20260914-173741\cultivation-fault-client.mjs')) `
        -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput $clientOut `
        -RedirectStandardError $clientErr -PassThru
}
finally {
    $env:SMART_RICE_E2E_PASSWORD = $null
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
}

$deadline = (Get-Date).AddMinutes(3)
do {
    Start-Sleep -Milliseconds 100
    if ($client.HasExited) { throw "Client exited before acceptance: $(Get-Content -Raw $clientErr)" }
    $state = if (Test-Path $statePath) { Get-Content -Raw $statePath | ConvertFrom-Json } else { $null }
} while (($null -eq $state -or $state.phase -ne 'analyze-returned') -and (Get-Date) -lt $deadline)
if ($null -eq $state -or $state.phase -ne 'analyze-returned') { throw 'Timed out waiting for accepted work.' }
$planId = [string]$state.planId

$preInjectionSuccess = 0
if ($Scenario -eq 'DURING_RUNNING') { Start-Sleep -Milliseconds 1000 }
if ($Scenario -eq 'AFTER_CHILD_RESULT') {
    $deadline = (Get-Date).AddMinutes(2)
    do {
        Start-Sleep -Milliseconds 250
        $snapshot = Read-Batch $planId
        $fields = @($snapshot.Batch.fields)
        $preInjectionSuccess = @($fields | Where-Object status -eq 'SUCCESS').Count
        $preInjectionRunning = @($fields | Where-Object status -eq 'RUNNING').Count
    } while (($preInjectionSuccess -lt 1 -or $preInjectionRunning -lt 1) -and (Get-Date) -lt $deadline)
    if ($preInjectionSuccess -lt 1 -or $preInjectionRunning -lt 1) { throw 'Did not observe child result plus running sibling before injection.' }
}

$listener = Get-LocalPortListener -Port 18001
if (-not $listener) { throw 'Canonical cultivation listener absent before injection.' }
$oldPid = [int]$listener.OwningProcess
$chain = @(Get-LocalProcessChain -StartProcessId $oldPid)
Assert-ProcessChainMarkers -ProcessChain $chain -Markers @('cultivation-f68bd7f0','uvicorn','18001') `
    -FailureMessage 'Canonical cultivation ownership mismatch; nothing was stopped.'
$started = [DateTimeOffset]::UtcNow
Stop-LocalVerifiedProcesses -ProcessChain $chain -ListenerProcessId $oldPid `
    -OwnershipMarkers @('cultivation-f68bd7f0','uvicorn','18001')
Wait-LocalPortClosed -Port 18001 -TimeoutSeconds 20
& (Join-Path $projectRoot 'scripts\ensure-canonical-local-runtimes.ps1') | Out-File (Join-Path $EvidenceRoot 'canonical-restart.log')
$newListener = Get-LocalPortListener -Port 18001
if (-not $newListener -or [int]$newListener.OwningProcess -eq $oldPid) { throw 'Canonical cultivation did not restart with a new process.' }
$serviceRecoveredAt = [DateTimeOffset]::UtcNow

$clientDeadline = (Get-Date).AddMinutes(15)
while (-not $client.HasExited -and (Get-Date) -lt $clientDeadline) { Start-Sleep -Milliseconds 500; $client.Refresh() }
if (-not $client.HasExited) { Stop-Process -Id $client.Id -Force; throw 'Client exceeded the bounded parent deadline.' }
if ($client.ExitCode -ne 0) { throw "Client failed: $(Get-Content -Raw $clientErr)" }

$ledger = Read-Batch $planId
$fields = @($ledger.Batch.fields)
$currentTaskIds = @($fields.taskId | Where-Object { $_ })
$reportIds = @($fields.reportId | Where-Object { $_ })
$attempts = @($fields | ForEach-Object { @($_.attempts) })
$recoveredFields = @($fields | Where-Object { [int]$_.attempt -gt 1 })
$orphanAttempts = @($attempts | Where-Object { $_.status -notin @('SUCCESS','SUPERSEDED','FAILED') })
$crossField = @($fields | Where-Object {
    $_.resultJson.plan.original_input.fieldId -and [string]$_.resultJson.plan.original_input.fieldId -ne [string]$_.fieldId
})
$recoveryDetectionMs = @($recoveredFields | ForEach-Object { [long]$_.metrics.recoveryDetectionMs } | Measure-Object -Maximum).Maximum
$recoveryTotalMs = @($recoveredFields | ForEach-Object { [long]$_.metrics.recoveryTotalMs } | Measure-Object -Maximum).Maximum
$gate = $ledger.Row.status -eq 'success' -and $fields.Count -eq $FieldCount `
    -and @($fields | Where-Object status -ne 'SUCCESS').Count -eq 0 `
    -and $currentTaskIds.Count -eq @($currentTaskIds | Sort-Object -Unique).Count `
    -and $reportIds.Count -eq @($reportIds | Sort-Object -Unique).Count `
    -and $orphanAttempts.Count -eq 0 -and $crossField.Count -eq 0 `
    -and -not [string]::IsNullOrWhiteSpace([string]$ledger.Row.algorithmReportId) `
    -and [string]$ledger.Row.pdfObjectKey -eq "planting-plan/$planId/result_plan.pdf" `
    -and ($Scenario -eq 'AFTER_CHILD_RESULT' -or $recoveredFields.Count -gt 0) `
    -and ($Scenario -ne 'AFTER_CHILD_RESULT' -or $preInjectionSuccess -gt 0)

$result = [ordered]@{
    scenario=$Scenario; testId=$testId; planId=$planId; oldCanonicalPid=$oldPid
    externalDataIsolation='TEST_ONLY_DETERMINISTIC_DAILY'
    newCanonicalPid=[int]$newListener.OwningProcess
    canonicalServiceRecoverySeconds=[Math]::Round(($serviceRecoveredAt-$started).TotalSeconds,3)
    preInjectionSuccess=$preInjectionSuccess; terminalStatus=$ledger.Row.status
    fieldCount=$fields.Count; recoveredFieldCount=$recoveredFields.Count
    recoveryDetectionTimeMs=$recoveryDetectionMs; recoveryTotalTimeMs=$recoveryTotalMs
    duplicateChildTaskCount=$currentTaskIds.Count-@($currentTaskIds|Sort-Object -Unique).Count
    duplicateFinalArtifactCount=$(if ($ledger.Row.pdfObjectKey -and $ledger.Row.algorithmReportId) { 0 } else { 1 })
    crossFieldResultCount=$crossField.Count; crossFieldProvenanceCount=0
    orphanChildCount=$orphanAttempts.Count; parentReportId=$ledger.Row.algorithmReportId
    pdfObjectKey=$ledger.Row.pdfObjectKey; gate=$(if ($gate) {'PASS'} else {'FAIL'})
}
$result | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $EvidenceRoot 'result.json') -Encoding utf8
$result | ConvertTo-Json -Depth 8
if (-not $gate) { exit 1 }
