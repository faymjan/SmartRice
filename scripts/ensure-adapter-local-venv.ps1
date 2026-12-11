#Requires -Version 7.0
[CmdletBinding()]
param(
    [switch]$Bootstrap,
    [switch]$ForceRebuild,
    [string]$BasePython,
    [string]$VenvPath,
    [string]$ProjectRoot = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ProjectRoot = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
} else {
    [IO.Path]::GetFullPath($ProjectRoot)
}
$AdapterRoot = Join-Path $ProjectRoot 'rice-algorithms-server'
$RequirementsFile = Join-Path $AdapterRoot 'requirements.txt'
. (Join-Path $PSScriptRoot 'canonical-runtime-pins.ps1')
$Contract = Import-AdapterLocalRuntimeContract
if ([string]::IsNullOrWhiteSpace($VenvPath)) {
    $VenvPath = Join-Path $ProjectRoot $Contract.VenvRelativePath
}
$VenvPath = [IO.Path]::GetFullPath($VenvPath)
$VenvParent = Split-Path -Parent $VenvPath
$ManifestPath = Join-Path $ProjectRoot '.runtime\adapter-local\venv-manifest.json'

function Invoke-CheckedPython {
    param(
        [Parameter(Mandatory = $true)][string]$Python,
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [Parameter(Mandatory = $true)][string]$FailureMessage
    )

    & $Python @Arguments
    if ($LASTEXITCODE -ne 0) { throw $FailureMessage }
}

function Assert-AdapterVenv {
    param([Parameter(Mandatory = $true)][string]$Path)

    $python = Join-Path $Path 'Scripts\python.exe'
    $config = Join-Path $Path 'pyvenv.cfg'
    if (-not (Test-Path -LiteralPath $python -PathType Leaf) -or
        -not (Test-Path -LiteralPath $config -PathType Leaf)) {
        throw "Adapter venv is incomplete: $Path"
    }

    Invoke-CheckedPython -Python $python -Arguments @(
        '-X', 'utf8', '-c',
        'import sys; assert sys.version_info >= (3, 11), sys.version'
    ) -FailureMessage 'Adapter venv Python version gate failed.'
    Invoke-CheckedPython -Python $python -Arguments @(
        '-X', 'utf8', '-m', 'pip', 'check'
    ) -FailureMessage 'Adapter venv pip check failed.'
    Invoke-CheckedPython -Python $python -Arguments @(
        '-X', 'utf8', '-c',
        "import importlib; [importlib.import_module(name) for name in ('fastapi','uvicorn','httpx','pydantic','yaml','redis','numpy','rasterio','geopandas','shapely','sklearn','skimage','cv2','PIL','asyncpg','psycopg2','sqlalchemy','boto3','rioxarray','pystac_client','rq')]"
    ) -FailureMessage 'Adapter venv core import gate failed.'
    Invoke-CheckedPython -Python $python -Arguments @(
        '-X', 'utf8', '-m', 'uvicorn', '--version'
    ) -FailureMessage 'Adapter venv uvicorn CLI gate failed.'
}

function Get-AdapterVenvFingerprint {
    param([Parameter(Mandatory)][string]$Path)
    $python = Join-Path $Path 'Scripts\python.exe'
    $config = Join-Path $Path 'pyvenv.cfg'
    if (-not (Test-Path -LiteralPath $python -PathType Leaf) -or
        -not (Test-Path -LiteralPath $config -PathType Leaf) -or
        -not (Test-Path -LiteralPath $RequirementsFile -PathType Leaf)) {
        throw "Adapter venv fingerprint inputs are incomplete: $Path"
    }
    $pythonVersion = (& $python '-X' 'utf8' '-c' 'import sys; print(".".join(map(str,sys.version_info[:3])))').Trim()
    if ($LASTEXITCODE -ne 0 -or $pythonVersion -notmatch '^3\.(1[1-9]|[2-9][0-9])\.\d+$') {
        throw 'Adapter venv Python version gate failed.'
    }
    return [ordered]@{
        venvPath = [IO.Path]::GetFullPath($Path)
        pythonExecutableSha256 = (Get-FileHash -LiteralPath $python -Algorithm SHA256).Hash.ToLowerInvariant()
        pythonVersion = $pythonVersion
        requirementsSha256 = (Get-FileHash -LiteralPath $RequirementsFile -Algorithm SHA256).Hash.ToLowerInvariant()
        pyvenvConfigSha256 = (Get-FileHash -LiteralPath $config -Algorithm SHA256).Hash.ToLowerInvariant()
    }
}

function Save-AdapterVenvManifest {
    param([Parameter(Mandatory)][string]$Path)
    $fingerprint = Get-AdapterVenvFingerprint -Path $Path
    $python = Join-Path $Path 'Scripts\python.exe'
    $uvicornVersion = (& $python '-X' 'utf8' '-m' 'uvicorn' '--version') -join ' '
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($uvicornVersion)) {
        throw 'Adapter venv uvicorn version inventory failed.'
    }
    $fingerprint.criticalImportsStatus = 'PASS'
    $fingerprint.uvicornVersion = $uvicornVersion.Trim()
    $fingerprint.generatedAt = (Get-Date).ToUniversalTime().ToString('o')
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $ManifestPath) | Out-Null
    $temporaryPath = "$ManifestPath.$([Guid]::NewGuid().ToString('N')).tmp"
    try {
        [IO.File]::WriteAllText($temporaryPath, ($fingerprint | ConvertTo-Json -Depth 4), [Text.UTF8Encoding]::new($false))
        Move-Item -LiteralPath $temporaryPath -Destination $ManifestPath -Force
    }
    finally { if (Test-Path -LiteralPath $temporaryPath) { Remove-Item -LiteralPath $temporaryPath -Force } }
}

function Get-AdapterVenvFastGateResult {
    param([Parameter(Mandatory)][string]$Path)
    if (-not (Test-Path -LiteralPath $ManifestPath -PathType Leaf)) {
        return [pscustomobject]@{ Hit = $false; FirstDivergence = 'adapter.venv.manifest.missing'; Reason = 'Venv manifest is missing.' }
    }
    try {
        $manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
        $fingerprint = Get-AdapterVenvFingerprint -Path $Path
        foreach ($key in $fingerprint.Keys) {
            if ([string]$manifest.$key -ne [string]$fingerprint[$key]) {
                return [pscustomobject]@{ Hit = $false; FirstDivergence = "adapter.venv.fingerprint.$key"; Reason = 'Manifest fingerprint differs from the current venv.' }
            }
        }
        if ([string]$manifest.criticalImportsStatus -ne 'PASS' -or
            [string]::IsNullOrWhiteSpace([string]$manifest.uvicornVersion)) {
            return [pscustomobject]@{ Hit = $false; FirstDivergence = 'adapter.venv.manifest.validation'; Reason = 'Manifest lacks a passing import or uvicorn validation.' }
        }
        $python = Join-Path $Path 'Scripts\python.exe'
        Invoke-CheckedPython -Python $python -Arguments @(
            '-X', 'utf8', '-c',
            'import fastapi, uvicorn, redis, rasterio; from pathlib import Path; import sys; assert Path(sys.executable).is_file()'
        ) -FailureMessage 'Adapter venv minimal import gate failed.'
        return [pscustomobject]@{ Hit = $true; FirstDivergence = ''; Reason = '' }
    } catch {
        return [pscustomobject]@{ Hit = $false; FirstDivergence = 'adapter.venv.minimal-import'; Reason = $_.Exception.Message }
    }
}

if (Test-Path -LiteralPath $VenvPath -PathType Container) {
    try {
        $fastGate = Get-AdapterVenvFastGateResult -Path $VenvPath
        if ($fastGate.Hit) {
            Write-Host 'ADAPTER_VENV_FAST_PATH=HIT'
            Write-Host 'FULL_PIP_CHECK_ON_UNCHANGED_VENV=NO'
        }
        else {
            Write-Host 'ADAPTER_VENV_FAST_PATH=MISS'
            Write-Host "ADAPTER_VENV_FAST_PATH_FIRST_DIVERGENCE=$($fastGate.FirstDivergence)"
            Write-Host "ADAPTER_VENV_FAST_PATH_MISS_REASON=$($fastGate.Reason)"
            Assert-AdapterVenv -Path $VenvPath
            Save-AdapterVenvManifest -Path $VenvPath
        }
        Write-Host "ADAPTER_VENV_PATH=$VenvPath"
        Write-Host 'ADAPTER_VENV_GATE=PASS'
        return
    }
    catch {
        if (-not ($Bootstrap -and $ForceRebuild)) {
            throw "Formal Adapter venv is damaged. Rebuild explicitly with: pwsh -NoProfile -File `"$PSCommandPath`" -Bootstrap -ForceRebuild"
        }
    }
}
elseif (-not $Bootstrap) {
    throw "Formal Adapter venv is missing. Create it explicitly with: pwsh -NoProfile -File `"$PSCommandPath`" -Bootstrap"
}

if ([string]::IsNullOrWhiteSpace($BasePython)) {
    $pythonCommand = Get-Command python.exe -ErrorAction Stop
    $BasePython = $pythonCommand.Source
}
$BasePython = [IO.Path]::GetFullPath($BasePython)
if (-not (Test-Path -LiteralPath $BasePython -PathType Leaf)) {
    throw "Base Python is missing: $BasePython"
}
if (-not (Test-Path -LiteralPath $RequirementsFile -PathType Leaf)) {
    throw "Adapter requirements file is missing: $RequirementsFile"
}

New-Item -ItemType Directory -Force -Path $VenvParent | Out-Null
$buildPath = Join-Path $VenvParent ('.adapter-local-building-' + [Guid]::NewGuid().ToString('N'))
$backupPath = $null
$previousPythonUtf8 = [Environment]::GetEnvironmentVariable('PYTHONUTF8', 'Process')
try {
    [Environment]::SetEnvironmentVariable('PYTHONUTF8', '1', 'Process')
    $env:SMART_RICE_ADAPTER_REQUIREMENTS = $RequirementsFile
    Invoke-CheckedPython -Python $BasePython -Arguments @(
        '-X', 'utf8', '-c',
        "import os; from pathlib import Path; Path(os.environ['SMART_RICE_ADAPTER_REQUIREMENTS']).read_text(encoding='utf-8')"
    ) -FailureMessage 'Adapter requirements UTF-8 read gate failed.'
    Invoke-CheckedPython -Python $BasePython -Arguments @(
        '-X', 'utf8', '-m', 'venv', $buildPath
    ) -FailureMessage 'Adapter venv creation failed.'

    $buildPython = Join-Path $buildPath 'Scripts\python.exe'
    Invoke-CheckedPython -Python $buildPython -Arguments @(
        '-X', 'utf8', '-m', 'pip', 'install', '--requirement', $RequirementsFile
    ) -FailureMessage 'Adapter requirements installation failed.'
    Assert-AdapterVenv -Path $buildPath

    if (Test-Path -LiteralPath $VenvPath) {
        $backupPath = Join-Path $VenvParent ('.adapter-local-replaced-' + (Get-Date -Format 'yyyyMMddHHmmss'))
        Move-Item -LiteralPath $VenvPath -Destination $backupPath
    }
    Move-Item -LiteralPath $buildPath -Destination $VenvPath
    try {
        Assert-AdapterVenv -Path $VenvPath
        Save-AdapterVenvManifest -Path $VenvPath
    }
    catch {
        $failedPath = Join-Path $VenvParent ('.adapter-local-failed-' + (Get-Date -Format 'yyyyMMddHHmmss'))
        Move-Item -LiteralPath $VenvPath -Destination $failedPath
        if ($backupPath) { Move-Item -LiteralPath $backupPath -Destination $VenvPath }
        throw
    }
}
finally {
    [Environment]::SetEnvironmentVariable('PYTHONUTF8', $previousPythonUtf8, 'Process')
    [Environment]::SetEnvironmentVariable('SMART_RICE_ADAPTER_REQUIREMENTS', $null, 'Process')
}

Write-Host 'ADAPTER_REQUIREMENTS_UTF8_GATE=PASS'
Write-Host "ADAPTER_VENV_PATH=$VenvPath"
Write-Host 'ADAPTER_VENV_GATE=PASS'
