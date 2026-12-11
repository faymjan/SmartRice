#Requires -Version 7.0

Set-StrictMode -Version Latest

function Get-SmartRiceSourceIdentityScope {
    [CmdletBinding()]
    param([Parameter(Mandatory = $true)][ValidateSet('Backend', 'Frontend', 'Adapter', 'Runtime')][string]$Component)

    $shared = @(
        'SMART_RICE_START_LOCAL_SECURE.ps1'
        'scripts/local-secret-store.ps1'
        'scripts/source-identity-scope.ps1'
        'scripts/canonical-runtime-pins.ps1'
        'scripts/canonical-local-runtime-contract.psd1'
    )
    $backend = @(
        'server'
        'deploy/paddy'
        'start-backend.cmd'
        'stop-backend.cmd'
        'scripts/local-runtime-process.ps1'
        'scripts/start-backend-local-secure.ps1'
        'scripts/wait-backend-local-ready.ps1'
        'scripts/stop-backend-local.ps1'
        'scripts/ensure-local-infrastructure.ps1'
        'scripts/stop-local-infrastructure.ps1'
        'scripts/start-geoserver-local.ps1'
        'scripts/ensure-canonical-local-runtimes.ps1'
        'scripts/ensure-adapter-local.ps1'
        'scripts/start-adapter-local-secure.ps1'
        'scripts/adapter-health-probe.ps1'
        'scripts/adapter-local-runtime-contract.psd1'
        'scripts/ensure-adapter-local-venv.ps1'
        'scripts/backend-artifact-fast-path.ps1'
        'scripts/runtime-instance-contract.ps1'
        'scripts/runtime-control-plane.psm1'
        'scripts/runtime-orchestrator.ps1'
    )
    $frontend = @(
        'web'
        'start-frontend.cmd'
        'stop-frontend.cmd'
        'scripts/start-frontend-local.ps1'
        'scripts/wait-frontend-local-ready.ps1'
        'scripts/frontend-dependency-fast-path.ps1'
    )
    $adapter = @(
        'rice-algorithms-server'
        'start-adapter.cmd'
        'scripts/ensure-adapter-local.ps1'
        'scripts/start-adapter-local-secure.ps1'
        'scripts/adapter-health-probe.ps1'
        'scripts/adapter-local-runtime-contract.psd1'
        'scripts/ensure-adapter-local-venv.ps1'
    )

    switch ($Component) {
        'Backend' { return @($shared + $backend | Select-Object -Unique) }
        'Frontend' { return @($shared + $frontend | Select-Object -Unique) }
        'Adapter' { return @($shared + $adapter | Select-Object -Unique) }
        default { return @($shared + $backend + $frontend + $adapter | Select-Object -Unique) }
    }
}

function Test-SmartRiceSourceIdentityExcludedPath {
    [CmdletBinding()]
    param([Parameter(Mandatory = $true)][string]$RelativePath)

    $path = $RelativePath.Replace('\', '/')
    if ($path.StartsWith('./')) { $path = $path.Substring(2) }
    $path = $path.TrimStart('/')
    return $path -match '(^|/)src/test(/|$)' -or
        $path -match '(^|/)(__tests__|tests?)(/|$)' -or
        $path -match '(^|/)(evidence|screenshots?)(/|$)' -or
        $path -match '(^|/)(test-results|playwright-report)(/|$)' -or
        $path -match '(^|/)[^/]*(report|runbook)[^/]*\.md$' -or
        $path -match '^[^/]+\.md$' -or
        $path -match '\.(zip|7z|tar|gz)$'
}

function Test-SmartRiceSourceIdentityPathInScope {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][string]$RelativePath,
        [Parameter(Mandatory = $true)][string[]]$Scope
    )

    $path = $RelativePath.Replace('\', '/')
    if ($path.StartsWith('./')) { $path = $path.Substring(2) }
    $path = $path.TrimStart('/')
    if (Test-SmartRiceSourceIdentityExcludedPath -RelativePath $path) { return $false }
    foreach ($candidate in $Scope) {
        $normalized = $candidate.Replace('\', '/').TrimEnd('/')
        if ($path.Equals($normalized, [StringComparison]::OrdinalIgnoreCase) -or
            $path.StartsWith($normalized + '/', [StringComparison]::OrdinalIgnoreCase)) {
            return $true
        }
    }
    return $false
}

function Invoke-SmartRiceGitStatusPorcelainV2 {
    [CmdletBinding()]
    param([Parameter(Mandatory = $true)][string]$ProjectRoot)

    $startInfo = [Diagnostics.ProcessStartInfo]::new()
    $startInfo.FileName = 'git.exe'
    $startInfo.WorkingDirectory = $ProjectRoot
    $startInfo.UseShellExecute = $false
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    foreach ($argument in @('-c', 'core.quotepath=false', 'status', '--porcelain=v2', '-z', '--untracked-files=all')) {
        [void]$startInfo.ArgumentList.Add($argument)
    }
    $process = [Diagnostics.Process]::Start($startInfo)
    $output = $process.StandardOutput.ReadToEnd()
    $errorText = $process.StandardError.ReadToEnd()
    $process.WaitForExit()
    if ($process.ExitCode -ne 0) {
        throw "Unable to determine Git dirty state for $ProjectRoot. $errorText"
    }
    return $output
}

function Get-SmartRiceGitDirtyEntries {
    [CmdletBinding()]
    param([Parameter(Mandatory = $true)][string]$ProjectRoot)

    $resolvedRoot = [IO.Path]::GetFullPath($ProjectRoot).TrimEnd('\', '/')
    $records = (Invoke-SmartRiceGitStatusPorcelainV2 -ProjectRoot $resolvedRoot).Split([char]0)
    $entries = [Collections.Generic.List[object]]::new()
    for ($index = 0; $index -lt $records.Count; $index++) {
        $record = $records[$index]
        if ([string]::IsNullOrEmpty($record) -or $record.StartsWith('# ')) { continue }

        $kind = $record.Substring(0, 1)
        $xy = ''
        $path = ''
        $originalPath = ''
        switch ($kind) {
            '1' {
                $parts = $record.Split(' ', 9)
                if ($parts.Count -ne 9) { throw "Unrecognized Git status record: $record" }
                $xy = $parts[1]
                $path = $parts[8]
            }
            '2' {
                $parts = $record.Split(' ', 10)
                if ($parts.Count -ne 10 -or $index + 1 -ge $records.Count) { throw "Unrecognized Git rename record: $record" }
                $xy = $parts[1]
                $path = $parts[9]
                $index++
                $originalPath = $records[$index]
                if ([string]::IsNullOrEmpty($originalPath)) { throw 'Git rename record is missing its original path.' }
            }
            'u' {
                $parts = $record.Split(' ', 11)
                if ($parts.Count -ne 11) { throw "Unrecognized Git unmerged record: $record" }
                $xy = $parts[1]
                $path = $parts[10]
            }
            '?' {
                $xy = '??'
                $path = $record.Substring(2)
            }
            default { throw "Unsupported Git status record kind: $kind" }
        }

        $normalizedPath = $path.Replace('\', '/')
        if ($normalizedPath.StartsWith('./')) { $normalizedPath = $normalizedPath.Substring(2) }
        $normalizedPath = $normalizedPath.TrimStart('/')
        $normalizedOriginal = $originalPath.Replace('\', '/')
        if ($normalizedOriginal.StartsWith('./')) { $normalizedOriginal = $normalizedOriginal.Substring(2) }
        $normalizedOriginal = $normalizedOriginal.TrimStart('/')
        $changeType = if ($kind -eq '?') { 'UNTRACKED' } elseif ($kind -eq '2') { "RENAMED:$xy" } elseif ($kind -eq 'u') { "UNMERGED:$xy" } else { "CHANGED:$xy" }
        $entries.Add([pscustomobject]@{
            RelativePath = $normalizedPath
            OriginalRelativePath = $normalizedOriginal
            ChangeType = $changeType
            ContentHash = ''
        })
    }
    return @($entries)
}

function Get-SmartRiceRuntimeDirtyIdentity {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][string]$ProjectRoot,
        [ValidateSet('Backend', 'Frontend', 'Adapter', 'Runtime')][string]$Component = 'Runtime'
    )

    $resolvedRoot = [IO.Path]::GetFullPath($ProjectRoot)
    $scope = @(Get-SmartRiceSourceIdentityScope -Component $Component)
    $allEntries = @(Get-SmartRiceGitDirtyEntries -ProjectRoot $resolvedRoot)
    $relevant = @($allEntries | Where-Object {
        (Test-SmartRiceSourceIdentityPathInScope -RelativePath $_.RelativePath -Scope $scope) -or
        ($_.OriginalRelativePath -and (Test-SmartRiceSourceIdentityPathInScope -RelativePath $_.OriginalRelativePath -Scope $scope))
    } | Sort-Object RelativePath, OriginalRelativePath, ChangeType)
    foreach ($entry in $relevant) {
        $absolutePath = Join-Path $resolvedRoot $entry.RelativePath
        $deleted = $entry.ChangeType.Contains('D') -and -not (Test-Path -LiteralPath $absolutePath -PathType Leaf)
        if ($deleted) {
            $entry.ContentHash = 'DELETED'
            continue
        }
        if (-not (Test-Path -LiteralPath $absolutePath -PathType Leaf)) {
            throw "Runtime-relevant Git input cannot be read as a file: $($entry.RelativePath)"
        }
        try { $entry.ContentHash = (Get-FileHash -LiteralPath $absolutePath -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant() }
        catch { throw "Runtime-relevant Git input cannot be hashed: $($entry.RelativePath)" }
    }

    $fileSetLines = @($relevant | ForEach-Object { "$($_.ChangeType)|$($_.OriginalRelativePath)|$($_.RelativePath)" })
    $contentLines = @($relevant | ForEach-Object { "$($_.ChangeType)|$($_.OriginalRelativePath)|$($_.RelativePath)|$($_.ContentHash)" })
    $sha256 = [Security.Cryptography.SHA256]::Create()
    try {
        $fileSetDigest = if ($fileSetLines.Count -eq 0) { 'CLEAN' } else {
            ([BitConverter]::ToString($sha256.ComputeHash([Text.Encoding]::UTF8.GetBytes(($fileSetLines -join "`n")))) -replace '-', '').ToLowerInvariant()
        }
        $fingerprint = if ($contentLines.Count -eq 0) { 'CLEAN' } else {
            ([BitConverter]::ToString($sha256.ComputeHash([Text.Encoding]::UTF8.GetBytes(($contentLines -join "`n")))) -replace '-', '').ToLowerInvariant()
        }
    }
    finally { $sha256.Dispose() }

    return [pscustomobject]@{
        Component = $Component
        Scope = $scope
        ScopeText = ($scope -join ',')
        GlobalDirty = $allEntries.Count -gt 0
        RelevantDirty = $relevant.Count -gt 0
        GlobalEntryCount = $allEntries.Count
        RelevantEntryCount = $relevant.Count
        RuntimeScopeClean = $relevant.Count -eq 0
        DirtyFingerprint = $fingerprint
        DirtyFilesDigest = $fileSetDigest
        Entries = $relevant
    }
}

function Get-SmartRiceGitDirtyState {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][string]$ProjectRoot,
        [Parameter(Mandatory = $true)][ValidateSet('Backend', 'Frontend', 'Adapter', 'Runtime')][string]$Component
    )

    return Get-SmartRiceRuntimeDirtyIdentity -ProjectRoot $ProjectRoot -Component $Component
}
