"""STAC performance helpers: cache tiers, AOI gates, adaptive overview, early-stop."""
from __future__ import annotations

import copy
import json
import math
import os
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Optional

from pyproj import Geod

from config.satellite_config import get_tmp_root, PrescriptionError, load_satellite_runtime_settings

_geod = Geod(ellps='WGS84')
_SENTINEL2_GSD_M = 10.0

_cache_lock = threading.Lock()
_memory_cache: dict[str, dict[str, Any]] = {}


def get_stac_api_url() -> str:
    return load_satellite_runtime_settings().stac_api_url


def get_stac_api_urls() -> list[str]:
    """返回逗号分隔的多 STAC 来源列表（去空去重），至少回落到 Element84 Earth Search。

    STAC_API_URL 支持逗号分隔多个来源，例如：
      "https://earth-search.aws.element84.com/v1,https://planetarycomputer.microsoft.com/api/stac/v1"
    检索时依次尝试多个来源，合并候选场景，提升影像来源冗余与可查日期覆盖。
    """
    raw = load_satellite_runtime_settings().stac_api_url or ''
    urls: list[str] = []
    for part in raw.split(','):
        u = part.strip()
        if u and u not in urls:
            urls.append(u)
    if not urls:
        urls = ['https://earth-search.aws.element84.com/v1']
    return urls


def compute_stac_cache_key(
    pure_geom_dict: dict,
    date_start: str,
    date_end: str,
    max_cloud_cover: int,
    crop_type: str,
    dat: int,
) -> str:
    import hashlib

    raw = json.dumps(
        {
            'aoi': pure_geom_dict,
            'ds': date_start,
            'de': date_end,
            'cloud': int(max_cloud_cover),
            'crop': str(crop_type),
            'dat': int(dat),
        },
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def estimate_bbox_read_pixels(bounds: tuple[float, float, float, float], gsd_m: float = _SENTINEL2_GSD_M) -> int:
    minx, miny, maxx, maxy = bounds
    mid_lat = (miny + maxy) / 2.0
    width_m = abs(maxx - minx) * 111320.0 * max(0.5, abs(math.cos(math.radians(mid_lat))))
    height_m = abs(maxy - miny) * 110540.0
    w_px = max(1, int(width_m / max(gsd_m, 1.0)))
    h_px = max(1, int(height_m / max(gsd_m, 1.0)))
    return w_px * h_px


def estimate_aoi_area_ha(aoi_geom: Any) -> float:
    area_m2, _ = _geod.geometry_area_perimeter(aoi_geom)
    return abs(float(area_m2)) / 10000.0


def pick_overview_level(est_read_pixels: int) -> int:
    px = max(1, int(est_read_pixels))
    if px < 500_000:
        return 0
    if px < 1_500_000:
        return 1
    if px < 4_000_000:
        return 2
    return 3


def configured_candidate_limit() -> int:
    return load_satellite_runtime_settings().stac_candidate_limit


def resolve_candidate_limit(est_read_pixels: int) -> int:
    configured = configured_candidate_limit()
    px = max(1, int(est_read_pixels))
    if px > 1_000_000:
        return 1
    if px > 500_000:
        return min(2, configured)
    return configured


def predict_stac_duration_sec(est_read_pixels: int, candidate_limit: int) -> int:
    """Rough wall-time estimate for UI hints (not a hard timeout)."""
    px = max(1, int(est_read_pixels))
    per_scene = 25.0 + (px / 25_000.0)
    per_scene = min(per_scene, 120.0)
    return int(min(600, per_scene * max(1, int(candidate_limit))))


def validate_aoi_for_stac(aoi_geom: Any, bounds: tuple[float, float, float, float]) -> dict[str, Any]:
    settings = load_satellite_runtime_settings()
    est_px = estimate_bbox_read_pixels(bounds)
    max_px = settings.stac_max_read_pixels
    if est_px > max_px:
        raise PrescriptionError(
            'AOI_TOO_LARGE',
            f'AOI 范围过大（预估读取约 {est_px:,} 像素），请缩小地块或降低范围后再试。',
        )

    area_ha = estimate_aoi_area_ha(aoi_geom)
    max_ha = float(settings.stac_max_aoi_ha)
    if area_ha > max_ha:
        raise PrescriptionError(
            'AOI_TOO_LARGE',
            f'AOI 面积约 {area_ha:.1f} 公顷，超过上限 {max_ha:.0f} 公顷，请缩小范围。',
        )

    candidate_limit = resolve_candidate_limit(est_px)
    overview_level = pick_overview_level(est_px)
    return {
        'est_read_pixels': int(est_px),
        'est_area_ha': round(area_ha, 2),
        'candidate_limit': int(candidate_limit),
        'overview_level': int(overview_level),
        'predicted_duration_sec': predict_stac_duration_sec(est_px, candidate_limit),
    }


def preflight_stac_aoi(geojson_aoi: dict) -> dict[str, Any]:
    from shapely.geometry import shape

    from algorithm.satellite.rx_engine import get_pure_geometry

    pure_geom = get_pure_geometry(geojson_aoi)
    aoi_geom = shape(pure_geom)
    if aoi_geom.is_empty:
        raise PrescriptionError('AOI_GEOMETRY_EMPTY', 'AOI geometry is empty.')
    return validate_aoi_for_stac(aoi_geom, tuple(aoi_geom.bounds))


def should_early_stop_candidate_loop(execution_state: str, preferred_scene_id: str | None, current_item_id: str) -> bool:
    if not load_satellite_runtime_settings().stac_early_stop_on_ready:
        return False
    if str(execution_state) != 'quantitative_ready':
        return False
    pref = str(preferred_scene_id or '').strip()
    if not pref:
        return True
    return pref == str(current_item_id)


def _cache_ttl_sec() -> int:
    return load_satellite_runtime_settings().stac_cache_ttl_sec


def _cache_max_entries() -> int:
    return load_satellite_runtime_settings().stac_cache_max_entries


def _disk_cache_enabled() -> bool:
    return load_satellite_runtime_settings().stac_disk_cache_enabled


def _disk_cache_root() -> Path:
    custom = str(os.environ.get('STAC_CACHE_DIR', '') or '').strip()
    if custom:
        root = Path(custom)
    else:
        root = get_tmp_root() / 'stac_cache'
    root.mkdir(parents=True, exist_ok=True)
    return root


def _disk_entry_dir(cache_key: str) -> Path:
    return _disk_cache_root() / cache_key[:16]


def _is_fresh(entry: dict[str, Any]) -> bool:
    saved_at = float(entry.get('saved_at') or 0.0)
    if saved_at <= 0:
        return False
    return (time.time() - saved_at) <= _cache_ttl_sec()


def _evict_memory_if_needed() -> None:
    max_entries = _cache_max_entries()
    if len(_memory_cache) <= max_entries:
        return
    stale_keys = [k for k, v in _memory_cache.items() if not _is_fresh(v)]
    for key in stale_keys:
        _memory_cache.pop(key, None)
    if len(_memory_cache) <= max_entries:
        return
    ranked = sorted(_memory_cache.items(), key=lambda kv: float(kv[1].get('saved_at') or 0.0))
    for key, _ in ranked[: max(0, len(_memory_cache) - max_entries)]:
        _memory_cache.pop(key, None)


def lookup_stac_cache(cache_key: str) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    with _cache_lock:
        mem = _memory_cache.get(cache_key)
        if mem and _is_fresh(mem):
            result = mem.get('result')
            tif = str((result or {}).get('local_tif_path') or '')
            if result and os.path.isfile(tif):
                return copy.deepcopy(result), 'memory'
            _memory_cache.pop(cache_key, None)

    if not _disk_cache_enabled():
        return None, None

    entry_dir = _disk_entry_dir(cache_key)
    meta_path = entry_dir / 'meta.json'
    tif_path = entry_dir / 'merged.tif'
    if not meta_path.is_file() or not tif_path.is_file():
        return None, None
    try:
        meta = json.loads(meta_path.read_text(encoding='utf-8'))
    except Exception:
        return None, None
    if not _is_fresh(meta):
        return None, None
    result = meta.get('result')
    if not isinstance(result, dict):
        return None, None
    result = copy.deepcopy(result)
    result['local_tif_path'] = str(tif_path)
    with _cache_lock:
        _memory_cache[cache_key] = {'saved_at': float(meta.get('saved_at') or time.time()), 'result': copy.deepcopy(result)}
        _evict_memory_if_needed()
    return result, 'disk'


def store_stac_cache(cache_key: str, result: dict[str, Any]) -> None:
    tif_path = str(result.get('local_tif_path') or '')
    if not tif_path or not os.path.isfile(tif_path):
        return
    saved_at = time.time()
    stored = copy.deepcopy(result)
    with _cache_lock:
        _memory_cache[cache_key] = {'saved_at': saved_at, 'result': copy.deepcopy(stored)}
        _evict_memory_if_needed()

    if not _disk_cache_enabled():
        return

    entry_dir = _disk_entry_dir(cache_key)
    entry_dir.mkdir(parents=True, exist_ok=True)
    dest_tif = entry_dir / 'merged.tif'
    try:
        if os.path.realpath(tif_path) != os.path.realpath(dest_tif):
            shutil.copy2(tif_path, dest_tif)
        meta = {
            'saved_at': saved_at,
            'cache_key': cache_key,
            'result': {**stored, 'local_tif_path': str(dest_tif)},
        }
        (entry_dir / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False), encoding='utf-8')
    except Exception:
        return
