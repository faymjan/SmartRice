[CmdletBinding()]
param([switch]$PassThru)

$ErrorActionPreference = 'Stop'
$ensureScript = Join-Path $PSScriptRoot 'ensure-canonical-local-runtimes.ps1'
& $ensureScript -PassThru:$PassThru
