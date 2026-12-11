# Authentication and security hardening

This is the versioned security contract for the pre-production hardening
programme. It does not authorize production deployment and it does not claim
that source-level checks replace a real multi-user penetration test.

## Boundary contracts

- Credentials are accepted from `Authorization: Bearer` and the legacy
  `satoken` request header only. Query-string credentials are rejected because
  URLs enter browser history, reverse-proxy logs and referrer data.
- Normal local, isolated QA and production sessions use explicit, disjoint
  Redis databases and key namespaces (`local`, `qa-local`, `prod`). Namespace
  values are validated before any key is created.
- The absolute session lifetime is positive and the inactivity window is
  bounded. Local and QA policies are independently configurable. Production
  requires an owner-approved value at release validation time; no final
  production inactivity policy is asserted in source control.
- A prescription task remains owner-scoped even when another user is
  authorized for the same farm. Cross-owner lookup returns the same 404 as an
  absent task.
- Artifact download accepts an exact allow-listed basename. Directory
  separators, traversal markers and CR/LF are rejected rather than normalized.
- The optional prescription input-file preview uses the authenticated session
  header and task-owner scope. Its former HMAC query credential and unused
  secret contract have been removed.
- Public 5xx responses contain a generic message. The global exception
  boundary and manually handled binary/object-storage endpoints do not reflect
  internal exception messages. Application logging uses stable operation,
  outcome and exception-class fields; raw throwable messages and stack traces
  are rejected by a repository-wide source contract. Sa-Token operation logs
  are disabled because the framework logs raw credential values on login.
- Production has no configured cross-origin allow-list. The same-origin Caddy
  route is therefore the only browser origin; absence of CORS response headers
  is intentional fail-closed behavior.

## Failure-mode matrix

| Failure mode | Expected / detection | Recovery | Automated evidence | Result |
|---|---|---|---|---|
| token in query string | Reject with 401; never consume URL credential | Client sends Bearer header | `AuthChainInterceptorTest`, source contract | PASS |
| stale/replaced token | Redis latest-token mapping differs, return 401 | Re-authenticate | interceptor contract + existing login policy | PASS |
| NORMAL/QA collision | Different Redis DB and validated key namespace | Restart correct governed entry | launcher/source + production mutation tests | PASS |
| unbounded inactive session | Positive bounded per-environment setting required | Re-authenticate after inactivity | production mutation test | PASS |
| same-farm cross-user task IDOR | Return indistinguishable 404 | Owner or authorized admin accesses task | `FarmScopeServiceTest` | PASS |
| artifact traversal / CRLF | Reject before path resolution | Send exact allow-listed basename | `BusiPrescriptionArtifactPathsTest` | PASS |
| internal exception detail | HTTP 5xx and logs omit raw detail | Correlate through internal typed service logs | handler and binary endpoint tests | PASS |
| invalid/expired token | Uniform 401 | Re-authenticate | existing interceptor behavior | PASS |
| role violation | Uniform 403 without stack | Obtain authorized role | global handler behavior | PASS |
| real cross-user API/download attempt | Owner/farm guard must reject | None; audit denial | isolated 12654 backend: task and ZIP download both 404 | PASS |
| expired-session browser UX | End loading, show login path once | Re-authenticate | browser failure-state matrix | PENDING |

## Deliberate compatibility

Cesium WMS requests already use `Resource.headers` with both Bearer and legacy
header credentials. Removing query-string authentication therefore does not
remove map authentication. The legacy header remains during this hardening
phase to avoid an unrelated client migration; it is not placed in URLs.

## Executed non-production evidence

The isolated 12654 drill uses an ephemeral database user, Redis database 12 and
the `qa-local` namespace. It proved Bearer-header WMS loading, malformed JSON
400 handling, missing/query-only/logged-out credential 401 handling, same-farm
cross-owner task and ZIP-download 404 behavior, logout blacklist/mapping
lifecycle, and non-interference with local/prod namespace markers. The drill
then removed its database user, Redis keys and listener and rescanned evidence.

Final evidence:
`E:\A-PL\Ashanghai\smart-rice\.runtime\preproduction-hardening\auth-security-live-20260914-143742`

- Java regression: 302 tests, 0 failures/errors, 1 skipped.
- Production artifact mutation tests: 38 tests, 0 failures.
- Public response, Backend log, Adapter log and evidence secret scans: 0 each.
- Runtime/browser network URL credential count: 0. Query-only credentials occur
  only as negative mutation-test inputs and are rejected with 401.
- Cleanup listener, ephemeral database user and ephemeral Redis key counts: 0.

Current policy status: local defaults to 28,800 seconds and QA defaults to
3,600 seconds, with separate environment overrides. Production is
`PENDING_POLICY`; release validation fails if the protected environment does
not supply an approved value between 300 and 86,400 seconds.
