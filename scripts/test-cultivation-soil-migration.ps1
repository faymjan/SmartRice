[CmdletBinding()]
param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$DatabaseHost = '127.0.0.1',
    [int]$DatabasePort = 5432,
    [string]$DatabaseUser = 'postgres',
    [string]$PsqlPath,
    [string]$RunId = (Get-Date -Format 'yyyyMMddHHmmss')
)

$ErrorActionPreference = 'Stop'
if ($RunId -notmatch '^[0-9]{14}$') { throw 'RunId must contain exactly 14 digits.' }
$database = "smart_rice_migration_test_$RunId"
if ($database -notmatch '^smart_rice_migration_test_[0-9]{14}$') { throw 'Unsafe migration test database name.' }
$migrationManifest = Get-Content -Raw -Encoding UTF8 -LiteralPath `
    (Join-Path $ProjectRoot 'server\SQL\migrations.json') | ConvertFrom-Json
$expectedMigrationCount = [string]@($migrationManifest.migrations).Count

. (Join-Path $ProjectRoot 'scripts\local-secret-store.ps1')
if (-not $PsqlPath) {
    $command = Get-Command psql -ErrorAction SilentlyContinue
    if ($command) { $PsqlPath = $command.Source }
}
if (-not $PsqlPath -or -not (Test-Path -LiteralPath $PsqlPath)) {
    throw 'psql is required; pass -PsqlPath explicitly.'
}

function Set-DatabaseSecret {
    Import-SmartRiceLocalSecret -ProjectRoot $ProjectRoot -Alias 'SMART_RICE_DB_ADMIN_PASSWORD' `
        -FileName 'SMART_RICE_DB_ADMIN_PASSWORD.dpapi.clixml' -Required $true | Out-Null
    $env:PGPASSWORD = $env:SMART_RICE_DB_ADMIN_PASSWORD
}

Set-DatabaseSecret

function Invoke-Psql([string]$TargetDatabase, [string[]]$Arguments) {
    & $PsqlPath -X -v ON_ERROR_STOP=1 -h $DatabaseHost -p $DatabasePort `
        -U $DatabaseUser -d $TargetDatabase @Arguments
    if ($LASTEXITCODE -ne 0) { throw "psql failed with exit code $LASTEXITCODE" }
}

function Assert-Scalar([string]$Sql, [string]$Expected, [string]$Label) {
    $actual = (& $PsqlPath -X -At -v ON_ERROR_STOP=1 -h $DatabaseHost -p $DatabasePort `
        -U $DatabaseUser -d $database -c $Sql).Trim()
    if ($LASTEXITCODE -ne 0 -or $actual -ne $Expected) {
        throw "$Label failed (expected $Expected, received $actual)."
    }
}

function Assert-Rejected([string]$Sql, [string]$Label) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $PsqlPath -X -q -v ON_ERROR_STOP=1 -h $DatabaseHost -p $DatabasePort `
            -U $DatabaseUser -d $database -c $Sql 2>$null
        if ($LASTEXITCODE -eq 0) { throw "$Label was unexpectedly accepted." }
    }
    finally {
        $ErrorActionPreference = $previous
    }
}

try {
    Invoke-Psql 'postgres' @('-q', '-c', "CREATE DATABASE $database")
    Invoke-Psql $database @('-q', '-c', @'
CREATE TABLE public.busi_farm (
  id bigint PRIMARY KEY, farm_code varchar(64), farm_name varchar(128),
  location_name varchar(255), test_only boolean NOT NULL DEFAULT false,
  update_time timestamp(6), update_by varchar(128)
);
CREATE TABLE public.tb_soil_field (
  id bigint PRIMARY KEY, farm_id bigint, name varchar(128),
  update_time timestamp(6), update_by varchar(128)
);
CREATE TABLE public.tb_soil_nutrient (
  id bigint PRIMARY KEY, raw_no bigint, admin_code_no varchar(32),
  longitude numeric(12,7), latitude numeric(12,7), create_time timestamp(6)
);
CREATE TABLE public.tb_planting_plan_field (
  id bigint PRIMARY KEY, plan_id bigint NOT NULL, field_id bigint NOT NULL
);
INSERT INTO public.busi_farm(id,farm_code,farm_name,location_name)
VALUES (
  1,'GUANGMING_CHONGMING',
  convert_from(decode('e58589e6988ee5869ce59cba','hex'),'UTF8'),
  convert_from(decode('e4b88ae6b5b7e5b882e5b487e6988ee58cba','hex'),'UTF8')
),(
  2,'OTHER',
  convert_from(decode('e585b6e4bb96e5869ce59cba','hex'),'UTF8'),
  convert_from(decode('e585b6e4bb96e58cba','hex'),'UTF8')
);
INSERT INTO public.tb_soil_field(id,farm_id,name)
VALUES (
  10,1,convert_from(decode('e58589e6988ee58cba2d303031','hex'),'UTF8')
),(
  20,2,convert_from(decode('e58589e6988ee58cba2de5a496e983a8e59088e6b395e5908de7a7b0','hex'),'UTF8')
);
INSERT INTO public.tb_soil_nutrient(id,raw_no,longitude,latitude,create_time)
VALUES (100,100,121.1,31.1,CURRENT_TIMESTAMP),(101,101,121.2,31.2,CURRENT_TIMESTAMP);
INSERT INTO public.tb_planting_plan_field(id,plan_id,field_id) VALUES (1000,5000,10);
'@)

    & (Join-Path $ProjectRoot 'scripts\apply-smart-rice-migrations.ps1') `
        -ProjectRoot $ProjectRoot -Database $database -DatabaseHost $DatabaseHost `
        -DatabasePort $DatabasePort -DatabaseUser $DatabaseUser -PsqlPath $PsqlPath
    if ($LASTEXITCODE -ne 0) { throw 'Fresh database migration failed.' }
    Set-DatabaseSecret

    Assert-Scalar "SELECT count(*) FROM public.sampling_point_migration_audit WHERE confidence='UNBOUND'" '2' 'truthful legacy audit'
    Assert-Scalar "SELECT count(*) FROM public.sampling_point_migration_audit WHERE confidence<>'UNBOUND'" '0' 'guessed legacy binding count'
    Assert-Scalar "SELECT count(*) FROM pg_constraint WHERE conname IN ('fk_sampling_dataset_field_farm','fk_soil_nutrient_dataset_field','ck_soil_nutrient_binding_complete','fk_planting_plan_field_sampling_dataset') AND convalidated" '4' 'validated constraints'
    Assert-Scalar "SELECT count(*) FROM public.busi_farm WHERE id=1 AND farm_name=convert_from(decode('e995bfe6b19fe5869ce59cba','hex'),'UTF8') AND location_name=convert_from(decode('e4b88ae6b5b7e5b882e5b487e6988ee58cba','hex'),'UTF8')" '1' 'primary farm display rename'
    Assert-Scalar "SELECT count(*) FROM public.tb_soil_field WHERE id=10 AND name=convert_from(decode('e5b487e6988ee58cba2d303031','hex'),'UTF8')" '1' 'primary farm field display rename'
    Assert-Scalar "SELECT count(*) FROM public.tb_soil_field WHERE id=20 AND name=convert_from(decode('e58589e6988ee58cba2de5a496e983a8e59088e6b395e5908de7a7b0','hex'),'UTF8')" '1' 'unrelated district copy preservation'

    Invoke-Psql $database @('-q', '-c', @'
INSERT INTO public.sampling_datasets
  (id,farm_id,field_id,dataset_name,sampling_date,source_type,source_reference,
   provenance,dataset_checksum,point_count,status,validation_status)
VALUES (200,1,10,'verified fixture',DATE '2026-09-08','AUTHORITATIVE_IMPORT',
        'migration-test','{"fixture":true}','aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
        1,'ACTIVE','VALID');
INSERT INTO public.tb_soil_nutrient
  (id,raw_no,longitude,latitude,create_time,sampling_dataset_id,field_id,binding_status)
VALUES (102,102,121.3,31.3,CURRENT_TIMESTAMP,200,10,'BOUND');
INSERT INTO public.soil_field_sampling_binding
  (id,farm_id,field_id,sampling_dataset_id,status,provenance_type,provenance_reference)
VALUES (300,1,10,200,'ACTIVE','AUTHORITATIVE_IMPORT','migration-test');
UPDATE public.tb_planting_plan_field SET sampling_dataset_id=200 WHERE id=1000;
'@)

    Assert-Rejected "INSERT INTO public.sampling_datasets (id,farm_id,field_id,dataset_name,sampling_date,source_type,provenance,dataset_checksum,point_count,status,validation_status) VALUES (201,2,10,'cross farm',DATE '2026-09-08','AUTHORITATIVE_IMPORT','{}','bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb',1,'ACTIVE','VALID')" 'cross-farm dataset constraint'
    Assert-Rejected "INSERT INTO public.soil_field_sampling_binding (id,farm_id,field_id,sampling_dataset_id,status,provenance_type,provenance_reference) VALUES (301,1,10,200,'ACTIVE','EXPLICIT_USER','duplicate')" 'duplicate active binding constraint'
    Assert-Rejected "INSERT INTO public.soil_field_sampling_binding (id,farm_id,field_id,sampling_dataset_id,status,provenance_type,provenance_reference) VALUES (302,1,10,999,'ACTIVE','EXPLICIT_USER','dangling')" 'dangling dataset constraint'

    & (Join-Path $ProjectRoot 'scripts\apply-smart-rice-migrations.ps1') `
        -ProjectRoot $ProjectRoot -Database $database -DatabaseHost $DatabaseHost `
        -DatabasePort $DatabasePort -DatabaseUser $DatabaseUser -PsqlPath $PsqlPath
    if ($LASTEXITCODE -ne 0) { throw 'Idempotent migration replay failed.' }
    Set-DatabaseSecret
    Assert-Scalar 'SELECT count(*) FROM public.smart_rice_schema_migration' $expectedMigrationCount 'migration ledger'
    Write-Output 'MIGRATION_FRESH_DB_PASS=YES'
    Write-Output 'MIGRATION_CONSTRAINT_GATE=PASS'
    Write-Output 'MIGRATION_GUESSED_BINDING_COUNT=0'
}
finally {
    if ($database -match '^smart_rice_migration_test_[0-9]{14}$') {
        Set-DatabaseSecret
        & $PsqlPath -X -q -v ON_ERROR_STOP=1 -h $DatabaseHost -p $DatabasePort `
            -U $DatabaseUser -d postgres -c "DROP DATABASE IF EXISTS $database WITH (FORCE)" 2>$null
    }
    $env:PGPASSWORD = $null
    $env:SMART_RICE_DB_ADMIN_PASSWORD = $null
}
