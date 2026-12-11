# Production backup and restore runbook

## Scope

Back up PostgreSQL, MinIO objects, GeoServer data/configuration, release
manifests and the encrypted offline copy of the production secret store.
Redis is a cache/queue and is not the authoritative business-data backup.

Backups are staged under `/srv/smart-rice/backups` and copied to an independent,
access-controlled location. A backup left only on the same 320 GB system disk
does not satisfy disaster recovery.

## Required controls

- use timestamped directories and a manifest with SHA-256 checksums;
- run PostgreSQL logical backups with the migration/admin role;
- capture database version, schema migration state and image digests;
- preserve GeoServer styles, workspaces and data together;
- copy MinIO with a tool that preserves object names and metadata;
- never log database, MinIO, GeoServer or encryption credentials;
- encrypt secret backups separately;
- monitor disk at 80% warning and 90% critical;
- never run automatic volume/image prune.

## Restore order

1. Provision an isolated restore target with no public business traffic.
2. Restore PostgreSQL and verify the migration version.
3. Reapply and verify the `smart_rice_app` grants; verify all elevated role flags
   remain false.
4. Restore MinIO, then verify bucket/object counts and representative checksums.
5. Restore GeoServer data and verify representative GetCapabilities/GetMap
   requests without exposing its admin port.
6. Start Redis empty unless a separately justified queue recovery is required.
7. Start application services with the exact recorded image digests.
8. Run health, authentication, authorization, WMS and representative algorithm
   checks before allowing traffic.

Restore success must be proven on the isolated target. The existence of a
backup file alone is not a restore gate.

## Retention

The `PREPRODUCTION_RELEASE_POLICY` freezes these production targets:

| Data domain | RPO target | RTO target |
|---|---:|---:|
| PostgreSQL | 6 hours | 2 hours |
| Object storage | 24 hours | 4 hours |
| GeoServer | 24 hours | 4 hours |

Retain 7 daily recovery points and 4 weekly recovery points in the independent
encrypted destination. Policy approval does not prove attainment: measured
backup age and restore time from a real off-host copy must independently meet
these targets. Capacity checks must account for Docker images, PostgreSQL,
MinIO, GeoServer rasters, algorithm outputs, logs and backup staging on the
320 GB disk.

## Executable isolated drill

`deploy/storage-recovery-drill.py` implements the PostgreSQL, S3-compatible
object storage and GeoServer data-dir backup/restore checks. It only accepts a
previously absent `smart_rice_restore_drill_YYYYMMDDhhmmss` database, a
previously absent `smart-rice-restore-drill-*` bucket, and an empty evidence
directory. It never accepts a production database/bucket as a restore target,
never uses `pg_restore --clean`, and removes only targets it created.

`deploy/redis-recovery-drill.py` runs a separate high-port AOF crash/restart
test. It rejects the normal Redis, backend, frontend and Adapter ports.

Credentials must be supplied through the process environment or approved
secret store; never pass them as command arguments. Typical non-production
invocations are:

```text
python deploy/storage-recovery-drill.py postgres <connection and evidence arguments>
python deploy/storage-recovery-drill.py s3 <endpoint, bucket and evidence arguments>
python deploy/storage-recovery-drill.py geoserver <data-dir and evidence arguments>
python deploy/redis-recovery-drill.py <server executable, high port and evidence arguments>
```

The accepted 2026-09-14 local drill is recorded in
`STORAGE_DB_REDIS_GEOSERVER_HARDENING.md`. It does not replace the required
off-host encrypted copy and production-image topology rehearsal.

### GeoServer quiesced final acceptance

The final online archive failed because GeoServer changed `data_dir` during
capture. Stop the owned business stack before the snapshot; stopping new user
requests alone does not stop GeoServer's own catalog/log/cache writers.
`scripts/qa/wave1-geoserver-dr.ps1` refuses occupied business ports or a detected
source GeoServer process, uses the existing long-path-safe archive/restore
implementation, verifies every source/restored file, starts only the restored
catalog on loopback port 18080, and checks WMS capabilities and representative
GetMap. It also proves the source tree is unchanged after service acceptance.

```powershell
./scripts/qa/wave1-geoserver-dr.ps1 -EvidenceDir '<new-absolute-local-evidence-directory>'
```

Evidence includes measured archive/restore/service time and cleanup. The
script restricts evidence ACLs to its owner and SYSTEM, stops its isolated
process, and removes only the restore/temp directories it created. The
protected local ZIP and checksum manifest remain available for audit; they
contain security configuration and must never be committed or distributed.
Catalog references to external rasters still use the local mounted dataset.
This proves the local catalog/service restore, not independent off-host data
recovery. Keep P1-DR-001 open until encrypted independent-copy restore and
release-image topology are also proven. The RPO/RTO/retention targets are now
frozen above; their attainment is not yet proven.

## Production procedure contract (authorized environment only)

Use the approved Compose/env path from the deployment runbook. During a
maintenance window, stop new jobs and quiesce business writes before taking a
cross-service release snapshot. Do not stop an unrelated project or prune data.

```sh
# Secrets stay in container environment; never put passwords in arguments.
docker compose --env-file /srv/smart-rice/secrets/.env.production \
  -f docker-compose.production.yml exec -T postgis sh -ec \
  'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > '<new-backup-dir>/business.dump'
```

Record role definitions without exporting password hashes, extension versions,
schema revision, all 115 field EWKB checksums, 16 registry identities, image
digests and manifest SHA256. Provision independent target roles; do not replay
local administrative identities. PostgreSQL data_dir copying while running is
not an acceptable logical backup substitute.

Use an admin-controlled MinIO client to mirror bucket data/metadata into the
new protected backup set, then record object count/size and checksum evidence.
Quiesce GeoServer writes and archive its persistent data_dir plus the immutable
paddy manifest/SLDs and TIFF release. Security XML is sensitive: encrypt the
archive, restrict access, and never put it in Git. Back up provider/key material
separately encrypted; the backup manifest contains no secret values.

For an explicitly named **empty isolated restore database**, run pg_restore
with --no-owner --no-acl --exit-on-error under the target migration identity.
Do not use --clean against an existing business database. Then run the shipped
role/grant bootstrap and verify pg_roles flags and CRUD with smart_rice_app.
Restore object data, curated rasters and GeoServer catalog per
PADDY_PRODUCTION_DATA_CONTRACT.md; restart queues empty unless an approved
idempotent task reconciliation procedure says otherwise.

Restore acceptance includes 16/16 decoded maps and legends, 115 locatable
fields, representative popups, login/logout, one authorized object
upload/download and each enabled algorithm health/version/manifest contract.
Measure actual restore time/data loss against the frozen RTO/RPO targets,
retain off-host checksum evidence and rehearse rollback to the previous
release. The destination remains an operational prerequisite: never treat a
second directory on the production host as off-host, and report BLOCKED rather
than inventing a target or credentials.
