# Smart Rice P1 blocker classification — Wave 1

Current authoritative status is in `PREPRODUCTION_FINAL_DEFECT_REGISTER.md`.
The sections below preserve the initial classification and the first W1-C
governance checkpoint. The owner subsequently rejected rewrite/force push and
approved `docs/production/RELEASE_SECURITY_POLICY.md`: SECRETS-001 closes with
accepted historical residual risk after current scans; SECRETS-002 stays OPEN
for final-artifact scanning. The earlier strict-history/rewrite requirements
below are superseded and must not be acted upon. W1-D/E continuation results
are in `PREPRODUCTION_WAVE1_CLOSURE_REPORT.md`.

Baseline: `97f6ab80e7aae4bcdbdb2135889edfb2d13e9a55`

Source of truth: `deploy/PREPRODUCTION_FINAL_DEFECT_REGISTER.md`

Classification precedes any Wave 1 implementation or closure decision.

## P1-FAULT-001

```text
DEFECT_ID=P1-FAULT-001
CLASSIFICATION=CONFIRMED_RUNTIME/RECOVERY_DEFECT
ACTUAL_ROOT_CAUSE=Canonical task status is persisted in Redis, but accepted work executes in a process-local daemon thread. A Canonical restart leaves a durable RUNNING record with no worker; Backend persists field/task/accepted time/canonical build identity but no input fingerprint or recovery attempt ledger, and waits for the 900-second parent deadline.
IS_CODE_CHANGE_REQUIRED=YES
BLOCKS_OTHER_VALIDATION=YES
DEPENDENCIES=Canonical runtime-instance identity; durable Backend field ledger; bounded deterministic resubmit; real restart fault injection
CLOSURE_PLAN=Expose runtime instance identity through the Adapter, persist child input fingerprint and attempt provenance in the PostgreSQL parent ledger, detect missing/restarted Canonical work within tens of seconds, resubmit at most the configured bound, ignore superseded results, and prove the three restart timing gates plus one-report/cardinality invariants.
```

## P1-RELEASE-001

```text
DEFECT_ID=P1-RELEASE-001
CLASSIFICATION=VALIDATION_NOT_YET_EXECUTED
ACTUAL_ROOT_CAUSE=The complete reviewed digest-pinned release image set and working registry path do not exist; Docker daemon image pulls use an unreachable proxy, so BUILD through START_AGAIN was not executed.
IS_CODE_CHANGE_REQUIRED=NO
BLOCKS_OTHER_VALIDATION=YES
DEPENDENCIES=Approved registry/proxy path; immutable image set; protected production-shaped configuration; production-like dry run
CLOSURE_PLAN=Keep OPEN after M3M merge; provision the release artifacts/environment and execute the complete production topology matrix.
```

## P1-SOAK-001

```text
DEFECT_ID=P1-SOAK-001
CLASSIFICATION=VALIDATION_EXECUTED_BUT_FAILED
ACTUAL_ROOT_CAUSE=The observational soak was shorter than 12 hours and omitted mandatory periodic RGB, M3M, 10-field Cultivation, COG and object upload/download workloads; cycle 120 also encountered genuine-weather unavailability.
IS_CODE_CHANGE_REQUIRED=NO
BLOCKS_OTHER_VALIDATION=NO
DEPENDENCIES=All functional/security/recovery P1 fixes merged; release regressions PASS; frozen load profile; complete safe soak fixtures
CLOSURE_PLAN=Preserve the 138-cycle observational data, do not count it as the final gate, and restart final timing from zero only after prerequisites pass.
```

## P1-RECOVERY-001

```text
DEFECT_ID=P1-RECOVERY-001
CLASSIFICATION=VALIDATION_NOT_YET_EXECUTED
ACTUAL_ROOT_CAUSE=Per the authoritative defect register this is the Windows host-restart gate, not the Cultivation process-restart defect. Its prerequisites failed, no checkpoint was created, and no explicit reboot confirmation was requested.
IS_CODE_CHANGE_REQUIRED=NO
BLOCKS_OTHER_VALIDATION=NO
DEPENDENCIES=OPEN_P0=0; OPEN_P1=0; final soak PASS; production-like dry run PASS; explicit user confirmation immediately before reboot
CLOSURE_PLAN=Keep OPEN during Wave 1. Prepare and execute the host checkpoint only after every prerequisite is met.
```

## P1-DR-001

```text
DEFECT_ID=P1-DR-001
CLASSIFICATION=VALIDATION_EXECUTED_BUT_FAILED
ACTUAL_ROOT_CAUSE=Quiesced local restore/WMS/GetMap now passes. The remaining failure is that no true off-host destination is configured, so encrypted independent-copy restore, release-topology restore and measured RPO/RTO attainment cannot execute.
IS_CODE_CHANGE_REQUIRED=NO
BLOCKS_OTHER_VALIDATION=YES
DEPENDENCIES=Provisioned encrypted off-host destination in a separate failure domain; release-topology restore target. Policy is frozen at PostgreSQL 6h/2h, object storage and GeoServer 24h/4h, retention 7 daily/4 weekly.
CLOSURE_PLAN=Keep BLOCKED_OFF_HOST_DESTINATION_NOT_CONFIGURED until an approved target exists, then copy from source, pull back from off-host, decrypt, restore, validate services/checksums and measure every RPO/RTO target.
```

## P1-SECRETS-001

```text
DEFECT_ID=P1-SECRETS-001
CLASSIFICATION=SECURITY/GOVERNANCE_DEFECT
ACTUAL_ROOT_CAUSE=Only a placeholder production environment template exists; independent protected production credentials and provider values have not been provisioned.
IS_CODE_CHANGE_REQUIRED=NO
BLOCKS_OTHER_VALIDATION=YES
DEPENDENCIES=Release owner provisioning outside the checkout; exact protected-config validation; image scan
CLOSURE_PLAN=Keep OPEN until external protected credentials/configuration exist and the exact rendered artifacts pass identity separation, placeholder rejection and secret scans.
```

## P1-SECRETS-002

```text
DEFECT_ID=P1-SECRETS-002
CLASSIFICATION=SECURITY/GOVERNANCE_DEFECT
ACTUAL_ROOT_CAUSE=Two historical paths contain the same expired JWT and one historical Java test contains embedded test RSA private-key material. Current main/runtime evidence contain no confirmed production credential, but the register's strict all-history-zero policy still fails.
IS_CODE_CHANGE_REQUIRED=NO
BLOCKS_OTHER_VALIDATION=YES
DEPENDENCIES=Credential ownership/revocation proof; repository-governance decision; coordinated history rewrite if strict zero-history remains mandatory
CLOSURE_PLAN=Prove current/build/runtime reference counts are zero and classify rotation. Because strict all-history zero cannot be met without rewriting shared refs, request explicit authorization before any rewrite or force push.
```

## P1-SESSION-POLICY-001

```text
DEFECT_ID=P1-SESSION-POLICY-001
CLASSIFICATION=POLICY_NOT_FROZEN
ACTUAL_ROOT_CAUSE=The implementation already requires a configurable bounded value and rejects unbounded/out-of-range production values; only the owner-approved production duration is missing.
IS_CODE_CHANGE_REQUIRED=NO
BLOCKS_OTHER_VALIDATION=YES
DEPENDENCIES=Release-owner policy approval; protected production configuration
CLOSURE_PLAN=Keep implementation unchanged. Record 8h as the recommendation and keep PENDING_POLICY unless the project owner explicitly authorizes PREPRODUCTION_RELEASE_POLICY as the source.
```

## P1-CAPACITY-001

```text
DEFECT_ID=P1-CAPACITY-001
CLASSIFICATION=VALIDATION_EXECUTED_BUT_FAILED
ACTUAL_ROOT_CAUSE=The real 115-field attempt stopped after 65 successes because contract-valid daily weather was unavailable while placeholders correctly remained disabled.
IS_CODE_CHANGE_REQUIRED=NO
BLOCKS_OTHER_VALIDATION=NO
DEPENDENCIES=Approved weather provider access or immutable scientifically valid QA dataset
CLOSURE_PLAN=Do not alter scientific logic; rerun one 115-field plan only when valid inputs are available.
```

## P1-LOAD-001

```text
DEFECT_ID=P1-LOAD-001
CLASSIFICATION=VALIDATION_NOT_YET_EXECUTED
ACTUAL_ROOT_CAUSE=API concurrency tiers passed, but approved fixtures for concurrent RGB/M3M/Satellite work and pool/resource metrics were unavailable, so heavy-task capacity was not executed.
IS_CODE_CHANGE_REQUIRED=NO
BLOCKS_OTHER_VALIDATION=YES
DEPENDENCIES=Release regressions PASS; representative fixtures; complete resource telemetry; frozen load profile
CLOSURE_PLAN=Do not modify product code without a failing workload; run the missing heavy-task tiers after Wave 1 and freeze the observed safe limits.
```

## P1-BROWSER-001

```text
DEFECT_ID=P1-BROWSER-001
CLASSIFICATION=VALIDATION_NOT_YET_EXECUTED
ACTUAL_ROOT_CAUSE=The enabled Chrome control transport could enumerate Chrome but could not create or attach a browser tab, so no five-viewport evidence was produced.
IS_CODE_CHANGE_REQUIRED=NO
BLOCKS_OTHER_VALIDATION=NO
DEPENDENCIES=Restored approved real-browser automation channel; final runtime
CLOSURE_PLAN=Do not change frontend code absent a reproduced UI defect; rerun the required viewport/failure-state smoke when browser control is available.
```

## P1-RGB-001

```text
DEFECT_ID=P1-RGB-001
CLASSIFICATION=VALIDATION_NOT_YET_EXECUTED
ACTUAL_ROOT_CAUSE=Corrupt-input behavior passed, but the available genuine RGB source is outside the Shanghai service area and no approved in-scope happy-path fixture was supplied.
IS_CODE_CHANGE_REQUIRED=NO
BLOCKS_OTHER_VALIDATION=YES
DEPENDENCIES=Representative in-scope RGB fixture with provenance
CLOSURE_PLAN=Do not change algorithm logic; execute upload/COG/result/artifact/report regression with a valid fixture in Wave 2.
```

## P1-M3M-001

```text
DEFECT_ID=P1-M3M-001
CLASSIFICATION=UNMERGED_FIX
ACTUAL_ROOT_CAUSE=Release-baseline UAV eligibility redundantly requires task AOI/fields despite a validated uploaded-raster footprint, and successful retries do not clear stale task errors. The isolated workspace candidate fixes both and passed a genuine 963,404,807-byte USER_RANGE run.
IS_CODE_CHANGE_REQUIRED=YES
BLOCKS_OTHER_VALIDATION=YES
DEPENDENCIES=Clean feature worktree; controlled patch; AUTO and USER_RANGE evidence; commit/push/PR/merge/root sync; post-merge genuine rerun
CLOSURE_PLAN=Create a dedicated M3M feature branch containing only the eligibility/success-invariant changes and their tests, merge it, then rerun genuine AUTO and USER_RANGE on synchronized main.
```

## P1-SATELLITE-001

```text
DEFECT_ID=P1-SATELLITE-001
CLASSIFICATION=VALIDATION_EXECUTED_BUT_FAILED
ACTUAL_ROOT_CAUSE=AOI validation remains correct, but the approved Sentinel-2 STAC provider path is unreachable and returns STAC_NETWORK_ERROR; no product-logic failure is established.
IS_CODE_CHANGE_REQUIRED=NO
BLOCKS_OTHER_VALIDATION=YES
DEPENDENCIES=Approved provider network/proxy/certificate path; representative AOI
CLOSURE_PLAN=Restore provider connectivity and rerun the final artifact workflow in Wave 2; change code only if that real execution exposes a product defect.
```

## Initial Wave 1 boundary

```text
WAVE1_START_HEAD=97f6ab80e7aae4bcdbdb2135889edfb2d13e9a55
CURRENT_SOAK_OBSERVATIONAL_DATA=KEEP
CURRENT_SOAK_COUNTS_AS_FINAL_GATE=NO
HOST_REBOOT_CHECKPOINT_READY=NO
ACTUAL_HOST_REBOOT=NOT_EXECUTED
PRODUCTION_DEPLOYED=NO
PRODUCTION_DEPLOYMENT_ALLOWED=NO
```

## Historical Wave 1 governance checkpoint after PR-A and PR-B (superseded)

```text
WAVE1_CURRENT_HEAD=ed5b113bfcd4201462999b2820b4cfbc8156ac03
P1_FAULT_001_STATUS=CLOSED
P1_RECOVERY_001_STATUS=OPEN_HOST_REBOOT_NOT_EXECUTED
P1_RELEASE_001_STATUS=OPEN_RELEASE_TOPOLOGY_NOT_EXECUTED
P1_DR_001_STATUS=OPEN_NOT_REACHED_BEFORE_GOVERNANCE_STOP
P1_SECRETS_001_STATUS=BLOCKED_REQUIRES_USER_GOVERNANCE
P1_SECRETS_002_STATUS=BLOCKED_REQUIRES_USER_GOVERNANCE
P1_SESSION_POLICY_001_STATUS=PENDING_USER_POLICY_NOT_REACHED_BEFORE_GOVERNANCE_STOP
P1_M3M_001_STATUS=CLOSED

CULTIVATION_RESTART_RECOVERY_GATE=PASS
M3M_POSTMERGE_GATE=PASS
HISTORICAL_CREDENTIAL_ROTATION_GATE=PASS
GEOSERVER_BACKUP_RESTORE_FINAL=FAIL

WAVE1_OPEN_P1=6
ALL_REGISTER_OPEN_P1=12
HISTORY_REWRITE_REQUIRED=YES
FORCE_PUSH_REQUIRED=YES
HOST_REBOOT_CHECKPOINT_READY=NO
ACTUAL_HOST_REBOOT=NOT_EXECUTED
PRODUCTION_DEPLOYED=NO
PRODUCTION_DEPLOYMENT_ALLOWED=NO
```

### Historical sensitive-material audit (redacted)

Occurrence 1:

```text
SECRET_CLASS=EXPIRED_DEVELOPMENT_JWT
HISTORICAL_PATH=web/src/utils/request_v0.ts
IS_CURRENTLY_VALID=NO
ROTATION_REQUIRED=NO
ROTATION_COMPLETED=NOT_APPLICABLE
CURRENT_CODE_REFERENCE_COUNT=0
CURRENT_BUILD_CONTEXT_REFERENCE_COUNT=0
CURRENT_RUNTIME_REFERENCE_COUNT=0
```

Occurrence 2 (the same expired JWT as occurrence 1):

```text
SECRET_CLASS=EXPIRED_DEVELOPMENT_JWT
HISTORICAL_PATH=web/src/utils/request.ts
IS_CURRENTLY_VALID=NO
ROTATION_REQUIRED=NO
ROTATION_COMPLETED=NOT_APPLICABLE
CURRENT_CODE_REFERENCE_COUNT=0
CURRENT_BUILD_CONTEXT_REFERENCE_COUNT=0
CURRENT_RUNTIME_REFERENCE_COUNT=0
```

Occurrence 3:

```text
SECRET_CLASS=TEST_RSA_PRIVATE_KEY
HISTORICAL_PATH=legacy-template-source-removed/SRCMCSPServerApplicationTests.java
IS_CURRENTLY_VALID=NO
ROTATION_REQUIRED=NO
ROTATION_COMPLETED=NOT_APPLICABLE
CURRENT_CODE_REFERENCE_COUNT=0
CURRENT_BUILD_CONTEXT_REFERENCE_COUNT=0
CURRENT_RUNTIME_REFERENCE_COUNT=0
```

The merged HEAD scan has zero confirmed credential findings after triage. Its
three raw findings are fixed local-runtime test fixture values and PEM marker
parsing strings; none equals any of the three historical materials. Existing
runtime-evidence and log triage also remains zero. A production-artifact scan is
not yet possible because `P1-RELEASE-001` has no complete immutable release image
set. The register's stricter all-reachable-history-zero gate cannot pass without
a coordinated history rewrite, protected force update and fresh-clone process.
