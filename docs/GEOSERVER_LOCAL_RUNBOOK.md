# Smart Rice local GeoServer 2.28.5

This runbook starts only the project-local GeoServer used by Smart Rice. The runtime, data directory, logs, temporary files, binary archive, and password remain below `.runtime/` and are ignored by Git.

## Prerequisites

- Windows PowerShell 7.
- Java 17 available as `java`, or pass `-JavaPath` explicitly.
- The exact official file `geoserver-2.28.5-bin.zip` at `.runtime/geoserver/2.28.5/downloads/`.
- Port 8080 free. The script fails closed and never stops an unknown process.

The validated official archive is 123,042,718 bytes with SHA256 `77cdc75f94c017fd9b8b85273136ebe0056e8436658d610890a24ddb6f3e6620`.

## First and daily start

From the repository root:

```powershell
pwsh -NoProfile -File .\scripts\start-geoserver-local.ps1
```

On a fresh runtime, the script validates and extracts the official archive, copies the bundled default data into the project-local data directory, binds Jetty to `127.0.0.1:8080`, and replaces the bootstrap password with a random current-user DPAPI secret. It never prints or versions the password.

For the confirmed JDK on this machine:

```powershell
pwsh -NoProfile -File .\scripts\start-geoserver-local.ps1 -JavaPath G:\Java\jdk-17\bin\java.exe
```

## URLs and health

- Web UI: `http://127.0.0.1:8080/geoserver`
- REST root: `http://127.0.0.1:8080/geoserver/rest`
- Canonical Smart Rice workspace: `rice_algorithm_server`
- Phase 4C isolated smoke workspace: `rice_algorithm_server_TEST_ONLY_phase4c`

Authenticated health without revealing the password:

```powershell
$secure = Import-Clixml .\.runtime\local-secrets\GEOSERVER_LOCAL_PASSWORD.dpapi.clixml
$credential = [pscredential]::new('admin', $secure)
Invoke-RestMethod http://127.0.0.1:8080/geoserver/rest/about/version.json `
  -Credential $credential -Authentication Basic -AllowUnencryptedAuthentication
```

`AllowUnencryptedAuthentication` is limited to the loopback-only HTTP endpoint. Never reuse this password or data directory for a remote GeoServer.

## Smart Rice service alignment

The algorithm service owns raster publishing and reads these process variables:

- `GEOSERVER_BASE_URL=http://127.0.0.1:8080/geoserver`
- `GEOSERVER_USER=admin`
- `GEOSERVER_PASSWORD` loaded from the DPAPI file
- `GEOSERVER_WORKSPACE=rice_algorithm_server`
- `GEOSERVER_WMS_VERSION=1.3.0`

The frontend Vite proxy already maps `/geoserver` to the local URL. Current backend orchestration receives the algorithm `mapService` result; it is not a second direct GeoServer publisher.

## Correct shutdown

Read `.runtime/geoserver/2.28.5/geoserver.pid`, verify that the process command line contains this repository's `.runtime/geoserver/2.28.5/app`, then stop that exact PID with `Stop-Process`. Never stop a PID based on port number alone.

## Troubleshooting

- Binary missing or hash mismatch: obtain the exact official 2.28.5 platform-independent binary; do not substitute another version.
- Port 8080 occupied: inspect the reported PID. Do not kill an unknown process; choose a local override only after updating every consumer consistently.
- DPAPI import fails: run as the same Windows account that created the local secret.
- REST 401: do not retry the default password. Confirm the DPAPI secret and project-local data directory match.
- WMS layer absent: verify the algorithm process received all five `GEOSERVER_*` variables and inspect `.runtime/geoserver/2.28.5/data/logs/geoserver.log`.
