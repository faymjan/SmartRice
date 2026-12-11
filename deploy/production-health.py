#!/usr/bin/env python3
"""Fail-closed aggregate of ``docker compose ps --format json`` records."""
from __future__ import annotations

import json
import sys

REQUIRED = {
    "proxy", "web", "spring", "adapter", "cultivation", "rgb", "multispectral",
    "satellite", "postgis", "redis", "minio", "minio-init", "geoserver",
}


def load_records(text: str) -> list[dict]:
    text = text.strip()
    if not text:
        return []
    try:
        value = json.loads(text)
        return value if isinstance(value, list) else [value]
    except json.JSONDecodeError:
        return [json.loads(line) for line in text.splitlines() if line.strip()]


def evaluate(records: list[dict]) -> tuple[bool, list[str]]:
    by_service = {str(item.get("Service") or item.get("service")): item for item in records}
    failures: list[str] = []
    for name in sorted(REQUIRED):
        item = by_service.get(name)
        if item is None:
            failures.append(f"{name}:MISSING")
            continue
        state = str(item.get("State") or item.get("state") or "").lower()
        health = str(item.get("Health") or item.get("health") or "").lower()
        if name == "minio-init":
            if state not in {"exited", "stopped"} or str(item.get("ExitCode", item.get("exitCode", 1))) != "0":
                failures.append(f"{name}:NOT_COMPLETED")
        elif state != "running":
            failures.append(f"{name}:NOT_RUNNING")
        elif health != "healthy":
            failures.append(f"{name}:NOT_HEALTHY")
    return not failures, failures


def main() -> int:
    ok, failures = evaluate(load_records(sys.stdin.read()))
    print("PRODUCTION_STACK_HEALTH_GATE=" + ("PASS" if ok else "FAIL"))
    for failure in failures:
        print("FAILURE=" + failure)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
