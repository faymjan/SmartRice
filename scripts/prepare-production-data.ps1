[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$SourceRoot,
    [string]$AuthoritativeJpgRoot,
    [string]$DisplayPreviewRoot,
    [string]$ReleaseVersion = "",
    [string]$OutputRoot = "",
    [string]$ManifestPath = "",
    [string]$PreviewManifestPath = "",
    [switch]$AllowMissing
)

$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $ReleaseVersion) { $ReleaseVersion = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ") }
if (-not $OutputRoot) { $OutputRoot = Join-Path $repo "release-staging" }
if (-not $ManifestPath) { $ManifestPath = Join-Path $repo "deploy/paddy/manifest.json" }
if (-not $PreviewManifestPath) { $PreviewManifestPath = Join-Path $repo "deploy/paddy/preview-manifest.json" }
if (-not (Test-Path -LiteralPath $OutputRoot)) { New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null }
$releaseDir = Join-Path (Resolve-Path $OutputRoot).Path ("SMART_RICE_RELEASE_{0}" -f $ReleaseVersion)
$srcRoot = (Resolve-Path $SourceRoot).Path

function Posix([string]$Path) { $Path -replace "\\", "/" }
function Write-Lf([string]$Path, [string[]]$Lines) {
    [IO.File]::WriteAllText($Path, (($Lines -join "`n") + "`n"), [Text.UTF8Encoding]::new($false))
}
function Relative([string]$Root, [string]$Path) {
    $rootFull = [IO.Path]::GetFullPath($Root).TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
    $pathFull = [IO.Path]::GetFullPath($Path)
    if (-not $pathFull.StartsWith($rootFull, [StringComparison]::OrdinalIgnoreCase)) { throw "Path escapes root: $Path" }
    $pathFull.Substring($rootFull.Length)
}
function Copy-Verified($Source, $Destination, $ExpectedHash, $ExpectedSize) {
    if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) {
        if ($AllowMissing) { return $false }
        throw "Required source file is missing: $Source"
    }
    $item = Get-Item -LiteralPath $Source
    if ([int64]$item.Length -ne [int64]$ExpectedSize) { throw "Size mismatch for $Source" }
    $actual = (Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $ExpectedHash.ToLowerInvariant()) { throw "SHA256 mismatch for $Source" }
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Destination) | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Destination -Force
    if ((Get-FileHash -LiteralPath $Destination -Algorithm SHA256).Hash.ToLowerInvariant() -ne $actual) { throw "Post-copy SHA256 mismatch: $Destination" }
    $true
}

$contract = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
if ($contract.contract -ne "SMART_RICE_PADDY_PRODUCTION_ASSETS_V1") { throw "Unsupported paddy manifest contract" }
if ($contract.assets.Count -ne 16) { throw "Expected 16 curated GeoTIFF assets" }
$previewContract = Get-Content -LiteralPath $PreviewManifestPath -Raw | ConvertFrom-Json
if ($previewContract.contract -ne "FULL_AREA_PADDY_CONDITION_PREVIEW_V1") { throw "Unsupported paddy preview manifest contract" }
if ($previewContract.assets.Count -ne 16) { throw "Expected 16 curated preview assets" }
$previewBySource = @{}
$previewByDisplay = @{}
foreach ($preview in $previewContract.assets) {
    $sourceKey = "$($preview.year)/$([IO.Path]::GetFileName([string]$preview.filename))".ToLowerInvariant()
    $displayKey = "$($preview.year)/$([IO.Path]::GetFileName([string]$preview.displayFilename))".ToLowerInvariant()
    if ($previewBySource.ContainsKey($sourceKey) -or $previewByDisplay.ContainsKey($displayKey)) { throw "Duplicate preview mapping: $sourceKey" }
    $previewBySource[$sourceKey] = $preview
    $previewByDisplay[$displayKey] = $preview
}
$dirs = @("app", "data/geotiff", "data/authoritative-jpg", "data/display-preview", "data/object-storage-seed", "manifests", "checksums", "scripts", "reports")
foreach ($dir in $dirs) { New-Item -ItemType Directory -Force -Path (Join-Path $releaseDir $dir) | Out-Null }
$checksumPath = Join-Path $releaseDir "checksums/SHA256SUMS"
if (Test-Path -LiteralPath $checksumPath) { Remove-Item -LiteralPath $checksumPath -Force }

$dataset = [Collections.Generic.List[object]]::new()
$assetFiles = [Collections.Generic.List[object]]::new()
foreach ($asset in $contract.assets) {
    $source = Join-Path $srcRoot ($asset.sourceRelativePath -replace "/", "\")
    $destination = Join-Path $releaseDir (Join-Path "data/geotiff" ($asset.destinationRelativePath -replace "/", "\"))
    $present = Copy-Verified $source $destination $asset.sha256 $asset.sizeBytes
    $record = [ordered]@{
        dataset_id = "paddy-condition-$($asset.year)-$($asset.semanticKey)"; asset_id = "geotiff-$($asset.year)-$($asset.semanticKey)"
        year = [int]$asset.year; semantic_key = $asset.semanticKey; asset_type = "geotiff"; source_filename = $asset.sourceRelativePath
        sha256 = $asset.sha256; size_bytes = [int64]$asset.sizeBytes; storage_backend = "filesystem"
        storage_key = "/srv/smart-rice/data/paddy-condition/geotiff/$($asset.destinationRelativePath)"; preview_asset_id = "preview-$($asset.year)-$($asset.semanticKey)"; legend_id = $asset.style
        version = $ReleaseVersion; provenance = @{ source_manifest = "deploy/paddy/manifest.json"; source_provenance = $asset.status }
        crs = $asset.crs; native_extent = $asset.bbox; nodata = $asset.legend.statistics.noData; geoserver_layer = $asset.layer; style_id = $asset.style
        availability = $(if ($present) { "READY" } else { "SOURCE_DATA_REQUIRED" })
    }
    $dataset.Add([PSCustomObject]$record)
    if ($present) { $assetFiles.Add([PSCustomObject]@{ path = Posix (Relative $releaseDir $destination); sha256 = $asset.sha256; size_bytes = [int64]$asset.sizeBytes; asset_id = $record.asset_id }) }
}

function Add-ImageTree([string]$Root, [string]$Kind, [string]$TargetRoot) {
    if (-not $Root) { return }
    if (-not (Test-Path -LiteralPath $Root -PathType Container)) { throw "Image root does not exist: $Root" }
    $resolved = (Resolve-Path $Root).Path
    $files = @(Get-ChildItem -LiteralPath $resolved -Recurse -File | Where-Object {
        $_.Extension -match '^\.(jpe?g|webp)$' -and (Relative $resolved $_.FullName) -match '^(2024|2025|2026)[\\/]'
    })
    if ($files.Count -ne 16) { throw "Expected 16 $Kind files under year directories, found $($files.Count)" }
    $files | ForEach-Object {
        $relative = Relative $resolved $_.FullName; $parts = $relative -split "[\\/]"; $year = ($parts | Where-Object { $_ -match '^(2024|2025|2026)$' } | Select-Object -First 1)
        if (-not $year) { throw "Image must be under a 2024, 2025, or 2026 directory: $($_.FullName)" }
        $yearRelative = $relative.Substring($relative.IndexOf($year) + $year.Length).TrimStart([char[]]'\/')
        $mappingKey = "$year/$([IO.Path]::GetFileName($yearRelative))".ToLowerInvariant()
        $preview = if ($Kind -eq "authoritative-jpg") { $previewBySource[$mappingKey] } else { $previewByDisplay[$mappingKey] }
        if (-not $preview) { throw "Image is not declared by preview manifest: $relative" }
        $expectedHash = if ($Kind -eq "authoritative-jpg") { [string]$preview.checksumSha256 } else { [string]$preview.displayChecksumSha256 }
        $sourceHash = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($sourceHash -ne $expectedHash.ToLowerInvariant()) { throw "Preview manifest SHA256 mismatch for $($_.FullName)" }
        $semanticKey = [string]$preview.semanticKey
        if ($semanticKey -notmatch '^[A-Za-z][A-Za-z0-9]*$') { throw "Unsafe preview semantic key: $semanticKey" }
        $extension = $_.Extension.ToLowerInvariant()
        $objectRelative = Join-Path $year (Join-Path $semanticKey ($sourceHash + $extension))
        $destination = Join-Path $releaseDir (Join-Path $TargetRoot $objectRelative)
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null; Copy-Item -LiteralPath $_.FullName -Destination $destination -Force
        $hash = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant(); $assetId = "$Kind-$year-$semanticKey"
        if ($hash -ne $sourceHash) { throw "Post-copy SHA256 mismatch: $destination" }
        $prefix = if ($Kind -eq "authoritative-jpg") { "authoritative" } else { "preview" }
        $record = [ordered]@{ asset_id = $assetId; year = [int]$year; semantic_key = $semanticKey; asset_type = $Kind; source_filename = $relative; sha256 = $hash; size_bytes = [int64]$_.Length; storage_backend = "minio"; storage_key = "paddy-condition/$prefix/$year/$semanticKey/$hash$extension"; preview_asset_id = $(if ($Kind -eq "authoritative-jpg") { "preview-$year-$semanticKey" } else { $null }); legend_id = "paddy-$year-$semanticKey"; version = $ReleaseVersion; provenance = @{ generator_version = "production-data-layout-v1"; source_reference = [string]$preview.sourceReference; preview_manifest = "deploy/paddy/preview-manifest.json" } }
        if ($Kind -eq "display-preview") {
            $crop = $preview.display.safeCropRect
            $record.source_asset_id = "authoritative-jpg-$year-$($preview.semanticKey)"
            $record.source_sha256 = [string]$preview.checksumSha256
            $record.crop_rect = @([int]$crop.x, [int]$crop.y, [int]$crop.width, [int]$crop.height)
            $record.derived_sha256 = $hash
            $record.display_width = [int]$preview.display.displayWidth
            $record.display_height = [int]$preview.display.displayHeight
            $record.format = $_.Extension.TrimStart('.').ToLowerInvariant()
        }
        $dataset.Add([PSCustomObject]$record); $assetFiles.Add([PSCustomObject]@{ path = Posix (Relative $releaseDir $destination); sha256 = $hash; size_bytes = [int64]$_.Length; asset_id = $assetId })
        $seed = Join-Path $releaseDir (Join-Path "data/object-storage-seed/smart-rice-assets/paddy-condition" (Join-Path $prefix $objectRelative))
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $seed) | Out-Null; Copy-Item -LiteralPath $destination -Destination $seed -Force
        $assetFiles.Add([PSCustomObject]@{ path = Posix (Relative $releaseDir $seed); sha256 = $hash; size_bytes = [int64]$_.Length; asset_id = "$assetId-seed" })
    }
}
Add-ImageTree $AuthoritativeJpgRoot "authoritative-jpg" "data/authoritative-jpg"
Add-ImageTree $DisplayPreviewRoot "display-preview" "data/display-preview"

$manifestOut = Join-Path $releaseDir "manifests/PRODUCTION_DATASET_MANIFEST.json"; $assetOut = Join-Path $releaseDir "manifests/ASSET_MANIFEST.json"
$layout = @{ app_root = "/opt/smart-rice/app"; data_root = "/srv/smart-rice/data/paddy-condition"; geotiff_host_root = "/srv/smart-rice/data/paddy-condition/geotiff"; geoserver_data_dir = "/srv/smart-rice/geoserver/data_dir"; authoritative_jpg_root = "/srv/smart-rice/data/paddy-condition/authoritative-jpg"; display_preview_root = "/srv/smart-rice/data/paddy-condition/display-preview"; minio_bucket = "smart-rice-assets"; minio_authoritative_prefix = "paddy-condition/authoritative"; minio_preview_prefix = "paddy-condition/preview" }
$assetDelivery = [ordered]@{ contract = "PADDY_ASSET_DELIVERY_V1"; base_path = "/paddy-assets"; authorization = "BEARER_FORWARD_AUTH"; data_plane = "CADDY_READ_ONLY_RELEASE_ASSETS"; cache_control = "private, max-age=31536000, immutable"; content_addressed = $true; backend_binary_proxy = $false }
[ordered]@{ manifest_version = "PRODUCTION_DATASET_MANIFEST_V1"; release_version = $ReleaseVersion; generated_at = (Get-Date).ToUniversalTime().ToString("o"); production_layout = $layout; asset_delivery = $assetDelivery; datasets = @($dataset) } | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $manifestOut -Encoding UTF8
[ordered]@{ manifest_version = "ASSET_MANIFEST_V1"; release_version = $ReleaseVersion; files = @($assetFiles) } | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $assetOut -Encoding UTF8
$bootstrapOut = Join-Path $releaseDir "scripts/bootstrap-production-data.sh"
$verifyOut = Join-Path $releaseDir "scripts/verify-production-data.sh"
Write-Lf $bootstrapOut ((Get-Content (Join-Path $PSScriptRoot "bootstrap-production-data.sh") -Raw) -replace "`r`n", "`n" -split "`n")
Write-Lf $verifyOut ((Get-Content (Join-Path $PSScriptRoot "verify-production-data.sh") -Raw) -replace "`r`n", "`n" -split "`n")
Copy-Item (Join-Path $PSScriptRoot "generate-display-previews.ps1") (Join-Path $releaseDir "scripts/generate-display-previews.ps1") -Force
$checksumLines = [Collections.Generic.List[string]]::new()
Get-ChildItem -LiteralPath $releaseDir -Recurse -File | Where-Object { $_.FullName -ne $checksumPath } | Sort-Object FullName | ForEach-Object { $checksumLines.Add((Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant() + "  " + (Posix (Relative $releaseDir $_.FullName))) }
Write-Lf $checksumPath $checksumLines
$report = @(
    "# Smart Rice production data release $ReleaseVersion", "",
    "- Dataset manifest: manifests/PRODUCTION_DATASET_MANIFEST.json",
    "- File manifest: manifests/ASSET_MANIFEST.json", "- SHA-256 list: checksums/SHA256SUMS",
    "- GeoTIFF records: $(@($dataset | Where-Object asset_type -eq 'geotiff').Count)",
    "- JPG/preview records: $(@($dataset | Where-Object asset_type -ne 'geotiff').Count)", "",
    "This is a copy-first payload. Verify checksums before bootstrap; source files are never deleted."
)
$reportPath = Join-Path $releaseDir "reports/RELEASE_DATA_REPORT.md"; Write-Lf $reportPath $report
$readme = @(
    "# Smart Rice release $ReleaseVersion", "",
    "Verify checksums/SHA256SUMS, then run scripts/bootstrap-production-data.sh on Linux.",
    "No secrets are included. GeoServer data_dir remains separate from the read-only GeoTIFF volume."
)
$readmePath = Join-Path $releaseDir "README_DEPLOY.md"; Write-Lf $readmePath $readme
Write-Output (ConvertTo-Json @{ release_directory = Posix $releaseDir; release_version = $ReleaseVersion; geotiff_count = @($dataset | Where-Object asset_type -eq "geotiff").Count; image_count = @($dataset | Where-Object asset_type -ne "geotiff").Count; missing_allowed = [bool]$AllowMissing } -Compress)
