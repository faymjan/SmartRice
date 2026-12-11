#Requires -Version 7.0

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ProjectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
. (Join-Path $ProjectRoot 'scripts\source-identity-scope.ps1')

$backendLauncher = Get-Content -LiteralPath (Join-Path $ProjectRoot 'SMART_RICE_START_LOCAL_SECURE.ps1') -Raw
$adapterLauncher = Get-Content -LiteralPath (Join-Path $ProjectRoot 'scripts\start-adapter-local-secure.ps1') -Raw
$adapterEnsure = Get-Content -LiteralPath (Join-Path $ProjectRoot 'scripts\ensure-adapter-local.ps1') -Raw
$backendWait = Get-Content -LiteralPath (Join-Path $ProjectRoot 'scripts\wait-backend-local-ready.ps1') -Raw
$adapterProbe = Get-Content -LiteralPath (Join-Path $ProjectRoot 'scripts\adapter-health-probe.ps1') -Raw
if ($backendLauncher -notmatch 'Get-SmartRiceGitDirtyState.+-Component Backend' -or
    $adapterLauncher -notmatch 'Get-SmartRiceGitDirtyState.+-Component Adapter' -or
    $adapterEnsure -notmatch 'Get-SmartRiceGitDirtyState.+-Component Adapter' -or
    $backendWait -notmatch 'Get-SmartRiceGitDirtyState.+-Component Backend' -or
    $adapterProbe -notmatch '/system/identity' -or
    $backendLauncher -match "relative -notin @\('README\.md'") {
    throw 'Formal launchers do not enforce component-scoped source identity.'
}

function Assert-Equal {
    param($Expected, $Actual, [string]$Name)
    if ($Expected -ne $Actual) {
        throw "$Name expected=[$Expected] actual=[$Actual]"
    }
}

function Write-FixtureFile {
    param([string]$Root, [string]$RelativePath, [string]$Content)
    $path = Join-Path $Root $RelativePath
    $parent = Split-Path -Parent $path
    if ($parent) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
    [IO.File]::WriteAllText($path, $Content, [Text.UTF8Encoding]::new($false))
}

function Restore-Fixture {
    param([string]$Root)
    & git -C $Root restore --worktree --staged .
    if ($LASTEXITCODE -ne 0) { throw 'Fixture restore failed.' }
}

$fixtureRoot = Join-Path ([IO.Path]::GetTempPath()) ('smart-rice-source-scope-' + [Guid]::NewGuid().ToString('N'))
$resolvedTempRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\') + '\'
$resolvedFixture = [IO.Path]::GetFullPath($fixtureRoot)
if (-not $resolvedFixture.StartsWith($resolvedTempRoot, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Fixture path escaped the operating-system temp directory.'
}

try {
    New-Item -ItemType Directory -Force -Path $resolvedFixture | Out-Null
    $fixtures = @{
        'README.md' = "operator docs`n"
        'web/src/Layout/screen-layout/ScreenHeader.vue' = "<header />`n"
        'server/smart-rice-server/src/main/java/App.java' = "class App {}`n"
        'rice-algorithms-server/src/main.py' = "app = object()`n"
        'rice-algorithms-server/config/canonical-runtime-pins.json' = "{}`n"
        'SMART_RICE_START_LOCAL_SECURE.ps1' = "# launcher`n"
        'scripts/source-identity-scope.ps1' = "# helper`n"
        'scripts/adapter-local-runtime-contract.psd1' = "@{}`n"
    }
    foreach ($item in $fixtures.GetEnumerator()) {
        Write-FixtureFile -Root $resolvedFixture -RelativePath $item.Key -Content $item.Value
    }
    & git -C $resolvedFixture init --quiet
    & git -C $resolvedFixture config user.email 'qa@example.invalid'
    & git -C $resolvedFixture config user.name 'Smart Rice QA'
    & git -C $resolvedFixture add .
    & git -C $resolvedFixture commit --quiet -m 'fixture'
    if ($LASTEXITCODE -ne 0) { throw 'Fixture Git initialization failed.' }

    Write-FixtureFile -Root $resolvedFixture -RelativePath 'README.md' -Content "operator docs changed`n"
    $backend = Get-SmartRiceGitDirtyState -ProjectRoot $resolvedFixture -Component Backend
    $adapter = Get-SmartRiceGitDirtyState -ProjectRoot $resolvedFixture -Component Adapter
    Assert-Equal $true $backend.GlobalDirty 'README global dirty'
    Assert-Equal $false $backend.RelevantDirty 'README Backend unrelated'
    Assert-Equal $false $adapter.RelevantDirty 'README Adapter unrelated'
    Restore-Fixture -Root $resolvedFixture

    Write-FixtureFile -Root $resolvedFixture -RelativePath 'web/src/Layout/screen-layout/ScreenHeader.vue' -Content "<header>dirty</header>`n"
    $backend = Get-SmartRiceGitDirtyState -ProjectRoot $resolvedFixture -Component Backend
    $adapter = Get-SmartRiceGitDirtyState -ProjectRoot $resolvedFixture -Component Adapter
    Assert-Equal $true $backend.GlobalDirty 'ScreenHeader global dirty'
    Assert-Equal $false $backend.RelevantDirty 'ScreenHeader Backend unrelated'
    Assert-Equal $false $adapter.RelevantDirty 'ScreenHeader Adapter unrelated'
    Restore-Fixture -Root $resolvedFixture

    Write-FixtureFile -Root $resolvedFixture -RelativePath 'server/smart-rice-server/src/main/java/App.java' -Content "class App { int dirty; }`n"
    Assert-Equal $true (Get-SmartRiceGitDirtyState -ProjectRoot $resolvedFixture -Component Backend).RelevantDirty 'Backend source dirty'
    Assert-Equal $false (Get-SmartRiceGitDirtyState -ProjectRoot $resolvedFixture -Component Adapter).RelevantDirty 'Backend source outside Adapter'
    Restore-Fixture -Root $resolvedFixture

    Write-FixtureFile -Root $resolvedFixture -RelativePath 'rice-algorithms-server/src/main.py' -Content "app = 'dirty'`n"
    Assert-Equal $true (Get-SmartRiceGitDirtyState -ProjectRoot $resolvedFixture -Component Adapter).RelevantDirty 'Adapter source dirty'
    Restore-Fixture -Root $resolvedFixture

    Write-FixtureFile -Root $resolvedFixture -RelativePath 'rice-algorithms-server/config/canonical-runtime-pins.json' -Content "{`"dirty`":true}`n"
    Assert-Equal $true (Get-SmartRiceGitDirtyState -ProjectRoot $resolvedFixture -Component Adapter).RelevantDirty 'Runtime pin dirty'
    Restore-Fixture -Root $resolvedFixture

    Write-Host 'POST_MERGE_ROOT_DIRTY_IDENTITY_SIMULATION=PASS'
    Write-Host 'UNRELATED_DIRTY_ACCEPTED=PASS'
    Write-Host 'BACKEND_RELEVANT_DIRTY_FAIL_CLOSED=PASS'
    Write-Host 'ADAPTER_RELEVANT_DIRTY_FAIL_CLOSED=PASS'
    Write-Host 'RUNTIME_CONTRACT_DIRTY_FAIL_CLOSED=PASS'
}
finally {
    if (Test-Path -LiteralPath $resolvedFixture) {
        Remove-Item -LiteralPath $resolvedFixture -Recurse -Force
    }
}
