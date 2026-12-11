# Task lifecycle, timeout and retry hardening matrix

Scope: PR-B of the pre-production hardening programme. This record covers
task orchestration and outbound-call bounds only. It does not close the final
production gate; live dependency fault injection, restore, reboot and soak
evidence remain mandatory.

## Outbound call contract

| Call site | Connect | Read/attempt | Total lifecycle | Retry limit/backoff | Retryable | Non-retryable |
|---|---:|---:|---:|---|---|---|
| Spring -> Cultivation Adapter | 5 s | 30 s | 900 s parent/child deadline | scheduler scan, bounded by deadline | transport, 408, 425, 429, 5xx | 4xx validation, malformed/identity response |
| Adapter -> Canonical runtimes | 10 s | max 30 s status read | service runtime timeout | 30 consecutive, 1 s; both configurable and clamped | transport, 408, 425, 429, 5xx unless V1 says `retryable=false` | validation, identity, explicit non-retryable V1 errors |
| Spring -> RGB COG status | 5 s | 5 s | 1,800 s ledger deadline | one lost-memory task resubmission | transport until ledger deadline; first 404 with intact source | second 404, bad payload, missing/empty success artifact |
| Adapter RGB COG subprocess | N/A | N/A | 1,800 s (1 s to 24 h clamp) | none | none | timeout/corrupt input: terminal failure and partial cleanup |
| TianDiTu/OpenWeather | 5 s | 15 s | 15 s response bound | none | none | any timeout/error returned as bounded upstream failure |
| Spring -> S3-compatible storage | 5 s | 600 s attempt; 300 s socket | 1,800 s SDK call | SDK bounded internal policy | SDK transport classification | business/permission failures |
| Production RQ UAV/Satellite/RGB ZIP | Redis 3 s | Redis 5 s | 3,600 s default, clamped 60 s to 24 h | RQ worker semantics | worker/process retry requires explicit resubmission | algorithm validation |

There is no request path with an intentionally infinite HTTP wait. Background
service reconnection loops are not request retries and must remain stoppable;
their own dependency/fault evidence is tracked in later PRs.

## Failure-mode evidence

| FAILURE_MODE | EXPECTED_BEHAVIOR | ACTUAL_BEHAVIOR after PR-B | DETECTION | RECOVERY | TEST | RESULT | EVIDENCE |
|---|---|---|---|---|---|---|---|
| HEALTH_TIMEOUT | Health remains lightweight during long COG work | COG runs in child process; status call is 5 s bounded | readiness and targeted COG test | task fails at deadline; health remains responsive | `test_rgb_cog_service.py` | PASS | timeout/cleanup tests |
| DEPENDENCY_SLOW | No unbounded caller thread | Geo/weather, S3, canonical and COG calls have explicit bounds | configuration/source contract | retry only where transient and lifecycle deadline remains | `ExternalIoTimeoutContractTest`, canonical client tests | PASS | Maven/Pytest reports |
| CONNECTION_REFUSED | Transient infrastructure failure is not identity mismatch | canonical/cultivation transient class retained for later scan | typed exception/error code | bounded scheduler/poller retry | `CultivationPerFieldExecutionTest`, canonical client tests | PASS | targeted suites |
| BAD_PAYLOAD | Malformed success/progress never becomes success | missing task identity, status, COG path or artifact fails closed | response validation | operator resubmission after cause fixed | COG/cultivation tests | PASS | targeted suites |
| PROCESS_CRASH | In-process task cannot remain permanently RUNNING | RGB restart orphan becomes FAILED in progress and PG; persisted Java records reach deadline | active-task registry plus Redis/ledger status | explicit resubmission | `test_rgb_restart_orphan_recovery.py`, maintenance tests | PASS | targeted suites |
| SERVICE_RESTART | Durable production tasks do not rely on Adapter daemon threads | UAV/Satellite/RGB ZIP require Redis RQ workers; readiness rejects missing workers | `/system/ready` queue probes | restart worker; queued jobs remain in Redis | system health/production artifact tests | PASS | compose and Pytest |
| REDIS_UNAVAILABLE | Production may not silently fall back to local memory/thread | readiness and enqueue fail closed under `REQUIRE_REDIS_QUEUE=1` | Redis ping/queue worker probe | restore Redis, then retry request | system health and dispatch tests | PASS | Pytest |
| STALE_TASK | Missing timestamps/identity cannot bypass timeout | Java maintenance and cultivation scans terminalize invalid legacy records | scheduled DB scan | resubmit after classification | `PrescriptionTaskMaintenanceTest`, cultivation tests | PASS | Maven report |
| ORPHAN_TASK | Lost COG identity or Adapter memory must not stay RUNNING | COG first 404 recovers once from original source; next fails; RGB in-process orphan fails | persisted source/attempt state and active registry | one safe COG replay or explicit resubmission | COG recovery/RGB restart tests | PASS | Maven/Pytest |
| TASK_TIMEOUT | All long tasks have a finite terminal deadline | Cultivation 900 s, COG 1,800 s, RQ 60 s–24 h | monotonic/ledger deadline | child termination and partial cleanup | maintenance, COG and dispatch tests | PASS | targeted suites |
| PARTIAL_SUCCESS | Success requires durable, non-empty artifact | COG success without a real file is FAILED; parent report/storage transient remains retryable | artifact existence/size validation | bounded retry within parent deadline | COG/cultivation tests | PASS | targeted suites |
| CONCURRENT_REQUESTS | Domain state cannot cross-contaminate | RGB/UAV/Satellite Redis prefixes are distinct; RGB pool remains bounded | namespace contract | none needed | `test_task_progress_namespace_contract.py` | PASS | Pytest |
| OUTPUT_COLLISION | Replay reuses task ledger safely and never invents source | COG recovery uses persisted source and a bounded attempt counter | source path and recovery metadata | fail after one replay | `CogTransferTaskRecoveryTest` | PASS | Maven report |
| TEMP_FILE_LEAK | Failed/timed-out conversion leaves no partial artifact | COG deletes partial output and closes queues | filesystem assertion | automatic finally cleanup | `test_rgb_cog_service.py` | PASS | Pytest |
| VERSION_DRIFT | Runtime errors stay separate from identity mismatch | transient HTTP/transport classified separately; runtime pins remain centralized | identity endpoints and pin manifest | no automatic pin mutation | canonical client and pin tests | PASS | `canonical-runtime-pins.json` |
| UNBOUNDED_WAIT | Static and runtime contracts expose finite upper bounds | identified bare Geo WebClient and partial S3 bounds were corrected | source scan and contract test | configuration override within clamps | `ExternalIoTimeoutContractTest` | PASS | Maven report |

## Known residual gates

- Abrupt RQ worker death and Redis restart require live fault-injection evidence;
  unit/config evidence alone cannot close those final gates.
- The local default Adapter virtual environment is damaged; the verified
  recovery environment works, but reproducible rebuild/launcher governance is
  an open P1.
- Production digest images are unavailable while the host Docker proxy points
  at an unreachable endpoint. No external Docker setting was changed.
- A minimum 12-hour soak has not started; this matrix must be rerun against the
  final merged baseline before production readiness can pass.
