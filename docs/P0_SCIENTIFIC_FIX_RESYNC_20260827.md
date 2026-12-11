# P0 scientific-fix downstream resync — 2026-08-27

## Authority and integration mode

- Canonical source: `E:\A-PL\rice-algorithms`
- Audited source commit: `f68bd7f0f2d8f33e28183f57e52d3063badfad2d`
- Integration mode: `SHARED_CANONICAL_SERVICE_WITH_THIN_ADAPTER`
- P0 implementation correctness: `PASS`
- Scientific/model provenance: `PARTIAL`

Smart Rice calls the canonical RGB, multispectral and satellite HTTP services for
the production calculation. The adapter performs request projection, result and
artifact materialisation, persistence, reports, AOI helpers, WMS and authorization.
There is no failover from a canonical request failure to a copied scientific core.

## Retained-copy inventory

The repository still contains six files below `src/algorithm/uav` and sixteen below
`src/algorithm/satellite`. They are retained because report, thematic preview, AOI,
normalization and compatibility helpers still import them. Main prescription workers
delegate calculation to `service.canonical_algorithm_client.run_rgb`, `run_uav`,
`run_satellite_auto` or `run_satellite_local`. These retained modules are not the
scientific source of truth and were not refreshed by copying P0 code.

## New-result traceability

The canonical adapter now fails closed unless `/api/version` reports the exact audited
commit. RGB, M3M and Satellite results carry:

- `canonical_execution.source_commit`
- `scientific_validity.status=VALID`
- `p0_implementation_correctness=PASS`
- `scientific_provenance=PARTIAL`
- `recompute_required=false`

The RGB, UAV and satellite ledgers and the Java business summaries retain these
fields. Satellite additionally retains the STAC item ID/URL and every collection,
asset and scale/offset field actually exposed by the canonical response. At this
authority commit, `scene_metadata` exposes item ID and STAC URL but not collection,
asset hrefs or per-band radiometry, so Smart Rice records an explicit
`satellite_result_provenance_gap` instead of inventing values.

## Historical lifecycle policy

Historical artifacts, reports and map publication records are retained. Scientific
invalidation is metadata, never deletion.

- M3M: the old Phase 5 result (including the known 9,054-pixel evidence) is
  `INVALIDATED`, reason `M3M_P0_001_MASK_SCOPE`, and requires recomputation.
- RGB: only `NNI unavailable + continuous/synthetic fallback` is invalidated.
  A proven normal NNI path remains valid; missing evidence requires review.
- Satellite: a retained per-asset transform different from the legacy `.0001/0`
  fallback is invalidated. Equivalent transforms remain valid. A STAC result without
  retained transforms requires review; history is not blanket-invalidated.

The business API exposes the additive validity object. The history UI labels invalid
or review-required records and allows a completed invalid record to be recomputed.
It does not delete or hide the historical evidence.

## Read-only inventory command

Export the relevant DB/registry rows to JSON or JSONL, then run:

```powershell
python scripts\audit-p0-scientific-validity.py `
  --input .runtime\audit\smart-rice-result-inventory.json `
  --output .runtime\audit\smart-rice-p0-validity-report.json
```

The command does not connect to or update PostgreSQL, GeoServer, MinIO/S3, or any
artifact. An operator-approved follow-up must apply reviewed annotations to the
target environment. This resync intentionally performs no remote write.

## Known evidence status

No tracked demo, fixture, report or artifact in this checkout contains the old Phase
5 M3M result, the 9,054-pixel output, or a historical Satellite STAC transform. Live
database/object/map inventories were not mutated. Therefore repository code and
future-result governance are synchronized, while the live historical registry apply
remains an explicit operational step.
