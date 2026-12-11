#!/usr/bin/env python3
"""Classify an exported Smart Rice result inventory without mutating storage.

Input may be a JSON array, one JSON object, or JSON Lines.  Each row should
contain ``algorithm_mode`` (or ``algorithmMode``) and may contain
``input_snapshot``, ``result_snapshot``, ``result_summary`` and ``result_json``.
The command only writes a separate audit report when ``--output`` is supplied;
it never updates a database, GeoServer, object storage, or source artifact.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "rice-algorithms-server" / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from service.scientific_validity import classify_historical_result  # noqa: E402


def _load(path: Path) -> list[dict[str, Any]]:
    raw = path.read_text(encoding="utf-8-sig")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if isinstance(parsed, dict):
        parsed = parsed.get("records") if isinstance(parsed.get("records"), list) else [parsed]
    if not isinstance(parsed, list) or not all(isinstance(row, dict) for row in parsed):
        raise ValueError("input must contain JSON result records")
    return parsed


def classify_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for row in rows:
        mode = row.get("algorithm_mode") or row.get("algorithmMode") or row.get("mode") or ""
        evidence = [
            row,
            row.get("input_snapshot"),
            row.get("result_snapshot"),
            row.get("result_summary"),
            row.get("result_json"),
        ]
        validity = classify_historical_result(mode, *[item for item in evidence if isinstance(item, dict)])
        output.append(
            {
                "record_id": row.get("id") or row.get("run_id") or row.get("task_id"),
                "algorithm_mode": mode,
                "scientific_validity": validity,
                "historical_artifact_action": "RETAIN",
                "current_reuse_allowed": validity["status"] == "VALID",
            }
        )
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="read-only exported JSON/JSONL inventory")
    parser.add_argument("--output", type=Path, help="optional separate audit report path")
    args = parser.parse_args()

    rows = classify_rows(_load(args.input))
    counts = Counter(item["scientific_validity"]["status"] for item in rows)
    report = {
        "mode": "READ_ONLY_AUDIT",
        "historical_records_physically_deleted": False,
        "record_count": len(rows),
        "status_counts": dict(sorted(counts.items())),
        "records": rows,
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
