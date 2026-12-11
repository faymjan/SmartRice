"""UAV 消息化展示产物：专题 PNG + PDF 直写 busi output/ 根。"""
from __future__ import annotations

import os
import shutil
from typing import Any

from common.logging_utils import get_logger
from service.uav_busi_paths import BUSI_OUTPUT_PDF, BUSI_OUTPUT_TIF

logger = get_logger("uav_busi_artifacts")

FERTILIZER_THEMATIC = "fertilizer_thematic_rgb.png"
AGB_THEMATIC = "agb_thematic_rgb.png"
PNC_THEMATIC = "pnc_thematic_rgb.png"
NNI_THEMATIC = "nni_thematic_rgb.png"
CLUSTER_THEMATIC = "cluster_thematic_rgb.png"
KG_MU_TO_KG_HA = 15.0
FERT_NODATA_MU_FLOOR = -9000.0

_THEMATIC_SPECS: tuple[tuple[str, str, str, str, str, bool], ...] = (
    (FERTILIZER_THEMATIC, BUSI_OUTPUT_TIF, "无人机多光谱处方施肥专题图", "kg/ha", "RdYlGn_r", False),
    (AGB_THEMATIC, "agb_ms.tif", "AGB 地上部生物量", "kg/ha", "YlGn", False),
    (PNC_THEMATIC, "pnc_ms.tif", "PNC 植株含氮量", "%", "YlOrBr", False),
    (NNI_THEMATIC, "nni_ms.tif", "NNI 氮营养指数", "", "coolwarm", False),
    (CLUSTER_THEMATIC, "cluster_labels_ms.tif", "聚类分区专题图", "", "tab10", True),
)


def render_thematic_figure(*args: Any, **kwargs: Any) -> None:
    from algorithm.uav.prescription import render_thematic_figure as _fn

    return _fn(*args, **kwargs)


def _try_read_tif(path: str) -> Any | None:
    p = str(path or "").strip()
    if not p or not os.path.isfile(p):
        return None
    try:
        import numpy as np
        import rasterio

        with rasterio.open(p) as src:
            arr = np.asarray(src.read(1), dtype=np.float32)
            nd = src.nodata
            if nd is not None:
                arr = np.where(arr == np.float32(nd), np.nan, arr)
        return arr
    except Exception as exc:
        logger.debug("read tif for uav thematic skipped: %s", exc)
        return None


def _valid_fertilizer_mu_mask(arr: Any) -> Any:
    import numpy as np

    a = np.asarray(arr, dtype=np.float32)
    return np.isfinite(a) & (a > FERT_NODATA_MU_FLOOR) & (a >= 0.0)


def prepare_fertilizer_thematic_display(arr: Any, *, source_unit: str = 'kg/mu') -> tuple[Any, Any]:
    import numpy as np

    a = np.asarray(arr, dtype=np.float32)
    valid = _valid_fertilizer_mu_mask(a)
    display = np.full(a.shape, np.nan, dtype=np.float32)
    if valid.any():
        if source_unit not in {'kg/mu', 'kg product/ha'}:
            raise ValueError('Unsupported prescription raster unit')
        factor = KG_MU_TO_KG_HA if source_unit == 'kg/mu' else 1.0
        display[valid] = a[valid] * np.float32(factor)
    return display, valid


def _render_thematic_from_tif(
    *,
    output_dir: str,
    tif_name: str,
    png_name: str,
    title: str,
    unit: str,
    cmap: str,
    is_discrete: bool,
) -> bool:
    src = os.path.join(output_dir, tif_name)
    dst = os.path.join(output_dir, png_name)
    arr = _try_read_tif(src)
    if arr is None:
        return False
    try:
        if png_name == FERTILIZER_THEMATIC:
            data, mask = prepare_fertilizer_thematic_display(arr)
        else:
            import numpy as np

            data = np.asarray(arr, dtype=np.float32)
            mask = np.isfinite(data)
            if is_discrete:
                data = data.astype(np.float32)
        render_thematic_figure(
            data=data,
            mask=mask,
            pix_area_m2=None,
            title=title,
            unit=unit,
            cmap=cmap,
            output_path=dst,
            is_discrete=is_discrete,
        )
        return os.path.isfile(dst)
    except Exception as exc:
        logger.warning("uav thematic render failed %s: %s", png_name, exc)
        return False


def ensure_uav_busi_display_artifacts(
    *,
    output_dir: str,
    response_data: dict[str, Any] | None = None,
    fertilizer_abs: str | None = None,
) -> dict[str, Any]:
    """直写 output/ 专题 PNG + PDF；返回 thematic_files / display_artifacts。"""
    data = dict(response_data or {})
    out_dir = str(output_dir or "").strip()
    thematic_files: list[str] = []
    pdf_file: str | None = None

    if not out_dir:
        return {"thematic_files": thematic_files, "pdf_file": pdf_file}

    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError as exc:
        logger.warning("uav artifacts mkdir failed: %s", exc)
        return {"thematic_files": thematic_files, "pdf_file": pdf_file}

    fert_abs = str(fertilizer_abs or "").strip()
    if not fert_abs or not os.path.isfile(fert_abs):
        fert_abs = os.path.join(out_dir, BUSI_OUTPUT_TIF)

    for png_name, tif_name, title, unit, cmap, is_discrete in _THEMATIC_SPECS:
        if png_name == FERTILIZER_THEMATIC:
            src_tif = fert_abs if os.path.isfile(fert_abs) else os.path.join(out_dir, tif_name)
            if not os.path.isfile(src_tif):
                continue
            try:
                arr = _try_read_tif(src_tif)
                if arr is None:
                    continue
                import rasterio
                with rasterio.open(src_tif) as dataset:
                    source_unit = dataset.tags().get('unit', 'kg/mu')
                display, mask = prepare_fertilizer_thematic_display(arr, source_unit=source_unit)
                dst = os.path.join(out_dir, png_name)
                render_thematic_figure(
                    data=display,
                    mask=mask,
                    pix_area_m2=None,
                    title=title,
                    unit=unit,
                    cmap=cmap,
                    output_path=dst,
                    is_discrete=False,
                )
                if os.path.isfile(dst):
                    thematic_files.append(png_name)
            except Exception as exc:
                logger.warning("uav fertilizer thematic failed: %s", exc)
            continue

        if _render_thematic_from_tif(
            output_dir=out_dir,
            tif_name=tif_name,
            png_name=png_name,
            title=title,
            unit=unit,
            cmap=cmap,
            is_discrete=is_discrete,
        ):
            thematic_files.append(png_name)

    try:
        from algorithm.uav.prescription import generate_analysis_report_from_stats

        stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
        rep = generate_analysis_report_from_stats(
            result=data,
            stats=stats,
            output_dir=out_dir,
        )
        src = str((rep or {}).get("report_path") or "").strip()
        dst = os.path.join(out_dir, BUSI_OUTPUT_PDF)
        if src and os.path.isfile(src):
            if os.path.abspath(src) != os.path.abspath(dst):
                if os.path.isfile(dst):
                    os.remove(dst)
                shutil.move(src, dst)
            if os.path.isfile(dst):
                pdf_file = BUSI_OUTPUT_PDF
    except Exception as exc:
        logger.exception("uav pdf report failed (non-blocking): %s", exc)

    return {
        "thematic_files": thematic_files,
        "pdf_file": pdf_file,
        "display_artifacts": {
            "thematic": list(thematic_files),
            "pdf": pdf_file,
        },
    }
