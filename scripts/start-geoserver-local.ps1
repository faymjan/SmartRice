[CmdletBinding()]
param(
    [int]$Port = 8080,
    [string]$JavaPath = '',
    [string]$ProjectRoot = '',
    [switch]$PassThru
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = if ([string]::IsNullOrWhiteSpace($ProjectRoot)) { [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..')) } else { [IO.Path]::GetFullPath($ProjectRoot) }
. (Join-Path $PSScriptRoot 'local-runtime-jvm.ps1')
. (Join-Path $PSScriptRoot 'local-secret-store.ps1')
$RuntimeRoot = [IO.Path]::GetFullPath((Join-Path $ProjectRoot '.runtime\geoserver\2.28.5'))
$ExpectedPrefix = $ProjectRoot + [IO.Path]::DirectorySeparatorChar
if (-not $RuntimeRoot.StartsWith($ExpectedPrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Resolved GeoServer runtime is outside the project root.'
}

$Archive = Join-Path $RuntimeRoot 'downloads\geoserver-2.28.5-bin.zip'
$AppDir = Join-Path $RuntimeRoot 'app'
$DataDir = Join-Path $RuntimeRoot 'data'
$LogDir = Join-Path $RuntimeRoot 'logs'
$TempDir = Join-Path $RuntimeRoot 'temp'
$PidFile = Join-Path $RuntimeRoot 'geoserver.pid'
$SecretFile = Join-Path (Get-SmartRiceLocalSecretStore -ProjectRoot $ProjectRoot -EnsureExists) 'GEOSERVER_LOCAL_PASSWORD.dpapi.clixml'
$ExpectedArchiveBytes = 123042718L
$ExpectedArchiveSha256 = '77cdc75f94c017fd9b8b85273136ebe0056e8436658d610890a24ddb6f3e6620'

function Resolve-Java17 {
    if ([string]::IsNullOrWhiteSpace($JavaPath)) {
        $resolved = (Get-Command java -ErrorAction Stop).Source
    }
    else {
        $resolved = [IO.Path]::GetFullPath($JavaPath)
    }
    if (-not (Test-Path -LiteralPath $resolved -PathType Leaf)) {
        throw "Java executable not found: $resolved"
    }
    # Java writes its version banner to stderr. Treat that expected native
    # output as data rather than allowing ErrorActionPreference=Stop to turn
    # it into a terminating PowerShell error.
    $priorErrorActionPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $versionText = (& $resolved -version 2>&1 | Out-String)
    }
    finally {
        $ErrorActionPreference = $priorErrorActionPreference
    }
    if ($versionText -notmatch 'version "17(?:\.|\")') {
        throw "GeoServer 2.28.5 requires Java 17; detected: $($versionText.Trim())"
    }
    return $resolved
}

function Initialize-AppIfNeeded {
    $startJar = Join-Path $AppDir 'start.jar'
    if (Test-Path -LiteralPath $startJar -PathType Leaf) { return }
    if (-not (Test-Path -LiteralPath $Archive -PathType Leaf)) {
        throw "Official binary is missing. Place geoserver-2.28.5-bin.zip at: $Archive"
    }
    $item = Get-Item -LiteralPath $Archive
    $sha = (Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($item.Length -ne $ExpectedArchiveBytes -or $sha -ne $ExpectedArchiveSha256) {
        throw 'GeoServer archive does not match the Phase 4C validated official artifact.'
    }
    if (Test-Path -LiteralPath $AppDir) {
        $existing = @(Get-ChildItem -LiteralPath $AppDir -Force -ErrorAction SilentlyContinue)
        if ($existing.Count -gt 0) { throw "Partial/non-empty app directory requires manual review: $AppDir" }
    }
    else {
        New-Item -ItemType Directory -Path $AppDir | Out-Null
    }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [IO.Compression.ZipFile]::OpenRead($Archive)
    try {
        $rootWithSeparator = [IO.Path]::GetFullPath($AppDir) + [IO.Path]::DirectorySeparatorChar
        foreach ($entry in $zip.Entries) {
            $destination = [IO.Path]::GetFullPath((Join-Path $AppDir $entry.FullName))
            if (-not $destination.StartsWith($rootWithSeparator, [StringComparison]::OrdinalIgnoreCase)) {
                throw "Unsafe ZIP entry rejected: $($entry.FullName)"
            }
        }
    }
    finally {
        $zip.Dispose()
    }
    Expand-Archive -LiteralPath $Archive -DestinationPath $AppDir
}

function Import-LocalPassword {
    if (-not (Test-Path -LiteralPath $SecretFile -PathType Leaf)) {
        $legacyFile = Join-Path (Get-SmartRiceLegacySecretStore -ProjectRoot $ProjectRoot) 'GEOSERVER_LOCAL_PASSWORD.dpapi.clixml'
        if (Test-Path -LiteralPath $legacyFile -PathType Leaf) {
            if (-not (Test-SmartRiceDpapiSecretFile -Path $legacyFile)) { throw 'Invalid GeoServer DPAPI secret file.' }
            Copy-Item -LiteralPath $legacyFile -Destination $SecretFile -Force
        }
    }
    if (-not (Test-Path -LiteralPath $SecretFile -PathType Leaf)) { return $null }
    $secure = Import-Clixml -LiteralPath $SecretFile
    if ($secure -isnot [Security.SecureString]) { throw 'Invalid GeoServer DPAPI secret file.' }
    return $secure
}

function Set-PrivateAcl([string]$Path) {
    $acl = Get-Acl -LiteralPath $Path
    $acl.SetAccessRuleProtection($true, $false)
    @($acl.Access) | ForEach-Object { [void]$acl.RemoveAccessRule($_) }
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $rule = [Security.AccessControl.FileSystemAccessRule]::new($currentUser, 'FullControl', 'Allow')
    [void]$acl.AddAccessRule($rule)
    Set-Acl -LiteralPath $Path -AclObject $acl
}

$java = Resolve-Java17
$JvmTempRoot = Resolve-LocalRuntimeJvmTempRoot -ProjectRoot $ProjectRoot
$JvmArguments = @(Get-LocalRuntimeJvmArguments -ProjectRoot $ProjectRoot)
Initialize-AppIfNeeded
New-Item -ItemType Directory -Force -Path $LogDir, $TempDir, $JvmTempRoot | Out-Null
Write-Host "LOCAL_JVM_TEMP_ROOT=$JvmTempRoot"
Write-Host 'LOCAL_JVM_TEMP_CONTRACT=PASS'
$freshData = $false
if (-not (Test-Path -LiteralPath $DataDir)) {
    Copy-Item -LiteralPath (Join-Path $AppDir 'data_dir') -Destination $DataDir -Recurse
    $freshData = $true
}

$listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -First 1
$existingPid = if ($listener) { [int]$listener.OwningProcess } else { 0 }
$wasRunning = $existingPid -gt 0
$isProjectInstance = $false
if ($existingPid -gt 0) {
    $processInfo = Get-CimInstance Win32_Process -Filter "ProcessId=$existingPid" -ErrorAction SilentlyContinue
    $isProjectInstance = $processInfo -and $processInfo.CommandLine -and
        $processInfo.CommandLine.Contains($RuntimeRoot, [StringComparison]::OrdinalIgnoreCase) -and
        $processInfo.CommandLine.Contains('start.jar', [StringComparison]::OrdinalIgnoreCase)
    if (-not $isProjectInstance) {
        throw "Port $Port is occupied by PID $existingPid and was not identified as this project GeoServer. No process was stopped."
    }
}

$baseUrl = "http://127.0.0.1:$Port/geoserver"
Write-Host "GEOSERVER_$($Port)_READINESS=WAITING"
$nextHeartbeat = [DateTime]::UtcNow.AddSeconds(2)
$attempt = 0
$landing = $null
if (-not $isProjectInstance) {
    $arguments = $JvmArguments + @(
        "-Dsmart.rice.runtime.root=$RuntimeRoot",
        '-jar',
        'start.jar',
        # start.ini supplies a default 8080 value. Jetty command-line
        # properties must follow start.jar so an explicitly requested local
        # QA/restore port remains authoritative.
        'jetty.http.host=127.0.0.1',
        "jetty.http.port=$Port"
    )
    $previousGeoServerDataDir = [Environment]::GetEnvironmentVariable('GEOSERVER_DATA_DIR', 'Process')
    try {
        [Environment]::SetEnvironmentVariable('GEOSERVER_DATA_DIR', $DataDir, 'Process')
        $process = Start-Process -FilePath $java -ArgumentList $arguments -WorkingDirectory $AppDir `
            -WindowStyle Hidden -RedirectStandardOutput (Join-Path $LogDir 'geoserver.stdout.log') `
            -RedirectStandardError (Join-Path $LogDir 'geoserver.stderr.log') -PassThru
    }
    finally {
        [Environment]::SetEnvironmentVariable('GEOSERVER_DATA_DIR', $previousGeoServerDataDir, 'Process')
    }
    $existingPid = $process.Id
    Set-Content -LiteralPath $PidFile -Value $existingPid -Encoding ascii
}

$deadline = [DateTime]::UtcNow.AddSeconds(120)
do {
    $attempt++
    try {
        $landing = Invoke-WebRequest -Uri $baseUrl -TimeoutSec 3 -SkipHttpErrorCheck
        if ($landing.StatusCode -eq 200) { break }
    }
    catch { }
    if ([DateTime]::UtcNow -ge $nextHeartbeat) {
        Write-Host "GEOSERVER_$($Port)_WAITING health=starting attempt=$attempt"
        $nextHeartbeat = [DateTime]::UtcNow.AddSeconds(2)
    }
    Start-Sleep -Milliseconds 750
} while ([DateTime]::UtcNow -lt $deadline)
if ($null -eq $landing -or $landing.StatusCode -ne 200) {
    throw "GeoServer did not become ready; inspect $LogDir"
}

$securePassword = Import-LocalPassword
if ($null -eq $securePassword) {
    if (-not $freshData) {
        throw "GeoServer data exists but the local DPAPI credential is missing: $SecretFile"
    }
    $bootstrapCredential = [pscredential]::new('admin', (ConvertTo-SecureString 'geoserver' -AsPlainText -Force))
    $bootstrapCheck = Invoke-WebRequest -Uri "$baseUrl/rest/about/version.json" -Credential $bootstrapCredential `
        -Authentication Basic -AllowUnencryptedAuthentication -SkipHttpErrorCheck
    if ($bootstrapCheck.StatusCode -ne 200) { throw 'Fresh-data bootstrap credential was not accepted.' }
    $random = New-Object byte[] 36
    [Security.Cryptography.RandomNumberGenerator]::Fill($random)
    $plainPassword = [Convert]::ToBase64String($random).TrimEnd('=').Replace('+', '-').Replace('/', '_')
    $securePassword = ConvertTo-SecureString $plainPassword -AsPlainText -Force
    Save-SmartRiceLocalSecret -ProjectRoot $ProjectRoot -Alias 'GEOSERVER_PASSWORD' `
        -FileName 'GEOSERVER_LOCAL_PASSWORD.dpapi.clixml' -SecureValue $securePassword | Out-Null
    $body = @{ user = @{ userName = 'admin'; password = $plainPassword; enabled = $true } } |
        ConvertTo-Json -Compress -Depth 3
    $changed = Invoke-WebRequest -Method Post -Uri "$baseUrl/rest/security/usergroup/service/default/user/admin" `
        -Credential $bootstrapCredential -Authentication Basic -AllowUnencryptedAuthentication `
        -ContentType 'application/json' -Body $body -SkipHttpErrorCheck
    $plainPassword = $null
    if ($changed.StatusCode -notin 200, 201) { throw "GeoServer password hardening failed: HTTP $($changed.StatusCode)" }
}

$localCredential = [pscredential]::new('admin', $securePassword)
$health = Invoke-WebRequest -Uri "$baseUrl/rest/about/version.json" -Credential $localCredential `
    -Authentication Basic -AllowUnencryptedAuthentication -SkipHttpErrorCheck
if ($health.StatusCode -ne 200) { throw "Hardened GeoServer credential check failed: HTTP $($health.StatusCode)" }
Set-Content -LiteralPath $PidFile -Value $existingPid -Encoding ascii
$result = [pscustomobject]@{
    Status = 'PASS'
    PID = $existingPid
    URL = $baseUrl
    Version = '2.28.5'
    State = if ($wasRunning) { 'REUSED' } else { 'STARTED' }
    Java = $java
    DataDir = $DataDir
    Credential = 'DPAPI_CURRENT_USER'
}
if ($PassThru) { $result } else { $result | Format-List }
