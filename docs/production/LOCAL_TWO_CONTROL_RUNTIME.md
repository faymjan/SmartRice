# Local two-control runtime contract

This contract governs daily local operation only. It does not deploy or claim
production readiness, and it does not change Canonical algorithms.

## Daily controls

There are exactly two operator control domains:

| Domain | Start | Stop | Console ownership |
|---|---|---|---|
| Backend Stack | `start-backend.cmd` | `stop-backend.cmd` | stack status plus Java Backend log |
| Frontend | `start-frontend.cmd` | `stop-frontend.cmd` | Vite/Vue log |

Component-level scripts remain maintenance-only. Daily operation never
requires a separate Adapter, Canonical, GeoServer, database, Redis or object
storage command.

## User-facing live log contract

`USER_FACING_START_COMMAND_LOG_CONTRACT=ALWAYS_ATTACH`. All tracked `start-*.cmd`
entries are listed below; there are no INTERNAL_ONLY or NOT_APPLICABLE CMD entries.
Readiness and identity must pass before attaching, on both STARTED and REUSED paths.

| Entry | Classification / reason | Authoritative log files |
|---|---|---|
| `start-backend.cmd` | USER_FACING, daily Backend Stack control | `.runtime/backend-local/<port>/backend.out.log` and `backend.err.log` (Java/Spring worker) |
| `start-frontend.cmd` | USER_FACING, daily Frontend control | `.runtime/frontend-local/<port>/frontend.out.log` and `frontend.err.log` (Vite worker) |
| `start-adapter.cmd` | USER_FACING, human maintenance control | `.runtime/adapter-local/<port>/adapter.out.log` and `adapter.err.log` (Uvicorn) |

Each prints `<COMPONENT>_LOG_ATTACH=ACTIVE`, `_LOG_SOURCE` (absolute paths),
`_LOG_FOLLOW_MODE=LIVE`, and `_LOG_CTRL_C_BEHAVIOR=DETACH_ONLY`. Both streams are
polled concurrently. Reuse opens existing logs read-only, without truncation or
service restart. Ctrl+C releases only the viewer's file handles; services run in
separate hidden processes. Use the existing stop commands to stop services.
Log output retains existing service-side redaction; the viewer does not import
secrets or dump environment/configuration. Stream order is preserved per file,
not guaranteed globally between stdout and stderr.

Automation must never use these CMD entrypoints. Explicit returning entries:

| Internal caller | Command / behavior |
|---|---|
| Backend ensure | `pwsh -File scripts/start-backend-local-secure.ps1 -NoLogAttach` |
| Frontend ensure | `pwsh -File scripts/start-frontend-local.ps1 -NoLogAttach` |
| Adapter ensure | `pwsh -File scripts/ensure-adapter-local.ps1` (omit opt-in `-AttachLog`) |
| Runtime orchestrator | Already supplies `NoLogAttach=$true` to Backend/Frontend; Adapter ensure returns by default |

No environment/CI/terminal detection changes user-facing behavior. Stop, status,
and doctor commands remain returning/non-following controls; the known standard
root object-storage diagnostic false negative is outside this change.

## Backend Stack ownership

| Component | Port | Start policy | Stop policy |
|---|---:|---|---|
| PostgreSQL | 5432 | verify/reuse configured Windows service; start it if stopped | shared service, do not stop |
| Redis | 6379 | verify/reuse configured Windows service; start it if stopped | shared service, do not stop |
| Object storage | 19000 | verify fixed container, loopback binding and project-runtime mount; start/reuse | stop verified project container |
| GeoServer | 8080 | verify project runtime and health; start/reuse | stop verified listener/process chain |
| Cultivation | 18001 | accepted runtime identity then start/reuse | identity preflight then stop |
| M3M | 18255 | accepted runtime identity then start/reuse | identity preflight then stop |
| RGB | 18256 | accepted runtime identity then start/reuse | identity preflight then stop |
| Satellite | 24255 | accepted runtime identity then start/reuse | identity preflight then stop |
| Adapter | 18088 | process and dependency readiness/identity then start/reuse | preflight then stop |
| Java Backend | 12653 | exact current-commit, clean-source identity and readiness then start/reuse | preflight then stop |

Phenology is `NOT_YET_INTEGRATED`; its unrelated container/runtime is not
touched. If it is formally integrated later it belongs to Backend Stack and
does not create a third daily control.

All managed stop identities are validated before the first process is stopped.
Unknown listeners fail closed. Infrastructure and Canonical raw logs remain in
`.runtime`; the Backend console does not combine every downstream stdout.

## Failure-mode matrix

| Failure mode | Detection | Expected behavior | Recovery | Gate |
|---|---|---|---|---|
| already running | listener ownership + readiness/identity | reuse process and attach formal log | none | automated source + real two-terminal acceptance |
| partial stack | per-component ensure in dependency order | reuse healthy components, start missing ones | rerun bounded ensure | real acceptance |
| unknown port owner | process/container/service identity | fail before kill or duplicate start | operator ownership review | mutation test |
| identity mismatch | Canonical/Adapter/Backend identity endpoints | fail closed | restore accepted runtime | existing identity tests |
| transient readiness delay | bounded HTTP polling | wait up to configured deadline | inspect component log | static + real acceptance |
| repeated start | listener ownership | no duplicate process | attach existing log | real PID comparison |
| repeated stop | absent listener/container accepted | PASS, no unrelated process stop | none | real acceptance |
| startup failure | bounded wait and explicit error log path | no false READY | run unified stop then diagnose | contract test |
| frontend before Backend | Backend `/health/ready` | explicit block | start Backend Stack | mutation test |
| frontend stopped | verified Vite chain only | Backend unchanged | restart frontend | real acceptance |

Production deployment remains `NO`. Long-duration soak, host reboot, backup /
restore and production-like topology gates remain separate blockers in the
pre-production control document.
