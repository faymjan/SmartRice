"""处方图生成服务函数（供网页后端调用）"""
import os
import json
import time
import numpy as np
import rasterio
import geopandas as gpd
from rasterio.warp import transform_bounds
from shapely.geometry import box

from config.agronomy_config import get_agronomy_config_snapshot, normalize_crop_type
from config.satellite_config import PrescriptionError
from algorithm.satellite.rx_engine import PrescriptionEngine
from utils.file_utils import (
    make_output_dir,
    save_float32_geotiff_for_dji,
    apply_colormap,
    crop_multi_band_by_field_boundary, detect_band_order, save_analysis_metadata,
    save_tfw, save_prj, WGS84_WKT,
)
from algorithm.satellite.domain.processing import (
    calculate_ndre, calculate_rvi, calculate_cire, calculate_osavi,
    compute_agb_from_rgb, compute_pnc_from_rgb, compute_nni_from_agb_pnc,
    apply_display_super_resolution,
)
from typing import Dict, Any, List, Tuple
# 新增用于保存预览 PNG 的依赖
import matplotlib

# 强制使用非 GUI 后端，避免在线程中生成图像时触发 Qt/GUI 警告或卡死
try:
    matplotlib.use('Agg')
except Exception:
    pass

import matplotlib.pyplot
from pathlib import Path
import logging
from common.logging_utils import get_logger
from config.satellite_config import APP_LOGGER_NAMESPACE

APP_LOGGER = get_logger(f"{APP_LOGGER_NAMESPACE}.prescription_service")


# ...existing code...

def safe_gaussian_filter(data: np.ndarray, mask: np.ndarray, sigma: float = 1.5) -> np.ndarray:
    from algorithm.satellite.domain.prescription_algo_helpers import safe_gaussian_filter as _delegate

    return _delegate(data, mask, sigma)


def fast_safe_gaussian_filter(data: np.ndarray, mask: np.ndarray, sigma=1.5, downscale_factor=4):
    from algorithm.satellite.domain.prescription_algo_helpers import fast_safe_gaussian_filter as _delegate

    return _delegate(data, mask, sigma=sigma, downscale_factor=downscale_factor)


def _build_sam_generator():
    """Compatibility wrapper for legacy callers; runtime moved to sam_runtime."""
    import sam_runtime

    return sam_runtime.build_sam_generator()


def generate_prescription_service(
    input_tif: str,
    output_tif: str,
    fertilizer_type: str = 'urea',
    nitrogen_percent: float | None = None,
    dat: int = 30,
    product_dose_kg_mu: float | None = None,
    ns_kg_ha: float = 100.0,
    output_mode: str = 'quantitative',
    crop_geojson: dict | None = None,
    band_mapping: dict[str, int] | None = None,
    scene_month_hint: int | None = None,
    crop_type: str = 'rice',
    quality_decision: dict | None = None,
    region_code: str | None = None,
) -> Dict[str, Any]:
    """Deprecated compatibility layer: forwards to PrescriptionEngine unified production kernel."""
    input_path = os.path.realpath(os.path.abspath(input_tif))
    output_path = os.path.realpath(os.path.abspath(output_tif))

    with rasterio.open(input_path) as src:
        if not src.crs:
            raise PrescriptionError('INPUT_CRS_MISSING', '输入影像缺少 CRS，无法生成处方。')
        count = int(src.count)
        if count < 3:
            raise PrescriptionError('BAND_COUNT_INSUFFICIENT', '输入影像至少需要三个波段（red/rededge/nir）才能生成处方。')

        if band_mapping is not None:
            try:
                red_idx = int(band_mapping['red'])
                rededge_idx = int(band_mapping['rededge'])
                nir_idx = int(band_mapping['nir'])
            except Exception as e:
                raise PrescriptionError('BAND_MAPPING_INVALID', 'band_mapping 必须包含 red/rededge/nir 的整数索引。') from e
            if (
                red_idx <= 0
                or rededge_idx <= 0
                or nir_idx <= 0
                or red_idx > count
                or rededge_idx > count
                or nir_idx > count
            ):
                raise PrescriptionError('BAND_MAPPING_INVALID', 'band_mapping 波段索引超出影像波段范围。')
            normalized_mapping = {'red': red_idx, 'rededge': rededge_idx, 'nir': nir_idx}
            band_mapping = normalized_mapping
        else:
            tags = detect_band_order(input_path)
            upper_tags = [str(t or '').strip().upper() for t in tags]
            if 'R' in upper_tags and 'RE' in upper_tags and 'NIR' in upper_tags:
                band_mapping = {
                    'red': upper_tags.index('R') + 1,
                    'rededge': upper_tags.index('RE') + 1,
                    'nir': upper_tags.index('NIR') + 1,
                }
            elif count == 3:
                # Fallback for unlabeled STAC clips saved as [red, rededge, nir].
                band_mapping = {'red': 1, 'rededge': 2, 'nir': 3}
            else:
                raise PrescriptionError('BAND_IDENTIFY_FAILED', '未识别到 RED/RE/NIR，正式处方不再降级到双波段。')

        bounds_wgs84 = transform_bounds(src.crs, 'EPSG:4326', *src.bounds, densify_pts=21)

    full_aoi_geojson = {
        'type': 'Polygon',
        'coordinates': [[
            [bounds_wgs84[0], bounds_wgs84[1]],
            [bounds_wgs84[2], bounds_wgs84[1]],
            [bounds_wgs84[2], bounds_wgs84[3]],
            [bounds_wgs84[0], bounds_wgs84[3]],
            [bounds_wgs84[0], bounds_wgs84[1]],
        ]],
    }

    crop_key = normalize_crop_type(crop_type)
    engine = PrescriptionEngine(temp_dir=os.path.dirname(output_path) or '.')
    output_stem = os.path.splitext(os.path.basename(output_path))[0]
    nitrogen_fraction = float(engine._resolve_nitrogen_percent(fertilizer_type, nitrogen_percent)) / 100.0
    baseline_product_kg_mu = float(product_dose_kg_mu) if product_dose_kg_mu is not None else ((float(ns_kg_ha) / nitrogen_fraction) / 15.0)
    aoi_geojson = crop_geojson if isinstance(crop_geojson, dict) else full_aoi_geojson
    agronomy_snapshot = get_agronomy_config_snapshot(int(dat), crop_type=crop_key, region_code=region_code)
    engine_result = engine.process_and_generate_prescription(
        input_path,
        output_stem,
        aoi_geojson,
        band_mapping=band_mapping,
        fertilizer_type=fertilizer_type,
        nitrogen_percent=nitrogen_percent,
        dat=int(dat),
        crop_type=crop_key,
        product_dose_kg_mu=float(baseline_product_kg_mu),
        output_mode=str(output_mode or 'quantitative').strip().lower() or 'quantitative',
        scene_month_hint=(int(scene_month_hint) if scene_month_hint is not None else None),
        agronomy_snapshot=agronomy_snapshot,
        quality_decision=quality_decision,
    )
    generated_tif = os.path.realpath(engine_result.get('prescription_tif_path') or '')
    if not generated_tif or not os.path.exists(generated_tif):
        raise PrescriptionError('OUTPUT_NOT_GENERATED', 'Prescription engine did not generate outputs tif.')

    if generated_tif != output_path:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(generated_tif, 'rb') as src_f, open(output_path, 'wb') as dst_f:
            dst_f.write(src_f.read())

    return {
        'status': 'success',
        'output_file': output_path,
        'preview_file': engine_result.get('preview_tif_path'),
        'statistics': engine_result.get('statistics') or {},
        'nitrogen_statistics': engine_result.get('nitrogen_statistics') or {},
        'recommendation_summary': engine_result.get('recommendation_summary') or {},
        'recommendation_units': engine_result.get('recommendation_units') or {},
        'index_type': engine_result.get('index_type', 'NDRE'),
        'crop_strategy': engine_result.get('crop_strategy') or '',
        'primary_index_policy': engine_result.get('primary_index_policy') or {},
        'mode': engine_result.get('mode') or str(output_mode or 'quantitative').strip().lower() or 'quantitative',
        'allow_quant': bool(engine_result.get('allow_quant', True)),
        'crop_type': engine_result.get('crop_type', crop_key),
        'mode_decision': engine_result.get('mode_decision') or {},
        'crop_calibration': engine_result.get('crop_calibration') or {},
        'agronomy_config_version': engine_result.get('agronomy_config_version'),
        'agronomy_threshold_snapshot': engine_result.get('agronomy_threshold_snapshot') or {},
        'diagnosis_layer': engine_result.get('diagnosis_layer') or {},
        'execution_layer': engine_result.get('execution_layer') or {},
        'prescription_semantics': engine_result.get('prescription_semantics') or {},
        'prescription_zip_path': engine_result.get('prescription_zip_path'),
        'cloud_outputs': engine_result.get('cloud_outputs') or {},
        'n_target_kg_ha': engine_result.get('n_target_kg_ha'),
        'legend_config': engine_result.get('legend_config') or {},
        'product_dose_kg_mu': engine_result.get('product_dose_kg_mu'),
    }


def get_sam_generator():
    """Compatibility wrapper for legacy callers; runtime moved to sam_runtime."""
    import sam_runtime

    return sam_runtime.get_sam_generator()


def _process_sr_and_extract_vector_legacy_impl(
    input_tif: str,
    output_dir: str,
    scale_factor: int = 4,
    regularization_preset: str = 'standard',
    opening_iterations: int = 3,
    min_area_ratio: float = 0.01,
    max_area_ratio: float = 0.30,
    compactness_min: float = 0.12,
    elongation_max: float = 8.0,
    rectangularity_min: float = 0.30,
    edge_texture_factor: float = 0.65,
    veg_mask_percentile: float | None = None,
    sam_veg_keep_ratio: float | None = None,
    output_format: str = 'shp',
) -> dict[str, Any]:
    """Compatibility shim: delegate legacy vector extraction implementation to `vector_extraction`."""
    from algorithm.satellite.vector_extraction import _process_sr_and_extract_vector_impl

    return _process_sr_and_extract_vector_impl(
        input_tif=input_tif,
        output_dir=output_dir,
        scale_factor=scale_factor,
        regularization_preset=regularization_preset,
        opening_iterations=opening_iterations,
        min_area_ratio=min_area_ratio,
        max_area_ratio=max_area_ratio,
        compactness_min=compactness_min,
        elongation_max=elongation_max,
        rectangularity_min=rectangularity_min,
        edge_texture_factor=edge_texture_factor,
        veg_mask_percentile=veg_mask_percentile,
        sam_veg_keep_ratio=sam_veg_keep_ratio,
        output_format=output_format,
    )


def process_sr_and_extract_vector(
    input_tif: str,
    output_dir: str,
    scale_factor: int = 4,
    regularization_preset: str = 'standard',
    opening_iterations: int = 3,
    min_area_ratio: float = 0.01,
    max_area_ratio: float = 0.30,
    compactness_min: float = 0.12,
    elongation_max: float = 8.0,
    rectangularity_min: float = 0.30,
    edge_texture_factor: float = 0.65,
    veg_mask_percentile: float | None = None,
    sam_veg_keep_ratio: float | None = None,
    output_format: str = 'shp',
) -> dict[str, Any]:
    """Compatibility wrapper: delegate SR/SAM vector extraction to dedicated module."""
    from algorithm.satellite.vector_extraction import process_sr_and_extract_vector as _delegate

    return _delegate(
        input_tif=input_tif,
        output_dir=output_dir,
        scale_factor=scale_factor,
        regularization_preset=regularization_preset,
        opening_iterations=opening_iterations,
        min_area_ratio=min_area_ratio,
        max_area_ratio=max_area_ratio,
        compactness_min=compactness_min,
        elongation_max=elongation_max,
        rectangularity_min=rectangularity_min,
        edge_texture_factor=edge_texture_factor,
        veg_mask_percentile=veg_mask_percentile,
        sam_veg_keep_ratio=sam_veg_keep_ratio,
        output_format=output_format,
    )

# 施肥量上限（kg/ha），可通过环境变量覆盖
DEFAULT_MAX_FERT_LIMIT = float(os.environ.get('MAX_FERT_LIMIT', '700'))

# 作物掩膜 OSAVI 阈值（可通过环境变量覆盖），以及低像元时的自动回退阈值
DEFAULT_CROP_OSAVI_THRESH = float(os.environ.get('CROP_OSAVI_THRESH', '0.2'))
DEFAULT_CROP_OSAVI_FALLBACK_THRESH = float(os.environ.get('CROP_OSAVI_FALLBACK_THRESH', '0.1'))
DEFAULT_CROP_MIN_PIXELS = int(os.environ.get('CROP_MIN_PIXELS', '10'))

# NDRE 去极值（winsorize）参数：作物区 1%~99% 剪裁后再取 95% 分位
NDRE_WINSOR_P_LO = float(os.environ.get('NDRE_WINSOR_P_LO', '1'))
NDRE_WINSOR_P_HI = float(os.environ.get('NDRE_WINSOR_P_HI', '99'))
NDRE_REF_PERCENTILE = float(os.environ.get('NDRE_REF_PERCENTILE', '95'))
NDRE_STD_EPS = float(os.environ.get('NDRE_STD_EPS', '1e-3'))


# 全局配置中文字体，优先使用常见 Windows 中文字体，避免中文标题和说明显示为方块
try:
    matplotlib.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
    matplotlib.rcParams['axes.unicode_minus'] = False
except Exception:
    # 如果字体配置失败，不影响主体计算逻辑
    pass

def render_thematic_figure(
    data: np.ndarray,
    mask: np.ndarray | None,
    pix_area_m2: float | None,
    title: str,
    unit: str,
    cmap: str,
    output_path: str,
    is_discrete: bool = False,
    categories: dict[int, str] | None = None,
    bins: int = 5,
    force_format: str | None = None,
    meters_per_pixel: float | None = None,
    discrete_bounds: list[float] | None = None,
):
    """
    渲染 A4 竖版 ArcGIS 风格的专题图。

    默认行为（兼容历史与测试）：
    - 统一输出 PNG：即便调用方传入 .pdf 等后缀，也会落盘为同名 .png。

    可选：
    - force_format='pdf' 时按 PDF 输出，保留 output_path 后缀与文件名。
    - meters_per_pixel 提供后将绘制“动态比例尺”；不提供则回退到固定示意比例尺。
    """
    # Delegate to the reporting module so tests and callers can patch/reporting behavior centrally.
    from algorithm.satellite.infra import reporting as _reporting

    return _reporting.render_thematic_figure(
        data=data,
        mask=mask,
        pix_area_m2=pix_area_m2,
        title=title,
        unit=unit,
        cmap=cmap,
        output_path=output_path,
        is_discrete=is_discrete,
        categories=categories,
        bins=bins,
        force_format=force_format,
        meters_per_pixel=meters_per_pixel,
        discrete_bounds=discrete_bounds,
    )



def _classify_prescription(fert_img, levels, mode="kmeans"):
    from algorithm.satellite.domain.prescription_algo_helpers import classify_prescription as _delegate

    return _delegate(fert_img, levels, mode=mode)


def _derive_level_rates(levels, nr_n_kg_img, nitrogen_fraction, user_rates=None):
    from algorithm.satellite.domain.prescription_algo_helpers import derive_level_rates as _delegate

    return _delegate(levels, nr_n_kg_img, nitrogen_fraction, user_rates=user_rates)


def _estimate_meter_per_pixel(transform, sample_lat=0.0):
    a, b, c, d, e, f = transform[:6]
    lat_center = f if sample_lat == 0.0 else sample_lat
    meters_per_deg_lat = 110574.0
    meters_per_deg_lon = 111320.0 * np.cos(np.deg2rad(lat_center))
    px_size_lon_m = abs(a) * meters_per_deg_lon
    px_size_lat_m = abs(e) * meters_per_deg_lat
    if px_size_lon_m == 0 and px_size_lat_m == 0:
        return 0.0
    return (px_size_lon_m + px_size_lat_m) / 2.0


def _leaflet_bounds_wgs84(height: int, width: int, transform, crs) -> list[list[float]]:
    """将栅格边界统一转换为 Leaflet 可直接使用的 WGS84 bounds。"""
    from rasterio.crs import CRS
    from rasterio.transform import array_bounds
    from rasterio.warp import transform_bounds

    left, bottom, right, top = array_bounds(int(height), int(width), transform)
    if crs:
        try:
            src_crs = CRS.from_user_input(crs)
            if src_crs.to_string() != 'EPSG:4326':
                left, bottom, right, top = transform_bounds(src_crs, 'EPSG:4326', left, bottom, right, top, densify_pts=21)
        except Exception:
            pass
    return [[float(bottom), float(left)], [float(top), float(right)]]


def _pixel_area_m2(transform):
    """基于 WGS84 椭球体精确估算单个像素的面积(平方米)."""
    from pyproj import Geod

    a = abs(transform.a)  # 经度步长
    e = abs(transform.e)  # 纬度步长
    lon, lat = transform.c, transform.f  # 原点经纬度

    # 实例化 WGS84 地球椭球体模型
    geod = Geod(ellps="WGS84")

    # 构造一个像素的四个角点，形成闭合多边形 (逆时针或顺时针均可，取绝对值)
    lons = [lon, lon + a, lon + a, lon, lon]
    lats = [lat, lat, lat - e, lat - e, lat]

    # 精确计算该多边形在地球表面的实际投影面积
    poly_area, _ = geod.polygon_area_perimeter(lons, lats)

    return abs(poly_area)


def _field_total_area_ha_from_boundary(boundary_path: str) -> float | None:
    """优先根据田块边界矢量精确计算总面积（ha）。"""
    try:
        gdf = gpd.read_file(boundary_path)
        if gdf.empty or gdf.geometry.isna().all():
            return None
        gdf = gdf[gdf.geometry.notna()].copy()
        if gdf.empty:
            return None
        if gdf.crs is None:
            gdf = gdf.set_crs('EPSG:4326')

        geom = gdf.geometry.union_all()
        if geom is None or getattr(geom, 'is_empty', True):
            return None

        centroid = geom.centroid
        lon = float(centroid.x)
        lat = float(centroid.y)
        zone = int((lon + 180.0) // 6.0) + 1
        epsg = 32600 + zone if lat >= 0 else 32700 + zone

        area_gdf = gpd.GeoDataFrame(geometry=[geom], crs=gdf.crs).to_crs(f'EPSG:{epsg}')
        area_m2 = float(area_gdf.geometry.area.iloc[0])
        if not np.isfinite(area_m2) or area_m2 <= 0:
            return None
        return area_m2 / 10000.0
    except Exception:
        return None


def _classify_by_ranges(fert_img: np.ndarray, level_ranges: List[Tuple[float,float]]):
    from algorithm.satellite.domain.prescription_algo_helpers import classify_by_ranges as _delegate

    return _delegate(fert_img, level_ranges)


def _build_plan(level_rates, level_counts, fertilizer_type, level_percent):
    from algorithm.satellite.domain.prescription_algo_helpers import build_plan as _delegate

    return _delegate(level_rates, level_counts, fertilizer_type, level_percent)


def _safe_float(x: float) -> float | None:
    from algorithm.satellite.domain.prescription_algo_helpers import safe_float as _delegate

    return _delegate(x)


def _build_overlay_data(fert_img: np.ndarray, crop_mask: np.ndarray | None) -> np.ndarray:
    from algorithm.satellite.domain.prescription_algo_helpers import build_overlay_data as _delegate

    return _delegate(fert_img, crop_mask)



def _parse_band_order_to_mapping(order_text: str | None) -> dict[str, int] | None:
    raw = str(order_text or "").strip()
    if not raw or raw.upper() == "AUTO":
        return None
    parts = [x.strip().upper() for x in raw.split(",") if str(x).strip()]
    if not parts:
        return None
    required = {"R": "red", "RE": "rededge", "NIR": "nir"}
    mapping: dict[str, int] = {}
    for tag, key in required.items():
        if tag not in parts:
            raise PrescriptionError("BAND_IDENTIFY_FAILED", f"band_order 缺少必要波段标识: {tag}")
        mapping[key] = int(parts.index(tag) + 1)
    return mapping


def _standard_response(code: int, message: str, data: dict | None) -> dict:
    return {"code": int(code), "message": message, "data": data or {}}


def _standard_health_status(ndre_mean: float | None) -> str:
    if ndre_mean is None or not np.isfinite(ndre_mean):
        return "未知"
    if ndre_mean < 0.15:
        return "重度缺氮"
    if ndre_mean < 0.25:
        return "轻度缺氮"
    return "健康"


def _standard_data_payload(
    *,
    health_status: str,
    recommended_amount: float | None,
    confidence_score: float | None,
    raw_features: dict | None,
) -> dict:
    return {
        "health_status": health_status,
        "recommended_amount": round(float(recommended_amount), 2) if recommended_amount is not None else 0.0,
        "confidence_score": confidence_score,
        "raw_features": raw_features or {},
    }


def _engine_payload_from_service(
    service_result: dict[str, Any],
    out_dir: str,
    out_dir_name: str,
    output_url_prefix: str,
    *,
    band_order_raw: str,
    band_mapping_resolved: dict[str, int] | None,
) -> dict[str, Any]:
    output_file = str(service_result.get("output_file") or "").strip()
    preview_file = str(service_result.get("preview_file") or "").strip() or None
    zip_path = str(service_result.get("prescription_zip_path") or "").strip() or None
    stats = dict(service_result.get("statistics") or {})
    stats["nitrogen_statistics"] = dict(service_result.get("nitrogen_statistics") or {})
    stats["recommendation_summary"] = dict(service_result.get("recommendation_summary") or {})
    stats["recommendation_units"] = dict(service_result.get("recommendation_units") or {})
    stats["mode_decision"] = dict(service_result.get("mode_decision") or {})
    stats["band_order_raw"] = str(band_order_raw or "").strip()
    stats["band_mapping_resolved"] = dict(band_mapping_resolved or {})
    stats["output_dir"] = out_dir
    stats["output_dir_name"] = out_dir_name
    stats["output_url_prefix"] = output_url_prefix
    outputs: list[dict[str, str]] = []
    if output_file:
        outputs.append(
            {
                "name": "fertilizer_f_tif",
                "path": output_file,
                "rel_path": os.path.basename(output_file),
                "url": f"{output_url_prefix}{os.path.basename(output_file)}",
            }
        )
    if preview_file:
        outputs.append(
            {
                "name": "preview_tif",
                "path": preview_file,
                "rel_path": os.path.basename(preview_file),
                "url": f"{output_url_prefix}{os.path.basename(preview_file)}",
            }
        )
    if zip_path:
        outputs.append(
            {
                "name": "prescription_zip",
                "path": zip_path,
                "rel_path": os.path.basename(zip_path),
                "url": f"{output_url_prefix}{os.path.basename(zip_path)}",
            }
        )
    return {
        "output_dir": out_dir,
        "output_dir_abs": out_dir,
        "output_dir_name": out_dir_name,
        "output_url_prefix": output_url_prefix,
        "outputs": outputs,
        "fertilizer_n_tif": output_file or None,
        "fertilizer_f_tif": output_file or None,
        "shapefile": None,
        "colored_tif": preview_file,
        "metadata": None,
        "level_raster_uint8": None,
        "stats": stats,
        "fertilizer_plan": dict(service_result.get("recommendation_summary") or {}),
        "zip_bundles": ({"prescription": zip_path} if zip_path else {}),
        "zip_urls": dict(((service_result.get("cloud_outputs") or {}).get("urls") or {})),
        "output_file": output_file or None,
        "preview_file": preview_file,
        "prescription_zip_path": zip_path,
    }


def multispectral_diagnosis(
     multi_band_path: str,
     *,
     fertilizer_type: str = 'urea',
     nitrogen_percent: float | None = None,
     Ns: float = 100.0,
     DAT: int = 30,
     crop_type: str = 'rice',
     base_product_kg_mu: float | None = None,
     band_order: str = 'AUTO',
 ) -> dict:
    """卫星诊断统一输出（不改变现有处方流程）。"""
    try:
        _, _, _, nitrogen_fraction, stats = _compute_n_requirement(
            multi_band_path=multi_band_path,
            fertilizer_type=fertilizer_type,
            nitrogen_percent=nitrogen_percent,
            Ns=Ns,
            DAT=DAT,
            base_product_kg_mu=base_product_kg_mu,
            band_order=band_order,
        )
    except (ValueError, FileNotFoundError) as e:
        return _standard_response(
            400,
            f"Error: {str(e)}",
            {},
        )
    except Exception as e:
        return _standard_response(
            500,
            f"Error: {str(e)}",
            {},
        )

    crop_key = normalize_crop_type(crop_type)
    fert_min = stats.get('fert_min')
    fert_max = stats.get('fert_max')
    recommended_amount = None
    if fert_min is not None and fert_max is not None:
        try:
            recommended_amount = (float(fert_min) + float(fert_max)) / 2.0
        except Exception:
            recommended_amount = None

    ndre_mean = stats.get('ndre_mean')
    data = _standard_data_payload(
        health_status=_standard_health_status(ndre_mean),
        recommended_amount=recommended_amount,
        confidence_score=None,
        raw_features={
            'ndre_mean': ndre_mean,
            'fertilizer_min': fert_min,
            'fertilizer_max': fert_max,
            'fertilizer_min_kg_ha': fert_min,
            'fertilizer_max_kg_ha': fert_max,
            'fertilizer_min_kg_mu': stats.get('fert_min_kg_mu'),
            'fertilizer_max_kg_mu': stats.get('fert_max_kg_mu'),
            'nitrogen_fraction': nitrogen_fraction,
            'baseline_product_kg_mu': stats.get('baseline_product_kg_mu'),
            'baseline_product_kg_ha': stats.get('baseline_product_kg_ha'),
            'crop_type': crop_key,
        },
    )
    return _standard_response(200, '卫星诊断计算完成', data)



def generate_prescription(
    multi_band_path,
    output_root="resources/outputs/",
    fertilizer_type="urea",
    nitrogen_percent=None,
    levels=3,
    level_rates=None,
    classification_mode="kmeans",
    Ns=100.0,
    DAT=30,
    band_order="AUTO",
    global_min=None,
    global_max=None,
    generate_level_raster=False,
    progress_callback=None,
    level_ranges: List[Tuple[float, float]] | None = None,
    default_rate: float | None = None,
    skip_classification: bool = False,
):
    """历史入口：一律委托统一内核 `generate_prescription_service` / PrescriptionEngine。"""
    del levels, level_rates, classification_mode, global_min, global_max
    del generate_level_raster, level_ranges, skip_classification

    def _cb(pct: int | None, msg: str, stage: int | None = 0):
        if not progress_callback:
            return
        try:
            progress_callback(pct, msg, stage)
        except Exception:
            pass

    _cb(2, "委托统一内核 PrescriptionEngine...", 0)
    output_root_abs = os.path.realpath(os.path.abspath(os.path.expanduser(output_root)))
    out_dir, out_dir_name, output_url_prefix = make_output_dir(base=Path(output_root_abs))
    output_tif = os.path.join(out_dir, "fertilizer_prescription_f_mu.tif")
    band_mapping = _parse_band_order_to_mapping(band_order)
    service_result = generate_prescription_service(
        input_tif=str(multi_band_path),
        output_tif=output_tif,
        fertilizer_type=str(fertilizer_type),
        nitrogen_percent=nitrogen_percent,
        dat=int(DAT),
        product_dose_kg_mu=(float(default_rate) if default_rate is not None else None),
        ns_kg_ha=float(Ns),
        output_mode="quantitative",
        crop_geojson=None,
        band_mapping=band_mapping,
        scene_month_hint=None,
        crop_type="rice",
        quality_decision=None,
    )
    _cb(90, "统一内核计算完成", 0)
    return _engine_payload_from_service(
        service_result,
        out_dir=out_dir,
        out_dir_name=out_dir_name,
        output_url_prefix=output_url_prefix,
        band_order_raw=str(band_order or ""),
        band_mapping_resolved=dict(band_mapping or {}),
    )


def preview_prescription(
    multi_band_path: str,
    fertilizer_type: str = 'urea',
    nitrogen_percent: float | None = None,
    Ns: float = 100.0,
    DAT: int = 30,
    base_product_kg_mu: float | None = None,
    band_order: str = 'AUTO',
    suggest_levels: tuple = (2, 3, 4, 5),
    default_break_levels: int = 5,
) -> Dict[str, Any]:
    """预览接口：
    只计算追肥氮量(nr_n_kg)范围和对应肥料量范围，不生成处方栅格。

    注意：本方案不依赖任何模型文件，不使用 model_path。
    """
    start = time.time()
    stage = 'init'

    if fertilizer_type == 'custom' and nitrogen_percent is None:
        raise ValueError('自定义肥料需提供 nitrogen_percent')

    stage = 'compute_n_requirement'
    nr_n_kg, transform, crs, nitrogen_fraction, nr_stats = _compute_n_requirement(
        multi_band_path=multi_band_path,
        fertilizer_type=fertilizer_type,
        nitrogen_percent=nitrogen_percent,
        Ns=Ns,
        DAT=DAT,
        base_product_kg_mu=base_product_kg_mu,
        band_order=band_order,
    )

    stage = 'summarize'
    finite_mask = np.isfinite(nr_n_kg)
    if not finite_mask.any():
        raise ValueError('nr_n_kg 计算结果全为无效值 (NaN/Inf)，请检查输入影像。')

    n_min = float(np.nanmin(nr_n_kg[finite_mask]))
    n_max = float(np.nanmax(nr_n_kg[finite_mask]))
    logger = APP_LOGGER
    logger.debug('preview nr_n_kg min/max: %.6f / %.6f', n_min, n_max)

    fert_min = n_min / nitrogen_fraction if nitrogen_fraction > 0 else 0.0
    fert_max = n_max / nitrogen_fraction if nitrogen_fraction > 0 else 0.0
    fert_min_mu = fert_min / 15.0
    fert_max_mu = fert_max / 15.0

    recommended: Dict[int, Dict[str, Any]] = {}
    for L in suggest_levels:
        if L <= 0:
            continue
        rates = list(np.linspace(fert_min, fert_max, L))
        thresholds = list(np.linspace(fert_min, fert_max, L + 1)[1:])
        recommended[L] = {
            'rates': [round(x, 2) for x in rates],
            'thresholds': [round(t, 2) for t in thresholds],
        }

    if fert_min == fert_max:
        base = fert_min if fert_min > 0 else 1.0
        fert_min_ext = base * 0.95
        fert_max_ext = base * 1.05
        recommended_breaks = list(np.linspace(fert_min_ext, fert_max_ext, default_break_levels + 1))
        constant_range = True
    else:
        recommended_breaks = list(np.linspace(fert_min, fert_max, default_break_levels + 1))
        constant_range = False

    duration = round(time.time() - start, 2)
    result = {
        'preview': True,
        'min_n': n_min,
        'max_n': n_max,
        'min_n_kg_ha': n_min,
        'max_n_kg_ha': n_max,
        'fertilizer_min': fert_min,
        'fertilizer_max': fert_max,
        'fertilizer_min_kg_ha': fert_min,
        'fertilizer_max_kg_ha': fert_max,
        'fertilizer_min_kg_mu': fert_min_mu,
        'fertilizer_max_kg_mu': fert_max_mu,
        'nitrogen_fraction': nitrogen_fraction,
        'shape': nr_n_kg.shape,
        'recommended': recommended,
        'recommended_breaks': [round(x, 4) for x in recommended_breaks],
        'constant_range_adjusted': constant_range,
        'duration_seconds': duration,
        'stage': stage,
        'message': '预览完成：已计算追肥氮量与肥料量范围，可据此选择分级方案。',
        'diagnosis': nr_stats,
    }

    def _sanitize(obj):
        import math
        if isinstance(obj, float):
            if math.isnan(obj) or math.isinf(obj):
                return None
            return obj
        if isinstance(obj, dict):
            return {k: _sanitize(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [_sanitize(v) for v in obj]
        return obj

    return _sanitize(result)

def read_latest_fertilizer_plan(output_root: str) -> Dict[str, Any]:
    root = output_root or "resources/outputs"
    if not os.path.isdir(root):
        return {
            "has_plan": False,
            "output_dir": None,
            "metadata_path": None,
            "stats": None,
            "fertilizer_plan": None,
        }
    candidates: List[Tuple[float, str]] = []
    for name in os.listdir(root):
        full = os.path.join(root, name)
        if os.path.isdir(full):
            try:
                mtime = os.path.getmtime(full)
            except OSError:
                continue
            candidates.append((mtime, full))
    if not candidates:
        return {
            "has_plan": False,
            "output_dir": None,
            "metadata_path": None,
            "stats": None,
            "fertilizer_plan": None,
        }
    candidates.sort(key=lambda x: x[0], reverse=True)
    latest_dir = candidates[0][1]
    meta_path = os.path.join(latest_dir, "metadata.json")
    if not os.path.exists(meta_path):
        return {
            "has_plan": False,
            "output_dir": latest_dir,
            "metadata_path": None,
            "stats": None,
            "fertilizer_plan": None,
        }
    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            stats = json.load(f)
    except Exception:
        stats = None
    plan = stats.get("fertilizer_plan") if isinstance(stats, dict) else None
    return {
        "has_plan": bool(plan),
        "output_dir": latest_dir,
        "metadata_path": meta_path,
        "stats": stats,
        "fertilizer_plan": plan,
    }



"""Legacy in-file report composition helpers removed.

Reporting is centralized in report_service/reporting modules.
"""

def generate_analysis_report_from_stats(result: dict, stats: dict, output_dir: str) -> dict:
    from algorithm.satellite.report import generate_analysis_report_from_stats as _delegate

    return _delegate(result=result, stats=stats, output_dir=output_dir)

def _generate_boundary_shp_from_raster(raster_path: str, out_dir: str, *, out_name: str = 'field_boundary_auto.shp') -> str:
    """Generate a simple boundary shapefile from raster bounds.

    This is a safe fallback when the expected field boundary shapefile doesn't exist.
    Output CRS will be EPSG:4326 (reprojecting bounds if needed).
    """
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, out_name)

    with rasterio.open(raster_path) as src:
        b = src.bounds
        src_crs = src.crs
        geom = box(b.left, b.bottom, b.right, b.top)
        gdf = gpd.GeoDataFrame({'id': [1]}, geometry=[geom], crs=src_crs)
        if gdf.crs is None:
            gdf = gdf.set_crs('EPSG:4326')
        elif gdf.crs.to_string() != 'EPSG:4326':
            gdf = gdf.to_crs('EPSG:4326')
        gdf.to_file(out_path)
    return out_path


# ===== 预览接口必需：模块级 helper（不要放进 generate_prescription） =====
def _resolve_baseline_product_kg_mu(
    *,
    n_fraction: float,
    Ns: float,
    base_product_kg_mu: float | None,
) -> float:
    from algorithm.satellite.domain.prescription_preview_helpers import resolve_baseline_product_kg_mu as _delegate

    return _delegate(
        n_fraction=float(n_fraction),
        Ns=float(Ns),
        base_product_kg_mu=base_product_kg_mu,
    )


def _compute_n_requirement(
    multi_band_path: str,
    fertilizer_type: str,
    nitrogen_percent: float | None,
    Ns: float,
    DAT: int,
    base_product_kg_mu: float | None = None,
    band_order: str = 'AUTO',
):
    """计算追肥氮量 nr_n_kg（kg N/ha），用于 /api/prescription-preview 与 preview_prescription。"""
    from algorithm.satellite.domain.prescription_preview_helpers import compute_n_requirement as _delegate

    return _delegate(
        multi_band_path=multi_band_path,
        fertilizer_type=fertilizer_type,
        nitrogen_percent=nitrogen_percent,
        Ns=float(Ns),
        DAT=int(DAT),
        base_product_kg_mu=base_product_kg_mu,
        band_order=band_order,
        fallback_boundary_builder=_generate_boundary_shp_from_raster,
    )



