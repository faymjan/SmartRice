"""Pin GDAL/PROJ data dirs to Python wheel bundles.

Windows 上若安装了 PostgreSQL + PostGIS，系统或安装程序常把 ``PROJ_LIB``
指到 PostGIS 自带的旧 ``proj.db``（layout minor=2）。rasterio / pyproj 需要
layout minor >= 6，会在 ``CRS.from_epsg`` 等调用时失败。

在**任何** rasterio / geopandas 导入前调用 ``ensure_gdal_proj_env()``。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_CONFIGURED = False

_STALE_MARKERS = (
    "/postgis",
    "\\postgis",
    "/postgresql/",
    "\\postgresql\\",
    "/contrib/postgis",
    "\\contrib\\postgis",
)


def _site_package_roots() -> list[Path]:
    roots: list[Path] = []
    for entry in sys.path:
        if not entry:
            continue
        norm = entry.replace("\\", "/").lower()
        if "site-packages" in norm:
            roots.append(Path(entry))
    return roots


def _pyproj_data_dir() -> Path | None:
    try:
        import pyproj

        share_proj = Path(pyproj.__file__).resolve().parent / "proj_dir" / "share" / "proj"
        if (share_proj / "proj.db").is_file():
            return share_proj
    except Exception:
        pass
    return None


def _rasterio_proj_data_dir() -> Path | None:
    for root in _site_package_roots():
        candidate = root / "rasterio" / "proj_data"
        if (candidate / "proj.db").is_file():
            return candidate
    return None


def _rasterio_gdal_data_dir() -> Path | None:
    for root in _site_package_roots():
        candidate = root / "rasterio" / "gdal_data"
        if candidate.is_dir():
            return candidate
    return None


def _looks_stale(path: str) -> bool:
    lowered = path.replace("\\", "/").lower()
    return any(marker in lowered for marker in _STALE_MARKERS)


def ensure_gdal_proj_env(*, force: bool = False) -> None:
    """将 PROJ/GDAL 数据目录固定到 venv 内 wheel 自带路径（幂等）。"""
    global _CONFIGURED
    if _CONFIGURED and not force:
        return

    proj_dir = _rasterio_proj_data_dir() or _pyproj_data_dir()
    if proj_dir is not None:
        proj_s = str(proj_dir)
        current_proj = os.environ.get("PROJ_LIB") or os.environ.get("PROJ_DATA") or ""
        if force or not current_proj or _looks_stale(current_proj):
            os.environ["PROJ_LIB"] = proj_s
            os.environ["PROJ_DATA"] = proj_s

    gdal_dir = _rasterio_gdal_data_dir()
    if gdal_dir is not None:
        gdal_s = str(gdal_dir)
        current_gdal = os.environ.get("GDAL_DATA") or ""
        if force or not current_gdal or _looks_stale(current_gdal):
            os.environ["GDAL_DATA"] = gdal_s

    _CONFIGURED = True
