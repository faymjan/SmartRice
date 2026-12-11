param([Parameter(Mandatory=$true)][string]$CredentialRoot, [Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference = 'Stop'

$repositoryRoot = [IO.Path]::GetFullPath($CredentialRoot)
$outputDirectory = [IO.Path]::GetFullPath($OutputDirectory)
$allowedPrefix = (Join-Path $repositoryRoot '.runtime') + [IO.Path]::DirectorySeparatorChar
if (-not $outputDirectory.StartsWith($allowedPrefix, [StringComparison]::OrdinalIgnoreCase)) { throw 'QA output must be under the credential repository .runtime.' }
$profileDirectory = Join-Path $outputDirectory 'chrome-profile'
$credentialPath = Join-Path $repositoryRoot '.runtime\phase4a-admin-auth-close\20260823-175815\ADMIN_LOCAL_QA_PASSWORD.dpapi.clixml'
$runnerPath = Join-Path $PSScriptRoot 'paddy-legend-browser.mjs'
$chromePath = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$cdpPort = 9264
if (Get-NetTCPConnection -LocalPort $cdpPort -State Listen -ErrorAction SilentlyContinue) { throw 'QA CDP port already occupied; refusing to attach to an unrelated browser.' }

if (-not (Test-Path -LiteralPath $credentialPath -PathType Leaf)) { throw 'Local QA credential unavailable' }
if (-not (Test-Path -LiteralPath $chromePath -PathType Leaf)) { throw 'Chrome unavailable' }

New-Item -ItemType Directory -Path $profileDirectory -Force | Out-Null
$securePassword = Import-Clixml -LiteralPath $credentialPath
$passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
$chromeProcess = $null
try {
    $env:SMART_RICE_E2E_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
    $env:SMART_RICE_E2E_OUTPUT_DIR = $outputDirectory
    $env:SMART_RICE_CDP_PORT = [string]$cdpPort
    $chromeArguments = @(
        '--headless=new', '--disable-gpu-sandbox', '--use-angle=swiftshader',
        '--disable-background-networking', '--disable-component-update', '--disable-default-apps',
        '--disable-extensions', '--disable-sync', '--no-first-run', '--no-default-browser-check',
        '--window-size=1440,900', "--remote-debugging-port=$cdpPort",
        "--user-data-dir=$profileDirectory", 'about:blank'
    )
    $chromeProcess = Start-Process -FilePath $chromePath -ArgumentList $chromeArguments -WindowStyle Hidden -PassThru
    $deadline = (Get-Date).AddSeconds(20)
    do {
        Start-Sleep -Milliseconds 200
        try { $ready = Invoke-RestMethod -Uri "http://127.0.0.1:$cdpPort/json/version" -TimeoutSec 1 } catch { $ready = $null }
    } while (-not $ready -and (Get-Date) -lt $deadline)
    if (-not $ready) { throw 'Chrome DevTools endpoint did not start' }
    & node $runnerPath
    exit $LASTEXITCODE
}
finally {
    $env:SMART_RICE_E2E_PASSWORD = $null
    $env:SMART_RICE_E2E_OUTPUT_DIR = $null
    $env:SMART_RICE_CDP_PORT = $null
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
    if ($chromeProcess -and -not $chromeProcess.HasExited) {
        Stop-Process -Id $chromeProcess.Id -Force -ErrorAction SilentlyContinue
    }
}
