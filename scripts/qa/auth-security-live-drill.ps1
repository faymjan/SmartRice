[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)][int]$BackendPort = 12654,
    [string]$EvidenceDir
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$formalRoot = 'E:\A-PL\Ashanghai\smart-rice'
if ([string]::IsNullOrWhiteSpace($EvidenceDir)) {
    $EvidenceDir = Join-Path $formalRoot '.runtime\preproduction-hardening\auth-security-live'
}
$EvidenceDir = [IO.Path]::GetFullPath($EvidenceDir)
New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null

. (Join-Path $projectRoot 'scripts\local-secret-store.ps1')
. (Join-Path $projectRoot 'scripts\local-runtime-process.ps1')

$postgresListener = Get-LocalPortListener -Port 5432
if (-not $postgresListener) { throw 'PostgreSQL 5432 is not listening.' }
$postgresProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($postgresListener.OwningProcess)"
$psql = Join-Path ([IO.Path]::GetDirectoryName($postgresProcess.ExecutablePath)) 'psql.exe'
if (-not (Test-Path -LiteralPath $psql -PathType Leaf)) { throw 'psql.exe is unavailable.' }
$redisCli = (Get-Command redis-cli -ErrorAction Stop).Source
$python = (Get-Command python -ErrorAction Stop).Source

$database = 'smart-rice-cultivation-management-cloud-service-platform'
$qaUserId = ([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() * 1000L) + (Get-Random -Minimum 10 -Maximum 900)
$qaFarmBindingId = $qaUserId + 1
$qaAccount = 'qa_auth_' + [Guid]::NewGuid().ToString('N').Substring(0, 16)
$env:QA_EPHEMERAL_PASSWORD = [Guid]::NewGuid().ToString('N') + '!Aa9'
$qaPasswordHash = (& $python -c "import os,bcrypt; print(bcrypt.hashpw(os.environ['QA_EPHEMERAL_PASSWORD'].encode(), bcrypt.gensalt()).decode())").Trim()
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($qaPasswordHash)) {
    throw 'Unable to build ephemeral BCrypt fixture.'
}

$token = $null
$farmId = $null
$foreignTaskId = $null
$backendStarted = $false
$backendLaunchAttempted = $false
$normalProofKey = "local:user:login:token:$qaUserId"
$prodProofKey = "prod:user:login:token:$qaUserId"
$qaMappingKey = "qa-local:user:login:token:$qaUserId"
$blacklistKey = $null
$result = $null
$failures = @()
$ephemeralUserCountAfterCleanup = -1
$ephemeralRedisKeyCountAfterCleanup = -1
$responsesForSecretScan = [System.Collections.Generic.List[string]]::new()
$sentinels = @(
    'TEST_SECRET_PASSWORD_9f31',
    'TEST_BEARER_TOKEN_7c22',
    'TEST_ACCESS_KEY_abc123',
    'TEST_QUERY_TOKEN_xyz987'
)

function Invoke-Psql([string]$Sql) {
    $output = $Sql | & $psql -h 127.0.0.1 -U smart_rice_app -d $database -X -A -t `
        -v ON_ERROR_STOP=1 -v "qa_user_id=$qaUserId" -v "qa_binding_id=$qaFarmBindingId" `
        -v "qa_account=$qaAccount" -v "qa_hash=$qaPasswordHash"
    if ($LASTEXITCODE -ne 0) { throw 'QA fixture SQL failed.' }
    return @($output)
}

function Invoke-Status([string]$Uri, [string]$Method = 'GET', [hashtable]$Headers = @{}, [string]$Body = $null) {
    try {
        $arguments = @{
            Uri = $Uri; Method = $Method; Headers = $Headers; UseBasicParsing = $true; TimeoutSec = 15
        }
        if ($null -ne $Body) {
            $arguments.Body = $Body
            $arguments.ContentType = 'application/json'
        }
        $response = Invoke-WebRequest @arguments
        $text = if ($response.Content -is [byte[]]) { '' } else { [string]$response.Content }
        [void]$responsesForSecretScan.Add($text)
        return [pscustomobject]@{ Status=[int]$response.StatusCode; Body=$text; Response=$response }
    }
    catch {
        $status = if ($_.Exception.Response -and $_.Exception.Response.StatusCode) {
            [int]$_.Exception.Response.StatusCode
        } else { -1 }
        $text = ''
        if ($_.ErrorDetails -and $_.ErrorDetails.Message) { $text = [string]$_.ErrorDetails.Message }
        [void]$responsesForSecretScan.Add($text)
        return [pscustomobject]@{ Status=$status; Body=$text; Response=$null }
    }
}

function Count-SentinelsInFiles([System.IO.FileInfo[]]$Files) {
    $count = 0
    foreach ($file in $Files) {
        foreach ($sentinel in $sentinels) {
            $matches = Select-String -LiteralPath $file.FullName -SimpleMatch $sentinel -ErrorAction SilentlyContinue
            $count += @($matches).Count
        }
    }
    return $count
}

function Invoke-RedisKeyCommand([int]$Database, [string]$Command, [string]$Key) {
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $redisCli
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.RedirectStandardInput = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    [void]$start.ArgumentList.Add('-n')
    [void]$start.ArgumentList.Add([string]$Database)
    [void]$start.ArgumentList.Add('-x')
    [void]$start.ArgumentList.Add($Command)
    $redis = [Diagnostics.Process]::new()
    $redis.StartInfo = $start
    try {
        [void]$redis.Start()
        $redis.StandardInput.Write($Key)
        $redis.StandardInput.Close()
        $output = $redis.StandardOutput.ReadToEnd().Trim()
        $errorOutput = $redis.StandardError.ReadToEnd()
        $redis.WaitForExit()
        if ($redis.ExitCode -ne 0) { throw "Redis key command failed: $Command" }
        return $output
    }
    finally {
        $redis.Dispose()
    }
}

try {
    Import-SmartRiceLocalSecret -ProjectRoot $projectRoot -Alias SMART_RICE_DB_PASSWORD `
        -FileName SMART_RICE_DB_PASSWORD.dpapi.clixml | Out-Null
    $env:PGPASSWORD = $env:SMART_RICE_DB_PASSWORD

    $farmId = (Invoke-Psql "SELECT min(id) FROM busi_farm WHERE status='ACTIVE';" | Select-Object -First 1).Trim()
    if ($farmId -notmatch '^\d+$') { throw 'No active QA farm is available.' }
    $foreignTaskId = (Invoke-Psql "SELECT min(id) FROM busi_prescription_task WHERE farm_id=$farmId AND owner_user_id IS NOT NULL;" | Select-Object -First 1).Trim()
    if ($foreignTaskId -notmatch '^\d+$') { throw 'No owned task exists for the cross-user IDOR drill.' }

    [void](Invoke-Psql @"
BEGIN;
INSERT INTO sys_user(id,user_account,user_password,status,user_name,user_role,remark)
VALUES (:qa_user_id, :'qa_account', :'qa_hash', '1', 'Ephemeral security QA', 'COMMON', 'EPHEMERAL_AUTH_SECURITY_QA');
INSERT INTO sys_user_farm(id,user_id,farm_id,authorization_role,status,remark)
VALUES (:qa_binding_id, :qa_user_id, $farmId, 'MEMBER', 'ACTIVE', 'EPHEMERAL_AUTH_SECURITY_QA');
COMMIT;
"@)

    & $redisCli -n 11 SET $normalProofKey 'normal-session-marker' EX 600 | Out-Null
    & $redisCli -n 12 SET $prodProofKey 'prod-session-marker' EX 600 | Out-Null

    $publicKeySource = Join-Path $formalRoot '.runtime\local-config\SMART_RICE_RSA_PUBLIC_KEY.pem'
    $publicKeyDir = Join-Path $projectRoot '.runtime\local-config'
    New-Item -ItemType Directory -Force -Path $publicKeyDir | Out-Null
    $publicKeyDestination = Join-Path $publicKeyDir 'SMART_RICE_RSA_PUBLIC_KEY.pem'
    if ([IO.Path]::GetFullPath($publicKeySource) -ne [IO.Path]::GetFullPath($publicKeyDestination)) {
        Copy-Item -LiteralPath $publicKeySource -Destination $publicKeyDestination -Force
    }

    $launcher = Join-Path $projectRoot 'SMART_RICE_START_LOCAL_SECURE.ps1'
    $stdout = Join-Path $EvidenceDir 'backend.out.log'
    $stderr = Join-Path $EvidenceDir 'backend.err.log'
    $process = Start-Process -FilePath 'pwsh.exe' -ArgumentList @(
        '-NoLogo','-NoProfile','-ExecutionPolicy','Bypass','-File',$launcher,
        '-Component','Backend','-BackendPort',[string]$BackendPort,'-IsolateProjectClasspath'
    ) -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
    $backendLaunchAttempted = $true

    $deadline = (Get-Date).AddSeconds(60)
    do {
        Start-Sleep -Milliseconds 500
        $listener = Get-LocalPortListener -Port $BackendPort
        if ($listener) {
            $live = Invoke-Status "http://127.0.0.1:$BackendPort/health/live"
            if ($live.Status -eq 200) { $backendStarted = $true; break }
        }
    } while ((Get-Date) -lt $deadline)
    if (-not $backendStarted) { throw "QA backend $BackendPort did not become live." }

    $rsa = [Security.Cryptography.RSA]::Create()
    try {
        $rsa.ImportFromPem([IO.File]::ReadAllText($publicKeySource))
        $encrypted = [Convert]::ToBase64String($rsa.Encrypt(
            [Text.Encoding]::UTF8.GetBytes($env:QA_EPHEMERAL_PASSWORD),
            [Security.Cryptography.RSAEncryptionPadding]::Pkcs1))
    } finally { $rsa.Dispose() }
    $loginBody = @{ userAccount=$qaAccount; encryptedPassword=$encrypted } | ConvertTo-Json -Compress
    $login = Invoke-RestMethod "http://127.0.0.1:$BackendPort/auth/login" -Method Post `
        -ContentType 'application/json' -Body $loginBody -TimeoutSec 15
    $token = [string]$login.data.tokenValue
    if ($login.code -ne 200 -or [string]::IsNullOrWhiteSpace($token)) { throw 'QA login failed.' }
    # Scan the real ephemeral credential as well as fixed mutation sentinels so
    # framework-generated token logs cannot evade the redaction gate.
    $sentinels += $token
    $headers = @{ Authorization="Bearer $token"; 'X-Farm-Id'=$farmId }

    $me = Invoke-Status "http://127.0.0.1:$BackendPort/auth/me" -Headers $headers
    $malformed = Invoke-Status "http://127.0.0.1:$BackendPort/auth/login" -Method POST `
        -Body '{"userAccount":"TEST_SECRET_PASSWORD_9f31","encryptedPassword":"unterminated}'
    $catalogResponse = Invoke-RestMethod "http://127.0.0.1:$BackendPort/business/paddy-condition/catalog?year=2024" `
        -Headers $headers -TimeoutSec 15
    $product = @($catalogResponse.data.products | Where-Object { $_.available }) | Select-Object -First 1
    if (-not $product -or -not $product.wms.layerName) { throw 'No available WMS product for header drill.' }
    $layer = [Uri]::EscapeDataString("$($product.wms.workspace):$($product.wms.layerName)")
    $style = [Uri]::EscapeDataString([string]$product.wms.styleName)
    $wmsUri = "http://127.0.0.1:$BackendPort/business/paddy-condition/wms?SERVICE=WMS&REQUEST=GetLegendGraphic&VERSION=1.0.0&FORMAT=image%2Fpng&LAYER=$layer&STYLE=$style"
    $wms = Invoke-Status $wmsUri -Headers $headers
    $wmsMissing = Invoke-Status $wmsUri
    $wmsQuery = Invoke-Status ($wmsUri + '&satoken=TEST_QUERY_TOKEN_xyz987')
    $idor = Invoke-Status "http://127.0.0.1:$BackendPort/business/busi/prescription-task/$foreignTaskId" -Headers $headers
    $idorDownload = Invoke-Status "http://127.0.0.1:$BackendPort/business/busi/prescription-task/$foreignTaskId/download/zip" -Headers $headers

    $qaRedisToken = (& $redisCli -n 12 --raw GET $qaMappingKey).Trim()
    $normalKeyBeforeLogout = (& $redisCli -n 11 --raw GET $normalProofKey).Trim()
    $prodKeyBeforeLogout = (& $redisCli -n 12 --raw GET $prodProofKey).Trim()
    $normalQaCollision = (& $redisCli -n 11 --raw GET $qaMappingKey).Trim()

    $logout = Invoke-Status "http://127.0.0.1:$BackendPort/auth/logout" -Method POST -Headers $headers
    $expiredWms = Invoke-Status $wmsUri -Headers $headers
    $blacklistKey = "qa-local:jwt:expirelist:$token"
    $qaMappingAfterLogout = (& $redisCli -n 12 --raw GET $qaMappingKey).Trim()
    $blacklisted = [int](Invoke-RedisKeyCommand 12 'EXISTS' $blacklistKey)
    $normalKeyAfterLogout = (& $redisCli -n 11 --raw GET $normalProofKey).Trim()
    $prodKeyAfterLogout = (& $redisCli -n 12 --raw GET $prodProofKey).Trim()

    $responseSecretCount = 0
    foreach ($body in $responsesForSecretScan) {
        foreach ($sentinel in $sentinels) {
            if ($body.Contains($sentinel)) { $responseSecretCount++ }
        }
    }
    $backendLogSecretCount = Count-SentinelsInFiles @(
        Get-Item -LiteralPath $stdout,$stderr -ErrorAction SilentlyContinue)
    $adapterLogs = @(Get-ChildItem (Join-Path $formalRoot '.runtime') -Recurse -File -Filter '*adapter*.log' -ErrorAction SilentlyContinue)
    $adapterLogSecretCount = Count-SentinelsInFiles $adapterLogs
    $evidenceFiles = @(Get-ChildItem -LiteralPath $EvidenceDir -Recurse -File -ErrorAction SilentlyContinue)
    $evidenceSecretCount = Count-SentinelsInFiles $evidenceFiles

    # Scan only deployable application source. This script intentionally contains
    # a query-only negative-test credential and must not count its own mutation.
    $applicationTokenUrlCount = @(
        git -C $projectRoot grep -I -l -E '[?&](satoken|token|access_token)=' -- `
            'server/*/src/main' 'web/src' 2>$null
    ).Count
    $result = [ordered]@{
        timestamp = (Get-Date).ToString('o')
        productionTouched = $false
        backendPort = $BackendPort
        login = if ($me.Status -eq 200) { 'PASS' } else { 'FAIL' }
        malformedRequestStatus = $malformed.Status
        wmsAuthHeaderPath = if ($wms.Status -eq 200 -and $wms.Response.Headers['Content-Type'] -match '^image/') { 'PASS' } else { 'FAIL' }
        wmsMissingTokenStatus = $wmsMissing.Status
        wmsQueryOnlyTokenStatus = $wmsQuery.Status
        wmsExpiredTokenStatus = $expiredWms.Status
        crossUserTaskStatus = $idor.Status
        crossUserDownloadStatus = $idorDownload.Status
        logoutStatus = $logout.Status
        qaMappingMatchedLogin = ($qaRedisToken -eq $token)
        qaMappingRemovedOnLogout = [string]::IsNullOrEmpty($qaMappingAfterLogout)
        qaBlacklistWrittenOnLogout = ($blacklisted -eq 1)
        normalNamespaceUnaffected = ($normalKeyBeforeLogout -eq 'normal-session-marker' -and $normalKeyAfterLogout -eq 'normal-session-marker')
        prodNamespaceUnaffected = ($prodKeyBeforeLogout -eq 'prod-session-marker' -and $prodKeyAfterLogout -eq 'prod-session-marker')
        normalCannotReadQaMapping = [string]::IsNullOrEmpty($normalQaCollision)
        applicationTokenUrlCount = $applicationTokenUrlCount
        publicResponseSecretScanCount = $responseSecretCount
        backendLogSecretScanCount = $backendLogSecretCount
        adapterLogSecretScanCount = $adapterLogSecretCount
        evidenceSecretScanCount = $evidenceSecretCount
    }
    $failures = @()
    if ($result.login -ne 'PASS') { $failures += 'login' }
    if ($malformed.Status -ne 400) { $failures += 'malformed-request' }
    if ($result.wmsAuthHeaderPath -ne 'PASS') { $failures += 'wms-header' }
    if ($wmsMissing.Status -ne 401 -or $wmsQuery.Status -ne 401 -or $expiredWms.Status -ne 401) { $failures += 'wms-auth-negative' }
    if ($idor.Status -ne 404 -or $idorDownload.Status -ne 404) { $failures += 'idor' }
    if ($logout.Status -ne 200 -or -not $result.qaMappingRemovedOnLogout -or -not $result.qaBlacklistWrittenOnLogout) { $failures += 'logout' }
    if (-not $result.normalNamespaceUnaffected -or -not $result.prodNamespaceUnaffected -or -not $result.normalCannotReadQaMapping) { $failures += 'namespace' }
    if ($applicationTokenUrlCount -ne 0) { $failures += 'token-url' }
    if ($responseSecretCount -ne 0 -or $backendLogSecretCount -ne 0 -or $adapterLogSecretCount -ne 0 -or $evidenceSecretCount -ne 0) { $failures += 'secret-redaction' }
}
finally {
    $listener = Get-LocalPortListener -Port $BackendPort
    if ($listener) {
        $chain = @(Get-LocalProcessChain -StartProcessId ([int]$listener.OwningProcess))
        $backendRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot 'server\smart-rice-server'))
        Assert-ProcessChainMarkers -ProcessChain $chain -Markers @($backendRoot,'SRCMCSPServerApplication') `
            -FailureMessage "Backend $BackendPort identity mismatch; nothing stopped."
        # Stop only the verified listener. The parent chain includes this drill
        # process, whose command line also mentions BackendPort; stopping the
        # full chain would interrupt database/Redis cleanup and corrupt the gate.
        Stop-Process -Id ([int]$listener.OwningProcess) -Force -ErrorAction Stop
        Wait-LocalPortClosed -Port $BackendPort
        if ($process -and -not $process.HasExited) {
            $launchProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($process.Id)" -ErrorAction SilentlyContinue
            if ($launchProcess -and $launchProcess.CommandLine -match [regex]::Escape($launcher)) {
                Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
            }
        }
    }
    elseif ($backendLaunchAttempted -and $process -and -not $process.HasExited) {
        $launchProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($process.Id)" -ErrorAction SilentlyContinue
        if ($launchProcess -and $launchProcess.CommandLine -match [regex]::Escape($launcher) -and
            $launchProcess.CommandLine -match "BackendPort\s+$BackendPort") {
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        }
    }
    if ($token) {
        Invoke-RedisKeyCommand 12 'DEL' "qa-local:jwt:expirelist:$token" | Out-Null
    }
    & $redisCli -n 11 DEL $normalProofKey | Out-Null
    & $redisCli -n 12 DEL $prodProofKey $qaMappingKey | Out-Null
    if ($env:PGPASSWORD) {
        try {
            [void](Invoke-Psql "DELETE FROM sys_user_farm WHERE user_id=:qa_user_id; DELETE FROM sys_user WHERE id=:qa_user_id;")
            $ephemeralUserCountAfterCleanup = [int]((Invoke-Psql "SELECT count(*) FROM sys_user WHERE id=:qa_user_id;" |
                    Select-Object -First 1).Trim())
        } catch { Write-Warning 'Ephemeral QA database cleanup failed; manual audit required.' }
    }
    $ephemeralRedisKeyCountAfterCleanup = [int](& $redisCli -n 11 EXISTS $normalProofKey) +
            [int](& $redisCli -n 12 EXISTS $prodProofKey) +
            [int](& $redisCli -n 12 EXISTS $qaMappingKey)
    if ($blacklistKey) {
        $ephemeralRedisKeyCountAfterCleanup += [int](Invoke-RedisKeyCommand 12 'EXISTS' $blacklistKey)
    }
    $env:PGPASSWORD = $null
    $env:QA_EPHEMERAL_PASSWORD = $null
    [Environment]::SetEnvironmentVariable('SMART_RICE_DB_PASSWORD', $null, 'Process')
    $qaPasswordHash = $null
    $token = $null
}

if ($null -ne $result) {
    $postCleanupEvidenceFiles = @(Get-ChildItem -LiteralPath $EvidenceDir -Recurse -File -ErrorAction SilentlyContinue)
    $result['evidenceSecretScanCount'] = Count-SentinelsInFiles $postCleanupEvidenceFiles
    $result['cleanupPortListenerCount'] = @(Get-NetTCPConnection -LocalPort $BackendPort -State Listen -ErrorAction SilentlyContinue).Count
    $result['cleanupEphemeralUserCount'] = $ephemeralUserCountAfterCleanup
    $result['cleanupEphemeralRedisKeyCount'] = $ephemeralRedisKeyCountAfterCleanup
    if ($result.evidenceSecretScanCount -ne 0) { $failures += 'post-cleanup-evidence-secret' }
    if ($result.cleanupPortListenerCount -ne 0) { $failures += 'cleanup-port' }
    if ($ephemeralUserCountAfterCleanup -ne 0) { $failures += 'cleanup-database' }
    if ($ephemeralRedisKeyCountAfterCleanup -ne 0) { $failures += 'cleanup-redis' }
    $result['gate'] = if ($failures.Count -eq 0) { 'PASS' } else { 'FAIL' }
    $result['failures'] = $failures
    $result | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $EvidenceDir 'result.json') -Encoding utf8
    if ($failures.Count -gt 0) { throw ('Auth/security live drill failed: ' + ($failures -join ',')) }
    $result.GetEnumerator() | ForEach-Object { Write-Host "$($_.Key)=$($_.Value)" }
}
