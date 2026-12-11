# Production deployment runbook

This runbook separates foundation work from application deployment. The
foundation phase must not run `docker compose up`.

## 1. Foundation

1. Verify the Tencent Lighthouse identity, Ubuntu 24.04, CPU, RAM, disk, inode,
   time, current SSH port, current listeners and sudo access.
   Run `deploy/audit-foundation.sh` before any mutation and retain its output.
2. Verify key authentication from a second local session before changing SSH
   authentication settings.
3. Run `deploy/provision-foundation.sh` with sudo.
4. If a reboot is required, confirm there is no business traffic, reboot, then
   recheck SSH, UFW, Docker, NTP, disk and memory.
5. Record the foundation gate. Stop if any internal service is publicly
   listening or if Docker exposes TCP 2375/2376.

## 2. Release preparation

Application deployment is a separate task. Before it starts:

1. Build Smart Rice images from the exact clean merge SHA of the approved
   artifact PR; record that full SHA with all image digests in the release
   manifest. The source must include product baseline PR #51.
2. Build canonical images only from the source commits in
   `PRODUCTION_TOPOLOGY.md` and verify version/manifest identity.
3. Push all images to an approved registry and replace every example image with
   a digest-pinned reference.
4. Generate new production credentials in
   `/srv/smart-rice/secrets/.env.production`. Do not reuse local DPAPI values.
5. Build the Web image with the production RSA public key and restricted
   browser key. Keep private keys out of build arguments and layers.
6. Validate:

~~~sh
docker compose \
  --env-file /srv/smart-rice/secrets/.env.production \
  -f docker-compose.production.yml config --quiet
~~~

This command renders configuration only. It does not start containers.
Run `deploy/validate-production-artifacts.sh --env-file <protected-env-path>` to
assert the published-port, internal-network, privilege and immutable-image
gates without starting containers.
Run without arguments for NONSECRET_TEMPLATE interpolation tests only. Install
PyYAML in an isolated audit environment. Supply `--caddy <executable>` for real
Caddy syntax validation; omission must remain NOT_RUN, never a grep-based PASS.

## 3. Start and stop

These commands are intentionally deferred until the separately authorized
application-deployment phase:

~~~sh
docker compose --env-file /srv/smart-rice/secrets/.env.production \
  -f docker-compose.production.yml pull
docker compose --env-file /srv/smart-rice/secrets/.env.production \
  -f docker-compose.production.yml up -d
docker compose --env-file /srv/smart-rice/secrets/.env.production \
  -f docker-compose.production.yml down
docker compose --env-file /srv/smart-rice/secrets/.env.production \
  -f docker-compose.production.yml restart <reviewed-service>
docker compose --env-file /srv/smart-rice/secrets/.env.production \
  -f docker-compose.production.yml ps --all
~~~

Never use `down -v` in production. Never use an automatic prune command that
can remove active images, build cache or volumes.

## 4. Health checks

After application deployment, verify from the host:

- only the SSH management port, 80 and 443 are publicly reachable;
- `docker compose ps` reports healthy services;
- Caddy serves the Web and `/api`;
- login, logout and `/auth/me` work;
- Spring uses `smart_rice_app` and role flags are all false;
- Adapter `/system/health` passes;
- each canonical `/api/health`, `/api/version` and `/api/manifest` matches the
  frozen source identity;
- PostgreSQL, Redis, MinIO and GeoServer are reachable only on internal Docker
  networks;
- one authorized WMS request works through Spring while direct GeoServer access
  remains closed;
- object upload/download/presign behavior is explicitly proven before enabling
  any Caddy object route.

## 5. Rollback

Record the previous Compose file, env-contract version and image digests under
`/srv/smart-rice/releases/<release-id>`. Roll back by selecting the previous
digest set and applying the same Compose file. Database rollback requires a
tested backup/restore decision; do not reverse migrations blindly.
