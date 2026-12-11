#Requires -Version 7.0

Set-StrictMode -Version Latest

function Import-CanonicalRuntimePins {
    [CmdletBinding()]
    param(
        [string]$ProjectRoot = ([IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))),
        [string]$PinsPath
    )

    if ([string]::IsNullOrWhiteSpace($PinsPath)) {
        $PinsPath = Join-Path $ProjectRoot 'rice-algorithms-server\config\canonical-runtime-pins.json'
    }
    $PinsPath = [IO.Path]::GetFullPath($PinsPath)
    if (-not (Test-Path -LiteralPath $PinsPath -PathType Leaf)) {
        throw "Canonical runtime pin source is missing: $PinsPath"
    }

    $pins = Get-Content -LiteralPath $PinsPath -Raw -Encoding utf8 | ConvertFrom-Json
    if ([int]$pins.schemaVersion -ne 1 -or
        [string]::IsNullOrWhiteSpace([string]$pins.sourceRepository)) {
        throw 'Canonical runtime pin source schema is invalid.'
    }

    foreach ($name in @('cultivation', 'm3m', 'rgb', 'satellite')) {
        $pin = $pins.services.PSObject.Properties[$name].Value
        if ($null -eq $pin -or [string]$pin.integrationStatus -ne 'ACTIVE' -or
            [string]$pin.sourceCommit -notmatch '^[0-9a-f]{40}$' -or
            [string]$pin.manifestFingerprint -notmatch '^[0-9a-f]{64}$' -or
            [string]::IsNullOrWhiteSpace([string]$pin.localRuntimeDirectory)) {
            throw "Canonical runtime pin is invalid for active service: $name"
        }
    }
    if ([string]$pins.services.phenology.integrationStatus -ne 'NOT_APPLICABLE' -or
        $null -ne $pins.services.phenology.sourceCommit -or
        $null -ne $pins.services.phenology.manifestFingerprint) {
        throw 'Phenology must remain explicitly unpinned while it is not consumed by Smart Rice.'
    }
    return $pins
}

function Import-CanonicalLocalRuntimeContract {
    [CmdletBinding()]
    param(
        [string]$ContractPath = (Join-Path $PSScriptRoot 'canonical-local-runtime-contract.psd1'),
        [string]$PinsPath
    )

    $contract = Import-PowerShellDataFile -LiteralPath $ContractPath
    $requiresPins = @($contract.Services | Where-Object {
        -not [string]::IsNullOrWhiteSpace([string]$_.PinKey)
    }).Count -gt 0
    if (-not $requiresPins) { return $contract }

    $projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
    $pins = Import-CanonicalRuntimePins -ProjectRoot $projectRoot -PinsPath $PinsPath
    $contract.SourceRepo = [string]$pins.sourceRepository
    foreach ($service in $contract.Services) {
        $pinKey = [string]$service.PinKey
        $pin = $pins.services.PSObject.Properties[$pinKey].Value
        if ($null -eq $pin) { throw "Canonical runtime PinKey is unknown: $pinKey" }
        $service.SourceCommit = [string]$pin.sourceCommit
        $service.ManifestFingerprint = [string]$pin.manifestFingerprint
        $service.RuntimeRoot = [IO.Path]::GetFullPath((Join-Path `
            ([string]$contract.RuntimeBaseRoot) ([string]$pin.localRuntimeDirectory)))
    }
    return $contract
}

function Import-AdapterLocalRuntimeContract {
    [CmdletBinding()]
    param(
        [string]$ContractPath = (Join-Path $PSScriptRoot 'adapter-local-runtime-contract.psd1'),
        [string]$PinsPath
    )

    $contract = Import-PowerShellDataFile -LiteralPath $ContractPath
    $projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
    $pins = Import-CanonicalRuntimePins -ProjectRoot $projectRoot -PinsPath $PinsPath
    $contract.Cultivation = @{
        SourceCommit = [string]$pins.services.cultivation.sourceCommit
        ContractFingerprint = [string]$pins.services.cultivation.manifestFingerprint
    }
    $contract.CanonicalRgb = @{
        SourceCommit = [string]$pins.services.rgb.sourceCommit
        ManifestFingerprint = [string]$pins.services.rgb.manifestFingerprint
    }
    return $contract
}
