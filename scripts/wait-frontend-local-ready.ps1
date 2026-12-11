[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)][int]$FrontendPort = 16539,
    [ValidateRange(1, 300)][int]$TimeoutSeconds = 60,
    [ValidateRange(100, 5000)][int]$PollMilliseconds = 500
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local-runtime-process.ps1')

Write-Host "FRONTEND_$($FrontendPort)_WAITING=YES"
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$nextHeartbeat = (Get-Date).AddSeconds(2)
$attempt = 0
do {
    $attempt++
    $listener = Get-LocalPortListener -Port $FrontendPort
    if ($listener -and (Test-LocalTcpPort -Port $FrontendPort -TimeoutMilliseconds $PollMilliseconds)) {
        try {
            $response = Invoke-WebRequest -Uri "http://127.0.0.1:$FrontendPort/" `
                -TimeoutSec ([Math]::Max(1, [Math]::Ceiling($PollMilliseconds / 1000))) `
                -SkipHttpErrorCheck
            if ($response.StatusCode -eq 200) {
                Write-Host "FRONTEND_$($FrontendPort)_READY=YES"
                return
            }
        }
        catch { }
    }
    if ((Get-Date) -ge $nextHeartbeat) {
        Write-Host "FRONTEND_$($FrontendPort)_WAITING port=$FrontendPort health=starting attempt=$attempt"
        $nextHeartbeat = (Get-Date).AddSeconds(2)
    }
    Start-Sleep -Milliseconds $PollMilliseconds
} while ((Get-Date) -lt $deadline)

Write-Host "FRONTEND_$($FrontendPort)_READY=NO"
throw "Frontend $FrontendPort did not become ready within $TimeoutSeconds seconds."
