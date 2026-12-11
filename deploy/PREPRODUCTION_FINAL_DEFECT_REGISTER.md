# Smart Rice pre-production final defect register

This is the single authoritative defect register for
`PRE-PRODUCTION FINAL SYSTEM VALIDATION / RELEASE READINESS V1`.
Runtime evidence is rooted at
`.runtime/preproduction-final/20260914-173741/`. A passing local development
check never closes a production gate by itself.

## Counts

| Severity | Open | Fixed | Accepted with rationale |
|---|---:|---:|---:|
| P0 | 0 | 0 | 0 |
| P1 | 10 | 3 | 1 |
| P2 | 0 | 0 | 3 |
| P3 | 0 | 0 | 0 |

## P1-FAULT-001

- ID: `P1-FAULT-001`
- DOMAIN: `Fault injection / cultivation task recovery`
- SEVERITY: `P1`
- STATUS: `CLOSED`
- REPRODUCTION: Restart the cultivation runtime while a real 20-field parent
  plan is running. The service becomes healthy again in 7.817 seconds, but the
  interrupted children do not resume; the parent reaches terminal `failed`
  only after the configured 900-second deadline (4 success, 4 failed,
  12 not submitted).
- ROOT_CAUSE: Canonical persisted status but executed accepted work in a
  process-local thread. Backend lacked runtime-instance identity, child input
  fingerprints and recovery-attempt provenance, treated a missing task as a
  terminal failure, and otherwise waited for the 900-second parent deadline.
- FIX: PR #71 adds runtime-instance identity, a durable fingerprinted attempt
  ledger, bounded deterministic resubmission and stale-result rejection while
  preserving one final parent report.
- TEST: AFTER_ACCEPT, DURING_RUNNING and AFTER_CHILD_RESULT restart injections
  all pass for real 20-field parents. Detection is 16.1-19.0 seconds;
  Canonical service restarts in 8.2-9.5 seconds; duplicate child/final,
  cross-field and orphan counts are all zero. A synchronized-main AFTER_ACCEPT
  run passes at merge commit `fc44d9d0949c8e8f0faa56c118633110a62a9a83`.
- POSTMERGE_MEASUREMENTS: Detection 16.120 seconds, total recovery 53.153
  seconds, canonical service restart 8.526 seconds. These are distinct metrics;
  the shorter pre-merge total-recovery measurements do not replace this result.
- TEST_INPUT_SCOPE: Restart injections use test-only deterministic daily
  weather to isolate recovery from the unavailable external provider. This
  does not close genuine-weather capacity or full Cultivation release gates.
- EVIDENCE: `.runtime/wave1-cultivation-recovery/`, including
  `POSTMERGE-AFTER_ACCEPT-fc44d9d/`.
- PR: `https://github.com/faymjan/smart-rice/pull/71`
- RESIDUAL_RISK: Host-level restart remains separately OPEN as
  `P1-RECOVERY-001`; this closure applies only to bounded Cultivation
  child-process recovery.

## P1-RELEASE-001

- ID: `P1-RELEASE-001`
- DOMAIN: `Production-like release images and dry run`
- SEVERITY: `P1`
- STATUS: `OPEN`
- REPRODUCTION: The stale local Docker proxy has been corrected and pinned
  base images now pull. Web, Spring and Adapter can be built locally, but the
  production Compose requires 13 distinct reviewed image references. No
  complete registry-published image set, protected production configuration,
  target staging topology or full BUILD through START_AGAIN acceptance exists.
- ROOT_CAUSE: Missing complete immutable production artifact set and approved
  registry/target configuration. Three actual release-build/config defects were
  isolated and fixed: Web Corepack package-manager bootstrap (PR #79),
  timestamped OCI provenance digest drift (PR #80), and the RGB image template's
  superseded Canonical source pin (PR #81). The remaining blocker is release
  provisioning and same-digest topology validation, not these fixed defects.
- FIX: Provision reviewed digest-pinned images for all required services,
  protected configuration and staging target; freeze one clean Git SHA with
  migration, runtime-pin, Compose and Caddy fingerprints, then perform the full
  release topology and START_AGAIN matrix without rebuilding for promotion.
- TEST: At `feefb71d578258887569691042abd12422e97d20`, two separately
  tagged local builds of Web/Spring/Adapter with pinned bases and the same key
  produced identical per-component image digests. This partial RC3 was
  invalidated when the real RGB template drift was fixed on main by PR #81.
  Static template Compose/port/volume/env/pin checks and 23 production contract
  tests pass at PR #81. No full production-like dry run or independent-builder
  reproducibility proof exists. The Python Adapter dependencies also use
  version ranges, so a cache-assisted same-day rerun alone is not a future
  supply-chain lock guarantee.
- EVIDENCE: Local Docker descriptor digests for invalidated partial RC3:
  Web `sha256:6db5d43ea7a36cfb8809939a50b9f6c7de9cb381f28545ee6b1f6026e1bee5f3`,
  Spring `sha256:d50550fe49d5f4436ceb75259aad5054fc42a310c1158abdf5bc9c0c321b111e`,
  Adapter `sha256:aa9ceb5febe16dd0d7d01800f0de5f5427dfa3908ebd1f03e666f9afa45b901b`.
  These are diagnostic local artifacts, not final registry digests.
- PR: `https://github.com/faymjan/smart-rice/pull/79`,
  `https://github.com/faymjan/smart-rice/pull/80`,
  `https://github.com/faymjan/smart-rice/pull/81`; remaining release provisioning
  and acceptance have no PR-only closure.
- RESIDUAL_RISK: Container UID/GID, health binaries, networking, migration,
  persistence and restart behavior remain unproven as a complete release.

## P1-SOAK-001

- ID: `P1-SOAK-001`
- DOMAIN: `Long-duration stability`
- SEVERITY: `P1`
- STATUS: `OPEN`
- REPRODUCTION: The final-baseline 12-hour soak started at
  `2026-09-14T11:07:33.323Z` and has not reached its target end. Its safe live
  fixture covers minute health/identity/login/query/WMS/report checks and a
  real 3-field cultivation run every two hours, but not periodic RGB, M3M,
  10-field cultivation, COG, or object upload/download execution.
- ROOT_CAUSE: The stopped observational run had 138 cycles and one genuine
  weather-availability error, with incomplete mandatory workload coverage.
- FIX: Retain the observational evidence; it never counts as the final gate.
  Freeze complete workloads and begin final timing from zero only after all
  functional/security/recovery fixes, same-RC release regressions and frozen
  load profile pass. The owner-approved final target is now 24 hours.
- TEST: At least 24 continuous hours with the requested functional coverage,
  zero errors/crashes/stuck/orphans and bounded resource/log/temp trends.
- EVIDENCE: `soak/state.json`, `soak/cycles.jsonl`, `soak/metrics.jsonl`.
- FINAL_SOAK_TARGET: `24 hours, from zero after prerequisites`
- PR: `N/A_VALIDATION_AND_FIXTURE_REQUIRED`
- RESIDUAL_RISK: Slow leaks and cumulative failures in uncovered heavy paths are
  not ruled out.

## P1-RECOVERY-001

- ID: `P1-RECOVERY-001`
- DOMAIN: `Host restart recovery`
- SEVERITY: `P1`
- STATUS: `OPEN`
- REPRODUCTION: Actual Windows host reboot recovery has not been executed for
  the final baseline; other P1 gates and uncommitted validation changes prevent
  creation of the required reboot checkpoint.
- ROOT_CAUSE: Host reboot is a separately confirmed hard gate and cannot be
  triggered while prerequisite gates or worktree hygiene fail.
- FIX: Close all pre-reboot gates, commit/merge authorized changes, persist the
  checkpoint, then obtain explicit user confirmation immediately before reboot.
- TEST: Post-reboot service, port, health, identity and task recovery matrix for
  every named component.
- EVIDENCE: No `host-reboot-resume.json` was created because the checkpoint is
  not ready.
- PR: `N/A_USER_CONFIRMATION_REQUIRED_AFTER_PREREQUISITES`
- RESIDUAL_RISK: Autostart order and host-level recovery remain unproven.

## P1-DR-001

- ID: `P1-DR-001`
- DOMAIN: `Backup / disaster recovery`
- SEVERITY: `P1`
- STATUS: `BLOCKED_OFF_HOST_DESTINATION_NOT_CONFIGURED`
- REPRODUCTION: Isolated PostgreSQL, object-storage, GeoServer service and Redis
  recovery drills pass. Two final online GeoServer archive attempts fail closed
  because the live data directory changes during the copy. No owner-approved
  RPO/RTO, encrypted off-host copy, or release-image restore exists.
- ROOT_CAUSE: The final online archive raced GeoServer data_dir writers.
  Quiesced local backup/service recovery is now proven. Remaining gaps are
  measured RPO/RTO attainment, encrypted independent-copy restore and the
  production-image topology; these are separate from the fixed local capture.
- FIX: PR #75 enforces a quiesced source and performs isolated service
  acceptance/cleanup. The policy is now frozen; supply the independent
  destination, then restore the encrypted off-host copy into the reviewed
  release topology.
- TEST: Exact fingerprints/counts/checksums, least-privilege bootstrap,
  WMS/GetMap, cleanup, and measured RPO/RTO.
- EVIDENCE: `backup-restore-final2/summary.json`,
  `backup-restore-geoserver-final3/`; accepted isolated baseline under
  `.runtime/preproduction-hardening/storage-20260914T041007Z/`.
- PR: `https://github.com/faymjan/smart-rice/pull/75`
- WAVE1_POSTMERGE_EVIDENCE:
  `.runtime/wave1-geoserver-dr-postmerge-20260914/acceptance.json` at
  `0c9c7bcf9c7910889fad510feea95877cacd9bbe`: 2098 identical files, WMS and
  GetMap HTTP 200, 3904 rendered pixels, source unchanged, cleanup PASS.
- GEOSERVER_BACKUP_RESTORE_FINAL: `PASS_LOCAL_QUIESCED_DATA_DIR_AND_SERVICE`
- GEOSERVER_DR_RECOVERY_TIME: `127.024 seconds`
- GEOSERVER_DR_TOTAL_WITH_CLEANUP: `142.008 seconds`
- OFF_HOST_ENCRYPTED_RESTORE: `NOT_PROVEN`
- DR_OFF_HOST_COPY_GATE: `BLOCKED`
- OFF_HOST_DESTINATION_DISCOVERY: `NOT_CONFIGURED` (zero related entries in the
  protected local secret store or process environment; SSH configuration has no
  target-server/backup-host entry)
- POLICY_SOURCE: `PREPRODUCTION_RELEASE_POLICY`
- POSTGRES_RPO_TARGET: `6 hours`
- POSTGRES_RTO_TARGET: `2 hours`
- OBJECT_STORAGE_RPO_TARGET: `24 hours`
- OBJECT_STORAGE_RTO_TARGET: `4 hours`
- GEOSERVER_RPO_TARGET: `24 hours`
- GEOSERVER_RTO_TARGET: `4 hours`
- DAILY_RETENTION: `7`
- WEEKLY_RETENTION: `4`
- DB_RPO_PROVEN: `NO`
- DB_RTO_PROVEN: `NO`
- OBJECT_STORAGE_RPO_PROVEN: `NO`
- OBJECT_STORAGE_RTO_PROVEN: `NO`
- GEOSERVER_RPO_PROVEN: `NO`
- GEOSERVER_RTO_PROVEN: `NO`
- RPO_RTO_RETENTION_POLICY: `FROZEN_NOT_YET_PROVEN`
- PRODUCTION_IMAGE_TOPOLOGY_RESTORE: `NOT_PROVEN`
- RESIDUAL_RISK: An online archive can be internally inconsistent, and a host or
  disk loss could remove both live data and locally proven recovery material.

## P1-SECRETS-001

- ID: `P1-SECRETS-001`
- DOMAIN: `Current source/build/runtime exposure and accepted historical risk`
- SEVERITY: `P1`
- STATUS: `CLOSED_WITH_ACCEPTED_HISTORICAL_RESIDUAL_RISK`
- POLICY_SOURCE: Explicit project-owner instruction on 2026-09-14; see
  `docs/production/RELEASE_SECURITY_POLICY.md`.
- REPRODUCTION: The earlier all-history-zero rule treated three historical
  sensitive occurrences as release blockers despite zero current references.
- ROOT_CAUSE: Superseded release-security policy, not an active credential leak.
- FIX: Owner accepts expired development JWT/test RSA material remaining in
  history and prohibits shared history rewrite or protected-main force push.
  Current source, build contexts, runtime and final artifacts must remain free
  of valid sensitive material.
- TEST: Current HEAD source scan and declared clean build-context scans PASS
  after exact triage. Backend logs and Wave 1 recovery evidence have zero raw
  findings. Adapter's 64 raw matches are structured requestId log fields.
  Server's one context match is PEM header/footer parsing code. Two source
  script matches are DPAPI filename aliases, not credential values.
- EVIDENCE: `.runtime/wave1-secret-current-head-ed5b113-v2/`,
  `.runtime/wave1-security-policy-20260914/`, and the original redacted
  history audit at `security/git-history.json`.
- CURRENT_GIT_SECRET_SCAN: `PASS`
- CURRENT_BUILD_CONTEXT_SECRET_SCAN: `PASS`
- RUNTIME_SECRET_SCAN: `PASS`
- HISTORICAL_CREDENTIAL_ROTATION_GATE: `PASS_NOT_REQUIRED_NO_ACTIVE_CREDENTIAL`
- CURRENT_SOURCE_BUILD_RUNTIME_HISTORICAL_MATERIAL_REFERENCE_COUNTS: `0/0/0`
- PR: `https://github.com/faymjan/smart-rice/pull/73`
- RESIDUAL_RISK: Three historical occurrences (one expired JWT in two files,
  one test RSA private key) remain in shared history/clones/mirrors with
  explicit owner acceptance. Reopen if validity or active usage is discovered.
- SCOPE_AMENDMENT: The owner explicitly amended the two secret IDs. Protected
  production configuration/credential separation remains required under
  P1-RELEASE-001; final artifact scanning remains P1-SECRETS-002.

## P1-SECRETS-002

- ID: `P1-SECRETS-002`
- DOMAIN: `Final production artifact sensitive-material scan`
- SEVERITY: `P1`
- STATUS: `OPEN`
- POLICY_SOURCE: Explicit project-owner instruction on 2026-09-14.
- REPRODUCTION: No complete formal immutable production artifact set exists;
  a source/build-context/runtime PASS cannot prove the final artifact content.
- ROOT_CAUSE: Final image/package/assets scan has not yet been executed.
- FIX: Generate the reviewed release artifacts, identify each by digest, scan
  the final image filesystems/packages/frontend assets/rendered configuration
  with redacted output, and resolve every confirmed sensitive finding.
- TEST: `PRODUCTION_ARTIFACT_SECRET_SCAN=PASS` and zero confirmed sensitive
  material across the complete final artifact set.
- EVIDENCE: Pending; depends on P1-RELEASE-001.
- PRODUCTION_ARTIFACT_SECRET_SCAN: `NOT_EXECUTED_ARTIFACT_UNAVAILABLE`
- HISTORY_REWRITE_REQUIRED: `NO`
- HISTORY_REWRITE_ALLOWED: `NO`
- FORCE_PUSH_REQUIRED: `NO`
- FORCE_PUSH_ALLOWED: `NO`
- PR: `N/A_FINAL_ARTIFACT_REQUIRED`
- RESIDUAL_RISK: Valid credentials could enter generated layers, packages,
  assets or rendered release configuration despite clean source scans.

## P1-SESSION-POLICY-001

- ID: `P1-SESSION-POLICY-001`
- DOMAIN: `Authentication policy`
- SEVERITY: `P1`
- STATUS: `CLOSED`
- REPRODUCTION: Production requires a bounded
  `SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS`, but no owner-approved production
  value is recorded; template fixture values are explicitly non-policy.
- ROOT_CAUSE: Session duration policy had not been approved; implementation was
  already configurable and bounded.
- FIX: PREPRODUCTION_RELEASE_POLICY freezes production defaults at 28800 seconds
  inactivity and 86400 seconds absolute lifetime, both environment-configurable.
- TEST: Protected-config validation plus login, inactivity, logout and namespace
  isolation regression.
- EVIDENCE: Local/QA authentication hardening and namespace isolation pass;
  production template/Compose/validator contract tests enforce the approved
  defaults and bounds. Algorithm/scheduler/archive execution paths are verified
  independent of request session state. Candidate `5df0e2e` also passed a real
  963404807-byte M3M AUTO run after the submitting session was logged out: the
  old token returned 401, a distinct continuation session observed success, and
  PDF/ZIP/TIF/WMS artifacts all returned HTTP 200.
- POSTMERGE_EVIDENCE: Main `a78cd86a35a2beb76d6403c19ca4dddf26935e5d`
  passed the same 963404807-byte logout-after-accept run in 27 seconds with old
  token HTTP 401, a distinct continuation session and all four artifacts HTTP
  200; local evidence is under `.runtime/rc-session-policy-postmerge-20260915/`.
- PR: `https://github.com/faymjan/smart-rice/pull/77`
- WAVE1_UPDATE: Local/QA/PROD remain independently configurable. The release
  closure instruction formally approves 8h inactivity and 24h absolute defaults.
- RESIDUAL_RISK: The exact protected RC configuration still requires release
  validation under P1-RELEASE-001; policy and implementation are closed here.

## P1-CAPACITY-001

- ID: `P1-CAPACITY-001`
- DOMAIN: `Cultivation 115-field validation`
- SEVERITY: `P1`
- STATUS: `OPEN`
- REPRODUCTION: A single real test-only 115-field plan stops at field 66 because
  genuine daily weather is unavailable and development placeholders are
  correctly disabled: 65 success, 1 failed, 49 not submitted.
- ROOT_CAUSE: Valid daily weather input/provider access is unavailable for the
  complete field set.
- FIX: Supply contract-valid daily weather through the approved provider or a
  formally approved immutable QA dataset, without enabling placeholder weather.
- TEST: One 115-field run with 115 unique children, one final parent report,
  zero cross-field contamination and zero orphan work.
- EVIDENCE: `cultivation-115-plan-audit.json`.
- PR: `N/A_VALID_INPUT_REQUIRED`
- RESIDUAL_RISK: Full-farm runtime/cardinality is not proven at 115 fields.

## P1-LOAD-001

- ID: `P1-LOAD-001`
- DOMAIN: `Heavy-task capacity`
- SEVERITY: `P1`
- STATUS: `OPEN`
- REPRODUCTION: Layered API concurrency 1/5/10/20/50 completes 516 requests
  with zero errors, but the mandatory concurrent RGB, M3M and Satellite task
  workloads were not executable with approved final-baseline fixtures.
- ROOT_CAUSE: Valid bounded heavy-raster inputs/provider access are missing.
- FIX: Provision representative in-scope fixtures and repeat task concurrency
  tiers while collecting CPU, memory, handles, threads, pools and connections.
- TEST: Establish an observed safe heavy-task limit for all four algorithms with
  no OOM, uncontrolled growth, stuck task or artifact contamination.
- EVIDENCE: `load/layered-load.json`, `load/process-metrics.json`.
- PR: `N/A_FIXTURES_REQUIRED`
- RESIDUAL_RISK: `MAX_SAFE_HEAVY_TASK_CONCURRENCY` cannot be certified.

## P1-BROWSER-001

- ID: `P1-BROWSER-001`
- DOMAIN: `Frontend release smoke`
- SEVERITY: `P1`
- STATUS: `OPEN`
- REPRODUCTION: The enabled real-browser control channel can enumerate Chrome
  but fails to create or attach a tab (`nodeRepl.fetch request failed`) after a
  reset; therefore no final 1920/1440/1024/768/390 smoke was recorded.
- ROOT_CAUSE: The browser automation extension/control transport is unavailable
  in this validation environment.
- FIX: Restore the approved browser-control channel and rerun every required
  viewport and failure state against the exact final runtime.
- TEST: Real Chrome navigation, screenshots, console/network audit and explicit
  backend/adapter-down messaging checks at all five widths.
- EVIDENCE: Tool failure transcript; no final browser PASS artifact exists.
- PR: `N/A_BROWSER_ENVIRONMENT_REQUIRED`
- RESIDUAL_RISK: Responsive regressions and permanent-loading/failure-state
  defects may remain undetected.

## P1-RGB-001

- ID: `P1-RGB-001`
- DOMAIN: `RGB release regression`
- SEVERITY: `P1`
- STATUS: `OPEN`
- REPRODUCTION: Corrupt raster rejection passes 10/10, but the available real
  RGB source used by the latest E2E is outside the Shanghai service area; no new
  final-main valid-image result/artifact run is available.
- ROOT_CAUSE: No approved, in-scope RGB QA input was supplied for this gate.
- FIX: Supply a representative in-scope RGB fixture with provenance and rerun
  upload, COG, algorithm, artifact, report and failure-state checks.
- TEST: Valid RGB success plus corrupt-input failure while COG health remains
  responsive; no AOI or field requirement.
- EVIDENCE: `fault-injection/FI-O-RASTER/`; prior blocker recorded in
  `.runtime/prescription-download-e2e/20260912-212251/final-audit.json`.
- PR: `N/A_VALID_INPUT_REQUIRED`
- RESIDUAL_RISK: Final-main RGB happy-path output integrity is unproven.

## P1-M3M-001

- ID: `P1-M3M-001`
- DOMAIN: `M3M release regression`
- SEVERITY: `P1`
- STATUS: `CLOSED`
- REPRODUCTION: The clean release baseline rejects the genuine 963,404,807-byte
  uploaded multispectral task with HTTP 422 when both manual AOI and fields are
  absent, even though the uploaded raster footprint is already validated. A
  workspace fix candidate completes the same USER_RANGE task in 35 seconds with
  zero fields/AOI and all four artifacts, but is not committed or part of a
  clean immutable release. The retest also exposed stale `error_message` on a
  successful task; the workspace follow-up clears it and the database invariant
  now passes.
- ROOT_CAUSE: Release-baseline UAV eligibility incorrectly requires task-level
  AOI/field scope in addition to the uploaded raster footprint. Success
  transitions also did not clear an error left by an earlier failed attempt.
- FIX: PR #72 accepts validated raster-footprint scope without task AOI/fields,
  clears stale errors on RGB/UAV/Satellite start and success transitions, and
  adds a reusable genuine-input acceptance script.
- TEST: Both modes, DJI export, units and georeference must pass with scope from
  uploaded-raster footprint and no manual AOI/field requirement.
- EVIDENCE: Pre-merge genuine 963,404,807-byte AUTO and USER_RANGE evidence is
  `.runtime/wave1-m3m-auto-premerge-1206461-v3.json` and
  `.runtime/wave1-m3m-user-range-premerge-1206461.json`. Exact synchronized-main
  reruns are `.runtime/wave1-m3m-auto-postmerge-ed5b113.json` and
  `.runtime/wave1-m3m-user-range-postmerge-ed5b113.json`; both pass with no AOI,
  no field, `UPLOADED_RASTER_FOOTPRINT`, DJI unit/georeference validation and
  PDF/ZIP/TIF/WMS HTTP 200.
- PR: `https://github.com/faymjan/smart-rice/pull/72`
- RESIDUAL_RISK: The full immutable production topology remains independently
  OPEN under `P1-RELEASE-001`; this M3M product/release-baseline defect is closed
  on merged main `ed5b113bfcd4201462999b2820b4cfbc8156ac03`.

## P1-SATELLITE-001

- ID: `P1-SATELLITE-001`
- DOMAIN: `Satellite release regression`
- SEVERITY: `P1`
- STATUS: `OPEN`
- REPRODUCTION: The latest canonical request fails closed with HTTP 502
  `STAC_NETWORK_ERROR`; no final successful satellite artifact exists.
- ROOT_CAUSE: Approved Sentinel-2 STAC provider connectivity is unavailable from
  the validation environment.
- FIX: Restore the approved provider network/proxy/certificate path and rerun a
  valid AOI workflow.
- TEST: AOI-required preflight, scene search, analysis, result, report and
  artifacts on the final release topology.
- EVIDENCE: `.runtime/prescription-download-e2e/20260912-212251/satellite-detail.json`.
- PR: `N/A_PROVIDER_CONNECTIVITY_REQUIRED`
- RESIDUAL_RISK: The external-data happy path and operational error recovery are
  not production-proven.

## Accepted P2 backlog

### P2-UI-001

- ID: `P2-UI-001`
- DOMAIN: `Management UI density / empty states`
- SEVERITY: `P2`
- STATUS: `ACCEPTED_WITH_RATIONALE`
- REPRODUCTION: Existing management pages retain dense layouts and generic empty
  states.
- ROOT_CAUSE: The final visual pass prioritized workflow correctness and failure
  clarity over non-blocking polish.
- FIX: Redesign density and empty-state components in the next UI iteration.
- TEST: Five-width visual regression and keyboard/accessibility review.
- EVIDENCE: `README.md` P2 backlog.
- PR: `N/A_POST_RELEASE_UI_BACKLOG`
- RESIDUAL_RISK: Reduced usability, with no known security, data-integrity or
  workflow-completion impact.

### P2-UI-002

- ID: `P2-UI-002`
- DOMAIN: `Login visual details`
- SEVERITY: `P2`
- STATUS: `ACCEPTED_WITH_RATIONALE`
- REPRODUCTION: Minor login-page visual details remain below the target finish.
- ROOT_CAUSE: Non-functional polish was deferred after authentication behavior
  and security regressions passed.
- FIX: Apply the approved visual system in the next UI iteration.
- TEST: Five-width screenshot diff plus login/error accessibility checks.
- EVIDENCE: `README.md` P2 backlog.
- PR: `N/A_POST_RELEASE_UI_BACKLOG`
- RESIDUAL_RISK: Cosmetic inconsistency only; functional authentication evidence
  remains passing.

### P2-UI-003

- ID: `P2-UI-003`
- DOMAIN: `Branded 404 page`
- SEVERITY: `P2`
- STATUS: `ACCEPTED_WITH_RATIONALE`
- REPRODUCTION: The application uses a functional minimal 404 page rather than
  a fully branded experience.
- ROOT_CAUSE: A branded error-page redesign was outside the hardening scope.
- FIX: Implement the branded 404 design in the next UI iteration.
- TEST: Direct deep-link, unknown route, responsive and accessibility checks.
- EVIDENCE: `README.md` P2 backlog and `web/src/views/NotFound/index.vue`.
- PR: `N/A_POST_RELEASE_UI_BACKLOG`
- RESIDUAL_RISK: Cosmetic only; routing still fails safely.

## Gate

`OPEN_P0=0`

`OPEN_P1=10`

`OPEN_P2=0`

`OPEN_P3=0`

`PRODUCTION_DEPLOYMENT_ALLOWED=NO`
