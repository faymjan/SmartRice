# 2026 Shanghai Data Refresh Report

## Scope

BASE_MAIN_HEAD=4fb9431447dce51025a2b37c8d20cfc6a16a362b

UPDATE_MODE=IN_PLACE_CANONICAL_PATH_MATERIALIZATION

SOURCE_FILENAME_CONTRACT=PRESERVE_EXISTING_NAMES

GEOSERVER_STORE_NAME_CHANGE=NO

GEOSERVER_LAYER_NAME_CHANGE=NO

FRONTEND_REFERENCE_MIGRATION=NO

DATABASE_REFERENCE_MIGRATION=NO

The six physical source TIFFs were missing before this run, while the six
existing GeoServer coverage identities and their canonical paths remained. A
bounded recovery search found no prior bytes, so the previous target state was
preserved as `MISSING` and each verified TIFF was materialized through a
same-volume staging file followed by an atomic replace.

OLD_FILE_RECOVERY_SEARCH=PASS

OLD_FILE_RECOVERY_MATCH_COUNT=0

OLD_FILE_RECOVERY_AVAILABLE=NO_BY_PREEXISTING_ABSENCE

PREVIOUS_STATE_SNAPSHOT=PASS

GEOSERVER_CATALOG_BACKUP=PASS

ROLLBACK_TO_PREVIOUS_STATE_AVAILABLE=YES

ATOMIC_MATERIALIZATION_GATE=PASS

FINAL_FILENAME_PRESERVED=YES

FINAL_CANONICAL_PATH_PRESERVED=YES

FILES_MATERIALIZED_COUNT=6

FILES_BLOCKED_COUNT=0

## Source Inventory

NEW_SOURCE_FILE_COUNT=6

CURRENT_2026_SOURCE_FILE_COUNT=0 before materialization

EXACT_FILENAME_MATCH_COUNT=6

UNMATCHED_NEW_FILE_COUNT=0

UNMATCHED_EXISTING_FILE_COUNT=6 before materialization

| Semantic key | Canonical filename | SHA-256 | CRS / raster contract |
| --- | --- | --- | --- |
| grainProteinContent | `2026SH_GPC_Filling.tif` | `1b193c0430536cddcb9dcb4e5045197310bfd23c3ef06c1cea84a2d61522d52a` | EPSG:4326, 1 x float32, tiled |
| bootingLai | `2026SH_LAI_Booting.tif` | `efdd959701eabe5a7d56a0efbe211e74c901f0314f2ad848ad35b74167719c84` | EPSG:4326, 1 x float32, tiled |
| jointingLai | `2026SH_LAI_Jointing.tif` | `566dbd3b6bc2f90d2d2bf23da54b56232ff0116a7bac4261eb05ddf86ec494e4` | EPSG:4326, 1 x float32, tiled |
| bootingLna | `2026SH_LNA_Booting.tif` | `987d95a04a168890a15c474d40f24f3e051bdea9132d3dda44a6ec05785f93fd` | EPSG:4326, 1 x float32, tiled |
| jointingLna | `2026SH_LNA_Jointing.tif` | `e6e580fd4a7081446a6b59c3c158875bcf4b4a8afe40a45a7ae395901928b6bc` | EPSG:4326, 1 x float32, tiled |
| yield | `2026SH_Yield_Filling.tif` | `3e72cd09ee4c7603fb148463c4b4a9003fea39c52034720282fc5ef1df84d019` | EPSG:4326, 1 x float32, tiled |

DATA_CONTRACT_GATE=PASS

Each final checksum equals its staged and source checksum. The complete sizes,
nodata values, dimensions, resolution, bounds, and target paths are recorded in
`.runtime/2026-sh-data-refresh/materialization/materialization-result.json`.

## GeoServer And WMS

GEOSERVER_GATE=PASS

GEOSERVER_STORE_NAME_PRESERVED=YES

GEOSERVER_LAYER_NAME_PRESERVED=YES

GEOSERVER_CANONICAL_URL_PRESERVED=YES

GEOSERVER_BOUNDS_REFRESH_REQUIRED=YES

YIELD_SPATIAL_CONTRACT_COMPATIBLE=YES

The yield raster's authoritative east bound is `121.97423742456115`; it differs
from the prior registered footprint because the provided product has a narrower
real footprint. No raster was stretched or padded. GeoServer recomputed the
coverage bounds while retaining the same workspace, store, layer, and canonical
URL.

WMS_GATE=PASS

WMS_GETCAPABILITIES=PASS

WMS_GETMAP=PASS (6/6 PNGs, nonempty, four opaque thematic colors)

GETFEATUREINFO=PASS (6/6)

CACHE_FRESHNESS_GATE=PASS

OLD_IMAGE_CACHE_CONTAMINATION=NO_LOCAL_INSTANCE_STARTED_AFTER_MATERIALIZATION

NEW_SOURCE_VISIBLE=YES

The two LNA styles retained their identities and were refreshed from the
authoritative JPG legend thresholds: booting `90/110/130`, jointing
`80/100/120`. The WMS evidence is in
`.runtime/2026-sh-data-refresh/wms/wms-smoke-result.json`.

## Thematic Artifact UX

The 2026 panel maps each verified semantic key to its corresponding real JPG.
The thumbnail opens a modal with backdrop and button close, Escape handling,
zoom out/in, fit, and a `download` link to the original file. The component is
responsive at the `520px` breakpoint and constrains the image to the viewport.

THEMATIC_THUMBNAIL_GATE=IMPLEMENTED_NOT_BROWSER_VALIDATED

THEMATIC_MODAL_PREVIEW_GATE=IMPLEMENTED_NOT_BROWSER_VALIDATED

THEMATIC_DOWNLOAD_GATE=STATIC_HTTP_CONTRACT_PASS_BROWSER_DOWNLOAD_NOT_RUN

The static download verification returned six `image/jpeg` HTTP 200 responses;
all downloaded bytes exist and their SHA-256 checksums equal the corresponding
public artifacts. Full records are in
`.runtime/2026-sh-data-refresh/downloads/download-contract-result.json`.

## Validation

TYPE_CHECK=PASS (rerun on 2026-09-18)

FRONTEND_TARGETED_TESTS=PASS (`PaddyConditionFrontendContractTest`, rerun on
2026-09-18: 8 tests, 0 failures, 0 errors)

FRONTEND_BUILD=PASS (rerun on 2026-09-18 with the current-worktree approved
local public-key configuration; exit code 0, 42.53 seconds; only legacy,
Browserslist, and existing large-chunk warnings)

## Visual Gate Blocker

ENGINEERING_GATE=PASS_EXCEPT_BROWSER_ENVIRONMENT

HUMAN_VISUAL_GATE=READY_FOR_RECHECK

VISUAL_PRODUCT_QUALITY_GATE=READY_FOR_RECHECK

RESPONSIVE_GATE=READY_FOR_RECHECK

Real Chrome automation could not start in this session because initialization
failed before navigation with `unsupported Codex auth method: apikey`. The
application runtime blocker is resolved: successor isolated runtime `qa-ebd831b26221`
serves frontend `16544`, backend `12657`, adapter `18092`, GeoServer `8082`, and
MinIO `19400/19401` with bucket `smart-rice-qa-ebd831b26221`. Status reports
`reusable=True`, `contract_validation=PASS`, and `first_divergence=NONE`;
doctor reports PASS/NONE. Shared PostgreSQL and Redis retained their original
PIDs and preserve-only classification.

Required remaining evidence after the environment is restored: authenticated
current-worktree browser screenshots at 1920, 1440, 1024, 768, and 390 pixels;
modal close and Escape checks; and a browser-triggered download checksum check.

### Browser And Runtime Blocker RCA

`CALL_CHAIN=browser QA request -> Codex browser session initialization -> auth
provider validation -> browser enumeration`; `LAST_KNOWN_GOOD_POINT=the
current-worktree Vite process is listening on 127.0.0.1:16542`; and
`FIRST_DIVERGENCE_POINT=browser session initialization`, before navigation.
The surface symptom is `unsupported Codex auth method: apikey`. The direct
trigger is the environment's unsupported browser-automation authentication
configuration. The independent native automation fallback then reached its
first divergence at `sky.list_apps`, with `Trusted RPC service is not
configured: sky`.

`ROOT_CAUSE=EXTERNAL_BROWSER_AUTOMATION_CONFIGURATION_NOT_AVAILABLE`; the
application, its modal, and its assets have not been reached by either real
browser channel. The selected fix is for the browser-runtime owner to provide
a supported Codex browser authentication method or configure the trusted Sky
RPC service. A captured or synthesized image, a static artifact assertion, or
an unauthenticated alternate-worktree session would not validate this product
gate and was rejected.

`RUNTIME_CALL_CHAIN=isolated runtime contract -> owned MinIO namespace ->
current-worktree backend -> matching GeoServer -> current-worktree frontend`;
all runtime gates pass. The remaining first divergence is outside the
application runtime at real Chrome automation initialization. No auth,
ownership, identity, or readiness protection was bypassed.

### Controlled Manual Visual Acceptance

`VISUAL_RUNTIME_PATH=QA_ISOLATED_RUNTIME_QA_EBD831B26221_READY_AT_127_0_0_1_16544`

`AUTH_PATH=NORMAL_AUTHORIZED_QA_LOGIN_ONLY`

`BACKEND_REUSE_SAFE=YES_WITHIN_RUNTIME_QA_EBD831B26221`: backend `12657` matches
this worktree's commit and source root, is clean for backend identity purposes,
and passes readiness. Reuse remains bound to this runtime contract.

`OBJECT_STORAGE_WRITE_RISK=ISOLATED_NAMESPACE_ONLY_NO_VISUAL_ACCEPTANCE_WRITES`;
the backend uses the owned bucket `smart-rice-qa-ebd831b26221` on port `19400`.
The browser checklist is read-only and must not upload or mutate objects.

The complete real-Chrome procedure, six-coverage matrix, yield east-boundary
check, Network/Console criteria, screenshots, and PASS/FAIL definitions are
in `HUMAN_VISUAL_MANUAL_RUNBOOK.md`. It requires an identity-approved backend
for this exact worktree, the matching GeoServer endpoint, an authorized QA
login, and a visible Chrome session. It cannot change the gate by itself.

## Release And Merge Disposition

FEATURE_COMMIT=NOT_CREATED

PR_NUMBER=NOT_CREATED

CI_GATE=NOT_RUN

PR_GATE=NOT_RUN

MERGED=NO

FORMAL_MAIN_SYNC=NO

STARTUP_PERFORMANCE_GATE=PASS

RC6_CREATE_ALLOWED=NO

PRODUCTION_DEPLOY_ALLOWED=NO

No Track A commit, push, PR, merge, RC6, or deployment is authorized until the
human visual gate is explicitly confirmed PASS.

## Phase R.2A Preview Display And NoData Evidence

`PREVIEW_DISPLAY_CONTRACT=PREVIEW_DISPLAY_CONTRACT_V1`

`TOTAL_PREVIEW_ASSETS=16`

`SAFE_CROP_ASSETS=16`

`FULL_IMAGE_FALLBACK_ASSETS=0`

`ORIGINAL_JPG_BYTES_UNCHANGED=YES`

`COMMON_PREVIEW_FRAME=RESPONSIVE_SQUARE`

`ASPECT_RATIO_PRESERVED=YES`

`STRETCHING_PRESENT=NO`

`MAP_CONTENT_CROPPED=NO`

`LEGEND_CONTENT_CROPPED=NO`

`UNNECESSARY_OUTER_WHITESPACE_REDUCED=YES`

The 16 entries in `deploy/paddy/preview-manifest.json` record source
dimensions, verified safe crop rectangles, display aspect ratios, and crop
provenance. The preview uses the manifest crop inside a responsive square SVG
frame; modal and download paths continue to use the complete original JPG.

`NODATA_PRODUCT_LABEL=无数据区域`

`NODATA_TOOLTIP=该区域无有效像元值，不代表 0 或最低等级。`

`NODATA_VALUE_SEMANTICS_UNCHANGED=YES`

`NODATA_WMS_TRANSPARENCY_UNCHANGED=YES`

Preview display contract is 16/16 PASS, legend contract is 5/5 PASS, Maven
contract tests are 21/21 PASS, type-check/build/diff-check are PASS, and the
original JPG bytes are unchanged. The old runtime was preserved when its
ownership fingerprint no longer matched; the legal successor above is the
current read-only visual acceptance runtime.

`HUMAN_VISUAL_GATE=READY_FOR_RECHECK`

`HUMAN_VISUAL_RECHECK_URL=http://127.0.0.1:16544/login?return=/screen/full-area-paddy-condition`

## Phase R.2 Performance And Legend Evidence

The render chain is catalog/API -> year/product contract -> authoritative JPG
preview plus the selected product WMS -> browser. The 2026 WMS is rendered by
the isolated GeoServer from the matching TIFF and fixed ColorMap style; the
2024 and 2025 previews remain authoritative JPG resources.

The measured first divergence was the default global Cesium tiling scheme:
the prior run emitted 179 UI WMS requests, including 154 outside the catalog
coverage and 12 duplicates. The current catalog-derived coverage rectangle and
local geographic tiling scheme emit 30 requests, five 256x256 requests for
each active 2026 semantic key, with zero duplicates and zero out-of-coverage
requests. This changes request scope only; raster values, native extents,
NoData semantics, and fixed style semantics are unchanged.

Measured medians from the controlled profiler are: 2024 JPG 363.95 ms before
and 170.40 ms after; 2025 JPG 297.05 ms before and 220.95 ms after; 2026 WMS
first request 1465.20 ms before and 1460.95 ms after; 2026 WMS warm request
1515.30 ms before and 1445.00 ms after (the combined second and third request
samples for all six layers). The unchanged single-render latency is reported
explicitly; the improvement is removal of unnecessary global and duplicate
requests.

`deploy/paddy/legend-contract-v1.json` is `LEGEND_CONTRACT_V1` with 16
year/semantic entries (2024: 6, 2025: 4, 2026: 6). Entries are sourced from
the corresponding authoritative JPG SHA-256 metadata. The six 2026 GeoServer
styles were regenerated from the same contract. NoData is explicit as white
`#FFFFFF` / `NoData` with `TRANSPARENT_WMS_WHITE_JPG` rendering semantics; no
cross-year legend fallback exists.

Phase R.2 runtime evidence is in
`.runtime/2026-sh-data-refresh/phase-r2-after-v3/PADDY_RUNTIME_PROFILE.json`.
The isolated successor runtime is `qa-ebd831b26221`, fingerprint-bound to
`3944842839623fe4a22b9ffefd33d0a3784bf5f2edd3b118bd0e948ab3d0b492`, with
status and doctor `PASS`, GeoServer/data identity `PASS`, and zero business
objects in the worktree-owned object-storage namespace.
