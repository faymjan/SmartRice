"""Fail-closed PostgreSQL readiness check for the local adapter launcher."""

from __future__ import annotations

from config.deps import get_pg_db


def main() -> int:
    db = None
    try:
        db = get_pg_db()
        row = db.query_one("SELECT 1")
        if not row or row[0] != 1:
            print("ADAPTER_DB_CONNECTION_READY=FAIL")
            return 1
        print("ADAPTER_DB_CONNECTION_READY=PASS")
        return 0
    except Exception:
        # Keep startup errors non-sensitive. The launcher fails closed and the
        # operator can diagnose the local service without echoing credentials.
        print("ADAPTER_DB_CONNECTION_READY=FAIL")
        return 1
    finally:
        if db is not None:
            db.close_all_pool()


if __name__ == "__main__":
    raise SystemExit(main())
