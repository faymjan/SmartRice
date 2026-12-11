[CmdletBinding()]
param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$Database = 'smart-rice-cultivation-management-cloud-service-platform',
    [string]$DatabaseHost = '127.0.0.1',
    [int]$DatabasePort = 5432,
    [string]$DatabaseUser = 'postgres',
    [string]$PsqlPath
)

$ErrorActionPreference = 'Stop'
. (Join-Path $ProjectRoot 'scripts\local-secret-store.ps1')

if (-not $PsqlPath) {
    $command = Get-Command psql -ErrorAction SilentlyContinue
    if ($command) { $PsqlPath = $command.Source }
}
if (-not $PsqlPath -or -not (Test-Path -LiteralPath $PsqlPath)) {
    throw 'psql is required; pass -PsqlPath explicitly.'
}

$manifestPath = Join-Path $ProjectRoot 'server\SQL\migrations.json'
$manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath $manifestPath | ConvertFrom-Json
$credentialAlias = if ($DatabaseUser -eq 'smart_rice_app') { 'SMART_RICE_DB_PASSWORD' } else { 'SMART_RICE_DB_ADMIN_PASSWORD' }
$credentialFile = "$credentialAlias.dpapi.clixml"
Import-SmartRiceLocalSecret -ProjectRoot $ProjectRoot -Alias $credentialAlias `
    -FileName $credentialFile -Required $true | Out-Null
$env:PGPASSWORD = [Environment]::GetEnvironmentVariable($credentialAlias, 'Process')

function Invoke-Psql([string[]]$Arguments) {
    & $PsqlPath -X -v ON_ERROR_STOP=1 -h $DatabaseHost -p $DatabasePort -U $DatabaseUser -d $Database @Arguments
    if ($LASTEXITCODE -ne 0) { throw "psql failed with exit code $LASTEXITCODE" }
}

try {
    Invoke-Psql @('-q', '-c', @'
CREATE TABLE IF NOT EXISTS public.smart_rice_schema_migration (
  migration_id varchar(128) PRIMARY KEY,
  sha256 char(64) NOT NULL,
  applied_at timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP
)
'@)

    foreach ($entry in $manifest.migrations) {
        $id = [string]$entry.id
        if ($id -notmatch '^[a-zA-Z0-9_\-]+$') { throw "Invalid migration id: $id" }
        $file = [IO.Path]::GetFullPath((Join-Path $ProjectRoot ([string]$entry.path)))
        if (-not $file.StartsWith([IO.Path]::GetFullPath((Join-Path $ProjectRoot 'server\SQL')), [StringComparison]::OrdinalIgnoreCase)) {
            throw "Migration path escapes server/SQL: $id"
        }
        if (-not (Test-Path -LiteralPath $file)) { throw "Migration file missing: $id" }
        $sha = (Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash.ToLowerInvariant()
        $installedOutput = & $PsqlPath -X -At -h $DatabaseHost -p $DatabasePort -U $DatabaseUser -d $Database `
            -c "SELECT sha256 FROM public.smart_rice_schema_migration WHERE migration_id='$id'"
        if ($LASTEXITCODE -ne 0) { throw "Unable to inspect migration ledger: $id" }
        $installed = if ($null -eq $installedOutput) { '' } else { ([string]$installedOutput).Trim() }
        if ($installed) {
            if ($installed -ne $sha) { throw "Applied migration checksum mismatch: $id" }
            continue
        }
        Invoke-Psql @('-q', '-f', $file)
        Invoke-Psql @('-q', '-c', "INSERT INTO public.smart_rice_schema_migration(migration_id,sha256) VALUES ('$id','$sha')")
    }
}
finally {
    $env:PGPASSWORD = $null
    [Environment]::SetEnvironmentVariable($credentialAlias, $null, 'Process')
}
