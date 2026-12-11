# Smart Rice algorithm architecture

## Source of truth

The scientific source of truth for cultivation, RGB, multispectral, and satellite
algorithms is the canonical `rice-algorithms` repository. For the standard local
workspace layout this repository is located at `E:\A-PL\rice-algorithms`; deployment
code must use configured service URLs rather than this workstation-specific path.
The compatibility contract pins each service independently in the single
versioned source `rice-algorithms-server/config/canonical-runtime-pins.json`.
Each service has its own reviewed source commit and manifest fingerprint. The
adapter rejects missing, cross-service or unreviewed identities until an
explicit downstream provenance review advances that source. See
`docs/production/RGB_PIN_PROVENANCE_AUDIT.md` for the RGB 31e03-to-e1276
engineering-refresh decision.

Smart Rice does not maintain an independent scientific implementation of these four
algorithms. It exposes the existing product contract on port `18088` through thin
compatibility adapters and owns product concerns such as request normalization, task
and result mapping, local persistence, report/AOI/preview helpers, MinIO artifacts,
GeoServer publication, history, and authorization integration.

Smart Rice does not consume the canonical phenology service. The separate agent
system may consume phenology directly.

## Canonical endpoint mapping

| Smart Rice capability | Environment key | Local canonical default | Adapter responsibility |
|---|---|---|---|
| cultivation | `CANONICAL_CULTIVATION_URL` | `http://127.0.0.1:18001` | submit/progress/download and Smart Rice response projection |
| RGB | `CANONICAL_RGB_URL` | `http://127.0.0.1:18256` | task/result mapping, persistence, package and WMS lifecycle |
| multispectral | `CANONICAL_UAV_URL` | `http://127.0.0.1:18255` | task/result mapping, persistence, reports and WMS lifecycle |
| satellite | `CANONICAL_SATELLITE_URL` | `http://127.0.0.1:24255` | request normalization, persistence, reports/AOI and WMS lifecycle |

`SMART_RICE_ALGORITHM_RUNTIME` accepts only an empty value or `canonical`. Network,
identity, fingerprint, schema, unit, result, or artifact mismatches fail closed. No
local scientific fallback is permitted.

Every new spatial-prescription result carries additive `canonical_execution` and
`scientific_validity` metadata. `P0 implementation correctness=PASS` and
`scientific provenance=PARTIAL` are separate facts. Historical results marked
`INVALIDATED` or `VALIDITY_REVIEW_REQUIRED` remain readable but are not current,
reusable scientific results.

## Local startup contract

Canonical services are managed from their clean, accepted per-service runtime
roots. To start any missing local services without using a dirty canonical root,
run:

```powershell
.\scripts\start-canonical-algorithms-local.ps1
```

Then verify the four service-specific contracts with
`scripts/verify-canonical-algorithms.ps1`. The Smart Rice compatibility adapter on
port `18088` remains a separate Smart Rice runtime. The runtime-root path is a local
launcher parameter/default only; it is not embedded in business runtime code.

## Retired and retained code

Phase 7A removed only high-confidence, unreferenced RGB scientific-core copies and a
completed one-time import migration script. Compatibility adapters, normalization,
task/result and artifact mapping, report/AOI/preview helpers, shared storage helpers,
canonical routing and drift guards, persistence/history helpers, and GeoServer
integration remain versioned.

Several legacy-named satellite, UAV, and cultivation modules still provide retained
product helper functions or are referenced by compatibility support code. They are
not scientific fallback paths and must not be deleted solely because of their names.
