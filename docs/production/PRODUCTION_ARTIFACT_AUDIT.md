# Production artifact closeout audit — 2026-09-11

Audited latest origin/main: `680766e6d76f84299eb13d4385d64c89e35d648d` (PR #51).
This audit is local only. No SSH, server command, deployment, DNS/certificate
change, business-data transfer or Canonical modification is authorized here.

## Discovery and provenance

Current main already contains `docker-compose.production.yml`, root/Web env
templates, `deploy/Caddyfile.production`, foundation audit/bootstrap, logrotate,
PostgreSQL role bootstrap, MinIO policy, validator and seven production docs.
Alternative Compose filenames, ops/infra/production directories, nginx build
configuration and Smart Rice Web/Spring production Dockerfiles are absent.
The adapter Dockerfile exists but is not a reviewed immutable release image.

The tracked foundation originated at
`b15596f60a9f261dba0657078baa5dceb3daa20c`, then was corrected by `3eeba26`,
`4ca1fe4` and `49673d9` (host preflight, logrotate line endings, registry-independent
foundation smoke). These are ancestors of the current main, not lost assets.
Current content and intervening diffs were inspected; no historical file was
blindly restored. Deleted `web/.env,production` is a malformed legacy filename,
superseded by the reviewed example; it is not a release configuration.

| Candidate | Classification | Decision |
|---|---|---|
| Tracked Compose, validator, DB bootstrap, production docs | B_REUSABLE_AFTER_UPDATE | Correct concrete drift below |
| Caddy route structure, logrotate, MinIO policy | A_REUSABLE_CURRENT | Retain routes/policy; add bounded access logging |
| Foundation provisioning history | A_REUSABLE_CURRENT | Retain; add paddy paths; do not execute |
| Deleted malformed Web env | C_OBSOLETE | Do not restore |
| Ignored .runtime production drafts / credential prep | D_UNSAFE_OR_UNKNOWN | Not authoritative release source; no secret reuse |

## Corrections in this closeout

- Postgres init read POSTGRES_ADMIN_USER although Compose injects POSTGRES_USER.
- Real Caddy validation rejected `{env.PRODUCTION_DOMAIN}` as a certificate
  subject: site addresses require parse-time `{$PRODUCTION_DOMAIN}` substitution.
  Corrected the domain/email syntax; access logs strip headers and URI to avoid
  recording satoken or signed query tokens.
- Arbitrary Spring /error responses were incorrectly accepted as healthy.
- External weather/STAC consumers had no outbound network. They now have a
  separate egress network, **no host port**; DB/cache/GIS/storage remain data-only.
- Curated 16-asset production manifest, all accepted SLDs, read-only raster mount
  and restore contract were missing. Added without changing local data/semantics.
- Adapter writable output/temp paths did not match its persistent volume; RGB
  bounded-raster temporary root did not match its mount. Corrected deployment env.
- The validator accepted `@sha256:digest` placeholders as immutable and claimed
  proxy syntax from grep. Now use actual Compose interpolation, structural
  assertions, complete digest syntax, XML/hash checks, negative regression tests
  and a separately invoked real Caddy validator. Template mode is labelled and
  **never** certifies production readiness.
- Unconsumed API-key variables were falsely described as active adapter auth.
  They are no longer required; internal network isolation is the actual boundary.
- Gitleaks found two historical JWTs in comments in request.ts/request_v0.ts.
  Removed only those comments; no authentication behavior changed. Three other
  detections are reviewed non-secret DPAPI filenames/PEM parser marker literals.

## Remaining blocking evidence (not fixed by writing a template)

1. Reviewed, built, digest-pinned Linux release images for all 13 services:
   Web/Spring build recipes, matching public RSA configuration, adapter artifact
   dependencies, algorithm source/manifest identity and health tools must be
   verified. No Docker daemon is available in this local audit; no stack starts.
2. Exact GeoServer image env/data_dir UID behavior and scoped dynamic-publisher
   versus curated-reader credentials need an isolated runtime proof. A shared
   generic application account is not proof of workspace write isolation.
   Source inspection also confirms FarmScopedWmsProxyService forwards Accept,
   not GeoServer Basic authentication. Spring's GEOSERVER_PASSWORD currently
   serves OpsDashboardService; injecting it is not WMS authentication. A target
   with protected WMS reads therefore needs a reviewed proxy credential contract
   (or an explicitly approved internal-only read policy) before deployment.
3. Browser object upload/download/presign remains fail-closed at `/oss-server`;
   image/runtime path smoke and authorization behavior must be proved. Do not
   open raw MinIO or remove proxy protection merely to make a smoke test pass.
4. Protected production credentials must be newly provisioned in a separately
   authorized phase. Template interpolation is not evidence that keys exist.
5. Backup destination, retention/RPO/RTO and measured isolated restore/rollback
   are not yet approved/proven. Host capacity and limits need runtime evidence:
   service memory maxima exceed a 32 GiB host when summed; concurrency=1 alone
   is not a cross-service host admission guarantee.

Local product gates remain frozen: 16/16 paddy, 115/115 fields, desktop/mobile
visual PASS from PR #51. No product code changed in this closeout. Passing
static artifact checks does not close the above deployment blockers.

PRODUCTION_READINESS_GATE=BLOCKED
SERVER_DEPLOYMENT_TEST_READY=NO
READY_TO_DEPLOY=NO
