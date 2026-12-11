# Production volume mapping

All persistent state lives under `/srv/smart-rice`; no application data is
placed in `/tmp`, a source checkout, or an anonymous Docker volume.

| Service | Host path | Container path | Class |
|---|---|---|---|
| Caddy | `/srv/smart-rice/data/caddy/data` | `/data` | certificate/ACME state |
| Caddy | `/srv/smart-rice/data/caddy/config` | `/config` | proxy state |
| Spring | `/srv/smart-rice/data/app` | `/srv/smart-rice/data` | application artifacts |
| Spring | `/srv/smart-rice/logs/backend` | `/srv/smart-rice/logs` | rotating logs |
| Adapter | `/srv/smart-rice/data/algorithm-output` | `/srv/smart-rice/algorithm-data` | adapter artifacts |
| PostgreSQL | `/srv/smart-rice/data/postgres` | `/var/lib/postgresql/data` | authoritative database |
| Redis | `/srv/smart-rice/data/redis` | `/data` | AOF queue/cache state |
| MinIO | `/srv/smart-rice/data/minio` | `/data` | authoritative objects |
| GeoServer | `/srv/smart-rice/data/geoserver` | `/opt/geoserver_data` | GIS catalog/data |
| GeoServer | `/srv/smart-rice/data/paddy-condition` | `/srv/smart-rice/data/paddy-condition` | curated TIFFs, read-only |
| Cultivation | `/srv/smart-rice/data/cultivation/output` | `/opt/rice-algorithms/cultivation_algorithm/resources/output` | reports/artifacts |
| Cultivation | `/srv/smart-rice/data/cultivation/data` | `/opt/rice-algorithms/cultivation_algorithm/resources/data` | service state |
| RGB | `/srv/smart-rice/data/rgb` | `/opt/rice-algorithms/rgb_fertilizer/resources/output` | results |
| RGB | `/srv/smart-rice/data/algorithm-temp/rgb` | `/opt/rice-algorithms/rgb_fertilizer/resources/tmp` | bounded temporary data |
| UAV_M3M | `/srv/smart-rice/data/multispectral` | `/srv/rice-algorithms/output` | results |
| UAV_M3M | `/srv/smart-rice/data/algorithm-temp/uav*` | `/srv/rice-algorithms/input`, `/srv/rice-algorithms/temp` | bounded input/temp |
| Satellite | `/srv/smart-rice/data/satellite` | `/srv/rice-algorithms/output` | results |
| Satellite | `/srv/smart-rice/data/algorithm-temp/satellite*` | `/srv/rice-algorithms/input`, `/srv/rice-algorithms/temp` | bounded input/temp |

The canonical image contract fixes the source layout at
`/opt/rice-algorithms` for Cultivation and RGB, and honors `INPUT_BASE`,
`OUTPUT_BASE`, `TMP_ROOT` and `SMART_RASTER_TEMP_ROOT` for the other services.
Image UID/GID and write-access checks are mandatory before application start;
foundation provisioning creates directories as `root:smart-rice 0750` without
guessing container identities.

Adapter INPUT_BASE/OUTPUT_BASE/PREVIEW_ROOT/TMP_ROOT/CULTIVATION_OUTPUT_DIR now
resolve under its persistent algorithm-data mount. Spring upload-temp-dir
resolves inside its own app volume; canonical artifacts are streamed/materialized
by the adapter, not assumed to be the same host path across containers.
RGB SMART_RASTER_TEMP_ROOT is aligned to its mounted resources/tmp directory.
Curated data owner/group/permissions and release checksums are specified in
PADDY_PRODUCTION_DATA_CONTRACT.md; create the dedicated group only after the
selected GeoServer image identity is verified.

`/srv/smart-rice/backups` is staging only. PostgreSQL, MinIO and GeoServer
backups must also be copied to an independent, access-controlled target.
