"""Smart Rice adapter-side deterministic spatial service-area mask.

This module is infrastructure, not scientific logic.  It runs after the
canonical algorithm has produced a prescription raster and before any WMS,
preview, artifact, or success event is registered.  Missing/invalid scope
metadata fails closed.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any


class FarmScopePostprocessError(RuntimeError):
    """Compatibility name; errors now describe service-area eligibility."""
    pass


def _scope(params: dict[str, Any] | None) -> dict[str, Any]:
    raw = (params or {}).get("_service_area_scope")
    if not isinstance(raw, dict):
        raise FarmScopePostprocessError("SERVICE_AREA_SCOPE_METADATA_REQUIRED")
    service_area_code = str(raw.get("serviceAreaCode") or "").strip()
    boundary = raw.get("boundaryGeojson")
    boundary_hash = str(raw.get("boundaryHash") or "").strip()
    if not service_area_code or not isinstance(boundary, dict) or not boundary_hash:
        raise FarmScopePostprocessError("SERVICE_AREA_SCOPE_METADATA_INVALID")
    if boundary.get("type") not in {"Polygon", "MultiPolygon"}:
        raise FarmScopePostprocessError("SERVICE_AREA_BOUNDARY_GEOMETRY_INVALID")
    return raw


def canonical_params(params: dict[str, Any] | None) -> dict[str, Any]:
    """Return scientific params without Smart Rice authorization metadata."""
    return {k: v for k, v in dict(params or {}).items()
            if k not in {"_farm_scope", "_service_area_scope"}}


def mask_prescription_raster(
    raster_path: str | os.PathLike[str] | None,
    params: dict[str, Any] | None,
) -> dict[str, Any]:
    scope = _scope(params)
    if not raster_path:
        raise FarmScopePostprocessError("PRESCRIPTION_RASTER_REQUIRED")
    source = Path(raster_path).resolve()
    if not source.is_file() or source.stat().st_size <= 0:
        raise FarmScopePostprocessError("PRESCRIPTION_RASTER_MISSING")
    if not shutil.which("gdalwarp") or not shutil.which("gdalinfo"):
        raise FarmScopePostprocessError("GDAL_REQUIRED_FOR_SERVICE_AREA_MASK")

    boundary = scope["boundaryGeojson"]
    # A service area can be much larger than this flight's raster. GDAL's
    # crop_to_cutline expands to the entire cutline, producing billions of
    # empty pixels. Limit output to the intersection on the original grid;
    # the cutline still masks every pixel outside the authorized area.
    import rasterio
    from rasterio.features import geometry_window
    from rasterio.warp import transform_geom
    from rasterio.windows import bounds as window_bounds

    try:
        with rasterio.open(source) as dataset:
            if not dataset.crs or dataset.transform.b or dataset.transform.d:
                raise FarmScopePostprocessError("SERVICE_AREA_SOURCE_GRID_UNSUPPORTED")
            native_boundary = transform_geom("EPSG:4326", dataset.crs, boundary)
            window = geometry_window(dataset, [native_boundary])
            extent = window_bounds(window, dataset.transform)
            output_size = (int(window.width), int(window.height))
    except FarmScopePostprocessError:
        raise
    except Exception as exc:
        raise FarmScopePostprocessError("SERVICE_AREA_SOURCE_INTERSECTION_INVALID") from exc
    work_dir = source.parent
    with tempfile.TemporaryDirectory(prefix="service-area-mask-", dir=str(work_dir)) as tmp:
        tmp_dir = Path(tmp)
        cutline = tmp_dir / "service-area-boundary.geojson"
        masked = tmp_dir / source.name
        cutline.write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {"type": "Feature", "properties": {}, "geometry": boundary}
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        _run(
            "gdalwarp",
            "-overwrite",
            "-cutline",
            str(cutline),
            "-te",
            *(str(value) for value in extent),
            "-ts",
            *(str(value) for value in output_size),
            "-r",
            "near",
            "-dstnodata",
            "0",
            "-co",
            "TILED=YES",
            "-co",
            "COMPRESS=DEFLATE",
            str(source),
            str(masked),
        )
        info = json.loads(_run("gdalinfo", "-json", str(masked)))
        if not masked.is_file() or masked.stat().st_size <= 0:
            raise FarmScopePostprocessError("SERVICE_AREA_MASK_OUTPUT_MISSING")
        if not info.get("wgs84Extent") or not info.get("bands"):
            raise FarmScopePostprocessError("SERVICE_AREA_MASK_OUTPUT_UNVERIFIED")
        os.replace(masked, source)

    return {
        "serviceAreaCode": str(scope["serviceAreaCode"]),
        "boundaryVersion": scope.get("boundaryVersion"),
        "boundaryHash": str(scope["boundaryHash"]),
        "effectiveDataPolicy": "GDAL_CUTLINE_OUTSIDE_NODATA",
        "raster": str(source),
    }


def _run(*command: str) -> str:
    completed = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        timeout=180,
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise FarmScopePostprocessError(
            f"SERVICE_AREA_MASK_COMMAND_FAILED:{command[0]}:{detail[:300]}"
        )
    return completed.stdout
