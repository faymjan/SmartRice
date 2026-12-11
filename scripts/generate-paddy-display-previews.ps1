[CmdletBinding()]
param(
  [string]$ManifestPath = (Join-Path $PSScriptRoot '..\deploy\paddy\preview-manifest.json'),
  [string]$AuthoritativeRoot = $env:SMART_RICE_PADDY_AUTHORITATIVE_ROOT,
  [string]$OutputRoot = $env:SMART_RICE_PADDY_DISPLAY_ROOT,
  [int]$MaxWidth = 1600,
  [int]$MaxHeight = 1100,
  [int]$Quality = 88
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

if ([string]::IsNullOrWhiteSpace($AuthoritativeRoot) -or [string]::IsNullOrWhiteSpace($OutputRoot)) {
  throw 'Set SMART_RICE_PADDY_AUTHORITATIVE_ROOT and SMART_RICE_PADDY_DISPLAY_ROOT, or pass both paths explicitly.'
}

function Get-Sha256([string]$Path) {
  (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

$manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$root = (Resolve-Path $AuthoritativeRoot).Path
$output = [IO.Path]::GetFullPath($OutputRoot)
New-Item -ItemType Directory -Force -Path $output | Out-Null
$records = @()

foreach ($asset in @($manifest.assets)) {
  $source = Join-Path $root ("{0}\{1}" -f $asset.year, $asset.filename)
  if (-not (Test-Path -LiteralPath $source -PathType Leaf)) { throw "Missing authoritative JPG: $source" }
  $sourceHash = Get-Sha256 $source
  if ($sourceHash -ne $asset.checksumSha256.ToLowerInvariant()) { throw "Source hash mismatch: $source" }

  $rect = $asset.display.safeCropRect
  $image = [Drawing.Image]::FromFile($source)
  try {
    if ($image.Width -ne [int]$asset.display.sourceWidth -or $image.Height -ne [int]$asset.display.sourceHeight) { throw "Source dimensions mismatch: $source" }
    if ([int]$rect.x -lt 0 -or [int]$rect.y -lt 0 -or [int]$rect.width -le 0 -or [int]$rect.height -le 0 -or
        [int]$rect.x + [int]$rect.width -gt $image.Width -or [int]$rect.y + [int]$rect.height -gt $image.Height) { throw "Crop exceeds source: $($asset.year)/$($asset.semanticKey)" }

    $scale = [Math]::Min(1.0, [Math]::Min($MaxWidth / [double]$rect.width, $MaxHeight / [double]$rect.height))
    $width = [Math]::Max(1, [int][Math]::Round($rect.width * $scale))
    $height = [Math]::Max(1, [int][Math]::Round($rect.height * $scale))
    $derived = New-Object Drawing.Bitmap($width, $height, [Drawing.Imaging.PixelFormat]::Format24bppRgb)
    try {
      $graphics = [Drawing.Graphics]::FromImage($derived)
      try {
        $graphics.Clear([Drawing.Color]::White)
        $graphics.CompositingQuality = [Drawing.Drawing2D.CompositingQuality]::HighQuality
        $graphics.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $graphics.PixelOffsetMode = [Drawing.Drawing2D.PixelOffsetMode]::HighQuality
        $graphics.DrawImage($image, (New-Object Drawing.Rectangle(0, 0, $width, $height)), [int]$rect.x, [int]$rect.y, [int]$rect.width, [int]$rect.height, [Drawing.GraphicsUnit]::Pixel)
      } finally { $graphics.Dispose() }

      $target = Join-Path $output ("{0}\{1}" -f $asset.year, $asset.displayFilename)
      New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
      $jpeg = [Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object MimeType -eq 'image/jpeg' | Select-Object -First 1
      $parameters = New-Object Drawing.Imaging.EncoderParameters(1)
      try {
        $parameters.Param[0] = New-Object Drawing.Imaging.EncoderParameter([Drawing.Imaging.Encoder]::Quality, [long]$Quality)
        $derived.Save($target, $jpeg, $parameters)
      } finally { $parameters.Dispose() }
    } finally { $derived.Dispose() }
  } finally { $image.Dispose() }

  $records += [ordered]@{
    year = [int]$asset.year
    semanticKey = $asset.semanticKey
    sourceSha256 = $sourceHash
    assetId = "paddy-condition/$($asset.year)/$($asset.semanticKey)"
    displayFilename = $asset.displayFilename
    displayChecksumSha256 = Get-Sha256 $target
    displayBytes = [long](Get-Item -LiteralPath $target).Length
    displayObjectKey = "paddy-condition/preview/$($asset.year)/$($asset.semanticKey)/$(Get-Sha256 $target).jpg"
    displayWidth = $width
    displayHeight = $height
    format = 'image/jpeg'
    quality = $Quality
    generatorVersion = 'safe-crop-v2-display-asset'
  }
}

$records | ConvertTo-Json -Depth 10
