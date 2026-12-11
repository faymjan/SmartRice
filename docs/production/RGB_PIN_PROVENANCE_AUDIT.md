# RGB accepted pin provenance audit

Audit date: 2026-09-14. This is a source/readiness identity audit; it does not
authorize a scientific formula change or a production deployment.

## Decision

`e1276f97b17ef2a70b7eacb644f86cd0df568d00` supersedes the historical
`31e03e13b44699513aa519b3fb81ba5e7ae3aa0e` RGB runtime pin. The observed
conflict was stale downstream expectation drift, not runtime identity drift.
Rollback to 31e03 is not required.

The only authoritative Smart Rice pin source is now
`rice-algorithms-server/config/canonical-runtime-pins.json`. Local launchers,
Adapter identity enforcement, scientific-validity annotations and release
documentation must consume or reference that file rather than duplicating
commit/fingerprint literals.

## Evidence chain

1. Canonical `main` and `origin/main` both resolved to e1276 on 2026-09-14.
2. `git merge-base --is-ancestor 31e03 e1276` returned success. The lineage is
   31e03 -> platform/runtime engineering commits -> PR #6 -> PR #7 -> e1276.
3. Canonical PR #6 (`6c7fb8b`) closes task-scoped log handles and makes Windows
   result-directory promotion atomic and fail closed.
4. Canonical PR #7 (`e1276f9`) validates portable result metadata, artifact
   containment, roles, checksums, provenance and post-promotion references. Its
   reviewed scope explicitly states that formulas, thresholds, classification
   behavior and numerical semantics did not change.
5. The 31e03..e1276 RGB diff is limited to production packaging, bounded runtime
   and task/artifact publication paths. Formula/model coefficient modules were
   not changed. The prescription-service edits replace invalid absolute/result
   paths with result-root-relative references; calculation code is unchanged.
6. Smart Rice PR #57 explicitly accepted e1276, identified 31e03 as stale and
   passed a real shadow version/manifest gate. PRs #59-#61 were subsequently
   merged on that accepted runtime governance.
7. The 2026-09-14 cross-system handoff records Canonical root/main at e1276 and
   preserves the earlier scientific freeze separately. The thesis freshness
   record treats post-freeze runtime/platform work as engineering facts and
   does not report a scientific formula/provenance change.

## Audited result

```ini
RGB_PIN_PROVENANCE_AUDIT=PASS
RGB_31E03_ROLE=HISTORICAL_ACCEPTED_PIN_SUPERSEDED
RGB_E1276_ROLE=CURRENT_CANONICAL_MAIN_ACCEPTED_RUNTIME_ENGINEERING_REFRESH
RGB_E1276_CONTAINS_31E03=YES
RGB_E1276_CHANGES_SCIENTIFIC_FORMULA=NO
RGB_E1276_CHANGES_NUMERICAL_SEMANTICS=NO
RGB_E1276_CHANGES_OUTPUT_CONTRACT=YES
RGB_E1276_CHANGES_RUNTIME_ARTIFACT_HANDLING=YES
RGB_E1276_SUPERSEDES_31E03=YES
CURRENT_CANONICAL_ROOT_HEAD=e1276f97b17ef2a70b7eacb644f86cd0df568d00
CURRENT_CANONICAL_ORIGIN_MAIN=e1276f97b17ef2a70b7eacb644f86cd0df568d00
CURRENT_RGB_RUNTIME_HEAD=e1276f97b17ef2a70b7eacb644f86cd0df568d00
CURRENT_RGB_RUNTIME_DIRTY=NO
EXPECTED_RGB_SOURCE_COMMIT=e1276f97b17ef2a70b7eacb644f86cd0df568d00
ACTUAL_RGB_SOURCE_COMMIT=e1276f97b17ef2a70b7eacb644f86cd0df568d00
RUNTIME_IDENTITY_DRIFT=NO
EXPECTED_IDENTITY_STALE=YES
RGB_ROLLBACK_REQUIRED=NO
RGB_ROLLBACK_JUSTIFICATION=NOT_APPLICABLE
```

At audit entry, an earlier pre-audit action had temporarily started the clean
31e03 runtime. No further pin action was taken until the lineage and semantic
diff review above completed. The clean e1276 detached runtime was then restored
and its live version/manifest identity was verified before replacing that
temporary listener.

The versioned artifact/result-metadata contract changes to portable final
references and stronger validation, so output-contract change is reported as
`YES`. It is backward-compatible at the Smart Rice business boundary and does
not change scientific or numerical result semantics. That distinction is why
e1276 remains the accepted engineering supersession rather than a scientific
pin rollback trigger.
