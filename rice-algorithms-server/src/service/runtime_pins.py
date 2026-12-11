"""Load the reviewed Canonical runtime identities from one versioned source.

The JSON contract is consumed by both the Python Adapter and the PowerShell
local-runtime governance. Missing or malformed active pins fail at import time;
silently falling back to a historical commit is deliberately forbidden.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


_SHA40 = re.compile(r"^[0-9a-f]{40}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
PIN_SOURCE_PATH = _PROJECT_ROOT / "config" / "canonical-runtime-pins.json"


def _load() -> dict[str, Any]:
    try:
        payload = json.loads(PIN_SOURCE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"canonical runtime pin source unavailable: {PIN_SOURCE_PATH}") from exc
    if payload.get("schemaVersion") != 1 or not payload.get("sourceRepository"):
        raise RuntimeError("canonical runtime pin source schema is invalid")
    services = payload.get("services")
    if not isinstance(services, dict):
        raise RuntimeError("canonical runtime pin service map is missing")
    for name in ("cultivation", "m3m", "rgb", "satellite"):
        pin = services.get(name)
        if not isinstance(pin, dict) or pin.get("integrationStatus") != "ACTIVE":
            raise RuntimeError(f"canonical runtime pin is inactive or missing: {name}")
        if not _SHA40.fullmatch(str(pin.get("sourceCommit") or "")):
            raise RuntimeError(f"canonical source commit is invalid: {name}")
        if not _SHA256.fullmatch(str(pin.get("manifestFingerprint") or "")):
            raise RuntimeError(f"canonical manifest fingerprint is invalid: {name}")
    phenology = services.get("phenology")
    if not isinstance(phenology, dict) or phenology.get("integrationStatus") != "NOT_APPLICABLE":
        raise RuntimeError("Phenology integration status must remain explicit")
    if phenology.get("sourceCommit") is not None or phenology.get("manifestFingerprint") is not None:
        raise RuntimeError("unconsumed Phenology must not acquire an invented runtime pin")
    return payload


CANONICAL_RUNTIME_PINS = _load()


def canonical_pin(name: str) -> dict[str, Any]:
    pin = CANONICAL_RUNTIME_PINS["services"].get(name)
    if not isinstance(pin, dict) or pin.get("integrationStatus") != "ACTIVE":
        raise KeyError(f"unsupported active canonical service: {name}")
    return pin


def source_commit(name: str) -> str:
    return str(canonical_pin(name)["sourceCommit"])


def manifest_fingerprint(name: str) -> str:
    return str(canonical_pin(name)["manifestFingerprint"])
