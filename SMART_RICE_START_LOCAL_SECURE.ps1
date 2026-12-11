[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Backend', 'Frontend', 'Adapter')]
    [string]$Component,

    [ValidateRange(1024, 65535)]
    [int]$BackendPort = 12653,

    [ValidateRange(1024, 65535)]
    [int]$FrontendPort = 16539,

    [ValidateRange(1024, 65535)]
    [int]$AdapterPort = 18088,
    [string]$ObjectStorageEndpoint,
    [string]$ObjectStorageBucket,
    [string]$RuntimeInstanceId,
    [ValidateSet('CLEAN_HEAD_BOUND', 'DIRTY_FINGERPRINT_BOUND')]
    [string]$RuntimeIdentityMode = 'CLEAN_HEAD_BOUND',
    [string]$RuntimeDirtyFingerprint = 'CLEAN',
    [string]$SourceRoot = '',
    [ValidateRange(1024, 65535)]
    [int]$GeoServerPort = 8080,

    # QA worktrees must not load mutable project JARs from the shared Maven cache.
    [switch]$IsolateProjectClasspath
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = if ([string]::IsNullOrWhiteSpace($SourceRoot)) { [IO.Path]::GetFullPath($PSScriptRoot) } else { [IO.Path]::GetFullPath($SourceRoot) }
$ControllerRoot = [IO.Path]::GetFullPath($PSScriptRoot)
if ($Component -eq 'Adapter') {
    & (Join-Path $ControllerRoot 'scripts\start-adapter-local-secure.ps1') -ProjectRoot $ProjectRoot -Port $AdapterPort
    exit $LASTEXITCODE
}
. (Join-Path $ControllerRoot 'scripts\local-secret-store.ps1')
. (Join-Path $ControllerRoot 'scripts\source-identity-scope.ps1')
. (Join-Path $ControllerRoot 'scripts\local-runtime-jvm.ps1')
$SecretStore = Get-SmartRiceLocalSecretStore -ProjectRoot $ProjectRoot -EnsureExists
$LocalConfig = [IO.Path]::GetFullPath((Join-Path $ProjectRoot '.runtime\local-config'))
$RsaPublicKeyFile = [IO.Path]::GetFullPath((Join-Path $LocalConfig 'SMART_RICE_RSA_PUBLIC_KEY.pem'))
$ExpectedPrefix = $ProjectRoot + [IO.Path]::DirectorySeparatorChar
if (-not $LocalConfig.StartsWith($ExpectedPrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Resolved local runtime configuration path is outside the project root.'
}

function Import-ProjectSecret {
    param(
        [Parameter(Mandatory = $true)][string]$Variable,
        [Parameter(Mandatory = $true)][string]$FileName,
        [bool]$Required = $true
    )

    Import-SmartRiceLocalSecret -ProjectRoot $ProjectRoot -Alias $Variable -FileName $FileName -Required $Required | Out-Null
}

function Clear-LauncherEnvironment {
    param([object[]]$ImportedSecrets, [string[]]$RuntimeVariables)

    foreach ($item in $ImportedSecrets) {
        [Environment]::SetEnvironmentVariable($item.Variable, $null, 'Process')
    }
    foreach ($variable in $RuntimeVariables) {
        [Environment]::SetEnvironmentVariable($variable, $null, 'Process')
    }
}

function Import-RsaPublicKey {
    if (-not (Test-Path -LiteralPath $RsaPublicKeyFile -PathType Leaf)) {
        throw 'Required local RSA public-key configuration is missing.'
    }
    $publicKey = [IO.File]::ReadAllText($RsaPublicKeyFile).Trim()
    $body = $publicKey.Replace('-----BEGIN PUBLIC KEY-----', '').Replace('-----END PUBLIC KEY-----', '') -replace '\s', ''
    if (-not $publicKey.StartsWith('-----BEGIN PUBLIC KEY-----') -or
        -not $publicKey.EndsWith('-----END PUBLIC KEY-----') -or
        $body.Length -lt 256) {
        throw 'Local RSA public-key configuration is malformed.'
    }
    try { [void][Convert]::FromBase64String($body) }
    catch { throw 'Local RSA public-key configuration is malformed.' }

    if ($Component -eq 'Backend') {
        [Environment]::SetEnvironmentVariable('SMART_RICE_RSA_PUBLIC_KEY', $publicKey, 'Process')
    }
    else {
        [Environment]::SetEnvironmentVariable('VITE_SMART_RICE_RSA_PUBLIC_KEY', $publicKey, 'Process')
    }
    $publicKey = $null
    $body = $null
}

function Get-ListeningProcessChain {
    param([int]$Port)

    $listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if (-not $listener) { return @() }

    $chain = @()
    $processId = [int]$listener.OwningProcess
    for ($depth = 0; $depth -lt 6 -and $processId -gt 0; $depth++) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId = $processId" -ErrorAction SilentlyContinue
        if (-not $process) { break }
        $chain += $process
        if ($process.ParentProcessId -eq $processId) { break }
        $processId = [int]$process.ParentProcessId
    }
    return $chain
}

function Test-CurrentProjectProcess {
    param([object[]]$ProcessChain, [ValidateSet('Backend', 'Frontend')][string]$ExpectedComponent)

    $rootMarker = $ProjectRoot.ToLowerInvariant()
    foreach ($process in $ProcessChain) {
        $commandLine = [string]$process.CommandLine
        if ([string]::IsNullOrWhiteSpace($commandLine)) { continue }
        $normalized = $commandLine.ToLowerInvariant()
        if (-not $normalized.Contains($rootMarker)) { continue }

        if ($ExpectedComponent -eq 'Backend' -and
            ($normalized.Contains('smart-rice-server') -or
             ($normalized.Contains('smart_rice_start_local_secure.ps1') -and $normalized.Contains('backend')))) {
            return $true
        }
        if ($ExpectedComponent -eq 'Frontend' -and
            (($normalized.Contains('\web\') -and $normalized.Contains('vite')) -or
             ($normalized.Contains('smart_rice_start_local_secure.ps1') -and $normalized.Contains('frontend')))) {
            return $true
        }
    }
    return $false
}

function Assert-ComponentPortAvailable {
    param(
        [int]$Port,
        [ValidateSet('Backend', 'Frontend')][string]$ExpectedComponent
    )

    $chain = @(Get-ListeningProcessChain -Port $Port)
    if ($chain.Count -eq 0) { return }

    $owner = $chain[0]
    if (Test-CurrentProjectProcess -ProcessChain $chain -ExpectedComponent $ExpectedComponent) {
        Write-Host "$Port 已有 Smart Rice $ExpectedComponent 正在运行，请先 Ctrl+C 停止旧窗口或确认后重新启动。" -ForegroundColor Yellow
    }
    else {
        Write-Host "PORT_${Port}_OCCUPIED_BY_OTHER_PROCESS" -ForegroundColor Red
    }
    Write-Host "PID=$($owner.ProcessId) ProcessName=$($owner.Name) ExecutablePath=$($owner.ExecutablePath)"
    exit 3
}

function Get-CurrentGitHead {
    $head = (& git -C $ProjectRoot rev-parse HEAD 2>$null).Trim()
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($head)) {
        throw 'Unable to resolve the current Smart Rice worktree Git HEAD.'
    }
    return $head
}

# This remains the single secret mapping authority for local startup. Component
# filtering only limits which existing DPAPI aliases enter each child process.
$secretMap = @(
    @{ Variable='SMART_RICE_DB_PASSWORD'; File='SMART_RICE_DB_PASSWORD.dpapi.clixml'; Required=$true; Components=@('Backend') },
    @{ Variable='SMART_RICE_RSA_PRIVATE_KEY'; File='SMART_RICE_RSA_PRIVATE_KEY.dpapi.clixml'; Required=$true; Components=@('Backend') },
    @{ Variable='SMART_RICE_MINIO_ACCESS_KEY'; File='RGB_S3_ACCESS_KEY.dpapi.clixml'; Required=$true; Components=@('Backend') },
    @{ Variable='SMART_RICE_MINIO_SECRET_KEY'; File='RGB_S3_SECRET_KEY.dpapi.clixml'; Required=$true; Components=@('Backend') },
    @{ Variable='GEOSERVER_PASSWORD'; File='GEOSERVER_LOCAL_PASSWORD.dpapi.clixml'; Required=$true; Components=@('Backend') },
    @{ Variable='SMART_RICE_TDT_SERVER_KEY'; File='SMART_RICE_TDT_SERVER_KEY.dpapi.clixml'; Required=$false; Components=@('Backend') },
    @{ Variable='SMART_RICE_OPENWEATHER_KEY'; File='SMART_RICE_OPENWEATHER_KEY.dpapi.clixml'; Required=$false; Components=@('Backend') },
    @{ Variable='VITE_TDT_ACCESS_KEY'; File='VITE_TDT_ACCESS_KEY.dpapi.clixml'; Required=$false; Components=@('Frontend') }
)

$runtimeVariables = @(
    'SERVER_PORT',
    'SMART_RICE_DB_USER',
    'SPRING_DATA_REDIS_DATABASE',
    'SMART_RICE_REDIS_KEY_NAMESPACE',
    'SMART_RICE_SESSION_TIMEOUT_SECONDS',
    'SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS',
    'SMART_RICE_LOCAL_SESSION_ACTIVE_TIMEOUT_SECONDS',
    'SMART_RICE_QA_SESSION_ACTIVE_TIMEOUT_SECONDS',
    'SMART_RICE_RSA_PUBLIC_KEY',
    'VITE_SMART_RICE_RSA_PUBLIC_KEY',
    'GEOSERVER_BASE_URL',
    'GEOSERVER_USER',
    'GEOSERVER_WORKSPACE',
    'GEOSERVER_WMS_VERSION',
    'SMART_RICE_ALGORITHM_RUNTIME',
    'CANONICAL_CULTIVATION_URL',
    'CANONICAL_RGB_URL',
    'CANONICAL_UAV_URL',
    'CANONICAL_SATELLITE_URL',
    'UAV_PERSIST_REQUIRED',
    'SMART_RICE_BACKEND_URL'
    'SMART_RICE_SOURCE_COMMIT'
    'SMART_RICE_SOURCE_DIRTY'
    'SMART_RICE_SOURCE_GLOBAL_DIRTY'
    'SMART_RICE_SOURCE_SCOPE'
    'SMART_RICE_OBJECT_STORAGE_ENDPOINT'
    'SMART_RICE_OBJECT_STORAGE_BUCKET'
    'SMART_RICE_RUNTIME_INSTANCE_ID'
    'SMART_RICE_RUNTIME_IDENTITY_MODE'
    'SMART_RICE_RUNTIME_DIRTY_FINGERPRINT'
    'RUST_FS_CLIENT_ENDPOINT'
    'RUST_FS_CLIENT_BUCKET_NAME'
    'RICE_ALGORITHMS_BASE_URL'
    'SMART_RICE_LOCAL_PADDY_JPG_ENABLED'
    'SMART_RICE_LOCAL_PADDY_JPG_SOURCE_ROOT'
)

if ($Component -eq 'Backend') {
    Assert-ComponentPortAvailable -Port $BackendPort -ExpectedComponent Backend
}
else {
    Assert-ComponentPortAvailable -Port $FrontendPort -ExpectedComponent Frontend
}

$selectedSecrets = @($secretMap | Where-Object { $_.Components -contains $Component })
try {
    foreach ($item in $selectedSecrets) {
        Import-ProjectSecret -Variable $item.Variable -FileName $item.File -Required $item.Required
    }
    Import-RsaPublicKey

    $gitHead = Get-CurrentGitHead
    $runtimeSourceIdentity = Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $ProjectRoot -Component Runtime
    if (-not [string]::IsNullOrWhiteSpace($RuntimeInstanceId) -and
        $RuntimeIdentityMode -eq 'CLEAN_HEAD_BOUND' -and $runtimeSourceIdentity.RelevantDirty) {
        throw 'CLEAN_HEAD_BOUND runtime source must be clean.'
    }
    if ($RuntimeIdentityMode -eq 'DIRTY_FINGERPRINT_BOUND') {
        if ([string]::IsNullOrWhiteSpace($RuntimeInstanceId)) {
            throw 'DIRTY_FINGERPRINT_BOUND requires an explicit QA runtime instance.'
        }
        if (-not $runtimeSourceIdentity.RelevantDirty -or
            $RuntimeDirtyFingerprint -ne $runtimeSourceIdentity.DirtyFingerprint) {
            throw 'DIRTY_FINGERPRINT_BOUND source fingerprint does not match the authorized runtime manifest.'
        }
    }
    [Environment]::SetEnvironmentVariable('SMART_RICE_RUNTIME_IDENTITY_MODE', $RuntimeIdentityMode, 'Process')
    [Environment]::SetEnvironmentVariable('SMART_RICE_RUNTIME_DIRTY_FINGERPRINT', $RuntimeDirtyFingerprint, 'Process')
    if ($Component -eq 'Backend') {
        Write-Host "BACKEND_GIT_HEAD=$gitHead"
        Write-Host 'BACKEND_CURRENT_WORKTREE=YES'
        [Environment]::SetEnvironmentVariable('SMART_RICE_LOCAL_PADDY_JPG_ENABLED', 'true', 'Process')
        if ([string]::IsNullOrWhiteSpace($env:SMART_RICE_LOCAL_PADDY_JPG_SOURCE_ROOT)) {
            [Environment]::SetEnvironmentVariable('SMART_RICE_LOCAL_PADDY_JPG_SOURCE_ROOT',
                (Join-Path $ProjectRoot '.runtime\paddy-jpg-seed'), 'Process')
        }

        [Environment]::SetEnvironmentVariable('SERVER_PORT', [string]$BackendPort, 'Process')
        [Environment]::SetEnvironmentVariable('SMART_RICE_DB_USER', 'smart_rice_app', 'Process')
        # Keep local QA authentication/session state separate from the normal
        # local instance without weakening the existing single-session policy.
        # Redis DB 11 remains the normal namespace configured by application.yml;
        # every explicitly non-default local backend port uses QA DB 12.
        $authRedisDatabase = if ($BackendPort -eq 12653) { '11' } else { '12' }
        $authRedisNamespace = if ($BackendPort -eq 12653) { 'local' } else { 'qa-local' }
        $sessionPolicyVariable = if ($BackendPort -eq 12653) {
            'SMART_RICE_LOCAL_SESSION_ACTIVE_TIMEOUT_SECONDS'
        } else {
            'SMART_RICE_QA_SESSION_ACTIVE_TIMEOUT_SECONDS'
        }
        $sessionPolicyDefault = if ($BackendPort -eq 12653) { 28800 } else { 3600 }
        $sessionPolicyText = [Environment]::GetEnvironmentVariable($sessionPolicyVariable, 'Process')
        if ([string]::IsNullOrWhiteSpace($sessionPolicyText)) {
            $sessionPolicySeconds = $sessionPolicyDefault
        }
        else {
            $sessionPolicySeconds = 0
            if (-not [int]::TryParse($sessionPolicyText, [ref]$sessionPolicySeconds) -or
                $sessionPolicySeconds -lt 300 -or $sessionPolicySeconds -gt 86400) {
                throw "$sessionPolicyVariable must be an integer between 300 and 86400 seconds."
            }
        }
        [Environment]::SetEnvironmentVariable('SPRING_DATA_REDIS_DATABASE', $authRedisDatabase, 'Process')
        [Environment]::SetEnvironmentVariable('SMART_RICE_REDIS_KEY_NAMESPACE', $authRedisNamespace, 'Process')
        [Environment]::SetEnvironmentVariable('SMART_RICE_SESSION_TIMEOUT_SECONDS', '2592000', 'Process')
        [Environment]::SetEnvironmentVariable(
            'SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS', [string]$sessionPolicySeconds, 'Process')
        Write-Host "SESSION_INACTIVITY_TIMEOUT_SECONDS=$sessionPolicySeconds"
        Write-Host "SESSION_INACTIVITY_POLICY_SOURCE=$sessionPolicyVariable"
        Write-Host "AUTH_REDIS_NAMESPACE=$(if ($BackendPort -eq 12653) { 'NORMAL_LOCAL' } else { 'QA_LOCAL' })"
        [Environment]::SetEnvironmentVariable('GEOSERVER_BASE_URL', "http://127.0.0.1:$GeoServerPort/geoserver", 'Process')
        [Environment]::SetEnvironmentVariable('GEOSERVER_USER', 'admin', 'Process')
        [Environment]::SetEnvironmentVariable('GEOSERVER_WORKSPACE', 'rice_algorithm_server', 'Process')
        [Environment]::SetEnvironmentVariable('GEOSERVER_WMS_VERSION', '1.3.0', 'Process')
        if (-not [string]::IsNullOrWhiteSpace($ObjectStorageEndpoint)) {
            [Environment]::SetEnvironmentVariable('SMART_RICE_OBJECT_STORAGE_ENDPOINT', $ObjectStorageEndpoint, 'Process')
            [Environment]::SetEnvironmentVariable('RUST_FS_CLIENT_ENDPOINT', $ObjectStorageEndpoint, 'Process')
        }
        if (-not [string]::IsNullOrWhiteSpace($ObjectStorageBucket)) {
            [Environment]::SetEnvironmentVariable('SMART_RICE_OBJECT_STORAGE_BUCKET', $ObjectStorageBucket, 'Process')
            [Environment]::SetEnvironmentVariable('RUST_FS_CLIENT_BUCKET_NAME', $ObjectStorageBucket, 'Process')
        }
        if (-not [string]::IsNullOrWhiteSpace($RuntimeInstanceId)) {
            [Environment]::SetEnvironmentVariable('SMART_RICE_RUNTIME_INSTANCE_ID', $RuntimeInstanceId, 'Process')
        }
        [Environment]::SetEnvironmentVariable('SMART_RICE_ALGORITHM_RUNTIME', 'canonical', 'Process')
        [Environment]::SetEnvironmentVariable('RICE_ALGORITHMS_BASE_URL', "http://127.0.0.1:$AdapterPort", 'Process')
        [Environment]::SetEnvironmentVariable('CANONICAL_CULTIVATION_URL', 'http://127.0.0.1:18001', 'Process')
        [Environment]::SetEnvironmentVariable('CANONICAL_RGB_URL', 'http://127.0.0.1:18256', 'Process')
        [Environment]::SetEnvironmentVariable('CANONICAL_UAV_URL', 'http://127.0.0.1:18255', 'Process')
        [Environment]::SetEnvironmentVariable('CANONICAL_SATELLITE_URL', 'http://127.0.0.1:24255', 'Process')
        [Environment]::SetEnvironmentVariable('UAV_PERSIST_REQUIRED', '1', 'Process')
        $sourceState = Get-SmartRiceGitDirtyState -ProjectRoot $ProjectRoot -Component Backend
        [Environment]::SetEnvironmentVariable('SMART_RICE_SOURCE_COMMIT', $gitHead, 'Process')
        [Environment]::SetEnvironmentVariable(
            'SMART_RICE_SOURCE_DIRTY',
            $(if ($sourceState.RelevantDirty) { 'true' } else { 'false' }),
            'Process')
        [Environment]::SetEnvironmentVariable(
            'SMART_RICE_SOURCE_GLOBAL_DIRTY',
            $(if ($sourceState.GlobalDirty) { 'true' } else { 'false' }),
            'Process')
        [Environment]::SetEnvironmentVariable('SMART_RICE_SOURCE_SCOPE', $sourceState.ScopeText, 'Process')
        Write-Host "BACKEND_IDENTITY_SCOPE=$($sourceState.ScopeText)"
        Write-Host "ROOT_GLOBAL_WORKTREE_CLEAN=$(if ($sourceState.GlobalDirty) { 'NO' } else { 'YES' })"
        Write-Host "BACKEND_COMPONENT_RELEVANT_DIRTY=$(if ($sourceState.RelevantDirty) { 'YES' } else { 'NO' })"

        $serverRoot = Join-Path $ProjectRoot 'server'
        $backendDirectory = Join-Path $serverRoot 'smart-rice-server'
        Write-Host "Starting current-worktree Backend on http://127.0.0.1:$BackendPort"
        Write-Host 'Backend build/boot stream; governed start viewer Ctrl+C detaches. Use stop-backend.cmd to stop the stack.'

        $utf8 = [Text.UTF8Encoding]::new($false)
        [Console]::OutputEncoding = $utf8
        $OutputEncoding = $utf8

        if ($IsolateProjectClasspath) {
            if ($BackendPort -eq 12653) { throw 'Isolated QA classpath requires a non-default backend port.' }
            $maven = Get-Command mvn -ErrorAction Stop
            & $maven.Source -f (Join-Path $serverRoot 'pom.xml') -pl smart-rice-server -am compile -DskipTests
            if ($LASTEXITCODE -ne 0) { throw 'Backend isolated classpath build failed.' }
        }
        else {
            $artifact = & (Join-Path $ControllerRoot 'scripts\backend-artifact-fast-path.ps1') -ProjectRoot $ProjectRoot
            if (-not $artifact -or -not (Test-Path -LiteralPath $artifact.JarPath -PathType Leaf)) {
                throw 'Backend executable artifact identity gate failed.'
            }
        }

        Push-Location $backendDirectory
        try {
            $jvmArguments = @(Get-LocalRuntimeJvmArguments -ProjectRoot $ProjectRoot)
            $unixTempPrefix = '-Djdk.net.unixdomain.tmpdir='
            Write-Host "LOCAL_JVM_TEMP_ROOT=$($jvmArguments[0].Substring($unixTempPrefix.Length))"
            Write-Host 'LOCAL_JVM_TEMP_CONTRACT=PASS'
            if ($IsolateProjectClasspath) {
                $classpathFile = Join-Path $LocalConfig 'qa-backend-classpath.txt'
                & $maven.Source dependency:build-classpath "-Dmdep.outputFile=$classpathFile" '-DincludeScope=runtime'
                if ($LASTEXITCODE -ne 0) { throw 'QA dependency classpath resolution failed.' }
                $externalDependencies = [IO.File]::ReadAllText($classpathFile).Trim().Split([IO.Path]::PathSeparator) |
                    Where-Object { $_ -notmatch '[\\/]com[\\/]smartrice[\\/]' }
                $projectClasses = @('smart-rice-server', 'smart-rice-business', 'smart-rice-system', 'smart-rice-common') |
                    ForEach-Object { Join-Path $serverRoot "$_\target\classes" }
                $qaClasspath = (@($projectClasses) + @($externalDependencies)) -join [IO.Path]::PathSeparator
                & java $jvmArguments '-Dfile.encoding=UTF-8' '-Dsun.stdout.encoding=UTF-8' '-Dsun.stderr.encoding=UTF-8' `
                    "-Dsmart.rice.runtime.identityMode=$RuntimeIdentityMode" `
                    "-Dsmart.rice.runtime.dirtyFingerprint=$RuntimeDirtyFingerprint" `
                    "-Dsmart.rice.runtime.instanceId=$RuntimeInstanceId" `
                    -cp $qaClasspath 'com.smartrice.gis.SRCMCSPServerApplication'
            } else {
                & java $jvmArguments '-Dfile.encoding=UTF-8' '-Dsun.stdout.encoding=UTF-8' '-Dsun.stderr.encoding=UTF-8' `
                    "-Dsmart.rice.runtime.identityMode=$RuntimeIdentityMode" `
                    "-Dsmart.rice.runtime.dirtyFingerprint=$RuntimeDirtyFingerprint" `
                    "-Dsmart.rice.runtime.instanceId=$RuntimeInstanceId" -jar $artifact.JarPath
            }
            if ($LASTEXITCODE -ne 0) { throw "Backend exited with code $LASTEXITCODE." }
        }
        finally {
            Pop-Location
        }
    }
    else {
        Write-Host "FRONTEND_GIT_HEAD=$gitHead"
        Write-Host 'FRONTEND_CURRENT_WORKTREE=YES'

        $pnpm = Get-Command pnpm -ErrorAction Stop
        $webDirectory = Join-Path $ProjectRoot 'web'
        $vite = Join-Path $webDirectory 'node_modules\vite\bin\vite.js'
        if (-not (Test-Path -LiteralPath $vite)) {
            throw 'Project-local Vite is missing. Restore dependencies with the existing pnpm lockfile first.'
        }
        [Environment]::SetEnvironmentVariable('SMART_RICE_BACKEND_URL', "http://127.0.0.1:$BackendPort", 'Process')

        Write-Host "FRONTEND_BACKEND_TARGET=http://127.0.0.1:$BackendPort"
        Write-Host "Starting current-worktree Frontend on http://127.0.0.1:$FrontendPort"
        Write-Host 'Vite runtime stream; governed start viewer Ctrl+C detaches. Use stop-frontend.cmd to stop the service.'
        Push-Location $webDirectory
        try {
            & $pnpm.Source dev --host 127.0.0.1 --port $FrontendPort --strictPort
            if ($LASTEXITCODE -ne 0) { throw "Frontend exited with code $LASTEXITCODE." }
        }
        finally {
            Pop-Location
        }
    }
}
finally {
    Clear-LauncherEnvironment -ImportedSecrets $selectedSecrets -RuntimeVariables $runtimeVariables
}
