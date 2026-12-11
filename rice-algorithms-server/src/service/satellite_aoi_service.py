"""卫星 AOI 预览与田块提取业务编排。

路由层（http_routes.aoi_api）仅做入参绑定与 HTTP 包装。
"""
from __future__ import annotations

import json
import logging
import os
import time
import uuid
from typing import Any, Callable

import rasterio
from fastapi.concurrency import run_in_threadpool
from rasterio.crs import CRS
from rasterio.features import geometry_window
from rasterio.mask import mask as rio_mask
from rasterio.warp import transform_geom
from shapely.geometry import mapping as shp_mapping
from shapely.geometry import shape as shp_shape

from common.logging_utils import get_logger
from common.satellite_legacy_response import parse_tagged_error
from config.satellite_config import PrescriptionError, get_input_base, get_output_base, get_output_url_prefix
from utils.file_utils import build_zip_from_files
from service.satellite_progress_store import progress_manager as default_progress_manager
from service.satellite_payload_helpers import (
    collect_shapefile_sidecar_rels,
    resolve_sr_result_links,
)
from service.satellite_payload_helpers import make_payload_helpers
from service.satellite_upload_service import save_upload_file_async


class AoiServiceError(Exception):
    """AOI 业务失败，由 API 层映射为 HttpResponse.fail。"""

    def __init__(self, http_status: int, code: str, message: str):
        self.http_status = int(http_status)
        self.code = str(code)
        self.message = str(message)
        super().__init__(self.message)


def _parse_tagged(_deps: dict[str, Any] | None, exc: BaseException) -> tuple[str, str]:
    return parse_tagged_error(exc)


def _ctx(deps: dict[str, Any] | None = None) -> dict[str, Any]:
    """Assemble AOI runtime knobs; prefer deps overrides for tests."""
    deps = deps or {}
    from utils.raster import (
        aoi_max_preview_side,
        aoi_max_window_wh,
        aoi_preview_mode,
        aoi_retention_seconds,
        aoi_stage_dir,
        bounds_to_wgs84,
        estimate_preview_zoom_range,
        make_preview_rgb_u8,
        save_as_cog,
    )

    logger = deps.get("logger") or get_logger(__name__)
    output_base_str = str(deps.get("output_base_str") or get_output_base())
    output_url_prefix = str(deps.get("output_url_prefix") or get_output_url_prefix())
    helpers = make_payload_helpers(
        output_base_str=output_base_str,
        output_url_prefix=output_url_prefix,
        logger=logger,
    )
    return {
        "logger": logger,
        "progress_manager": deps.get("progress_manager") or default_progress_manager,
        "aoi_stage_dir": deps.get("aoi_stage_dir") or aoi_stage_dir,
        "save_upload_file_async": deps.get("save_upload_file_async") or save_upload_file_async,
        "make_preview_rgb_u8": deps.get("make_preview_rgb_u8") or make_preview_rgb_u8,
        "aoi_max_preview_side": deps.get("aoi_max_preview_side") or aoi_max_preview_side,
        "bounds_to_wgs84": deps.get("bounds_to_wgs84") or bounds_to_wgs84,
        "estimate_preview_zoom_range": deps.get("estimate_preview_zoom_range") or estimate_preview_zoom_range,
        "aoi_preview_mode": deps.get("aoi_preview_mode") or aoi_preview_mode,
        "save_as_cog": deps.get("save_as_cog") or save_as_cog,
        "aoi_retention_seconds": deps.get("aoi_retention_seconds") or aoi_retention_seconds,
        "aoi_max_window_wh": deps.get("aoi_max_window_wh") or aoi_max_window_wh,
        "prescription_error_cls": deps.get("prescription_error_cls") or PrescriptionError,
        "input_base_str": str(deps.get("input_base_str") or get_input_base()),
        "output_base_str": output_base_str,
        "output_url_prefix": output_url_prefix,
        "collect_shapefile_sidecar_rels": deps.get("collect_shapefile_sidecar_rels") or collect_shapefile_sidecar_rels,
        "resolve_sr_result_links": deps.get("resolve_sr_result_links") or resolve_sr_result_links,
        "download_url": deps.get("download_url") or helpers["download_url"],
    }


def get_preview_jpg_path(file_id: str, aoi_stage_dir: Callable[[str], str]) -> str:
    stage_dir = aoi_stage_dir(file_id)
    preview_path = os.path.join(stage_dir, 'preview.jpg')
    if not os.path.isfile(preview_path):
        raise AoiServiceError(404, 'NOT_FOUND', '预览文件不存在，可能已过期清理。')
    return preview_path


def get_preview_cog_path(file_id: str, aoi_stage_dir: Callable[[str], str]) -> str:
    stage_dir = aoi_stage_dir(file_id)
    meta_path = os.path.join(stage_dir, 'meta.json')
    if not os.path.isfile(meta_path):
        raise AoiServiceError(404, 'NOT_FOUND', 'file_id 不存在或已过期，请重新上传。')
    with open(meta_path, 'r', encoding='utf-8') as f:
        meta = json.load(f)
    if not bool(meta.get('cog_ready')):
        raise AoiServiceError(404, 'NOT_FOUND', '当前任务未生成 COG 预览。')

    cog_path = str(meta.get('cog_path') or '')
    if not cog_path or not os.path.isfile(cog_path):
        raise AoiServiceError(404, 'NOT_FOUND', 'COG 预览不存在，可能已过期。')
    return cog_path


def get_preview_tiles_meta(file_id: str, aoi_stage_dir: Callable[[str], str]) -> dict[str, Any]:
    stage_dir = aoi_stage_dir(file_id)
    meta_path = os.path.join(stage_dir, 'meta.json')
    if not os.path.isfile(meta_path):
        raise AoiServiceError(404, 'NOT_FOUND', 'file_id 不存在或已过期，请重新上传。')
    with open(meta_path, 'r', encoding='utf-8') as f:
        meta = json.load(f)
    if not bool(meta.get('cog_ready')):
        raise AoiServiceError(404, 'NOT_FOUND', '当前任务未生成 COG 瓦片预览。')
    return {
        'file_id': file_id,
        'tile_url_template': f'/api/aoi-preview-tiles/{file_id}/{{z}}/{{x}}/{{y}}.png',
        'cog_url': f'/api/aoi-preview-cog/{file_id}',
        'bounds': meta.get('bounds_wgs84') or [],
        'min_zoom': int(meta.get('tile_min_zoom') or 0),
        'max_zoom': int(meta.get('tile_max_zoom') or 18),
    }


async def render_preview_tile_png(
    file_id: str,
    z: int,
    x: int,
    y: int,
    *,
    aoi_stage_dir: Callable[[str], str],
    render_cog_tile_png: Callable[..., bytes],
) -> bytes:
    stage_dir = aoi_stage_dir(file_id)
    meta_path = os.path.join(stage_dir, 'meta.json')
    if not os.path.isfile(meta_path):
        raise AoiServiceError(404, 'NOT_FOUND', 'file_id 不存在或已过期，请重新上传。')
    with open(meta_path, 'r', encoding='utf-8') as f:
        meta = json.load(f)

    cog_path = str(meta.get('cog_path') or '')
    if not cog_path or not os.path.isfile(cog_path):
        raise AoiServiceError(404, 'NOT_FOUND', 'COG 预览不存在。')

    try:
        return await run_in_threadpool(render_cog_tile_png, cog_path, int(z), int(x), int(y), 256)
    except AoiServiceError:
        raise
    except Exception as e:
        raise AoiServiceError(500, 'INTERNAL_ERROR', f'瓦片渲染失败: {e}') from e


async def upload_preview_sr(
    *,
    image: Any,
    task_id: str,
    deps: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """保存大图并返回轻量预览与空间范围。"""
    c = _ctx(deps)
    logger = c["logger"]
    progress_manager = c["progress_manager"]
    aoi_stage_dir = c["aoi_stage_dir"]
    save_upload_file_async = c["save_upload_file_async"]
    make_preview_rgb_u8 = c["make_preview_rgb_u8"]
    aoi_max_preview_side = c["aoi_max_preview_side"]
    bounds_to_wgs84 = c["bounds_to_wgs84"]
    estimate_preview_zoom_range = c["estimate_preview_zoom_range"]
    aoi_preview_mode = c["aoi_preview_mode"]
    save_as_cog = c["save_as_cog"]
    aoi_retention_seconds = c["aoi_retention_seconds"]
    prescription_error_cls = c["prescription_error_cls"]
    deps = deps or {}

    try:
        file_id = uuid.uuid4().hex
        stage_dir = aoi_stage_dir(file_id)
        os.makedirs(stage_dir, exist_ok=True)

        src_name = os.path.basename(image.filename or '') or f'{file_id}.tif'
        src_path = os.path.join(stage_dir, src_name)
        cog_path = os.path.join(stage_dir, 'preview_cog.tif')
        preview_path = os.path.join(stage_dir, 'preview.jpg')
        meta_path = os.path.join(stage_dir, 'meta.json')

        await save_upload_file_async(image, src_path)

        with rasterio.open(src_path) as src:
            preview_rgb = make_preview_rgb_u8(src, max_side=aoi_max_preview_side())
            bounds_wgs84 = bounds_to_wgs84(src.bounds, src.crs)
            min_zoom, max_zoom = estimate_preview_zoom_range(bounds_wgs84, int(src.width), int(src.height))
            meta = {
                'file_id': file_id,
                'source_path': src_path,
                'cog_path': cog_path,
                'preview_path': preview_path,
                'source_filename': src_name,
                'crs': str(src.crs) if src.crs else '',
                'bounds_wgs84': bounds_wgs84,
                'width': int(src.width),
                'height': int(src.height),
                'tile_min_zoom': int(min_zoom),
                'tile_max_zoom': int(max_zoom),
                'created_at': int(time.time()),
            }

        from PIL import Image

        Image.fromarray(preview_rgb).save(preview_path, format='JPEG', quality=88)
        cog_ready = False
        cog_error = ''
        if aoi_preview_mode() in ('hybrid', 'tiles'):
            try:
                save_as_cog(src_path, cog_path)
                cog_ready = os.path.isfile(cog_path)
            except Exception as cog_ex:
                cog_error = str(cog_ex)
                logger.warning('AOI COG conversion failed (fallback to image preview): %s', cog_ex)

        meta['cog_ready'] = bool(cog_ready)
        if cog_error:
            meta['cog_error'] = cog_error
        with open(meta_path, 'w', encoding='utf-8') as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

        progress_manager.update(task_id, progress=100, message='轻量预览上传完成')
        progress_manager.finish(task_id, {'file_id': file_id})
        return {
            'task_id': task_id,
            'file_id': file_id,
            'preview_url': f'/api/aoi-preview/{file_id}',
            'preview_mode': 'tiles' if cog_ready else 'image',
            'tile_url_template': f'/api/aoi-preview-tiles/{file_id}/{{z}}/{{x}}/{{y}}.png' if cog_ready else '',
            'cog_url': f'/api/aoi-preview-cog/{file_id}' if cog_ready else '',
            'tile_bounds': bounds_wgs84,
            'tile_min_zoom': int(meta['tile_min_zoom']),
            'tile_max_zoom': int(meta['tile_max_zoom']),
            'bounds': bounds_wgs84,
            'crs': meta['crs'],
            'width': meta['width'],
            'height': meta['height'],
            'retention_seconds': aoi_retention_seconds(),
            'cog_ready': bool(cog_ready),
            'cog_error': cog_error,
        }
    except AoiServiceError:
        raise
    except prescription_error_cls as e:
        code, msg = _parse_tagged(deps, e)
        raise AoiServiceError(400, code, msg) from e
    except ValueError as e:
        code, msg = _parse_tagged(deps, e)
        raise AoiServiceError(400, code, msg) from e
    except Exception as e:
        logger.exception('AOI 预览上传失败: %s', e)
        raise AoiServiceError(500, 'INTERNAL_ERROR', f'上传失败: {e}') from e


async def extract_boundary_sr_aoi(
    req: Any,
    *,
    task_id: str,
    deps: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """按 AOI 局部读取 + SR/SAM 提取。"""
    c = _ctx(deps)
    logger = c["logger"]
    progress_manager = c["progress_manager"]
    aoi_stage_dir = c["aoi_stage_dir"]
    aoi_max_window_wh = c["aoi_max_window_wh"]
    output_base_str = c["output_base_str"]
    output_url_prefix = c["output_url_prefix"]
    collect_shapefile_sidecar_rels = c["collect_shapefile_sidecar_rels"]
    resolve_sr_result_links = c["resolve_sr_result_links"]
    download_url = c["download_url"]
    prescription_error_cls = c["prescription_error_cls"]
    deps = deps or {}

    try:
        fmt = str(req.export_format or 'geojson').strip().lower()
        if fmt not in ('shp', 'geojson'):
            raise AoiServiceError(400, 'PARAM_INVALID', "export_format 必须是 'shp' 或 'geojson'")

        stage_dir = aoi_stage_dir(req.file_id)
        meta_path = os.path.join(stage_dir, 'meta.json')
        if not os.path.isfile(meta_path):
            raise AoiServiceError(404, 'NOT_FOUND', 'file_id 不存在或已过期，请重新上传。')
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta = json.load(f)

        src_path = str(meta.get('source_path') or '')
        if not src_path or not os.path.isfile(src_path):
            raise AoiServiceError(404, 'NOT_FOUND', '原始影像不存在或已清理，请重新上传。')

        aoi_geo = req.aoi_geojson
        if isinstance(aoi_geo, dict) and str(aoi_geo.get('type', '')).lower() == 'feature':
            aoi_geo = aoi_geo.get('geometry') or {}
        if isinstance(aoi_geo, dict) and str(aoi_geo.get('type', '')).lower() == 'featurecollection':
            feats = aoi_geo.get('features') or []
            aoi_geo = (feats[0] or {}).get('geometry') if feats else {}
        aoi_obj = shp_shape(aoi_geo)
        if aoi_obj.is_empty:
            raise AoiServiceError(400, 'PARAM_INVALID', 'AOI 几何为空。')

        output_dir = os.path.join(output_base_str, f'sr_task_{task_id}')
        os.makedirs(output_dir, exist_ok=True)
        aoi_tif_path = os.path.join(output_dir, f'{req.file_id}_aoi_crop.tif')

        with rasterio.open(src_path) as src:
            src_crs = src.crs
            if src_crs is None:
                raise AoiServiceError(400, 'PARAM_INVALID', '输入影像缺少 CRS，无法执行 AOI 坐标转换。')

            aoi_geom_in_src = transform_geom(CRS.from_epsg(4326), src_crs, shp_mapping(aoi_obj), precision=9)

            try:
                win = geometry_window(src, [aoi_geom_in_src], pad_x=0, pad_y=0)
            except Exception:
                raise AoiServiceError(400, 'PARAM_INVALID', 'AOI 与影像无重叠，请重新框选。')

            max_w, max_h = aoi_max_window_wh()
            if int(win.width) > max_w or int(win.height) > max_h:
                raise AoiServiceError(
                    400,
                    'PARAM_INVALID',
                    f'您框选的区域过大（约 {int(win.width)}x{int(win.height)} 像素），请缩小范围后重试。',
                )

            crop_data, crop_transform = rio_mask(src, [aoi_geom_in_src], crop=True, nodata=src.nodata)
            if crop_data.size <= 0 or crop_data.shape[1] <= 0 or crop_data.shape[2] <= 0:
                raise AoiServiceError(400, 'PARAM_INVALID', 'AOI 裁剪结果为空，请重新框选。')

            profile = src.profile.copy()
            profile.update(
                {
                    'height': int(crop_data.shape[1]),
                    'width': int(crop_data.shape[2]),
                    'transform': crop_transform,
                    'count': int(crop_data.shape[0]),
                }
            )
            with rasterio.open(aoi_tif_path, 'w', **profile) as dst:
                dst.write(crop_data)

        from algorithm.satellite.vector_extraction import process_sr_and_extract_vector

        result_paths = await run_in_threadpool(
            process_sr_and_extract_vector,
            input_tif=aoi_tif_path,
            output_dir=output_dir,
            scale_factor=max(1, int(req.scale_factor)),
            regularization_preset=str(req.regularization_preset or 'standard'),
            opening_iterations=int(req.opening_iterations),
            min_area_ratio=float(req.min_area_ratio),
            max_area_ratio=float(req.max_area_ratio),
            compactness_min=float(req.compactness_min),
            elongation_max=float(req.elongation_max),
            rectangularity_min=float(req.rectangularity_min),
            edge_texture_factor=float(req.edge_texture_factor),
            veg_mask_percentile=req.veg_mask_percentile,
            sam_veg_keep_ratio=req.sam_veg_keep_ratio,
        )

        links = resolve_sr_result_links(
            result_paths,
            output_base_str=output_base_str,
            output_url_prefix=output_url_prefix,
        )
        sr_tif_rel = links.get('sr_tif_rel') or ''
        shp_rel = links.get('shp_rel') or ''
        geojson_rel = links.get('geojson_rel') or ''
        diag_geojson_rel = links.get('diag_geojson_rel') or ''
        if not sr_tif_rel or not geojson_rel:
            raise prescription_error_cls('AOI_OUTPUT_PATH_INVALID', 'AOI 提取产物路径异常，无法生成下载链接。')

        boundary_download_url = ''
        shp_zip_url = ''
        if fmt == 'shp':
            shp_rels = collect_shapefile_sidecar_rels(output_dir, str(result_paths.get('boundary_shp_path') or ''))
            if not shp_rels:
                raise prescription_error_cls('AOI_SHAPEFILE_SIDECAR_MISSING', '未找到 Shapefile 侧车文件，无法打包。')
            zip_rel = f'sr_task_{task_id}/boundary_shapefile.zip'
            zip_abs = os.path.join(output_base_str, zip_rel.replace('/', os.sep))
            build_zip_from_files(output_dir, sorted(set(shp_rels)), zip_abs)
            boundary_download_url = download_url(zip_rel)
            shp_zip_url = download_url(zip_rel)
        else:
            boundary_download_url = download_url(geojson_rel)

        data = {
            'task_id': task_id,
            'file_id': req.file_id,
            'aoi_window_size': {'width': int(win.width), 'height': int(win.height)},
            'scale_factor': int(result_paths.get('scale_factor') or req.scale_factor),
            'requested_scale_factor': int(result_paths.get('requested_scale_factor') or req.scale_factor),
            'sr_cap_applied': bool(result_paths.get('sr_cap_applied', False)),
            'regularization_preset': str(result_paths.get('regularization_preset') or req.regularization_preset),
            'opening_iterations': int(result_paths.get('opening_iterations') or req.opening_iterations),
            'min_area_ratio': float(result_paths.get('min_area_ratio') or req.min_area_ratio),
            'max_area_ratio': float(result_paths.get('max_area_ratio') or req.max_area_ratio),
            'compactness_min': float(result_paths.get('compactness_min') or req.compactness_min),
            'elongation_max': float(result_paths.get('elongation_max') or req.elongation_max),
            'rectangularity_min': float(result_paths.get('rectangularity_min') or req.rectangularity_min),
            'edge_texture_factor': float(result_paths.get('edge_texture_factor') or req.edge_texture_factor),
            'veg_mask_percentile': float(result_paths.get('veg_mask_percentile') or 60.0),
            'sam_veg_keep_ratio': float(result_paths.get('sam_veg_keep_ratio') or 0.50),
            'veg_threshold_value': result_paths.get('veg_threshold_value'),
            'scene_profile_source': str(result_paths.get('scene_profile_source') or ''),
            'scene_profile': str(result_paths.get('scene_profile') or ''),
            'scene_profile_label': str(result_paths.get('scene_profile_label') or ''),
            'scene_profile_reason': str(result_paths.get('scene_profile_reason') or ''),
            'scene_threshold_mode': str(result_paths.get('scene_threshold_mode') or ''),
            'scene_month_detected': result_paths.get('scene_month_detected'),
            'scene_mean_greenness': result_paths.get('scene_mean_greenness'),
            'auto_veg_mask_percentile': result_paths.get('auto_veg_mask_percentile'),
            'auto_sam_veg_keep_ratio': result_paths.get('auto_sam_veg_keep_ratio'),
            'export_format': fmt,
            'field_count': int(result_paths.get('field_count') or 0),
            'sam_enabled': bool(result_paths.get('sam_enabled', False)),
            'sam_message': str(result_paths.get('sam_message', '')),
            'sam_filter_stats': result_paths.get('sam_filter_stats') or {},
            'farmland_prior_pixels': int(result_paths.get('farmland_prior_pixels') or 0),
            'valid_pixels': int(result_paths.get('valid_pixels') or 0),
            'sr_tif_url': links.get('sr_tif_url') or download_url(sr_tif_rel),
            'boundary_download_url': boundary_download_url,
            'preview_geojson_url': links.get('geojson_url') or download_url(geojson_rel),
            'diagnostic_geojson_url': links.get('diag_geojson_url') or download_url(diag_geojson_rel),
            'diagnostic_enabled': bool(diag_geojson_rel),
            'diagnostic_reason_counts': result_paths.get('diagnostic_reason_counts') or {},
            'boundary_shp_zip_url': shp_zip_url,
            'boundary_shp_url': links.get('shp_url') or download_url(shp_rel),
            'boundary_geojson_url': links.get('geojson_url') or download_url(geojson_rel),
        }
        progress_manager.update(task_id, progress=100, message='AOI 局部提取完成')
        progress_manager.finish(task_id, data)
        return data
    except AoiServiceError:
        raise
    except prescription_error_cls as e:
        code, msg = _parse_tagged(deps, e)
        logger.warning('AOI 提取参数/数据错误: %s', msg)
        raise AoiServiceError(400, code, f'处理失败: {msg}') from e
    except ValueError as e:
        code, msg = _parse_tagged(deps, e)
        logger.warning('AOI 提取参数/数据错误: %s', msg)
        raise AoiServiceError(400, code, f'处理失败: {msg}') from e
    except Exception as e:
        logger.exception('AOI 提取任务失败: %s', e)
        raise AoiServiceError(500, 'INTERNAL_ERROR', f'处理失败: {e}') from e


async def extract_boundary_sr(
    *,
    image: Any,
    task_id: str,
    scale_factor: int,
    export_format: str,
    regularization_preset: str,
    opening_iterations: int,
    min_area_ratio: float,
    max_area_ratio: float,
    compactness_min: float,
    elongation_max: float,
    rectangularity_min: float,
    edge_texture_factor: float,
    veg_mask_percentile: float | None,
    sam_veg_keep_ratio: float | None,
    deps: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """上传影像后执行超分增强与边界提取。"""
    c = _ctx(deps)
    logger = c["logger"]
    save_upload_file_async = c["save_upload_file_async"]
    input_base_str = c["input_base_str"]
    output_base_str = c["output_base_str"]
    output_url_prefix = c["output_url_prefix"]
    collect_shapefile_sidecar_rels = c["collect_shapefile_sidecar_rels"]
    resolve_sr_result_links = c["resolve_sr_result_links"]
    download_url = c["download_url"]
    prescription_error_cls = c["prescription_error_cls"]
    deps = deps or {}

    sf = max(1, min(int(scale_factor), 16))
    preset = str(regularization_preset or 'standard').strip().lower()
    if preset not in ('conservative', 'standard', 'aggressive'):
        preset = 'standard'
    opening_iter = max(0, min(int(opening_iterations), 8))
    area_ratio = min(max(float(min_area_ratio), 0.0), 0.5)
    sam_max_area_ratio = min(max(float(max_area_ratio), 0.02), 0.30)
    compactness_thr = min(max(float(compactness_min), 0.02), 0.60)
    elongation_thr = max(float(elongation_max), 1.1)
    rectangularity_thr = min(max(float(rectangularity_min), 0.05), 0.95)
    edge_texture_thr_factor = min(max(float(edge_texture_factor), 0.30), 1.20)
    fmt = str(export_format or 'shp').strip().lower()
    if fmt not in ('shp', 'geojson'):
        raise AoiServiceError(400, 'PARAM_INVALID', "export_format 必须是 'shp' 或 'geojson'")

    input_dir = os.path.join(input_base_str, f'sr_task_{task_id}')
    output_dir = os.path.join(output_base_str, f'sr_task_{task_id}')
    os.makedirs(input_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)

    img_path = os.path.join(input_dir, os.path.basename(image.filename) or f'{task_id}_raw.tif')
    await save_upload_file_async(image, img_path)

    try:
        from algorithm.satellite.vector_extraction import process_sr_and_extract_vector

        result_paths = await run_in_threadpool(
            process_sr_and_extract_vector,
            input_tif=img_path,
            output_dir=output_dir,
            scale_factor=sf,
            regularization_preset=preset,
            opening_iterations=opening_iter,
            min_area_ratio=area_ratio,
            max_area_ratio=sam_max_area_ratio,
            compactness_min=compactness_thr,
            elongation_max=elongation_thr,
            rectangularity_min=rectangularity_thr,
            edge_texture_factor=edge_texture_thr_factor,
            veg_mask_percentile=veg_mask_percentile,
            sam_veg_keep_ratio=sam_veg_keep_ratio,
        )

        links = resolve_sr_result_links(
            result_paths,
            output_base_str=output_base_str,
            output_url_prefix=output_url_prefix,
        )
        sr_tif_rel = links.get('sr_tif_rel') or ''
        shp_rel = links.get('shp_rel') or ''
        geojson_rel = links.get('geojson_rel') or ''
        diag_geojson_rel = links.get('diag_geojson_rel') or ''
        if not sr_tif_rel:
            raise prescription_error_cls('OUTPUT_PATH_OUTSIDE_BASE', '输出文件未落在系统输出目录内，无法生成下载链接。')
        if not geojson_rel:
            raise prescription_error_cls('AOI_GEOJSON_OUTPUT_MISSING', '未生成 GeoJSON 预览输出，无法在地图上展示提取边界。')
        if fmt == 'shp' and not shp_rel:
            raise prescription_error_cls('AOI_SHAPEFILE_OUTPUT_MISSING', '未生成 Shapefile 输出，无法提供下载链接。')

        boundary_download_url = ''
        shp_zip_url = ''
        if fmt == 'shp':
            shp_rels = collect_shapefile_sidecar_rels(output_dir, str(result_paths.get('boundary_shp_path') or ''))
            if not shp_rels:
                raise prescription_error_cls('AOI_SHAPEFILE_SIDECAR_MISSING', 'Shapefile 侧车文件不存在，无法打包。')

            zip_rel = f'sr_task_{task_id}/boundary_shapefile.zip'
            zip_abs = os.path.join(output_base_str, zip_rel.replace('/', os.sep))
            build_zip_from_files(output_dir, sorted(set(shp_rels)), zip_abs)
            boundary_download_url = download_url(zip_rel)
            shp_zip_url = download_url(zip_rel)
        else:
            boundary_download_url = download_url(geojson_rel)

        return {
            'task_id': task_id,
            'scale_factor': int(result_paths.get('scale_factor') or sf),
            'requested_scale_factor': int(result_paths.get('requested_scale_factor') or sf),
            'sr_cap_applied': bool(result_paths.get('sr_cap_applied', False)),
            'regularization_preset': str(result_paths.get('regularization_preset') or preset),
            'opening_iterations': int(result_paths.get('opening_iterations') or opening_iter),
            'min_area_ratio': float(result_paths.get('min_area_ratio') or area_ratio),
            'max_area_ratio': float(result_paths.get('max_area_ratio') or sam_max_area_ratio),
            'compactness_min': float(result_paths.get('compactness_min') or compactness_thr),
            'elongation_max': float(result_paths.get('elongation_max') or elongation_thr),
            'rectangularity_min': float(result_paths.get('rectangularity_min') or rectangularity_thr),
            'edge_texture_factor': float(result_paths.get('edge_texture_factor') or edge_texture_thr_factor),
            'veg_mask_percentile': float(result_paths.get('veg_mask_percentile') or 60.0),
            'sam_veg_keep_ratio': float(result_paths.get('sam_veg_keep_ratio') or 0.50),
            'veg_threshold_value': result_paths.get('veg_threshold_value'),
            'scene_profile_source': str(result_paths.get('scene_profile_source') or ''),
            'scene_profile': str(result_paths.get('scene_profile') or ''),
            'scene_profile_label': str(result_paths.get('scene_profile_label') or ''),
            'scene_profile_reason': str(result_paths.get('scene_profile_reason') or ''),
            'scene_threshold_mode': str(result_paths.get('scene_threshold_mode') or ''),
            'scene_month_detected': result_paths.get('scene_month_detected'),
            'scene_mean_greenness': result_paths.get('scene_mean_greenness'),
            'auto_veg_mask_percentile': result_paths.get('auto_veg_mask_percentile'),
            'auto_sam_veg_keep_ratio': result_paths.get('auto_sam_veg_keep_ratio'),
            'export_format': fmt,
            'field_count': int(result_paths.get('field_count') or 0),
            'sam_enabled': bool(result_paths.get('sam_enabled', False)),
            'sam_message': str(result_paths.get('sam_message', '')),
            'sam_filter_stats': result_paths.get('sam_filter_stats') or {},
            'farmland_prior_pixels': int(result_paths.get('farmland_prior_pixels') or 0),
            'valid_pixels': int(result_paths.get('valid_pixels') or 0),
            'sr_tif_url': links.get('sr_tif_url') or download_url(sr_tif_rel),
            'boundary_download_url': boundary_download_url,
            'preview_geojson_url': links.get('geojson_url') or download_url(geojson_rel),
            'diagnostic_geojson_url': links.get('diag_geojson_url') or download_url(diag_geojson_rel),
            'diagnostic_enabled': bool(diag_geojson_rel),
            'diagnostic_reason_counts': result_paths.get('diagnostic_reason_counts') or {},
            'boundary_shp_zip_url': shp_zip_url,
            'boundary_shp_url': links.get('shp_url') or download_url(shp_rel),
            'boundary_geojson_url': links.get('geojson_url') or download_url(geojson_rel),
        }
    except AoiServiceError:
        raise
    except prescription_error_cls as e:
        code, msg = _parse_tagged(deps, e)
        logger.warning('提取边界超分任务参数/数据错误: %s', msg)
        raise AoiServiceError(400, code, f'处理失败: {msg}') from e
    except ValueError as e:
        code, msg = _parse_tagged(deps, e)
        logger.warning('提取边界超分任务参数/数据错误: %s', msg)
        raise AoiServiceError(400, code, f'处理失败: {msg}') from e
    except Exception as e:
        logger.exception('提取边界超分任务失败: %s', e)
        raise AoiServiceError(500, 'INTERNAL_ERROR', f'处理失败: {e}') from e
