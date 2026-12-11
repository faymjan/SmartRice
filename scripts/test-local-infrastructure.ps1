[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local-runtime-process.ps1')

$dependencies = @(
    @{ Label='POSTGRES'; Port=5432 },
    @{ Label='REDIS'; Port=6379 },
    @{ Label='OBJECT_STORAGE'; Port=19000 },
    @{ Label='GEOSERVER'; Port=8080 }
)
$failed = @()
foreach ($dependency in $dependencies) {
    if (Test-LocalTcpPort -Port ([int]$dependency.Port)) {
        Write-Host "$($dependency.Label)_$($dependency.Port)=PASS"
    }
    else {
        Write-Host "$($dependency.Label)_$($dependency.Port)=FAIL"
        $failed += $dependency
    }
}
if ($failed.Count -ne 0) {
    throw "Local infrastructure precheck failed for $($failed.Label -join ', ')."
}
