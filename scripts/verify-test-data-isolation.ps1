[CmdletBinding()]
param(
    [string]$EvidenceDir
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
if (-not $EvidenceDir) {
    $EvidenceDir = Join-Path $Root ('.runtime\test-data-isolation\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
}
New-Item -ItemType Directory -Path $EvidenceDir -Force | Out-Null
$runId = 'phase7b-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + ([Guid]::NewGuid().ToString('N').Substring(0, 6))
$evidence = Join-Path $EvidenceDir 'test-data-isolation-self-clean.json'

function Import-DpapiPlaintext([string]$Path) {
    $secure = Import-Clixml -LiteralPath $Path
    if ($secure -isnot [Security.SecureString]) { throw 'Invalid DPAPI secret material.' }
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}

try {
    $env:SMART_RICE_COMMON_QA_PASSWORD = Import-DpapiPlaintext (Join-Path $Root '.runtime\phase2-residual-close\20260823-163012\LOCAL_TEST_ACCOUNT_PASSWORD.dpapi.clixml')
    $env:SMART_RICE_ADMIN_QA_PASSWORD = Import-DpapiPlaintext (Join-Path $Root '.runtime\phase4a-admin-auth-close\20260823-175815\ADMIN_LOCAL_QA_PASSWORD.dpapi.clixml')
    $env:TEST_RUN_ID = $runId
    $env:TEST_ISOLATION_EVIDENCE = $evidence

    & node (Join-Path $PSScriptRoot 'verify-test-data-isolation.mjs') create
    if ($LASTEXITCODE -ne 0) { throw 'Isolation create/visibility verification failed.' }

    & (Join-Path $PSScriptRoot 'cleanup-test-only-data.ps1') -Apply -Scope all -RunId $runId -EvidenceDir $EvidenceDir -Output (Join-Path $EvidenceDir 'self-clean-apply.json')
    if ($LASTEXITCODE -ne 0) { throw 'Scoped TEST_ONLY teardown failed.' }

    & node (Join-Path $PSScriptRoot 'verify-test-data-isolation.mjs') after
    if ($LASTEXITCODE -ne 0) { throw 'Post-clean isolation verification failed.' }

    'TEST_HARNESS_SELF_CLEANUP=PASS'
}
finally {
    Remove-Item Env:SMART_RICE_COMMON_QA_PASSWORD, Env:SMART_RICE_ADMIN_QA_PASSWORD, Env:TEST_RUN_ID, Env:TEST_ISOLATION_EVIDENCE -ErrorAction SilentlyContinue
}
