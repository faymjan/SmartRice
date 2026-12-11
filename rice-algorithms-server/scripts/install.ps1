#Requires -Version 5.1
# Setup local venv and dependencies
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$py = $null
foreach ($candidate in @("py -3.12", "py -3.11", "python")) {
    try {
        $null = Invoke-Expression "$candidate --version" 2>$null
        if ($LASTEXITCODE -eq 0) {
            $py = $candidate
            break
        }
    } catch {
    }
}
if (-not $py) {
    Write-Error "Python 3.11+ not found."
    exit 1
}

$VenvDir = Join-Path $Root ".venv"
if (-not (Test-Path -LiteralPath $VenvDir)) {
    Write-Host "Creating .venv ..."
    Invoke-Expression "$py -m venv `"$VenvDir`""
}

$PythonExe = Join-Path $VenvDir "Scripts\python.exe"
$PipExe = Join-Path $VenvDir "Scripts\pip.exe"
$Requirements = Join-Path $Root "requirements.txt"

Write-Host "Installing dependencies ..."
& $PythonExe -m pip install -U pip
& $PipExe install -r $Requirements

# 可选：清掉陈旧字节码，避免重构后 import 到过期 .pyc
& (Join-Path $PSScriptRoot "clean-pycache.ps1")

Write-Host "Done. Configure application.yml if needed, then: scripts\run.ps1"
