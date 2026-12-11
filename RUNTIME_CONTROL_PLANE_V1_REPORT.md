# Runtime Control Plane V1 Report

## Baseline And Scope

- Track B worktree: `E:\A-PL\Ashanghai\smart-rice-worktrees\runtime-control-plane-v1`
- Phase R baseline: `759121d7d45ece2e2b1bca312ea6a21987ec162c`
- Validated implementation head: `da02b7373b566f85e79140d10dfe7294d60c8954`
- Scope: Runtime Control Plane V1, deterministic QA runtime isolation, object-storage ownership, source and GeoServer/data identity, lifecycle safety, and measured cold/reuse startup behavior.
- Excluded: production deployment, RC6, auth bypasses, Track A business changes, and user-owned human visual acceptance.

## QA Runtime Isolation And Ownership V1

The existing runtime orchestrator now creates one deterministic QA runtime contract per repository/worktree/branch identity. Track B resolved to `qa-b3ef1fa67a14`; Track A resolved independently to `qa-1f616dea7b3e`. The contract binds source identity, ports, object-storage namespace and owner, GeoServer data root, managed components, shared external components, and creation time.

`status-runtime` reports the contract and component state. `doctor-runtime` validates the contract and returns the first divergence with likely cause and safe next action. A runtime is reusable only when the contract, backend, adapter, object storage, GeoServer/data identity, PostgreSQL, Redis, and four canonical services all pass identity/readiness checks. Any failed or missing condition falls back to the established controller path and remains fail-closed.

## Object Storage Ownership Contract

QA object storage is isolated per runtime through a dedicated local MinIO data root, bucket, and namespace. Track B uses namespace `qa/qa-b3ef1fa67a14`, bucket `smart-rice-qa-b3ef1fa67a14`, and ports `19200/19201`. Track A uses its own `qa/qa-1f616dea7b3e` namespace, bucket `smart-rice-qa-1f616dea7b3e`, and ports `19300/19301`.

Ownership validation compares the expected runtime instance, source identity, namespace, container labels/mounts, and actual owner. Owner or namespace mismatch fails closed and is surfaced as `object_storage.ownership...`. No production/shared writable namespace is reused, and teardown only stops/removes resources proven to belong to the current runtime.

## Shared Services And Teardown

PostgreSQL `5432` (PID `10380`) and Redis `6379` (PID `7768`) remain `SHARED_EXTERNAL` with `PRESERVE_ONLY`. GeoServer `8082` (PID `54532`) is also shared external for Track B and contract-bound to the Track A data root. Isolated teardown preserves these processes and the shared canonical runtimes; it only acts on current-runtime managed backend, frontend, adapter, and owned object storage.

Tests cover deterministic identity, worktree isolation, correct-owner acceptance, owner/namespace mismatch rejection, shared-service preservation, managed-resource teardown, stale backend rejection, matching identity reuse, GeoServer/data identity, status/doctor fields, adapter venv hit/miss behavior, redaction, and timing trace shape.

## GeoServer And Data Identity

The Track B runtime contract binds GeoServer to:

`E:\A-PL\Ashanghai\smart-rice-worktrees\2026-sh-data-refresh-v1\.runtime\geoserver\2.28.5\data`

Runtime identity validation confirms the data root exists, the fingerprint matches, and all six required 2026 coverages are present. The yield contract retains its authoritative native east boundary `121.9742374` and its historical declared/display compatibility east `122.1129373`; the runtime does not invent or pad raster coverage.

The final status and doctor snapshots report GeoServer identity match, zero missing 2026 layers, readiness PASS, contract PASS, and `FIRST_DIVERGENCE=NONE`.

## QA Auth Path And Track A Validation

Authentication remains `NORMAL_AUTHORIZED_QA_LOGIN_ONLY`. No token, API key, cookie, weak route, or test backdoor was added. The Track A frontend is available at `http://127.0.0.1:16542`, with the login entry at `http://127.0.0.1:16542/login?return=/screen/full-area-paddy-condition`.

Track A runtime `qa-1f616dea7b3e` has a source-matching backend on `12656`, frontend on `16542`, adapter on `18090`, owned MinIO on `19300/19301`, and matching GeoServer on `8082`. Frontend/backend readiness is PASS. The six-layer WMS smoke test is 6/6 PASS, including yield native east `121.97423742456115`.

Chrome automation remains unavailable because the configured browser path rejects the `apikey` Codex auth method and the trusted Sky RPC service is unavailable. `HUMAN_VISUAL_GATE=READY_FOR_HUMAN`; only an authorized human using the documented visible Chrome flow may set it to PASS. Track A remains uncommitted and unpushed.

## Performance Remeasurement

Historical baselines were approximately `119900 ms` cold and `49000 ms` reuse. Phase R produced one formal cold sample and three reuse samples, which satisfies the allowed sample rule for an expensive cold path:

- Cold: `89508.137 ms` (median `89508.137 ms`).
- Reuse: `11595.119`, `9118.088`, `10460.400 ms`; min `9118.088`, max `11595.119`, median `10460.400 ms`.
- Cold backend controller: `72349.564 ms`, run `b15b91f7fbed422abc73d42305dd63cf`.
- Adapter: `ADAPTER_VENV_FAST_PATH=HIT`; applicable validation hit rate `1/1 = 100%`; no full `pip check` ran on an unchanged venv. All three reuse samples reused the already validated adapter through the complete runtime contract.

Cold time improved by about 25% from the historical baseline, and reuse median improved by about 79%. The fast path preserves ownership, identity, and readiness validation. `STARTUP_PERFORMANCE_GATE=PASS`.

The five largest cold costs were backend readiness `25037.493 ms`, infrastructure ensure `16999.998 ms`, adapter ensure `14431.854 ms`, canonical ensure `13260.403 ms`, and orchestrator verification `8991.163 ms`.

## Validation And Evidence

Required PowerShell regression tests, backend unit tests, production package, parser validation, `git diff --check`, secret-shaped scanning, status/doctor checks, and the post-commit two-entry governance test are recorded in the final Phase R result. The runtime evidence bundle contains only selected status/doctor snapshots, identity contract, five timing traces, the Track A WMS result, and a performance summary.

- Evidence ZIP: `SMART_RICE_PHASE_R_QA_RUNTIME_EVIDENCE_20260918T052449Z.zip`
- SHA-256: `ebc2a8942492c23ce63658538e64ce28f093ba084699ad1534b32bbf659ec11b`

Residual: formal cold measurement has one sample, and its largest remaining costs are backend readiness and complete dependency ensures. This is recorded as an optimization opportunity and does not block the gate because measured reuse is stable, substantially faster than baseline, and no safety, identity, ownership, or readiness check was removed.

No PR merge, RC6 creation, production deployment, or Track A Git action is authorized by this report.
