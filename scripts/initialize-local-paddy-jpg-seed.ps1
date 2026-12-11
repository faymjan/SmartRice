[CmdletBinding()]
param(
    # Exact curated seed root containing paddy-condition/{preview,authoritative}; no discovery.
    [Parameter(Mandatory)][string]$SourceRoot,
    [string]$ProjectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
)
$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $SourceRoot).Path
$target = Join-Path $ProjectRoot '.runtime\paddy-jpg-seed'
$manifest = Get-Content -LiteralPath (Join-Path $ProjectRoot 'deploy\paddy\preview-manifest.json') -Raw | ConvertFrom-Json
if ($manifest.contract -ne 'FULL_AREA_PADDY_CONDITION_PREVIEW_V1' -or $manifest.assets.Count -ne 16) { throw 'Invalid JPG manifest.' }
$plan = @()
$seen = [Collections.Generic.HashSet[string]]::new()
foreach ($asset in $manifest.assets) {
    foreach ($kind in @('preview','authoritative')) {
        $key = if ($kind -eq 'preview') { $asset.displayObjectKey } else { $asset.authoritativeObjectKey }
        $hash = if ($kind -eq 'preview') { $asset.displayChecksumSha256 } else { $asset.checksumSha256 }
        $bytes = if ($kind -eq 'preview') { $asset.displayBytes } else { $asset.authoritativeBytes }
        if ($asset.year -notin @(2024,2025,2026) -or $asset.semanticKey -cnotmatch '^[A-Za-z][A-Za-z0-9]*$' -or
            $hash -cnotmatch '^[a-f0-9]{64}$' -or $bytes -le 0 -or
            $key -cne "paddy-condition/$kind/$($asset.year)/$($asset.semanticKey)/$hash.jpg" -or -not $seen.Add($key)) { throw 'Invalid JPG identity.' }
        $from = Join-Path $source $key
        $to = Join-Path $target $key
        foreach ($path in @($from, $to)) {
            if ($path -eq $to -and -not (Test-Path -LiteralPath $path)) { continue }
            if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or (Get-Item -LiteralPath $path).Length -ne $bytes -or
                (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $hash) {
                throw "JPG seed integrity conflict; nothing overwritten: $key"
            }
        }
        $plan += @{ From=$from; To=$to; Hash=$hash }
    }
}
$added = 0
foreach ($entry in $plan) {
    if (Test-Path -LiteralPath $entry.To -PathType Leaf) { continue }
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $entry.To) | Out-Null
    [IO.File]::Copy($entry.From, $entry.To, $false)
    if ((Get-FileHash -LiteralPath $entry.To -Algorithm SHA256).Hash.ToLowerInvariant() -cne $entry.Hash) { throw 'Copied seed hash mismatch.' }
    $added++
}
Write-Host "LOCAL_PADDY_JPG_SEED_COUNT=$($plan.Count)"
Write-Host "LOCAL_PADDY_JPG_SEED_FILES_ADDED=$added"
Write-Host 'LOCAL_PADDY_JPG_SEED_GATE=PASS'
