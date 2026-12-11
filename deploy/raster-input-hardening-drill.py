#!/usr/bin/env python3
"""Execute isolated RGB COG raster failure drills and emit redacted JSON evidence."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import Affine, from_origin


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rice-algorithms-server" / "src"))
from service import rgb_cog_service as cog  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def write_fixture(path: Path, *, crs="EPSG:32650", transform=None, size=32, dtype="uint16") -> None:
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=size,
        height=size,
        count=1,
        dtype=dtype,
        crs=crs,
        transform=transform or from_origin(500000, 3500000, 10, 10),
        tiled=True,
        blockxsize=16 if size < 256 else 256,
        blockysize=16 if size < 256 else 256,
    ) as dst:
        dst.write(np.arange(size * size, dtype=dtype).reshape(size, size), 1)


def expected_failure(path: Path, expected: set[str]) -> str:
    try:
        cog._validate_source_raster(str(path))
    except cog.RasterInputError as exc:
        require(exc.error_class in expected, f"unexpected class {exc.error_class}, expected {expected}")
        return exc.error_class
    raise RuntimeError(f"invalid fixture passed validation: {path.name}")


def wait_done(task_id: str, timeout: float = 60.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = cog.get_status(task_id)
        if state["status"] in {"success", "failed"}:
            return state
        time.sleep(0.05)
    raise TimeoutError(f"task did not terminate within {timeout:g}s")


def run() -> dict:
    cases: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="smart-rice-raster-drill-") as raw:
        temp = Path(raw)

        valid = temp / "valid-utm.tif"
        write_fixture(valid, size=1024)
        output = temp / "valid-4326-cog.tif"
        valid_state = wait_done(cog.convert_cog(input_path=str(valid), output_path=str(output))["cog_task_id"])
        require(valid_state["status"] == "success", f"valid conversion failed: {valid_state}")
        with rasterio.open(output) as converted:
            require(converted.crs.to_epsg() == 4326, "output CRS mismatch")
            require(converted.is_tiled, "output is not tiled")
            require(bool(converted.overviews(1)), "output has no overview")
        cases.append({"case": "VALID_UTM", "result": "PASS", "terminal_state": "success"})

        empty = temp / "empty.tif"
        empty.write_bytes(b"")
        cases.append({"case": "ZERO_BYTE", "result": "PASS", "error_class": expected_failure(empty, {"RASTER_FILE_EMPTY"})})

        corrupt = temp / "corrupt.tif"
        corrupt.write_bytes(b"not-a-geotiff")
        cases.append({"case": "MALFORMED", "result": "PASS", "error_class": expected_failure(corrupt, {"RASTER_OPEN_FAILED"})})

        missing_crs = temp / "missing-crs.tif"
        write_fixture(missing_crs, crs=None)
        cases.append({"case": "MISSING_CRS", "result": "PASS", "error_class": expected_failure(missing_crs, {"RASTER_CRS_MISSING"})})

        identity = temp / "identity.tif"
        write_fixture(identity, transform=Affine.identity())
        cases.append({"case": "INVALID_GEOTRANSFORM", "result": "PASS", "error_class": expected_failure(identity, {"RASTER_GEOTRANSFORM_INVALID"})})

        unsupported = temp / "unsupported-dtype.tif"
        write_fixture(unsupported, dtype="complex64")
        cases.append({"case": "UNSUPPORTED_DTYPE", "result": "PASS", "error_class": expected_failure(unsupported, {"RASTER_DTYPE_UNSUPPORTED"})})

        truncated = temp / "truncated.tif"
        write_fixture(truncated, size=256)
        content = truncated.read_bytes()
        truncated.write_bytes(content[: max(256, len(content) // 2)])
        cases.append({
            "case": "TRUNCATED_TIFF",
            "result": "PASS",
            "error_class": expected_failure(truncated, {"RASTER_OPEN_FAILED", "RASTER_READ_FAILED"}),
        })

        previous_limit = os.environ.get("RGB_COG_MAX_SOURCE_PIXELS")
        os.environ["RGB_COG_MAX_SOURCE_PIXELS"] = "100"
        try:
            cases.append({"case": "PIXEL_LIMIT", "result": "PASS", "error_class": expected_failure(valid, {"RASTER_PIXEL_LIMIT_EXCEEDED"})})
        finally:
            if previous_limit is None:
                os.environ.pop("RGB_COG_MAX_SOURCE_PIXELS", None)
            else:
                os.environ["RGB_COG_MAX_SOURCE_PIXELS"] = previous_limit

        partial = temp / "partial-output.tif"
        partial.write_bytes(b"partial")
        async_state = wait_done(cog.convert_cog(input_path=str(corrupt), output_path=str(partial))["cog_task_id"])
        require(async_state["status"] == "failed", "corrupt async task did not fail")
        require(async_state["error_class"] == "RASTER_OPEN_FAILED", "async error class drift")
        require(not partial.exists(), "partial output survived failed task")
        cases.append({
            "case": "ASYNC_CORRUPT_TERMINAL_CLEANUP",
            "result": "PASS",
            "terminal_state": async_state["status"],
            "error_class": async_state["error_class"],
            "partial_output_exists": False,
        })

        require(
            cog._classify_exception(RuntimeError("TIFFReadEncodedStrip() failed")) == "RASTER_READ_FAILED",
            "TIFFReadEncodedStrip classification drift",
        )
        cases.append({"case": "TIFF_READ_ENCODED_STRIP", "result": "PASS", "error_class": "RASTER_READ_FAILED"})

    return {
        "schema": "smart-rice-raster-input-hardening-v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "execution_model": cog.EXECUTION_MODEL,
        "case_count": len(cases),
        "pass_count": sum(item["result"] == "PASS" for item in cases),
        "temp_cleanup": "PASS",
        "cases": cases,
        "gate": "PASS",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    evidence = args.evidence.resolve()
    evidence.parent.mkdir(parents=True, exist_ok=True)
    result = run()
    evidence.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
