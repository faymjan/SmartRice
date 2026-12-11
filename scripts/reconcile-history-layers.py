#!/usr/bin/env python
"""Smart Rice local history/GeoServer reconciliation CLI (dry-run by default)."""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "rice-algorithms-server" / "src"
sys.path.insert(0, str(SRC))

from service.history_layer_reconciliation_service import reconcile  # noqa: E402


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="read-only plan (default)")
    mode.add_argument("--apply", action="store_true", help="apply with a validated ADMIN token")
    parser.add_argument("--output", help="optional JSON evidence path")
    args = parser.parse_args()
    result = reconcile(
        apply=bool(args.apply),
        admin_token=os.getenv("SMART_RICE_ADMIN_TOKEN", ""),
    )
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(payload, encoding="utf-8")
    public = {
        "mode": result["mode"],
        "items": len(result.get("items") or result.get("results") or []),
        "republished": result.get("republished_history_rows", 0),
        "failures": result.get("republish_failures", 0),
        "local_only": result.get("local_only"),
    }
    print(json.dumps(public, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
