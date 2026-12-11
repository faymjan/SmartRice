# Smart Rice production topology

Product baseline: Smart Rice `680766e6d76f84299eb13d4385d64c89e35d648d` (PR #51).
Release images must use the exact clean merge SHA of the approved artifact PR,
recorded in a release manifest, not a permanently hardcoded old source commit.

## Artifact provenance

The tracked foundation dates from b15596f and is already in latest main.
See PRODUCTION_ARTIFACT_AUDIT.md for current discovery, historical classification
and concrete corrections. Ignored local drafts are not authoritative releases.

## Network

~~~text
Internet
  -> 80/443
  -> Caddy
       -> Web :8080
       -> Spring :12653

Spring
  -> Adapter :18088
  -> PostgreSQL :5432
  -> Redis :6379
  -> MinIO :9000
  -> GeoServer :8080

Adapter
  -> Cultivation :18001
  -> RGB :18256
  -> UAV_M3M :18255
  -> Satellite :24255
~~~

Only Caddy publishes host ports. `edge` carries proxy traffic. `app` and
`data` are Docker internal networks. There is no host networking, privileged
container, Docker socket mount, or published database/cache/object/GIS/admin
port. A separate non-publishing `egress` network permits Cultivation weather and
Satellite provider calls. Internal-only means no inbound public listener; it
does not mean provider calls can function on an isolated Docker network.
Public allowlist is 22 (key-only SSH management), 80 and 443. Prohibit Docker TCP
2375/2376 and audit Docker's host rules independently of UFW.

Phenology `19094` is intentionally absent because it is not enabled by current
Smart Rice. QA ports `12654` and `16540` are not production services.

## Algorithm image contract

The canonical repository does not currently ship reviewed Linux Dockerfiles for
the four enabled services. Compose therefore accepts only separately built,
immutable images whose `/api/version` and `/api/manifest` prove:

- the per-service source commit and manifest fingerprint in
  `rice-algorithms-server/config/canonical-runtime-pins.json`;
- a clean source worktree matching that single reviewed source.

No host-level Python/Java algorithm environment is assumed. Application
deployment remains blocked until those images and their digests exist.
The canonical runtime identity implementation reads Git metadata; the image
build must preserve verifiable source identity or inject an equally auditable,
reviewed build-time identity contract. A mutable runtime environment variable
is not accepted as source proof.

## Persistent paths

| Host path | Purpose |
|---|---|
| `/srv/smart-rice/data/postgres` | PostgreSQL cluster |
| `/srv/smart-rice/data/redis` | Redis AOF |
| `/srv/smart-rice/data/minio` | Object data |
| `/srv/smart-rice/data/geoserver` | GeoServer data directory |
| `/srv/smart-rice/data/paddy-condition` | 16 curated TIFFs, read-only to GeoServer |
| `/srv/smart-rice/data/algorithm-output` | Adapter/application artifacts |
| `/srv/smart-rice/data/algorithm-temp` | Shared bounded-raster temp and leases |
| `/srv/smart-rice/data/cultivation` | Cultivation outputs |
| `/srv/smart-rice/data/rgb` | RGB outputs |
| `/srv/smart-rice/data/multispectral` | UAV_M3M outputs |
| `/srv/smart-rice/data/satellite` | Satellite outputs |
| `/srv/smart-rice/logs/backend` | Spring rolling logs |
| `/srv/smart-rice/data/caddy` | Caddy state and future certificates |
| `/srv/smart-rice/backups` | Offline backup staging |
| `/srv/smart-rice/releases` | Immutable release manifests |

Container UID/GID ownership for each bind mount must be verified against the
selected digest-pinned image before application start. Foundation provisioning
creates the paths but does not guess image identities.

## Known fail-closed application gates

- Direct GeoServer and MinIO browser routes remain closed at Caddy.
- GeoServer application credentials must be provisioned separately and proven
  before starting Spring/Adapter.
- Browser-facing object/presign behavior must pass the application-deployment
  gate before `/oss-server` can be enabled.
- No container in this topology is started by foundation provisioning.
