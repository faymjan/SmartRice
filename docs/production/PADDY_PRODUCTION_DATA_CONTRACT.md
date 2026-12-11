# Paddy production data and GeoServer restore contract

This is a release contract, not a deployment record. No raster was copied to a
server and no production catalog was created by the September 11 audit.

## Immutable source selection

`deploy/paddy/manifest.json` selects exactly 16 accepted assets: 2024=6,
2025=4, 2026=6. It records the accepted semantic key, label, unit, stage, CRS,
bounds, byte size, original raster SHA256, native coverage/layer/store name,
and SLD hash. `sourceRelativePath` is relative to the owner's authoritative
local raster root; the root is supplied to tooling, never embedded in runtime
configuration. The local source audit and PR #51 browser results are the
provenance; no metadata or scientific meaning was reinterpreted.

`styles/` contains the exact accepted SLD content, with LF and one final
newline for Git portability. `sourceStyleSha256` records the pre-normalization
file hash; `styleSha256` verifies the shipped bytes. Color thresholds, NoData,
opacity and 2026 palettes are unchanged. Raster bytes are never transformed.

Validate without copying anything:

```sh
python3 deploy/validate-production-artifacts.py --source-root '<authority-root>'
python3 deploy/validate-production-artifacts.py --data-root '<staged-copy-root>'
```

## Future separately authorized copy

Destination: `/srv/smart-rice/data/paddy-condition/{2024,2025,2026}/<filename>`.
Copy only the manifest's 16 files into a new staging directory; reject a same
name with a different hash. Hash every source before transfer and every target
after transfer. Do not rewrite TIFF values, attach guessed metadata, or copy the
entire local GeoServer data_dir (it contains local security and demo workspaces).
Sidecars are not required: all 16 source TIFFs have embedded georeferencing.
Generated overviews, if later needed, are separate reviewed derivative assets.

Use owner `root`, a dedicated `smart-rice-data` group, directories 0750, files
0640. Give the selected GeoServer image's actual UID membership through a
reviewed numeric supplementary group; record image UID/GID and validate read
access before promotion. Do not guess the image UID or use chmod 777.
The Compose bind mount is **read-only**, same Linux path on host/container.
GeoServer data_dir remains a separate writable persistent volume.

## Rebuild/restore order (not executed by this audit)

1. In an isolated, explicitly authorized deployment/restore environment, select
   and verify the digest-pinned GeoServer image, data_dir path and admin env
   contract. Provision new production admin and application credentials.
2. Verify all 16 staged hashes and SLD XML/hashes. Back up the existing catalog,
   registry and old manifest before any mutation. Keep old release data intact.
3. Create workspace `paddy_condition` via authenticated internal REST
   `POST /rest/workspaces` with `{"workspace":{"name":"paddy_condition"}}`.
   Keep `rice_algorithm_server` for dynamic results. Application WMS access is
   restricted to authorized Spring routes; do not publish REST or port 8080.
4. For each manifest entry, POST a `GeoTIFF` coverage store at
   `/rest/workspaces/paddy_condition/coveragestores`, with its `store` name,
   enabled=true, and URL `file:/srv/smart-rice/data/paddy-condition/` plus
   `destinationRelativePath`. POST its coverage to that store's `/coverages`
   using `layer`, `nativeName`, `crs` and the recorded native/lat-lon bounds.
   Existing names must be compared and reconciled; never blindly overwrite.
5. Create each workspace SLD at `/rest/workspaces/paddy_condition/styles`
   (SLD media type `application/vnd.ogc.sld+xml`, name from `style`), then assign
   that default style to `/rest/layers/paddy_condition:<layer>`.
   Verify all 16 GetMap PNGs and GetLegendGraphic PNGs decode and are nonempty;
   inspect the accepted palette/NoData behavior and geographic extent.
6. Restore the approved business DB snapshot with the admin role, preserving
   all 115 accepted field geometries and business IDs. For the 16 curated
   `tb_wms_service` rows, retain the FULL_AREA_PADDY_CONDITION_V1 provenance and
   semantic mappings; replace only local service/source paths with manifest
   Linux paths and internal GeoServer URLs. Start rows SOURCE_DATA_REQUIRED;
   set ACTIVE_VERIFIED only after that target's own checks. Reapply the unique
   `(year, semanticKey/indicatorKey)` index and least-privilege grants. Never
   import local passwords, users' sessions, or local security XML.
7. Confirm catalog counts 6/4/6, backend-authorized WMS/legends 16/16, no direct
   GeoServer route, 115 locatable fields, login/logout and representative field
   popups before opening traffic. Clear only affected field/catalog caches.

Security: separate human catalog-publisher/admin authority from ordinary WMS
readers. Dynamic publisher rights belong only to `rice_algorithm_server`;
curated workspace write rights must not be granted to the dynamic adapter.
The exact image's GeoServer REST/security role behavior is an outstanding
integration gate: prove workspace isolation before production approval.
The current Spring WMS proxy does not forward GeoServer Basic credentials;
its injected GEOSERVER_PASSWORD is used by ops diagnostics, not that proxy.
Do not enable authenticated WMS reads and assume the env file fixes the request
path. A reviewed credential-forwarding contract or explicitly approved private
network read policy is required, with real target WMS authorization tests.

## Backup and rollback

Back up GeoServer data_dir, all 16 read-only rasters, shipped styles/manifest,
database snapshot and image digests as one release-consistent set. Encrypt
security configuration and store an off-host copy; verify checksums and test
restoration in isolation. For failure before traffic, revert catalog/registry
and volume release to the prior set together; do not mix old DB paths with new
stores. Never delete the prior release until restore and rollback acceptance.

PADDY_PRODUCTION_ASSET_EXPECTED_COUNT=16
PADDY_PRODUCTION_ASSET_COPY_EXECUTED=NO
Production ACTIVE_VERIFIED count is deliberately not asserted.
