#Requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$EvidenceDir,
    [string]$RuntimeRoot,
    [ValidateRange(1024,65535)][int]$Port = 18080,
    [string]$Python = 'python',
    [string]$Java = 'java'
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$project = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
if (-not $RuntimeRoot) { $RuntimeRoot = Join-Path $project '.runtime\geoserver\2.28.5' }
$runtime = [IO.Path]::GetFullPath($RuntimeRoot)
$source = Join-Path $runtime 'data'
$app = Join-Path $runtime 'app'
$evidence = [IO.Path]::GetFullPath($EvidenceDir)
if ($Port -in @(8080,12653,18088,18001,18255,18256,24255,6379,5432)) { throw 'An isolated restore port is required.' }
if (Test-Path -LiteralPath $evidence) { throw 'Use a previously absent evidence directory.' }
if (-not (Test-Path -LiteralPath (Join-Path $app 'start.jar'))) { throw 'Validated GeoServer application is missing.' }
if (-not (Test-Path -LiteralPath $source -PathType Container)) { throw 'Source data directory is missing.' }
if ($evidence.StartsWith($source + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Evidence cannot be inside source data.' }
function Assert-Quiesced {
    $busy = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object {
        $_.LocalPort -in @(8080,12653,18088,18001,18255,18256,24255,$Port)
    })
    if ($busy.Count) { throw 'Quiesce the business stack and free the isolated port before this drill.' }
    $writers = @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^java(w)?\.exe$' -and $_.CommandLine -and
        ($_.CommandLine.Contains($runtime,[StringComparison]::OrdinalIgnoreCase) -or
         $_.CommandLine.Contains($source,[StringComparison]::OrdinalIgnoreCase))
    })
    if ($writers.Count) { throw 'A source GeoServer process is still running.' }
}
Assert-Quiesced
$javaExe = (Get-Command $Java -ErrorAction Stop).Source
$pythonExe = (Get-Command $Python -ErrorAction Stop).Source
New-Item -ItemType Directory -Path $evidence | Out-Null
# The data-dir archive includes protected security configuration. Keep it local
# and inherit access only for the current owner and SYSTEM.
$acl = Get-Acl -LiteralPath $evidence
$acl.SetAccessRuleProtection($true,$false)
foreach ($rule in @($acl.Access)) { [void]$acl.RemoveAccessRule($rule) }
foreach ($sid in @([Security.Principal.WindowsIdentity]::GetCurrent().User,[Security.Principal.SecurityIdentifier]::new('S-1-5-18'))) {
    $rule = [Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow')
    [void]$acl.AddAccessRule($rule)
}
Set-Acl -LiteralPath $evidence -AclObject $acl
$snapshot = Join-Path $evidence 'snapshot'
$restored = Join-Path $snapshot 'restored-data'
$temp = Join-Path $evidence 'temp'
$timer = [Diagnostics.Stopwatch]::StartNew()
$process = $null
function Get-OwnedRestoreProcesses {
    # Oracle's javapath executable can launch a separate JVM. Match the unique
    # restored-data argument, not just the bootstrap PID.
    @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^java(w)?\.exe$' -and $_.CommandLine -and
        $_.CommandLine.Contains("-DGEOSERVER_DATA_DIR=$restored",[StringComparison]::OrdinalIgnoreCase) -and
        $_.CommandLine.Contains('start.jar',[StringComparison]::OrdinalIgnoreCase)
    })
}
$result = [ordered]@{ schema='smart-rice-wave1-geoserver-dr-v1'; sourceCommit=(& git -C $project rev-parse HEAD).Trim(); startedAtUtc=[DateTimeOffset]::UtcNow.ToString('o'); gate='FAIL'; sourceQuiesced=$true; port=$Port; cleanup='PENDING'; offHostCopyProven=$false; productionImageTopologyProven=$false; rpoPolicy='PENDING_OWNER'; rtoPolicy='PENDING_OWNER' }
try {
    & $pythonExe (Join-Path $project 'deploy\storage-recovery-drill.py') geoserver --source-data-dir $source --evidence-dir $snapshot
    if ($LASTEXITCODE -ne 0) { throw 'GeoServer archive/restore failed.' }
    $backup = Get-Content -Raw -LiteralPath (Join-Path $snapshot 'geoserver-restore-evidence.json') | ConvertFrom-Json
    if ($backup.gate -ne 'PASS' -or $backup.restoreTreeIdentity -ne 'PASS') { throw 'Archive fingerprint gate failed.' }
    $result.fileCount = $backup.fileCount
    $result.archiveSha256 = $backup.archiveSha256
    $result.archiveRestoreSeconds = $backup.durationSeconds
    $result.sourceRestoreFingerprintGate = 'PASS'
    Assert-Quiesced
    New-Item -ItemType Directory -Path $temp | Out-Null
    $arguments = @("`"-Djava.io.tmpdir=$temp`"", "`"-DGEOSERVER_DATA_DIR=$restored`"", "`"-DGEOSERVER_LOG_LOCATION=$(Join-Path $evidence 'geoserver.log')`"", '-jar','start.jar','jetty.http.host=127.0.0.1',"jetty.http.port=$Port")
    $process = Start-Process -FilePath $javaExe -ArgumentList $arguments -WorkingDirectory $app -WindowStyle Hidden -RedirectStandardOutput (Join-Path $evidence 'service.out.log') -RedirectStandardError (Join-Path $evidence 'service.err.log') -PassThru
    $base = "http://127.0.0.1:$Port/geoserver"
    $deadline = [DateTime]::UtcNow.AddSeconds(120)
    $cap = $null
    $capText = ''
    do {
        if ($process.HasExited -and @(Get-OwnedRestoreProcesses).Count -eq 0) { throw 'Isolated GeoServer exited before ready.' }
        try {
            $cap = Invoke-WebRequest "$base/wms?service=WMS&version=1.1.1&request=GetCapabilities" -TimeoutSec 4
            $capText = if ($cap.Content -is [byte[]]) { [Text.Encoding]::UTF8.GetString($cap.Content) } else { [string]$cap.Content }
        } catch { $cap=$null; $capText='' }
        if ($cap -and $cap.StatusCode -eq 200 -and $capText -match 'paddy_condition:SH_GY_TIFF') { break }
        Start-Sleep -Milliseconds 750
    } while ([DateTime]::UtcNow -lt $deadline)
    if (-not $cap -or $cap.StatusCode -ne 200 -or $capText -notmatch 'paddy_condition:SH_GY_TIFF') { throw 'WMS capabilities gate failed.' }
    $owner = Get-NetTCPConnection -State Listen -LocalPort $Port | Select-Object -First 1
    $ownedIds = @(Get-OwnedRestoreProcesses | ForEach-Object { $_.ProcessId })
    if ($owner.OwningProcess -notin $ownedIds -or $owner.LocalAddress -ne '127.0.0.1') { throw 'Isolated listener ownership/bind mismatch.' }
    $asset = (Get-Content -Raw (Join-Path $project 'deploy\paddy\manifest.json') | ConvertFrom-Json).assets | Where-Object layer -eq 'SH_GY_TIFF' | Select-Object -First 1
    $bbox = ($asset.bbox | ForEach-Object { $_.ToString([Globalization.CultureInfo]::InvariantCulture) }) -join ','
    $mapFile = Join-Path $evidence 'representative-map.png'
    $map = Invoke-WebRequest "$base/wms?service=WMS&version=1.1.1&request=GetMap&layers=paddy_condition:SH_GY_TIFF&styles=&srs=EPSG:4326&bbox=$bbox&width=256&height=256&format=image/png&transparent=true" -TimeoutSec 30 -OutFile $mapFile -PassThru
    $signature = [Convert]::ToHexString([IO.File]::ReadAllBytes($mapFile)[0..7])
    if ($map.StatusCode -ne 200 -or $map.Headers['Content-Type'] -notmatch 'image/png' -or $signature -ne '89504E470D0A1A0A') { throw 'Representative PNG GetMap gate failed.' }
    Add-Type -AssemblyName System.Drawing
    $bitmap = [Drawing.Bitmap]::new($mapFile)
    try {
        if ($bitmap.Width -ne 256 -or $bitmap.Height -ne 256) { throw 'Unexpected decoded map dimensions.' }
        $painted = 0
        for ($y=0;$y -lt 256;$y++) { for ($x=0;$x -lt 256;$x++) { if ($bitmap.GetPixel($x,$y).A -gt 0) { $painted++ } } }
        if ($painted -eq 0) { throw 'Representative map contains no rendered pixels.' }
        $result.renderedPixelCount = $painted
    } finally { $bitmap.Dispose() }
    $result.capabilitiesStatus = $cap.StatusCode
    $result.getMapStatus = $map.StatusCode
    $result.getMapBytes = (Get-Item -LiteralPath $mapFile).Length
    $result.getMapSha256 = (Get-FileHash -LiteralPath $mapFile -Algorithm SHA256).Hash
    $result.recoverySeconds = [Math]::Round($timer.Elapsed.TotalSeconds,3)
    # The isolated service may update its restored catalog, never the source.
    # Match the existing Python backup's traversal of Windows directory
    # junctions: the local paddy dataset is materialized inside the archive.
    $files = @(Get-ChildItem -LiteralPath $source -Recurse -File -Force -FollowSymlink)
    if ($files.Count -ne $backup.fileCount) { throw 'Source inventory changed during service acceptance.' }
    foreach ($entry in $backup.files) {
        $actual = (Get-FileHash -LiteralPath (Join-Path $source $entry.path) -Algorithm SHA256).Hash
        if ($actual -ne $entry.sha256) { throw 'Source fingerprint changed during service acceptance.' }
    }
    $result.sourceUnchangedAfterService = $true
    $result.gate = 'PASS'
} catch {
    $result.gate = 'FAIL'
    $result.failure = $_.Exception.Message
    throw
} finally {
    try {
    foreach ($owned in @(Get-OwnedRestoreProcesses)) { Stop-Process -Id $owned.ProcessId -Force -ErrorAction SilentlyContinue }
    if ($process -and -not $process.HasExited) { Stop-Process -Id $process.Id -Force; [void]$process.WaitForExit(15000) }
    $cleanupDeadline = [DateTime]::UtcNow.AddSeconds(15)
    while ((Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue) -and [DateTime]::UtcNow -lt $cleanupDeadline) { Start-Sleep -Milliseconds 250 }
    if (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue) { $result.gate='FAIL'; throw 'Restore listener remains after cleanup.' }
    foreach ($target in @($restored,$temp)) {
        $resolved = [IO.Path]::GetFullPath($target)
        if (-not $resolved.StartsWith($evidence+'\',[StringComparison]::OrdinalIgnoreCase) -or $resolved -eq $source) { throw 'Cleanup target escaped isolated evidence directory.' }
        if (Test-Path -LiteralPath $resolved) { Remove-Item -LiteralPath $resolved -Recurse -Force }
    }
    $result.cleanup = 'PASS'
    } catch {
        $result.cleanup = 'FAIL'
        $result.gate = 'FAIL'
        $result.cleanupFailure = $_.Exception.Message
        throw
    } finally {
    $result.totalSeconds = [Math]::Round($timer.Elapsed.TotalSeconds,3)
    $result.endedAtUtc = [DateTimeOffset]::UtcNow.ToString('o')
    $result | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $evidence 'acceptance.json') -Encoding utf8
    }
}
$result | ConvertTo-Json -Depth 5
if ($result.gate -ne 'PASS') { throw 'GeoServer drill did not pass.' }
