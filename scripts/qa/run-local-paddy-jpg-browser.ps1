[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$OutputDirectory,
    [switch]$ExpectFailure,
    [switch]$Headless,
    [int]$CdpPort = 9267
)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$outputPath = [IO.Path]::GetFullPath($OutputDirectory)
if (-not $outputPath.StartsWith((Join-Path $root '.runtime') + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Evidence must remain under this checkout .runtime.'
}
if (Get-NetTCPConnection -LocalPort $CdpPort -State Listen -ErrorAction SilentlyContinue) { throw 'QA browser port occupied.' }
$chrome = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$credential = Join-Path $root '.runtime\phase4a-admin-auth-close\20260823-175815\ADMIN_LOCAL_QA_PASSWORD.dpapi.clixml'
$secure = Import-Clixml -LiteralPath $credential
$pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
New-Item -ItemType Directory -Force -Path $outputPath | Out-Null
$process = $null
try {
    $env:SMART_RICE_E2E_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    $env:SMART_RICE_E2E_OUTPUT_DIR = $outputPath
    $env:SMART_RICE_CDP_PORT = [string]$CdpPort
    $env:SMART_RICE_JPG_EXPECT_FAILURE = $ExpectFailure.ToString()
    $env:SMART_RICE_PROJECT_ROOT = $root
    $arguments = @('--disable-gpu-sandbox', '--use-angle=swiftshader',
        '--disable-background-networking', '--disable-component-update', '--disable-extensions',
        '--no-first-run', '--no-default-browser-check', '--window-size=1440,1000',
        "--remote-debugging-port=$CdpPort", "--user-data-dir=`"$(Join-Path $outputPath 'chrome-profile')`"", 'about:blank')
    if ($Headless) { $arguments = @('--headless=new') + $arguments }
    $process = Start-Process -FilePath $chrome -ArgumentList $arguments -PassThru
    $deadline = (Get-Date).AddSeconds(20)
    do {
        Start-Sleep -Milliseconds 200
        try { $ready = Invoke-RestMethod "http://127.0.0.1:$CdpPort/json/version" -TimeoutSec 1 } catch { $ready = $null }
    } while (-not $ready -and (Get-Date) -lt $deadline)
    if (-not $ready) { throw 'QA Chrome startup failed.' }
    & node (Join-Path $PSScriptRoot 'local-paddy-jpg-browser.mjs')
    if ($LASTEXITCODE -ne 0) { throw 'JPG browser gate failed; inspect local evidence.' }
} finally {
    $env:SMART_RICE_E2E_PASSWORD = $null
    $env:SMART_RICE_E2E_OUTPUT_DIR = $null
    $env:SMART_RICE_CDP_PORT = $null
    $env:SMART_RICE_JPG_EXPECT_FAILURE = $null
    $env:SMART_RICE_PROJECT_ROOT = $null
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    if ($process -and -not $process.HasExited) { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue }
}
