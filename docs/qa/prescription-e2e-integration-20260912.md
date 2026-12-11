# Prescription E2E integration, 2026-09-12

Status: **Local integration verified; RGB/Satellite E2E remain externally blocked. Not deployable.**

Baseline: `e5f07f19f24f635c60171e3b0cdc448483e27a12`.
No Canonical source/formula or production changes. On September 13 the user
explicitly authorized restoring the accepted Cultivation detached runtime (below).

## Integration defects corrected

- The adapter launcher now reloads shared durable S3 credentials into the aliases
  actually consumed by the adapter and clears them on exit. No secret values are
  stored in source. Backend credentials alone did not configure the adapter.
- Service-area masking keeps the intersection on the original raster grid. A
  Shanghai-wide cutline must not expand a flight-sized raster to 64,309 × 60,034
  mostly-empty pixels. Out-of-scope pixels remain masked; disjoint inputs fail
  closed. Scientific inputs, rate values and classification are unchanged.
- M3M WMS and legend use Canonical's explicit `level_rates_kg_ha` for the primary
  raster, preserve all rate levels, and carry the same rates/units to the UI.
  Machine `kg/mu` rates must not be mislabeled as `kg/ha`. Thematic rendering no
  longer multiplies already-`kg product/ha` pixels by 15 again.
- The existing browser ZIP bundle retains the authoritative Canonical `DJI/RX`
  entries verbatim, without nested ZIPs or recomputing machine rasters.

## New real tasks (not historical success reuse)

| Mode | New task | Outcome |
| --- | --- | --- |
| M3M | 2098765616596893697 | Real execution, WMS, Chrome ZIP/TIF download verified after integration fixes |
| RGB | 2098766842541621249 | Real uploaded input is outside Shanghai; generation correctly rejected |
| Satellite | 2098766260707770369 | Real Canonical request failed with STAC_NETWORK_ERROR / HTTP 502 |

M3M final adapter run: `2098774100393725952`. Its real 963,404,807-byte input
matches the user-specified SHA256. The corrected primary is an EPSG:4326,
86 × 211 float32 GeoTIFF with 9,054 valid pixels. Browser TIFF, published GeoServer
TIFF and the primary inside the S3-downloaded ZIP are byte-identical. DJI machine
values equal primary kg/ha values divided by 15 within float32 tolerance; CRS,
shape, masks and georeference agree (affine tolerance 1e-12 degrees).

## Verification

- 58 adapter regression tests plus 13 extended tests passed.
- 38 relevant Java backend tests passed.
- Frontend typecheck and build passed after the responsive and moisture changes.
- The three detail containers now cap width at the viewport and retain natural
  internal vertical scrolling. Real Chrome/CDP 1920/1440/390 checks inspect the
  already-accepted M3M task without rerunning execution or downloading again.
- Unauthenticated and cross-account download checks reject access; traversal
  probes reject access; tested denial responses expose no server paths.

Local evidence: formal root `.runtime/prescription-download-e2e/20260912-212251/`.
Key files: `download-integrity.json`, `download-security.json`, `browser-download.json`,
`browser-open-m3m.json`, `screenshots/size-*.png`, adapter JUnit XMLs.

## Remaining blockers / handoff

Provide a real Shanghai-covered RGB source. Restore approved Satellite data-source
connectivity (do not alter Canonical identity, tie-order or invent scenes).
Then rerun only those unfinished chains and follow the gated PR/merge/root-sync
workflow. The user permits a gated merge of independently verified local fixes
while these two external blockers remain open.
Root README and ScreenHeader overlays remain untouched and unstaged.
## 2026-09-12 blocker closeout and optional moisture amendment

- The user's confirmed Canonical contract makes `moisture_g_per_kg` optional,
  unused in formula/rules, unit `g/kg`. The primary sample eligibility service
  now omits only moisture from required-input validation and keeps its value
  null with `OPTIONAL_MISSING` status. Ready primary bindings are labeled
  `READY_PRIMARY_SAMPLE`, not falsely described as in-field measurements.
- Single and multi-field all-or-none tests exercise real readiness logic. Each
  other previously required variable still blocks when absent. The downstream
  payload explicitly retains moisture null. No soil assignments/data changed,
  no weather/moisture modeling or Canonical formula changes were made.
- 25 targeted Java tests pass (primary readiness, batch, required input failure,
  payload null preservation, existing soil eligibility). Real browser mouse
  selection passes 1/1 and 2/2 preflight; the authenticated full real-field
  preflight passes 115/115 with 115 unique primary samples and 115 null moisture
  values. This is **preflight evidence, not successful prescription execution**.
- The September 12 missing-runtime blocker was resolved on September 13 using
  the user's exact accepted detached worktree contract. See the execution
  amendment below; do not treat the historical preflight-only evidence as
  prescription execution evidence.
- RGB read-only discovery inspected 65,007 TIFFs in the three requested roots.
  Reviewed Shanghai-overlapping RGB-compatible rasters are GDAL/QA fixtures or
  M3M multispectral input. The real existing RGB orthomosaic is outside Shanghai.
  No authoritative Shanghai RGB input found; no new RGB task created.
- STAC DNS/TCP/TLS pass. Three bounded attempts (two retries) each receive 403
  from CloudFront for both root and the actual AOI/date search, with a Forbidden
  body. This is `F_OTHER / REQUEST_PATH_ACCESS_DENIED_403`, not a verified upstream
  502, invalid AOI, stale endpoint, or missing API-key diagnosis. No environment
  proxy or WinHTTP proxy is configured, but Windows Internet Settings proxy is
  enabled and Requests resolves HTTP/HTTPS through `127.0.0.1:7897`. Proxy impact
  is not ruled out. The three-attempt cap was respected; no bypass/fallback or
  runtime edit was attempted. Root cause beyond access denial remains uncertain.
- New evidence: formal root `.runtime/prescription-blocker-closeout/20260912/`:
  `cultivation/cultivation-browser.json`, `responsive/prescription-responsive.json`,
  `RGB_SHANGHAI_CANDIDATES.csv`, full `raster-inventory.json`, `stac-diagnosis.json`.
  Candidate CSV includes metadata, hashes, provenance and exact Shanghai boundary
  intersection checks; it does not authorize synthetic files as real RGB input.
- Responsive summary inspection additionally exposed legacy M3M kg/mu rates
  labeled kg/ha. The UI now prefers persisted Canonical
  `dose_control.actual_execution.level_rates_kg_ha`, matching the WMS legend;
  explicit zero values and unchanged legacy RGB fallback have targeted tests.
  The repeated real browser run confirms matching summary/legend kg/ha values.
  Typecheck and the final rebuild after this summary-unit correction passed.

The user permits merging independently verified prescription fixes despite RGB
and STAC external blockers. However the newly added Cultivation execution gate
must also pass before commit/PR/merge. Its evidence is recorded below. No production changes.

## 2026-09-13 accepted Cultivation execution amendment

- Restored `E:/A-PL/rice-algorithms-runtime/cultivation-f68bd7f0` as an authorized
  detached worktree at `f68bd7f0f2d8f33e28183f57e52d3063badfad2d`. Started its
  unchanged `cultivation_algorithm/main.py` using `SMART_HOST=127.0.0.1` and
  `SMART_PORT=18001`. Health, version and manifest match `cultivation_algorithm`,
  algorithm `cultivation`, the accepted commit and fingerprint
  `de29f52fce5a66016d254dfbc31e6b8ccb7b1d052e543dd71ae55b4443213a61`.
  The detached worktree remains clean; unrelated Canonical root changes are untouched.
- Fixed the downstream aggregate execution defect: preflight formerly checked
  every field but submitted only the first field's soil. `requireAllReady` now
  returns all verified field snapshots. Every field uses its own authoritative
  point-on-surface coordinates, field name and soil source/provenance.
- Multi-field execution uses the existing JSONB result columns with the versioned
  `CULTIVATION_PER_FIELD_V1` envelope: field ID/name, input payload, soil snapshot,
  task ID, accepted source identity, status, report ID, complete result, summary
  and per-field S3 PDF key. Polling advances one persisted field task at a time.
  Row locking prevents simultaneous browser polls from dispatching a field twice.
  No migration, copied sample records or Canonical batch endpoint is invented.
- All inputs/locations are preflighted before the first algorithm call. A failed
  field stops remaining submissions; the batch is successful only when every
  field is successful. This is all-or-none **preflight**, not an assertion that
  external jobs can be transactionally rolled back after a runtime failure.
- The adapter retains Canonical execution identity and reuses the existing
  business-summary mapper. Complete Canonical reports are preserved verbatim.
  The result panel selects individual reports; PDF endpoints accept `fieldId`
  only for a field belonging to that authorized batch and reject ambiguous or
  unrelated-field requests. Legacy single-report endpoints remain supported.
- Real browser-created/local QA plans (scenario inputs retained from the existing
  user-authored draft `2096875145457532929`, not reused historical results):
  - Single `2098854813672284162`, report `20260913_032511_c2b7e9`.
  - Multi `2098855505711472641`: field 1/sample 114/report
    `20260913_032530_9b3d8a`; field 2/sample 121/report
    `20260913_032537_e82b4a`. Distinct tasks and PDFs persisted successfully.
- Input payloads and Canonical `original_input` preserve moisture null. The
  accepted runtime emits an internal optional-validation fallback warning;
  Smart Rice does not turn that fallback into a measured sample value or write
  it into the soil database. No moisture modeling or soil reassignment was done.
- Backend full suite after the final concurrency/retry changes: 237 tests,
  zero failures/errors, one existing skipped test. This includes 41 targeted
  Cultivation/soil tests and eight new per-field execution tests. Two new adapter
  tests verify identity retention and summary
  mapping; the four directly changed adapter test files pass 16 tests.
- Real Chrome result selection, all three PDF downloads, null-input preservation,
  distinct per-field identity/provenance, and 1920/1440/390 screenshots pass.
  Authentication for the final read/visual pass uses the real application auth
  API; execution and report-field selection use actual browser mouse events.
  The final browser report records no console exceptions/errors or HTTP errors.
  The small-screen result panel occupies its own viewport-width layer instead
  of forcing the plan form and result side by side.
- Evidence: formal root `.runtime/prescription-blocker-closeout/20260913/`,
  `cultivation-runtime-identity.json` and `execution/` (persisted real results,
  per-field download hashes, actual Chrome screenshots and browser QA JSON).

Production remains blocked/not deployed. RGB source discovery and Satellite
STAC access are still external blockers, not Cultivation moisture failures.
