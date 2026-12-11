[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$CredentialRoot,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [int]$FrontendPort = 16542,
    [int]$CdpPort = 9266
)
$ErrorActionPreference = 'Stop'
$credentialRoot = [IO.Path]::GetFullPath($CredentialRoot)
$outputDirectory = [IO.Path]::GetFullPath($OutputDirectory)
$credentialPath = Join-Path $credentialRoot '.runtime\phase4a-admin-auth-close\20260823-175815\ADMIN_LOCAL_QA_PASSWORD.dpapi.clixml'
$profileDirectory = Join-Path $outputDirectory 'chrome-profile'
$chromePath = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$runnerPath = Join-Path $PSScriptRoot 'profile-paddy-runtime.mjs'
if (Get-NetTCPConnection -LocalPort $CdpPort -State Listen -ErrorAction SilentlyContinue) { throw 'QA CDP port is occupied' }
if (-not (Test-Path -LiteralPath $credentialPath -PathType Leaf)) { throw 'Local QA credential unavailable' }
if (-not (Test-Path -LiteralPath $chromePath -PathType Leaf)) { throw 'Chrome unavailable' }
New-Item -ItemType Directory -Path $profileDirectory -Force | Out-Null
$securePassword = Import-Clixml -LiteralPath $credentialPath
$passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
$chromeProcess = $null
try {
    $env:SMART_RICE_E2E_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
    $env:SMART_RICE_E2E_OUTPUT_DIR = $outputDirectory
    $env:SMART_RICE_CDP_PORT = [string]$CdpPort
    $env:SMART_RICE_FRONTEND_URL = "http://127.0.0.1:$FrontendPort"
    $arguments = @(
        '--headless=new', '--disable-gpu-sandbox', '--use-angle=swiftshader',
        '--disable-background-networking', '--disable-component-update', '--disable-default-apps',
        '--disable-extensions', '--disable-sync', '--no-first-run', '--no-default-browser-check',
        '--window-size=1440,900', "--remote-debugging-port=$CdpPort",
        "--user-data-dir=$profileDirectory", 'about:blank'
    )
    $chromeProcess = Start-Process -FilePath $chromePath -ArgumentList $arguments -WindowStyle Hidden -PassThru
    $deadline = (Get-Date).AddSeconds(20)
    do {
        Start-Sleep -Milliseconds 200
        try { $ready = Invoke-RestMethod -Uri "http://127.0.0.1:$CdpPort/json/version" -TimeoutSec 1 } catch { $ready = $null }
    } while (-not $ready -and (Get-Date) -lt $deadline)
    if (-not $ready) { throw 'Chrome DevTools endpoint did not start' }
    & node $runnerPath
    if ($LASTEXITCODE -ne 0) { throw "Paddy runtime profiler failed with exit code $LASTEXITCODE" }
}
finally {
    $env:SMART_RICE_E2E_PASSWORD = $null
    $env:SMART_RICE_E2E_OUTPUT_DIR = $null
    $env:SMART_RICE_CDP_PORT = $null
    $env:SMART_RICE_FRONTEND_URL = $null
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
    if ($chromeProcess -and -not $chromeProcess.HasExited) {
        Stop-Process -Id $chromeProcess.Id -Force -ErrorAction SilentlyContinue
    }
}
