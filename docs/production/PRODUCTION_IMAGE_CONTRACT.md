# Release image contract and outstanding build evidence

Compose describes **13 digest-pinned images**, not a claim that those images
have already been built. Do not replace placeholders with invented digests.
The September 11 audit does not start the stack or modify Canonical sources.

## Smart Rice builds

- Web: clean approved release SHA, `web/pnpm-lock.yaml`, a reviewed pinned Node/
  pnpm builder, frozen-lockfile install, type-check, Vite build. Build with
  `VITE_BASE_API=/api`, the production public RSA half and origin-restricted
  browser map key. Runtime must serve `dist` on 8080 with Vue history fallback,
  real JS/CSS/Cesium assets and no caching of index.html across releases. Runtime
  must include `wget`, support read-only filesystem and the declared tmpfs paths.
  No dev server, private key, local .env or source secrets in the image.
- Spring: Java 17, Maven reactor `server/pom.xml`; run tests and package the
  executable smart-rice-server JAR from the same clean SHA. Runtime must include
  `curl`, `grep`, writable controlled /tmp and the native raster utilities needed
  by enabled input-preview/COG features. Prove RSA parsing, PostgreSQL app-role
  startup, Redis auth and S3 archive behavior with the selected image.
- Adapter: review existing rice-algorithms-server/Dockerfile and requirements;
  its mutable base/dependency resolution is not a release lock. Build with a
  reviewed base digest and recorded dependency inventory, retain curl and GDAL.
  Compose overrides ALLOW_LOCAL_TASK_STORE=0 and supplies production endpoints.
  All materialized outputs/temp directories must remain inside mapped storage.

Reviewed Linux Web/Spring Dockerfiles and successful release-image builds are
not present in the audited baseline. This is a blocking release deliverable,
not permission to reuse an arbitrary external image as if it had been audited.

## Algorithms

Use the exact accepted commits and fingerprints from the sole versioned pin
source `rice-algorithms-server/config/canonical-runtime-pins.json`;
validate /api/health, /api/version, /api/manifest and clean source identity.
The image must preserve verifiable source identity, not accept a mutable env
override as proof. Supply curl, required native tools/model assets, approved
UID/GID and all configured output/temp paths. Do not alter scientific formulas
or pins. Phenology is explicitly `NOT_APPLICABLE` and is not an enabled
production dependency.

## Infrastructure and release inventory

Record registry, complete digest, upstream version, SBOM/vulnerability result,
platform (Linux/amd64), build source SHA, UID/GID, healthcheck tooling, volume
write/read probe and dependency compatibility for Caddy, Web, Spring, adapter,
the four algorithms, PostGIS, Redis, MinIO, mc and GeoServer. Validate the
selected GeoServer image's admin env names and GEOSERVER_DATA_DIR behavior;
different images do not share a universal initialization contract.

Audit memory reservations and limits against actual host capacity, native
raster peak/temp-disk usage and global job concurrency. Do not equate summed
container maxima with a guaranteed fit on a 32 GiB host. Restore drills and
release routing smoke precede user deployment approval.
