# Smart Rice pre-production final validation report

## Current Wave 1 status (supersedes the historical snapshot below)

The authoritative current statuses are in
`deploy/PREPRODUCTION_FINAL_DEFECT_REGISTER.md`. Wave 1 evidence and limitations
are recorded in `deploy/PREPRODUCTION_WAVE1_CLOSURE_REPORT.md`.

The owner-approved policy in `docs/production/RELEASE_SECURITY_POLICY.md`
supersedes the former all-history-zero gate. Shared history rewrite and
protected-main force push are prohibited. SECRETS-001 is closed with accepted
historical residual risk after current source/build/runtime scans;
SECRETS-002 remains OPEN for the final production-artifact scan.

```text
OPEN_P0=0
OPEN_P1=10
WAVE1_OPEN_P1=4
P1_FAULT_001_STATUS=CLOSED
P1_M3M_001_STATUS=CLOSED
P1_SECRETS_001_STATUS=CLOSED_WITH_ACCEPTED_HISTORICAL_RESIDUAL_RISK
P1_SECRETS_002_STATUS=OPEN
P1_SESSION_POLICY_001_STATUS=CLOSED
P1_DR_001_STATUS=BLOCKED_OFF_HOST_DESTINATION_NOT_CONFIGURED
DR_OFF_HOST_COPY_GATE=BLOCKED
CURRENT_SOAK_OBSERVATIONAL_DATA=KEEP
CURRENT_SOAK_COUNTS_AS_FINAL_GATE=NO
HOST_REBOOT_CHECKPOINT_READY=NO
ACTUAL_HOST_REBOOT=NOT_EXECUTED
FINAL_PRODUCTION_READINESS_GATE=FAIL
PRODUCTION_DEPLOYMENT_ALLOWED=NO
PRODUCTION_DEPLOYED=NO
```

## Preserved original final-validation snapshot

Everything below describes the original `97f6ab8` validation run, including
its then-current fourteen blockers and superseded security rule. Its earlier
PASS/FAIL values and statement that the observational soak was running are
historical evidence, not current status. The observational run was stopped at
138 cycles with one genuine-weather error; no final soak has been started.

Validation run: `20260914-173741`

Evidence root: `.runtime/preproduction-final/20260914-173741/`

Release baseline: `97f6ab80e7aae4bcdbdb2135889edfb2d13e9a55`

Decision: **FAIL — production deployment is not allowed.**

The mandatory hard stop was reached because fourteen P1 defects remain open.
No production deployment was attempted, no host-reboot checkpoint was created,
and the Windows host was not rebooted. The partial soak process remains running
to preserve observational evidence, but cannot change this release decision
because its workload coverage is incomplete.

## Required final gate output

```text
FAILURE_MODE_MATRIX_GATE=FAIL
FAULT_INJECTION_GATE=FAIL
TASK_RECOVERY_MATRIX_GATE=FAIL

DB_BACKUP_RESTORE_FINAL=PASS
OBJECT_STORAGE_BACKUP_RESTORE_FINAL=PASS
GEOSERVER_BACKUP_RESTORE_FINAL=FAIL
REDIS_RECOVERY_MODEL=PASS

PRODUCTION_CONFIG_GATE=FAIL
PRODUCTION_LIKE_DRY_RUN_GATE=FAIL

LOAD_CAPACITY_GATE=FAIL
SOAK_GATE=FAIL
HOST_REBOOT_RECOVERY_GATE=FAIL

BACKEND_STACK_SINGLE_CONTROL_FINAL=PASS
FRONTEND_SINGLE_CONTROL_FINAL=PASS
BACKEND_LOG_ATTACH_FINAL=PASS
FRONTEND_LOG_ATTACH_FINAL=PASS

RGB_RELEASE_REGRESSION=FAIL
M3M_RELEASE_REGRESSION=FAIL
SATELLITE_RELEASE_REGRESSION=FAIL
CULTIVATION_RELEASE_REGRESSION=FAIL
REAL_115_FIELD_GATE=BLOCKED_VALID_INPUT_UNAVAILABLE

M3M_MANUAL_AOI_REQUIRED=NO
M3M_FIELD_REQUIRED=NO
M3M_SCOPE_SOURCE=UPLOADED_RASTER_FOOTPRINT
RGB_MANUAL_AOI_REQUIRED=NO
RGB_FIELD_REQUIRED=NO
RGB_SCOPE_SOURCE=UPLOADED_RASTER_FOOTPRINT
SATELLITE_AOI_REQUIRED=YES

FRONTEND_RELEASE_SMOKE_GATE=FAIL
AUTH_SECURITY_FINAL_GATE=PASS
SECRET_FINAL_GATE=FAIL
RUNTIME_IDENTITY_FINAL_GATE=PASS

OPEN_P0=0
OPEN_P1=14
OPEN_P2=0
OPEN_P3=0

ZERO_KNOWN_CRITICAL_DEFECTS=YES
ZERO_KNOWN_HIGH_DEFECTS=NO

ROOT_HEAD=97f6ab80e7aae4bcdbdb2135889edfb2d13e9a55
ORIGIN_MAIN_HEAD=97f6ab80e7aae4bcdbdb2135889edfb2d13e9a55
ROOT_HEAD_EQUALS_ORIGIN_MAIN=YES

PRODUCTION_DEPLOYED=NO
FINAL_PRODUCTION_READINESS_GATE=FAIL
SMART_RICE_PREPRODUCTION_HARDENING=OPEN
PRODUCTION_DEPLOYMENT_ALLOWED=NO
```

## Hard blockers

1. `P1-FAULT-001`: cultivation loses already accepted child work after a
   mid-flight runtime restart and delays the parent terminal result until the
   900-second deadline.
2. `P1-RELEASE-001`: no complete immutable digest-pinned image set exists and
   Docker image pulls are blocked by an unreachable daemon proxy; the full
   production-like dry-run matrix was not executable.
3. `P1-SOAK-001`: the 12-hour window is incomplete and the fixture omits
   periodic RGB, M3M, 10-field cultivation, COG and object upload/download.
4. `P1-RECOVERY-001`: host restart recovery was not executed; prerequisites
   failed and no explicit reboot confirmation was requested or supplied.
5. `P1-DR-001`: both current online GeoServer archive attempts failed closed;
   no approved RPO/RTO or encrypted independent restore proof exists.
6. `P1-SECRETS-001`: the protected production configuration and independent
   release credentials have not been provisioned.
7. `P1-SECRETS-002`: three confirmed sensitive occurrences remain reachable in
   Git history.
8. `P1-SESSION-POLICY-001`: no owner-approved bounded production inactivity
   timeout is recorded.
9. `P1-CAPACITY-001`: genuine daily weather is unavailable for the real
   115-field plan; placeholder weather remained disabled as required.
10. `P1-LOAD-001`: concurrent RGB, M3M and Satellite capacity, pool limits and
    resource-growth behavior were not certified.
11. `P1-BROWSER-001`: the real Chrome control transport could neither create
    nor attach a tab, so the five-viewport release smoke is absent.
12. `P1-RGB-001`: no approved valid in-service-area RGB fixture completed a new
    final-baseline happy path.
13. `P1-M3M-001`: the clean release baseline incorrectly returns HTTP 422 when
    manual AOI and fields are omitted. The workspace fix candidate passes, but
    is not committed/merged or present in a clean immutable release.
14. `P1-SATELLITE-001`: the approved STAC path fails closed with
    `STAC_NETWORK_ERROR`; no final successful Satellite artifact exists.

The authoritative reproduction, root cause, fix, test, evidence and residual
risk for each item are in `deploy/PREPRODUCTION_FINAL_DEFECT_REGISTER.md`.

## Fault injection and recovery

Nineteen scenarios A through S were exercised. Eighteen produced the expected
bounded failure/recovery behavior. Fault Q is the release-blocking exception:
the cultivation service returned healthy in 7.817 seconds, but accepted
in-flight children did not resume. The parent became `failed` after 905.775
seconds with 4 successful, 4 failed and 12 not-submitted children.

```text
FAULT_SCENARIO_COUNT=19
FAULT_SCENARIO_PASS_COUNT=18
FAULT_SCENARIO_FAIL_COUNT=1
NO_DATA_LOSS_UNDER_SUPPORTED_FAULTS=FAIL
NO_PERMANENT_RUNNING_TASK_AFTER_FAULT=PASS
ORPHAN_TASK_COUNT=0
ORPHAN_MANAGED_PROCESS_COUNT=0
NO_PERMANENT_RUNNING_TASK=PASS
NO_DUPLICATE_FINAL_ARTIFACT=PASS
NO_CROSS_TASK_CONTAMINATION=PASS
```

Primary evidence: `fault-injection/FI-Q-CULTIVATION-MIDFLIGHT.json`. PostgreSQL,
Redis, object storage, GeoServer, network-failure, corrupt-raster, duplicate
submission, backend mid-flight and adapter mid-flight records are colocated in
`fault-injection/`.

## Backup and disaster recovery

- PostgreSQL isolated restore: 7.219 seconds, 43 tables, 115 fields and 16 WMS
  records with the required fingerprints and cleanup — PASS.
- Object storage isolated restore: 9.063 seconds, 87 objects and 28,116,831
  bytes with exact SHA-256 matches and cleanup — PASS.
- Redis isolated AOF/no-eviction recovery: 19.953 seconds with the shared
  instance untouched — PASS.
- GeoServer isolated service restore and representative WMS previously passed,
  but both current online data-directory archives changed during capture and
  failed closed — final gate FAIL.

```text
RPO_TARGET=NOT_APPROVED
RTO_TARGET=NOT_APPROVED
RPO_PROVEN=NO
RTO_PROVEN=NO
```

Current evidence: `backup-restore-final2/summary.json` and
`backup-restore-geoserver-final3/`. Accepted isolated recovery evidence is under
`.runtime/preproduction-hardening/storage-20260914T041007Z/`.

## Production configuration and dry run

Static compose, Caddy, environment-contract, volume, pin, healthcheck and
restart-policy validation passed. This is not a production-like runtime proof:
there is no protected production environment, no reviewed full image set, and
no BUILD through START_AGAIN dry run.

```text
INTERNAL_PORTS_PUBLICLY_EXPOSED=NO
PRODUCTION_WINDOWS_PATH_REFERENCE_COUNT=0
SECRET_IN_IMAGE_COUNT=NOT_PROVEN
SECRET_IN_GIT_COUNT=3
SECRET_IN_COMPOSE_COUNT=0
HEALTHCHECK_GATE=PASS
RESTART_POLICY_GATE=PASS
VOLUME_PERSISTENCE_GATE=PASS
RUNTIME_PIN_GATE=PASS
PHENOLOGY_DRY_RUN=NOT_APPLICABLE
```

Evidence: `static/production-validator.log` and
`static/production-contract-tests.log`.

## Load and capacity

API tiers 1/5/10/20/50 completed 516 requests with zero errors. At 50 virtual
users, the worst workflow was task progress (`p50=1225.715 ms`,
`p95=2426.397 ms`, `max=2517.640 ms`). This supports a conservative API-only
operational ceiling of 40 users, but not the required system capacity gate.
Only four process snapshots across about 16 seconds were captured, and the
mandatory concurrent heavy algorithms were not tested.

```text
MAX_TESTED_CONCURRENT_USERS=50
MAX_SAFE_CONCURRENT_USERS=40_API_ONLY
MAX_SAFE_HEAVY_TASK_CONCURRENCY=NOT_CERTIFIED
CPU_P50=3.828_PERCENT_OBSERVED_SHORT_WINDOW
CPU_P95=6.970_PERCENT_OBSERVED_SHORT_WINDOW
CPU_MAX=7.320_PERCENT_OBSERVED_SHORT_WINDOW
MEMORY_P50=3034.35_MB_AGGREGATE_OBSERVED_SHORT_WINDOW
MEMORY_P95=3627.28_MB_AGGREGATE_OBSERVED_SHORT_WINDOW
MEMORY_MAX=3706.83_MB_AGGREGATE_OBSERVED_SHORT_WINDOW
DB_POOL_MAX=NOT_CAPTURED
HTTP_POOL_MAX=NOT_CAPTURED
THREAD_COUNT_MAX=591_AGGREGATE_OBSERVED
HANDLE_COUNT_MAX=8822_AGGREGATE_OBSERVED
API_P50=NOT_CAPTURED_AS_AGGREGATE
API_P95=2426.397_MS_WORST_WORKFLOW
API_P99=NOT_CAPTURED
ERROR_RATE=0_PERCENT
```

Evidence: `load/layered-load.json` and `load/process-metrics.json`.

## Soak status

At the decision snapshot (`2026-09-14T12:13:36.074Z`), the soak had completed
67 cycles over 1.101 hours with zero observed errors and one real 3-field heavy
run. Its target end is `2026-09-14T23:07:33.323Z`. Because both duration and
mandatory workload coverage fail the contract, leak and growth conclusions
cannot be made.

```text
SOAK_DURATION_HOURS=1.101_PARTIAL_AT_DECISION
SOAK_CRASH_COUNT=0_OBSERVED_PARTIAL
SOAK_STUCK_TASK_COUNT=0_OBSERVED_PARTIAL
SOAK_ORPHAN_TASK_COUNT=0_OBSERVED_PARTIAL
SOAK_ORPHAN_PROCESS_COUNT=0_OBSERVED_PARTIAL
SOAK_MEMORY_LEAK=NOT_ESTABLISHED
SOAK_HANDLE_LEAK=NOT_ESTABLISHED
SOAK_THREAD_LEAK=NOT_ESTABLISHED
SOAK_UNBOUNDED_LOG_GROWTH=NOT_ESTABLISHED
SOAK_UNBOUNDED_TEMP_GROWTH=NOT_ESTABLISHED
```

Live evidence: `soak/state.json`, `soak/cycles.jsonl` and
`soak/metrics.jsonl`.

## Host restart gate

```text
HOST_REBOOT_CHECKPOINT_READY=NO
READY_FOR_ACTUAL_HOST_REBOOT=NO
ACTUAL_HOST_REBOOT=NOT_EXECUTED
HOST_REBOOT_RECOVERY_GATE=FAIL
```

The prerequisite gates and worktree requirements were not met, so no
`host-reboot-resume.json` was created. Rebooting without the user's explicit
confirmation was neither attempted nor prepared.

## Control domains and release workflows

The accepted final-main two-control-domain regression remains passing for
backend and frontend reuse/log attach/stop, with no orphan managed process. Its
evidence is
`.runtime/preproduction-hardening/two-control-domain/premerge-20260914-153152/acceptance.json`.

The real 115-field cultivation attempt used non-placeholder inputs and stopped
after 65 successes when genuine daily weather became unavailable:

```text
REAL_115_FIELD_FINAL_REPORT_COUNT=0
REAL_115_FIELD_CHILD_COUNT=66
REAL_115_FIELD_CROSS_FIELD_COUNT=0_OBSERVED
REAL_115_FIELD_ORPHAN_COUNT=0
REAL_115_FIELD_TOTAL_TIME=65_SECONDS_TO_BLOCKED_TERMINAL
```

Evidence: `cultivation-115-plan-audit.json`.

RGB corrupt-input resilience passed 10/10, but a valid in-scope happy path is
absent. Satellite correctly retains its AOI preflight and fails closed because
STAC connectivity is unavailable. The clean M3M release baseline's AOI/field
requirement is a P1 defect. A minimal workspace candidate fixes that behavior
and clears stale success-state errors across RGB/UAV/Satellite; the same genuine
963,404,807-byte upload then completed USER_RANGE in 35 seconds without AOI or
fields, with PDF/TIF/ZIP/WMS all HTTP 200 and an empty persisted error field.
This fix-candidate PASS does not convert the unmodified release baseline to a
PASS. Evidence: `m3m-user-range-final-v5.json` and
`m3m-user-range-final-v5-db-invariant.json`.

## Browser, authentication, identity and secrets

- Real-browser smoke: FAIL because the enabled Chrome control channel could
  enumerate Chrome but could not create or attach a tab after reset.
- Authentication/security regression: PASS on the final main runtime.
- Component-scoped runtime identity: PASS on the final main runtime.
- Current final runtime evidence/logs: zero confirmed secrets after triage.
- Reachable Git history: three confirmed sensitive occurrences, so the strict
  history gate fails.

```text
FINAL_GIT_SECRET_SCAN_COUNT=3
FINAL_RUNTIME_EVIDENCE_SECRET_SCAN_COUNT=0
FINAL_LOG_SECRET_SCAN_COUNT=0
```

Evidence: `security/git-history.json`, `security/summary.json`,
`security/final-evidence-postreport.json`, `security/deploy-final.json` and
`security/final-evidence-triage.json`. Accepted auth evidence is
`.runtime/preproduction-hardening/auth-security-root-main-20260914-144720/result.json`;
identity evidence is
`.runtime/preproduction-hardening/component-scoped-identity/postmerge-20260914-163658/acceptance.json`.

## Verification of workspace fixes

```text
JAVA_TESTS=304_PASS_0_FAIL_0_ERROR_1_SKIPPED
PYTHON_TESTS=266_PASS_7_SKIPPED
ADAPTER_HEALTH_PROBE_CONTRACT=12_PASS
FRONTEND_TYPECHECK=PASS
FRONTEND_BUILD=PASS_WITH_NON_BLOCKING_CHUNK_WARNINGS
```

Final logs: `static/backend-maven-test-final.log`,
`static/adapter-pytest-final.log`,
`fault-injection/adapter-health-probe-contract-final.log`,
`static/frontend-typecheck.log`, and `static/frontend-build.log`.

The workspace fixes and both final report files remain uncommitted. They are
validation/fix candidates, not part of `ROOT_HEAD`. The pre-existing protected
user change in `web/src/Layout/screen-layout/ScreenHeader.vue` was not modified;
its final SHA-256 remains
`ED7DEF7ACAEE534ACA63DBAE9AC2A25C4595772E59A83D409F53F9049359A08B`.

## Final decision

The hard-stop rule applies at the first open P1; this run has fourteen. The
release is therefore conclusively **not ready for production**. Closure requires
all P1 entries in the defect register to be fixed and retested on a clean,
immutable, production-like candidate, followed by a complete 12-hour soak and
the separately confirmed host-reboot recovery checkpoint.

```text
PRODUCTION_DEPLOYMENT_ALLOWED=NO
BLOCKERS=P1-FAULT-001,P1-RELEASE-001,P1-SOAK-001,P1-RECOVERY-001,P1-DR-001,P1-SECRETS-001,P1-SECRETS-002,P1-SESSION-POLICY-001,P1-CAPACITY-001,P1-LOAD-001,P1-BROWSER-001,P1-RGB-001,P1-M3M-001,P1-SATELLITE-001
```
