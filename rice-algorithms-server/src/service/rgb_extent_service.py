"""探测 GeoTIFF 空间范围（WGS84 latLonBbox），供 Java 上传后 / 详情补齐调用。

优先 GDAL /vsis3 只读元数据；失败再整文件下载到临时目录。
"""
from __future__ import annotations

import os
import tempfile
from typing import Any
from urllib.parse import urlparse

import rasterio
from rasterio.crs import CRS
from rasterio.warp import transform_bounds

from client.s3_object_client import download_object_to_file, resolve_rust_fs_settings
from common.logging_utils import get_logger

logger = get_logger("rgb_extent_service")

LONLAT_EPSG = {4326, 4269, 4490, 4610, 4214}


def _looks_like_lonlat(west: float, south: float, east: float, north: float) -> bool:
    return (
        abs(west) <= 180
        and abs(east) <= 180
        and abs(south) <= 90
        and abs(north) <= 90
        and east > west
        and north > south
    )


def _resolve_epsg(crs: CRS | None) -> int | None:
    if crs is None:
        return None
    try:
        epsg = crs.to_epsg()
        if epsg is not None:
            return int(epsg)
    except Exception:
        pass
    return None


def _bbox_from_dataset(src: rasterio.io.DatasetReader) -> dict[str, Any]:
    left, bottom, right, top = (float(v) for v in src.bounds)
    source_epsg = _resolve_epsg(src.crs)
    west, south, east, north = left, bottom, right, top
    out_epsg = source_epsg

    if src.crs is not None:
        try:
            if source_epsg not in LONLAT_EPSG:
                west, south, east, north = transform_bounds(
                    src.crs,
                    CRS.from_epsg(4326),
                    left,
                    bottom,
                    right,
                    top,
                    densify_pts=21,
                )
                out_epsg = 4326
            elif not _looks_like_lonlat(west, south, east, north):
                # 标注为经纬度但数值像投影米制：仍尝试按源 CRS 转 4326 会失败；直接报错更清晰
                raise ValueError(
                    f"影像 CRS 声称 EPSG:{source_epsg}，但 bounds 不像经纬度: "
                    f"({west},{south},{east},{north})"
                )
            else:
                out_epsg = source_epsg or 4326
        except Exception as exc:
            if source_epsg in LONLAT_EPSG and _looks_like_lonlat(west, south, east, north):
                out_epsg = source_epsg
            else:
                raise ValueError(f"无法将影像范围转换到 WGS84: {exc}") from exc
    elif not _looks_like_lonlat(west, south, east, north):
        raise ValueError("影像缺少 CRS，且 bounds 不像经纬度，无法定位")

    if not _looks_like_lonlat(west, south, east, north):
        raise ValueError(f"转换后的范围非法: ({west},{south},{east},{north})")

    lat_lon_bbox = [float(west), float(south), float(east), float(north)]
    return {
        "latLonBbox": lat_lon_bbox,
        "lat_lon_bbox": lat_lon_bbox,
        "epsg": int(out_epsg) if out_epsg is not None else 4326,
        "sourceEpsg": source_epsg,
        "width": int(src.width),
        "height": int(src.height),
        "crsWkt": src.crs.to_wkt() if src.crs else None,
    }


def probe_extent_from_path(local_path: str) -> dict[str, Any]:
    path = str(local_path or "").strip()
    if not path or not os.path.isfile(path):
        raise FileNotFoundError(f"本地 GeoTIFF 不存在: {path}")
    with rasterio.open(path) as src:
        data = _bbox_from_dataset(src)
    data["source"] = "local"
    data["path"] = path
    return data


def _vsis3_env(bucket: str) -> dict[str, str]:
    cfg = resolve_rust_fs_settings()
    endpoint = (cfg.endpoint or "").strip()
    parsed = urlparse(endpoint if "://" in endpoint else f"http://{endpoint}")
    netloc = parsed.netloc or parsed.path
    https = "YES" if (parsed.scheme or "").lower() == "https" else "NO"
    return {
        "AWS_ACCESS_KEY_ID": (cfg.access_key or "").strip(),
        "AWS_SECRET_ACCESS_KEY": (cfg.secret_key or "").strip(),
        "AWS_S3_ENDPOINT": netloc,
        "AWS_HTTPS": https,
        "AWS_VIRTUAL_HOSTING": "FALSE",
        "AWS_REGION": (cfg.region or "us-east-1").strip() or "us-east-1",
        "CPL_VSIL_CURL_USE_HEAD": "NO",
        "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    }


def probe_extent_from_object_key(
    *,
    object_key: str,
    bucket: str | None = None,
) -> dict[str, Any]:
    key = str(object_key or "").strip().lstrip("/")
    if not key:
        raise ValueError("object_key 为空")

    cfg = resolve_rust_fs_settings()
    resolved_bucket = str(bucket or "").strip() or (cfg.bucket_name or "").strip()
    if not resolved_bucket:
        raise RuntimeError("未配置对象存储 bucket")

    # 1) 优先 /vsis3 只读头
    vsi_path = f"/vsis3/{resolved_bucket}/{key}"
    try:
        with rasterio.Env(**_vsis3_env(resolved_bucket)):
            with rasterio.open(vsi_path) as src:
                data = _bbox_from_dataset(src)
        data["source"] = "vsis3"
        data["objectKey"] = key
        data["bucket"] = resolved_bucket
        logger.info(
            "rgb extent via vsis3 key=%s bbox=%s",
            key,
            data.get("latLonBbox"),
        )
        return data
    except Exception as vsis3_exc:
        logger.warning(
            "rgb extent vsis3 failed key=%s (%s); fallback download",
            key,
            vsis3_exc,
        )

    # 2) 回退：整文件下载到临时目录
    suffix = ".tif"
    lower = key.lower()
    if lower.endswith(".tiff"):
        suffix = ".tiff"
    elif lower.endswith(".tif"):
        suffix = ".tif"
    fd, tmp_path = tempfile.mkstemp(prefix="rgb-extent-", suffix=suffix)
    os.close(fd)
    try:
        download_object_to_file(object_key=key, dest_path=tmp_path, bucket=resolved_bucket)
        data = probe_extent_from_path(tmp_path)
        data["source"] = "download"
        data["objectKey"] = key
        data["bucket"] = resolved_bucket
        data.pop("path", None)
        return data
    finally:
        try:
            if os.path.isfile(tmp_path):
                os.remove(tmp_path)
        except OSError:
            pass


def probe_geotiff_extent(
    *,
    object_key: str | None = None,
    bucket: str | None = None,
    local_path: str | None = None,
) -> dict[str, Any]:
    """按 object_key 或 local_path 探测范围；返回 latLonBbox=[west,south,east,north]。"""
    path = str(local_path or "").strip()
    if path:
        return probe_extent_from_path(path)
    key = str(object_key or "").strip()
    if key:
        return probe_extent_from_object_key(object_key=key, bucket=bucket)
    raise ValueError("请提供 object_key 或 local_path")
