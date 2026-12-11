# Local Paddy JPG delivery and recovery

Scope: local JPG only. No TIF, WMS, GeoServer, production Caddy, production bucket,
algorithm or UI layout changes.

## Evidence and first broken hop

On root `2a235534`, catalog `2024/yield` returned
`/paddy-assets/smart-rice-images/paddy-condition/preview/2024/yield/bdf9e4fb2fecd201c44d44b8bb3574fa0717ad990f7815e4929b6db440dab0a9.jpg`.
The browser displayed the existing error state: the Vite proxy sent this request
directly to private MinIO and received HTTP 403 `AccessDenied`, `application/xml`.
A Smart Rice session token is not an S3 signature. The local delivery contract
was missing its authenticated data plane; metadata/DTO/image decoding were not
the first failure. Classified as CASE_H (local authorization protocol mismatch).

Signed storage inspection also found the canonical preview/authoritative objects
missing. The local startup previously ensured only a bucket, not these assets;
the production-only seed procedure was not a local bootstrap. Merely changing
the proxy would therefore reveal missing objects, not recover the images.

## Local-only fix

Vite forwards the same stable URL to Backend without rewriting it. The existing
AuthChainInterceptor and an explicit login check protect the endpoint. Only the
configured bucket and the 32 exact manifest JPG keys are readable. Preview stays
the display asset; authoritative stays the original download. No fallback exists.
Backend uses its existing S3 credentials, validates length/SHA-256, and returns
`image/jpeg`, private immutable caching, and `Vary: Authorization, satoken`.
Anonymous, other-bucket and unlisted-object requests are not authorized.

The local secure launcher explicitly enables `SMART_RICE_LOCAL_PADDY_JPG_ENABLED`.
Without that opt-in, neither the endpoint nor the bootstrap is registered.
Bootstrap rejects non-loopback storage, never creates/deletes buckets or changes
policies, checks all existing objects, validates every missing source before
writing, and uses conditional `If-None-Match: *` PUT. Conflicts fail closed;
existing objects are never overwritten. Subsequent Backend starts verify/reuse.

## Exact seed setup (no directory discovery)

Run `scripts/initialize-local-paddy-jpg-seed.ps1 -SourceRoot <verified-seed-root>`
once, where that root contains the exact `paddy-condition/preview/...` and
`paddy-condition/authoritative/...` files from the authoritative staging payload.
The script checks the current `deploy/paddy/preview-manifest.json` and copies only
its 32 declared JPGs into `.runtime/paddy-jpg-seed`, without overwriting conflicts.
It does not import the whole production seed and never writes to staging.

The local worker uses this persistent seed directory by default. An explicit
`SMART_RICE_LOCAL_PADDY_JPG_SOURCE_ROOT` can point to another verified seed root.
If all storage objects are present, seed files are not needed on restart. If any
are missing, startup cannot pass until the corresponding verified bytes exist.
The target bucket comes from Backend configuration (normal root:
`smart-rice-images`), never from the production staging directory's bucket name.
Production's `smart-rice-assets` contract remains unchanged.

## Verification

- Maven `LocalPaddyJpgServiceTest` covers opt-in isolation, loopback restriction,
  manifest allowlisting, conditional import, repeat reuse, corrupt source/object,
  forbidden storage, wrong bucket/key and concurrent-create safety.
- Run `scripts/qa/run-local-paddy-jpg-browser.ps1 -OutputDirectory <root>/.runtime/qa/<run>`
  for real local QA login, 2024/2025/2026 yield and protein/quality image switching,
  displayed-blob hash/dimension checks, all 32 authenticated HTTP/hash checks,
  Network evidence, screenshots and refresh. `-ExpectFailure` records the baseline.
- Repeat the browser gate after Backend/Frontend restart. Evidence stays ignored
  under `.runtime`; no passwords, tokens, signatures or raw auth responses are saved.

## Real-browser auth follow-up

PR #103's isolated-profile acceptance was incomplete because it supplemented the
render checks with explicit authenticated `fetch` calls for all 32 objects. Those
requests could not prove that the normal user path supplied authentication.

The follow-up acceptance records request header **names only** from normal UI
login and switching. Paddy previews must be XHR requests initiated by the app,
carry the same `Authorization` and `satoken` names as a successful catalog API
request, return `image/jpeg`, and render only through a temporary `blob:` URL.
The QA helper never sets asset request headers. It also checks anonymous access
before login and the same asset after logout; both must remain denied.

The loader now reuses the application's Axios client and its normal request
interceptor, overriding only the `/api` base path for `/paddy-assets`. It no longer
uses an independent token reader or `cache: force-cache`. Each image switch aborts
the preceding request, and every component-owned object URL is revoked on replace,
stale completion, decode failure, or unmount. Prefetch requests are independently
abortable and never create persistent object URLs.
