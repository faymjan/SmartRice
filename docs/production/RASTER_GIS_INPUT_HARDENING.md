# Raster and GIS input hardening

This control covers the Smart Rice Adapter RGB COG boundary. It does not alter
Canonical RGB, M3M, Satellite or Cultivation formulae. Upload byte enforcement
remains cumulative and chunk-safe; production additionally requires strict TIFF
magic validation before UAV/Satellite TIFF uploads are accepted.

## Input contract

The Adapter accepts GeoTIFF/COG with a non-empty file, a supported scalar dtype,
1–16 homogeneous bands, a valid CRS, a finite non-identity invertible transform,
finite non-empty bounds and readable edge/centre blocks. A non-4326 CRS is valid
and is reprojected; a missing or non-transformable CRS is not. Production bounds
are 2 GiB, 1 billion source pixels and 16 bands. All limits are positive and
bounded by the production artifact validator.

No failed conversion may retain its output path. Worker failures expose a stable
`error_class`; Spring persists that class instead of reducing all corrupt input
to a generic COG failure. COG work remains in a spawned process with a bounded
deadline, so GDAL corruption cannot permanently block Adapter health handling.

## Failure-mode matrix

| Failure mode | Detection | Expected/recovery behavior | Automated evidence |
|---|---|---|---|
| zero-byte file | source size | terminal `RASTER_FILE_EMPTY`; no output | drill + Python test |
| malformed/non-TIFF | GDAL open | terminal `RASTER_OPEN_FAILED`; no retry as dependency failure | drill + Python test |
| truncated/corrupt block | deterministic block reads / conversion read | `RASTER_OPEN_FAILED` or `RASTER_READ_FAILED`; partial output removed | drill + Python test |
| `TIFFReadEncodedStrip` | stable exception classifier | terminal `RASTER_READ_FAILED` | drill + Python test |
| missing/non-transformable CRS | CRS and transform-to-4326 validation | terminal `RASTER_CRS_MISSING` / `RASTER_CRS_UNSUPPORTED` | Python test |
| invalid geotransform/bounds | finite determinant and ordered bounds | terminal validation failure | drill + Python test |
| excessive file/pixels/bands | environment-bounded limits | fail closed before pixel-wide processing | production mutation + Python tests |
| unsupported/mixed dtype | explicit homogeneous dtype allowlist | terminal dtype failure | drill + Python test |
| worker timeout/crash | parent deadline/process exit | terminal task; child terminated; output removed | Python tests |
| output collision | normalized input/output identity and active-output ledger | reject source overwrite; duplicate output reuses active task | Python tests |
| Adapter restart | persisted Spring ledger | one bounded resubmission, then `COG_ORPHAN_TASK` | Java recovery test |
| result/file mismatch | Spring artifact existence and size check | cannot claim success | Java recovery test |
| health during corrupt input | real Adapter HTTP health sampling | `/system/health` and `/rgb/health` remain responsive while task terminalizes | browserless Node HTTP QA |

Run the isolated executable drill with a Python environment containing Rasterio:

```powershell
python deploy/raster-input-hardening-drill.py `
  --evidence .runtime/preproduction-hardening/raster-<run>/result.json
```

The generated evidence contains no input paths or credentials. A passing drill
is a raster boundary gate only; it is not the final production-readiness gate.

Against an isolated real Adapter, run `scripts/qa/adapter-corrupt-raster-health.mjs`
with `SMART_RICE_RASTER_HEALTH_EVIDENCE` set to an evidence JSON path. The script
creates and removes its own corrupt fixture and refuses PASS if either health
endpoint fails, the task does not terminalize, or a partial output survives.
