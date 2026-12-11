[CmdletBinding()]
param(
    [int]$Port = 8082
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'local-secret-store.ps1')

$resultPath = Join-Path $ProjectRoot '.runtime\2026-sh-data-refresh\materialization\materialization-result.json'
if (-not (Test-Path -LiteralPath $resultPath -PathType Leaf)) {
    throw "Missing materialization evidence: $resultPath"
}
$materialization = Get-Content -Raw -LiteralPath $resultPath | ConvertFrom-Json
$evidenceDirectory = Join-Path $ProjectRoot '.runtime\2026-sh-data-refresh\geoserver-metadata'
New-Item -ItemType Directory -Force -Path $evidenceDirectory | Out-Null

$secretDirectory = Get-SmartRiceLocalSecretStore -ProjectRoot $ProjectRoot -EnsureExists
$secretPath = Join-Path $secretDirectory 'GEOSERVER_LOCAL_PASSWORD.dpapi.clixml'
if (-not (Test-Path -LiteralPath $secretPath -PathType Leaf)) {
    throw "Missing local GeoServer credential: $secretPath"
}
$credential = [pscredential]::new('admin', (Import-Clixml -LiteralPath $secretPath))
$baseUrl = "http://127.0.0.1:$Port/geoserver"
$workspace = 'paddy_condition'
$semanticStores = [ordered]@{
    grainProteinContent = 'paddy_2026_grainProteinContent'
    bootingLai = 'paddy_2026_bootingLai'
    jointingLai = 'paddy_2026_jointingLai'
    bootingLna = 'paddy_2026_bootingLna'
    jointingLna = 'paddy_2026_jointingLna'
    yield = 'paddy_2026_yield'
}

function Invoke-GeoServer([string]$Method, [string]$Uri, [object]$Body = $null) {
    $parameters = @{
        Method = $Method
        Uri = $Uri
        Credential = $credential
        Authentication = 'Basic'
        AllowUnencryptedAuthentication = $true
        SkipHttpErrorCheck = $true
    }
    if ($null -ne $Body) {
        $parameters.ContentType = 'application/json'
        $parameters.Body = $Body | ConvertTo-Json -Compress -Depth 8
    }
    $response = Invoke-WebRequest @parameters
    if ($response.StatusCode -notin 200, 201) {
        throw "GeoServer $Method $Uri failed with HTTP $($response.StatusCode)"
    }
    return $response
}

function Get-Bounds([object]$Box) {
    return [ordered]@{
        minx = [double]$Box.minx
        miny = [double]$Box.miny
        maxx = [double]$Box.maxx
        maxy = [double]$Box.maxy
        crs = 'EPSG:4326'
    }
}

$reload = Invoke-GeoServer -Method Post -Uri "$baseUrl/rest/reload"
$records = @()
foreach ($semanticKey in $semanticStores.Keys) {
    $store = $semanticStores[$semanticKey]
    $file = @($materialization.files | Where-Object { $_.semanticKey -eq $semanticKey })
    if ($file.Count -ne 1) { throw "Expected one materialized source for $semanticKey" }
    $sourceBounds = $file[0].metadata.bounds
    $bounds = [ordered]@{
        minx = [double]$sourceBounds[0]
        miny = [double]$sourceBounds[1]
        maxx = [double]$sourceBounds[2]
        maxy = [double]$sourceBounds[3]
        crs = 'EPSG:4326'
    }
    $coverageUri = "$baseUrl/rest/workspaces/$workspace/coveragestores/$store/coverages/$store.json"
    $storeUri = "$baseUrl/rest/workspaces/$workspace/coveragestores/$store.json"
    $before = (Invoke-GeoServer -Method Get -Uri $coverageUri).Content | ConvertFrom-Json
    $storeConfig = (Invoke-GeoServer -Method Get -Uri $storeUri).Content | ConvertFrom-Json
    $updateBody = @{ coverage = @{ nativeBoundingBox = $bounds; latLonBoundingBox = $bounds } }
    $update = Invoke-GeoServer -Method Put -Uri $coverageUri -Body $updateBody
    $after = (Invoke-GeoServer -Method Get -Uri $coverageUri).Content | ConvertFrom-Json
    $actual = Get-Bounds $after.coverage.nativeBoundingBox
    foreach ($axis in 'minx', 'miny', 'maxx', 'maxy') {
        if ([math]::Abs($actual[$axis] - $bounds[$axis]) -gt 0.000000001) {
            throw "Native bounds mismatch for $store axis $axis"
        }
    }
    $expectedSuffix = "/2026_SH_data/2026SH_Data/Whole_Shanghai/$($file[0].filename)"
    $url = [string]$storeConfig.coverageStore.url
    if (-not $url.Replace('\', '/').EndsWith($expectedSuffix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Canonical GeoServer URL changed or is invalid for $store"
    }
    $records += [ordered]@{
        semanticKey = $semanticKey
        store = $store
        coverage = [string]$after.coverage.name
        sourceFilename = [string]$file[0].filename
        canonicalUrl = $url
        beforeNativeBounds = Get-Bounds $before.coverage.nativeBoundingBox
        afterNativeBounds = $actual
        afterLatLonBounds = Get-Bounds $after.coverage.latLonBoundingBox
        refreshStatus = $update.StatusCode
    }
}

$result = [ordered]@{
    timestampUtc = [DateTime]::UtcNow.ToString('o')
    geoserverCatalogReload = $reload.StatusCode
    geoserverStoreNamePreserved = 'YES'
    geoserverLayerNamePreserved = 'YES'
    geoserverCanonicalUrlPreserved = 'YES'
    geoserverBoundsRefreshRequired = 'YES'
    records = $records
}
$result | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $evidenceDirectory 'metadata-refresh-result.json') -Encoding utf8
$result | ConvertTo-Json -Depth 8
