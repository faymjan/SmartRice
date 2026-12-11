#Requires -Version 7.0

Set-StrictMode -Version Latest

function New-AdapterHealthFailure {
    param(
        [Parameter(Mandatory = $true)][string]$ErrorClass,
        [Parameter(Mandatory = $true)][string]$Message,
        [Parameter(Mandatory = $true)][bool]$Transient,
        [string]$Endpoint = ''
    )

    $exception = [InvalidOperationException]::new("${ErrorClass}: $Message")
    $exception.Data['AdapterErrorClass'] = $ErrorClass
    $exception.Data['AdapterTransient'] = $Transient
    $exception.Data['AdapterEndpoint'] = $Endpoint
    return $exception
}

function Invoke-AdapterHealthRequest {
    param(
        [Parameter(Mandatory = $true)][string]$Uri,
        [Parameter(Mandatory = $true)][int]$TimeoutSeconds,
        [Parameter(Mandatory = $true)][scriptblock]$RequestInvoker
    )

    try {
        return & $RequestInvoker $Uri $TimeoutSeconds
    }
    catch {
        $source = $_.Exception
        if ($source.Data.Contains('AdapterErrorClass')) { throw $source }

        $endpoint = ([Uri]$Uri).AbsolutePath
        $message = [string]$source.Message
        $isTimeout = $source -is [TimeoutException] -or
            $source -is [Threading.Tasks.TaskCanceledException] -or
            $message -match '(?i)timed?\s*out|timeout|HttpClient\.Timeout'
        if ($isTimeout) {
            throw (New-AdapterHealthFailure `
                -ErrorClass 'ADAPTER_HEALTH_PROBE_TIMEOUT' `
                -Message "Timed out probing $endpoint after ${TimeoutSeconds}s." `
                -Transient $true `
                -Endpoint $endpoint)
        }

        $responseProperty = $source.PSObject.Properties['Response']
        $hasHttpResponse = $null -ne $responseProperty -and $null -ne $responseProperty.Value
        if ($hasHttpResponse) {
            throw (New-AdapterHealthFailure `
                -ErrorClass 'ADAPTER_HEALTH_NOT_OK' `
                -Message "HTTP health response was not successful for $endpoint." `
                -Transient $false `
                -Endpoint $endpoint)
        }

        if ($source -is [Net.Http.HttpRequestException] -or
            $source -is [Net.WebException] -or
            $message -match '(?i)connection|connect|refused|reset|unreachable|transport') {
            throw (New-AdapterHealthFailure `
                -ErrorClass 'ADAPTER_HEALTH_CONNECTION_ERROR' `
                -Message "Connection failed while probing $endpoint." `
                -Transient $true `
                -Endpoint $endpoint)
        }

        throw (New-AdapterHealthFailure `
            -ErrorClass 'ADAPTER_HEALTH_NOT_OK' `
            -Message "Health probe failed for $endpoint." `
            -Transient $false `
            -Endpoint $endpoint)
    }
}

function Assert-AdapterEnvelopeHealthy {
    param(
        $Response,
        [Parameter(Mandatory = $true)][string]$Endpoint
    )

    $code = Get-AdapterPropertyValue -InputObject $Response -Name 'code'
    $data = Get-AdapterPropertyValue -InputObject $Response -Name 'data'
    $ok = Get-AdapterPropertyValue -InputObject $data -Name 'ok'
    if ($null -eq $Response -or $code -ne 200 -or
        $null -eq $data -or $ok -ne $true) {
        throw (New-AdapterHealthFailure `
            -ErrorClass 'ADAPTER_HEALTH_NOT_OK' `
            -Message "Health contract was not ok for $Endpoint." `
            -Transient $false `
            -Endpoint $Endpoint)
    }
}

function Get-AdapterPropertyValue {
    param(
        $InputObject,
        [Parameter(Mandatory = $true)][string]$Name
    )

    if ($null -eq $InputObject) { return $null }
    $property = $InputObject.PSObject.Properties[$Name]
    if ($null -eq $property) { return $null }
    return $property.Value
}

function Invoke-AdapterHealthProbe {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][int]$Port,
        [Parameter(Mandatory = $true)][hashtable]$Contract,
        [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{40}$')][string]$ExpectedSourceCommit,
        [scriptblock]$RequestInvoker,
        [scriptblock]$SleepInvoker
    )

    $probe = $Contract.HealthProbe
    if ($null -eq $probe) { throw 'Adapter HealthProbe runtime contract is missing.' }
    $timeoutSeconds = [int]$probe.RequestTimeoutSeconds
    $maxAttempts = [int]$probe.MaxAttempts
    $backoffs = @($probe.RetryBackoffSeconds | ForEach-Object { [int]$_ })
    if ($timeoutSeconds -lt 1 -or $timeoutSeconds -gt 30) {
        throw 'Adapter health request timeout must be between 1 and 30 seconds.'
    }
    if ($maxAttempts -lt 1 -or $maxAttempts -gt 5) {
        throw 'Adapter health max attempts must be between 1 and 5.'
    }
    if ($backoffs.Count -lt ($maxAttempts - 1)) {
        throw 'Adapter health retry backoff contract is incomplete.'
    }

    if ($null -eq $RequestInvoker) {
        $RequestInvoker = {
            param([string]$Uri, [int]$RequestTimeoutSeconds)
            Invoke-RestMethod -Uri $Uri -TimeoutSec $RequestTimeoutSeconds
        }
    }
    if ($null -eq $SleepInvoker) {
        $SleepInvoker = {
            param([int]$Seconds)
            Start-Sleep -Seconds $Seconds
        }
    }

    for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
        try {
            $identityUri = "http://127.0.0.1:$Port/system/identity"
            $identity = Invoke-AdapterHealthRequest `
                -Uri $identityUri -TimeoutSeconds $timeoutSeconds -RequestInvoker $RequestInvoker
            Assert-AdapterEnvelopeHealthy -Response $identity -Endpoint '/system/identity'
            $identityData = Get-AdapterPropertyValue -InputObject $identity -Name 'data'
            if ([string](Get-AdapterPropertyValue -InputObject $identityData -Name 'service_id') -ne 'rice-algorithms-server' -or
                [string](Get-AdapterPropertyValue -InputObject $identityData -Name 'source_commit') -ne $ExpectedSourceCommit -or
                (Get-AdapterPropertyValue -InputObject $identityData -Name 'source_worktree_dirty') -ne $false) {
                throw (New-AdapterHealthFailure `
                    -ErrorClass 'ADAPTER_IDENTITY_MISMATCH' `
                    -Message 'Adapter component source identity does not match the current worktree contract.' `
                    -Transient $false `
                    -Endpoint '/system/identity')
            }

            $systemUri = "http://127.0.0.1:$Port/system/ready"
            $system = Invoke-AdapterHealthRequest `
                -Uri $systemUri -TimeoutSeconds $timeoutSeconds -RequestInvoker $RequestInvoker
            Assert-AdapterEnvelopeHealthy -Response $system -Endpoint '/system/ready'

            $cultivationUri = "http://127.0.0.1:$Port/cultivation/health"
            $cultivation = Invoke-AdapterHealthRequest `
                -Uri $cultivationUri -TimeoutSeconds $timeoutSeconds -RequestInvoker $RequestInvoker
            Assert-AdapterEnvelopeHealthy -Response $cultivation -Endpoint '/cultivation/health'
            $cultivationData = Get-AdapterPropertyValue -InputObject $cultivation -Name 'data'
            $canonicalExecution = Get-AdapterPropertyValue -InputObject $cultivationData -Name 'canonical_execution'
            if ([string](Get-AdapterPropertyValue -InputObject $canonicalExecution -Name 'source_commit') -ne
                    [string]$Contract.Cultivation.SourceCommit -or
                [string](Get-AdapterPropertyValue -InputObject $canonicalExecution -Name 'contract_fingerprint') -ne
                    [string]$Contract.Cultivation.ContractFingerprint) {
                throw (New-AdapterHealthFailure `
                    -ErrorClass 'ADAPTER_IDENTITY_MISMATCH' `
                    -Message 'Cultivation accepted source identity does not match the runtime contract.' `
                    -Transient $false `
                    -Endpoint '/cultivation/health')
            }

            $rgbUri = "http://127.0.0.1:$Port/rgb/health"
            $rgb = Invoke-AdapterHealthRequest `
                -Uri $rgbUri -TimeoutSeconds $timeoutSeconds -RequestInvoker $RequestInvoker
            Assert-AdapterEnvelopeHealthy -Response $rgb -Endpoint '/rgb/health'
            $rgbData = Get-AdapterPropertyValue -InputObject $rgb -Name 'data'
            $persistence = Get-AdapterPropertyValue -InputObject $rgbData -Name 'persistence'
            $progress = Get-AdapterPropertyValue -InputObject $rgbData -Name 'progress'
            if ((Get-AdapterPropertyValue -InputObject $persistence -Name 'ok') -ne $true -or
                (Get-AdapterPropertyValue -InputObject $progress -Name 'ok') -ne $true -or
                [string](Get-AdapterPropertyValue -InputObject $progress -Name 'backend') -ne 'redis') {
                throw (New-AdapterHealthFailure `
                    -ErrorClass 'ADAPTER_HEALTH_NOT_OK' `
                    -Message 'RGB persistence or Redis progress contract is not healthy.' `
                    -Transient $false `
                    -Endpoint '/rgb/health')
            }

            return [pscustomobject]@{
                AttemptCount = $attempt
                Identity = $identity
                System = $system
                Cultivation = $cultivation
                Rgb = $rgb
            }
        }
        catch {
            $failure = $_.Exception
            $isTransient = $failure.Data.Contains('AdapterTransient') -and
                [bool]$failure.Data['AdapterTransient']
            if (-not $isTransient -or $attempt -ge $maxAttempts) { throw $failure }
            & $SleepInvoker $backoffs[$attempt - 1]
        }
    }
}
