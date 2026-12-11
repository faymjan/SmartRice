$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'local-secret-store.ps1')

$testRoot = Join-Path $env:LOCALAPPDATA ('SmartRice\secrets-test-' + [guid]::NewGuid().ToString('N'))
$legacyProject = Join-Path $env:LOCALAPPDATA ('SmartRice\legacy-project-test-' + [guid]::NewGuid().ToString('N'))
$priorOverride = [Environment]::GetEnvironmentVariable('SMART_RICE_LOCAL_SECRET_DIR', 'Process')
try {
    [Environment]::SetEnvironmentVariable('SMART_RICE_LOCAL_SECRET_DIR', $testRoot, 'Process')
    $resolved = Get-SmartRiceLocalSecretStore -ProjectRoot $projectRoot -EnsureExists
    if ($resolved -ne [IO.Path]::GetFullPath($testRoot)) { throw 'Override path resolution failed.' }
    $secure = ConvertTo-SecureString 'local-secret-store-test' -AsPlainText -Force
    Save-SmartRiceLocalSecret -ProjectRoot $projectRoot -Alias 'TEST_ALIAS' -FileName 'TEST_ALIAS.dpapi.clixml' -SecureValue $secure | Out-Null
    Import-SmartRiceLocalSecret -ProjectRoot $projectRoot -Alias 'TEST_ALIAS' -FileName 'TEST_ALIAS.dpapi.clixml' | Out-Null
    if (-not $env:TEST_ALIAS) { throw 'Current-user DPAPI verification failed.' }
    Remove-Item Env:TEST_ALIAS -ErrorAction SilentlyContinue
    $legacyDir = Join-Path $legacyProject '.runtime\local-secrets'
    New-Item -ItemType Directory -Force -Path $legacyDir | Out-Null
    $secure | Export-Clixml -LiteralPath (Join-Path $legacyDir 'MIGRATED_ALIAS.dpapi.clixml')
    Import-SmartRiceLocalSecret -ProjectRoot $legacyProject -Alias 'MIGRATED_ALIAS' -FileName 'MIGRATED_ALIAS.dpapi.clixml' | Out-Null
    if (-not (Test-Path -LiteralPath (Join-Path $testRoot 'MIGRATED_ALIAS.dpapi.clixml'))) { throw 'Legacy migration did not populate the durable store.' }
    Remove-Item Env:MIGRATED_ALIAS -ErrorAction SilentlyContinue
    $broadWrite = @((Get-Acl -LiteralPath $testRoot).Access | Where-Object {
        $_.IdentityReference -match 'Everyone|Users' -and $_.FileSystemRights.ToString() -match 'Write|Modify|FullControl'
    })
    if ($broadWrite.Count -ne 0) { throw 'Durable-store ACL grants broad write access.' }
    try { Import-SmartRiceLocalSecret -ProjectRoot $projectRoot -Alias 'MISSING_ALIAS' -FileName 'missing.dpapi.clixml' | Out-Null; throw 'Missing alias did not fail closed.' }
    catch { if ($_.Exception.Message -notmatch '^Required local secret is missing: MISSING_ALIAS$') { throw } }
    'DURABLE_STORE_OVERRIDE=PASS'
    'DPAPI_CURRENT_USER_VERIFY=PASS'
    'LEGACY_MIGRATION=PASS'
    'DURABLE_STORE_ACL=PASS'
    'MISSING_ALIAS_FAIL_CLOSED=PASS'
}
finally {
    [Environment]::SetEnvironmentVariable('SMART_RICE_LOCAL_SECRET_DIR', $priorOverride, 'Process')
    Remove-Item Env:TEST_ALIAS -ErrorAction SilentlyContinue
    Remove-Item Env:MIGRATED_ALIAS -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $testRoot) { [IO.Directory]::Delete('\\?\' + $testRoot, $true) }
    if (Test-Path -LiteralPath $legacyProject) { [IO.Directory]::Delete('\\?\' + $legacyProject, $true) }
}
