#!/usr/bin/env python3
"""Materialize the six approved 2026 rasters at their existing canonical paths.

The GeoServer catalog already identifies the canonical target paths, stores and
layers.  This utility deliberately never changes those identities or catalog
metadata.  It captures the target-missing prestate, validates each source,
copies it to a same-volume staging name, verifies the staged digest, then uses
``os.replace`` to atomically publish the exact existing filename.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import rasterio


FILENAMES = (
    "2026SH_GPC_Filling.tif",
    "2026SH_LAI_Booting.tif",
    "2026SH_LAI_Jointing.tif",
    "2026SH_LNA_Booting.tif",
    "2026SH_LNA_Jointing.tif",
    "2026SH_Yield_Filling.tif",
)
SEMANTIC_KEYS = {
    "2026SH_GPC_Filling.tif": "grainProteinContent",
    "2026SH_LAI_Booting.tif": "bootingLai",
    "2026SH_LAI_Jointing.tif": "jointingLai",
    "2026SH_LNA_Booting.tif": "bootingLna",
    "2026SH_LNA_Jointing.tif": "jointingLna",
    "2026SH_Yield_Filling.tif": "yield",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def copy_file(source: Path, destination: Path) -> None:
    with source.open("rb") as input_stream, destination.open("xb") as output_stream:
        shutil.copyfileobj(input_stream, output_stream, length=1024 * 1024)
        output_stream.flush()
        os.fsync(output_stream.fileno())


def source_metadata(path: Path) -> dict[str, object]:
    with rasterio.open(path) as raster:
        epsg = raster.crs.to_epsg() if raster.crs else None
        bounds = raster.bounds
        metadata = {
            "crs": f"EPSG:{epsg}" if epsg else None,
            "width": raster.width,
            "height": raster.height,
            "bandCount": raster.count,
            "dtypes": list(raster.dtypes),
            "nodata": raster.nodata,
            "bounds": [bounds.left, bounds.bottom, bounds.right, bounds.top],
            "resolution": list(raster.res),
            "tiled": raster.is_tiled,
            "blockShapes": [list(shape) for shape in raster.block_shapes],
        }
    if metadata["crs"] != "EPSG:4326":
        raise ValueError(f"CRS contract failed for {path.name}: {metadata['crs']}")
    if metadata["bandCount"] != 1 or metadata["dtypes"] != ["float32"]:
        raise ValueError(f"Band/dtype contract failed for {path.name}: {metadata}")
    west, south, east, north = metadata["bounds"]
    if not (119.0 <= west < east <= 123.5 and 29.0 <= south < north <= 33.0):
        raise ValueError(f"Shanghai footprint plausibility failed for {path.name}: {metadata['bounds']}")
    return metadata


def catalog_snapshot(catalog_dir: Path, evidence_dir: Path) -> list[str]:
    snapshot_dir = evidence_dir / "geoserver-catalog"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for filename in FILENAMES:
        semantic = SEMANTIC_KEYS[filename]
        store = f"paddy_2026_{semantic}"
        source = catalog_dir / store / "coveragestore.xml"
        if not source.is_file():
            raise FileNotFoundError(f"Missing existing GeoServer store definition: {source}")
        destination = snapshot_dir / f"{store}-coveragestore.xml"
        shutil.copy2(source, destination)
        copied.append(str(destination))
    return copied


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--target-dir", type=Path, required=True)
    parser.add_argument("--catalog-dir", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--apply", action="store_true", help="Perform atomic materialization after all preflight checks.")
    args = parser.parse_args()

    source_dir = args.source_dir.resolve()
    target_dir = args.target_dir.resolve()
    evidence_dir = args.evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    if not source_dir.is_dir() or not args.catalog_dir.is_dir():
        raise ValueError("Source and catalog directories must exist")
    expected_root = (source_dir.parent / "2026SH_Data" / "Whole_Shanghai").resolve()
    if target_dir != expected_root:
        raise ValueError(f"Refusing non-canonical target directory: {target_dir}")

    files = []
    for filename in FILENAMES:
        source = source_dir / filename
        target = target_dir / filename
        if not source.is_file():
            raise FileNotFoundError(f"Missing supplied source: {source}")
        files.append({
            "filename": filename,
            "semanticKey": SEMANTIC_KEYS[filename],
            "source": str(source),
            "target": str(target),
            "targetPrestate": "EXISTS" if target.exists() else "MISSING",
            "sourceSha256": sha256(source),
            "sourceSizeBytes": source.stat().st_size,
            "metadata": source_metadata(source),
        })

    if any(item["targetPrestate"] != "MISSING" for item in files):
        raise ValueError("Controlled initial materialization requires every canonical target to be missing")
    catalog_files = catalog_snapshot(args.catalog_dir.resolve(), evidence_dir)
    prestate = {
        "timestampUtc": timestamp,
        "updateMode": "IN_PLACE_CANONICAL_PATH_MATERIALIZATION",
        "previousStateSnapshot": "PASS",
        "geoserverCatalogBackup": "PASS",
        "targetPathPrestate": "MISSING",
        "files": files,
        "catalogFiles": catalog_files,
    }
    (evidence_dir / "prestate.json").write_text(json.dumps(prestate, indent=2), encoding="utf-8")

    if not args.apply:
        print(json.dumps(prestate, indent=2))
        return 0

    target_dir.mkdir(parents=True, exist_ok=True)
    materialized = []
    try:
        for item in files:
            source = Path(item["source"])
            target = Path(item["target"])
            staging = target.with_name(f".{target.name}.{timestamp}.staging")
            if staging.exists():
                raise FileExistsError(f"Refusing stale staging file: {staging}")
            copy_file(source, staging)
            staged_sha = sha256(staging)
            if staged_sha != item["sourceSha256"]:
                raise ValueError(f"Staging checksum failed for {target.name}")
            os.replace(staging, target)
            final_sha = sha256(target)
            if final_sha != item["sourceSha256"]:
                raise ValueError(f"Final checksum failed for {target.name}")
            item["stagedSha256"] = staged_sha
            item["finalSha256"] = final_sha
            item["atomicMaterialization"] = "PASS"
            materialized.append(target)
    except Exception:
        for target in materialized:
            target.unlink(missing_ok=True)
        raise

    result = {
        **prestate,
        "atomicMaterializationGate": "PASS",
        "finalFilenamePreserved": "YES",
        "finalCanonicalPathPreserved": "YES",
        "rollbackToPreviousStateAvailable": "YES",
        "filesMaterializedCount": len(materialized),
    }
    (evidence_dir / "materialization-result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"MATERIALIZATION=FAIL error={error}", file=sys.stderr)
        raise
