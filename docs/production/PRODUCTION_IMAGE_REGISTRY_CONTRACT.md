# Smart Rice production image registry contract

This document is the versioned, static contract for producing and consuming a
Smart Rice production image set. It deliberately contains no release-specific
digests, credentials, or provider keys. A release records those values outside
Git in `PRODUCTION_IMAGE_PIN_MANIFEST.env`.

## Registry and source identity

The production registry is fixed to `ghcr.io` and the `faymjan` namespace.
The seven application repositories are:

| component | repository | algorithm/source identity | packaging contract identity | build context / Dockerfile |
| --- | --- | --- | --- |
| web | `ghcr.io/faymjan/smart-rice-web` | final clean Smart Rice `main` merge SHA | final clean Smart Rice `main` merge SHA | `web` / `web/Dockerfile.production` |
| spring | `ghcr.io/faymjan/smart-rice-spring` | final clean Smart Rice `main` merge SHA | final clean Smart Rice `main` merge SHA | `server` / `server/Dockerfile.production` |
| adapter | `ghcr.io/faymjan/smart-rice-adapter` | final clean Smart Rice `main` merge SHA | final clean Smart Rice `main` merge SHA | `rice-algorithms-server` / `rice-algorithms-server/Dockerfile` |
| cultivation | `ghcr.io/faymjan/smart-rice-cultivation` | canonical `f68bd7f0f2d8f33e28183f57e52d3063badfad2d` | canonical `1343de002cecd8a9f24a952b21ea471d783a1805` | approved source worktree; packaging worktree `cultivation_algorithm/Dockerfile.production` |
| rgb | `ghcr.io/faymjan/smart-rice-rgb` | canonical `e1276f97b17ef2a70b7eacb644f86cd0df568d00` | canonical `e1276f97b17ef2a70b7eacb644f86cd0df568d00` | canonical repository, exact commit; `rgb_fertilizer/Dockerfile.production` |
| multispectral | `ghcr.io/faymjan/smart-rice-multispectral` | canonical `31e03e13b44699513aa519b3fb81ba5e7ae3aa0e` | canonical `1343de002cecd8a9f24a952b21ea471d783a1805` | approved source worktree; packaging worktree `uav_multispectral_fertilizer/Dockerfile.production` |
| satellite | `ghcr.io/faymjan/smart-rice-satellite` | canonical `31e03e13b44699513aa519b3fb81ba5e7ae3aa0e` | canonical `1343de002cecd8a9f24a952b21ea471d783a1805` | approved source worktree; packaging worktree `satellite_fertilizer/Dockerfile.production` |

The canonical repository root may be dirty. Builds therefore use detached
worktrees created from the exact source commits above; a dirty canonical
checkout is never copied into an image or used as identity evidence. Packaging
files may come from a separately pinned packaging-contract worktree, but the
Docker build context must remain the approved source worktree. The image must
record both identities: `org.opencontainers.image.revision` is the algorithm
source commit and `org.opencontainers.image.smart-rice.packaging-revision` is
the packaging contract commit. A packaging commit never upgrades or replaces
the algorithm source identity.

For cultivation, multispectral, and satellite the approved source commits
predate their production Dockerfiles. The packaging contract is therefore
`1343de002cecd8a9f24a952b21ea471d783a1805`, and the Dockerfile is passed with
`-f` from that packaging worktree while the context is the matching approved
source worktree. `COPY` and `ADD` may read only files present in that source
context.

## Build and publish rules

1. Fetch and fast-forward the Smart Rice root to the final `origin/main` SHA.
   Require a clean worktree before building Web, Spring, or Adapter.
2. Verify locked dependencies and run the component checks. Web must run
   `pnpm install --frozen-lockfile`, `pnpm run type-check`, and `pnpm run build`.
3. Build all images for `linux/amd64` with BuildKit and `--provenance=false`.
   Every external base image is an exact `repository@sha256:digest` reference.
4. Web receives `VITE_TDT_ACCESS_KEY` through a BuildKit secret at build time.
   The value is never written to a repository file, build argument, log, or
   release report. Server/provider/database credentials remain runtime secrets
   and must not be baked into any layer.
5. Tag images only with a readable release tag during the build. Push the seven
   Smart Rice repositories in the order shown in the build script. The first
   real push is the GHCR write-capability check; an authorization failure stops
   all remaining pushes.
6. After each push, resolve the registry manifest and record the complete
   `repository@sha256:<64-hex>` reference. Verify the manifest includes
   `linux/amd64` before accepting it.

## Third-party baseline contract

Compose requires exactly six third-party images: Caddy, PostGIS, Redis, MinIO,
MinIO Client, and GeoServer. Each baseline must use an official/upstream image,
an explicit non-floating version tag (never `latest` or a major-only tag), and a
verified `linux/amd64` manifest. Existing runtime evidence is preferred. When
no approved version exists, the selected version is a new baseline only after an
isolated, non-production Compose compatibility smoke:

- Caddy config validation and container start.
- PostGIS start/readiness and expected extension capability.
- Redis start/readiness and authenticated ping.
- MinIO start and health endpoint.
- MinIO Client read-only version/health operation against the matching MinIO.
- GeoServer start/readiness with the declared data directory and admin variable
  contract.

The smoke uses a separate project/network and non-production ports. It never
changes the fixed production runtime or disables TLS verification. The selected
tag is resolved to a digest only after the smoke passes.

## Release-only pin manifest

The release process generates `PRODUCTION_IMAGE_PIN_MANIFEST.env` outside the
source tree. It contains exactly these 13 keys from
`docker-compose.production.yml`:

`CADDY_IMAGE`, `SMART_RICE_WEB_IMAGE`, `SMART_RICE_SPRING_IMAGE`,
`SMART_RICE_ADAPTER_IMAGE`, `SMART_RICE_CULTIVATION_IMAGE`,
`SMART_RICE_RGB_IMAGE`, `SMART_RICE_MULTISPECTRAL_IMAGE`,
`SMART_RICE_SATELLITE_IMAGE`, `POSTGIS_IMAGE`, `REDIS_IMAGE`, `MINIO_IMAGE`,
`MINIO_MC_IMAGE`, and `GEOSERVER_IMAGE`.

Every value must match `^.+@sha256:[0-9a-f]{64}$`, resolve from the registry, and
have a `linux/amd64` manifest. The file is consumed by the deployment handoff
and is never committed to `main`; only this generation/consumption contract is
versioned.

