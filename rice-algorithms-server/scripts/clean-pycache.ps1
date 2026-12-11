#Requires -Version 5.1
# 清理本仓库内全部 __pycache__ / *.pyc（已在 .gitignore，不进 Git）
# Python 下次 import 时会自动重建字节码缓存，无需手工“重建”。
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$dirs = @(Get-ChildItem -Path $Root -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue)
$pyc = @(Get-ChildItem -Path $Root -Recurse -File -Include "*.pyc","*.pyo" -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notmatch '[\\/]\.venv[\\/]' })

$removedDirs = 0
foreach ($d in $dirs) {
    if ($d.FullName -match '[\\/]\.venv[\\/]') { continue }
    Remove-Item -LiteralPath $d.FullName -Recurse -Force -ErrorAction SilentlyContinue
    $removedDirs++
}

$removedPyc = 0
foreach ($f in $pyc) {
    Remove-Item -LiteralPath $f.FullName -Force -ErrorAction SilentlyContinue
    $removedPyc++
}

Write-Host "Removed $removedDirs __pycache__ dir(s), $removedPyc .pyc/.pyo file(s)."
Write-Host "Bytecode will be recreated automatically on next import / uvicorn / pytest."
