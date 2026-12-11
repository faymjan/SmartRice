[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ProjectRoot,
    [switch]$ForceRebuild
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$utf8 = [Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8
$root = [IO.Path]::GetFullPath($ProjectRoot)
$serverRoot = Join-Path $root 'server'
$jar = Join-Path $serverRoot 'smart-rice-server\target\smart-rice-server-0.0.1-SNAPSHOT.jar'
$manifestPath = Join-Path $root '.runtime\backend-local\artifact-manifest.json'
$head = (& git -C $root rev-parse HEAD 2>$null).Trim().ToLowerInvariant()
if ($LASTEXITCODE -ne 0 -or $head -notmatch '^[0-9a-f]{40}$') { throw 'Backend source commit is unavailable.' }
$sourceTree = (& git -C $root rev-parse 'HEAD:server' 2>$null).Trim().ToLowerInvariant()
if ($LASTEXITCODE -ne 0 -or $sourceTree -notmatch '^[0-9a-f]{40}$') { throw 'Backend component tree identity is unavailable.' }
$pomPaths = @(& git -C $root ls-files -- 'server/**/pom.xml' 'server/pom.xml')
if ($LASTEXITCODE -ne 0 -or $pomPaths.Count -lt 2) { throw 'Backend POM inventory is unavailable.' }
$pomDigestLines = foreach ($relative in ($pomPaths | Sort-Object -Unique)) {
    $path = Join-Path $root $relative.Replace('/', [IO.Path]::DirectorySeparatorChar)
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Backend POM is missing: $relative" }
    "$relative $((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant())"
}
$sha = [Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes(($pomDigestLines -join "`n")))
$pomHash = [Convert]::ToHexString($sha).ToLowerInvariant()
$javaVersionText = @(& java -version 2>&1) -join ' '
if ($LASTEXITCODE -ne 0 -or $javaVersionText -notmatch 'version "(?<major>\d+)') { throw 'Java major version could not be established.' }
$javaMajor = [int]$Matches.major
$expected = [ordered]@{
    sourceCommit = $head
    componentRelevantHash = $sourceTree
    pomHash = $pomHash
    javaMajorVersion = $javaMajor
}
$manifest = $null
if (-not $ForceRebuild -and (Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
    try { $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json }
    catch { $manifest = $null }
}
$valid = $false
if ($manifest -and (Test-Path -LiteralPath $jar -PathType Leaf)) {
    $valid = [string]$manifest.sourceCommit -eq $expected.sourceCommit -and
        [string]$manifest.componentRelevantHash -eq $expected.componentRelevantHash -and
        [string]$manifest.pomHash -eq $expected.pomHash -and
        [int]$manifest.javaMajorVersion -eq $expected.javaMajorVersion -and
        [IO.Path]::GetFullPath([string]$manifest.jarPath) -eq [IO.Path]::GetFullPath($jar) -and
        [string]$manifest.jarSha256 -eq (Get-FileHash -LiteralPath $jar -Algorithm SHA256).Hash.ToLowerInvariant()
}
if (-not $valid) {
    $maven = (Get-Command mvn -ErrorAction Stop).Source
    Write-Host 'BACKEND_ARTIFACT_FAST_PATH=MISS'
    $previousMavenOptions = [Environment]::GetEnvironmentVariable('MAVEN_OPTS', 'Process')
    try {
        [Environment]::SetEnvironmentVariable('MAVEN_OPTS',
            (($previousMavenOptions, '-Dfile.encoding=UTF-8 -Dsun.stdout.encoding=UTF-8 -Dsun.stderr.encoding=UTF-8' |
                Where-Object { -not [string]::IsNullOrWhiteSpace($_) }) -join ' '), 'Process')
        & $maven -f (Join-Path $serverRoot 'pom.xml') -pl smart-rice-server -am package '-DskipTests' '-Dmaven.test.skip=true' | Out-Host
    }
    finally { [Environment]::SetEnvironmentVariable('MAVEN_OPTS', $previousMavenOptions, 'Process') }
    if ($LASTEXITCODE -ne 0) { throw 'Backend executable JAR build failed.' }
    if (-not (Test-Path -LiteralPath $jar -PathType Leaf)) { throw "Backend executable JAR is missing: $jar" }
    $archive = [IO.Compression.ZipFile]::OpenRead($jar)
    try {
        $bootLoader = @($archive.Entries | Where-Object FullName -EQ 'org/springframework/boot/loader/launch/JarLauncher.class')
        if ($bootLoader.Count -ne 1) { throw 'Backend JAR is not an executable Spring Boot archive.' }
    }
    finally { $archive.Dispose() }
    $manifest = [ordered]@{
        sourceCommit = $expected.sourceCommit
        componentRelevantHash = $expected.componentRelevantHash
        pomHash = $expected.pomHash
        javaMajorVersion = $expected.javaMajorVersion
        jarPath = [IO.Path]::GetFullPath($jar)
        jarSha256 = (Get-FileHash -LiteralPath $jar -Algorithm SHA256).Hash.ToLowerInvariant()
        buildTimestamp = (Get-Date).ToUniversalTime().ToString('o')
    }
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $manifestPath) | Out-Null
    $temporaryPath = "$manifestPath.$([Guid]::NewGuid().ToString('N')).tmp"
    try {
        [IO.File]::WriteAllText($temporaryPath, ($manifest | ConvertTo-Json -Depth 4), [Text.UTF8Encoding]::new($false))
        Move-Item -LiteralPath $temporaryPath -Destination $manifestPath -Force
    }
    finally { if (Test-Path -LiteralPath $temporaryPath) { Remove-Item -LiteralPath $temporaryPath -Force } }
    Write-Host 'BACKEND_ARTIFACT_MANIFEST=REFRESHED'
}
else {
    Write-Host 'BACKEND_ARTIFACT_FAST_PATH=HIT'
    Write-Host 'MAVEN_REBUILD_ON_UNCHANGED_SOURCE=NO'
}
return [pscustomobject]@{ JarPath = $jar; ManifestPath = $manifestPath; FastPathHit = $valid; SourceCommit = $head }
