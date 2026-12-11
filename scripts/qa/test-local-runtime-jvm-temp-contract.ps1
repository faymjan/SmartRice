[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
. (Join-Path $projectRoot 'scripts\local-runtime-jvm.ps1')
$mavenPom = Get-Content -LiteralPath (Join-Path $projectRoot 'server\pom.xml') -Raw

function Assert-Contract {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
}

$originalOverride = [Environment]::GetEnvironmentVariable('SMART_RICE_LOCAL_JVM_TEMP_ROOT', 'Process')
$systemRoot = [Environment]::GetEnvironmentVariable('SystemRoot', 'Process')
if ([string]::IsNullOrWhiteSpace($systemRoot)) { $systemRoot = $env:WINDIR }
$defaultExpected = [IO.Path]::GetFullPath((Join-Path (Join-Path $systemRoot 'Temp') 'smart-rice-local-runtime'))
try {
    [Environment]::SetEnvironmentVariable('SMART_RICE_LOCAL_JVM_TEMP_ROOT', $null, 'Process')
    $defaultRoot = Resolve-LocalRuntimeJvmTempRoot -ProjectRoot $projectRoot
    Assert-Contract ($defaultRoot -eq $defaultExpected) 'Default JVM temp root is not the system-temp contract.'
    Assert-Contract ($defaultRoot -notlike "$(Join-Path $projectRoot '*')") 'Default JVM temp root overlaps the project root.'
    $defaultArgs = @(Get-LocalRuntimeJvmArguments -ProjectRoot $projectRoot)
    Assert-Contract ($defaultArgs -contains "-Djdk.net.unixdomain.tmpdir=$defaultRoot") 'Unix-domain temp JVM option is missing.'
    Assert-Contract ($defaultArgs -contains "-Djava.io.tmpdir=$defaultRoot") 'java.io.tmpdir JVM option is missing.'
    Assert-Contract ($defaultArgs -contains '-Djava.net.preferIPv4Stack=true') 'IPv4 selector JVM option is missing.'
    Assert-Contract ($mavenPom -match 'smart-rice-windows-test-jvm-contract' -and
        $mavenPom -match 'maven-surefire-plugin' -and
        $mavenPom -match 'maven-failsafe-plugin' -and
        $mavenPom -match 'smart\.rice\.test\.jvm\.args') 'Maven test JVM contract is not wired to the local temp contract.'
    Write-Host 'DEFAULT_LONG_PATH_ENVIRONMENT_GATE=PASS'

    $shortRoot = Join-Path (Join-Path $systemRoot 'Temp') 'smart-rice-jvm-contract-test'
    [Environment]::SetEnvironmentVariable('SMART_RICE_LOCAL_JVM_TEMP_ROOT', $shortRoot, 'Process')
    $resolvedShortRoot = Resolve-LocalRuntimeJvmTempRoot -ProjectRoot $projectRoot
    Assert-Contract ($resolvedShortRoot -eq [IO.Path]::GetFullPath($shortRoot)) 'Short JVM temp override was not honored.'
    Assert-Contract (Test-Path -LiteralPath $resolvedShortRoot -PathType Container) 'Short JVM temp directory was not created.'
    Write-Host 'SHORT_TEMP_CONTRACT_GATE=PASS'

    $restartRoot = Resolve-LocalRuntimeJvmTempRoot -ProjectRoot $projectRoot
    Assert-Contract ($restartRoot -eq $resolvedShortRoot) 'JVM temp contract was not stable across restart resolution.'
    Write-Host 'JVM_RESTART_PERSISTENCE_GATE=PASS'
    Write-Host 'LOCAL_RUNTIME_JVM_TEMP_CONTRACT=PASS'
}
finally {
    [Environment]::SetEnvironmentVariable('SMART_RICE_LOCAL_JVM_TEMP_ROOT', $originalOverride, 'Process')
}
