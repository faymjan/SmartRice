#Requires -Version 7.0

[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
. (Join-Path $root 'scripts\source-identity-scope.ps1')
. (Join-Path $root 'scripts\runtime-instance-contract.ps1')
Import-Module (Join-Path $root 'scripts\runtime-control-plane.psm1') -Force

function Assert-Contract {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
}

function Write-FixtureFile {
    param([string]$Root, [string]$RelativePath, [string]$Content)
    $path = Join-Path $Root $RelativePath
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $path) | Out-Null
    [IO.File]::WriteAllText($path, $Content, [Text.UTF8Encoding]::new($false))
}

function Restore-Fixture {
    param([string]$Root)
    & git -C $Root restore --staged --worktree .
    if ($LASTEXITCODE -ne 0) { throw 'Fixture restore failed.' }
    & git -C $Root clean -fdq
    if ($LASTEXITCODE -ne 0) { throw 'Fixture clean failed.' }
}

function New-ObjectStorageInspectionFixture {
    param(
        [Parameter(Mandatory = $true)]$Contract,
        [switch]$Legacy,
        [switch]$Running,
        [string]$MountSource = '',
        [hashtable]$LabelOverrides = @{}
    )
    $labels = [ordered]@{}
    foreach ($entry in (Get-RuntimeObjectStorageExpectedLabels -Contract $Contract).GetEnumerator()) {
        if ($Legacy -and $entry.Key -in @(
            'com.smart-rice.runtime-identity-mode', 'com.smart-rice.dirty-fingerprint',
            'com.smart-rice.source-head', 'com.smart-rice.dirty-files-digest', 'com.smart-rice.managed-by'
        )) { continue }
        $labels[$entry.Key] = $entry.Value
    }
    foreach ($entry in $LabelOverrides.GetEnumerator()) { $labels[$entry.Key] = $entry.Value }
    $mount = if ([string]::IsNullOrWhiteSpace($MountSource)) { [string]$Contract.storage_root } else { $MountSource }
    return [pscustomobject]@{
        Name = "/$($Contract.storage_container)"
        State = [pscustomobject]@{ Running = [bool]$Running }
        Config = [pscustomobject]@{ Labels = [pscustomobject]$labels }
        HostConfig = [pscustomobject]@{ PortBindings = [pscustomobject]@{
            '9000/tcp' = @([pscustomobject]@{ HostIp='127.0.0.1'; HostPort=[string]([uri]$Contract.storage_endpoint).Port })
            '9001/tcp' = @([pscustomobject]@{ HostIp='127.0.0.1'; HostPort=[string]([uri]$Contract.storage_console_endpoint).Port })
        } }
        Mounts = @([pscustomobject]@{ Type='bind'; Source=$mount; Destination='/data' })
    }
}

$fixture = Join-Path ([IO.Path]::GetTempPath()) ('smart-rice-dirty-bound-' + [Guid]::NewGuid().ToString('N'))
try {
    New-Item -ItemType Directory -Force -Path $fixture | Out-Null
    Write-FixtureFile $fixture 'server/app/src/main/java/App.java' "class App {}`n"
    Write-FixtureFile $fixture 'server/app/src/test/java/AppTest.java' "class AppTest {}`n"
    Write-FixtureFile $fixture 'web/src/App.vue' "<template />`n"
    Write-FixtureFile $fixture 'rice-algorithms-server/src/main.py' "app = object()`n"
    Write-FixtureFile $fixture 'scripts/start-backend-local-secure.ps1' "# start`n"
    Write-FixtureFile $fixture 'SMART_RICE_START_LOCAL_SECURE.ps1' "# start`n"
    Write-FixtureFile $fixture 'README.md' "docs`n"
    & git -C $fixture init --quiet
    & git -C $fixture config user.email 'qa@example.invalid'
    & git -C $fixture config user.name 'Smart Rice QA'
    & git -C $fixture add .
    & git -C $fixture commit --quiet -m fixture
    if ($LASTEXITCODE -ne 0) { throw 'Fixture initialization failed.' }

    $clean = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $fixture
    Assert-Contract $clean.RuntimeScopeClean 'Clean HEAD identity must pass.'
    Assert-Contract ($clean.DirtyFingerprint -eq 'CLEAN' -and $clean.RelevantEntryCount -eq 0) 'Clean identity fields are invalid.'
    $cleanContract = Get-RuntimeInstanceContract -ProjectRoot $fixture
    Save-RuntimeInstanceContract -Contract $cleanContract | Out-Null
    Assert-Contract (Assert-RuntimeInstanceContract -Contract $cleanContract -ProjectRoot $fixture) 'Clean contract assertion failed.'

    Write-FixtureFile $fixture 'server/app/src/main/java/App.java' "class App { int changed; }`n"
    $dirty = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $fixture
    Assert-Contract (-not $dirty.RuntimeScopeClean -and $dirty.RelevantEntryCount -eq 1) 'Runtime-relevant dirty source was not included.'
    $cleanRejected = $false
    try { Save-RuntimeInstanceContract -Contract (Get-RuntimeInstanceContract -ProjectRoot $fixture) | Out-Null } catch { $cleanRejected = $_.Exception.Message -match 'must be clean' }
    Assert-Contract $cleanRejected 'Default clean identity did not fail closed for dirty source.'
    $productionRejected = $false
    try { Get-RuntimeInstanceContract -ProjectRoot $fixture -RuntimeIdentityMode DIRTY_FINGERPRINT_BOUND -RuntimeMode PRODUCTION | Out-Null } catch { $productionRejected = $_.Exception.Message -match 'QA_ISOLATED' }
    Assert-Contract $productionRejected 'Production accepted dirty fingerprint-bound source.'

    $dirtyContract = Get-RuntimeInstanceContract -ProjectRoot $fixture -RuntimeIdentityMode DIRTY_FINGERPRINT_BOUND
    Save-RuntimeInstanceContract -Contract $dirtyContract | Out-Null
    Assert-Contract (Assert-RuntimeInstanceContract -Contract $dirtyContract -ProjectRoot $fixture) 'Exact dirty fingerprint reuse contract failed.'
    Assert-Contract ($dirtyContract.runtime_dirty_file_count -eq 1 -and $dirtyContract.runtime_dirty_fingerprint -eq $dirty.DirtyFingerprint) 'Dirty manifest fields are incomplete.'

    $currentStorage = Get-RuntimeObjectStorageIdentityAssessment `
        -Inspection (New-ObjectStorageInspectionFixture -Contract $dirtyContract) -Contract $dirtyContract
    Assert-Contract ($currentStorage.IdentityMatch -and -not $currentStorage.LegacyContractDetected) 'Current object-storage identity labels do not match.'
    $stoppedLegacy = Get-RuntimeObjectStorageIdentityAssessment `
        -Inspection (New-ObjectStorageInspectionFixture -Contract $dirtyContract -Legacy) -Contract $dirtyContract
    Assert-Contract ($stoppedLegacy.LegacyContractDetected -and $stoppedLegacy.UpgradeEligible -and $stoppedLegacy.UpgradeReason -eq 'STOPPED_LEGACY_OWNERSHIP_EXACT') 'Stopped exact legacy container was not eligible for controlled upgrade.'
    $runningLegacy = Get-RuntimeObjectStorageIdentityAssessment `
        -Inspection (New-ObjectStorageInspectionFixture -Contract $dirtyContract -Legacy -Running) -Contract $dirtyContract
    Assert-Contract ($runningLegacy.LegacyContractDetected -and -not $runningLegacy.UpgradeEligible -and $runningLegacy.UpgradeReason -eq 'LEGACY_RUNNING_AUTO_UPGRADE_FORBIDDEN') 'Running legacy container did not fail closed.'
    $wrongNamespace = Get-RuntimeObjectStorageIdentityAssessment `
        -Inspection (New-ObjectStorageInspectionFixture -Contract $dirtyContract -Legacy -LabelOverrides @{'com.smart-rice.storage-namespace'='qa/wrong'}) -Contract $dirtyContract
    Assert-Contract (-not $wrongNamespace.UpgradeEligible -and $wrongNamespace.FirstDivergence -eq 'object_storage.namespace') 'Legacy namespace mismatch did not fail closed.'
    $wrongMount = Get-RuntimeObjectStorageIdentityAssessment `
        -Inspection (New-ObjectStorageInspectionFixture -Contract $dirtyContract -Legacy -MountSource (Join-Path $fixture '.runtime\other-storage')) -Contract $dirtyContract
    Assert-Contract (-not $wrongMount.UpgradeEligible -and $wrongMount.FirstDivergence -eq 'object_storage.ownership') 'Legacy data mount mismatch did not fail closed.'
    $partialV2 = New-ObjectStorageInspectionFixture -Contract $dirtyContract -Legacy -LabelOverrides @{'com.smart-rice.runtime-identity-mode'='DIRTY_FINGERPRINT_BOUND'}
    $partialV2Assessment = Get-RuntimeObjectStorageIdentityAssessment -Inspection $partialV2 -Contract $dirtyContract
    Assert-Contract (-not $partialV2Assessment.LegacyContractDetected -and -not $partialV2Assessment.UpgradeEligible -and $partialV2Assessment.UpgradeReason -eq 'PARTIAL_V2_IDENTITY_LABELS') 'Partial V2 labels were treated as an upgradeable legacy contract.'

    $storageEvidenceRoot = [string]$dirtyContract.storage_root
    Write-FixtureFile $storageEvidenceRoot 'bucket/object-a.bin' 'preserve-me'
    Write-FixtureFile $storageEvidenceRoot 'bucket/nested/object-b.bin' 'preserve-me-too'
    $evidenceBefore = Get-RuntimeObjectStorageDataEvidence -DataRoot $storageEvidenceRoot
    $evidenceAfter = Get-RuntimeObjectStorageDataEvidence -DataRoot $storageEvidenceRoot
    Assert-Contract (Test-RuntimeObjectStorageDataEvidenceMatch -Before $evidenceBefore -After $evidenceAfter) 'Unchanged legacy object data did not preserve its evidence.'
    Write-FixtureFile $storageEvidenceRoot 'bucket/nested/object-b.bin' 'changed'
    $evidenceChanged = Get-RuntimeObjectStorageDataEvidence -DataRoot $storageEvidenceRoot
    Assert-Contract (-not (Test-RuntimeObjectStorageDataEvidenceMatch -Before $evidenceBefore -After $evidenceChanged)) 'Changed legacy object data was not detected.'

    $originalDigest = $dirtyContract.runtime_dirty_files_digest
    $originalFingerprint = $dirtyContract.runtime_dirty_fingerprint
    Write-FixtureFile $fixture 'server/app/src/main/java/App.java' "class App { int drifted; }`n"
    $contentDrift = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $fixture
    Assert-Contract ($contentDrift.DirtyFilesDigest -eq $originalDigest -and $contentDrift.DirtyFingerprint -ne $originalFingerprint) 'Content drift was not isolated from file-set drift.'
    $contentRejected = $false
    try { Assert-RuntimeInstanceContract -Contract $dirtyContract -ProjectRoot $fixture | Out-Null } catch { $contentRejected = $_.Exception.Message -match 'runtime_dirty_fingerprint' }
    Assert-Contract $contentRejected 'Dirty content drift was accepted.'
    $driftStatus = Get-RuntimeControlPlaneStatus -ProjectRoot $fixture -BackendPort 29980 -FrontendPort 29981 -AdapterPort 29982 -ObjectStoragePort 29983 -GeoServerPort 29985
    Assert-Contract ($driftStatus.first_divergence -eq 'source.runtime_dirty_fingerprint') 'Doctor first divergence for content drift is incorrect.'
    foreach ($field in @('runtime_identity_mode','source_head','runtime_scope_clean','runtime_dirty_fingerprint','runtime_dirty_file_count','source_identity_match')) {
        Assert-Contract ($driftStatus.PSObject.Properties.Name -contains $field) "Status field is missing: $field"
    }

    Write-FixtureFile $fixture 'web/src/NewRuntime.vue' "<template>new</template>`n"
    $added = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $fixture
    Assert-Contract ($added.DirtyFilesDigest -ne $originalDigest -and $added.RelevantEntryCount -eq 2) 'Added runtime file did not change the file set.'
    $addedStatus = Get-RuntimeControlPlaneStatus -ProjectRoot $fixture -BackendPort 29980 -FrontendPort 29981 -AdapterPort 29982 -ObjectStoragePort 29983 -GeoServerPort 29985
    Assert-Contract ($addedStatus.first_divergence -eq 'source.runtime_dirty_file_set') 'Added file divergence is incorrect.'

    Restore-Fixture $fixture
    Remove-Item -LiteralPath (Join-Path $fixture 'web/src/App.vue')
    $deleted = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $fixture
    Assert-Contract ($deleted.Entries[0].ContentHash -eq 'DELETED') 'Deleted runtime file marker is missing.'
    Restore-Fixture $fixture

    & git -C $fixture mv 'web/src/App.vue' 'web/src/Renamed.vue'
    $renamed = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $fixture
    Assert-Contract ($renamed.Entries[0].ChangeType -like 'RENAMED:*' -and $renamed.Entries[0].OriginalRelativePath -eq 'web/src/App.vue') 'Rename identity is incomplete.'
    Restore-Fixture $fixture

    Write-FixtureFile $fixture 'server/app/src/test/java/AppTest.java' "class AppTest { int changed; }`n"
    Write-FixtureFile $fixture 'HUMAN_VISUAL_MANUAL_RUNBOOK.md' "report changed`n"
    $excluded = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $fixture
    Assert-Contract ($excluded.RelevantEntryCount -eq 0 -and $excluded.GlobalDirty) 'Test/report-only dirty files were not excluded.'
    Restore-Fixture $fixture

    Write-FixtureFile $fixture 'web/public/paddy-condition/2025/yield.jpg' 'authoritative-preview'
    $untracked = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $fixture
    Assert-Contract ($untracked.RelevantEntryCount -eq 1 -and $untracked.Entries[0].ChangeType -eq 'UNTRACKED') 'Untracked runtime asset was not included.'

    $scopeText = Get-Content -Raw -LiteralPath (Join-Path $root 'scripts\source-identity-scope.ps1')
    Assert-Contract ($scopeText -match 'cannot be hashed' -and $scopeText -match 'cannot be read as a file') 'Unknown or unhashable runtime inputs do not fail closed.'
    $ensureText = Get-Content -Raw -LiteralPath (Join-Path $root 'scripts\ensure-local-infrastructure.ps1')
    $stopText = Get-Content -Raw -LiteralPath (Join-Path $root 'scripts\stop-local-infrastructure.ps1')
    $contractText = Get-Content -Raw -LiteralPath (Join-Path $root 'scripts\runtime-instance-contract.ps1')
    foreach ($label in @('com.smart-rice.runtime-identity-mode','com.smart-rice.dirty-fingerprint','com.smart-rice.source-head','com.smart-rice.dirty-files-digest','com.smart-rice.managed-by','com.smart-rice.ownership')) {
        Assert-Contract $contractText.Contains($label) "Object-storage identity label is incomplete: $label"
    }
    Assert-Contract ($ensureText.Contains('Get-RuntimeObjectStorageIdentityAssessment') -and $stopText.Contains('Get-RuntimeObjectStorageIdentityAssessment')) 'Object-storage lifecycle paths do not share the strict identity assessment.'
    foreach ($marker in @('LEGACY_CONTRACT_DETECTED','UPGRADE_ELIGIBLE','DATA_ROOT_SAME','BUCKET_SAME','LEGACY_OBJECT_DATA_PRESERVED')) {
        Assert-Contract $ensureText.Contains($marker) "Legacy upgrade evidence marker is missing: $marker"
    }
    Assert-Contract ($stopText -match 'REDIS_6379=REUSED_SHARED_NOT_STOPPED' -and $stopText -match 'POSTGRES_5432=REUSED_SHARED_NOT_STOPPED') 'Shared PostgreSQL/Redis preservation regressed.'

    Write-Host 'DIRTY_BOUND_IDENTITY_GATE=PASS'
    Write-Host 'PRODUCTION_DIRTY_FAIL_CLOSED=PASS'
    Write-Host 'QA_DIRTY_FINGERPRINT_BOUND=PASS'
    Write-Host 'DIRTY_DRIFT_DETECTION=PASS'
    Write-Host 'TEST_REPORT_EXCLUSION=PASS'
    Write-Host 'OBJECT_STORAGE_DIRTY_IDENTITY_BINDING=PASS'
    Write-Host 'LEGACY_V1_UPGRADE_GATE=PASS'
    Write-Host 'LEGACY_OBJECT_DATA_PRESERVATION_GATE=PASS'
    Write-Host 'SHARED_SERVICE_PRESERVATION_GATE=PASS'
}
finally {
    if (Test-Path -LiteralPath $fixture) { Remove-Item -LiteralPath $fixture -Recurse -Force }
}
