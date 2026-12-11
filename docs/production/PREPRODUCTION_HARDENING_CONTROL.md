# Pre-production hardening control

This file is the tracked control plane for the failure-mode-driven hardening
programme. Passing a unit test or starting the local development topology does
not imply production readiness. Evidence is retained outside Git under
`.runtime/preproduction-hardening/<run-id>` and must contain no credentials.

## Component inventory

The mandatory inventory is Frontend, Spring Backend, Adapter, PostgreSQL,
Redis, MinIO/RustFS, GeoServer, RGB, M3M, Satellite, Cultivation, optional
Phenology, local and production process governance, task orchestration,
authentication/session isolation, upload/download, reports, GIS/raster,
production secrets, logs/metrics/audit, backup/restore, reverse proxy/TLS,
scheduled cleanup and host-restart recovery.

Phenology is currently `NOT_APPLICABLE`: Smart Rice does not consume the
separate canonical Phenology service. The UI's configured growth-stage
template is not an observed or predicted Phenology integration and must not be
labelled as measured field state.

## Defect register

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| P1-HEALTH-001 | P1 | Operations probes accepted any HTTP 2xx without requiring a boolean `ok`. | Fixed in Runtime/health PR; regression test required. |
| P1-IDENTITY-001 | P1 | Adapter execution and older production documents expected `31e03e13` even though PR #57 had accepted the later Canonical `e1276f9` runtime. | Proven as stale expectation drift, not runtime drift. e1276 provenance audit passed; one versioned pin source now feeds runtime and Adapter checks. |
| P1-READY-001 | P1 | Spring Compose health used unauthenticated `/auth/me=401`; Adapter Compose health checked liveness only. | Dedicated liveness/readiness/identity contracts added. |
| P1-OPS-001 | P1 | Production start/stop/restart/status/health commands were documentation snippets only. | Fail-closed executable control entrypoint added; real isolated idempotency/restart proof remains required. |
| P1-IMAGE-001 | P1 | Reviewed Web/Spring production Dockerfiles were absent; Adapter allowed mutable base/default local task store. | Dockerfiles and digest-only release build entrypoint added; real image build/digest/runtime proof remains required. |
| P1-DR-001 | P1 | PostgreSQL, object storage and GeoServer restore drills had not been executed. | Real local isolated restore now passes for 43 DB tables/115 fields/16 WMS rows, 87 objects and a 2,090-file GeoServer service/GetMap. Still OPEN until an encrypted off-host destination and production-image topology restore are proven. |
| P1-RECOVERY-001 | P1 | Full-stack restart/host-reboot recovery is not proven. | OPEN; production remains blocked. |
| P1-SOAK-001 | P1 | Minimum 12-hour post-fix soak has not completed. | OPEN; production remains blocked. |
| P1-FAULT-001 | P1 | Required dependency/process fault matrix is not fully executed. | OPEN; production remains blocked. |
| P1-RELEASE-001 | P1 | Digest-pinned canonical/application release images are not yet available. | OPEN; production remains blocked. |
| P1-TASK-001 | P1 | Persisted legacy tasks with missing timestamps/identities and transient dependency failures could remain RUNNING or be terminalized under the wrong class. | Fixed in PR-B implementation; targeted regression passed, live restart/fault proof pending. |
| P1-COG-001 | P1 | RGB COG child conversion had no total runtime deadline and could leave partial success artifacts. | Fixed in PR-B implementation with bounded child termination, cleanup and persisted one-attempt orphan recovery. |
| P1-QUEUE-001 | P1 | Production requested Redis queues but did not start the three RQ consumers, so tasks could stay queued forever. | Fixed in PR-B Compose/readiness implementation; production-like worker kill/restart proof pending. |
| P1-NAMESPACE-001 | P1 | UAV and Satellite reused one Redis progress prefix and therefore one cached callback instance, enabling cross-domain state contamination. | Fixed in PR-B with disjoint RGB/UAV/Satellite progress namespaces and contract tests. |
| P1-HTTP-001 | P1 | Geo/weather WebClient and parts of the S3 client had no complete response/API deadline. | Fixed in PR-B with configurable bounded connect, pool, socket, attempt and total timeouts. |
| P1-VENV-001 | P1 | The default local Adapter virtual environment was incomplete; only the separately rebuilt recovery venv was initially verified. | Fixed locally through the versioned UTF-8 bootstrap: stable `.runtime/venvs/adapter-local` passes `pip check`, core imports and the uvicorn CLI gate without changing source pins. |
| P1-LOCAL-CTRL-001 | P1 | Daily startup returned immediately when Backend/Frontend already ran, so a replacement operator console had no live log. | Fixed in the two-control runtime domain: verified reuse attaches the formal component log without starting a duplicate process. |
| P1-LOCAL-CTRL-002 | P1 | `stop-backend.cmd` left Canonical runtimes running and startup only checked rather than managed local infrastructure. | Fixed with an ownership-aware Backend Stack ensure/stop policy; shared PostgreSQL/Redis are never blindly stopped. |
| P1-LOCAL-CTRL-003 | P1 | GeoServer startup polluted the shared launcher process with an invalid `JAVA_HOME`, causing the subsequent Maven Backend build to fail. | Fixed by launching the verified Java executable directly without mutating the parent environment; covered by source contract and real restart acceptance. |
| P1-LOCAL-CTRL-004 | P1 | Backend readiness HTTP calls inherited the 500 ms polling cadence as a 1-second request timeout, misclassifying a healthy dependency summary as startup failure. | Fixed with independent bounded polling and per-request deadlines; validated against the real dependency dashboard. |
| P1-LOCAL-DRIFT-001 | P1 | The currently running local Spring process predates the dedicated unauthenticated readiness endpoints. | OPEN; restart only after merged root sync, then prove identity/readiness. |
| P1-STORAGE-KEY-001 | P1 | Object keys allowed traversal segments and directory ZIP creation trusted stored key names. | Fixed with one fail-closed object-key policy and Java behavior tests. |
| P1-GEOSERVER-PUBLISH-001 | P1 | Duplicate publish deleted a complete existing store before proving the replacement; a failure could remove a good map. | Fixed: complete store/layer/style identity is reused; incomplete attempts are cleaned and remain failed. |
| P1-REDIS-WAIT-001 | P1 | Spring Redis pool used unbounded `max-wait=-1ms`. | Fixed at bounded 2s; production mutation test rejects unbounded waits. |
| P1-GEOSERVER-PORT-001 | P1 | Local custom GeoServer port was overridden by packaged 8080, blocking isolated restore tests. | Fixed by authoritative Jetty command-line property order; real restored service passed on 18080. |
| P1-DB-ROLE-001 | P1 | Local `smart_rice_app` role retained `INHERIT`, drifting from the formal production bootstrap. | Membership count was zero; local role was safely hardened to NOINHERIT and source/restored least-privilege contracts now pass. |
| P1-RASTER-001 | P1 | RGB COG accepted metadata-only/malformed inputs without stable raster failure classes, bounded dimensions or readable-block checks. | Fixed in raster/GIS implementation: strict source contract, terminal error classes, partial cleanup and production resource limits; isolated executable drill passed. |
| P1-AUTH-NAMESPACE-001 | P1 | Java auth/upload/rate-limit Redis keys were hard-coded to `prod`, so environment identity was misleading and could collide when Redis DB configuration drifted. | Fixed with validated `local`/`qa-local`/`prod` namespaces plus explicit launcher and production contracts. |
| P1-AUTH-URL-001 | P1 | The auth interceptor accepted `satoken` from query strings, allowing credentials to enter URL logs/history. | Fixed: query credentials are rejected; Bearer and the legacy request header remain. |
| P1-SESSION-001 | P1 | Session inactivity was unbounded (`active-timeout=-1`). | Configuration defect fixed: local and QA have independent policy inputs and production requires an owner-approved bounded value. Production policy value remains PENDING_POLICY. |
| P1-ERROR-LEAK-001 | P1 | Global/manual HTTP error boundaries reflected raw internal exception messages and application logs could repeat throwable/downstream text. | Fixed: 5xx bodies are generic, status is truthful, Sa-Token raw credential logging is disabled, and application logs retain structured operation/outcome/errorClass without raw throwables. |
| P1-AUTH-LIVE-001 | P1 | A real isolated multi-user IDOR/session/download drill had not been recorded after the auth changes. | Fixed: isolated 12654 live drill passed WMS Bearer auth, negative token states, same-farm cross-owner task/download 404, logout and local/QA/prod namespace isolation; ephemeral residue counts are zero. |

P0 findings: none proven at the creation of this control. This is not a claim
that later security, data-integrity or recovery tests cannot discover one.

## Gate rule

The final gate remains `FAIL` while any P0/P1 row is open, any required matrix
record lacks executable evidence, backup/restore and restart recovery are not
proven, the 12-hour soak is incomplete, or production-like release images are
unavailable. `ABSOLUTE_ZERO_BUGS` is never claimed.
