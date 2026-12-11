# Production secrets contract — current consumers, not historical guesses

Production values belong outside Git at
`/srv/smart-rice/secrets/.env.production`, directory root:root 0700, file 0600.
Compose receives `--env-file`; never print rendered config, put secrets on a
command line, use build arguments for private keys, or reuse Windows DPAPI.
LOCAL_DPAPI_USED_IN_PRODUCTION=NO.

## Classification

Counts below are unique provisioned secret/key variables, not duplicate runtime
aliases. Usernames, bucket names and RSA **public** keys are config, not secrets.

| Provisioned variable | Class | Actual consumer / alias |
|---|---|---|
| POSTGRES_ADMIN_PASSWORD | REQUIRED | Bootstrap/migration only |
| POSTGRES_APP_PASSWORD | REQUIRED | Spring SMART_RICE_DB_PASSWORD; adapter RICE_ALGORITHMS_DB_PASSWORD |
| REDIS_PASSWORD | REQUIRED | Redis, Spring, adapter; derived CULTIVATION_REDIS_URL (URL-encode password) |
| MINIO_ROOT_PASSWORD | REQUIRED | Bootstrap, never application identity |
| MINIO_APP_ACCESS_KEY | REQUIRED | SMART_RICE_MINIO_ACCESS_KEY and RGB_S3_ACCESS_KEY |
| MINIO_APP_SECRET_KEY | REQUIRED | SMART_RICE_MINIO_SECRET_KEY and RGB_S3_SECRET_KEY |
| GEOSERVER_ADMIN_PASSWORD | REQUIRED | GeoServer bootstrap only |
| GEOSERVER_APP_PASSWORD | REQUIRED | GEOSERVER_PASSWORD runtime alias; scoped identities must be proven before deployment |
| SMART_RICE_RSA_PRIVATE_KEY | REQUIRED | Spring decrypt; never Web image |
| VISUAL_CROSSING_API_KEY | REQUIRED | Enabled Cultivation weather provider |
| VITE_TDT_ACCESS_KEY | REQUIRED | Browser map key, visible by design, restrict origin |
| SMART_RICE_TDT_SERVER_KEY | OPTIONAL | Server TianDiTu; explicitly disable/verify unavailable behavior if empty |
| SMART_RICE_OPENWEATHER_KEY | OPTIONAL | Weather fallback; empty behavior must be accepted |
| AMAP_WEB_SERVICE_KEY | OPTIONAL | Enabled Satellite paths may need it; promote to REQUIRED for those paths |
| RICE_ALGORITHMS_GEOSERVER_PASSWORD | UNUSED | No loader reads this spelling; real alias is GEOSERVER_PASSWORD |
| RICE_ALGORITHMS_API_KEY | UNUSED | Adapter has no consumer/auth enforcement |
| PRESCRIPTION_API_KEY | UNUSED | Spring can send a header, but adapter does not enforce it |
| CULTIVATION_API_KEY | UNUSED | Same; do not falsely certify shared-key authentication |
| VISUAL_CROSS_API_KEY | DEPRECATED | Wrong legacy spelling; use VISUAL_CROSSING_API_KEY |

PRODUCTION_REQUIRED_SECRET_COUNT=12
PRODUCTION_OPTIONAL_SECRET_COUNT=3
PRODUCTION_UNUSED_SECRET_COUNT=4
PRODUCTION_DEPRECATED_SECRET_COUNT=1

Evidence: Spring application.yml; adapter config/application_loader.py;
canonical_algorithm_client.py source pins and call contract; current Compose.
Canonical scientific implementations are not reopened by this audit.

## Release gates

- New independent production credentials, never local values or defaults.
- POSTGRES_APP_USER=smart_rice_app, NOSUPERUSER NOCREATEDB NOCREATEROLE
  NOBYPASSRLS. Migration/admin is separate; reapply grants after restore.
- New MinIO app identity distinct from root, bucket smart-rice-assets matches the
  shipped least-privilege policy. A changed bucket needs a reviewed policy.
- Separate curated publisher/admin, read-only curated WMS and dynamic workspace
  publisher authority. Existing shared GeoServer env is a deployment readiness
  blocker until the exact image/role configuration proves workspace isolation.
- Public RSA halves must match Spring and the Web build. Validate literal versus
  escaped newlines with the actual images; a nonempty env string is insufficient.
- Inspect selected Canonical image sources for credential exposure and revoke
  any exposed historical provider credential through the owner. Do not modify
  Canonical or rotate credentials as part of this audit.
- Secret scans cover the candidate tracked tree with redacted reports. They do
  not establish revocation or that all historical Git objects are secret-free.
- Never certify secret readiness from the NONSECRET_TEMPLATE validator mode.
