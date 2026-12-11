Set-StrictMode -Version Latest

function Resolve-LocalRuntimeJvmTempRoot {
    [CmdletBinding()]
    param(
        [string]$ProjectRoot = ''
    )

    $configured = [Environment]::GetEnvironmentVariable('SMART_RICE_LOCAL_JVM_TEMP_ROOT', 'Process')
    if ([string]::IsNullOrWhiteSpace($configured)) {
        $systemRoot = [Environment]::GetEnvironmentVariable('SystemRoot', 'Process')
        if ([string]::IsNullOrWhiteSpace($systemRoot)) {
            $systemRoot = [Environment]::GetEnvironmentVariable('SystemRoot', 'Machine')
        }
        if ([string]::IsNullOrWhiteSpace($systemRoot)) { $systemRoot = $env:WINDIR }
        if ([string]::IsNullOrWhiteSpace($systemRoot)) {
            throw 'Windows SystemRoot is unavailable; cannot establish the local JVM temp contract.'
        }
        $configured = Join-Path (Join-Path $systemRoot 'Temp') 'smart-rice-local-runtime'
    }

    if (-not [IO.Path]::IsPathRooted($configured)) {
        throw 'SMART_RICE_LOCAL_JVM_TEMP_ROOT must be an absolute path.'
    }
    $resolved = [IO.Path]::GetFullPath($configured)
    if (-not [string]::IsNullOrWhiteSpace($ProjectRoot)) {
        $project = [IO.Path]::GetFullPath($ProjectRoot).TrimEnd([IO.Path]::DirectorySeparatorChar)
        $projectPrefix = $project + [IO.Path]::DirectorySeparatorChar
        if ($resolved.Equals($project, [StringComparison]::OrdinalIgnoreCase) -or
            $resolved.StartsWith($projectPrefix, [StringComparison]::OrdinalIgnoreCase)) {
            throw 'Local JVM temp root must not be inside the Smart Rice project root.'
        }
    }
    New-Item -ItemType Directory -Force -Path $resolved | Out-Null
    return $resolved
}

function Get-LocalRuntimeJvmArguments {
    [CmdletBinding()]
    param(
        [string]$ProjectRoot = ''
    )

    $tempRoot = Resolve-LocalRuntimeJvmTempRoot -ProjectRoot $ProjectRoot
    return @(
        "-Djdk.net.unixdomain.tmpdir=$tempRoot"
        "-Djava.io.tmpdir=$tempRoot"
        '-Djava.net.preferIPv4Stack=true'
    )
}
