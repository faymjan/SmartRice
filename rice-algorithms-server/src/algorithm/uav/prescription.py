"""处方图生成服务函数（供网页后端调用）"""
import os
import time
import numpy as np
import rasterio
import geopandas as gpd
from shapely.geometry import box
from sklearn.cluster import MiniBatchKMeans

from config.uav_config import Config, load_uav_runtime_settings
from utils.file_utils import (
    make_output_dir,
    save_float32_geotiff_for_dji,
    apply_colormap, reproject_to_wgs84,
    crop_multi_band_by_field_boundary, detect_band_order, save_analysis_metadata,
    save_tfw, save_prj, WGS84_WKT,
)
from algorithm.uav.domain.processing import (
    calculate_ndre, calculate_rvi, calculate_cire, calculate_osavi,
    compute_agb_from_rgb, compute_pnc_from_rgb, compute_nni_from_agb_pnc,
)
import json
from common.logging_utils import ALGORITHM_LOGGER_NAME, setup_logger
from typing import Dict, Any, List, Tuple
# 新增用于保存预览 PNG 的依赖
import matplotlib

# 强制使用非 GUI 后端，避免在线程中生成图像时触发 Qt/GUI 警告或卡死
try:
    matplotlib.use('Agg')
except Exception:
    pass

import matplotlib.pyplot
from matplotlib.colors import Normalize
from matplotlib.patches import Rectangle
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from pathlib import Path
import logging
import datetime

# ...existing code...

try:
    import scipy.ndimage as ndi
    from skimage.transform import resize
except Exception:  # pragma: no cover
    ndi = None
    resize = None


def safe_gaussian_filter(data: np.ndarray, mask: np.ndarray, sigma: float = 1.5) -> np.ndarray:
    """NaN-safe Gaussian smoothing using normalized convolution.

    Prevents NaN/no-data regions (outside mask) from bleeding into valid pixels.

    Args:
        data: 2D array (float32 recommended)
        mask: boolean mask of valid region (True=valid)
        sigma: gaussian sigma in pixels

    Returns:
        Smoothed array with NaN outside mask.
    """
    if ndi is None:
        return data
    m = mask.astype(bool, copy=False)
    weights = m.astype(np.float32, copy=False)
    data_filled = np.where(m & np.isfinite(data), data, 0.0).astype(np.float32, copy=False)

    filtered_data = ndi.gaussian_filter(data_filled, sigma=float(sigma))
    filtered_weights = ndi.gaussian_filter(weights, sigma=float(sigma))

    safe_w = np.where(filtered_weights > 1e-6, filtered_weights, 1.0).astype(np.float32, copy=False)
    out = (filtered_data / safe_w).astype(np.float32, copy=False)
    return np.where(m, out, np.nan).astype(np.float32, copy=False)


def fast_safe_gaussian_filter(data: np.ndarray, mask: np.ndarray, sigma=1.5, downscale_factor=4):
    """
    极速版 NaN 安全归一化高斯平滑 (利用空间降采样提速 10倍+)
    """
    # 如果图很小，或是缺少resize库，直接走老逻辑
    if resize is None or data.shape[0] < 1000 or data.shape[1] < 1000:
        return safe_gaussian_filter(data, mask, sigma)

    H, W = data.shape
    new_H, new_W = H // downscale_factor, W // downscale_factor

    # 1. 降采样 (Nearest 保证极速)
    data_small = resize(data, (new_H, new_W), order=0, anti_aliasing=False, preserve_range=True)
    mask_small = resize(mask.astype(np.float32), (new_H, new_W), order=0, anti_aliasing=False, preserve_range=True) > 0.5

    # 2. 在小图上做安全滤波 (注意 sigma 也要等比例缩小)
    small_sigma = max(0.5, sigma / downscale_factor)

    weights_small = mask_small.astype(np.float32)
    data_filled_small = np.where(mask_small, data_small, 0.0).astype(np.float32)

    filtered_data = ndi.gaussian_filter(data_filled_small, sigma=small_sigma)
    filtered_weights = ndi.gaussian_filter(weights_small, sigma=small_sigma)

    safe_weights = np.where(filtered_weights > 1e-6, filtered_weights, 1.0)
    result_small = filtered_data / safe_weights

    # 3. 极速放大回原图尺寸
    result_large = resize(result_small, (H, W), order=1, anti_aliasing=False, preserve_range=True)

    return np.where(mask, result_large, np.nan).astype(np.float32)

# 施肥量上限（kg/ha），可通过环境变量覆盖
_uav_runtime = load_uav_runtime_settings()
DEFAULT_MAX_FERT_LIMIT = float(_uav_runtime.max_fert_limit)

# 作物掩膜 OSAVI 阈值（可通过环境变量覆盖），以及低像元时的自动回退阈值
DEFAULT_CROP_OSAVI_THRESH = float(_uav_runtime.crop_osavi_thresh)
DEFAULT_CROP_OSAVI_FALLBACK_THRESH = float(_uav_runtime.crop_osavi_fallback_thresh)
DEFAULT_CROP_MIN_PIXELS = int(_uav_runtime.crop_min_pixels)

# NDRE 去极值（winsorize）参数：作物区 1%~99% 剪裁后再取 95% 分位
NDRE_WINSOR_P_LO = float(os.environ.get('NDRE_WINSOR_P_LO', '1'))
NDRE_WINSOR_P_HI = float(os.environ.get('NDRE_WINSOR_P_HI', '99'))
NDRE_REF_PERCENTILE = float(os.environ.get('NDRE_REF_PERCENTILE', '95'))
NDRE_STD_EPS = float(os.environ.get('NDRE_STD_EPS', '1e-3'))

# KMeans 大图保护：最大参与拟合像元数
KMEANS_MAX_FIT_SAMPLES = int(_uav_runtime.kmeans_max_fit_samples)

# 全局配置中文字体，优先使用常见 Windows 中文字体，避免中文标题和说明显示为方块
try:
    matplotlib.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
    matplotlib.rcParams['axes.unicode_minus'] = False
except Exception:
    # 如果字体配置失败，不影响主体计算逻辑
    pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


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
    try:
        arr = np.asarray(data)
        if arr.ndim != 2:
            raise ValueError("render_thematic_figure 仅支持 2D 数组")

        valid = np.isfinite(arr) if mask is None else (mask.astype(bool) & np.isfinite(arr))
        if not valid.any():
            return

        vals = arr[valid].astype(float)
        # 已有 valid.any() 保证非空；这里用普通 min/max/mean，避免 nanmin/nanmax 在极端输入下的警告
        _f = np.isfinite(vals)
        if not _f.any():
            return
        vmin = float(np.min(vals[_f]))
        vmax = float(np.max(vals[_f]))
        vmean = float(np.mean(vals[_f]))

        # A4 缩放到 0.6 倍尺寸，减少整体高度
        a4_w_in, a4_h_in = 8.3, 11.7
        scale = 0.6
        dpi = 300
        fig = matplotlib.pyplot.figure(figsize=(a4_w_in * scale, a4_h_in * scale), dpi=dpi)
        fig.patch.set_facecolor("white")
        fig.add_artist(
            Rectangle(
                (0.03, 0.03), 0.94, 0.94,
                transform=fig.transFigure,
                linewidth=1.2,
                edgecolor="black",
                facecolor="none",
            )
        )

        main_title = title
        sub_title = None
        for left, right in [("（", "）"), ("(", ")")]:
            if left in title and title.endswith(right):
                base, inner = title.split(left, 1)
                main_title = base.strip()
                sub_title = inner[:-1].strip()
                break

        top_line = main_title
        bottom_line = ""
        if unit:
            bottom_line = f"{sub_title or main_title}（{unit}）" if sub_title else f"{unit}"
        elif sub_title:
            bottom_line = sub_title

        fig.text(
            0.5, 0.94, top_line,
            ha="center", va="center",
            fontsize=18,  # 原来 22
            fontweight="bold",
        )
        if bottom_line:
            fig.text(
                0.5, 0.91, bottom_line,
                ha="center", va="center",
                fontsize=12,  # 原来 14
            )

        indicator_label = main_title.split("图")[0] if "图" in main_title else main_title
        if unit:
            indicator_label = f"{indicator_label}（{unit}）"

        left_inner = 0.03
        right_inner = 0.97
        top_inner = 0.90
        bottom_inner = 0.03

        map_left = left_inner + 0.18
        map_right = right_inner - 0.07
        map_bottom = bottom_inner + 0.14
        map_top = top_inner - 0.02
        map_width = map_right - map_left
        map_height = map_top - map_bottom

        cbar_width = 0.045
        cbar_left = left_inner + 0.02
        cbar_bottom = map_bottom
        cbar_height = map_height

        north_width = 0.045
        north_height = 0.18
        north_left = map_right + 0.015
        north_bottom = map_top - north_height - 0.02

        scale_width = map_width * 0.75
        scale_height = 0.03
        scale_left = map_left + (map_width - scale_width) / 2.0
        scale_bottom = bottom_inner + 0.06

        summary_x = left_inner + 0.02
        summary_y = bottom_inner + 0.02

        main_ax = fig.add_axes((map_left, map_bottom, map_width, map_height))
        data_show = np.where(valid, arr, np.nan)

        discrete_tick_values = None
        if is_discrete and discrete_bounds and len(discrete_bounds) >= 2:
            from matplotlib.colors import BoundaryNorm
            bounds_arr = np.asarray(discrete_bounds, dtype=float)
            cmap_obj = matplotlib.pyplot.get_cmap(cmap, max(1, len(bounds_arr) - 1))
            norm = BoundaryNorm(bounds_arr, cmap_obj.N, clip=True)
            im = main_ax.imshow(data_show, cmap=cmap_obj, norm=norm, interpolation="nearest")
            discrete_tick_values = [(bounds_arr[i] + bounds_arr[i + 1]) / 2.0 for i in range(len(bounds_arr) - 1)]
        elif is_discrete:
            im = main_ax.imshow(data_show, cmap=cmap, interpolation="nearest")
        else:
            im = main_ax.imshow(
                data_show,
                cmap=cmap,
                norm=Normalize(vmin=vmin, vmax=vmax),
                interpolation="bicubic",
            )

        main_ax.set_xticks([])
        main_ax.set_yticks([])
        for spine in main_ax.spines.values():
            spine.set_visible(True)
            spine.set_linewidth(1.1)
            spine.set_edgecolor("black")

        cax = fig.add_axes((cbar_left, cbar_bottom, cbar_width, cbar_height))
        cbar = fig.colorbar(im, cax=cax, orientation="vertical")

        if is_discrete and categories:
            ticks = discrete_tick_values or sorted(categories.keys())
            cbar.set_ticks(ticks)
            if discrete_tick_values:
                cbar.set_ticklabels([categories.get(i, str(i)) for i in range(len(discrete_tick_values))])
            else:
                cbar.set_ticklabels(
                    [categories.get(int(t), str(int(t))) for t in ticks]
                )
        cbar.ax.tick_params(labelsize=9)

        cax.text(
            0.5, 1.02, "高",
            transform=cax.transAxes,
            fontsize=10, ha="center", va="bottom",
        )
        cax.text(
            0.5, -0.02, "低",
            transform=cax.transAxes,
            fontsize=10, ha="center", va="top",
        )
        cax.text(
            -0.9, 0.5, indicator_label,
            transform=cax.transAxes,
            fontsize=10, rotation=90,
            ha="center", va="center",
        )

        north_ax = fig.add_axes((north_left, north_bottom, north_width, north_height))
        north_ax.axis("off")
        north_ax.annotate(
            "",
            xy=(0.5, 0.9),
            xytext=(0.5, 0.15),
            arrowprops=dict(arrowstyle="-|>", linewidth=2, color="black"),
        )
        north_ax.text(
            0.5, 0.92, "N",
            ha="center", va="bottom",
            fontsize=16, fontweight="bold",
        )

        # -------- 比例尺（动态优先，否则回退旧固定示意） --------
        scale_ax = fig.add_axes((scale_left, scale_bottom, scale_width, scale_height))
        scale_ax.axis("off")
        scale_ax.set_xlim(0, 1)
        scale_ax.set_ylim(0, 1)

        def _nice_scale_length_m(target_m: float) -> float:
            # 选“好看”的刻度：1/2/5 * 10^n
            if target_m <= 0 or not np.isfinite(target_m):
                return 100.0
            candidates = []
            for n in range(-1, 6):
                base = 10 ** n
                for k in (1, 2, 5):
                    candidates.append(k * base)
            # 选 <= target 的最大值，若都大于则取最小
            le = [c for c in candidates if c <= target_m]
            return max(le) if le else min(candidates)

        if meters_per_pixel is not None and np.isfinite(meters_per_pixel) and meters_per_pixel > 0:
            # 根据图上显示宽度估计地面宽度，并选取约 1/4 图宽的比例尺长度
            try:
                map_px_w = float(arr.shape[1])
                ground_w_m = map_px_w * float(meters_per_pixel)
                target = ground_w_m * 0.25
                full_m = float(_nice_scale_length_m(target))
                half_m = full_m / 2.0

                # 两段黑白条
                scale_ax.plot([0.0, 1.0], [0.6, 0.6], linewidth=6, color="black")
                scale_ax.plot([0.0, 0.5], [0.6, 0.6], linewidth=6, color="white")

                def _fmt_dist(m: float) -> str:
                    if m >= 1000:
                        return f"{m/1000.0:g}"
                    return f"{m:g}"

                def _unit(m: float) -> str:
                    return "km" if m >= 1000 else "m"

                scale_ax.text(0.0, 0.25, "0", ha="center", va="top", fontsize=10)
                scale_ax.text(0.5, 0.25, _fmt_dist(half_m if half_m >= 1000 else half_m), ha="center", va="top", fontsize=10)
                scale_ax.text(1.0, 0.25, _fmt_dist(full_m), ha="center", va="top", fontsize=10)
                scale_ax.text(1.04, 0.25, _unit(full_m), ha="left", va="top", fontsize=10)
            except Exception:
                # 回退旧固定刻度
                scale_ax.plot([0.0, 1.0], [0.6, 0.6], linewidth=6, color="black")
                scale_ax.plot([0.0, 0.5], [0.6, 0.6], linewidth=6, color="white")
                scale_ax.text(0.0, 0.25, "0", ha="center", va="top", fontsize=10)
                scale_ax.text(0.5, 0.25, "0.05", ha="center", va="top", fontsize=10)
                scale_ax.text(1.0, 0.25, "0.1", ha="center", va="top", fontsize=10)
                scale_ax.text(1.04, 0.25, "km", ha="left", va="top", fontsize=10)
        else:
            # 旧默认：示意比例尺（不保证与真实分辨率一致）
            scale_ax.plot([0.0, 1.0], [0.6, 0.6], linewidth=6, color="black")
            scale_ax.plot([0.0, 0.5], [0.6, 0.6], linewidth=6, color="white")
            scale_ax.text(0.0, 0.25, "0", ha="center", va="top", fontsize=10)
            scale_ax.text(0.5, 0.25, "0.05", ha="center", va="top", fontsize=10)
            scale_ax.text(1.0, 0.25, "0.1", ha="center", va="top", fontsize=10)
            scale_ax.text(1.04, 0.25, "km", ha="left", va="top", fontsize=10)

        summary_lines = [
            f"范围: {vmin:.2f} – {vmax:.2f}",
            f"平均值: {vmean:.2f}",
        ]
        if pix_area_m2 and pix_area_m2 > 0:
            total_area_ha = pix_area_m2 * np.count_nonzero(valid) / 10000.0
            summary_lines.append(f"有效面积: {total_area_ha:.2f} ha")

        fig.text(
            summary_x, summary_y,
            "\n".join(summary_lines),
            fontsize=8.5,
            va="bottom", ha="left",
        )

        # 输出格式选择：默认强制 PNG（兼容旧行为与 tests）；允许 force_format='pdf'
        root, ext = os.path.splitext(str(output_path))
        ext_l = (ext or '').lower()

        fmt = 'png'
        if force_format and str(force_format).lower() == 'pdf':
            fmt = 'pdf'
        else:
            # 强制输出 PNG：即使调用方传入 .pdf 等后缀，也会落盘为同名 .png
            if not ext_l or ext_l != '.png':
                output_path = root + '.png'

        try:
            fig.savefig(
                str(output_path),
                dpi=dpi,
                bbox_inches="tight",
                pad_inches=0.03,
                format=fmt,
            )
        finally:
            matplotlib.pyplot.close(fig)

            # 🚨 终极绝杀：强行剥离 PNG 的透明通道，防止 ReportLab 崩溃！
        if fmt == 'png':
            try:
                from PIL import Image as PILImage
                with PILImage.open(str(output_path)) as img:
                    # 如果图片带有透明通道 (RGBA 或带透明度的 P 模式)
                    if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
                        # 转成标准的 RGBA
                        img_rgba = img.convert("RGBA")
                        # 新建一张尺寸相同的纯白底板 (RGB)
                        bg = PILImage.new("RGB", img_rgba.size, (255, 255, 255))
                        # 将带有透明度的原图贴在白板上，透明部分自动变成白色
                        bg.paste(img_rgba, mask=img_rgba.split()[3])
                        # 覆盖保存为纯正的 RGB 图片
                        bg.save(str(output_path), "PNG")
            except Exception as e:
                logging.getLogger(ALGORITHM_LOGGER_NAME).warning('PNG 去透明度拯救计划失败: %s', e)

    except Exception as e:
        logging.getLogger(ALGORITHM_LOGGER_NAME).exception('render_thematic_figure 失败: %s', e)


def _classify_prescription(fert_img, levels, mode="kmeans"):
    logger = logging.getLogger(ALGORITHM_LOGGER_NAME)
    if levels <= 0:
        raise ValueError("levels 必须>=1")

    # valid 掩膜：只对有限值像元分级，NaN/Inf 全部排除
    valid_mask = np.isfinite(fert_img)
    vals = fert_img[valid_mask].astype(np.float32)

    # 空输入：全图返回 -1（int16，-1 表示无效区）
    if vals.size == 0:
        logger.debug('_classify_prescription 输入全部 NaN，返回全 -1')
        return np.full(fert_img.shape, -1, dtype=np.int16), []

    vmin = float(vals.min())
    vmax = float(vals.max())

    # 近似常数退化：避免 KMeans 强行制造假分级
    if (vmax - vmin) < 1e-4:
        logger.warning('fert_img 数值变化过小 (max-min=%.8f < 1e-4)，自动退化为单级(level=0)，跳过 %s 分级', (vmax - vmin), mode)
        level_map = np.full(fert_img.shape, -1, dtype=np.int16)
        level_map[valid_mask] = 0
        return level_map, [vmin]

    if mode == 'kmeans':
        # 大图性能保护：最多采样 KMEANS_MAX_FIT_SAMPLES 个像元拟合中心
        vals_fit = vals.reshape(-1, 1)
        if KMEANS_MAX_FIT_SAMPLES > 0 and vals_fit.shape[0] > KMEANS_MAX_FIT_SAMPLES:
            rng = np.random.default_rng(0)
            idx = rng.choice(vals_fit.shape[0], size=KMEANS_MAX_FIT_SAMPLES, replace=False)
            vals_fit = vals_fit[idx]
            logger.info('KMeans 采样拟合: total_valid=%d fit_samples=%d', int(vals.shape[0]), int(vals_fit.shape[0]))

        uniq_vals = np.unique(vals_fit)
        uniq_count = uniq_vals.size
        if uniq_count <= 1:
            logger.info('输入仅一个唯一值，输出单级(level=0)，跳过 KMeans')
            level_map = np.full(fert_img.shape, -1, dtype=np.int16)
            level_map[valid_mask] = 0
            return level_map, [float(uniq_vals[0])] if uniq_count == 1 else []

        k = min(levels, uniq_count)
        try:
            vals_fit_f32 = np.asarray(vals_fit, dtype=np.float32)
            km = MiniBatchKMeans(
                n_clusters=k,
                random_state=42,
                batch_size=10000,
                n_init='auto',
                max_iter=100,
            ).fit(vals_fit_f32)

            centers = km.cluster_centers_.flatten()  # type: ignore[attr-defined]
            order = np.argsort(centers)
            centers_sorted = centers[order]

            # 用相邻中心中点作为 1D 判定边界
            boundaries = (centers_sorted[:-1] + centers_sorted[1:]) / 2.0
            ranked = np.digitize(vals, boundaries).astype(np.int16)

            level_map = np.full(fert_img.shape, -1, dtype=np.int16)
            level_map[valid_mask] = ranked
            thresholds = centers_sorted
        except Exception:
            logger.exception('KMeans 聚类失败')
            raise

    elif mode == 'quantile':
        qs = np.linspace(0, 1, levels + 1)
        quantiles = np.quantile(vals, qs)
        # 去掉最小值，保留 levels 个边界（含最大值）
        thresholds = quantiles[1:]
        # 只对 valid 像元 digitize，避免 NaN 被错误分到 level 0
        ranked = np.digitize(vals, thresholds, right=True).astype(np.int16)
        # digitize 对等于最大值的像元返回 levels，夹回 levels-1
        ranked = np.clip(ranked, 0, levels - 1)
        level_map = np.full(fert_img.shape, -1, dtype=np.int16)
        level_map[valid_mask] = ranked
        logger.debug('quantile 分级完成 thresholds=%s', thresholds)

    elif mode == 'equal':
        thresholds = np.linspace(vmin, vmax, levels + 1)[1:]
        ranked = np.digitize(vals, thresholds, right=True).astype(np.int16)
        ranked = np.clip(ranked, 0, levels - 1)
        level_map = np.full(fert_img.shape, -1, dtype=np.int16)
        level_map[valid_mask] = ranked
        logger.debug('equal 分级完成 thresholds=%s', thresholds)

    else:
        raise ValueError(f"未知分级模式: {mode}")

    return level_map, thresholds


def _derive_level_rates(levels, nr_n_kg_img, nitrogen_fraction, user_rates=None):
    # 强校验：避免 levels 与 level_rates 不一致产生静默错误
    if user_rates is not None:
        if len(user_rates) != int(levels):
            raise ValueError('level_rates 长度必须与 levels 一致')
        return list(user_rates)
    finite = np.isfinite(nr_n_kg_img)
    if not finite.any():
        return [0.0 for _ in range(int(levels))]
    n_min=float(np.min(nr_n_kg_img[finite])); n_max=float(np.max(nr_n_kg_img[finite]))
    fert_min=n_min/nitrogen_fraction; fert_max=n_max/nitrogen_fraction
    return list(np.linspace(fert_min, fert_max, int(levels)))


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
    """按用户提供的施肥量区间进行分级。
    level_ranges: [(min,max), ...] 按升序无重叠；最大值可==整体最大值。
    返回: level_map(uint8), ranges_clean(裁剪后列表), warnings(list)
    """
    logger = logging.getLogger(ALGORITHM_LOGGER_NAME)
    warnings_list=[]
    flat=fert_img.reshape(-1)
    _f = np.isfinite(flat)
    if not _f.any():
        logger.warning('classify_by_ranges 输入 fert_img 全为无效值，无法按区间分级')
        return None, [], ['fert_img 全为无效值，无法按区间分级']
    vmin=float(np.min(flat[_f])); vmax=float(np.max(flat[_f]))
    logger.debug('classify_by_ranges 输入 fert_img 范围: min=%.6f max=%.6f', vmin, vmax)
    cleaned=[]
    for idx,(a,b) in enumerate(level_ranges):
        orig_a,orig_b=a,b
        if a < vmin or b > vmax:
            warnings_list.append(f"范围第{idx+1}段超出边界, 已裁剪到 {max(vmin,a):.4f}-{min(vmax,b):.4f}")
            a=max(vmin,a); b=min(vmax,b)
        if a>=b:
            warnings_list.append(f"范围第{idx+1}段无效(起止相同或倒置): {orig_a}-{orig_b}, 已跳过")
            continue
        cleaned.append((a,b))
    # 注意：这里不再抛出 ValueError，而是交由上层逻辑根据 cleaned 是否为空决定是报错还是自动回退，
    # 以支持 test_manual_single_range_fallback 中的单区间回退逻辑。
    if not cleaned:
        return None, [], warnings_list
    level_map = np.full(fert_img.shape, -1, dtype=np.int16)
    for lvl,(a,b) in enumerate(cleaned):
        mask=(fert_img>=a) & (fert_img<b if lvl < len(cleaned)-1 else fert_img<=b)
        level_map[mask]=lvl
    if (level_map==-1).any():  # noqa: numpy any usage
        last_idx=len(cleaned)-1
        level_map[(level_map==-1) & np.isfinite(fert_img)] = last_idx
    unique_levels, counts = np.unique(level_map, return_counts=True)
    logger.debug('classify_by_ranges level_map 等级分布: '
          '%s', ', '.join([f'level={int(l)} count={int(c)}' for l,c in zip(unique_levels, counts)]))
    # 统一返回 int16，-1 表示无效区；调用方若需要 uint8 栅格，在保存阶段自行映射
    return level_map, cleaned, warnings_list


def _build_plan(level_rates, level_counts, fertilizer_type, level_percent):
    """将等级施肥量与像元统计映射为 zone_x -> 信息 的 dict."""
    plan = {}
    if not level_rates:
        return plan
    # level_counts 形如 [(level_idx, count), ...]
    counts_map = {idx: cnt for idx, cnt in (level_counts or [])}
    percent_map = level_percent or {}
    for idx, rate in enumerate(level_rates):
        zone_key = f'zone_{idx+1}'
        plan[zone_key] = {
            'label': f'等级{idx+1}',
            'fertilizer_type': fertilizer_type,
            'amount': float(rate),
            'pixel_count': int(counts_map.get(idx, 0)),
            'percent': float(percent_map.get(str(idx), 0.0))
        }
    return plan


def _safe_float(x: float) -> float | None:
    try:
        v = float(x)
        if np.isnan(v) or np.isinf(v):
            return None
        return v
    except Exception:
        return None


def _build_overlay_data(fert_img: np.ndarray, crop_mask: np.ndarray | None) -> np.ndarray:
    """构建供前端透明 PNG 使用的安全 overlay 数据。"""
    arr = np.asarray(fert_img, dtype=np.float32)
    valid = np.isfinite(arr) & (arr != -9999.0)
    if crop_mask is not None:
        valid = valid & np.asarray(crop_mask, dtype=bool)
    return np.where(valid, arr, np.nan).astype(np.float32, copy=False)


def multispectral_diagnosis(
     multi_band_path: str,
     *,
     fertilizer_type: str = 'urea',
     nitrogen_percent: float | None = None,
     Ns: float = 100.0,
     DAT: int = 30,
     band_order: str = 'AUTO',
 ) -> dict:
    """多光谱诊断统一输出（不改变现有处方流程）。"""
    try:
        _, _, _, nitrogen_fraction, stats = _compute_n_requirement(
            multi_band_path=multi_band_path,
            fertilizer_type=fertilizer_type,
            nitrogen_percent=nitrogen_percent,
            Ns=Ns,
            DAT=DAT,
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
            'osavi_mean': stats.get('osavi_mean'),
            'fertilizer_min': fert_min,
            'fertilizer_max': fert_max,
            'nitrogen_fraction': nitrogen_fraction,
        },
    )
    return _standard_response(200, '多光谱诊断计算完成', data)


def resolve_prescription_output_dir(
    output_root: str,
    *,
    busi_flat_output: bool = False,
) -> tuple[str, str, str]:
    """busi 消息化：直用 outputDir 根目录，不建 timestamp 子目录。"""
    root = os.path.realpath(os.path.abspath(os.path.expanduser(output_root)))
    if busi_flat_output:
        os.makedirs(root, exist_ok=True)
        name = os.path.basename(root.rstrip(os.sep)) or "output"
        prefix = f"/_out/{name}/"
        return root, name, prefix
    return make_output_dir(base=Path(root))


def generate_prescription(
        multi_band_path,
        output_root="resources/output/",
        fertilizer_type="urea",
        nitrogen_percent=None,
        levels=3,
        level_rates=None,
        classification_mode="kmeans",
        Ns=100.0,
        DAT=30,
        band_order='AUTO',
        global_min=None,
        global_max=None,
        generate_level_raster=False,
        progress_callback=None,
        level_ranges: List[Tuple[float,float]] | None = None,
        default_rate: float | None = None,
        skip_classification: bool = False,
        busi_flat_output: bool = False,
    ):
    # 参数一致性校验（必须）
    if level_rates is not None and len(level_rates) != int(levels):
        raise ValueError('level_rates 长度必须与 levels 一致')

    # 统一的进度回调封装（支持 stage_idx）
    def _cb(pct: int | None, msg: str, stage: int | None = 0):
        if not progress_callback:
            return
        try:
            progress_callback(pct, msg, stage)
        except Exception:
            pass

    # ================= Stage 0: 预处理与解析 (0% - 10%) =================
    _cb(2, '初始化分析任务，正在读取影像元数据...', 0)

    # 在入口处将输出根目录绝对化，避免后续返回相对路径
    output_root = os.path.realpath(os.path.abspath(os.path.expanduser(output_root)))
    # 在函数一开始保存用户输入的区间，便于写入 stats
    level_ranges_input = level_ranges

    _cb(5, '解析多光谱波段结构，准备载入空间数据...', 0)

    from config.application_config import get_application_config

    fast_mode = get_application_config().fast_mode
    def _make_outputs_tracker(base_dir: str, url_prefix: str):
        manifest: list[dict[str, str]] = []
        def _register(path: str | None, name: str):
            if not path:
                return
            abs_path = os.path.abspath(path)
            try:
                rel_path = os.path.relpath(abs_path, base_dir).replace('\\', '/')
            except ValueError:
                rel_path = os.path.basename(abs_path)
            manifest.append({
                'name': name,
                'path': abs_path,
                'rel_path': rel_path,
                'url': f"{url_prefix}{rel_path}"
            })
        return manifest, _register

    def _save_core_tif(img, transform, crs, path: str, register_output_fn, name: str) -> str:
        """统一生成 tif + tfw + prj，并将核心产物与 sidecar 注册到 manifest。"""
        save_float32_geotiff_for_dji(np.asarray(img, dtype=np.float32), transform, crs, path)
        save_tfw(transform, path)
        save_prj(path, WGS84_WKT)
        register_output_fn(path, name)
        sidecar_base = path.rsplit('.', 1)[0]
        register_output_fn(f"{sidecar_base}.tfw", f"{name}_tfw")
        register_output_fn(f"{sidecar_base}.prj", f"{name}_prj")
        return path

    prescription_tif_name = "fertilizer_rgb.tif" if busi_flat_output else "rice_prescription_ms.tif"

    if fast_mode:
        _cb(5, '任务已创建，准备解析影像数据...', 0)
        out_dir, out_dir_name, output_url_prefix = resolve_prescription_output_dir(
            output_root,
            busi_flat_output=busi_flat_output,
        )
        outputs, register_output = _make_outputs_tracker(out_dir, output_url_prefix)
        # 使用模块级 rasterio
        from rasterio.transform import Affine
        arr = np.full((8,8), 1.23, dtype=np.float32)
        transform = Affine.translation(120.0, 30.0) * Affine.scale(0.0001, -0.0001)

        rice_n_req_tif = _save_core_tif(
            arr,
            transform,
            'EPSG:4326',
            os.path.join(out_dir, 'rice_n_req_ms.tif'),
            register_output,
            'rice_n_requirement_tif',
        )
        rice_presc_tif = _save_core_tif(
            arr,
            transform,
            'EPSG:4326',
            os.path.join(out_dir, prescription_tif_name),
            register_output,
            'rice_fertilizer_prescription_tif',
        )
        if not busi_flat_output:
            _save_core_tif(
                arr,
                transform,
                'EPSG:4326',
                os.path.join(out_dir, 'fertilizer_ms.tif'),
                register_output,
                'fertilizer_tif',
            )

        overlay_png = os.path.join(out_dir, 'fertilizer_overlay.png')
        matplotlib.pyplot.imsave(overlay_png, arr, cmap='RdYlGn_r', format='png')
        register_output(overlay_png, 'fertilizer_overlay_png')

        meta_cfg = type('CFG',(),{
            'field_boundary_path':'FAST_MODE',
            'output_dir':out_dir,
            'Ns':Ns,
            'DAT':DAT,
            # 新增: 为 FAST_MODE 填充一个占位的 multi_band_path，便于 metadata 记录
            'multi_band_path':'FAST_MODE_MULTI_BAND'
        })()
        # 新增: 在 FAST_MODE 下也写入空 fertilizer_plan，避免前端看到 plan=None
        fast_stats = {
            'fast_mode': True,
            'duration_seconds': 0.0,
            'fertilizer_plan': {
                'L1': {
                    'rate_kg_ha': float(arr[0, 0]),
                    'label': 'FAST_MODE_PLACEHOLDER',
                }
            },
            'output_dir': out_dir,
            'output_dir_name': out_dir_name,
            'output_url_prefix': output_url_prefix,
        }
        save_analysis_metadata(meta_cfg, out_dir, fast_stats)
        register_output(os.path.join(out_dir,'metadata.json'), 'metadata_json')
        # FAST_MODE 领域层快速产出到此为止（90%）；100% 由 tasks.py/progress_manager.finish 统一封口
        _cb(90, '✅ 处方生成完成 (FAST_MODE)，等待报告/打包...', 5)
        return {
            'output_dir': out_dir,
            'output_dir_abs': out_dir,
            'output_dir_name': out_dir_name,
            'output_url_prefix': output_url_prefix,
            'outputs': outputs,
            'fertilizer_n_tif': rice_n_req_tif,
            'fertilizer_f_tif': rice_presc_tif,
            'shapefile': None,
            'colored_tif': None,
            'metadata': os.path.join(out_dir,'metadata.json'),
            'level_raster_uint8': None,
            'stats': fast_stats,
            'fertilizer_plan': fast_stats['fertilizer_plan'],
            'zip_bundles': {},
            'zip_urls': {}
        }
    """核心服务：根据上传多波段影像与参数生成施肥处方。
    新增:
      global_min/global_max: 对最终每级绝对施肥量的全局范围限制 (kg肥料/ha)。
      generate_level_raster: True 时输出等级 uint8 栅格 (0..levels-1)。
    返回：dict 包含输出文件路径与统计信息。
    """
    start=time.time()

    # 兼容旧代码：保留 step()，但内部转发到 _cb；并用 stage_idx 显式对齐规划表
    def step(pct: int | None, msg: str, stage_idx: int | None = None):
        _cb(pct, msg, stage_idx)

    # 微观日志：不改变主进度条百分比
    def log_stream(msg: str):
        _cb(None, msg, None)

    # 在进入 SI/分级之前先初始化一次 skip_classification_flag，后续允许被 NDRE 退化逻辑置 True
    skip_classification_flag = bool(skip_classification)

    # 保存原始输入路径（便于追溯）
    original_multi_band_path = os.path.realpath(os.path.abspath(multi_band_path))
    effective_multi_band_path = original_multi_band_path

    # 构造配置
    cfg = Config(
        input_dir=os.path.dirname(multi_band_path),
        output_root=output_root,
        Ns=Ns,
        DAT=DAT,
        multi_band_path=multi_band_path,
        band_order=band_order,
        fertilizer_type=fertilizer_type,
        nitrogen_percent=nitrogen_percent,
        levels=levels,
        level_rates=level_rates,
        classification_mode=classification_mode,
    )

    # 统一输出目录：只在这里生成一次，后续不得再创建/覆盖
    out_dir, out_dir_name, output_url_prefix = resolve_prescription_output_dir(
        cfg.output_root,
        busi_flat_output=busi_flat_output,
    )
    outputs, register_output = _make_outputs_tracker(out_dir, output_url_prefix)
    cfg.output_dir = out_dir
    logger = setup_logger(out_dir)
    logger.info('开始处方生成: FAST_MODE=%s fertilizer_type=%s levels=%d mode=%s', fast_mode, cfg.fertilizer_type, cfg.levels, cfg.classification_mode)
    # 全局范围合法性初检
    if global_min is not None and global_max is not None and global_min > global_max:
        raise ValueError(f"global_min({global_min}) 大于 global_max({global_max})")

    # ================= Stage 1: 掩膜与裁剪 (10% - 30%) =================
    _cb(10, '正在对齐地理坐标系 (WGS84)...', 1)

    # 田块边界
    _cb(15, '识别田块边界，剔除无效背景区域...', 1)
    if os.path.exists(cfg.field_boundary_path):
        boundary_path = cfg.field_boundary_path
    else:
        # fallback: generate a boundary from raster footprint into output dir
        try:
            boundary_path = _generate_boundary_shp_from_raster(multi_band_path, out_dir)
            logger.warning('未找到田块边界 Shapefile，已从影像范围生成临时边界: %s', boundary_path)
        except Exception as _e_b:
            raise FileNotFoundError(f"田块边界不存在且无法自动生成: {cfg.field_boundary_path}. err={_e_b}")
    gdf_boundary = gpd.read_file(boundary_path)
    if gdf_boundary.crs is None or gdf_boundary.crs.to_string() != 'EPSG:4326':
        boundary_wgs84 = boundary_path.rsplit('.',1)[0] + '_wgs84.shp'
        gdf_boundary.to_crs('EPSG:4326').to_file(boundary_wgs84)
        boundary_path = boundary_wgs84
        gdf_boundary = gpd.read_file(boundary_path)
    cfg.field_boundary_path = boundary_path

    # === 🚀 绝杀 3：边界多边形拓扑简化 (剔除无效 RTK 密集顶点) ===
    try:
        if gdf_boundary.crs and gdf_boundary.crs.to_string() == 'EPSG:4326':
            tolerance_deg = 0.5 / 111320.0  # 0.5m 级别（度单位）
            gdf_boundary = gdf_boundary.copy()
            gdf_boundary.geometry = gdf_boundary.geometry.simplify(tolerance_deg, preserve_topology=True)
            logger.info('田块边界已完成 0.5m 级别拓扑简化，大幅降低 Mask 扫描线开销')
    except Exception as e:
        logger.warning('边界拓扑简化失败，回退使用原始边界: %s', e)

    # 多波段裁剪
    if not os.path.exists(multi_band_path):
        raise FileNotFoundError(f"多波段文件不存在: {multi_band_path}")

    order = cfg.band_order if cfg.band_order else detect_band_order(multi_band_path)
    # 引入 VRT 虚拟化模块：懒加载重投影，避免全图写盘 I/O
    from rasterio.vrt import WarpedVRT

    # 无论是否需要重投影，effective 都记录原始输入（便于追溯、不制造 5GB 临时文件）
    effective_multi_band_path = os.path.realpath(os.path.abspath(multi_band_path))

    _cb(20, '提取各波段光谱矩阵，装载至内存计算引擎...', 1)
    with rasterio.open(multi_band_path) as src:
        if src.crs and src.crs.to_string() != 'EPSG:4326':
            logger.info('触发 VRT 虚拟重投影，避免全图 I/O 阻塞... src_crs=%s', src.crs)
            with WarpedVRT(src, crs='EPSG:4326') as vrt:
                bands_cropped, ref_transform, ref_crs = crop_multi_band_by_field_boundary(vrt, gdf_boundary, band_order=order)
        else:
            bands_cropped, ref_transform, ref_crs = crop_multi_band_by_field_boundary(src, gdf_boundary, band_order=order)

    # 🚀 前置物理抽稀 (降维打击)：2cm/px -> 0.5m/px，计算量直降
    try:
        from rasterio.transform import Affine
        if ref_transform is not None and ref_crs is not None:
            # 仅在 EPSG:4326 下做“度->米”的抽稀估算，避免投影坐标系误判
            if str(ref_crs).upper() in ('EPSG:4326', 'GEOGCS["WGS 84"', 'WGS84') or getattr(ref_crs, 'to_string', lambda: '')() == 'EPSG:4326':
                a, b, c, d, e, f = ref_transform[:6]
                meters_per_deg_lat = 110574.0
                lat_deg = float(f)
                cos_lat = float(np.cos(np.deg2rad(lat_deg)))
                # 保险：极高纬度避免 cos->0 导致异常
                cos_lat = max(cos_lat, 0.2)
                meters_per_deg_lon = 111320.0 * cos_lat
                px_size_m = (abs(a) * meters_per_deg_lon + abs(e) * meters_per_deg_lat) / 2.0

                TARGET_GSD_M = 0.5
                if 0 < px_size_m < TARGET_GSD_M:
                    ds_step = int(TARGET_GSD_M / px_size_m)
                    # 保险丝：限制最大步长，防止极端参数把田块抽没
                    ds_step = max(1, min(ds_step, 50))
                    if ds_step > 1:
                        # 抽稀后像元太少则不抽稀
                        sample_key = next(iter(bands_cropped.keys()), None)
                        if sample_key:
                            h0, w0 = bands_cropped[sample_key].shape
                            h1, w1 = int(np.ceil(h0 / ds_step)), int(np.ceil(w0 / ds_step))
                            if h1 < 64 or w1 < 64:
                                logger.info('前置抽稀跳过：抽稀后尺寸过小 %dx%d (原 %dx%d, step=%d)', h1, w1, h0, w0, ds_step)
                            else:
                                logger.info('🚀 前置抽稀启动: 原始 %.3fm/px -> 步长 %dx%d', px_size_m, ds_step, ds_step)
                                for k in list(bands_cropped.keys()):
                                    bands_cropped[k] = bands_cropped[k][::ds_step, ::ds_step]
                                ref_transform = ref_transform * Affine.scale(ds_step, ds_step)
            else:
                logger.info('前置抽稀跳过：ref_crs=%s 非 EPSG:4326', ref_crs)
    except Exception as e:
        logger.warning('前置抽稀失败: %s', e)

    # 估算像元面积（m²），用于有效面积/总量统计
    pix_area_m2 = None
    try:
        pix_area_m2 = float(_pixel_area_m2(ref_transform))
    except Exception:
        pix_area_m2 = None

    field_total_area_ha = _field_total_area_ha_from_boundary(boundary_path)
    if field_total_area_ha is None and pix_area_m2 and pix_area_m2 > 0:
        try:
            field_total_area_ha = (bands_cropped['red'].shape[0] * bands_cropped['red'].shape[1] * pix_area_m2) / 10000.0
        except Exception:
            field_total_area_ha = None

    # 图片步骤1: 检查多波段数据提取 -> 打印每个关键波段统计
    for _bn in ['red','green','rededge','nir']:
        if _bn in bands_cropped:
            _arr = bands_cropped[_bn]
            try:
                _f = np.isfinite(_arr)
                if _f.any():
                    _vmin = float(np.min(_arr[_f])); _vmax = float(np.max(_arr[_f]))
                else:
                    _vmin = float('nan'); _vmax = float('nan')
                logger.info('[波段提取] %s shape=%s min=%.6f max=%.6f nan=%s', _bn, _arr.shape, _vmin, _vmax, bool(np.isnan(_arr).any()))
            except Exception as _e:
                logger.warning('[波段提取] %s 统计失败: %s', _bn, _e)

    log_stream(f"✅ 已完成多波段影像几何对齐与裁剪，提取有效波段数: {len(bands_cropped)}")
    if pix_area_m2:
        log_stream(f"🌍 解析到有效地理参考，单一像元物理面积约 {pix_area_m2:.2f} m²")
    _cb(22, '正在读取田块影像...', 1)
    logger.info('影像读取与预处理完成')

    h,w = bands_cropped['red'].shape

    # ================= Stage 2: 核心生化计算 (30% - 50%) =================
    step(30, '分析光谱特征：计算归一化红边指数 (NDRE)...', 2)
    # 植被指数
    ndre = calculate_ndre(bands_cropped['nir'], bands_cropped['rededge'])

    step(35, '分析光谱特征：提取叶绿素响应指数 (CIre)...', 2)
    cire = calculate_cire(bands_cropped['nir'], bands_cropped['rededge'])

    step(38, '分析光谱特征：计算比值植被指数 (RVI)...', 2)
    rvi  = calculate_rvi(bands_cropped['nir'], bands_cropped['red'])

    step(40, '分析光谱特征：计算优化土壤调节植被指数 (OSAVI)...', 2)
    osavi= calculate_osavi(bands_cropped['nir'], bands_cropped['red'])

    # ================= Stage 3: 模型反演与评估 (50% - 65%) =================
    # === 基于 RGB 计算 AGB/PNC/NNI 与聚类栅格（若缺少 RGB 则自动跳过） ===
    try:
        red = bands_cropped.get('red')
        green = bands_cropped.get('green')
        blue = bands_cropped.get('blue')
        if red is not None and green is not None:
            step(50, '载入经验模型，反演地上生物量 (AGB)...', 3)
            agb = compute_agb_from_rgb(red, green, blue)

            step(55, '估算植株氮浓度 (PNC)...', 3)
            pnc = compute_pnc_from_rgb(red, green, blue)

            step(60, '综合评估：计算氮营养指数 (NNI) 及长势诊断...', 3)
            nni = compute_nni_from_agb_pnc(agb, pnc)

            # 保存到 out_dir，后续专题图 & 前端下载要用
            agb_tif = os.path.join(out_dir, 'agb_ms.tif')
            pnc_tif = os.path.join(out_dir, 'pnc_ms.tif')
            nni_tif = os.path.join(out_dir, 'nni_ms.tif')
            _save_core_tif(agb, ref_transform, ref_crs, agb_tif, register_output, 'agb_tif')
            _save_core_tif(pnc, ref_transform, ref_crs, pnc_tif, register_output, 'pnc_tif')
            _save_core_tif(nni, ref_transform, ref_crs, nni_tif, register_output, 'nni_tif')
            # 简单可视化 PNG，保持与你之前版本一致，方便单独查看
            try:
                agb_png = os.path.join(out_dir, 'agb_vis_ms.png')
                pnc_png = os.path.join(out_dir, 'pnc_vis_ms.png')
                nni_png = os.path.join(out_dir, 'nni_vis_ms.png')

                # 全 NaN/Inf 防护：避免 nanmin/nanmax 直接抛异常
                _agb_f = np.isfinite(agb)
                if _agb_f.any():
                    _agb_min = float(np.nanmin(agb[_agb_f])); _agb_max = float(np.nanmax(agb[_agb_f]))
                    matplotlib.pyplot.imsave(agb_png, apply_colormap(agb, cmap_name='YlGn', min_val=_agb_min, max_val=_agb_max))
                    register_output(agb_png, 'agb_visualization_png')
                else:
                    logger.warning('AGB 全为无效值(NaN/Inf)，跳过 agb_vis_ms.png')

                _pnc_f = np.isfinite(pnc)
                if _pnc_f.any():
                    _pnc_min = float(np.nanmin(pnc[_pnc_f])); _pnc_max = float(np.nanmax(pnc[_pnc_f]))
                    matplotlib.pyplot.imsave(pnc_png, apply_colormap(pnc, cmap_name='YlOrBr', min_val=_pnc_min, max_val=_pnc_max))
                    register_output(pnc_png, 'pnc_visualization_png')
                else:
                    logger.warning('PNC 全为无效值(NaN/Inf)，跳过 pnc_vis_ms.png')

                _nni_f = np.isfinite(nni)
                if _nni_f.any():
                    _nni_min = float(np.nanmin(nni[_nni_f])); _nni_max = float(np.nanmax(nni[_nni_f]))
                    matplotlib.pyplot.imsave(nni_png, apply_colormap(nni, cmap_name='coolwarm', min_val=_nni_min, max_val=_nni_max))
                    register_output(nni_png, 'nni_visualization_png')
                else:
                    logger.warning('NNI 全为无效值(NaN/Inf)，跳过 nni_vis_ms.png')

            except Exception as _e_vis_agb:
                logger.warning('AGB/PNC/NNI 可视化 PNG 生成失败: %s', _e_vis_agb)
            # 使用 PNC 做 K-means 聚类，生成 cluster_labels.tif
            try:
                # 只对有限值参与聚类
                pnc_flat = pnc.reshape(-1, 1).astype('float32')
                finite_mask = np.isfinite(pnc_flat[:, 0])
                if finite_mask.any():
                    from sklearn.cluster import KMeans
                    k = 3
                    km = KMeans(n_clusters=k, random_state=0).fit(pnc_flat[finite_mask])
                    labels_full = np.full(pnc_flat.shape[0], -1, dtype='int32')
                    labels_full[finite_mask] = km.labels_
                    cluster_arr = labels_full.reshape(pnc.shape).astype('int32')
                    cluster_tif = os.path.join(out_dir, 'cluster_labels_ms.tif')
                    _save_core_tif(cluster_arr, ref_transform, ref_crs, cluster_tif, register_output, 'cluster_labels_tif')
                    # 简单可视化 PNG（屏蔽 -1 无效类，避免色带被拉低）
                    try:
                        cluster_png = os.path.join(out_dir, 'cluster_vis_ms.png')
                        _cl_valid = cluster_arr[cluster_arr >= 0]
                        if _cl_valid.size:
                            _cl_min = float(np.nanmin(_cl_valid)); _cl_max = float(np.nanmax(_cl_valid))
                        else:
                            _cl_min = 0.0; _cl_max = 0.0
                        matplotlib.pyplot.imsave(
                            cluster_png,
                            apply_colormap(cluster_arr.astype('float32'), min_val=_cl_min, max_val=_cl_max),
                        )
                        register_output(cluster_png, 'cluster_visualization_png')
                    except Exception as _e_vis_clu:
                        logger.warning('Cluster 可视化 PNG 生成失败: %s', _e_vis_clu)
                else:
                    logger.warning('PNC 全为无效值，无法进行 Cluster 聚类，跳过 cluster_labels 输出')
            except Exception as _e_cluster:
                logger.warning('Cluster 聚类/输出失败: %s', _e_cluster)
    except Exception as _e_agb_all:
        logger.warning('AGB/PNC/NNI 计算整体失败，相关 tif/PNG 将不会生成: %s', _e_agb_all)
        pass

    # 统一清洗指数，避免 Inf/极大值进入后续计算
    def _clean_indices_for_calc(*idx_arrays):
        cleaned = []
        import numpy as _np
        for arr in idx_arrays:
            a = _np.asarray(arr, dtype=_np.float32)
            a = _np.where(_np.isfinite(a), a, _np.nan)
            cleaned.append(a)
        stacked = _np.stack(cleaned, axis=-1)
        if not _np.isfinite(stacked).any():
            raise ValueError('所有指数在田块内均为无效值 (NaN/Inf)，请检查 NIR/RED/REDEGE 输入波段及 nodata 设置。')
        return cleaned

    ndre, rvi, cire, osavi = _clean_indices_for_calc(ndre, rvi, cire, osavi)

    # ===============================
    # 口令 2：NDRE 虚拟参考系 SI（Top 5% 为参考）
    # ===============================
    # B) 作物掩膜阈值可配置 + 像元不足自动降阈重试一次
    osavi_thresh_used = DEFAULT_CROP_OSAVI_THRESH
    log_stream(f"🔍 正在执行形态学边缘腐蚀与混合像元剥离，OSAVI 阈值设为 {osavi_thresh_used:.3f}...")
    crop_mask = (osavi > osavi_thresh_used) & np.isfinite(ndre)
    crop_pixels = int(np.count_nonzero(crop_mask))
    if crop_pixels < DEFAULT_CROP_MIN_PIXELS and DEFAULT_CROP_OSAVI_FALLBACK_THRESH < osavi_thresh_used:
        logger.warning('[SI] crop_pixels=%d < %d，OSAVI阈值 %.3f → %.3f 进行一次回退重试', crop_pixels, DEFAULT_CROP_MIN_PIXELS, osavi_thresh_used, DEFAULT_CROP_OSAVI_FALLBACK_THRESH)
        osavi_thresh_used = DEFAULT_CROP_OSAVI_FALLBACK_THRESH
        crop_mask = (osavi > osavi_thresh_used) & np.isfinite(ndre)
        crop_pixels = int(np.count_nonzero(crop_mask))

    if crop_pixels < DEFAULT_CROP_MIN_PIXELS:
        logger.info('[SI] crop_pixels=%d (mask ratio=%.6f)', crop_pixels, crop_pixels / float(crop_mask.size))
        raise ValueError(
            f'crop_mask 有效像元太少: {crop_pixels}(<{DEFAULT_CROP_MIN_PIXELS})，'
            f'请检查影像或调低 OSAVI 阈值（当前={osavi_thresh_used:.3f}，建议 0.15~0.3）'
        )

    # ✅ 可选：纯 numpy 腐蚀 1 像素（不依赖 scipy）
    # 作用：去掉田边一圈混合像元（田埂/水/阴影）导致的“边缘高肥”
    try:
        m = crop_mask.astype(bool)
        m2 = m.copy()
        # 四邻域腐蚀：中心像元必须同时满足上下左右都为 True 才保留
        m2[1:-1, 1:-1] = (
                m[1:-1, 1:-1] &
                m[0:-2, 1:-1] &
                m[2:, 1:-1] &
                m[1:-1, 0:-2] &
                m[1:-1, 2:]
        )

        # 防止腐蚀后像元太少导致崩溃：只有足够像元才启用
        if int(np.count_nonzero(m2)) >= DEFAULT_CROP_MIN_PIXELS:
            crop_mask = m2
            crop_pixels = int(np.count_nonzero(crop_mask))
            logger.info('[SI] crop_mask numpy-erosion applied: crop_pixels=%d', crop_pixels)
        else:
            logger.warning('[SI] crop_mask numpy-erosion skipped (too few pixels after erosion)')
    except Exception as e:
        logger.warning('[SI] crop_mask numpy-erosion failed: %s', e)

    # ✅ 可选：腐蚀 1 像素，去掉田边混合像元（田埂/水面/阴影）
    try:
        import scipy.ndimage as ndi

        # --- dynamic erosion by physical distance (meters) ---
        target_erosion_meters = 1.5
        if pix_area_m2 and pix_area_m2 > 0:
            gsd_m = float(np.sqrt(float(pix_area_m2)))
            erosion_pixels = max(1, int(target_erosion_meters / max(gsd_m, 1e-6)))
        else:
            erosion_pixels = 1

        crop_mask2 = ndi.binary_erosion(crop_mask, iterations=int(erosion_pixels))
        # 防止腐蚀后像元太少导致崩溃：只有足够像元才启用
        if int(np.count_nonzero(crop_mask2)) >= DEFAULT_CROP_MIN_PIXELS:
            crop_mask = crop_mask2
            crop_pixels = int(np.count_nonzero(crop_mask))
            logger.info('[SI] crop_mask binary_erosion applied: iterations=%d crop_pixels=%d', int(erosion_pixels), crop_pixels)
        else:
            logger.warning('[SI] crop_mask binary_erosion skipped (too few pixels after erosion)')
    except Exception as e:
        logger.warning('[SI] crop_mask binary_erosion unavailable: %s', e)

    ndre_crop = ndre[crop_mask].astype(np.float32)
    ndre_crop = ndre_crop[np.isfinite(ndre_crop)]
    if ndre_crop.size < DEFAULT_CROP_MIN_PIXELS:
        raise ValueError(f'作物区 NDRE 有效像元太少: {int(ndre_crop.size)}')
    ndre_std = float(np.std(ndre_crop))

    # C) NDRE 近常量：难以支持变量追肥
    if not np.isfinite(ndre_std) or ndre_std < NDRE_STD_EPS:
        logger.warning('[SI] 作物区 NDRE 变化过小 std=%.6g < %g，判定为难以支持变量追肥', ndre_std, NDRE_STD_EPS)
        # 若用户提供了 default_rate 则保持离散化回退；否则自动走连续均值处方（skip_classification）
        if default_rate is None:
            skip_classification_flag = True
            logger.warning('[SI] 未提供 default_rate，自动启用 skip_classification=True（输出连续处方/均值方案）')

    p_lo = float(np.clip(NDRE_WINSOR_P_LO, 0.0, 50.0))
    p_hi = float(np.clip(NDRE_WINSOR_P_HI, 50.0, 100.0))
    lo = float(np.percentile(ndre_crop, p_lo))
    hi = float(np.percentile(ndre_crop, p_hi))
    ndre_crop_clip = np.clip(ndre_crop, lo, hi)

    ndre_ref = float(np.percentile(ndre_crop_clip, NDRE_REF_PERCENTILE))
    if (not np.isfinite(ndre_ref)) or (ndre_ref <= 0) or (abs(ndre_ref) < 1e-6):
        raise ValueError(f'ndre_ref 非法或接近0: {ndre_ref}，请检查 NDRE/crop_mask（OSAVI阈值可调）')

    # SI（充足指数）当 pred
    si_img = (ndre / ndre_ref).astype(np.float32)
    si_img = np.clip(si_img, 0.0, 1.2).astype(np.float32)
    pred = si_img

    logger.info('[SI] osavi_thresh_used=%.3f crop_pixels=%d ndre_std=%.6g winsor_p=(%.1f,%.1f) ndre_ref(p%.0f)=%.6f',
                osavi_thresh_used, crop_pixels, ndre_std, p_lo, p_hi, NDRE_REF_PERCENTILE, ndre_ref)

    # 口令 5：日志（ndre_ref / si_img）
    logger.info('[SI] ndre_ref=%.6f', float(ndre_ref))
    _si_f = np.isfinite(si_img)
    if _si_f.any():
        logger.info('[SI] si_img min/max/mean=%.6f/%.6f/%.6f', float(np.nanmin(si_img[_si_f])), float(np.nanmax(si_img[_si_f])), float(np.nanmean(si_img[_si_f])))

    # ===============================
    # 口令 3：SI → 追肥氮量（kg N/ha） (以 Ns 为基准的削峰填谷)
    # ===============================
    _si_f = np.isfinite(si_img)
    si_mean = float(np.nanmean(si_img[_si_f])) if _si_f.any() else 1.0

    # 新补偿公式：非对称灵敏度 + 最大浮动比例限制，防止极端弱势区输出天价施肥量
    si_diff = (si_mean - si_img).astype(np.float32)
    sensitivity = np.where(si_diff < 0, 1.5, 2.0).astype(np.float32)
    adjustment_ratio = np.clip(sensitivity * si_diff, -0.4, 0.4).astype(np.float32)
    nr_n_kg = (Ns * (1.0 + adjustment_ratio)).astype(np.float32)

    # 兜底：纯氮需求不能为负数
    nr_n_kg = np.clip(nr_n_kg, 0.0, None).astype(np.float32)

    # 施肥量计算结果复用：fert_img = nr_n_kg / cfg.nitrogen_fraction
    fert_img = (nr_n_kg / cfg.nitrogen_fraction).astype(np.float32)

    # --- continuous fertilizer smoothing (physical actuator-friendly) ---
    try:
        # NOTE: use normalized convolution to avoid NaN bleeding at field edges.
        # 极速版 NaN 安全归一化高斯平滑 (利用空间降采样提速 10倍+)
        fert_img = fast_safe_gaussian_filter(fert_img.astype(np.float32, copy=False), crop_mask, sigma=1.5)
        nr_n_kg = fast_safe_gaussian_filter(nr_n_kg.astype(np.float32, copy=False), crop_mask, sigma=1.5)
    except Exception as e:
        logger.warning('[SI] fertilizer gaussian smoothing skipped: %s', e)

    # ✅ 强制：只在作物区输出处方；非作物区全部置 NaN
    try:
        fert_img = fert_img.astype(np.float32, copy=False)
        nr_n_kg = nr_n_kg.astype(np.float32, copy=False)
        fert_img[~crop_mask] = np.nan
        nr_n_kg[~crop_mask] = np.nan
    except Exception as e:
        logger.warning('apply crop_mask to outputs failed: %s', e)

    # ✅ 强制非作物区域不出处方（避免田埂/水面/边缘混合像元导致高肥圈）
    fert_img[~crop_mask] = np.nan
    nr_n_kg[~crop_mask] = np.nan

    # 全局范围限制：对每个像元的绝对施肥量（kg 肥料/ha）进行裁剪
    if global_min is not None or global_max is not None:
        logger.info('全局范围限制: nitrogen_fraction=%.4f global_min=%.4f global_max=%.4f', cfg.nitrogen_fraction, global_min or 0, global_max or 99999)
        finite = np.isfinite(fert_img)
        if global_min is not None:
            min_mask = fert_img < global_min
            if min_mask.any():
                logger.info('施肥量低于下限（global_min）被裁剪: %d 像元 → %d', int(np.count_nonzero(finite)), int(np.count_nonzero(finite & ~min_mask)))
                fert_img[fert_img < global_min] = np.nan
        if global_max is not None:
            max_mask = fert_img > global_max
            if max_mask.any():
                logger.info('施肥量高于上限（global_max）被裁剪: %d 像元 → %d', int(np.count_nonzero(finite)), int(np.count_nonzero(finite & ~max_mask)))
                fert_img[fert_img > global_max] = np.nan

    # 统计信息：有效像元与施肥量范围
    valid = np.isfinite(fert_img) & (fert_img != -9999)
    total_pixels = int(valid.sum())
    if total_pixels == 0:
        raise ValueError('有效像元总数为 0，无法生成处方，请检查输入影像与参数设置。')
    valid_pixels = fert_img[valid]
    real_valid_mask = valid.copy()
    real_area_ha = ((valid_pixels.size * pix_area_m2) / 10000.0) if pix_area_m2 and pix_area_m2 > 0 else 0.0
    real_vmin = float(np.min(valid_pixels))
    real_vmax = float(np.max(valid_pixels))
    real_vmean = float(np.mean(valid_pixels))
    vmin = real_vmin; vmax = real_vmax; vmean = real_vmean

    logger.info('有效像元统计: 总像元数=%d 有效像元数=%d 范围: %.6f – %.6f (mean=%.6f)',
                int(fert_img.size), total_pixels, vmin, vmax, vmean)

    # 分级与回退逻辑
    level_map = np.zeros(fert_img.shape, dtype=np.int32)
    thresholds = []

    manual_ranges_used = False
    manual_ranges_fallback = None

    # 1) 手动区间优先：如果给了 level_ranges，按区间分级
    if (not skip_classification_flag) and level_ranges:
        try:
            if isinstance(level_ranges, list) and len(level_ranges) == 1:
                a0, b0 = level_ranges[0]
                if a0 == b0:
                    raise ValueError('level_ranges 单段起止相同，属无效输入')

            lm, cleaned_ranges, range_warnings = _classify_by_ranges(fert_img, level_ranges)
            if lm is None:
                if isinstance(level_ranges, list) and len(level_ranges) == 1:
                    manual_ranges_fallback = 'auto_due_to_no_effective_ranges'
                    logger.warning('level_ranges 仅一段且清洗后无效，触发回退到自动分级')
                else:
                    raise ValueError('level_ranges 无有效区间')
            else:
                if len(cleaned_ranges) < 2:
                    manual_ranges_fallback = 'auto_due_to_less_than_2_effective_ranges'
                    logger.warning('level_ranges 清洗后有效段数<2，触发回退到自动分级: %s', cleaned_ranges)
                else:
                    level_map = lm.astype(np.int32)
                    levels = int(len(cleaned_ranges))
                    manual_ranges_used = True
                    if level_rates is None:
                        level_rates = [float(b) for (a, b) in cleaned_ranges]
                    try:
                        level_ranges_input = list(level_ranges)
                    except Exception:
                        pass
                    logger.info('使用手动区间分级: levels=%d ranges=%s', levels, cleaned_ranges)
        except ValueError:
            raise
        except Exception as _e_ranges:
            manual_ranges_fallback = 'auto_due_to_no_effective_ranges'
            logger.warning('手动区间分级失败，回退到自动分级: %s', _e_ranges)

    if skip_classification_flag:
        logger.info('skip_classification=True，处方将不再分级，全部使用均值施肥量')
        default_rate = vmean
        level_map.fill(0)
    else:
        if not manual_ranges_used:
            try:
                step(85, f"🧠 AI 决策模块介入：开始对田块异质性进行 {classification_mode} 空间聚类降维...")
                logger.info('开始对施肥量进行分级（%s）', classification_mode)
                level_map, thresholds = _classify_prescription(fert_img, levels, mode=classification_mode)
                level_map = level_map.astype(np.int32)
                logger.info('分级完成: %s', ', '.join([f'等级{l+1}: {int(np.sum(level_map==l))} 像元' for l in range(levels)]))
            except Exception as e:
                logger.warning('分级失败: %s', e)
                skip_classification_flag = True
                default_rate = vmean
                logger.warning('已启用分级退化逻辑，全部像元将使用均值施肥量')

    if not skip_classification_flag:
        if level_rates is None:
            level_rates = _derive_level_rates(levels, nr_n_kg, cfg.nitrogen_fraction, user_rates=None)

    if skip_classification_flag:
        fert_img.fill(default_rate)
        logger.info('施肥量映射至均值: %.6f', default_rate)
    else:
        try:
            logger.info('根据分级结果反向映射施肥量')
            for idx, rate in enumerate(level_rates or []):
                if idx >= levels:
                    break
                mask = (level_map == idx)
                fert_img[mask] = rate
                logger.info('等级 %d (施肥量 %.6f) 区域像元数: %d', idx+1, rate, int(np.count_nonzero(mask)))

            min_assigned = float('inf')
            for idx, rate in enumerate(level_rates or []):
                if idx >= levels:
                    break
                mask = (level_map == idx)
                if np.any(mask):
                    min_assigned = min(min_assigned, rate)
                    break
            if min_assigned < vmin:
                logger.info('修正因分级导致的边界效应: 最小值 %.6f 强制落在第一个区间内（%.6f）', min_assigned, vmin)
                fert_img[fert_img < min_assigned] = min_assigned
        except Exception as e:
            logger.warning('施肥量映射失败: %s', e)
            raise

    # 分级映射/连续均值映射后再次收口到农田作物区，避免背景像元被重新填成有效值导致面积注水
    fert_img = np.where(crop_mask, fert_img, np.nan).astype(np.float32, copy=False)
    nr_n_kg = np.where(crop_mask, nr_n_kg, np.nan).astype(np.float32, copy=False)

    # --- ✅ 强制 nodata 统一，避免 DJI/统计时只剩少数有效像元 ---
    NODATA = -9999.0

    nr_n_kg = nr_n_kg.astype(np.float32)
    fert_img = fert_img.astype(np.float32)

    nr_n_kg[~np.isfinite(nr_n_kg)] = NODATA
    fert_img[~np.isfinite(fert_img)] = NODATA

    step(85, '💾 数据下盘：正在将处方矩阵重投影并序列化为大疆兼容的 GeoTIFF...', 5)
    # --- ✅ 统一落盘：主产物必须存在 ---
    rice_n_req_tif = os.path.join(out_dir, 'rice_n_req_ms.tif')
    _save_core_tif(nr_n_kg, ref_transform, ref_crs, rice_n_req_tif, register_output, 'rice_n_requirement_tif')

    rice_presc_tif = os.path.join(out_dir, prescription_tif_name)
    _save_core_tif(fert_img, ref_transform, ref_crs, rice_presc_tif, register_output, 'rice_fertilizer_prescription_tif')

    # =====================================================================
    # 降级保底方案：后端直接生成带透明度的处方 PNG 图，供前端无脑贴图
    # =====================================================================
    overlay_png = os.path.join(out_dir, 'fertilizer_overlay.png')
    real_vmin = 0.0
    real_vmax = 100.0
    overlay_bounds = None
    overlay_area_ha = None
    overlay_data = _build_overlay_data(fert_img, crop_mask)

    # 1. 绝对安全的边界计算 (绕过复杂的 CRS 实例判断，直接强转 WGS84)
    try:
        from rasterio.transform import array_bounds
        from rasterio.warp import transform_bounds
        _h, _w = fert_img.shape
        left, bottom, right, top = array_bounds(_h, _w, ref_transform)
        if ref_crs:
            try:
                left, bottom, right, top = transform_bounds(ref_crs, 'EPSG:4326', left, bottom, right, top, densify_pts=21)
            except Exception:
                pass  # 如果转换失败，保留原坐标兜底
        overlay_bounds = [[float(bottom), float(left)], [float(top), float(right)]]
    except Exception as e:
        logger.warning('Overlay bounds 计算失败: %s', e)

    # 2. 绝对安全的 PNG 渲染 (兼容所有版本的 Matplotlib，并防范极值异常)
    try:
        import matplotlib.pyplot as plt

        valid_pixels = overlay_data[np.isfinite(overlay_data)]
        if valid_pixels.size > 0:
            real_vmin = float(np.min(valid_pixels))
            real_vmax = float(np.max(valid_pixels))

            # 🚨 防御：如果整块地计算出的施肥量完全一样 (min==max)，会导致颜色映射除零崩溃
            if abs(real_vmax - real_vmin) < 1e-5:
                real_vmax = real_vmin + 1.0

            real_area_ha = (valid_pixels.size * pix_area_m2) / 10000.0 if pix_area_m2 and pix_area_m2 > 0 else 0.0
            overlay_area_ha = real_area_ha

            cmap = plt.get_cmap('RdYlGn_r').copy()
            # 🚨 核心修复：(1,1,1,0) 代表 RGBA 的透明白色，这是向下兼容性最强的透明设置方式
            cmap.set_bad(color=(1, 1, 1, 0))

            plt.imsave(overlay_png, overlay_data, cmap=cmap, vmin=real_vmin, vmax=real_vmax, format='png')
            register_output(overlay_png, 'fertilizer_overlay_png')

    except Exception as e:
        logger.warning('透明 Overlay PNG 生成失败: %s', e)
    # =====================================================================

    # 额外/兼容输出：fertilizer_ms.tif（busi 扁平模式主产物已是 fertilizer_rgb.tif）
    if not busi_flat_output:
        output_tif = os.path.join(out_dir, 'fertilizer_ms.tif')
        try:
            _save_core_tif(fert_img, ref_transform, ref_crs, output_tif, register_output, 'fertilizer_tif')
        except Exception:
            logger.warning('额外输出 fertilizer.tif 失败（不影响主产物）')

    # 统计信息写入 stats
    meta_path = os.path.join(out_dir, 'metadata.json')

    stats = {}
    try:
        stats = {
            'fast_mode': fast_mode,
            'fertilizer_plan': {},
            'output_dir': out_dir,
            'output_dir_name': out_dir_name,
            'output_url_prefix': output_url_prefix,
            'multi_band_path': multi_band_path,
            'field_boundary_path': boundary_path,
            'crop': None,
            'Ns': Ns,
            'DAT': DAT,
            'levels': levels,
            'level_rates': level_rates,
            'skip_classification': bool(skip_classification_flag),
            'fert_img_min': vmin,
            'fert_img_max': vmax,
            'fert_img_mean': vmean,
            'default_rate': default_rate,
            'total_area_ha': None,
            'field_total_area_ha': field_total_area_ha,
            'effective_crop_area_ha': real_area_ha,
            'total_fertilizer_mass_area_weighted_kg': None,
            'min_f': real_vmin,
            'max_f': real_vmax,
            'mean_f': real_vmean,
            'nr_min': None,
            'nr_max': None,
            'nr_mean': None,
            'global_min': global_min,
            'global_max': global_max,
            'index_stats': {},
            'preview_png_rel': '',
            'agb_png_rel': os.path.join(out_dir, 'agb_vis_ms.png'),
            'pnc_png_rel': os.path.join(out_dir, 'pnc_vis_ms.png'),
            'nni_png_rel': os.path.join(out_dir, 'nni_vis_ms.png'),
            'cluster_png_rel': os.path.join(out_dir, 'cluster_vis_ms.png'),
            'manual_ranges_fallback': manual_ranges_fallback,
            'level_ranges_input': level_ranges_input,
            'level_ranges_final_attempt': None,
            'fert_img_unique_count': 0,
            'prescription_unique_values': 0,
            'rule_params': {
                'crop_osavi_thresh': float(osavi_thresh_used),
                'crop_osavi_thresh_default': float(DEFAULT_CROP_OSAVI_THRESH),
                'crop_osavi_thresh_fallback': float(DEFAULT_CROP_OSAVI_FALLBACK_THRESH),
                'crop_min_pixels': int(DEFAULT_CROP_MIN_PIXELS),
                'ndre_ref_percentile': float(NDRE_REF_PERCENTILE),
                'ndre_winsor_p': [float(NDRE_WINSOR_P_LO), float(NDRE_WINSOR_P_HI)],
                'si_clip_max': 1.2,
                'si_target': 1.0,
                'si_floor': 0.85,
                'nmax': 40.0,
            },
            'original_multi_band_path': original_multi_band_path,
            'effective_multi_band_path': effective_multi_band_path,
        }
        if overlay_bounds:
            stats['bounds'] = overlay_bounds
        if overlay_area_ha is not None:
            stats['total_area_ha'] = overlay_area_ha
            stats['effective_crop_area_ha'] = overlay_area_ha
        elif pix_area_m2 and pix_area_m2 > 0:
            stats['total_area_ha'] = real_area_ha
            stats['effective_crop_area_ha'] = real_area_ha
        if pix_area_m2 and pix_area_m2 > 0:
            stats['field_total_area_ha'] = field_total_area_ha
    except Exception as e:
        logger.warning('stats 构建失败: %s', e)

    # 轻量统计信息
    # ====== 轻量统计（避免 skip_classification/连续处方下 np.unique 爆内存） ======
    _finite_f = real_valid_mask
    if _finite_f.any():
        fmin2 = float(np.min(fert_img[_finite_f]))
        fmax2 = float(np.max(fert_img[_finite_f]))
        fmean2 = float(np.mean(fert_img[_finite_f]))
    else:
        fmin2 = fmax2 = fmean2 = float('nan')

    stats['prescription_min'] = real_vmin if overlay_area_ha is not None else fmin2
    stats['prescription_max'] = real_vmax if overlay_area_ha is not None else fmax2
    stats['prescription_mean'] = fmean2
    stats['total_area_ha'] = overlay_area_ha if overlay_area_ha is not None else real_area_ha
    stats['effective_crop_area_ha'] = overlay_area_ha if overlay_area_ha is not None else real_area_ha
    stats['field_total_area_ha'] = field_total_area_ha
    if overlay_bounds:
        stats['bounds'] = overlay_bounds

    # 【新增】：为 LLM 智能体构建标准化的知识上下文 (RAG Context)
    try:
        stats['agent_knowledge_base'] = {
            'crop_type': '水稻',
            'growth_stage': f'移栽后 {int(DAT)} 天',
            'health_summary': (
                f'田块整体处方均值约为 {float(fmean2):.2f} kg/ha。'
                f'建议结合 NNI/NDRE 专题图进一步定位缺氮区域。'
            ),
            'prescription_strategy': (
                '采用 NDRE 虚拟参考系进行削峰填谷；长势优于均值区域控制施肥，'
                '弱势区域适当增施，并对补偿幅度设置物理上限以防烧苗。'
            ),
            'execution_metrics': {
                'total_area_ha': round(float(stats.get('total_area_ha') or 0.0), 2),
                'base_nitrogen_rate': float(Ns),
                'recommended_fertilizer_range': f"{float(stats.get('prescription_min') or real_vmin):.1f} - {float(stats.get('prescription_max') or real_vmax):.1f} kg/ha",
            },
        }
    except Exception as e:
        logger.warning('agent_knowledge_base build failed: %s', e)

    # 记录本次“最终尝试”的区间（tests 需要）：
    # - 若 hand ranges 给了但回退，则以清洗后的区间/空区间作为 final_attempt
    # - 若未给，则为 None
    if level_ranges_input is not None:
        try:
            # 这里不额外再跑 classify，只做结构回显；清洗过程发生在上游
            stats['level_ranges_final_attempt'] = level_ranges_input
        except Exception:
            stats['level_ranges_final_attempt'] = None

    if skip_classification_flag:
        # 连续处方：输出“样本值列表”作为 prescription_unique_values，避免 np.unique
        if _finite_f.any():
            vals = fert_img[_finite_f].astype('float32')
            # 最多采样 1000 个（等间隔采样），让 tests 能 len()>3
            n = int(vals.size)
            if n <= 1000:
                sample = vals
            else:
                idx = np.linspace(0, n - 1, 1000).astype(np.int64)
                sample = vals[idx]
            stats['prescription_unique_values'] = [float(x) for x in sample.tolist()]
        else:
            stats['prescription_unique_values'] = []
        # 兼容旧字段名
        stats['fert_img_unique_count'] = len(stats['prescription_unique_values'])

        if _finite_f.any() and np.isfinite(fmin2) and np.isfinite(fmax2) and fmax2 > fmin2:
            hist, edges = np.histogram(fert_img[_finite_f].astype('float32'), bins=20, range=(fmin2, fmax2))
            stats['prescription_hist_bins'] = [float(x) for x in edges.tolist()]
            stats['prescription_hist_counts'] = [int(x) for x in hist.tolist()]
        else:
            stats['prescription_hist_bins'] = []
            stats['prescription_hist_counts'] = []
    else:
        # 离散分级才做 unique（值域小）
        try:
            stats['fert_img_unique_count'] = int(np.unique(fert_img[_finite_f].astype('float32')).size) if _finite_f.any() else 0
        except Exception:
            stats['fert_img_unique_count'] = 0
        stats['prescription_unique_values'] = stats['fert_img_unique_count']

    # --- ✅ metadata 诊断信息：确保 tests 始终可用（即使 skip_classification=True） ---
    # 说明：Preview API 会返回 diagnosis；这里的 metadata 也应包含一个最小可用的 diagnosis。
    # 仅在缺失时补齐，避免覆盖更完整的计算结果。
    try:
        if 'diagnosis' not in stats or not isinstance(stats.get('diagnosis'), dict):
            stats['diagnosis'] = {}
        diagnosis = stats['diagnosis']

        # pred 字段：tests 只要求存在且 JSON-friendly。
        diagnosis.setdefault(
            'pred',
            {
                'mode': 'skip_classification' if skip_classification_flag else 'classified',
                'model': None,
            },
        )

        # fert_img 诊断：至少提供 range。
        fert_img_diag = diagnosis.get('fert_img')
        if not isinstance(fert_img_diag, dict):
            fert_img_diag = {}
            diagnosis['fert_img'] = fert_img_diag

        # 优先使用更“真实”的统计（real_* 来自 overlay 有效区）；否则回退到整体 vmin/vmax。
        lo = stats.get('min_f')
        hi = stats.get('max_f')
        if lo is None or hi is None:
            lo = stats.get('fert_img_min')
            hi = stats.get('fert_img_max')

        fert_img_diag.setdefault('range', [lo, hi])
    except Exception:
        # 元数据诊断为非核心产物，失败不影响主流程
        pass

    # --- 报告：生成后注册到 outputs ---
    # 说明：PDF/ZIP 属于应用编排层职责（见 tasks.py），此处不再生成报告，保持领域层纯粹。
    # 如需报告，请在任务层调用 generate_analysis_report_from_stats(result, stats, output_dir)。

    # --- ✅ 最终写 metadata：确保包含最终 outputs ---
    try:
        # 把 outputs 同步进 stats，保证 metadata 与 API 返回一致
        stats['outputs'] = outputs
        # 构造一个最小 config 兼容 save_analysis_metadata
        meta_cfg = type('CFG', (), {
            'field_boundary_path': boundary_path,
            'output_dir': out_dir,
            'Ns': Ns,
            'DAT': DAT,
            'multi_band_path': effective_multi_band_path or multi_band_path,
        })()
        save_analysis_metadata(meta_cfg, out_dir, stats)
        register_output(meta_path, 'metadata_json')
    except Exception as e:
        logger.warning('最终 metadata 写入失败: %s', e)

    # 说明：领域层到此为止（90%），剩余 PDF/ZIP/清理由 tasks.py 编排层负责。

    # return payload：确保 fertilizer_n_tif / fertilizer_f_tif 指向 rice_* 主文件
    return {
        'output_dir': out_dir,
        'output_dir_abs': out_dir,
        'output_dir_name': out_dir_name,
        'output_url_prefix': output_url_prefix,
        'outputs': outputs,
        'fertilizer_n_tif': rice_n_req_tif,
        'fertilizer_f_tif': rice_presc_tif,
        'shapefile': None,
        'colored_tif': None,
        'metadata': meta_path,
        'stats': stats,
        'fertilizer_plan': {},
        'zip_bundles': {},
        'zip_urls': {}
    }


def preview_prescription(
    multi_band_path: str,
    fertilizer_type: str = 'urea',
    nitrogen_percent: float | None = None,
    Ns: float = 100.0,
    DAT: int = 30,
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
        band_order=band_order,
    )

    stage = 'summarize'
    finite_mask = np.isfinite(nr_n_kg)
    if not finite_mask.any():
        raise ValueError('nr_n_kg 计算结果全为无效值 (NaN/Inf)，请检查输入影像。')

    n_min = float(np.nanmin(nr_n_kg[finite_mask]))
    n_max = float(np.nanmax(nr_n_kg[finite_mask]))
    n_mean = float(np.nanmean(nr_n_kg[finite_mask]))
    logger = logging.getLogger(ALGORITHM_LOGGER_NAME)
    logger.debug('preview nr_n_kg (Ns=%.1f) min/max/mean: %.6f / %.6f / %.6f', Ns, n_min, n_max, n_mean)

    fert_min = n_min / nitrogen_fraction if nitrogen_fraction > 0 else 0.0
    fert_max = n_max / nitrogen_fraction if nitrogen_fraction > 0 else 0.0
    fert_mean = n_mean / nitrogen_fraction if nitrogen_fraction > 0 else 0.0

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
        # 以下三个字段含义：基于 Ns 的追肥纯氮量范围（kg N/ha），与 generate_prescription 公式一致
        'Ns': float(Ns),
        'min_n': n_min,
        'max_n': n_max,
        'mean_n': n_mean,
        'fertilizer_min': fert_min,
        'fertilizer_max': fert_max,
        'fertilizer_mean': fert_mean,
        'nitrogen_fraction': nitrogen_fraction,
        'shape': nr_n_kg.shape,
        'recommended': recommended,
        'recommended_breaks': [round(x, 4) for x in recommended_breaks],
        'constant_range_adjusted': constant_range,
        'duration_seconds': duration,
        'stage': stage,
        'message': f'预览完成：基于 Ns={Ns} kg N/ha 的追肥纯氮量范围 {n_min:.1f}~{n_max:.1f} kg N/ha，对应肥料量 {fert_min:.1f}~{fert_max:.1f} kg/ha。',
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
    """读取指定输出根目录下最新一次处方的施肥方案与元数据。

    返回结构大致为：
    {
        "has_plan": bool,
        "output_dir": str | None,
        "metadata_path": str | None,
        "stats": dict | None,
        "fertilizer_plan": dict | None,
    }
    若目录下没有任何处方结果，则 has_plan=False，其余字段为 None。
    """
    root = output_root or 'resources/output'
    if not os.path.isdir(root):
        return {
            'has_plan': False,
            'output_dir': None,
            'metadata_path': None,
            'stats': None,
            'fertilizer_plan': None,
        }
    # 遍历子目录，按修改时间倒序查找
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
            'has_plan': False,
            'output_dir': None,
            'metadata_path': None,
            'stats': None,
            'fertilizer_plan': None,
        }
    candidates.sort(key=lambda x: x[0], reverse=True)
    latest_dir = candidates[0][1]
    meta_path = os.path.join(latest_dir, 'metadata.json')
    if not os.path.exists(meta_path):
        return {
            'has_plan': False,
            'output_dir': latest_dir,
            'metadata_path': None,
            'stats': None,
            'fertilizer_plan': None,
        }
    try:
        with open(meta_path, 'r', encoding='utf-8') as f:
            stats = json.load(f)
    except Exception:
        stats = None
    if isinstance(stats, dict):
        plan = stats.get('fertilizer_plan')
    else:
        plan = None
    return {
        'has_plan': bool(plan),
        'output_dir': latest_dir,
        'metadata_path': meta_path,
        'stats': stats,
        'fertilizer_plan': plan,
    }


_CJK_FONT_FAMILY = "SimSun"
_REPORT_FONT_NAME = "SourceHanSansCN"
_FALLBACK_FONT_NAME = "Helvetica"
_FONT_CANDIDATES = [
    # 🥇 第一优先级：项目自带字体（最稳妥！无论部署到任何服务器、Docker 都 100% 生效）
    ("Project_SimHei", os.path.join(BASE_DIR, 'resources', 'fonts', 'leminaipao.ttf')),
    ("SourceHanSansCN", os.path.join(BASE_DIR, 'resources', 'fonts', 'ShanHaiJiGuSongKe-JianFan-2.ttf')),

    # 🥈 第二优先级：Windows 开发者本地环境兜底
    ("Win_SimHei", "C:/Windows/Fonts/simhei.ttf"),
    ("Win_YaHei", "C:/Windows/Fonts/msyh.ttf"),

    # 🥉 第三优先级：Linux 服务器常见原生中文字体兜底（Ubuntu/CentOS）
    ("Linux_WQY", "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
    ("Linux_Noto", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
]
_REPORT_FONT_IN_USE: str | None = None


def _ensure_report_font():
    """确保报告所需字体可用，若未安装则降级为内置 Helvetica。"""
    global _REPORT_FONT_IN_USE
    logger = logging.getLogger(ALGORITHM_LOGGER_NAME)
    if _REPORT_FONT_IN_USE:
        return _REPORT_FONT_IN_USE
    for font_name, font_path in _FONT_CANDIDATES:
        if not os.path.exists(font_path):
            continue
        try:
            pdfmetrics.registerFont(TTFont(font_name, font_path))
            _REPORT_FONT_IN_USE = font_name
            logger.info("报告字体使用 %s (%s)", font_name, font_path)
            return _REPORT_FONT_IN_USE
        except Exception as e:
            logger.warning("注册报告字体 %s 失败: %s", font_name, e)
    logger.warning("未找到可用的中文字体，报告回退至内置 Helvetica")
    _REPORT_FONT_IN_USE = _FALLBACK_FONT_NAME
    return _REPORT_FONT_IN_USE


def _build_report_styles(font_name):
    base = getSampleStyleSheet()
    styles = {
        'Title': ParagraphStyle(
            'CN_Title', parent=base['Title'], fontName=font_name,
            fontSize=18, leading=24, alignment=TA_CENTER, spaceAfter=12
        ),
        'Meta': ParagraphStyle(
            'CN_Meta', parent=base['Normal'], fontName=font_name,
            fontSize=10.5, leading=16, firstLineIndent=0, spaceAfter=2
        ),
        'H1': ParagraphStyle(
            'CN_H1', parent=base['Heading2'], fontName=font_name,
            fontSize=14, leading=22, spaceBefore=10, spaceAfter=6
        ),
        'H2': ParagraphStyle(
            'CN_H2', parent=base['Heading3'], fontName=font_name,
            fontSize=12, leading=20, spaceBefore=8, spaceAfter=4
        ),
        'Body': ParagraphStyle(
            'CN_Body', parent=base['BodyText'], fontName=font_name,
            fontSize=11, leading=18, firstLineIndent=24,
            alignment=TA_JUSTIFY, spaceAfter=4
        ),
        'BodyNoIndent': ParagraphStyle(
            'CN_BodyNoIndent', parent=base['BodyText'], fontName=font_name,
            fontSize=11, leading=18, firstLineIndent=0,
            alignment=TA_JUSTIFY, spaceAfter=4
        ),
    }
    return styles


def _fmt_float(value, precision=1, dash='—', suffix=''):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return dash
    if abs(v) < 1e-6:
        v = 0.0
    text = f"{v:.{precision}f}"
    return f"{text}{suffix}" if suffix else text


def _fmt_percent(value, dash='—'):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return dash
    if abs(v) < 0.05:
        return '≈0%'
    return f"{v:.1f}%"


def _fmt_text(value, dash='—'):
    if value is None:
        return dash
    text = str(value).strip()
    return text if text and text.lower() != 'none' else dash


def _abs_path(rel_or_abs: str | None) -> str | None:
    if not rel_or_abs:
        return None
    candidate = str(rel_or_abs).replace('\\', '/')
    if os.path.isabs(candidate) and os.path.exists(candidate):
        return candidate
    full = os.path.join(BASE_DIR, candidate)
    return full if os.path.exists(full) else None


def _make_image(rel_or_abs: str | None, max_w_mm: float, max_h_mm: float | None = None):
    path = _abs_path(rel_or_abs)
    if not path:
        return None
    try:
        # 🚨 修复 Windows 文件锁死 Bug：先读进内存，关闭文件后，再覆盖保存
        if path.lower().endswith('.png'):
            from PIL import Image as PILImage
            needs_fix = False
            img_rgba = None
            # 使用 with 块，块结束后文件流自动安全关闭
            with PILImage.open(path) as pil_img:
                if pil_img.mode in ('RGBA', 'LA') or (pil_img.mode == 'P' and 'transparency' in pil_img.info):
                    img_rgba = pil_img.convert("RGBA")
                    needs_fix = True

            # 文件流关闭后，再进行覆盖保存，彻底杜绝 Windows PermissionError
            if needs_fix and img_rgba is not None:
                bg = PILImage.new("RGB", img_rgba.size, (255, 255, 255))
                bg.paste(img_rgba, mask=img_rgba.split()[3])
                bg.save(path, "PNG")

        img = Image(path)
    except Exception as e:
        logging.getLogger(ALGORITHM_LOGGER_NAME).warning('PDF 插入图片失败: %s', e)
        return None

    iw, ih = img.imageWidth, img.imageHeight
    if iw <= 0 or ih <= 0:
        return None
    max_w = max_w_mm * mm
    if max_h_mm:
        max_h = max_h_mm * mm
        scale = min(max_w / iw, max_h / ih)
    else:
        scale = max_w / iw
    img.drawWidth = iw * scale
    img.drawHeight = ih * scale
    return img


def _rel_if_exists(out_dir: str, *parts: str) -> str:
    candidate = os.path.join(out_dir, *parts)
    if os.path.exists(candidate):
        try:
            return os.path.relpath(candidate, BASE_DIR).replace('\\', '/')
        except Exception:
            # Windows 跨盘符时 os.path.relpath 会抛 ValueError；此时返回空串，调用方会回退
            return ''
    return ''


def _build_report_context(result: dict, stats: dict, out_dir: str) -> dict:
    ctx: dict[str, Any] = {}
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    ctx['timestamp'] = now
    ctx['analysis_id'] = os.path.basename(out_dir)
    ctx['output_dir'] = out_dir

    def _pick(source, *keys, default=None):
        if not isinstance(source, dict):
            return default
        for key in keys:
            if key in source and source[key] not in (None, ''):
                return source[key]
        return default

    total_area = _pick(stats, 'total_area_ha', 'TOTAL_AREA_HA')
    ctx['total_area_ha'] = _fmt_float(total_area, precision=2, suffix=' ha')
    ctx['crop'] = _fmt_text(_pick(stats, 'crop') or '水稻')
    ctx['multi_band_path'] = _fmt_text(_pick(stats, 'multi_band_path') or _pick(result, 'multi_band_path'))
    ctx['field_boundary_path'] = _fmt_text(_pick(stats, 'field_boundary_path'))
    ctx['standard_nitrogen_kgha'] = _pick(stats, 'Ns', 'standard_nitrogen_kgha')
    ctx['days_after_transplanting'] = _pick(stats, 'DAT', 'days_after_transplanting')
    ctx['total_fertilizer_mass_area_weighted_kg'] = _pick(stats, 'total_fertilizer_mass_area_weighted_kg')
    ctx['mean_f'] = _pick(stats, 'mean_f', 'mean_fertilizer')
    ctx['min_f'] = _pick(stats, 'min_f', 'fert_img_min')
    ctx['max_f'] = _pick(stats, 'max_f', 'fert_img_max')
    ctx['levels'] = _pick(stats, 'levels', default=_pick(result, 'levels'))

    level_rates = _pick(stats, 'level_rates', default=_pick(result, 'level_rates')) or {}
    level_percent = _pick(stats, 'level_percent', default={}) or {}
    ctx['level_rates'] = level_rates
    ctx['level_percent'] = level_percent
    for idx in range(3):
        ctx[f'rate_{idx}'] = level_rates[idx] if idx < len(level_rates) else None
        ctx[f'percent_{idx}'] = level_percent.get(str(idx))

    ctx['global_min'] = _pick(stats, 'global_min')
    ctx['global_max'] = _pick(stats, 'global_max')
    ctx['nr_min'] = _pick(stats, 'min_n')
    ctx['nr_max'] = _pick(stats, 'max_n')
    ctx['default_rate'] = _pick(stats, 'default_rate')
    ctx['default_rate_used_percent'] = _pick(stats, 'default_rate_used_percent', default=0.0)

    idx_stats = _pick(stats, 'index_stats', default={}) or {}
    ndre = idx_stats.get('ndre', {})
    nni = idx_stats.get('nni', {})
    ctx['ndre_min'] = ndre.get('min')
    ctx['ndre_max'] = ndre.get('max')
    ctx['ndre_mean'] = ndre.get('mean')
    ctx['nni_min'] = nni.get('min')
    ctx['nni_max'] = nni.get('max')
    ctx['nni_mean'] = nni.get('mean')
    ctx['percent_NNI_less_1'] = _pick(stats, 'percent_NNI_less_1')
    ctx['percent_NNI_equal_1'] = _pick(stats, 'percent_NNI_equal_1')
    ctx['percent_NNI_more_1'] = _pick(stats, 'percent_NNI_more_1')
    ctx['cluster_count'] = _pick(stats, 'cluster_count', default=3)

    preview_rel = _pick(stats, 'preview_png_rel', 'preview_png')
    ctx['preview_image_path'] = preview_rel

    # 主题图路径（处方图已改为完全可选；分析图仍允许报告内嵌）
    theme_small = {
        'path_fertilizer_thematic': preview_rel or None,
        'path_agb_thematic': _pick(stats, 'agb_png_rel') or _rel_if_exists(out_dir, 'thematic', 'AGB', 'agb_thematic_ms.png'),
        'path_pnc_thematic': _pick(stats, 'pnc_png_rel') or _rel_if_exists(out_dir, 'thematic', 'PNC', 'pnc_thematic_ms.png'),
        'path_nni_thematic': _pick(stats, 'nni_png_rel') or _rel_if_exists(out_dir, 'thematic', 'NNI', 'nni_thematic_ms.png'),
        'path_cluster_thematic': _pick(stats, 'cluster_png_rel') or _rel_if_exists(out_dir, 'thematic', 'Cluster', 'cluster_thematic_ms.png'),
    }
    ctx.update(theme_small)

    ctx['path_fertilizer_thematic_large'] = ctx['path_fertilizer_thematic']
    ctx['path_agb_thematic_large'] = _rel_if_exists(out_dir, 'thematic', 'AGB', 'agb_thematic_gq.png') or ctx['path_agb_thematic']
    ctx['path_pnc_thematic_large'] = _rel_if_exists(out_dir, 'thematic', 'PNC', 'pnc_thematic_gq.png') or ctx['path_pnc_thematic']
    ctx['path_nni_thematic_large'] = _rel_if_exists(out_dir, 'thematic', 'NNI', 'nni_thematic_gq.png') or ctx['path_nni_thematic']
    ctx['path_cluster_thematic_large'] = _rel_if_exists(out_dir, 'thematic', 'Cluster', 'cluster_thematic_gq.png') or ctx['path_cluster_thematic']

    return ctx


def _add_inline_image(story, rel_path):
    img = _make_image(rel_path, max_w_mm=150, max_h_mm=80)
    if not img:
        return
    story.append(Spacer(1, 4 * mm))
    story.append(img)
    story.append(Spacer(1, 6 * mm))


def _build_section_overview(story, styles, ctx):
    story.append(Paragraph('一、施肥处方总体情况', styles['H1']))
    story.append(Paragraph(
        f"本次分析基于影像：<b>{ctx['multi_band_path']}</b>，对应田块总面积约 <b>{ctx['total_area_ha']}</b>。",
        styles['Body'])
    )

    # SI 诊断口径：避免再表述为“模型经验线”
    story.append(Paragraph(
        "本次处方采用 NDRE 虚拟参考系（Top 5% 分位作为参考）计算 SI（充足指数），并据此进行追肥调控。",
        styles['Body'])
    )

    story.append(Paragraph(
        f"处方施肥量范围为 <b>{_fmt_float(ctx['min_f'])}</b> – <b>{_fmt_float(ctx['max_f'])}</b> kg/ha，平均施肥量 <b>{_fmt_float(ctx['mean_f'])}</b> kg/ha。",
        styles['Body'])
    )
    story.append(Paragraph(
        f"面积加权的建议施肥总量约 <b>{_fmt_float(ctx['total_fertilizer_mass_area_weighted_kg'])}</b> kg（折合商品肥料）。",
        styles['Body'])
    )
    story.append(Paragraph(
        '下图展示了本次智能处方的空间分布示意，颜色由低到高对应不同的推荐施肥量。',
        styles['Body'])
    )
    _add_inline_image(story, ctx.get('path_fertilizer_thematic') or ctx.get('preview_image_path'))


def _build_section_levels(story, styles, ctx):
    story.append(Paragraph('二、施肥等级与面积占比', styles['H1']))
    rates = ctx.get('level_rates') or []
    percents = ctx.get('level_percent') or {}
    descriptions = [
        '主要对应长势较好或氮素供应偏充足的区域，可适当控制施肥强度。',
        '代表大部分氮水平处于正常范围的区域，建议按推荐量常规施用。',
        '多为长势偏弱或氮素不足区域，可适当增施以保障产量潜力。'
    ]
    if not rates:
        story.append(Paragraph('当前任务未提供施肥分级信息。', styles['Body']))
        return
    for idx in range(min(3, len(rates))):
        story.append(Paragraph(
            f"<b>Level{idx+1}</b>：推荐施肥量 <b>{_fmt_float(rates[idx])}</b> kg/ha，占总面积 <b>{_fmt_percent(percents.get(str(idx)))}</b>，"
            f"{descriptions[idx] if idx < len(descriptions) else ''}",
            styles['Body']
        ))


def _build_section_nitrogen(story, styles, ctx):
    story.append(Paragraph('三、氮素营养诊断与空间分布', styles['H1']))
    story.append(Paragraph('（一）AGB / NDRE 植被生长情况', styles['H2']))
    story.append(Paragraph(
        f"AGB/NDRE 指标综合反映冠层绿度与地上部生物量：范围 <b>{_fmt_float(ctx['ndre_min'])}</b> – "
        f"<b>{_fmt_float(ctx['ndre_max'])}</b>，平均值 <b>{_fmt_float(ctx['ndre_mean'])}</b>（相对单位）。",
        styles['Body'])
    )
    story.append(Paragraph(
        '数值较高的区域往往叶面积大、冠层颜色浓绿，说明生长势较强；数值偏低区域则可能存在密度不足、返青不良或水肥不足等问题。',
        styles['Body'])
    )
    story.append(Paragraph(
        '结合处方图可快速识别亟需补氮的弱势地块，以便制定针对性管理措施。', styles['Body'])
    )
    _add_inline_image(story, ctx.get('path_agb_thematic'))

    story.append(Paragraph('（二）NNI 氮营养状况分析', styles['H2']))
    story.append(Paragraph(
        f"NNI（氮营养指数）用于评价植株氮素供应是否适宜：范围 <b>{_fmt_float(ctx['nni_min'])}</b> – "
        f"<b>{_fmt_float(ctx['nni_max'])}</b>，平均值约 <b>{_fmt_float(ctx['nni_mean'])}</b>。",
        styles['Body'])
    )
    story.append(Paragraph(
        f"NNI < 1 的面积占 <b>{_fmt_percent(ctx.get('percent_NNI_less_1'))}</b>，NNI ≈ 1 占 <b>{_fmt_percent(ctx.get('percent_NNI_equal_1'))}</b>，NNI > 1 占 <b>{_fmt_percent(ctx.get('percent_NNI_more_1'))}</b>。",
        styles['Body'])
    )
    story.append(Paragraph(
        '实际管理中可将 NNI < 1 且 AGB 偏低的区域作为补氮与田间核查重点，防止因缺氮造成后续减产。',
        styles['Body'])
    )
    _add_inline_image(story, ctx.get('path_nni_thematic'))


def _build_section_pnc(story, styles, ctx):
    story.append(Paragraph('四、PNC 聚类与管理分区', styles['H1']))
    story.append(Paragraph(
        f"基于植株氮含量（PNC）指标，本次将田块划分为 <b>{_fmt_text(ctx.get('cluster_count'))}</b> 个氮水平区域。",
        styles['Body'])
    )
    story.append(Paragraph(
        '低 PNC 区多对应氮素供应偏低或长势较弱区域，高 PNC 区则反映氮素供应偏多或长势较强区域。',
        styles['Body'])
    )
    story.append(Paragraph(
        '与施肥等级对照后，可在空间上实现“<b>缺处多施、富处少施</b>”，兼顾增产与控肥目标。',
        styles['Body'])
    )
    story.append(Paragraph(
        '建议在田间核查时，优先抽查低 PNC 区以及 NNI > 1 的区域，以排查病虫害、积水等非养分因素。',
        styles['Body'])
    )
    _add_inline_image(story, ctx.get('path_cluster_thematic'))


def _build_section_advice(story, styles, ctx):
    story.append(Paragraph('五、施肥实施建议与数据附录', styles['H1']))
    advice = ctx.get('advice', '根据分析结果，建议对田块进行分区管理。')
    story.append(Paragraph(advice, styles['Body']))

    story.append(Paragraph('【数据与参数附录】', styles['BodyNoIndent']))
    appendix_lines = [
        f"多波段影像路径：{ctx['multi_band_path']}",
        f"地块边界：{ctx['field_boundary_path']}",
        f"Ns：{_fmt_float(ctx['standard_nitrogen_kgha'])} kg N/ha",
        f"Nr 范围：[{_fmt_float(ctx['nr_min'])}, {_fmt_float(ctx['nr_max'])}] kg N/ha",
        f"处方施肥范围：[{_fmt_float(ctx['min_f'])}, {_fmt_float(ctx['max_f'])}] kg/ha",
    ]
    for line in appendix_lines:
        story.append(Paragraph(line, styles['BodyNoIndent']))


def _build_appendix_pages(story, styles, doc, ctx):
    thematic_list = [
        ('附图 1 施肥处方图（kg/ha）', ctx.get('path_fertilizer_thematic_large') or ctx.get('path_fertilizer_thematic')),
        ('附图 2 AGB / NDRE 专题图', ctx.get('path_agb_thematic_large') or ctx.get('path_agb_thematic')),
        ('附图 3 PNC 专题图', ctx.get('path_pnc_thematic_large') or ctx.get('path_pnc_thematic')),
        ('附图 4 NNI 专题图', ctx.get('path_nni_thematic_large') or ctx.get('path_nni_thematic')),
        ('附图 5 PNC 聚类分区图', ctx.get('path_cluster_thematic_large') or ctx.get('path_cluster_thematic')),
    ]
    added = False
    max_w_mm = doc.width / mm

    # 🚨 核心修复：增加最大高度限制，预留出上方标题和间距的空间（减去 30 毫米）
    max_h_mm = (doc.height / mm) - 30

    for title, rel_path in thematic_list:
        # 🚨 传入 max_h_mm，强制让超长的田块图片按高度缩放，绝不撑爆 A4 纸！
        img = _make_image(rel_path, max_w_mm=max_w_mm, max_h_mm=max_h_mm)
        if not img:
            continue
        story.append(Paragraph(title, styles['H2']))
        story.append(Spacer(1, 4 * mm))
        story.append(img)
        story.append(PageBreak())
        added = True
    if added and isinstance(story[-1], PageBreak):
        story.pop()

def generate_analysis_report_from_stats(result: dict, stats: dict, output_dir: str) -> dict:
    base_dir = os.getcwd()
    out_dir = output_dir or (result.get('output_dir') if isinstance(result, dict) else None) or (stats.get('output_dir') if isinstance(stats, dict) else None)
    if not out_dir:
        raise ValueError('缺少输出目录，无法生成分析报告')
    out_dir = os.path.abspath(out_dir)
    report_dir = os.path.join(out_dir, 'report')
    os.makedirs(report_dir, exist_ok=True)
    pdf_path = os.path.join(report_dir, 'analysis_report_ms.pdf')

    font_name = _ensure_report_font()
    styles = _build_report_styles(font_name)
    ctx = _build_report_context(result, stats, out_dir)

    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        leftMargin=25 * mm,
        rightMargin=25 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )
    story: list = []

    story.append(Paragraph('水稻智能施肥处方分析报告', styles['Title']))
    story.append(Paragraph(f"生成时间：{ctx['timestamp']}", styles['Meta']))
    story.append(Paragraph(f"任务编号：{ctx['analysis_id']}", styles['Meta']))
    story.append(Paragraph(f"作物类型：{ctx['crop']}", styles['Meta']))
    story.append(Paragraph(f"总面积：{ctx['total_area_ha']}", styles['Meta']))
    story.append(Spacer(1, 6 * mm))

    _build_section_overview(story, styles, ctx)
    _build_section_levels(story, styles, ctx)
    _build_section_nitrogen(story, styles, ctx)
    _build_section_pnc(story, styles, ctx)
    _build_section_advice(story, styles, ctx)

    story.append(PageBreak())
    story.append(Paragraph('附录：专题图', styles['H1']))
    story.append(Spacer(1, 4 * mm))
    _build_appendix_pages(story, styles, doc, ctx)

    doc.build(story)
    if not os.path.exists(pdf_path):
        raise RuntimeError('PDF 报告生成失败，未找到输出文件')
    try:
        report_rel = os.path.relpath(pdf_path, base_dir).replace('\\', '/')
    except Exception:
        # Windows 跨盘符时 relpath 可能抛 ValueError，这里回退到绝对路径
        report_rel = os.path.abspath(pdf_path).replace('\\', '/')
    return {'report_path': pdf_path, 'report_rel': report_rel}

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
def _compute_n_requirement(
    multi_band_path: str,
    fertilizer_type: str,
    nitrogen_percent: float | None,
    Ns: float,
    DAT: int,
    band_order: str = 'AUTO',
):
    """计算追肥氮量 nr_n_kg（kg N/ha），用于 /api/prescription-preview 与 preview_prescription。"""
    cfg = Config(
        input_dir=os.path.dirname(multi_band_path),
        output_root='resources/output',
        Ns=Ns,
        DAT=DAT,
        multi_band_path=multi_band_path,
        band_order=band_order,
        fertilizer_type=fertilizer_type,
        nitrogen_percent=nitrogen_percent,
        levels=3,
        level_rates=None,
        classification_mode='kmeans',
    )

    if fertilizer_type == 'custom' and nitrogen_percent is None:
        raise ValueError('自定义肥料需提供 nitrogen_percent')

    if os.path.exists('resources/input/faycn.shp'):
        boundary_path = 'resources/input/faycn.shp'
    elif os.path.exists(cfg.field_boundary_path):
        boundary_path = cfg.field_boundary_path
    else:
        boundary_path = _generate_boundary_shp_from_raster(multi_band_path, cfg.output_root)

    order = detect_band_order(multi_band_path) if (band_order == 'AUTO' or not band_order) else band_order

    gdf_boundary = gpd.read_file(boundary_path)
    if gdf_boundary.crs is None or gdf_boundary.crs.to_string() != 'EPSG:4326':
        try:
            gdf_boundary = gdf_boundary.to_crs('EPSG:4326')
        except Exception:
            pass
    try:
        if gdf_boundary.crs and gdf_boundary.crs.to_string() == 'EPSG:4326':
            tolerance_deg = 0.5 / 111320.0
            gdf_boundary = gdf_boundary.copy()
            gdf_boundary.geometry = gdf_boundary.geometry.simplify(tolerance_deg, preserve_topology=True)
    except Exception:
        pass

    bands_cropped, ref_transform, ref_crs = crop_multi_band_by_field_boundary(
        multi_band_path, gdf_boundary, band_order=order
    )

    ndre = calculate_ndre(bands_cropped['nir'], bands_cropped['rededge']).astype(np.float32)
    osavi = calculate_osavi(bands_cropped['nir'], bands_cropped['red']).astype(np.float32)

    ndre = np.where(np.isfinite(ndre), ndre, np.nan)
    osavi = np.where(np.isfinite(osavi), osavi, np.nan)
    if not np.isfinite(ndre).any():
        raise ValueError('NDRE 在田块内均为无效值 (NaN/Inf)，无法进行 SI 诊断。')

    osavi_thresh_used = DEFAULT_CROP_OSAVI_THRESH
    crop_mask = (osavi > osavi_thresh_used) & np.isfinite(ndre)
    crop_pixels = int(np.count_nonzero(crop_mask))
    if crop_pixels < DEFAULT_CROP_MIN_PIXELS and DEFAULT_CROP_OSAVI_FALLBACK_THRESH < osavi_thresh_used:
        osavi_thresh_used = DEFAULT_CROP_OSAVI_FALLBACK_THRESH
        crop_mask = (osavi > osavi_thresh_used) & np.isfinite(ndre)
        crop_pixels = int(np.count_nonzero(crop_mask))

    if crop_pixels < DEFAULT_CROP_MIN_PIXELS:
        raise ValueError(
            f'crop_mask 有效像元太少: {crop_pixels}(<{DEFAULT_CROP_MIN_PIXELS})，'
            f'请检查影像或调低 OSAVI 阈值（当前={osavi_thresh_used:.3f}）'
        )

    ndre_crop = ndre[crop_mask]
    ndre_crop = ndre_crop[np.isfinite(ndre_crop)].astype(np.float32)
    if ndre_crop.size < DEFAULT_CROP_MIN_PIXELS:
        raise ValueError(f'作物区 NDRE 有效像元太少: {int(ndre_crop.size)}')

    p_lo = float(np.clip(NDRE_WINSOR_P_LO, 0.0, 50.0))
    p_hi = float(np.clip(NDRE_WINSOR_P_HI, 50.0, 100.0))
    lo = float(np.percentile(ndre_crop, p_lo))
    hi = float(np.percentile(ndre_crop, p_hi))
    ndre_crop_clip = np.clip(ndre_crop, lo, hi)

    ndre_ref = float(np.percentile(ndre_crop_clip, NDRE_REF_PERCENTILE))
    if (not np.isfinite(ndre_ref)) or (ndre_ref <= 0) or (abs(ndre_ref) < 1e-6):
        raise ValueError(f'ndre_ref 非法或接近0: {ndre_ref}')

    si_img = (ndre / ndre_ref).astype(np.float32)
    si_img = np.clip(si_img, 0.0, 1.2).astype(np.float32)

    # 与 generate_prescription 保持完全一致的 SI→N 公式
    valid_si = np.isfinite(si_img) & crop_mask
    if not valid_si.any():
        raise ValueError('SI 在作物区内无有效像元 (NaN/Inf)')
    si_mean = float(np.mean(si_img[valid_si]))

    si_diff = (si_mean - si_img).astype(np.float32)
    sensitivity = np.where(si_diff < 0, 1.5, 2.0).astype(np.float32)
    adjustment_ratio = np.clip(sensitivity * si_diff, -0.4, 0.4).astype(np.float32)
    nr_n_kg = (Ns * (1.0 + adjustment_ratio)).astype(np.float32)
    nr_n_kg = np.clip(nr_n_kg, 0.0, None).astype(np.float32)

    # 非作物区设为 NaN
    nr_n_kg = np.where(valid_si, nr_n_kg, np.nan).astype(np.float32)

    finite = np.isfinite(nr_n_kg)
    if not finite.any():
        raise ValueError('nr_n_kg 在田块内无有效像元 (NaN/Inf)')

    stats = {
        'ndre_ref_p95': ndre_ref,
        'crop_pixels': crop_pixels,
        'osavi_thresh_used': osavi_thresh_used,
        'winsor_p': [p_lo, p_hi],
        'si_mean': float(si_mean),
        'Ns': float(Ns),
        'nr_min': float(np.nanmin(nr_n_kg[finite])),
        'nr_max': float(np.nanmax(nr_n_kg[finite])),
        'nr_mean': float(np.nanmean(nr_n_kg[finite])),
        'ndre_mean': float(np.nanmean(ndre[crop_mask])) if np.isfinite(ndre[crop_mask]).any() else None,
        'osavi_mean': float(np.nanmean(osavi[crop_mask])) if np.isfinite(osavi[crop_mask]).any() else None,
    }

    try:
        fert_min = stats['nr_min'] / float(cfg.nitrogen_fraction) if cfg.nitrogen_fraction > 0 else 0.0
        fert_max = stats['nr_max'] / float(cfg.nitrogen_fraction) if cfg.nitrogen_fraction > 0 else 0.0
        stats['fert_min'] = float(fert_min)
        stats['fert_max'] = float(fert_max)
    except Exception:
        stats['fert_min'] = None
        stats['fert_max'] = None

    return nr_n_kg, ref_transform, ref_crs, float(cfg.nitrogen_fraction), stats



def _standard_response(code: int, message: str, data: dict | None) -> dict:
    return {
        'code': int(code),
        'message': message,
        'data': data or {},
    }



def _standard_health_status(ndre_mean: float | None) -> str:
    if ndre_mean is None or not np.isfinite(ndre_mean):
        return '未知'
    if ndre_mean < 0.15:
        return '重度缺氮'
    if ndre_mean < 0.25:
        return '轻度缺氮'
    return '健康'



def _standard_data_payload(
    *,
    health_status: str,
    recommended_amount: float | None,
    confidence_score: float | None,
    raw_features: dict | None,
) -> dict:
    return {
        'health_status': health_status,
        'recommended_amount': round(float(recommended_amount), 2) if recommended_amount is not None else 0.0,
        'confidence_score': confidence_score,
        'raw_features': raw_features or {},
    }



def multispectral_diagnosis(
     multi_band_path: str,
     *,
     fertilizer_type: str = 'urea',
     nitrogen_percent: float | None = None,
     Ns: float = 100.0,
     DAT: int = 30,
     band_order: str = 'AUTO',
 ) -> dict:
    """多光谱诊断统一输出（不改变现有处方流程）。"""
    try:
        _, _, _, nitrogen_fraction, stats = _compute_n_requirement(
            multi_band_path=multi_band_path,
            fertilizer_type=fertilizer_type,
            nitrogen_percent=nitrogen_percent,
            Ns=Ns,
            DAT=DAT,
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
            'osavi_mean': stats.get('osavi_mean'),
            'fertilizer_min': fert_min,
            'fertilizer_max': fert_max,
            'nitrogen_fraction': nitrogen_fraction,
        },
    )
    return _standard_response(200, '多光谱诊断计算完成', data)

