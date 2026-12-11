# Local artifact validation record — 2026-09-11

Product baseline: PR #51, 680766e6d76f84299eb13d4385d64c89e35d648d.
Changes are production contracts/configuration/tests, plus removal of two
historical JWT comments (no behavior change). User README/ScreenHeader overlays
are excluded. No scientific source, raster data or field geometry changed.

| Check | Result | Scope |
|---|---|---|
| Compose v5.1.0 config/interpolation | PASS | Nonsecret template, no daemon required |
| YAML, bind paths, ports, environment contract | PASS | Structural and negative tests |
| Caddy v2.11.4 validate | PASS | Real parser/provision validation, no listener/certificate |
| Shell syntax | PASS | Git Bash bash -n on all deploy shell scripts |
| Artifact regressions | PASS, 12 tests | Includes bad ports, digest, role, egress, mount, health |
| Source TIFF SHA256 and size | PASS, 16/16 | Read-only check against authoritative files |
| SLD XML/content hashes | PASS, 16/16 | Accepted styles, LF normalization only |
| Frontend type-check | PASS | Clean feature worktree |
| Frontend build | PASS | Local-test public RSA key only; not a production image |
| Backend protected regressions | PASS, 25 tests | Paddy catalog/proxy/frontend contracts/field semantics |
| Loopback Caddy route smoke | PASS | Built Web, QA backend 12654; proxy/upstream bound to 127.0.0.1 |
| Secret review | PASS current source | Two JWT comments removed; three reviewed false positives |

The first build without any RSA public configuration correctly failed closed;
the successful build supplied only the existing local-test public key through
the process environment. This is not a claim of production key provisioning.
Existing chunk-size and Browserslist-age warnings remain outside this patch.

Smoke results: / and SPA deep link 200, six script/style resources 200 with
correct non-HTML types, /api/auth/me 401 with application JSON, direct GeoServer
and object-storage paths 404. Synthetic satoken/query sentinels are absent from
access logs. Temporary proxy exits and no production TLS is issued. This
validates routing, not the still-unbuilt selected Linux release images.

Gitleaks v8.30.1 initial source scan found five detections. Two were historical
JWT comments, now removed. Remaining three are literal DPAPI file names in
scripts/cleanup-test-only-data.ps1 (22,24) and BEGIN/END marker stripping in
RsaUtils.java (66); there are no private-key bytes in those matches. No broad
allowlist was added. Current-tree plaintext finding count after manual triage
is zero; old Git history has not been rewritten and token revocation is not
asserted. Redacted raw reports are retained locally, not as source artifacts.

Caddy was obtained through its official HTTPS download endpoint. Local binary
SHA256: 908808fa478941018587a0da967c10d49eea38b3be2a0651b265385bab94b214.
This is an audit executable, not the production container digest.
Validation semantics and log-filter syntax follow the
[Caddy command documentation](https://caddyserver.com/docs/command-line#caddy-validate)
and [logging documentation](https://caddyserver.com/docs/caddyfile/directives/log#filter).

Raw local evidence root: repository `.runtime/predeploy-final/`. Frozen product
visual/115-field evidence remains under `.runtime/paddy-left-dock-panel/20260911-184000/`.
No new UI design pass was necessary. Production readiness remains BLOCKED for
the separately listed image, scoped-credential, object-path, resource and
restore-drill prerequisites in PRODUCTION_ARTIFACT_AUDIT.md.
