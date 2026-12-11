import json
import os
import re
import threading
import time
import zipfile
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Dict

import numpy as np
import rasterio
import rasterio.mask
from pyproj import Geod
from rasterio.crs import CRS
from rasterio.transform import array_bounds
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_geom
from shapely.geometry import shape as shp_shape

from algorithm.satellite.domain.processing import generate_nfoa_prescription
from algorithm.satellite.domain.crops import resolve_crop_runtime_context
from algorithm.satellite.infra.stac_perf import (
    compute_stac_cache_key,
    get_stac_api_url,
    get_stac_api_urls,
    lookup_stac_cache,
    should_early_stop_candidate_loop,
    store_stac_cache,
    validate_aoi_for_stac,
)
from common.logging_utils import get_logger
from config.agronomy_config import get_agronomy_config_snapshot, normalize_crop_type
from config.satellite_config import APP_LOGGER_NAMESPACE, PrescriptionError, KG_HA_TO_KG_MU, KG_MU_TO_KG_HA, M2_PER_MU
from utils.file_utils import preview_export_geotiff, save_prj, save_tfw

STAC_API_URL = get_stac_api_url()
COLLECTION_ID = 'sentinel-2-l2a'

DEFAULT_FERTILIZER_N_PERCENT = {
    'urea': 46.0,
    'ammonium_sulfate': 21.0,
    'mono_ammonium_phosphate': 11.0,
}

logger = get_logger(f"{APP_LOGGER_NAMESPACE}.rx_service")


def _storage_backend() -> str:
    backend = str(os.environ.get('RX_STORAGE_BACKEND', 'local') or 'local').strip().lower()
    return backend if backend in ('local', 's3') else 'local'


def _bool_env(name: str, default: bool) -> bool:
    raw = str(os.environ.get(name, '1' if default else '0') or '').strip().lower()
    if raw in ('1', 'true', 'yes', 'on'):
        return True
    if raw in ('0', 'false', 'no', 'off'):
        return False
    return bool(default)


def _s3_client():
    try:
        import boto3  # type: ignore
    except Exception as e:  # pragma: no cover
        raise RuntimeError('S3 backend requires boto3. Please install boto3 first.') from e

    kwargs: dict[str, Any] = {}
    endpoint = str(os.environ.get('RX_S3_ENDPOINT', '') or '').strip()
    if endpoint:
        kwargs['endpoint_url'] = endpoint

    access_key = str(os.environ.get('RX_S3_ACCESS_KEY_ID', '') or '').strip()
    secret_key = str(os.environ.get('RX_S3_SECRET_ACCESS_KEY', '') or '').strip()
    if access_key and secret_key:
        kwargs['aws_access_key_id'] = access_key
        kwargs['aws_secret_access_key'] = secret_key

    region = str(os.environ.get('RX_S3_REGION', '') or '').strip()
    if region:
        kwargs['region_name'] = region
    return boto3.client('s3', **kwargs)


def _build_object_key(local_path: str, *, prefix: str = '') -> str:
    name = Path(local_path).name
    date_prefix = datetime.now(UTC).strftime('%Y/%m/%d')
    head = prefix.strip('/').strip()
    if head:
        return f'{head}/{date_prefix}/{name}'
    return f'rx/{date_prefix}/{name}'


def publish_outputs(paths: dict[str, str | None]) -> dict[str, Any]:
    backend = _storage_backend()
    cleanup_local = _bool_env('RX_STORAGE_CLEANUP_LOCAL_AFTER_UPLOAD', False)
    outputs: dict[str, Any] = {
        'backend': backend,
        'cleanup_local': bool(cleanup_local),
        'urls': {},
    }

    existing_paths = {
        k: str(v)
        for k, v in (paths or {}).items()
        if v and os.path.isfile(str(v))
    }
    if not existing_paths:
        return outputs

    if backend == 'local':
        return outputs

    bucket = str(os.environ.get('RX_S3_BUCKET', '') or '').strip()
    if not bucket:
        raise RuntimeError('RX_S3_BUCKET is required when RX_STORAGE_BACKEND=s3.')

    prefix = str(os.environ.get('RX_S3_KEY_PREFIX', 'rx') or 'rx')
    expires = int(float(os.environ.get('RX_S3_SIGNED_URL_EXPIRES_SEC', '3600') or '3600'))
    expires = max(60, expires)

    client = _s3_client()
    for key, local_path in existing_paths.items():
        object_key = _build_object_key(local_path, prefix=prefix)
        content_type = 'application/octet-stream'
        suffix = Path(local_path).suffix.lower()
        if suffix == '.zip':
            content_type = 'application/zip'
        elif suffix in ('.tif', '.tiff'):
            content_type = 'image/tiff'

        client.upload_file(
            local_path,
            bucket,
            object_key,
            ExtraArgs={'ContentType': content_type},
        )
        signed_url = client.generate_presigned_url(
            ClientMethod='get_object',
            Params={'Bucket': bucket, 'Key': object_key},
            ExpiresIn=expires,
        )
        outputs['urls'][f'{key}_url'] = signed_url

        if cleanup_local:
            try:
                os.remove(local_path)
            except Exception:
                pass
    return outputs


def _resolve_pixel_limit_guard() -> dict[str, int | str]:
    raw_limit = str(os.environ.get('RX_MAX_PIXELS', '20000000')).strip()
    try:
        max_pixels = int(float(raw_limit))
    except Exception:
        max_pixels = 20_000_000
    max_pixels = max(1, max_pixels)

    strategy = str(os.environ.get('RX_PIXEL_LIMIT_STRATEGY', 'warn')).strip().lower()
    if strategy not in ('warn', 'error', 'ignore'):
        strategy = 'warn'
    return {'max_pixels': max_pixels, 'strategy': strategy}


def _resolve_scene_policy(crop_type: str, dat: int, agronomy_snapshot: dict | None = None) -> dict[str, Any]:
    ctx = resolve_crop_runtime_context(dat=max(0, int(dat)), crop_type=normalize_crop_type(crop_type), agronomy_snapshot=agronomy_snapshot)
    policy = dict((ctx.get('crop_algo_cfg') or {}).get('scene_policy') or {})
    segments = list(policy.pop('stage_segments', []) or [])
    dat_safe = max(0, int(dat))
    for item in segments:
        seg = dict(item or {})
        try:
            dmin = int(seg.get('dat_min', 0))
            dmax = int(seg.get('dat_max', 10_000))
        except Exception:
            continue
        if dmin <= dat_safe < dmax:
            merged = dict(policy)
            merged.update(seg)
            merged['segment'] = {'dat_min': int(dmin), 'dat_max': int(dmax)}
            return merged
    return dict(policy)


def _extract_quality_metrics(quality_decision: dict | None) -> dict[str, float | int | None | bool]:
    decision = dict(quality_decision or {})
    field_cloud_mask = dict(decision.get('field_cloud_mask') or {}) if isinstance(decision.get('field_cloud_mask'), dict) else {}

    def _as_float(v: Any) -> float | None:
        try:
            fv = float(v)
            return fv if np.isfinite(fv) else None
        except Exception:
            return None

    cloud_ratio = _as_float(field_cloud_mask.get('cloud_ratio'))
    shadow_ratio = _as_float(field_cloud_mask.get('shadow_ratio'))
    cirrus_ratio = _as_float(field_cloud_mask.get('cirrus_ratio'))
    snow_ratio = _as_float(field_cloud_mask.get('snow_ratio'))
    masked_ratio = _as_float(field_cloud_mask.get('masked_ratio'))
    quality_valid_ratio = _as_float(field_cloud_mask.get('quality_valid_ratio'))
    scene_cloud_cover = _as_float(decision.get('scene_cloud_cover'))

    return {
        'scl_enabled': bool(field_cloud_mask.get('enabled', False)),
        'cloud_ratio': cloud_ratio,
        'shadow_ratio': shadow_ratio,
        'cirrus_ratio': cirrus_ratio,
        'snow_ratio': snow_ratio,
        'masked_ratio': masked_ratio,
        'quality_valid_ratio': quality_valid_ratio,
        'total_pixels': int(field_cloud_mask.get('total_pixels') or 0),
        'scene_cloud_cover': scene_cloud_cover,
    }


def _parse_ymd(date_text: str, fallback: datetime | None = None) -> datetime:
    text = str(date_text or '').strip()
    for fmt in ('%Y-%m-%d', '%Y-%m-%d %H:%M:%S'):
        try:
            return datetime.strptime(text, fmt)
        except Exception:
            continue
    if fallback is not None:
        return fallback
    return datetime.now(UTC).replace(tzinfo=None)


def _item_datetime(item) -> datetime | None:
    try:
        if item.datetime:
            return item.datetime.replace(tzinfo=None)
    except Exception:
        pass
    return None


def _has_required_rx_assets(item) -> bool:
    keys = set(getattr(item, 'assets', {}).keys())
    # 兼容多来源 asset key 命名：Element84 用 red/nir，Planetary Computer 用 B04/B08。
    has_nir = 'nir' in keys or 'B08' in keys
    has_red = 'red' in keys or 'B04' in keys
    if not (has_nir and has_red):
        return False
    return any(k in keys for k in ('rededge1', 'rededge', 'B05'))


def _collect_candidates(aoi_geom, time_range: str, cloud_limit: int) -> list:
    """从多个 STAC 来源检索 Sentinel-2 候选场景，按「tile@日期」去重合并（保序）。

    首个来源（默认 Element84）优先；后续来源仅补齐首个来源缺失的场景，
    从而在单来源故障或更新延迟时提供冗余与更广的日期覆盖。单个来源异常不阻断，
    记录 warning 后继续下一个来源。
    """
    try:
        from pystac_client import Client
    except Exception as e:
        raise PrescriptionError('STAC_DEPENDENCY_MISSING', 'STAC dependencies are not installed (pystac-client/shapely).') from e

    merged: dict[str, Any] = {}
    for url in get_stac_api_urls():
        try:
            catalog = Client.open(url)
            search = catalog.search(
                collections=[COLLECTION_ID],
                bbox=aoi_geom.bounds,
                datetime=time_range,
                query={'eo:cloud_cover': {'lte': cloud_limit}},
            )
            for it in search.items():
                if not _has_required_rx_assets(it):
                    continue
                key = _scene_dedup_key(it)
                if key and key not in merged:
                    merged[key] = it
        except Exception as e:
            logger.warning('STAC 来源 %s 检索失败(%s)，跳过', url, e.__class__.__name__)
    return list(merged.values())


_TILE_RE = re.compile(r'[0-9]{2}[A-Z]{3}')


def _scene_dedup_key(item) -> str:
    """跨来源同一景影像去重键：tile@日期。不同来源 item id 命名不同、拍摄时刻字段精度也不同，
    故用「UTM tile + 拍摄日期」作为稳定键（Element84 与 Planetary Computer 可对齐）。"""
    sid = str(getattr(item, 'id', ''))
    m = _TILE_RE.search(sid)
    tile = m.group(0) if m else sid
    dt = getattr(item, 'datetime', None)
    day = dt.date().isoformat() if dt is not None else ''
    return f'{tile}@{day}'


def _rank_candidate_items(items: list, target_dt: datetime, limit: int = 5) -> list:
    def _score(it) -> tuple[float, float]:
        cloud = float((it.properties or {}).get('eo:cloud_cover', 100.0) or 100.0)
        shot = _item_datetime(it)
        age_days = 365.0 if shot is None else float(abs((target_dt.date() - shot.date()).days))
        band_bonus = 8.0 if _has_required_rx_assets(it) else -80.0
        # Higher is better: reward recency and low cloud, hard-penalize missing required bands.
        final = 100.0 - (cloud * 1.2) - (age_days * 1.7) + band_bonus
        timestamp = 0.0 if shot is None else shot.timestamp()
        return final, timestamp

    ranked = sorted(items, key=lambda it: _score(it), reverse=True)
    return ranked[: max(1, int(limit))]


def get_pure_geometry(geojson_dict: dict) -> dict:
    """万能扒皮器：无论前端传什么套娃，只提取纯净 Polygon/MultiPolygon。"""
    if not isinstance(geojson_dict, dict):
        raise PrescriptionError('AOI_GEOJSON_INVALID', 'AOI 必须是合法的 GeoJSON 对象。')

    geom_data: Any = geojson_dict
    if geom_data.get('type') == 'FeatureCollection':
        features = geom_data.get('features')
        if not isinstance(features, list) or len(features) == 0:
            raise PrescriptionError('AOI_FEATURE_COLLECTION_EMPTY', 'AOI FeatureCollection 为空，请先在地图上框选地块。')
        first_feature = features[0]
        if not isinstance(first_feature, dict):
            raise PrescriptionError('AOI_FEATURE_INVALID', 'AOI FeatureCollection 首要素格式非法。')
        geom_data = first_feature.get('geometry')
    elif geom_data.get('type') == 'Feature':
        geom_data = geom_data.get('geometry')
    elif 'geometry' in geom_data:
        geom_data = geom_data.get('geometry')

    if not isinstance(geom_data, dict):
        raise PrescriptionError('AOI_GEOMETRY_MISSING', 'AOI 缺少 geometry 几何信息。')

    if geom_data.get('type') not in ('Polygon', 'MultiPolygon'):
        raise PrescriptionError('AOI_GEOMETRY_UNSUPPORTED', 'AOI 几何类型不支持，仅支持 Polygon/MultiPolygon。')

    return geom_data


def _normalize_aoi_geojson(geojson_aoi: Dict[str, Any]) -> Dict[str, Any]:
    return get_pure_geometry(geojson_aoi)


def _validate_dates(date_start: str, date_end: str) -> tuple[str, str]:
    try:
        ds = datetime.strptime(str(date_start), '%Y-%m-%d')
        de = datetime.strptime(str(date_end), '%Y-%m-%d')
    except Exception as e:
        raise PrescriptionError('DATE_RANGE_INVALID', 'date_start/date_end must be YYYY-MM-DD.') from e

    if de < ds:
        raise PrescriptionError('DATE_RANGE_INVALID', 'date_end must be >= date_start.')
    return ds.strftime('%Y-%m-%d'), de.strftime('%Y-%m-%d')


def _search_best_sentinel2_item(
    *,
    geojson_aoi: dict,
    date_start: str,
    date_end: str,
    max_cloud_cover: int,
):
    try:
        from shapely.geometry import shape
    except Exception as e:
        raise PrescriptionError('STAC_DEPENDENCY_MISSING', 'STAC dependencies are not installed (pystac-client/shapely).') from e

    geom_json = _normalize_aoi_geojson(geojson_aoi)
    ds, de = _validate_dates(date_start, date_end)
    aoi_geom = shape(geom_json)
    if aoi_geom.is_empty:
        raise PrescriptionError('AOI_GEOMETRY_EMPTY', 'AOI geometry is empty.')

    cloud_limit = max(0, min(100, int(max_cloud_cover)))
    time_range = f'{ds}T00:00:00Z/{de}T23:59:59Z'

    items = _collect_candidates(aoi_geom, time_range, cloud_limit)
    if not items:
        return None
    target_dt = _parse_ymd(date_end)
    return _rank_candidate_items(items, target_dt=target_dt, limit=1)[0]


def check_sentinel2_availability(
    geojson_aoi: dict,
    date_start: str,
    date_end: str,
    max_cloud_cover: int = 15,
) -> dict:
    """Return best available Sentinel-2 scene info for AOI/date filters without downloading rasters."""
    best_item = _search_best_sentinel2_item(
        geojson_aoi=geojson_aoi,
        date_start=date_start,
        date_end=date_end,
        max_cloud_cover=max_cloud_cover,
    )
    if best_item is None:
        return {'available': False, 'scene_info': {}}

    cloud_cover = float(best_item.properties.get('eo:cloud_cover', 0.0))
    shoot_date = best_item.datetime.strftime('%Y-%m-%d %H:%M:%S') if best_item.datetime else ''
    return {
        'available': True,
        'scene_info': {
            'id': best_item.id,
            'shoot_date': shoot_date,
            'cloud_cover': round(cloud_cover, 2),
            'stac_url': best_item.get_self_href(),
        },
    }


def fetch_and_clip_sentinel2_stac(
    geojson_aoi: dict,
    date_start: str,
    date_end: str,
    output_tif_path: str,
    max_cloud_cover: int = 15,
    target_fertilization_date: str | None = None,
    max_scene_age_days: int = 10,
    qualitative_cloud_threshold: float = 25.0,
    preferred_scene_id: str | None = None,
    crop_type: str = 'rice',
    dat: int = 30,
    agronomy_snapshot: dict | None = None,
) -> dict:
    """Cloud-native STAC search + AOI clip for Sentinel-2 red/red-edge/nir."""
    try:
        import geopandas as gpd
        import rioxarray
        import xarray as xr
    except Exception as e:
        raise PrescriptionError('STAC_DEPENDENCY_MISSING', 'STAC dependencies are not installed (pystac-client/rioxarray/xarray/geopandas).') from e

    ds, de = _validate_dates(date_start, date_end)
    target_dt = _parse_ymd(target_fertilization_date or de, fallback=_parse_ymd(de))

    from shapely.geometry import shape
    pure_geom_dict = get_pure_geometry(geojson_aoi)
    aoi_geom = shape(pure_geom_dict)

    _cache_key = compute_stac_cache_key(
        pure_geom_dict,
        ds,
        de,
        int(max_cloud_cover),
        str(crop_type),
        int(dat),
    )
    cached_result, cache_tier = lookup_stac_cache(_cache_key)
    if cached_result is not None:
        stac_perf = dict(cached_result.get('stac_perf') or {})
        stac_perf.update({'cache_hit': True, 'cache_tier': cache_tier})
        cached_result['stac_perf'] = stac_perf
        logger.info('STAC cache 命中: key=%s tier=%s tif=%s', _cache_key[:12], cache_tier, cached_result.get('local_tif_path'))
        return cached_result

    preflight = validate_aoi_for_stac(aoi_geom, tuple(aoi_geom.bounds))
    overview_level = int(preflight['overview_level'])
    _candidate_limit = int(preflight['candidate_limit'])
    est_read_pixels = int(preflight['est_read_pixels'])

    t0_total = time.perf_counter()

    t0_search = time.perf_counter()
    cloud_limit = max(0, min(100, int(max_cloud_cover)))
    time_range = f'{ds}T00:00:00Z/{de}T23:59:59Z'
    candidates = _rank_candidate_items(
        _collect_candidates(aoi_geom, time_range, cloud_limit),
        target_dt=target_dt,
        limit=_candidate_limit,
    )
    logger.info('STAC search+rank 耗时 %.2fs，候选场景数=%d (limit=%d)',
                time.perf_counter() - t0_search, len(candidates), _candidate_limit)
    if not candidates:
        raise PrescriptionError('STAC_SCENE_NOT_FOUND', 'No Sentinel-2 scenes found under current filters.')

    preferred_id = str(preferred_scene_id or '').strip()
    scene_policy = _resolve_scene_policy(crop_type=crop_type, dat=dat, agronomy_snapshot=agronomy_snapshot)
    policy_segment = dict(scene_policy.get('segment') or {}) if isinstance(scene_policy.get('segment'), dict) else {}
    policy_notes = str(scene_policy.get('notes') or '').strip()
    if preferred_id:
        preferred = [it for it in candidates if str(getattr(it, 'id', '')) == preferred_id]
        others = [it for it in candidates if str(getattr(it, 'id', '')) != preferred_id]
        candidates = preferred + others

    best_pack: dict | None = None
    candidate_summaries: list[dict[str, Any]] = []
    candidates_attempted = 0
    early_stopped = False
    aoi_gdf = gpd.GeoDataFrame(geometry=[aoi_geom], crs='EPSG:4326')
    _ = aoi_gdf

    def _clip_band(href: str):
        return rioxarray.open_rasterio(href, overview_level=overview_level).rio.clip(
            [pure_geom_dict],
            'EPSG:4326',
            drop=True,
            from_disk=True,
        )

    for item in candidates:
        try:
            t0_scene = time.perf_counter()
            scene_id_log = getattr(item, 'id', '<unknown>')
            rededge_key = None
            for k in ('rededge1', 'rededge', 'B05'):
                if k in item.assets:
                    rededge_key = k
                    break
            if rededge_key is None:
                rededge_key = ('red' if 'red' in item.assets else ('B04' if 'B04' in item.assets else None))
            red_key = 'red' if 'red' in item.assets else ('B04' if 'B04' in item.assets else None)
            nir_key = 'nir' if 'nir' in item.assets else ('B08' if 'B08' in item.assets else None)
            if rededge_key is None or red_key is None or nir_key is None:
                continue

            t0_dl = time.perf_counter()
            nir = _clip_band(item.assets[nir_key].href)
            red = _clip_band(item.assets[red_key].href).rio.reproject_match(nir)
            rededge = _clip_band(item.assets[rededge_key].href).rio.reproject_match(nir)
            logger.info('STAC scene=%s 下载+clip 耗时 %.2fs', scene_id_log, time.perf_counter() - t0_dl)

            nir_vals_pre = np.asarray(nir.values, dtype=np.float32)
            total_px = int(nir_vals_pre.size)
            finite_px_pre = int(np.count_nonzero(np.isfinite(nir_vals_pre)))
            coverage_ratio = (finite_px_pre / total_px) if total_px > 0 else 0.0

            cloud_mask_stats = {
                'enabled': False,
                'masked_pixels': 0,
                'total_pixels': total_px,
                'masked_ratio': 0.0,
                'scl_asset_key': '',
                'cloud_pixels': 0,
                'shadow_pixels': 0,
                'cirrus_pixels': 0,
                'snow_pixels': 0,
                'cloud_ratio': 0.0,
                'shadow_ratio': 0.0,
                'cirrus_ratio': 0.0,
                'snow_ratio': 0.0,
                'quality_valid_ratio': 1.0,
            }
            scl_asset_key = None
            for k in ('SCL', 'scl', 'scene_classification'):
                if k in item.assets:
                    scl_asset_key = k
                    break
            if scl_asset_key:
                scl = _clip_band(item.assets[scl_asset_key].href).rio.reproject_match(nir)
                scl_arr = np.asarray(scl.values, dtype=np.float32)
                if scl_arr.ndim == 3:
                    scl_arr = scl_arr[0]

                scl_i16 = scl_arr.astype(np.int16)
                shadow_mask = scl_i16 == 3
                cloud_mask = np.isin(scl_i16, [8, 9])
                cirrus_mask = scl_i16 == 10
                snow_mask = scl_i16 == 11
                invalid_scl = shadow_mask | cloud_mask | cirrus_mask | snow_mask
                masked_px = int(np.count_nonzero(invalid_scl))
                masked_ratio = (masked_px / total_px) if total_px > 0 else 0.0
                shadow_px = int(np.count_nonzero(shadow_mask))
                cloud_px = int(np.count_nonzero(cloud_mask))
                cirrus_px = int(np.count_nonzero(cirrus_mask))
                snow_px = int(np.count_nonzero(snow_mask))
                quality_valid_ratio = 1.0 - float(masked_ratio)

                def _apply_invalid_mask(arr):
                    vals = np.asarray(arr.values, dtype=np.float32)
                    if vals.ndim == 3:
                        vals[:, invalid_scl] = np.nan
                    else:
                        vals[invalid_scl] = np.nan
                    return arr.copy(data=vals)

                red = _apply_invalid_mask(red)
                rededge = _apply_invalid_mask(rededge)
                nir = _apply_invalid_mask(nir)

                cloud_mask_stats = {
                    'enabled': True,
                    'masked_pixels': masked_px,
                    'total_pixels': total_px,
                    'masked_ratio': round(float(masked_ratio), 4),
                    'scl_asset_key': str(scl_asset_key),
                    'cloud_pixels': cloud_px,
                    'shadow_pixels': shadow_px,
                    'cirrus_pixels': cirrus_px,
                    'snow_pixels': snow_px,
                    'cloud_ratio': round((cloud_px / total_px) if total_px > 0 else 0.0, 4),
                    'shadow_ratio': round((shadow_px / total_px) if total_px > 0 else 0.0, 4),
                    'cirrus_ratio': round((cirrus_px / total_px) if total_px > 0 else 0.0, 4),
                    'snow_ratio': round((snow_px / total_px) if total_px > 0 else 0.0, 4),
                    'quality_valid_ratio': round(float(quality_valid_ratio), 4),
                }

            shot_dt = _item_datetime(item)
            age_days = 365 if shot_dt is None else int(abs((target_dt.date() - shot_dt.date()).days))
            scene_cloud = float(item.properties.get('eo:cloud_cover', 0.0) or 0.0)
            field_cloud_pct = float(cloud_mask_stats['masked_ratio']) * 100.0 if cloud_mask_stats['enabled'] else scene_cloud
            cloud_penalty = field_cloud_pct if cloud_mask_stats['enabled'] else min(40.0, scene_cloud * 0.8)
            score = float(scene_policy.get('score_base', 100.0) or 100.0)
            age_weight = float(scene_policy.get('age_weight', 2.2) or 2.2)
            age_cap = float(scene_policy.get('age_penalty_cap', 60.0) or 60.0)
            cloud_weight = float(scene_policy.get('cloud_weight', 0.9) or 0.9)
            cloud_cap = float(scene_policy.get('cloud_penalty_cap', 45.0) or 45.0)
            coverage_weight = float(scene_policy.get('coverage_weight', 80.0) or 80.0)
            coverage_cap = float(scene_policy.get('coverage_penalty_cap', 40.0) or 40.0)
            score -= min(age_cap, float(age_days) * age_weight)
            score -= min(cloud_cap, cloud_penalty * cloud_weight)
            score -= min(coverage_cap, (1.0 - float(coverage_ratio)) * coverage_weight)
            if not cloud_mask_stats['enabled']:
                score -= float(scene_policy.get('scl_missing_penalty', 8.0) or 8.0)
            score = max(0.0, min(100.0, score))

            hard_reasons: list[str] = []
            soft_reasons: list[str] = []
            if age_days > max(0, int(max_scene_age_days)):
                soft_reasons.append('scene_age_exceeded')
            if field_cloud_pct > float(qualitative_cloud_threshold):
                soft_reasons.append('cloud_cover_exceeded')
            if cloud_mask_stats['enabled']:
                hard_cloud_ratio_pct = float(scene_policy.get('hard_cloud_ratio_pct', 45.0) or 45.0)
                if field_cloud_pct >= hard_cloud_ratio_pct:
                    hard_reasons.append('field_cloud_mask_too_high')
            if float(coverage_ratio) < float(scene_policy.get('hard_coverage_ratio_min', 0.35) or 0.35):
                hard_reasons.append('aoi_coverage_too_low')
            if not cloud_mask_stats['enabled']:
                soft_reasons.append('scl_missing')

            if hard_reasons:
                execution_state = 'qualitative_reference'
            elif soft_reasons or score < float(scene_policy.get('ready_score_threshold', 70.0) or 70.0):
                execution_state = 'quantitative_low_confidence'
            else:
                execution_state = 'quantitative_ready'

            decision_reasons = hard_reasons + soft_reasons
            candidate_summary = {
                'id': item.id,
                'shoot_date': shot_dt.strftime('%Y-%m-%d %H:%M:%S') if shot_dt else '',
                'cloud_cover': round(scene_cloud, 2),
                'field_cloud_ratio': round(float(cloud_mask_stats['masked_ratio']), 4),
                'coverage_ratio': round(float(coverage_ratio), 4),
                'age_days': int(age_days),
                'quantitative_score': round(float(score), 2),
                'execution_state': execution_state,
                'reasons': decision_reasons,
                'selected_by_user': bool(preferred_id and str(item.id) == preferred_id),
                'scene_policy_segment': dict(policy_segment),
                'scene_policy_notes': (policy_notes or None),
            }
            candidate_summaries.append(candidate_summary)

            if best_pack is None:
                best_pack = {
                    'item': item,
                    'red': red,
                    'rededge': rededge,
                    'nir': nir,
                    'cloud_mask_stats': cloud_mask_stats,
                    'coverage_ratio': coverage_ratio,
                    'score': score,
                    'execution_state': execution_state,
                    'reasons': decision_reasons,
                    'age_days': age_days,
                    'selected_by_user': bool(preferred_id and str(item.id) == preferred_id),
                    'scene_policy_segment': dict(policy_segment),
                    'scene_policy_notes': (policy_notes or None),
                }
            else:
                if preferred_id and str(item.id) == preferred_id:
                    best_pack = {
                        'item': item,
                        'red': red,
                        'rededge': rededge,
                        'nir': nir,
                        'cloud_mask_stats': cloud_mask_stats,
                        'coverage_ratio': coverage_ratio,
                        'score': score,
                        'execution_state': execution_state,
                        'reasons': decision_reasons,
                        'age_days': age_days,
                        'selected_by_user': True,
                        'scene_policy_segment': dict(policy_segment),
                        'scene_policy_notes': (policy_notes or None),
                    }
                    continue
                if preferred_id and bool(best_pack.get('selected_by_user', False)):
                    continue
                cur_state_rank = {'quantitative_ready': 2, 'quantitative_low_confidence': 1, 'qualitative_reference': 0}
                old_rank = cur_state_rank.get(str(best_pack.get('execution_state')), 0)
                new_rank = cur_state_rank.get(execution_state, 0)
                if (new_rank > old_rank) or (new_rank == old_rank and score > float(best_pack.get('score', 0.0))):
                    best_pack = {
                        'item': item,
                        'red': red,
                        'rededge': rededge,
                        'nir': nir,
                        'cloud_mask_stats': cloud_mask_stats,
                        'coverage_ratio': coverage_ratio,
                        'score': score,
                        'execution_state': execution_state,
                        'reasons': decision_reasons,
                        'age_days': age_days,
                        'selected_by_user': bool(preferred_id and str(item.id) == preferred_id),
                        'scene_policy_segment': dict(policy_segment),
                        'scene_policy_notes': (policy_notes or None),
                    }
            logger.info('STAC scene=%s 处理完成 state=%s score=%.1f 总耗时 %.2fs',
                        scene_id_log, execution_state, score, time.perf_counter() - t0_scene)
            candidates_attempted += 1
            if should_early_stop_candidate_loop(execution_state, preferred_id, str(item.id)):
                early_stopped = True
                logger.info(
                    'STAC early_stop: scene=%s state=%s attempted=%d limit=%d',
                    scene_id_log,
                    execution_state,
                    candidates_attempted,
                    _candidate_limit,
                )
                break
        except Exception as exc:
            scene_id = getattr(item, 'id', '<unknown>')
            logger.warning(
                'STAC 候选场景处理失败，跳过: scene_id=%s exc_type=%s exc=%s',
                scene_id, type(exc).__name__, exc,
            )
            continue

    if best_pack is None:
        raise PrescriptionError('STAC_CLIP_FAILED', 'Cloud-native clip failed: no candidate scene can be clipped for this AOI.')

    best_item = best_pack['item']
    red = best_pack['red']
    rededge = best_pack['rededge']
    nir = best_pack['nir']
    cloud_mask_stats = best_pack['cloud_mask_stats']

    out_abs = os.path.realpath(os.path.abspath(output_tif_path))
    os.makedirs(os.path.dirname(out_abs), exist_ok=True)

    t0_write = time.perf_counter()
    combined = xr.concat([red, rededge, nir], dim='band')
    combined.coords['band'] = [1, 2, 3]
    combined.rio.to_raster(out_abs, compress='lzw', tiled=True)
    logger.info('STAC 合并 TIFF 写入耗时 %.2fs path=%s', time.perf_counter() - t0_write, out_abs)

    cloud_cover = float(best_item.properties.get('eo:cloud_cover', 0.0))
    shoot_date = best_item.datetime.strftime('%Y-%m-%d %H:%M:%S') if best_item.datetime else ''
    execution_state = str(best_pack.get('execution_state') or 'quantitative_low_confidence')
    quantitative_score = round(float(best_pack.get('score', 0.0)), 2)
    decision_reasons = list(best_pack.get('reasons') or [])
    desired_mode = 'qualitative' if execution_state == 'qualitative_reference' else 'quantitative'
    result = {
        'local_tif_path': out_abs,
        'candidate_scenes': sorted(
            candidate_summaries,
            key=lambda x: ({'quantitative_ready': 2, 'quantitative_low_confidence': 1, 'qualitative_reference': 0}.get(str(x.get('execution_state')), 0), float(x.get('quantitative_score', 0.0))),
            reverse=True,
        ),
        'scene_info': {
            'id': best_item.id,
            'shoot_date': shoot_date,
            'cloud_cover': round(cloud_cover, 2),
            'stac_url': best_item.get_self_href(),
            'field_cloud_mask': cloud_mask_stats,
            'aoi_coverage_ratio': round(float(best_pack.get('coverage_ratio', 0.0)), 4),
            'scene_age_days': int(best_pack.get('age_days', 0)),
            'execution_state': execution_state,
            'quantitative_score': quantitative_score,
            'decision_reasons': decision_reasons,
            'desired_mode': desired_mode,
            'selected_by_user': bool(best_pack.get('selected_by_user', False)),
            'scene_policy_segment': dict(best_pack.get('scene_policy_segment') or {}),
            'scene_policy_notes': best_pack.get('scene_policy_notes'),
        },
        'stac_perf': {
            'cache_hit': False,
            'cache_tier': None,
            'candidate_limit': int(_candidate_limit),
            'candidates_attempted': int(candidates_attempted),
            'early_stopped': bool(early_stopped),
            'overview_level': int(overview_level),
            'est_read_pixels': int(est_read_pixels),
            'est_area_ha': float(preflight.get('est_area_ha', 0.0)),
            'predicted_duration_sec': int(preflight.get('predicted_duration_sec', 0)),
        },
    }
    logger.info(
        'STAC fetch_and_clip 全流程耗时 %.2fs scene=%s early_stop=%s overview=%d',
        time.perf_counter() - t0_total,
        best_item.id,
        early_stopped,
        overview_level,
    )
    store_stac_cache(_cache_key, result)
    return result


class PrescriptionEngine:
    """Orchestrates AOI crop + NDVI calculation + prescription export."""

    def __init__(self, temp_dir: str = 'resources/tmp'):
        self.temp_dir = os.path.realpath(os.path.abspath(temp_dir))
        os.makedirs(self.temp_dir, exist_ok=True)

    @staticmethod
    def _compute_statistics(rx_matrix: np.ndarray, pixel_area_mu: float, stats_mask: np.ndarray) -> Dict[str, float]:
        valid_mask = np.asarray(stats_mask, dtype=bool) & np.isfinite(rx_matrix)
        valid_pixel_count = int(np.count_nonzero(valid_mask))
        if valid_pixel_count <= 0:
            return {
                'total_area_mu': 0.0,
                'total_fertilizer_kg': 0.0,
                'avg_fertilizer_per_mu': 0.0,
            }

        total_area_mu = float(valid_pixel_count) * float(pixel_area_mu)
        total_fertilizer_kg = float(np.sum(rx_matrix[valid_mask] * float(pixel_area_mu)))
        avg = total_fertilizer_kg / total_area_mu if total_area_mu > 0 else 0.0
        return {
            'total_area_mu': round(total_area_mu, 2),
            'total_fertilizer_kg': round(total_fertilizer_kg, 2),
            'avg_fertilizer_per_mu': round(avg, 2),
        }

    @staticmethod
    def _compute_n_statistics(n_kg_ha: np.ndarray, pixel_area_mu: float, stats_mask: np.ndarray) -> Dict[str, float]:
        valid_mask = np.asarray(stats_mask, dtype=bool) & np.isfinite(n_kg_ha)
        valid_pixel_count = int(np.count_nonzero(valid_mask))
        if valid_pixel_count <= 0:
            return {
                'total_n_kg': 0.0,
                'avg_n_kg_ha': 0.0,
                'min_n_kg_ha': 0.0,
                'max_n_kg_ha': 0.0,
            }

        pixel_area_ha = float(pixel_area_mu) * KG_HA_TO_KG_MU
        total_n_kg = float(np.sum(n_kg_ha[valid_mask] * pixel_area_ha))
        vals = np.asarray(n_kg_ha[valid_mask], dtype=np.float32)
        return {
            'total_n_kg': round(total_n_kg, 2),
            'avg_n_kg_ha': round(float(np.mean(vals)), 2),
            'min_n_kg_ha': round(float(np.min(vals)), 2),
            'max_n_kg_ha': round(float(np.max(vals)), 2),
        }

    @staticmethod
    def _layer_summary(matrix: np.ndarray, valid_mask: np.ndarray) -> dict[str, float | int | None]:
        vals = np.asarray(matrix, dtype=np.float32)[np.asarray(valid_mask, dtype=bool)]
        vals = vals[np.isfinite(vals)]
        if vals.size <= 0:
            return {
                'pixel_count': 0,
                'min': None,
                'max': None,
                'mean': None,
                'p10': None,
                'p90': None,
            }
        return {
            'pixel_count': int(vals.size),
            'min': round(float(np.min(vals)), 4),
            'max': round(float(np.max(vals)), 4),
            'mean': round(float(np.mean(vals)), 4),
            'p10': round(float(np.percentile(vals, 10)), 4),
            'p90': round(float(np.percentile(vals, 90)), 4),
        }

    @staticmethod
    def _pixel_area_mu(transform, src_crs: CRS, aoi_shape_wgs84, aoi_pixel_count: int) -> float:
        if aoi_pixel_count <= 0:
            return 0.0

        if src_crs and src_crs.is_projected:
            pixel_width = abs(float(transform.a))
            pixel_height = abs(float(transform.e))
            sqm = pixel_width * pixel_height
            return (sqm / M2_PER_MU) if sqm > 0 else 0.0

        geod = Geod(ellps='WGS84')
        area_m2, _ = geod.geometry_area_perimeter(aoi_shape_wgs84)
        area_m2 = abs(float(area_m2))
        return (area_m2 / M2_PER_MU) / float(aoi_pixel_count) if area_m2 > 0 else 0.0

    @staticmethod
    def _resolve_nitrogen_percent(fertilizer_type: str, nitrogen_percent: float | None) -> float:
        ftype = str(fertilizer_type or '').strip().lower() or 'urea'
        if ftype == 'custom':
            if nitrogen_percent is None:
                raise PrescriptionError('NITROGEN_PERCENT_REQUIRED', '选择自定义肥料时必须填写含氮量(%)。')
            pct = float(nitrogen_percent)
        else:
            if ftype not in DEFAULT_FERTILIZER_N_PERCENT:
                raise PrescriptionError('FERTILIZER_TYPE_INVALID', '肥料类型不支持，请选择预设类型或 custom。')
            pct = float(DEFAULT_FERTILIZER_N_PERCENT[ftype])

        if pct <= 0.0 or pct > 100.0:
            raise PrescriptionError('NITROGEN_PERCENT_INVALID', '含氮量必须在 (0, 100] 范围内。')
        return pct

    @staticmethod
    def _compute_rx_core(
        *,
        red: np.ndarray | None,
        nir: np.ndarray,
        rededge: np.ndarray,
        dat: int,
        month_hint: int | None,
        n_target_kg_ha: float,
        n_fraction: float,
        crop_type: str = 'rice',
        smooth_size: int = 5,
        gsd_m: float | None = None,
        crop_mask: np.ndarray | None = None,
        quality_mask: np.ndarray | None = None,
        agronomy_snapshot: dict | None = None,
    ) -> dict:
        red_arr = np.asarray(rededge if red is None else red, dtype=np.float32)
        nir_arr = np.asarray(nir, dtype=np.float32)
        rededge_arr = np.asarray(rededge, dtype=np.float32)

        if agronomy_snapshot is None:
            agronomy_snapshot = get_agronomy_config_snapshot(int(dat), crop_type=normalize_crop_type(crop_type))

        rx_continuous_mu, rx_execution_quantized_mu, zone_map, valid_mask, allow_quant, diagnostics = generate_nfoa_prescription(
            red=red_arr,
            nir=nir_arr,
            rededge=rededge_arr,
            dat=int(dat),
            n_target_kg_ha=float(n_target_kg_ha),
            n_content_ratio=float(n_fraction),
            smooth_size=int(smooth_size),
            has_true_red=(red is not None),
            month_hint=month_hint,
            crop_type=normalize_crop_type(crop_type),
            crop_mask=crop_mask,
            quality_mask=quality_mask,
            gsd_m=gsd_m,
            agronomy_snapshot=agronomy_snapshot,
        )
        rx_continuous_mu = np.asarray(rx_continuous_mu, dtype=np.float32)
        rx_execution_quantized_mu = np.asarray(rx_execution_quantized_mu, dtype=np.float32)
        base_product_kg_mu = float(n_target_kg_ha) * KG_HA_TO_KG_MU / float(n_fraction)
        rx_ha = (rx_execution_quantized_mu * np.float32(KG_MU_TO_KG_HA)).astype(np.float32, copy=False)
        n_ha = (rx_ha * np.float32(n_fraction)).astype(np.float32, copy=False)
        valid_mask_arr = np.asarray(valid_mask, dtype=bool)
        if np.any(valid_mask_arr):
            final_mean = float(np.mean(rx_continuous_mu[valid_mask_arr]))
        else:
            final_mean = float('nan')
        conservation_error = (
            abs(final_mean - base_product_kg_mu) / base_product_kg_mu
            if np.isfinite(final_mean) and base_product_kg_mu > 0
            else 0.0
        )
        if conservation_error > 0.005:
            logger.warning(
                '[Engine] conservation drift is high before reprojection: err=%.6f final=%.6f base=%.6f',
                conservation_error,
                final_mean,
                base_product_kg_mu,
            )

        thresholds = dict((agronomy_snapshot or {}).get('thresholds') or {})
        stage_cfg = dict((agronomy_snapshot or {}).get('stage_params') or {})
        stage_enhance_cfg = dict(thresholds.get('stage_weak_enhance') or {})
        stage_enhance_details = {
            'enabled': bool(stage_enhance_cfg.get('enabled', False)),
            'month_hint': int(month_hint) if month_hint is not None else None,
            'k_stage_base': float(stage_cfg.get('k', 1.0)),
            'k_multiplier': 1.0,
            'k_stage_used': float(stage_cfg.get('k', 1.0)),
        }
        if stage_enhance_details['enabled'] and stage_enhance_details['month_hint'] is not None:
            multipliers = dict(stage_enhance_cfg.get('k_month_multipliers') or {})
            mm = stage_enhance_details['month_hint']
            if 1 <= int(mm) <= 12:
                multiplier = float(multipliers.get(str(int(mm)), 1.0) or 1.0)
                stage_enhance_details['k_multiplier'] = multiplier
                stage_enhance_details['k_stage_used'] = float(stage_enhance_details['k_stage_base']) * multiplier
        diagnostics = diagnostics or {}
        index_policy = dict(diagnostics.get('index_policy') or {}) if isinstance(diagnostics, dict) else {}
        return {
            'rx_continuous_mu': rx_continuous_mu,
            'rx_execution_quantized_mu': rx_execution_quantized_mu,
            'rx_ha': rx_ha,
            'n_ha': n_ha,
            'n_target_kg_ha': float(n_target_kg_ha),
            'base_product_kg_mu': float(base_product_kg_mu),
            'zone_map': np.asarray(zone_map, dtype=np.uint8),
            'valid_mask': valid_mask_arr,
            'allow_quant': bool(allow_quant),
            'conservation_error': float(conservation_error),
            'conservation_final_mean_kg_mu': float(final_mean) if np.isfinite(final_mean) else None,
            'stage_enhance_details': stage_enhance_details,
            'diagnostics': diagnostics,
            'crop_strategy': str(index_policy.get('strategy') or ''),
            'primary_index': str(index_policy.get('primary_index') or 'ndre'),
            'primary_index_policy': index_policy,
        }

    def process_and_generate_prescription(
        self,
        raw_tif_path: str,
        output_prefix: str,
        crop_geojson: dict,
        band_mapping: dict | None = None,
        fertilizer_type: str = 'urea',
        nitrogen_percent: float | None = None,
        dat: int = 30,
        crop_type: str = 'rice',
        product_dose_kg_mu: float = 15.0,
        output_mode: str = 'quantitative',
        scene_month_hint: int | None = None,
        agronomy_snapshot: dict | None = None,
        quality_decision: dict | None = None,
        quality_mask_path: str | None = None,
        region_code: str | None = None,
    ) -> dict:
        output_tif_path = os.path.join(self.temp_dir, f'{output_prefix}_Prescription.tif')
        src_path = os.path.realpath(os.path.abspath(raw_tif_path))
        crop_key = normalize_crop_type(crop_type)

        if agronomy_snapshot is None:
            agronomy_snapshot = get_agronomy_config_snapshot(int(dat), crop_type=crop_key, region_code=region_code)

        pixel_guard_cfg = _resolve_pixel_limit_guard()
        pixel_limit_guard = {
            'max_pixels': int(pixel_guard_cfg['max_pixels']),
            'strategy': str(pixel_guard_cfg['strategy']),
            'source_pixels': 0,
            'triggered': False,
        }

        with rasterio.open(src_path) as src:
            if not src.crs:
                raise PrescriptionError('INPUT_CRS_MISSING', '输入影像缺少 CRS，无法生成处方。')

            src_pixels = int(src.width) * int(src.height)
            pixel_limit_guard['source_pixels'] = int(src_pixels)
            if src_pixels > int(pixel_guard_cfg['max_pixels']):
                pixel_limit_guard['triggered'] = True
                guard_msg = (
                    f'input pixels={src_pixels} exceed RX_MAX_PIXELS={int(pixel_guard_cfg["max_pixels"])} '
                    f'(strategy={str(pixel_guard_cfg["strategy"])})'
                )
                if str(pixel_guard_cfg['strategy']) == 'error':
                    raise PrescriptionError('PIXEL_LIMIT_EXCEEDED', guard_msg)
                if str(pixel_guard_cfg['strategy']) == 'warn':
                    logger.warning('[Engine] %s', guard_msg)

            src_crs = CRS.from_user_input(src.crs)
            pure_geom_dict = get_pure_geometry(crop_geojson)
            aoi_shape_wgs84 = shp_shape(pure_geom_dict)
            if aoi_shape_wgs84.is_empty:
                raise PrescriptionError('AOI_GEOMETRY_EMPTY', 'AOI 几何为空，请重新框选有效地块。')

            wgs84_crs = CRS.from_epsg(4326)
            aoi_shape_tif_crs = shp_shape(transform_geom(wgs84_crs, src_crs, pure_geom_dict))

            try:
                out_image_ma, out_transform = rasterio.mask.mask(
                    src,
                    [aoi_shape_tif_crs],
                    crop=True,
                    filled=False,
                )
            except Exception as e:
                raise PrescriptionError('AOI_NOT_INTERSECT', f'AOI 与影像无重叠: {e}') from e

            aoi_mask = ~out_image_ma.mask[0]
            aoi_pixel_count = int(np.count_nonzero(aoi_mask))
            pixel_area_mu = self._pixel_area_mu(out_transform, src.crs, aoi_shape_wgs84, aoi_pixel_count)

            out_image = out_image_ma.filled(0)

            mapping = band_mapping or {'red': 1, 'rededge': 2, 'nir': 3}
            try:
                red = out_image[int(mapping['red']) - 1]
                rededge = out_image[int(mapping['rededge']) - 1]
                nir = out_image[int(mapping['nir']) - 1]
            except Exception:
                raise PrescriptionError('BAND_MAPPING_INVALID', '正式处方需要 red、rededge、nir 波段映射，请检查 band mapping。')

            out_meta = src.meta.copy()
            cropped_bounds = array_bounds(out_image.shape[1], out_image.shape[2], out_transform)

        # Engine 4.0: NFOA + total-conservation prescription kernel.
        resolved_n_percent = self._resolve_nitrogen_percent(fertilizer_type, nitrogen_percent)
        resolved_n_fraction = resolved_n_percent / 100.0
        baseline_product = float(product_dose_kg_mu)
        if baseline_product <= 0:
            raise PrescriptionError('PRODUCT_DOSE_INVALID', '商品肥基准施用量必须大于 0。')
        n_target_kg_ha = baseline_product * KG_MU_TO_KG_HA * resolved_n_fraction
        thresholds = dict((agronomy_snapshot.get('thresholds') or {}))
        smoothing_cfg = dict(thresholds.get('smoothing') or {})
        target_smooth_m = float(smoothing_cfg.get('target_ground_m', 30.0) or 30.0)
        gsd_m = (float(pixel_area_mu) * M2_PER_MU) ** 0.5 if pixel_area_mu and pixel_area_mu > 0 else 10.0
        smooth_size = int(round(target_smooth_m / max(0.2, gsd_m)))
        smooth_size = max(3, smooth_size)
        if (smooth_size % 2) == 0:
            smooth_size += 1
        quality_mask = np.isfinite(red) & np.isfinite(rededge) & np.isfinite(nir)
        local_quality_metrics: dict[str, float | int | bool | None] = {
            'scl_enabled': False,
            'total_pixels': int(quality_mask.size),
            'masked_ratio': 0.0,
            'quality_valid_ratio': float(np.count_nonzero(quality_mask) / max(1, quality_mask.size)),
            'cloud_ratio': 0.0,
            'shadow_ratio': None,
            'cirrus_ratio': None,
            'snow_ratio': None,
            'scene_cloud_cover': None,
        }
        if quality_mask_path:
            qa_path = os.path.realpath(os.path.abspath(str(quality_mask_path)))
            if not os.path.isfile(qa_path):
                raise PrescriptionError('QUALITY_MASK_NOT_FOUND', 'quality_mask_path 对应文件不存在。')
            with rasterio.open(qa_path) as qa_src:
                qa_crs = CRS.from_user_input(qa_src.crs) if qa_src.crs else src_crs
                qa_shape = shp_shape(transform_geom(wgs84_crs, qa_crs, pure_geom_dict))
                qa_ma, _qa_transform = rasterio.mask.mask(
                    qa_src,
                    [qa_shape],
                    crop=True,
                    filled=False,
                )
                qa_band = np.asarray(qa_ma.filled(0)[0], dtype=np.float32)
                if qa_band.shape != quality_mask.shape:
                    qa_reproj = np.zeros_like(red, dtype=np.float32)
                    reproject(
                        source=qa_band,
                        destination=qa_reproj,
                        src_transform=_qa_transform,
                        src_crs=qa_crs,
                        dst_transform=out_transform,
                        dst_crs=src_crs,
                        resampling=Resampling.nearest,
                    )
                    qa_band = qa_reproj
                qa_clear_mask = np.isfinite(qa_band) & (qa_band <= 0.0)
                quality_mask &= qa_clear_mask
                invalid_ratio = 1.0 - float(np.count_nonzero(qa_clear_mask) / max(1, qa_clear_mask.size))
                local_quality_metrics.update({
                    'scl_enabled': True,
                    'masked_ratio': round(float(invalid_ratio), 4),
                    'quality_valid_ratio': round(float(np.count_nonzero(qa_clear_mask) / max(1, qa_clear_mask.size)), 4),
                    'cloud_ratio': round(float(invalid_ratio), 4),
                    'total_pixels': int(qa_clear_mask.size),
                })

        core = self._compute_rx_core(
            red=red,
            nir=nir,
            rededge=rededge,
            dat=int(dat),
            month_hint=(int(scene_month_hint) if scene_month_hint is not None else None),
            crop_type=crop_key,
            n_target_kg_ha=float(n_target_kg_ha),
            n_fraction=resolved_n_fraction,
            smooth_size=smooth_size,
            gsd_m=gsd_m,
            crop_mask=np.asarray(aoi_mask, dtype=bool),
            quality_mask=np.asarray(quality_mask, dtype=bool),
            agronomy_snapshot=agronomy_snapshot,
        )
        rx_continuous_mu = np.asarray(core['rx_continuous_mu'], dtype=np.float32)
        rx_execution_quantized_mu = np.asarray(core['rx_execution_quantized_mu'], dtype=np.float32)
        zone_map = np.asarray(core['zone_map'], dtype=np.uint8)
        valid_mask_nfoa = np.asarray(core['valid_mask'], dtype=bool)
        allow_quant = bool(core['allow_quant'])
        baseline_product = float(core['base_product_kg_mu'])
        valid_mask = np.asarray(valid_mask_nfoa, dtype=bool) & np.asarray(aoi_mask, dtype=bool)
        rx_continuous_mu[~valid_mask] = 0.0
        rx_execution_quantized_mu[~valid_mask] = 0.0
        zone_map[~valid_mask] = 0

        if int(np.count_nonzero(valid_mask)) <= 0:
            raise PrescriptionError('VALID_MASK_EMPTY', '有效作物像素为空，请检查AOI、云量或输入波段质量。')

        requested_mode = str(output_mode or 'quantitative').strip().lower()
        if requested_mode not in ('quantitative', 'qualitative'):
            requested_mode = 'quantitative'
        final_mode = requested_mode
        mode_reasons: list[str] = []
        allow_quant_by_stage = bool(allow_quant)
        allow_quant_by_quality: bool | None = None

        quality_decision_obj = dict(quality_decision or {})
        quality_metrics = _extract_quality_metrics(quality_decision_obj)
        if quality_decision_obj:
            for key, value in quality_metrics.items():
                if value is None and key in local_quality_metrics:
                    quality_metrics[key] = local_quality_metrics[key]
        else:
            quality_metrics = dict(local_quality_metrics)

        quality_policy_cfg = dict((agronomy_snapshot.get('thresholds') or {}).get('quality_policy') or {})
        cloud_ratio_gate = float(quality_policy_cfg.get('qualitative_cloud_threshold_ratio', 0.25) or 0.25)
        masked_ratio = quality_metrics.get('masked_ratio')
        local_quality_forces_qualitative = bool(masked_ratio is not None and float(masked_ratio) > cloud_ratio_gate)
        if quality_decision_obj:
            q_final_mode = str(quality_decision_obj.get('final_mode') or '').strip().lower()
            if q_final_mode:
                allow_quant_by_quality = bool(q_final_mode != 'qualitative')
            q_reasons = [str(x) for x in (quality_decision_obj.get('reasons') or []) if str(x).strip()]
            mode_reasons.extend(q_reasons)
        elif local_quality_forces_qualitative:
            allow_quant_by_quality = False
            mode_reasons.append('cloud_cover_exceeded')

        degrade_to_qualitative = bool(
            requested_mode != 'qualitative' and allow_quant_by_quality is False
        )
        degrade_trigger = None
        if degrade_to_qualitative:
            if 'field_cloud_mask_too_high' in mode_reasons or 'cloud_cover_exceeded' in mode_reasons:
                degrade_trigger = 'cloud_cover_exceeded'
            elif mode_reasons:
                degrade_trigger = str(mode_reasons[0])
            else:
                degrade_trigger = 'quality_policy_reject_quantitative'

        if not allow_quant:
            final_mode = 'qualitative'
            mode_reasons.append('dat_stage_disallow_quantitative')
            if requested_mode != 'qualitative':
                logger.warning('[Engine] allow_quant=False, output_mode is forced from %s to qualitative.', requested_mode)

        if allow_quant_by_quality is False:
            final_mode = 'qualitative'
        mode_decision = {
            'requested_mode': requested_mode,
            'final_mode': final_mode,
            'reason_source': 'engine',
            'reasons': sorted(set(mode_reasons)),
            'confidence': (
                'low'
                if final_mode == 'qualitative'
                else ('medium' if mode_reasons else 'high')
            ),
            'degrade_to_qualitative': bool(degrade_to_qualitative),
            'degrade_trigger': degrade_trigger,
            'quality_metrics': quality_metrics,
            'decision_trace': {
                'allow_quant_by_stage': allow_quant_by_stage,
                'allow_quant_by_quality': allow_quant_by_quality,
                'final_allow_quant': bool(final_mode != 'qualitative'),
                'degrade_to_qualitative': bool(degrade_to_qualitative),
                'degrade_trigger': degrade_trigger,
                'quality_policy_cloud_threshold_ratio': float(cloud_ratio_gate),
                'reasons': sorted(set(mode_reasons)),
            },
        }
        zone_multipliers = dict((agronomy_snapshot.get('thresholds') or {}).get('execution_zone_multipliers') or {})
        exec_policy = dict(((core.get('diagnostics') or {}).get('execution_policy') or {}))
        zone_count = int(exec_policy.get('zone_count') or 3)
        zone_count = max(3, zone_count)
        zone_pixel_counts = {str(i): int(np.count_nonzero(zone_map == i)) for i in range(1, zone_count + 1)}
        zone_stats = {
            str(i): {
                'pixel_count': int(np.count_nonzero(zone_map == i)),
                'mean_rate_kg_mu': (
                    float(np.mean(rx_execution_quantized_mu[zone_map == i]))
                    if np.any(zone_map == i)
                    else None
                ),
            }
            for i in range(1, zone_count + 1)
        }
        zone_ratio_thresholds = [float(x) for x in (exec_policy.get('zone_ratio_thresholds') or []) if x is not None]
        if len(zone_ratio_thresholds) >= 3 and zone_count >= 5:
            low_ratio_for_legend = float(zone_ratio_thresholds[1])
            normal_ratio_for_legend = float(zone_ratio_thresholds[2])
        elif len(zone_ratio_thresholds) >= 2:
            low_ratio_for_legend = float(zone_ratio_thresholds[0])
            normal_ratio_for_legend = float(zone_ratio_thresholds[1])
        else:
            low_ratio_for_legend = float(zone_multipliers.get('low_max', 0.93))
            normal_ratio_for_legend = float(zone_multipliers.get('normal_max', 1.07))
        low_max = float(low_ratio_for_legend) * baseline_product
        normal_max = float(normal_ratio_for_legend) * baseline_product

        if final_mode == 'qualitative':
            rx_matrix = zone_map.astype(np.float32, copy=False)
            stats = {
                'total_area_mu': round(float(np.count_nonzero(valid_mask)) * float(pixel_area_mu), 2),
                'zone_stats': zone_stats,
                'zone_pixel_counts': zone_pixel_counts,
            }
        else:
            # Current field execution prescription is quantized by strategy-defined zone_count.
            rx_matrix = rx_execution_quantized_mu.astype(np.float32, copy=False)
            stats = self._compute_statistics(rx_matrix, pixel_area_mu, stats_mask=valid_mask)
        n_stats = self._compute_n_statistics(np.asarray(core['n_ha'], dtype=np.float32), pixel_area_mu, stats_mask=valid_mask)
        recommendation_summary = {
            'n_target_kg_ha': round(float(core['n_target_kg_ha']), 2),
            'recommended_n_kg_ha': n_stats.get('avg_n_kg_ha', 0.0),
            'recommended_product_kg_mu': (
                round(float(stats.get('avg_fertilizer_per_mu', 0.0)), 2)
                if 'avg_fertilizer_per_mu' in stats
                else round(float(np.nanmean(rx_execution_quantized_mu[valid_mask])), 2)
            ),
            'recommended_product_kg_ha': (
                round(float(stats.get('avg_fertilizer_per_mu', 0.0)) * KG_MU_TO_KG_HA, 2)
                if 'avg_fertilizer_per_mu' in stats
                else round(float(np.nanmean(rx_execution_quantized_mu[valid_mask])) * KG_MU_TO_KG_HA, 2)
            ),
        }
        recommendation_units = {
            'n_target_kg_ha': 'kg N/ha',
            'recommended_n_kg_ha': 'kg N/ha',
            'recommended_product_kg_mu': 'kg/mu',
            'recommended_product_kg_ha': 'kg/ha',
        }

        diagnosis_layer = {
            'product_rx_continuous_kg_mu': {
                'kind': 'continuous',
                'summary': self._layer_summary(rx_continuous_mu, valid_mask),
            },
            'n_continuous_kg_ha': {
                'kind': 'continuous',
                'summary': self._layer_summary(rx_continuous_mu * np.float32(15.0 * resolved_n_fraction), valid_mask),
            },
            'conservation_guard': {
                'kind': 'scalar',
                'base_product_kg_mu': round(float(baseline_product), 6),
                'final_mean_kg_mu': (
                    round(float(core.get('conservation_final_mean_kg_mu')), 6)
                    if core.get('conservation_final_mean_kg_mu') is not None
                    else None
                ),
                'error_ratio': round(float(core.get('conservation_error', 0.0)), 8),
            },
            'stage_enhance_details': {
                'kind': 'config',
                'summary': core.get('stage_enhance_details') or {},
            },
            'nfoa_diagnostics': {
                'kind': 'debug',
                'summary': core.get('diagnostics') or {},
            },
            'crop_calibration': {
                'kind': 'config',
                'summary': dict((agronomy_snapshot or {}).get('crop_calibration') or {}),
            },
            'quality_mask_guard': {
                'kind': 'guard',
                'summary': quality_metrics,
            },
            'pixel_limit_guard': {
                'kind': 'guard',
                'summary': pixel_limit_guard,
            },
        }
        execution_layer = {
            'active': 'zone_id' if final_mode == 'qualitative' else 'rx_execution_quantized_mu',
            'available': ['rx_execution_quantized_mu', 'zone_id'],
            'zone_count': int(zone_count),
            'zone_pixel_counts': zone_pixel_counts,
            'zone_rates': dict(exec_policy.get('zone_mean_rates') or {}),
            'zone_labels': dict(exec_policy.get('zone_labels') or {}),
            'thresholds': {
                'low_max_ratio': round(float(low_ratio_for_legend), 4),
                'normal_max_ratio': round(float(normal_ratio_for_legend), 4),
            },
            'summary': {
                'zone_stats': zone_stats,
                'zone_pixel_counts': zone_pixel_counts,
            },
        }

        nodata_value = -9999.0
        rx_matrix = np.asarray(rx_matrix, dtype=np.float32)
        rx_matrix[~valid_mask] = np.float32(nodata_value)

        legend_config = {
            'kind': 'zone_id' if final_mode == 'qualitative' else 'dose_threshold',
            'base_product_kg_mu': round(float(baseline_product), 4),
            'thresholds': {
                'low_max': round(float(low_max), 4),
                'normal_max': round(float(normal_max), 4),
            },
            'zones': (
                [
                    {'id': 1, 'name': 'low', 'label': '较好区', 'color': '#2ecc71'},
                    {'id': 2, 'name': 'normal', 'label': '适中区', 'color': '#f1c40f'},
                    {'id': 3, 'name': 'high', 'label': '偏弱区', 'color': '#e74c3c'},
                ]
                if zone_count <= 3
                else [
                    {'id': 1, 'name': 'very_low', 'label': '高势区', 'color': '#27ae60'},
                    {'id': 2, 'name': 'low', 'label': '较好区', 'color': '#2ecc71'},
                    {'id': 3, 'name': 'normal', 'label': '适中区', 'color': '#f1c40f'},
                    {'id': 4, 'name': 'high', 'label': '偏弱区', 'color': '#e67e22'},
                    {'id': 5, 'name': 'very_high', 'label': '弱势区', 'color': '#e74c3c'},
                ]
            ),
        }

        out_meta.update(
            {
                'driver': 'GTiff',
                'height': int(out_image.shape[1]),
                'width': int(out_image.shape[2]),
                'transform': out_transform,
                'count': 1,
                'dtype': 'float32',
                'nodata': nodata_value,
            }
        )

        # ==================== 大疆专属：栅格重投影与无压缩导出 ====================
        logger.info('[Engine] 正在为大疆农机进行 WGS84 坐标重投影与无压缩处理...')

        # 1. 强制目标坐标系为 WGS84 经纬度 (大疆唯一指定防漂移坐标系)
        dst_crs = CRS.from_user_input('EPSG:4326')

        # 2. 计算重投影后的新矩阵大小和仿射变换参数
        transform, width, height = calculate_default_transform(
            src_crs, dst_crs, out_meta['width'], out_meta['height'], *cropped_bounds
        )

        # 3. 更新大疆友好的元数据
        out_meta.update(
            {
                'crs': dst_crs,
                'transform': transform,
                'width': width,
                'height': height,
                'dtype': 'float32',
                'compress': None,
                'tiled': False,
                'nodata': nodata_value,
            }
        )

        # 4. 创建目标矩阵并执行重投影
        # 必须使用最近邻插值，防止离散施肥值在重采样后被平滑。
        dst_matrix = np.full((height, width), np.float32(nodata_value), dtype=np.float32)
        reproject(
            source=rx_matrix,
            destination=dst_matrix,
            src_transform=out_transform,
            src_crs=src_crs,
            dst_transform=transform,
            dst_crs=dst_crs,
            src_nodata=nodata_value,
            dst_nodata=nodata_value,
            resampling=Resampling.nearest,
        )

        src_vals = rx_matrix[valid_mask & np.isfinite(rx_matrix) & (rx_matrix != np.float32(nodata_value))]
        dst_valid = np.isfinite(dst_matrix) & (dst_matrix != np.float32(nodata_value))
        dst_vals = dst_matrix[dst_valid]
        src_mean = float(np.mean(src_vals)) if src_vals.size > 0 else float('nan')
        dst_mean = float(np.mean(dst_vals)) if dst_vals.size > 0 else float('nan')
        reproj_error = (
            abs(dst_mean - src_mean) / abs(src_mean)
            if np.isfinite(src_mean) and abs(src_mean) > 1e-8 and np.isfinite(dst_mean)
            else 0.0
        )
        if reproj_error > 0.001:
            logger.warning(
                '[Engine] reprojection mean drift exceeds 0.1%%: err=%.6f src=%.6f dst=%.6f',
                reproj_error,
                src_mean,
                dst_mean,
            )
        diagnosis_layer['reprojection_guard'] = {
            'kind': 'scalar',
            'src_mean_kg_mu': round(float(src_mean), 6) if np.isfinite(src_mean) else None,
            'dst_mean_kg_mu': round(float(dst_mean), 6) if np.isfinite(dst_mean) else None,
            'error_ratio': round(float(reproj_error), 8),
        }

        # 5. 保存大疆标准 TIF
        with rasterio.open(output_tif_path, 'w', **out_meta) as dst:
            dst.write(dst_matrix, 1)

        # 5.0 导出后守恒复核：从最终文件回读均值，确保落盘后未引入额外偏移。
        export_mean = float('nan')
        export_error = 0.0
        try:
            with rasterio.open(output_tif_path) as exported:
                exported_arr = exported.read(1).astype(np.float32, copy=False)
            export_valid = np.isfinite(exported_arr) & (exported_arr != np.float32(nodata_value))
            if np.any(export_valid):
                export_mean = float(np.mean(exported_arr[export_valid]))
            if np.isfinite(src_mean) and abs(src_mean) > 1e-8 and np.isfinite(export_mean):
                export_error = abs(export_mean - src_mean) / abs(src_mean)
            if export_error > 0.001:
                logger.warning(
                    '[Engine] export mean drift exceeds 0.1%%: err=%.6f src=%.6f export=%.6f',
                    export_error,
                    src_mean,
                    export_mean,
                )
        except Exception as e:
            logger.warning('[Engine] export guard readback failed: %s', e)

        diagnosis_layer['export_guard'] = {
            'kind': 'scalar',
            'src_mean_kg_mu': round(float(src_mean), 6) if np.isfinite(src_mean) else None,
            'export_mean_kg_mu': round(float(export_mean), 6) if np.isfinite(export_mean) else None,
            'error_ratio': round(float(export_error), 8),
        }

        # 5.1 预览图单独导出（可视化专用，允许平滑重采样）
        preview_tif_path = output_tif_path.replace('.tif', '_preview.tif')
        try:
            preview_export_geotiff(
                data_float32=dst_matrix,
                transform=transform,
                crs=dst_crs,
                path=preview_tif_path,
                desired_gsd_m=2.0,
                max_pixels=1_000_000,
                compress='lzw',
            )
        except Exception as e:
            logger.warning('[Engine] preview geotiff export failed, fallback to execution tif for rendering: %s', e)
            preview_tif_path = ''

        # 6. 生成与执行层输出一致的 TFW/PRJ（统一走 file_utils 语义）
        tfw_path = output_tif_path.replace('.tif', '.tfw')
        prj_path = output_tif_path.replace('.tif', '.prj')
        zip_path = None
        save_tfw(transform, output_tif_path)
        save_prj(output_tif_path, CRS.from_epsg(4326).to_wkt())

        # 7. 仅定量模式打包大疆 ZIP，定性模式严禁导出农机作业包
        if final_mode == 'quantitative':
            zip_path = output_tif_path.replace('.tif', '_DJI_Prescription.zip')
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                zipf.write(output_tif_path, os.path.basename(output_tif_path))
                zipf.write(tfw_path, os.path.basename(tfw_path))
                zipf.write(prj_path, os.path.basename(prj_path))
            logger.info('[Engine] 📦 大疆处方图 (TIF ZIP) 打包完成: %s', os.path.basename(zip_path))
        else:
            zip_path = None
            logger.info('[Engine] 当前为定性分析模式 (qualitative)，跳过农机 ZIP 打包，prescription_zip_path=None。')

        cloud_publish = {'backend': 'local', 'cleanup_local': False, 'urls': {}}
        try:
            cloud_publish = publish_outputs(
                {
                    'prescription_tif': output_tif_path,
                    'preview_tif': preview_tif_path,
                    'prescription_zip': zip_path,
                }
            )
        except Exception as e:
            logger.warning('[Engine] publish outputs to object storage failed, fallback to local files: %s', e)
        # ==============================================================================

        return {
            'prescription_tif_path': output_tif_path,
            'preview_tif_path': preview_tif_path,
            'prescription_zip_path': zip_path,
            'statistics': stats,
            'nitrogen_statistics': n_stats,
            'recommendation_summary': recommendation_summary,
            'recommendation_units': recommendation_units,
            'fertilizer_type': str(fertilizer_type or 'urea').strip().lower() or 'urea',
            'nitrogen_percent': round(float(resolved_n_percent), 4),
            'index_type': str(core.get('primary_index') or 'ndre').upper(),
            'crop_strategy': str(core.get('crop_strategy') or ''),
            'primary_index_policy': dict(core.get('primary_index_policy') or {}),
            'stage': 'nfoa',
            'dat': int(dat),
            'crop_type': crop_key,
            'product_dose_kg_mu': round(float(baseline_product), 4),
            'n_target_kg_ha': round(float(core['n_target_kg_ha']), 4),
            'mode': final_mode,
            'allow_quant': allow_quant,
            'mode_decision': mode_decision,
            'agronomy_config_version': agronomy_snapshot.get('version'),
            'crop_calibration': dict((agronomy_snapshot or {}).get('crop_calibration') or {}),
            'agronomy_threshold_snapshot': agronomy_snapshot,
            'diagnosis_layer': diagnosis_layer,
            'execution_layer': execution_layer,
            'prescription_semantics': {
                'continuous_layer': 'rx_continuous_mu',
                'execution_layer': 'rx_execution_quantized_mu',
                'quantitative_note': f'当前执行处方为{int(zone_count)}档量化剂量，不是像素级连续输出。',
            },
            'legend_config': legend_config,
            'cloud_outputs': cloud_publish,
        }

