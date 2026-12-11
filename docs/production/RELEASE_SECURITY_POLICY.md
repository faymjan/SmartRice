# Release security policy

Policy source: explicit project-owner instruction in the Wave 1 continuation
on 2026-09-14. This supersedes the former all-reachable-Git-history-zero gate.

Current source, build contexts, runtime/log/evidence outputs and the final
release artifacts must contain no valid sensitive material. Scan the exact
revision and declared build contexts with redacted reports; triage scanner
findings individually. PEM marker parsing code and request correlation IDs
are not credentials. Protected operational credential provisioning remains a
separate requirement; its absence cannot be concealed by a source-scan PASS.

Expired development/test material in historical commits is accepted as a
historical residual risk when it has no current source/build/runtime references
and is not an active production credential. If validity becomes uncertain or
active use is found, reopen the security defect and revoke/rotate first.

The owner explicitly prohibits shared Git history rewrite and force push to
protected main. Neither is a pre-production gate under this policy.

## Accepted historical residual risk

The original redacted audit has three confirmed historical occurrences: the
same development JWT in `web/src/utils/request_v0.ts` and
`web/src/utils/request.ts` (expired 2026-02-02T13:55:04Z), plus a test RSA private
key in the historical
`legacy-template-source-removed/SRCMCSPServerApplicationTests.java`.
The owner confirms these are not valid production credentials and accepts
their retention in shared history, clones and mirrors. Existing literal
reference checks found zero current source/build/runtime references. No secret
value is reproduced in this document. No credential rotation was performed
because no active historical credential was identified.

## Authoritative defect mapping

- `P1-SECRETS-001`: close as
  `CLOSED_WITH_ACCEPTED_HISTORICAL_RESIDUAL_RISK` when current source,
  build-context and runtime exposure scans all PASS after documented triage.
- `P1-SECRETS-002`: remain OPEN until the formal production artifacts exist and
  a redacted, zero-sensitive-material scan covers every final image by digest,
  final frontend assets, application packages and rendered release artifacts.
  Scanning source alone cannot close this item.
- `P1-RELEASE-001` retains protected production configuration, credential
  separation, immutable image set and full production-like topology proof.

The ID mapping above is the owner's explicit amendment to the original defect
definitions. It must be reflected in the single final defect register.
