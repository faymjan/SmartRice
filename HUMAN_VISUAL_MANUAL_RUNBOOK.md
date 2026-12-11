# 2026 Shanghai Data Refresh Human Visual Manual Runbook

## Gate Status And Scope

`HUMAN_VISUAL_GATE=READY_FOR_RECHECK`. The isolated runtime passes its
dirty-fingerprint-bound control-plane checks and is ready for a real visible
Chrome recheck. The authorized source identity is commit
`4fb9431447dce51025a2b37c8d20cfc6a16a362b` plus runtime-relevant dirty
fingerprint `3944842839623fe4a22b9ffefd33d0a3784bf5f2edd3b118bd0e948ab3d0b492`
and file-set digest
`824d87665cb603c72df52a1c38dcce39bf1e2e24fe0d985545bf771a3c6928d6`.
This document does not authorize a commit, push, pull request, merge, runtime
ownership takeover, object-storage write, or production-data change.

The automated browser paths are unavailable in this session: Codex Chrome
initialization reported `unsupported Codex auth method: apikey`, and the native
fallback reported `Trusted RPC service is not configured: sky`. No screenshot
may be substituted for a visible Chrome result.

## Runtime Dependency Audit

| Dependency | Acceptance source | Required state | Reuse rule |
| --- | --- | --- | --- |
| Frontend | This worktree | Required. The 2026 thematic preview and modal are in `web/` here. | Do not use a Vite server from another worktree. |
| Backend/API | This worktree, port `12657` | Required. It supplies authenticated catalog and WMS proxy requests. | Runtime status confirms `serviceId=smart-rice-backend`, the source commit, `runtimeIdentityMode=DIRTY_FINGERPRINT_BOUND`, the authorized dirty fingerprint and file-set digest, identity match, and readiness PASS. |
| GeoServer/raster layers | This worktree's managed GeoServer, port `8082` | Required. It advertises and renders all six 2026 coverages from this worktree's data directory. | Runtime identity and `verify-2026-sh-geoserver.py --port 8082` both pass. Do not substitute another GeoServer. |
| Authentication | Authorized QA user in real Chrome | Required. The route and catalog require normal application authentication. | Use the ordinary QA login flow only. Do not create or use a test backdoor, token injection, or bypass. |
| Object storage | Isolated MinIO `127.0.0.1:19400`, bucket `smart-rice-qa-ebd831b26221` | Backend prerequisite only; the visual checklist is read-only. | Runtime `qa-ebd831b26221` owns this namespace. Do not write during visual acceptance or access another runtime's bucket. |
| Thematic JPG files | This worktree: `web/public/paddy-condition/2024/`, `2025/`, and `2026/` | Required for preview and download. | The browser must use catalog/API-returned URLs. Static GET only; these files do not require object storage. |

`BACKEND_REUSE_SAFE=YES_WITHIN_RUNTIME_QA_EBD831B26221`. Status reports
`reusable=True`, `contract_validation=PASS`, and `first_divergence=NONE` for
backend `12657`, frontend `16544`, adapter `18092`, GeoServer `8082`, and the
isolated object-storage namespace. PostgreSQL and Redis remain shared external
components and are preserve-only.

The browser exercise must make only read requests: authenticated catalog and
WMS requests, GeoServer reads through the backend, and static JPG GETs. No
form submission, administrative API call, style/catalog mutation, object-store
upload, or shared-runtime lifecycle command is part of this runbook.

## Runtime Startup And Login

From the Runtime Control Plane worktree, verify the runtime immediately before
acceptance. Do not proceed until the controller accepts the worktree backend:

```powershell
Set-Location E:\A-PL\Ashanghai\smart-rice-worktrees\runtime-control-plane-v1
.\scripts\status-runtime.ps1 `
  -ProjectRoot E:\A-PL\Ashanghai\smart-rice-worktrees\2026-sh-data-refresh-v1-r2a-runtime `
  -BackendPort 12657 -FrontendPort 16544 -AdapterPort 18092 `
  -ObjectStoragePort 19400 -GeoServerPort 8082
.\scripts\doctor-runtime.ps1 `
  -ProjectRoot E:\A-PL\Ashanghai\smart-rice-worktrees\2026-sh-data-refresh-v1-r2a-runtime `
  -BackendPort 12657 -FrontendPort 16544 -AdapterPort 18092 `
  -ObjectStoragePort 19400 -GeoServerPort 8082
```

Proceed only when status shows `reusable=True`, `contract_validation=PASS`, and
`first_divergence=NONE`, and doctor shows `DOCTOR_STATUS=PASS`. The controller
must also report the same dirty fingerprint and file-set digest recorded above.
If a managed component has stopped, restart through the controller from the
same directory:

```powershell
.\scripts\runtime-orchestrator.ps1 -Action StartBackend `
  -ProjectRoot E:\A-PL\Ashanghai\smart-rice-worktrees\2026-sh-data-refresh-v1-r2a-runtime `
  -BackendPort 12657 -FrontendPort 16544 -AdapterPort 18092 `
  -ObjectStoragePort 19400 -ObjectStorageConsolePort 19401 `
  -GeoServerPort 8082 `
  -GeoServerDataRoot E:\A-PL\Ashanghai\smart-rice-worktrees\2026-sh-data-refresh-v1\.runtime\geoserver\2.28.5\data `
  -GeoServerOwnership SHARED_EXTERNAL_READ_ONLY `
  -RuntimeIdentityMode DIRTY_FINGERPRINT_BOUND -IsolatedRuntime
.\scripts\runtime-orchestrator.ps1 -Action StartFrontend `
  -ProjectRoot E:\A-PL\Ashanghai\smart-rice-worktrees\2026-sh-data-refresh-v1-r2a-runtime `
  -BackendPort 12657 -FrontendPort 16544 -AdapterPort 18092 `
  -ObjectStoragePort 19400 -ObjectStorageConsolePort 19401 `
  -GeoServerPort 8082 `
  -RuntimeIdentityMode DIRTY_FINGERPRINT_BOUND -IsolatedRuntime
```

Open this URL in a real visible Chrome window:

```text
http://127.0.0.1:16544/login?return=/screen/full-area-paddy-condition
```

Sign in using the ordinary, authorized QA account; credentials are supplied by
the normal QA credential channel and must not be recorded here. After login,
confirm Chrome reaches `/screen/full-area-paddy-condition` before beginning the
checks.

## Common Screen Checks

Perform the full matrix at viewport sizes `1920x1080`, `1440x900`, `1024x768`,
`768x1024`, and `390x844`. Use browser device emulation only to set the
viewport; the page itself must remain the real application page.

For each viewport:

1. Select each catalog-provided year (`2024`, `2025`, and `2026`) and choose
   every metric returned for that year. Do not type, infer, or rewrite a JPG
   path; the browser request must match the URL returned by the catalog API.
2. Confirm the map is framed to Shanghai: longitude `120.85` through `122.15`
   and latitude `30.65` through `31.90`. A small normal base-map margin is
   acceptable; the product must not be shown at a national or global extent.
3. Confirm the selected WMS overlay is visibly rendered, nonempty, aligned to
   Shanghai, and has thematic colors. The layer control, title, selected row,
   structured legend, and map must agree on the same metric.
4. Confirm the structured legend has the expected metric title/unit and four
   business ranges in ascending order. It must not show raw NoData or technical
   entries. While changing selections, a brief loading state is acceptable;
   it must resolve to the selected layer and must not remain in loading or
   error state.
5. Exercise layer opacity from its minimum through an intermediate value to
   maximum. The overlay must fade without changing layer selection, bounds, or
   legend. Restore the normal fully visible value before screenshots.
6. Open each thematic thumbnail. Check its matching JPG appears in a modal,
   stays within the viewport, and preserves its whole image without crop.
   Check zoom in, zoom out, and fit. Close it with the close button, then
   reopen and close it with `Escape`, then reopen and close it by clicking the
   backdrop. Each close path must return to the selected product screen.
7. Use the modal download control once per JPG. Chrome must download the named
   original file; do not replace it with a generated image. Compare the
   downloaded SHA-256 with the table below when practical.

At `390x844`, also confirm controls remain reachable, the panel does not cover
the whole map, text stays legible, the modal does not overflow horizontally,
and its controls have no overlap. At desktop widths, confirm the panel leaves
the map center inspectable.

## Year Coverage Matrix

Before selecting a metric, select each year returned by the catalog years
endpoint. The catalog and preview manifest must agree on the same year and
semantic key. The expected preview counts are read from the manifests:

| Year | Expected JPG previews | Required result |
| --- | ---: | --- |
| 2024 | 6 | Every listed product opens its matching authoritative JPG. |
| 2025 | 4 | Every listed product opens its matching authoritative JPG. |
| 2026 | 6 | Every listed product opens its matching authoritative JPG. |

For each returned year, confirm the browser requests the year-specific URL
shown by the authenticated catalog response. A missing preview, mismatched
`sourceYear`, duplicate URL, blank image, or request to another year is FAIL.

Before this manual recheck, all 16 API-returned preview URLs were requested
with cache bypassed through frontend port `16544`. Every response was `200`
with `Content-Type: image/jpeg`; each manifest `sourceYear` and SHA-256 matched
its year contract, and every file decoded successfully with nonzero dimensions.
No URL was reused across years and no cross-year fallback was observed. This
machine verification does not replace the visible Chrome and DevTools checks.

The expected API-returned URL set is:

| Year | URLs |
| --- | --- |
| 2024 | `/paddy-condition/2024/SH_GY_FILLING.jpg`, `/paddy-condition/2024/SH_GPC_FILLING.jpg`, `/paddy-condition/2024/SH_LNA_JOINTING.jpg`, `/paddy-condition/2024/SH_LAI_JOINTING.jpg`, `/paddy-condition/2024/SH_LNA_BOOTING.jpg`, `/paddy-condition/2024/SH_LAI_BOOTING.jpg` |
| 2025 | `/paddy-condition/2025/2025_sh_gpc.jpg`, `/paddy-condition/2025/2025_sh_gy.jpg`, `/paddy-condition/2025/2025_sh_LAI_07.jpg`, `/paddy-condition/2025/2025_sh_lna_07.jpg` |
| 2026 | `/paddy-condition/2026/SH_LAI_Booting.jpg`, `/paddy-condition/2026/SH_LNA_Booting.jpg`, `/paddy-condition/2026/SH_GPC_Filling.jpg`, `/paddy-condition/2026/SH_LAI_Jointing.jpg`, `/paddy-condition/2026/SH_LNA_Jointing.jpg`, `/paddy-condition/2026/SH_Yield_Filling.jpg` |

## 2026 Coverage Matrix

All six map images must be nonempty PNG responses with four thematic opaque
colors, and their matching preview/download images must return `image/jpeg`.

| Semantic key | Layer / coverage | TIFF | JPG | Spatial and visual check | JPG SHA-256 |
| --- | --- | --- | --- | --- | --- |
| `grainProteinContent` | `paddy_2026_grainProteinContent` | `2026SH_GPC_Filling.tif` | `SH_GPC_Filling.jpg` | Render over Shanghai within normal product bounds. | `bc25f4645f095621ea890bf8e0a415d349b9486dd7a33988bf8496f10a0f3152` |
| `bootingLai` | `paddy_2026_bootingLai` | `2026SH_LAI_Booting.tif` | `SH_LAI_Booting.jpg` | Render over Shanghai within normal product bounds. | `3761dd370a539bf91b20970817eeec9bd1835e8db699799bfa202f2c4da509e9` |
| `jointingLai` | `paddy_2026_jointingLai` | `2026SH_LAI_Jointing.tif` | `SH_LAI_Jointing.jpg` | Render over Shanghai within normal product bounds. | `4bae2cb2a2fc432b9e726ece3afee8dda6ffedb819736176ccbbc53e6da38c1f` |
| `bootingLna` | `paddy_2026_bootingLna` | `2026SH_LNA_Booting.tif` | `SH_LNA_Booting.jpg` | Render over Shanghai within normal product bounds; legend thresholds reflect `90/110/130`. | `159faa87620a2d0832729e92b7f2767277f2256bec0594d06dd6f7d8f743c262` |
| `jointingLna` | `paddy_2026_jointingLna` | `2026SH_LNA_Jointing.tif` | `SH_LNA_Jointing.jpg` | Render over Shanghai within normal product bounds; legend thresholds reflect `80/100/120`. | `7e6b1b5d75357dcc66cb14d27d710a3d543922b3758b78c5551f6e46f4ab05cd` |
| `yield` | `paddy_2026_yield` | `2026SH_Yield_Filling.tif` | `SH_Yield_Filling.jpg` | The coverage must end naturally at east longitude `121.97423742456115`. | `47394f8baa0157e9bd397393983d5a25b563c9aab15e89de3e90ccd492d6dbfc` |

For the first five layers, the expected raster envelope is approximately
`120.8522416, 30.6916603, 122.1129373, 31.8725856`. The yield coverage has a
different authoritative envelope:
`120.8522416, 30.6918400, 121.9742374, 31.8725856`.

The yield east-boundary compatibility check is mandatory: with the map still
at the Shanghai extent, inspect east of longitude `121.9742374` and before the
normal east edge near `122.1129373`. Yield thematic pixels must stop at the
real boundary. There must be no stretched, padded, or filled yield raster in
that east-side strip. A base map may remain visible there.

## Network And Console Checks

Open Chrome DevTools, enable **Disable cache**, and preserve the Network log
before selecting each year and cycling its metrics. The following must be
present:

1. `GET /api/business/paddy-condition/catalog?year=2024`, `year=2025`, and
   `year=2026` each return `200` after normal authentication.
2. Each selected coverage causes an authenticated
   `/api/business/paddy-condition/wms` request for the WMS image and legend;
   map image responses are nonempty `image/png` with `200`.
3. All 16 API-returned JPG URLs (six for 2024, four for 2025, and six for
   2026) return `200` with `Content-Type: image/jpeg` when opened or downloaded.
   Each request URL must contain the selected year, and its response must not
   come from memory cache or disk cache.
4. There are no `401`, `403`, or `5xx` responses for catalog, WMS, legend, or
   JPG resources, and no `ERR_CONNECTION_REFUSED` for GeoServer `8082` calls.
5. The Console contains no unhandled Vue/JavaScript error, Cesium rendering
   error, WMS exception, CORS failure, or failed resource error attributable to
   the paddy-condition screen.

Save a HAR only if local QA policy permits it. Redact authorization headers,
cookies, account information, and any sensitive response body before attaching
it to an evidence package.

## Screenshot Checklist

Use real Chrome screenshots, naming them so viewport and metric are evident.
Redact account identity, tokens, cookies, and sensitive DevTools headers.

1. One initial Shanghai-extent screen for each of the five viewports.
2. One selected preview screen for every 2024 and 2025 product, plus one
   selected-map-and-legend screen for each of the six 2026 metrics.
3. One yield screenshot showing the natural east boundary at `121.9742374`.
4. One modal screenshot for each of the 16 matching JPGs (six for 2024, four
   for 2025, and six for 2026), including a zoomed or fitted state where the
   whole image remains inspectable.
5. Evidence of each close path: close control, `Escape`, and backdrop.
6. Evidence of each named browser download and, where retained, its checksum.
7. A redacted Network capture demonstrating catalog, WMS, legend, and JPG
   successes, and a redacted Console capture with no relevant errors.

## PASS / FAIL Decision

Set `HUMAN_VISUAL_GATE=PASS` only when an authorized human has completed every
coverage row, all viewport checks, modal interactions, downloads, and
Network/Console checks in a real visible Chrome session, and all evidence is
present and internally consistent.

Set `HUMAN_VISUAL_GATE=FAIL` for any missing coverage, wrong metric/legend/JPG
mapping, blank or misaligned WMS result, error that does not resolve, failed
network/console condition, incorrect modal behavior, responsive overlap,
missing download, checksum mismatch, or yield pixels extending east of
`121.9742374`.

Retain `HUMAN_VISUAL_GATE=READY_FOR_RECHECK` while the approved runtime is ready
but an authorized human has not completed the checklist. Set it to `BLOCKED`
only if that runtime or a real Chrome environment becomes unavailable. Neither
state may be converted to PASS through static assertions, mocks, or substituted
screenshots.
