# Production data layout v1

This contract separates application release files, persistent scientific data,
GeoServer catalog state, and MinIO object state. Large GeoTIFF/JPG files are
never placed in the frontend bundle or Spring Boot jar.

| Class | Host path | Container/object path |
|---|---|---|
| Application release | `/opt/smart-rice/app` | compose/nginx/config/scripts/manifests |
| GeoTIFF | `/srv/smart-rice/data/paddy-condition/geotiff/{year}` | GeoServer read-only raster mount |
| Authoritative JPG | `/srv/smart-rice/data/paddy-condition/authoritative-jpg/{year}` | `s3://smart-rice-assets/paddy-condition/authoritative/{year}` |
| Display preview | `/srv/smart-rice/data/paddy-condition/display-preview/{year}` | `s3://smart-rice-assets/paddy-condition/preview/{year}` |
| GeoServer catalog | `/srv/smart-rice/geoserver/data_dir` | writable GeoServer data_dir |
| MinIO state | `/var/lib/smart-rice/minio` | MinIO internal data root |
| Runtime state | `/var/lib/smart-rice/runtime` | service state |
| Logs | `/var/log/smart-rice` | service logs |

`scripts/prepare-production-data.ps1` creates a copy-first
`SMART_RICE_RELEASE_<version>` payload with `PRODUCTION_DATASET_MANIFEST.json`,
`ASSET_MANIFEST.json`, `SHA256SUMS`, bootstrap/verify scripts, and a report.
It validates every curated TIFF against `deploy/paddy/manifest.json` and every
authoritative/display JPG against `deploy/paddy/preview-manifest.json`; no
source file is deleted. Preview records retain their semantic key, source hash,
safe crop rectangle, and display dimensions. Use `-AllowMissing` only for an
audit staging tree: a release with missing/hash-invalid source bytes must not
be uploaded.

On Linux, run `verify-production-data.sh` before
`bootstrap-production-data.sh`. Bootstrap is idempotent: an existing target is
accepted only when its SHA-256 matches, while a conflicting or non-file target
fails closed. MinIO import is performed through an authenticated `mc` alias,
never by writing the MinIO internal data directory. GeoServer data_dir remains
separate from the read-only raster volume.

The checkout contains scientific and preview manifests, but not the 48 large
data assets. The normal prepare command therefore requires external authority
roots and fails closed until all source bytes match their declared hashes.
