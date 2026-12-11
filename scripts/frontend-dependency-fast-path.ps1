[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ProjectRoot,
    [switch]$AlreadyRunning
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath($ProjectRoot)
$web = Join-Path $root 'web'
$lock = Join-Path $web 'pnpm-lock.yaml'
$package = Join-Path $web 'package.json'
$vite = Join-Path $web 'node_modules\vite\bin\vite.js'
$vitePackage = Join-Path $web 'node_modules\vite\package.json'
$installedLock = Join-Path $web 'node_modules\.pnpm\lock.yaml'
$manifestPath = Join-Path $root '.runtime\frontend-local\dependency-manifest.json'
foreach ($path in @($lock, $package)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Frontend dependency input is missing: $path" }
}
$pnpm = (Get-Command pnpm -ErrorAction Stop).Source
$pnpmVersion = (& $pnpm --version).Trim()
if ($LASTEXITCODE -ne 0 -or $pnpmVersion -notmatch '^\d+\.\d+\.\d+$') { throw 'pnpm version identity is unavailable.' }
$declaredManager = (Get-Content -LiteralPath $package -Raw | ConvertFrom-Json).packageManager
if ([string]$declaredManager -ne "pnpm@$pnpmVersion") {
    throw "Frontend package manager version mismatch: declared=$declaredManager actual=pnpm@$pnpmVersion"
}
$expected = [ordered]@{
    lockSha256 = (Get-FileHash -LiteralPath $lock -Algorithm SHA256).Hash.ToLowerInvariant()
    packageSha256 = (Get-FileHash -LiteralPath $package -Algorithm SHA256).Hash.ToLowerInvariant()
    pnpmVersion = $pnpmVersion
}
$manifest = $null
if (Test-Path -LiteralPath $manifestPath -PathType Leaf) {
    try { $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json }
    catch { $manifest = $null }
}
$valid = $false
if ($manifest -and (Test-Path -LiteralPath $vite -PathType Leaf) -and
    (Test-Path -LiteralPath $vitePackage -PathType Leaf) -and
    (Test-Path -LiteralPath $installedLock -PathType Leaf)) {
    $valid = [string]$manifest.lockSha256 -eq $expected.lockSha256 -and
        [string]$manifest.packageSha256 -eq $expected.packageSha256 -and
        [string]$manifest.pnpmVersion -eq $expected.pnpmVersion -and
        [string]$manifest.vitePackageSha256 -eq (Get-FileHash -LiteralPath $vitePackage -Algorithm SHA256).Hash.ToLowerInvariant() -and
        [string]$manifest.installedLockSha256 -eq (Get-FileHash -LiteralPath $installedLock -Algorithm SHA256).Hash.ToLowerInvariant()
}
if ($valid) {
    Write-Host 'FRONTEND_DEPENDENCY_FAST_PATH=HIT'
    Write-Host 'PNPM_INSTALL_ON_UNCHANGED_LOCK=NO'
    return
}
if ($AlreadyRunning) {
    throw 'Frontend dependency manifest changed while Vite is running. Stop the owned Frontend, then perform controlled dependency recovery.'
}
Write-Host 'FRONTEND_DEPENDENCY_FAST_PATH=MISS'
Push-Location $web
try {
    & $pnpm install --frozen-lockfile | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'Frontend locked dependency recovery failed.' }
}
finally { Pop-Location }
if (-not (Test-Path -LiteralPath $vite -PathType Leaf) -or
    -not (Test-Path -LiteralPath $vitePackage -PathType Leaf) -or
    -not (Test-Path -LiteralPath $installedLock -PathType Leaf)) {
    throw 'Project-local Vite is missing after dependency recovery.'
}
$expected.vitePackageSha256 = (Get-FileHash -LiteralPath $vitePackage -Algorithm SHA256).Hash.ToLowerInvariant()
$expected.installedLockSha256 = (Get-FileHash -LiteralPath $installedLock -Algorithm SHA256).Hash.ToLowerInvariant()
$expected.generatedAt = (Get-Date).ToUniversalTime().ToString('o')
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $manifestPath) | Out-Null
$temporaryPath = "$manifestPath.$([Guid]::NewGuid().ToString('N')).tmp"
try {
    [IO.File]::WriteAllText($temporaryPath, ($expected | ConvertTo-Json -Depth 4), [Text.UTF8Encoding]::new($false))
    Move-Item -LiteralPath $temporaryPath -Destination $manifestPath -Force
}
finally { if (Test-Path -LiteralPath $temporaryPath) { Remove-Item -LiteralPath $temporaryPath -Force } }
Write-Host 'FRONTEND_DEPENDENCY_MANIFEST=REFRESHED'
