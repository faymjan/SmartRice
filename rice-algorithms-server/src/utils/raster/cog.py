"""COG conversion and WebMercator tile rendering for AOI preview."""
from __future__ import annotations

import math
import os
from io import BytesIO

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.shutil import copy as rio_copy
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform as rio_transform
from rasterio.windows import from_bounds as rio_window_from_bounds

from config.satellite_config import PrescriptionError


def make_preview_rgb_u8(src: rasterio.io.DatasetReader, max_side: int = 1024) -> np.ndarray:
    h, w = int(src.height), int(src.width)
    if h <= 0 or w <= 0:
        raise PrescriptionError('AOI_IMAGE_SIZE_INVALID', '影像尺寸非法')
    scale = min(1.0, float(max_side) / float(max(h, w)))
    out_h = max(1, int(round(h * scale)))
    out_w = max(1, int(round(w * scale)))

    band_indices = [1]
    if src.count >= 3:
        band_indices = [1, 2, 3]
    arr = src.read(
        indexes=band_indices,
        out_shape=(len(band_indices), out_h, out_w),
        resampling=Resampling.bilinear,
    ).astype(np.float32, copy=False)

    nodata = src.nodata
    if nodata is not None:
        arr = np.where(arr == float(nodata), np.nan, arr)

    if arr.shape[0] == 1:
        arr = np.repeat(arr, 3, axis=0)

    rgb = np.zeros_like(arr, dtype=np.uint8)
    for c in range(3):
        ch = arr[c]
        vals = ch[np.isfinite(ch)]
        if vals.size <= 0:
            continue
        lo = float(np.nanpercentile(vals, 2))
        hi = float(np.nanpercentile(vals, 98))
        if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
            lo = float(np.nanmin(vals))
            hi = float(np.nanmax(vals))
        if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
            continue
        scaled = np.clip((ch - lo) / (hi - lo + 1e-8) * 255.0, 0.0, 255.0)
        rgb[c] = np.nan_to_num(scaled, nan=0.0).astype(np.uint8, copy=False)
    return np.transpose(rgb, (1, 2, 0))


def save_as_cog(src_path: str, cog_path: str) -> None:
    os.makedirs(os.path.dirname(cog_path), exist_ok=True)
    with rasterio.Env(GDAL_TIFF_INTERNAL_MASK=True):
        rio_copy(
            src_path,
            cog_path,
            driver='COG',
            overview_resampling='average',
            blocksize=512,
            compress='DEFLATE',
            bigtiff='IF_SAFER',
        )


def tile_bounds_3857(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    origin_shift = 20037508.342789244
    n = 2 ** int(z)
    tile_span = (2.0 * origin_shift) / float(n)
    minx = -origin_shift + float(x) * tile_span
    maxx = minx + tile_span
    maxy = origin_shift - float(y) * tile_span
    miny = maxy - tile_span
    return minx, miny, maxx, maxy


def render_cog_tile_png(cog_path: str, z: int, x: int, y: int, tile_size: int = 256) -> bytes:
    if z < 0 or x < 0 or y < 0 or x >= (2 ** z) or y >= (2 ** z):
        raise PrescriptionError('AOI_TILE_XYZ_INVALID', 'XYZ tile coordinate out of range')

    minx, miny, maxx, maxy = tile_bounds_3857(z, x, y)

    from PIL import Image

    def _empty_png() -> bytes:
        buf = BytesIO()
        Image.new('RGBA', (tile_size, tile_size), (0, 0, 0, 0)).save(buf, format='PNG')
        return buf.getvalue()

    with rasterio.open(cog_path) as src:
        with WarpedVRT(src, crs='EPSG:3857', resampling=Resampling.bilinear) as vrt:
            left = max(minx, float(vrt.bounds.left))
            right = min(maxx, float(vrt.bounds.right))
            bottom = max(miny, float(vrt.bounds.bottom))
            top = min(maxy, float(vrt.bounds.top))
            if left >= right or bottom >= top:
                return _empty_png()

            win = rio_window_from_bounds(minx, miny, maxx, maxy, transform=vrt.transform)
            if win.width <= 0 or win.height <= 0:
                return _empty_png()

            band_indices = [1, 2, 3] if vrt.count >= 3 else [1]
            arr = vrt.read(
                indexes=band_indices,
                window=win,
                out_shape=(len(band_indices), tile_size, tile_size),
                resampling=Resampling.bilinear,
            ).astype(np.float32, copy=False)

            nodata = vrt.nodata
            if nodata is not None:
                arr = np.where(arr == float(nodata), np.nan, arr)

            if arr.shape[0] == 1:
                arr = np.repeat(arr, 3, axis=0)

            rgb = np.zeros((tile_size, tile_size, 3), dtype=np.uint8)
            for c in range(3):
                ch = arr[c]
                vals = ch[np.isfinite(ch)]
                if vals.size <= 0:
                    continue
                lo = float(np.nanpercentile(vals, 2))
                hi = float(np.nanpercentile(vals, 98))
                if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
                    lo = float(np.nanmin(vals))
                    hi = float(np.nanmax(vals))
                if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
                    continue
                scaled = np.clip((ch - lo) / (hi - lo + 1e-8) * 255.0, 0.0, 255.0)
                rgb[:, :, c] = np.nan_to_num(scaled, nan=0.0).astype(np.uint8, copy=False)

            buf = BytesIO()
            Image.fromarray(rgb).save(buf, format='PNG')
            return buf.getvalue()


def estimate_preview_zoom_range(bounds_wgs84: list[list[float]], width: int, height: int) -> tuple[int, int]:
    try:
        south, west = bounds_wgs84[0]
        north, east = bounds_wgs84[1]
        lon_span = abs(float(east) - float(west))
        lat_mid = (float(north) + float(south)) * 0.5
        lat_rad = math.radians(max(-85.0, min(85.0, lat_mid)))
        meters_per_deg_lon = 111320.0 * max(0.2, math.cos(lat_rad))
        span_m = max(1.0, lon_span * meters_per_deg_lon)
        px_m = span_m / float(max(1, width))
        z = int(round(math.log2(156543.03392804097 / max(1e-6, px_m))))
        max_zoom = max(10, min(22, z))
        min_zoom = max(0, min(12, max_zoom - 6))
        return min_zoom, max_zoom
    except Exception:
        return 0, 18


def bounds_to_wgs84(bounds, crs) -> list[list[float]]:
    left, bottom, right, top = float(bounds.left), float(bounds.bottom), float(bounds.right), float(bounds.top)
    if not crs:
        return [[bottom, left], [top, right]]
    xs, ys = rio_transform(crs, CRS.from_epsg(4326), [left, left, right, right], [bottom, top, bottom, top])
    west, east = float(min(xs)), float(max(xs))
    south, north = float(min(ys)), float(max(ys))
    return [[south, west], [north, east]]
