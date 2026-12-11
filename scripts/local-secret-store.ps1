Set-StrictMode -Version Latest

function Test-SmartRicePathWithin {
    param(
        [Parameter(Mandatory = $true)][string]$Child,
        [Parameter(Mandatory = $true)][string]$Parent
    )

    $childFull = [IO.Path]::GetFullPath($Child).TrimEnd([char]92, [char]47) + [IO.Path]::DirectorySeparatorChar
    $parentFull = [IO.Path]::GetFullPath($Parent).TrimEnd([char]92, [char]47) + [IO.Path]::DirectorySeparatorChar
    return $childFull.StartsWith($parentFull, [StringComparison]::OrdinalIgnoreCase)
}

function Set-SmartRicePrivateDirectoryAcl {
    param([Parameter(Mandatory = $true)][string]$Path)

    $acl = Get-Acl -LiteralPath $Path
    $acl.SetAccessRuleProtection($true, $false)
    @($acl.Access) | ForEach-Object { [void]$acl.RemoveAccessRule($_) }
    $inheritance = [Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
    $propagation = [Security.AccessControl.PropagationFlags]::None
    foreach ($identity in @(
        [Security.Principal.WindowsIdentity]::GetCurrent().Name,
        'NT AUTHORITY\SYSTEM',
        'BUILTIN\Administrators'
    )) {
        $rule = [Security.AccessControl.FileSystemAccessRule]::new(
            $identity, 'FullControl', $inheritance, $propagation, 'Allow')
        [void]$acl.AddAccessRule($rule)
    }
    Set-Acl -LiteralPath $Path -AclObject $acl
}

function Get-SmartRiceLocalSecretStore {
    param(
        [Parameter(Mandatory = $true)][string]$ProjectRoot,
        [switch]$EnsureExists
    )

    $projectFull = [IO.Path]::GetFullPath($ProjectRoot)
    $override = [Environment]::GetEnvironmentVariable('SMART_RICE_LOCAL_SECRET_DIR', 'Process')
    if ([string]::IsNullOrWhiteSpace($override)) { $override = $env:SMART_RICE_LOCAL_SECRET_DIR }
    if ([string]::IsNullOrWhiteSpace($override)) {
        if ([string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {
            throw 'LOCALAPPDATA is required to resolve the local secret store.'
        }
        $store = Join-Path $env:LOCALAPPDATA 'SmartRice\secrets'
    }
    else {
        if ($override -notmatch '^(?:[A-Za-z]:\\|\\\\)') {
            throw 'SMART_RICE_LOCAL_SECRET_DIR must be an absolute path.'
        }
        $store = $override
    }
    $store = [IO.Path]::GetFullPath($store)
    if (Test-SmartRicePathWithin -Child $store -Parent $projectFull) {
        throw 'Local secret store must be outside the project and .runtime.'
    }

    if ($EnsureExists) {
        New-Item -ItemType Directory -Force -Path $store | Out-Null
        Set-SmartRicePrivateDirectoryAcl -Path $store
    }
    return $store
}

function Get-SmartRiceLegacySecretStore {
    param([Parameter(Mandatory = $true)][string]$ProjectRoot)
    return [IO.Path]::GetFullPath((Join-Path $ProjectRoot '.runtime\local-secrets'))
}

function Test-SmartRiceDpapiSecretFile {
    param([Parameter(Mandatory = $true)][string]$Path)
    try {
        $secure = Import-Clixml -LiteralPath $Path -ErrorAction Stop
        return $secure -is [Security.SecureString]
    }
    catch { return $false }
}

function Import-SmartRiceLocalSecret {
    param(
        [Parameter(Mandatory = $true)][string]$ProjectRoot,
        [Parameter(Mandatory = $true)][string]$Alias,
        [Parameter(Mandatory = $true)][string]$FileName,
        [bool]$Required = $true
    )

    $store = Get-SmartRiceLocalSecretStore -ProjectRoot $ProjectRoot -EnsureExists
    $secretPath = Join-Path $store $FileName
    if (-not (Test-Path -LiteralPath $secretPath -PathType Leaf)) {
        # The legacy location is a one-way migration input. It is never used as
        # the normal runtime store and is deliberately never removed here.
        $legacyPath = Join-Path (Get-SmartRiceLegacySecretStore -ProjectRoot $ProjectRoot) $FileName
        if (Test-Path -LiteralPath $legacyPath -PathType Leaf) {
            if (-not (Test-SmartRiceDpapiSecretFile -Path $legacyPath)) {
                throw "Invalid DPAPI secret file for: $Alias"
            }
            Copy-Item -LiteralPath $legacyPath -Destination $secretPath -Force
        }
    }
    if (-not (Test-Path -LiteralPath $secretPath -PathType Leaf)) {
        if ($Required) { throw "Required local secret is missing: $Alias" }
        return $false
    }

    try { $secure = Import-Clixml -LiteralPath $secretPath -ErrorAction Stop }
    catch { throw "Invalid DPAPI secret file for: $Alias" }
    if ($secure -isnot [Security.SecureString]) { throw "Invalid DPAPI secret file for: $Alias" }
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        [Environment]::SetEnvironmentVariable($Alias, [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr), 'Process')
    }
    finally {
        if ($null -ne $bstr) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
        $secure = $null
    }
    return $true
}

function Save-SmartRiceLocalSecret {
    param(
        [Parameter(Mandatory = $true)][string]$ProjectRoot,
        [Parameter(Mandatory = $true)][string]$Alias,
        [Parameter(Mandatory = $true)][string]$FileName,
        [Parameter(Mandatory = $true)][Security.SecureString]$SecureValue
    )

    $store = Get-SmartRiceLocalSecretStore -ProjectRoot $ProjectRoot -EnsureExists
    $secretPath = Join-Path $store $FileName
    $SecureValue | Export-Clixml -LiteralPath $secretPath
    if (-not (Test-SmartRiceDpapiSecretFile -Path $secretPath)) {
        throw "Invalid DPAPI secret file for: $Alias"
    }
    return $secretPath
}
