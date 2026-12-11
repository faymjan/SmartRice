param(
    [Parameter(Mandatory=$true)][string]$ProjectRoot,
    [Parameter(Mandatory=$true)][string]$SourceCopy,
    [Parameter(Mandatory=$true)][string]$EvidenceDirectory,
    [Parameter(Mandatory=$true)][string]$MergedFeatureCommit
)
$ErrorActionPreference='Stop'
if($MergedFeatureCommit -notmatch '^[0-9a-f]{40}$') { throw 'Expected exact merged feature commit SHA.' }
$formalRoot=(Resolve-Path -LiteralPath $ProjectRoot).Path.TrimEnd('\')
$runtimePrefix=(Join-Path $formalRoot '.runtime')+'\'
$sourceRoot=(Resolve-Path -LiteralPath $SourceCopy).Path.TrimEnd('\')
$evidenceRoot=[IO.Path]::GetFullPath($EvidenceDirectory).TrimEnd('\')
if (-not $sourceRoot.StartsWith($runtimePrefix,[StringComparison]::OrdinalIgnoreCase) -or
    -not $evidenceRoot.StartsWith($runtimePrefix,[StringComparison]::OrdinalIgnoreCase) -or
    $evidenceRoot.StartsWith($sourceRoot+'\',[StringComparison]::OrdinalIgnoreCase)) {
    throw 'Only a specifically named historical source copy inside formal-root .runtime may be archived.'
}
if ((Test-Path -LiteralPath (Join-Path $sourceRoot '.git')) -or
    -not (Test-Path -LiteralPath (Join-Path $sourceRoot 'web\src') -PathType Container) -or
    -not (Test-Path -LiteralPath (Join-Path $sourceRoot 'server\pom.xml') -PathType Leaf)) {
    throw 'Not an unregistered historical full source snapshot; use reviewed Git worktree cleanup separately.'
}
$head=(& git -C $formalRoot rev-parse HEAD).Trim()
$remote=(& git -C $formalRoot rev-parse origin/main).Trim()
$branch=(& git -C $formalRoot branch --show-current).Trim()
if($branch -ne 'main' -or $head -ne $remote) { throw 'Formal root must first be synchronized main.' }
& git -C $formalRoot merge-base --is-ancestor $MergedFeatureCommit HEAD
if($LASTEXITCODE -ne 0) { throw 'Feature implementation must already be in root main.' }
if(Test-Path -LiteralPath $evidenceRoot) { throw 'Refusing to overwrite historical evidence.' }
$items=@(Get-ChildItem -LiteralPath $sourceRoot -Recurse -Force)
if(@($items | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }).Count -gt 0 -or
    ((Get-Item -LiteralPath $sourceRoot).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Reparse points are not allowed in source-copy cleanup.'
}
$usingProcesses=@(Get-CimInstance Win32_Process | Where-Object {
    $_.ProcessId -ne $PID -and $_.Name -match '^(java|node|python|pwsh|powershell)\.exe$' -and
    $_.CommandLine -and $_.CommandLine.IndexOf($sourceRoot,[StringComparison]::OrdinalIgnoreCase) -ge 0
})
if($usingProcesses.Count) { throw 'A running process references this historical snapshot.' }
$files=@($items | Where-Object {-not $_.PSIsContainer})
if(-not $files.Count) { throw 'Snapshot unexpectedly empty.' }
$manifest=@($files | ForEach-Object {
    [pscustomobject]@{Path=[IO.Path]::GetRelativePath($sourceRoot,$_.FullName).Replace('\','/');Bytes=$_.Length;Sha256=(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash}
})
New-Item -ItemType Directory -Path $evidenceRoot | Out-Null
$archivePath=Join-Path $evidenceRoot 'historical-source-evidence.zip'
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory($sourceRoot,$archivePath,[IO.Compression.CompressionLevel]::Optimal,$false)
$archive=[IO.Compression.ZipFile]::OpenRead($archivePath)
try {
    $entries=@($archive.Entries | Where-Object {-not $_.FullName.EndsWith('/')})
    if($entries.Count -ne $manifest.Count) { throw 'Archive file-count mismatch.' }
    foreach($file in $manifest) {
        $entry=$archive.GetEntry($file.Path)
        if(-not $entry -or $entry.Length -ne $file.Bytes) { throw 'Archive entry missing or size mismatch.' }
        $stream=$entry.Open()
        try { $hash=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($stream)) }
        finally { $stream.Dispose() }
        if($hash -ne $file.Sha256) { throw 'Archive digest mismatch; original retained.' }
        if((Get-FileHash -LiteralPath (Join-Path $sourceRoot $file.Path) -Algorithm SHA256).Hash -ne $file.Sha256) {
            throw 'Source changed during archive verification; original retained.'
        }
    }
} finally { $archive.Dispose() }
$manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $evidenceRoot 'file-manifest.json') -Encoding utf8
# Re-resolve immediately before the narrowly scoped recursive deletion.
if((Resolve-Path -LiteralPath $sourceRoot).Path.TrimEnd('\') -ne $sourceRoot -or
   -not $sourceRoot.StartsWith($runtimePrefix,[StringComparison]::OrdinalIgnoreCase)) { throw 'Final target changed.' }
Remove-Item -LiteralPath $sourceRoot -Recurse -Force
$result=[ordered]@{SourceCopy=$sourceRoot;ArchivedFileCount=$manifest.Count;Archive=$archivePath;ArchiveSha256=(Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash;ArchiveVerified=$true;UnpackedCopyRemoved=(-not (Test-Path -LiteralPath $sourceRoot));RootMain=$head;Recoverable=$true}
$result | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $evidenceRoot 'ARCHIVE_RESULT.json') -Encoding utf8
$result | ConvertTo-Json
