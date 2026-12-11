# Storage, database, Redis and GeoServer hardening

## Outcome and boundary

The 2026-09-14 non-production recovery drill used the real local Smart Rice
PostgreSQL database, object bucket and GeoServer catalog. Restores were made
only into isolated targets created by the drill. The production server was not
contacted or changed.

Evidence is outside Git at:

`E:\A-PL\Ashanghai\smart-rice\.runtime\preproduction-hardening\storage-20260914T041007Z`

Final accepted evidence sets are:

- `postgres-final3`: custom-format logical backup, 43 tables, 115 fields and
  16 WMS rows; field/WMS SHA-256 row fingerprints match after restore; the
  least-privilege grants were reapplied without changing the role password;
  application-role rollback passed; the temporary database was dropped.
- `object-storage-final`: 87 objects and 28,116,831 bytes were downloaded,
  restored into a new drill bucket and compared by SHA-256; the drill bucket
  was deleted and zero drill buckets remained.
- `geoserver-final`: 2,090 files and 5,417,852,871 logical bytes were archived
  while the source tree remained stable, extracted with long-path support and
  compared file by file. The restored catalog then started on isolated port
  18080; WMS capabilities and a representative
  `paddy_condition:SH_GY_TIFF` GetMap returned successfully. The listener was
  stopped and zero isolated listeners remained.
- `redis-final2`: a separate Redis on 16379 was killed abruptly and restarted
  from AOF. DB 10/11 isolation, RGB/UAV/Satellite key-prefix isolation,
  bounded TTLs, dependency-down classification and orphan cleanup passed.

Earlier failed evidence directories are intentionally retained as audit
history. They contain no credentials. They prove that the drill detected and
then closed RustFS bulk-delete incompatibility, Windows long-path extraction,
GeoServer custom-port precedence, Redis down-classification and PostgreSQL
post-restore grant gaps.

This is not yet an off-host disaster-recovery proof. An independent encrypted
backup destination, owner-approved retention and RTO/RPO, and a
production-image topology rehearsal remain mandatory before final readiness.

## Failure-mode matrix

| Component | Failure mode | Expected behavior | Actual behavior / detection | Recovery | Test | Result | Evidence |
|---|---|---|---|---|---|---|---|
| PostgreSQL | corrupt/incomplete logical restore | fail on first restore error; never clean an existing database | `pg_restore --exit-on-error`; target must be absent and strictly named | drop only drill-created target | real custom dump/restore | PASS | `postgres-final3/postgres-restore-evidence.json` |
| PostgreSQL | ACL omitted by portable backup | business data restores but app access remains fail-closed until grants are reapplied | first drill correctly rejected missing table CRUD | password-free least-privilege grant bootstrap, then role verification | real restore retry | PASS | `postgres-final3` |
| PostgreSQL | transaction partial failure | rollback preserves pre-savepoint value | application role observed `baseline` after rollback | database transaction rollback | real SQL transaction | PASS | `transactionRollback=PASS` |
| PostgreSQL | duplicate migration execution | second execution changes no applied migration | ledger checks versioned manifest SHA-256 | skip identical migration; reject checksum drift | fresh DB plus replay | PASS | `test-cultivation-soil-migration.ps1` |
| PostgreSQL | pool exhaustion / slow acquire | bounded wait and request failure, no permanent thread wait | Hikari limits and 10s acquisition contract enforced | pool recovers when dependency returns | Compose/config mutation tests | PASS (contract) | production contract suite |
| PostgreSQL | engine crash/restart | reconnect and task reconciliation | not yet run against an isolated production PostGIS image | production-like restart drill | pending | FAIL | final dry-run blocker |
| Redis | process crash | explicit unavailable classification; no false identity error | connection reset and connect timeout both classified unavailable | AOF restart | real isolated abrupt kill | PASS | `redis-final2/redis-recovery-evidence.json` |
| Redis | state restart | persisted bounded-TTL state returns; DB namespaces do not mix | all drill values and TTLs recovered | restart from AOF everysec | real isolated restart | PASS | `redis-final2` |
| Redis | pool exhaustion | bounded 2s wait; never `-1ms` | local and production settings changed to bounded pool | fail request/task dependency readiness | config mutation tests | PASS (contract) | production contract suite |
| Redis | memory pressure | reject writes rather than evict auth/task state | production uses 1536 MB plus `noeviction` | alert, free capacity, retry only idempotent operations | Compose mutation tests | PASS (contract) | production contract suite |
| Object storage | interrupted/partial restore | checksum mismatch fails; target never accepted | each source and restored body SHA-256 compared | delete only strict drill bucket | all 87 objects | PASS | `object-storage-final/s3-restore-evidence.json` |
| Object storage | RustFS bulk delete incompatibility | cleanup remains deterministic | `DeleteObjects` returned `MissingContentMD5` | bounded individual deletes | real failed and successful cleanup | PASS | failed audit plus `object-storage-final` |
| Object storage | malicious object key / ZIP traversal | reject absolute, `..`, backslash, empty/control segments and oversized key | shared policy now owns all operations and ZIP entries | return validation failure; no object request | Java behavior tests | PASS | `ObjectStorageKeyPolicyTest` |
| Object storage | endpoint down/slow | bounded connect/socket/attempt/total timeout | timeout contract enforced in PR #64 and Compose validation | explicit dependency unavailable; no unbounded retry | Java/production contract tests | PASS (contract) | PR #64 plus current suite |
| GeoServer | backup path over MAX_PATH | restore all catalog entries without truncation | first restore failed at a long RGB coverage path | traversal-safe extended-path extraction | real 2,090-file restore | PASS | `geoserver-final` |
| GeoServer | custom QA port | explicit port must override packaged 8080 | first isolated launch tried 8080 | Jetty CLI property moved after `start.jar` | real restored service on 18080 | PASS | `geoserver-service-restore-evidence.json` |
| GeoServer | duplicate publish | complete existing layer/store/style must not be destructively replaced | previous implementation always deleted first | reuse complete identity; clean only incomplete attempts | Adapter unit tests | PASS | `test_geoserver_publish_idempotency.py` |
| GeoServer | partial publish | never leave a reusable half-published layer | exception now removes partial store/style best-effort and rethrows | next attempt starts from incomplete-state cleanup | Adapter unit tests | PASS | same test |
| GeoServer | service restart from restored data | catalog and representative map must load | capabilities and GetMap succeeded on isolated restored instance | stop verified listener after acceptance | real service restore | PASS | `geoserver-final` |

## Configuration controls

- Spring Hikari: maximum 32, minimum idle 4, connect acquisition 10s,
  validation 5s, idle 10m and max lifetime 30m.
- Spring Redis/Lettuce: maximum 64, wait 2s, connect 5s and command 10s.
- Production Redis: AOF everysec, bounded 1536 MB and `noeviction`.
- S3: the bounded client timeouts from the task-lifecycle hardening remain
  mandatory.
- Restore target names are strict allow-listed identifiers and must not exist
  before a drill. No restore command uses `--clean`.

## Remaining production blockers

- Off-host encrypted copy and retention ownership are not configured.
- RTO and RPO have not been approved or measured against production-like
  images.
- Isolated production PostGIS crash/restart and application reconnect remain
  part of the production-like dry run.
- Full-stack host reboot, fault matrix, load test and minimum 12-hour soak are
  still open.
