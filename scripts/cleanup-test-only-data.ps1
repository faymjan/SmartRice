[CmdletBinding()]
param(
    [switch]$Apply,
    [ValidateSet('db', 'redis', 'minio', 'geoserver', 'all')]
    [string]$Scope = 'all',
    [string]$Phase,
    [string]$RunId,
    [string]$EvidenceDir,
    [string]$Output
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'local-secret-store.ps1')
$Python = Join-Path $Root 'rice-algorithms-server\.venv\Scripts\python.exe'

$secretMap = [ordered]@{
    SMART_RICE_DB_ADMIN_PASSWORD = 'SMART_RICE_DB_ADMIN_PASSWORD.dpapi.clixml'
    GEOSERVER_LOCAL_PASSWORD = 'GEOSERVER_LOCAL_PASSWORD.dpapi.clixml'
    # Keep every LOCAL MinIO caller on the same DPAPI credential authority.
    SMART_RICE_MINIO_ACCESS_KEY = 'RGB_S3_ACCESS_KEY.dpapi.clixml'
    SMART_RICE_MINIO_SECRET_KEY = 'RGB_S3_SECRET_KEY.dpapi.clixml'
    RGB_S3_ACCESS_KEY = 'RGB_S3_ACCESS_KEY.dpapi.clixml'
    RGB_S3_SECRET_KEY = 'RGB_S3_SECRET_KEY.dpapi.clixml'
    LEGACY_MINIO_SCRIPT_ACCESS_KEY = 'LEGACY_MINIO_SCRIPT_ACCESS_KEY.dpapi.clixml'
    LEGACY_MINIO_SCRIPT_SECRET_KEY = 'LEGACY_MINIO_SCRIPT_SECRET_KEY.dpapi.clixml'
}
$allocated = [System.Collections.Generic.List[System.IntPtr]]::new()
try {
    foreach ($entry in $secretMap.GetEnumerator()) {
        Import-SmartRiceLocalSecret -ProjectRoot $Root -Alias $entry.Key -FileName $entry.Value | Out-Null
    }

    $arguments = @((Join-Path $PSScriptRoot 'cleanup-test-only-data.py'), '--scope', $Scope)
    if ($Apply) { $arguments += '--apply' }
    if ($Phase) { $arguments += @('--phase', $Phase) }
    if ($RunId) { $arguments += @('--run-id', $RunId) }
    if ($EvidenceDir) { $arguments += @('--evidence-dir', $EvidenceDir) }
    if ($Output) { $arguments += @('--output', $Output) }
    & $Python @arguments
    exit $LASTEXITCODE
}
finally {
    foreach ($key in $secretMap.Keys) { Remove-Item "Env:$key" -ErrorAction SilentlyContinue }
    foreach ($ptr in $allocated) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}
