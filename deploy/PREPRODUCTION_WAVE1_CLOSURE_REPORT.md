# Wave 1 blocker closure report

The sole blocker source of truth remains
`deploy/PREPRODUCTION_FINAL_DEFECT_REGISTER.md`. This report records completed
work and evidence; Wave 1 and production readiness are not complete.

```text
WAVE1_START_HEAD=97f6ab80e7aae4bcdbdb2135889edfb2d13e9a55
WAVE1_CONTINUATION_START_HEAD=ed5b113bfcd4201462999b2820b4cfbc8156ac03
WAVE1_LAST_EXECUTABLE_ACCEPTANCE_HEAD=0c9c7bcf9c7910889fad510feea95877cacd9bbe

P1_FAULT_001_STATUS=CLOSED
P1_RECOVERY_001_STATUS=OPEN_HOST_REBOOT_NOT_EXECUTED
P1_RELEASE_001_STATUS=OPEN
P1_DR_001_STATUS=BLOCKED_OFF_HOST_DESTINATION_NOT_CONFIGURED
P1_SECRETS_001_STATUS=CLOSED_WITH_ACCEPTED_HISTORICAL_RESIDUAL_RISK
P1_SECRETS_002_STATUS=OPEN_FINAL_PRODUCTION_ARTIFACT_SCAN
P1_SESSION_POLICY_001_STATUS=CLOSED
P1_M3M_001_STATUS=CLOSED

CULTIVATION_RESTART_RECOVERY_GATE=PASS
M3M_POSTMERGE_GATE=PASS
CURRENT_GIT_SECRET_SCAN=PASS
CURRENT_BUILD_CONTEXT_SECRET_SCAN=PASS
RUNTIME_SECRET_SCAN=PASS
HISTORICAL_CREDENTIAL_ROTATION_GATE=PASS
PRODUCTION_ARTIFACT_SECRET_SCAN=NOT_EXECUTED_ARTIFACT_UNAVAILABLE
GEOSERVER_BACKUP_RESTORE_FINAL=PASS
GEOSERVER_BACKUP_RESTORE_SCOPE=LOCAL_QUIESCED_DATA_DIR_AND_SERVICE
GEOSERVER_DR_RECOVERY_TIME=127.024s
GEOSERVER_DR_TOTAL_WITH_CLEANUP=142.008s
FULL_PRODUCTION_DR_GATE=FAIL
DR_OFF_HOST_COPY_GATE=BLOCKED
DB_RPO_PROVEN=NO
DB_RTO_PROVEN=NO
OBJECT_STORAGE_RPO_PROVEN=NO
OBJECT_STORAGE_RTO_PROVEN=NO
GEOSERVER_RPO_PROVEN=NO
GEOSERVER_RTO_PROVEN=NO

WAVE1_OPEN_P1=4
OPEN_P0=0
OPEN_P1=10
HISTORY_REWRITE_REQUIRED=NO
HISTORY_REWRITE_ALLOWED=NO
FORCE_PUSH_REQUIRED=NO
FORCE_PUSH_ALLOWED=NO
CURRENT_SOAK_OBSERVATIONAL_DATA=KEEP
CURRENT_SOAK_COUNTS_AS_FINAL_GATE=NO
HOST_REBOOT_CHECKPOINT_READY=NO
ACTUAL_HOST_REBOOT=NOT_EXECUTED
FINAL_PRODUCTION_READINESS_GATE=FAIL
PRODUCTION_DEPLOYED=NO
PRODUCTION_DEPLOYMENT_ALLOWED=NO
```

## Merged work and acceptance

| Work | PR | Evidence |
|---|---|---|
| Cultivation bounded restart recovery | [71](https://github.com/faymjan/smart-rice/pull/71) | Three restart timings PASS; merged-main AFTER_ACCEPT PASS |
| Formal M3M raster-footprint eligibility and stale-error fix | [72](https://github.com/faymjan/smart-rice/pull/72) | Genuine 963,404,807-byte AUTO and USER_RANGE pre/post-merge PASS |
| Owner-approved security policy | [73](https://github.com/faymjan/smart-rice/pull/73) | Current source/context/runtime exposure checks PASS after redacted triage |
| Session policy freeze and continuation proof | [77](https://github.com/faymjan/smart-rice/pull/77) | 22 production-contract tests, 5 Java contracts and real 963 MB logout-after-accept pre/post-merge PASS |
| Quiesced GeoServer backup/service acceptance | [75](https://github.com/faymjan/smart-rice/pull/75) | 13 recovery tests PASS; real pre/post-merge full local sequence PASS |

### Cultivation and M3M evidence carried forward

Cultivation AFTER_ACCEPT, DURING_RUNNING and AFTER_CHILD_RESULT injections all
pass. Duplicate child/final artifact, cross-field result/provenance and orphan
counts are zero, with one prescription/one report. Test-only deterministic
daily weather isolates restart recovery from the unavailable external provider;
these tests do not certify real-weather capacity or the full release matrix.

The authoritative merged-main result is
`.runtime/wave1-cultivation-recovery/POSTMERGE-AFTER_ACCEPT-fc44d9d/result.json`:
detection 16.120 seconds, total recovery 53.153 seconds, Canonical service
restart 8.526 seconds. The earlier final response incorrectly reported only
the shorter pre-merge total-recovery range; these metrics supersede that range
for the merged-main result.

M3M post-merge evidence is
`.runtime/wave1-m3m-auto-postmerge-ed5b113.json` and
`.runtime/wave1-m3m-user-range-postmerge-ed5b113.json`: 21/20 seconds,
PDF/ZIP/TIF/WMS HTTP 200, no AOI or fields, uploaded-raster footprint scope,
DJI kg_product_per_mu and matching georeference. The full immutable release
image/topology gap remains P1-RELEASE-001.

### Security policy and evidence

The owner expressly accepts historical expired development/test material and
prohibits shared-history rewrite/force push. The three occurrences comprise
one expired JWT in two files and one test RSA private key; no valid production
credential or current literal reference was found. No rotation was performed
because no active historical credential requires it. The policy and ID mapping
are formalized in `docs/production/RELEASE_SECURITY_POLICY.md`.

`.runtime/wave1-security-policy-20260914/triage.json` records zero confirmed
valid sensitive material in the current-source, clean component build-context
and runtime-exposure scans. Raw source findings are two DPAPI filename aliases
and PEM marker parsing code. The 64 Adapter log findings are generated request
IDs. Backend logs and recovery evidence have zero raw findings. GeoServer
service/stdout/stderr logs from the accepted pre-merge run also scan clean.
Protected operational secrets and backup security configuration are kept
outside Git; source/log scans do not claim to inspect process memory or future
production configuration. Final image/package/frontend artifact scanning is
still required and is not replaced by source scanning.

### GeoServer DR evidence and limits

The accepted pre-merge sequence is
`.runtime/wave1-geoserver-dr-premerge-v3-20260914/acceptance.json` (124.589
seconds to recovery). Exact merged-main acceptance is
`.runtime/wave1-geoserver-dr-postmerge-20260914/acceptance.json` (127.024
seconds): backup, safe isolated restore, loopback service start, capabilities,
representative GetMap, source/restore fingerprints, source immutability and
cleanup all PASS. 2098 files match; the PNG is 4312 bytes with 3904 rendered
pixels. Both runs have no remaining isolated listener and remove their own
restore/temp directories. ACL-protected local backup ZIPs and manifests remain.

Two earlier failed harness attempts are retained: byte-array XML handling and
Oracle javapath child-JVM cleanup, then mismatched junction traversal between
PowerShell and the existing Python archive implementation. The candidate was
corrected and both later complete runs pass. The first failed run's JVM was
manually verified/stopped. Automatic approval rejected deleting its restored
directory, so that protected failed-run directory remains for audit; no bypass
was used. No source data was deleted.

The local source has a junction to the mounted paddy dataset; the existing
backup materializes those files in the archive. Other catalog dependencies
still belong to local topology. No encrypted independent-copy restore,
or release-image topology is proven. The PREPRODUCTION_RELEASE_POLICY now
freezes PostgreSQL RPO/RTO at 6h/2h, object storage and GeoServer at 24h/4h,
with 7 daily and 4 weekly recovery points. Discovery found no off-host
destination in the protected secret store, process environment or SSH target
configuration. Therefore the local technical gate is PASS while P1-DR-001 is
BLOCKED_OFF_HOST_DESTINATION_NOT_CONFIGURED; none of the RPO/RTO targets is
claimed as proven.

### Session policy

`docs/production/SESSION_PRODUCTION_POLICY.md` records the approved 8h inactivity
and 24h absolute production defaults. LOCAL/QA/PROD remain independently
configurable, values are bounded, and accepted background execution paths do not
depend on request session state. P1-SESSION-POLICY-001 is closed; validation of
the exact protected RC configuration remains part of P1-RELEASE-001. Main
`a78cd86a35a2beb76d6403c19ca4dddf26935e5d` passed the real 963404807-byte
M3M logout-after-accept acceptance in 27 seconds: old token HTTP 401, distinct
continuation session, and PDF/ZIP/TIF/WMS HTTP 200.

## Remaining Wave 1 blockers

1. P1-RECOVERY-001 is defined by the register as host reboot recovery, not
   Cultivation process recovery. It cannot close from PR #71 evidence.
2. P1-RELEASE-001 requires protected configuration, approved registry access,
   immutable images and the complete production-like dry run.
3. P1-DR-001 requires an independently provisioned encrypted destination and
   release-topology restore evidence. The policy itself is frozen.
4. P1-SECRETS-002 requires the exact final production artifact set and scan.

The remaining six P1s retain their initial classifications: SOAK is an
incomplete failed observational run; CAPACITY lacks valid full-field weather;
LOAD/BROWSER/RGB lack required final evidence or usable fixtures/control;
SATELLITE failed on provider connectivity. No unsupported product changes or
Wave 2 acceptance have been performed. The old soak remains stopped at 138
cycles with one weather-availability error; final timing must restart at zero
after prerequisites. Host reboot and production deployment remain unexecuted.

The pre-existing protected ScreenHeader.vue hash remains
`ED7DEF7ACAEE534ACA63DBAE9AC2A25C4595772E59A83D409F53F9049359A08B`.
Unrelated Adapter health-probe candidates and that user change remain outside
these PRs. The already-merged M3M root duplicate remains recoverable in stash
`wave1-m3m-root-duplicate-after-pr72`.
