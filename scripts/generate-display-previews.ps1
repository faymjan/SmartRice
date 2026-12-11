[CmdletBinding()]
param(
  [Parameter(Mandatory=$true)][string]$AuthoritativeRoot,
  [Parameter(Mandatory=$true)][string]$OutputRoot,
  [Parameter(Mandatory=$true)][string]$CropManifestPath,
  [int]$MaxWidth = 1600,
  [int]$MaxHeight = 1100,
  [int]$Quality = 88
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$root = (Resolve-Path $AuthoritativeRoot).Path
$out = [IO.Path]::GetFullPath($OutputRoot)
$contract = Get-Content $CropManifestPath -Raw | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path $out | Out-Null
$records = @()
foreach ($item in @($contract.assets)) {
  $source = Join-Path $root ($item.sourceRelativePath -replace '/', '\')
  if (!(Test-Path -LiteralPath $source -PathType Leaf)) { throw "Missing authoritative JPG: $source" }
  $hash = (Get-FileHash $source -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($hash -ne $item.sourceSha256.ToLowerInvariant()) { throw "Source hash mismatch: $source" }
  $rect = @($item.cropRect)
  if ($rect.Count -ne 4 -or $rect | Where-Object { [int]$_ -lt 0 }) { throw "Invalid cropRect for $($item.assetId)" }
  $image = [Drawing.Image]::FromFile($source)
  try {
    if ([int]$rect[0] + [int]$rect[2] -gt $image.Width -or [int]$rect[1] + [int]$rect[3] -gt $image.Height) { throw "Crop exceeds source for $($item.assetId)" }
    $crop = New-Object Drawing.Bitmap([int]$rect[2], [int]$rect[3])
    try {
      $graphics = [Drawing.Graphics]::FromImage($crop)
      try { $graphics.DrawImage($image, (New-Object Drawing.Rectangle(0,0,$crop.Width,$crop.Height)), [int]$rect[0], [int]$rect[1], [int]$rect[2], [int]$rect[3], [Drawing.GraphicsUnit]::Pixel) } finally { $graphics.Dispose() }
      $scale = [Math]::Min(1.0, [Math]::Min($MaxWidth / [double]$crop.Width, $MaxHeight / [double]$crop.Height))
      $width = [Math]::Max(1, [int][Math]::Round($crop.Width * $scale)); $height = [Math]::Max(1, [int][Math]::Round($crop.Height * $scale))
      $derived = New-Object Drawing.Bitmap($width, $height)
      try {
        $g2 = [Drawing.Graphics]::FromImage($derived)
        try { $g2.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic; $g2.DrawImage($crop, 0, 0, $width, $height) } finally { $g2.Dispose() }
        $relative = Join-Path ([string]$item.year) (([IO.Path]::GetFileNameWithoutExtension($item.sourceRelativePath)) + '.jpg')
        $target = Join-Path $out ($relative -replace '/', '\'); New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
        $jpeg = [Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object MimeType -eq 'image/jpeg' | Select-Object -First 1
        $parameters = New-Object Drawing.Imaging.EncoderParameters(1); $parameters.Param[0] = New-Object Drawing.Imaging.EncoderParameter([Drawing.Imaging.Encoder]::Quality, [long]$Quality)
        $derived.Save($target, $jpeg, $parameters); $parameters.Dispose()
      } finally { $derived.Dispose() }
    } finally { $crop.Dispose() }
  } finally { $image.Dispose() }
  $derivedHash = (Get-FileHash $target -Algorithm SHA256).Hash.ToLowerInvariant()
  $records += [ordered]@{ assetId=$item.assetId; sourceAssetId=$item.sourceAssetId; sourceRelativePath=$item.sourceRelativePath; sourceSha256=$hash; cropRect=($rect -join ','); derivedRelativePath=($relative -replace '\','/'); derivedSha256=$derivedHash; displayWidth=$width; displayHeight=$height; format='jpg'; quality=$Quality; generatorVersion='safe-crop-v2'; cropVerified=$true }
}
[ordered]@{ contract='SMART_RICE_DISPLAY_PREVIEW_V2'; generatedAt=(Get-Date).ToUniversalTime().ToString('o'); assets=$records } | ConvertTo-Json -Depth 10 | Set-Content (Join-Path $out 'display-preview-manifest.json') -Encoding UTF8
Write-Output (ConvertTo-Json @{ outputRoot=$out; count=$records.Count } -Compress)
