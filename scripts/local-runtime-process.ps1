Set-StrictMode -Version Latest

function Start-LocalProgressHeartbeat {
    param(
        [Parameter(Mandatory = $true)][string]$Message,
        [ValidateRange(250, 30000)][int]$IntervalMilliseconds = 1500
    )

    $writer = [Console]::Out
    $writeLine = [IO.TextWriter].GetMethod('WriteLine', [type[]]@([object]))
    $callback = [Delegate]::CreateDelegate([Threading.TimerCallback], $writer, $writeLine)
    return [Threading.Timer]::new(
        $callback, $Message, $IntervalMilliseconds, $IntervalMilliseconds)
}

function Get-LocalPortListener {
    param([Parameter(Mandatory = $true)][int]$Port)

    return Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue |
        Select-Object -First 1
}

function Get-LocalProcessChain {
    param([Parameter(Mandatory = $true)][int]$StartProcessId, [int]$MaximumDepth = 8)

    $chain = @()
    $processId = $StartProcessId
    for ($depth = 0; $depth -lt $MaximumDepth -and $processId -gt 0; $depth++) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId = $processId" -ErrorAction SilentlyContinue
        if (-not $process) { break }
        $chain += $process
        if ($process.ParentProcessId -eq $processId) { break }
        $processId = [int]$process.ParentProcessId
    }
    return $chain
}

function Assert-ProcessChainMarkers {
    param(
        [Parameter(Mandatory = $true)][object[]]$ProcessChain,
        [Parameter(Mandatory = $true)][string[]]$Markers,
        [Parameter(Mandatory = $true)][string]$FailureMessage
    )

    $identity = ($ProcessChain.CommandLine -join "`n")
    foreach ($marker in $Markers) {
        if ($identity.IndexOf($marker, [StringComparison]::OrdinalIgnoreCase) -lt 0) {
            throw $FailureMessage
        }
    }
}

function Assert-BackendProcessOwnership {
    param(
        [Parameter(Mandatory)][object[]]$ProcessChain,
        [Parameter(Mandatory)][string]$BackendRoot,
        [Parameter(Mandatory)][string]$FailureMessage
    )
    Assert-ProcessChainMarkers -ProcessChain $ProcessChain -Markers @($BackendRoot) `
        -FailureMessage $FailureMessage
    $identity = ($ProcessChain.CommandLine -join "`n")
    $jar = Join-Path $BackendRoot 'target\smart-rice-server-0.0.1-SNAPSHOT.jar'
    if ($identity.IndexOf('SRCMCSPServerApplication', [StringComparison]::OrdinalIgnoreCase) -lt 0 -and
        $identity.IndexOf($jar, [StringComparison]::OrdinalIgnoreCase) -lt 0) {
        throw $FailureMessage
    }
}

function Get-BackendIdentityLifecycleDecision {
    param(
        [Parameter(Mandatory)][object]$Identity,
        [Parameter(Mandatory)][string]$ExpectedSourceCommit,
        [Parameter(Mandatory)][bool]$ExpectedSourceDirty
    )

    foreach ($field in @('serviceId', 'sourceCommit', 'sourceWorktreeDirty', 'ok')) {
        if ($null -eq $Identity.PSObject.Properties[$field]) { return 'BLOCK' }
    }
    if ([string]$Identity.serviceId -ne 'smart-rice-backend' -or
        $Identity.ok -ne $true -or
        [string]$Identity.sourceCommit -notmatch '^[0-9a-f]{40}$') { return 'BLOCK' }
    if ([string]$Identity.sourceCommit -eq $ExpectedSourceCommit -and
        [bool]$Identity.sourceWorktreeDirty -eq $ExpectedSourceDirty) { return 'REUSE' }
    return 'REPLACE'
}

function Assert-BackendJavaListenerOwnership {
    param(
        [Parameter(Mandatory)][object]$Process,
        [Parameter(Mandatory)][string]$BackendRoot,
        [Parameter(Mandatory)][string]$FailureMessage
    )

    $commandLine = [string]$Process.CommandLine
    $executable = [string]$Process.ExecutablePath
    $jar = Join-Path $BackendRoot 'target\smart-rice-server-0.0.1-SNAPSHOT.jar'
    if ([IO.Path]::GetFileName($executable) -notin @('java.exe', 'javaw.exe') -or
        $commandLine.IndexOf($BackendRoot, [StringComparison]::OrdinalIgnoreCase) -lt 0 -or
        ($commandLine.IndexOf($jar, [StringComparison]::OrdinalIgnoreCase) -lt 0 -and
         $commandLine.IndexOf('SRCMCSPServerApplication', [StringComparison]::OrdinalIgnoreCase) -lt 0)) {
        throw $FailureMessage
    }
}

function Test-LocalTcpPort {
    param([Parameter(Mandatory = $true)][int]$Port, [int]$TimeoutMilliseconds = 1000)

    $client = [Net.Sockets.TcpClient]::new()
    try {
        $task = $client.ConnectAsync('127.0.0.1', $Port)
        return $task.Wait($TimeoutMilliseconds) -and $client.Connected
    }
    catch { return $false }
    finally { $client.Dispose() }
}

function Wait-LocalPortClosed {
    param([Parameter(Mandatory = $true)][int]$Port, [int]$TimeoutSeconds = 10)

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        if (-not (Get-LocalPortListener -Port $Port)) { return }
        Start-Sleep -Milliseconds 250
    } while ((Get-Date) -lt $deadline)
    throw "Port $Port is still listening after the verified stop operation."
}

function Stop-LocalVerifiedProcesses {
    param(
        [Parameter(Mandatory = $true)][object[]]$ProcessChain,
        [Parameter(Mandatory = $true)][int]$ListenerProcessId,
        [Parameter(Mandatory = $true)][string[]]$OwnershipMarkers
    )

    $selected = @($ProcessChain | Where-Object {
        if ([int]$_.ProcessId -eq $ListenerProcessId) { return $true }
        $commandLine = [string]$_.CommandLine
        if ([string]::IsNullOrWhiteSpace($commandLine)) { return $false }
        foreach ($marker in $OwnershipMarkers) {
            if ($commandLine.IndexOf($marker, [StringComparison]::OrdinalIgnoreCase) -ge 0) { return $true }
        }
        return $false
    })
    foreach ($process in $selected) {
        Stop-Process -Id ([int]$process.ProcessId) -Force -ErrorAction SilentlyContinue
    }
}

function Get-UnwrappedResponseData {
    param([Parameter(Mandatory = $true)]$Response)
    if ($null -ne $Response.PSObject.Properties['data']) { return $Response.data }
    return $Response
}

function Get-LocalRuntimeOwnershipPrefixes {
    param([Parameter(Mandatory = $true)][string]$ProjectRoot)

    $runtimePath = [IO.Path]::GetFullPath((Join-Path $ProjectRoot '.runtime'))
    $paths = @($runtimePath)
    $runtimeItem = Get-Item -LiteralPath $runtimePath -Force -ErrorAction SilentlyContinue
    if ($runtimeItem -and $runtimeItem.LinkType -and $runtimeItem.Target) {
        foreach ($targetValue in @($runtimeItem.Target)) {
            $target = [string]$targetValue
            if (-not [IO.Path]::IsPathRooted($target)) {
                $target = Join-Path (Split-Path -Parent $runtimePath) $target
            }
            $paths += [IO.Path]::GetFullPath($target)
        }
    }
    return @($paths | Select-Object -Unique | ForEach-Object {
        $_.TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar) +
            [IO.Path]::DirectorySeparatorChar
    })
}

function Follow-LocalRuntimeLog {
    param(
        [Parameter(Mandatory = $true)][string[]]$Path,
        [Parameter(Mandatory = $true)][ValidatePattern('^[A-Z_]+_LOG_ATTACH$')][string]$AttachGate,
        [ValidateRange(0, 500)][int]$TailLines = 80
    )

    # Get-Content -Wait over multiple paths blocks on the first file. Keep one
    # read-only reader per stream and poll fairly so quiet stdout cannot hide stderr.
    # This viewer owns only file handles, never a service process or stop callback.
    $component = $AttachGate -replace '_LOG_ATTACH$', ''
    $readers = [Collections.Generic.List[object]]::new()
    try {
        foreach ($logPath in ($Path | Select-Object -Unique)) {
            $canonicalPath = [IO.Path]::GetFullPath($logPath)
            $deadline = (Get-Date).AddSeconds(10)
            while (-not (Test-Path -LiteralPath $canonicalPath -PathType Leaf) -and (Get-Date) -lt $deadline) {
                Start-Sleep -Milliseconds 200
            }
            if (-not (Test-Path -LiteralPath $canonicalPath -PathType Leaf)) {
                throw "Runtime log is unavailable for attach: $canonicalPath"
            }
            $stream = [IO.File]::Open($canonicalPath, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::ReadWrite)
            $reader = [IO.StreamReader]::new($stream, [Text.Encoding]::UTF8, $true)
            $readers.Add([pscustomobject]@{ Path = $canonicalPath; Reader = $reader })
        }
        Write-Host "$AttachGate=ACTIVE"
        Write-Host "${component}_LOG_SOURCE=$($readers.Path -join ';')"
        Write-Host "${component}_LOG_FOLLOW_MODE=LIVE"
        Write-Host "${component}_LOG_CTRL_C_BEHAVIOR=DETACH_ONLY"
        Write-Host "${component}_LOG_DETACH_HINT=Ctrl+C detaches logs; service remains running"
        foreach ($entry in $readers) {
            $tail = [Collections.Generic.Queue[string]]::new()
            # Retain only the requested tail. Bound catch-up time for huge or
            # continuously growing logs; unread content then flows in the live loop.
            $tailDeadline = (Get-Date).AddSeconds(5)
            while (-not $entry.Reader.EndOfStream -and (Get-Date) -lt $tailDeadline) {
                $line = $entry.Reader.ReadLine()
                if ($null -eq $line) { break }
                $tail.Enqueue($line)
                if ($tail.Count -gt $TailLines) { [void]$tail.Dequeue() }
            }
            Write-Host "${component}_LOG_STREAM=$($entry.Path)"
            foreach ($line in $tail) { Write-Host $line }
        }
        while ($true) {
            foreach ($entry in $readers) {
                if ($entry.Reader.BaseStream.Length -lt $entry.Reader.BaseStream.Position) {
                    $entry.Reader.DiscardBufferedData()
                    [void]$entry.Reader.BaseStream.Seek(0, [IO.SeekOrigin]::Begin)
                }
                # Bound each drain so a busy stream cannot starve the other.
                for ($index = 0; $index -lt 200; $index++) {
                    $line = $entry.Reader.ReadLine()
                    if ($null -eq $line) { break }
                    Write-Host $line
                }
            }
            Start-Sleep -Milliseconds 200
        }
    }
    finally {
        foreach ($entry in $readers) { $entry.Reader.Dispose() }
    }
}
