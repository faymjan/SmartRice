[CmdletBinding()]
param([int]$Port = 8082)

$ErrorActionPreference = 'Stop'
$ProjectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'local-secret-store.ps1')
$evidenceDirectory = Join-Path $ProjectRoot '.runtime\2026-sh-data-refresh\geoserver-styles'
New-Item -ItemType Directory -Force -Path $evidenceDirectory | Out-Null

$manifestPath = Join-Path $ProjectRoot 'deploy\paddy\manifest.json'
$manifest = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json
if ($manifest.legendContract -ne 'LEGEND_CONTRACT_V1') { throw 'Authoritative legend contract is unavailable' }
$updates = @($manifest.assets | Where-Object { $_.year -eq 2026 })
if ($updates.Count -ne $manifest.expectedCounts.'2026') { throw 'Incomplete 2026 style set' }

$secretPath = Join-Path (Get-SmartRiceLocalSecretStore -ProjectRoot $ProjectRoot -EnsureExists) 'GEOSERVER_LOCAL_PASSWORD.dpapi.clixml'
if (-not (Test-Path -LiteralPath $secretPath -PathType Leaf)) { throw "Missing local GeoServer credential: $secretPath" }
$credential = [pscredential]::new('admin', (Import-Clixml -LiteralPath $secretPath))
$baseUrl = "http://127.0.0.1:$Port/geoserver/rest/workspaces/paddy_condition/styles"

function Invoke-StyleRequest([string]$Method, [string]$Uri, [string]$Body = $null) {
    $parameters = @{
        Method = $Method
        Uri = $Uri
        Credential = $credential
        Authentication = 'Basic'
        AllowUnencryptedAuthentication = $true
        SkipHttpErrorCheck = $true
    }
    if ($null -ne $Body) {
        $parameters.ContentType = 'application/vnd.ogc.sld+xml'
        $parameters.Body = $Body
    }
    $response = Invoke-WebRequest @parameters
    if ($response.StatusCode -notin 200, 201) { throw "GeoServer $Method $Uri failed with HTTP $($response.StatusCode)" }
    return $response
}

$records = @()
foreach ($asset in $updates) {
    $stylePath = Join-Path (Split-Path $manifestPath) ([string]$asset.styleFile)
    if (-not (Test-Path -LiteralPath $stylePath -PathType Leaf)) { throw "Missing style artifact: $stylePath" }
    $styleSha256 = (Get-FileHash -LiteralPath $stylePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($styleSha256 -ne $asset.styleSha256) { throw "Style checksum mismatch: $($asset.style)" }
    $sld = Get-Content -Raw -LiteralPath $stylePath
    [xml]$expectedXml = $sld
    $expectedEntries = @($expectedXml.SelectNodes("//*[local-name()='ColorMapEntry']"))
    if ($expectedEntries.Count -ne $asset.legend.legend_classes.Count) { throw "Style class count mismatch: $($asset.style)" }

    $uri = "$baseUrl/$($asset.style).sld"
    $before = Invoke-StyleRequest -Method Get -Uri $uri
    [IO.File]::WriteAllText((Join-Path $evidenceDirectory "$($asset.style)-before.sld"), $before.Content, [Text.UTF8Encoding]::new($false))
    $response = Invoke-StyleRequest -Method Put -Uri $uri -Body $sld
    $after = Invoke-StyleRequest -Method Get -Uri $uri
    [IO.File]::WriteAllText((Join-Path $evidenceDirectory "$($asset.style)-after.sld"), $after.Content, [Text.UTF8Encoding]::new($false))

    [xml]$actualXml = $after.Content
    $actualEntries = @($actualXml.SelectNodes("//*[local-name()='ColorMapEntry']"))
    if ($actualEntries.Count -ne $expectedEntries.Count) { throw "GeoServer class count mismatch: $($asset.style)" }
    for ($index = 0; $index -lt $expectedEntries.Count; $index++) {
        foreach ($attribute in 'color', 'quantity', 'label', 'opacity') {
            if ($actualEntries[$index].GetAttribute($attribute) -ne $expectedEntries[$index].GetAttribute($attribute)) {
                throw "GeoServer style mismatch: $($asset.style) class $index attribute $attribute"
            }
        }
    }
    $records += [ordered]@{
        semanticKey = [string]$asset.semanticKey
        style = [string]$asset.style
        styleSha256 = $styleSha256
        legendSource = [string]$asset.legend.source
        legendSourceVersion = [string]$asset.legend.source_version
        refreshStatus = $response.StatusCode
    }
}

$result = [ordered]@{
    timestampUtc = [DateTime]::UtcNow.ToString('o')
    legendContract = [string]$manifest.legendContract
    styleIdentityPreserved = 'YES'
    records = $records
}
$result | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $evidenceDirectory 'style-refresh-result.json') -Encoding utf8
$result | ConvertTo-Json -Depth 5
