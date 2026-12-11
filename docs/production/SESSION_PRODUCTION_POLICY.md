# Production session inactivity policy

```text
SESSION_INACTIVITY_TIMEOUT_CONFIGURABLE=YES
SESSION_TIMEOUT_HARDCODED=NO
LOCAL_QA_PROD_INDEPENDENT_CONFIGURATION=YES
SESSION_INACTIVITY_TIMEOUT_PROD=28800
PROD_SESSION_ABSOLUTE_TIMEOUT=86400
PRODUCTION_INACTIVITY_HOURS=8
PRODUCTION_ABSOLUTE_HOURS=24
POLICY_SOURCE=PREPRODUCTION_RELEASE_POLICY
P1_SESSION_POLICY_001_STATUS=CLOSED
```

The release-candidate closure instruction formally approves an eight-hour
production inactivity default and, because Sa-Token supports a total token
lifetime, a 24-hour absolute default. Both remain environment-configurable
within the bounded production contract.

Implementation evidence:

- Spring `application.yml` reads `SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS`.
- The secure local launcher independently reads
  `SMART_RICE_LOCAL_SESSION_ACTIVE_TIMEOUT_SECONDS` (default 28800) and
  `SMART_RICE_QA_SESSION_ACTIVE_TIMEOUT_SECONDS` (default 3600).
- Production Compose injects both values from its environment. The production
  template defaults to 28800/86400 seconds, and the validator rejects values
  outside 300-86400 seconds, unbounded values and absolute values shorter than
  inactivity values.
- Existing authentication acceptance proves login/logout, expiration rejection
  and separate LOCAL/QA/PROD Redis namespaces. Accepted background execution
  paths have no request-session dependency, so token expiry does not terminate
  an already accepted algorithm task.
- Pre-merge acceptance on candidate `5df0e2e` used the real 963404807-byte M3M
  raster: the submitting session was logged out, its token was rejected with
  HTTP 401, a distinct session observed the accepted task complete, and all four
  PDF/ZIP/TIF/WMS artifacts returned HTTP 200. The untracked machine evidence is
  `.runtime/rc-session-policy-premerge-20260915/m3m-auto-logout-after-accept.json`.
- Post-merge main `a78cd86a35a2beb76d6403c19ca4dddf26935e5d`
  repeated the same acceptance in 27 seconds with old-token HTTP 401, a distinct
  continuation session and all four artifacts HTTP 200. Evidence is under
  `.runtime/rc-session-policy-postmerge-20260915/`.

The exact protected RC configuration still requires validation before release;
that release-wide evidence belongs to P1-RELEASE-001 rather than reopening the
now-frozen policy decision.
