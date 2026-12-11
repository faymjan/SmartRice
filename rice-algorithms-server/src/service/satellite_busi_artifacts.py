"""卫星消息化展示产物：专题 PNG + PDF（失败不阻断）。

落盘文件名对齐 busi 白名单：
- fertilizer_thematic_rgb.png
- cluster_thematic_rgb.png（可选）
- analysis_report_rgb.pdf
"""
from __future__ import annotations

import os
import shutil
from typing import Any

from common.logging_utils import get_logger

logger = get_logger("satellite_busi_artifacts")

FERTILIZER_THEMATIC = "fertilizer_thematic_rgb.png"
CLUSTER_THEMATIC = "cluster_thematic_rgb.png"
BUSI_PDF = "analysis_report_rgb.pdf"
BUSI_TIF = "fertilizer_rgb.tif"
KG_MU_TO_KG_HA = 15.0
# 引擎处方 nodata=-9999；误入 min 再 ×15 会得到 -149985
FERT_NODATA_MU = -9999.0
FERT_NODATA_MU_FLOOR = -9000.0


def render_thematic_figure(*args: Any, **kwargs: Any) -> None:
    # 直接走 infra.reporting，避免 prescription 历史错误 import reporting
    from algorithm.satellite.infra.reporting import render_thematic_figure as _fn

    return _fn(*args, **kwargs)


def generate_analysis_report_from_stats(*, result: dict, stats: dict, output_dir: str) -> dict:
    # 直接走 report，避免经 prescription → rx_engine → sklearn 的重依赖链
    from algorithm.satellite.report import generate_analysis_report_from_stats as _fn

    return _fn(result=result, stats=stats, output_dir=output_dir)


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
                arr = np.where(arr == np.float32(nd), np.float32(FERT_NODATA_MU), arr)
        return arr
    except Exception as exc:
        logger.debug("read tif for thematic skipped: %s", exc)
        return None


def _valid_fertilizer_mu_mask(arr: Any) -> Any:
    """有效施肥量(kg/mu)：有限、非 nodata、非负。"""
    import numpy as np

    a = np.asarray(arr, dtype=np.float32)
    return np.isfinite(a) & (a > FERT_NODATA_MU_FLOOR) & (a >= 0.0)


def prepare_fertilizer_thematic_display(arr: Any) -> tuple[Any, Any]:
    """施肥专题图：有效像元 ≥0，展示值转为 kg/ha；无效为 NaN。

    Returns:
        (display_ha, valid_mask)
    """
    import numpy as np

    a = np.asarray(arr, dtype=np.float32)
    valid = _valid_fertilizer_mu_mask(a)
    display = np.full(a.shape, np.nan, dtype=np.float32)
    if valid.any():
        display[valid] = a[valid] * np.float32(KG_MU_TO_KG_HA)
    return display, valid


def _sanitize_rate_ha(value: Any) -> float | None:
    """丢弃明显无效的 kg/ha（含 nodata×15 负值）。"""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    if not (v == v) or v < 0.0:  # NaN or negative
        return None
    return v


def cleanup_busi_sidecar_outputs(output_dir: str) -> None:
    """busi 对外只保留一份 PDF + 平台整包 ZIP：删 report/ms.pdf 与 *_DJI_Prescription.zip。"""
    out = str(output_dir or "").strip()
    if not out or not os.path.isdir(out):
        return
    ms_pdf = os.path.join(out, "report", "analysis_report_ms.pdf")
    try:
        if os.path.isfile(ms_pdf):
            os.remove(ms_pdf)
        report_dir = os.path.join(out, "report")
        if os.path.isdir(report_dir) and not os.listdir(report_dir):
            os.rmdir(report_dir)
    except OSError as exc:
        logger.debug("cleanup report/ms pdf skipped: %s", exc)
    try:
        for name in os.listdir(out):
            lower = name.lower()
            if lower.endswith(".zip") and "dji_prescription" in lower:
                path = os.path.join(out, name)
                if os.path.isfile(path):
                    os.remove(path)
                    logger.info("removed sidecar DJI zip: %s", name)
    except OSError as exc:
        logger.debug("cleanup DJI zip skipped: %s", exc)


def _resolve_fertilizer_tif_path(
    *,
    output_dir: str,
    response_data: dict[str, Any],
    fertilizer_abs: str | None = None,
) -> str | None:
    """绝对路径优先：kwarg → output_dir/fertilizer_rgb.tif → 可解析的绝对 prescription/output_file。"""
    candidates: list[str] = []
    abs_kw = str(fertilizer_abs or "").strip()
    if abs_kw:
        candidates.append(abs_kw)
    out = str(output_dir or "").strip()
    if out:
        candidates.append(os.path.join(out, BUSI_TIF))
    for key in ("output_file", "prescription_file", "prescription_rel"):
        raw = str(response_data.get(key) or "").strip()
        if not raw:
            continue
        if os.path.isabs(raw) or (len(raw) > 2 and raw[1] == ":"):
            candidates.append(raw)
        elif out:
            candidates.append(os.path.join(out, os.path.basename(raw.replace("\\", "/"))))
    seen: set[str] = set()
    for p in candidates:
        norm = os.path.normpath(p)
        if norm in seen:
            continue
        seen.add(norm)
        if os.path.isfile(norm):
            return norm
    return None


def normalize_satellite_report_stats(
    stats: dict[str, Any] | None,
    *,
    fertilizer_array: Any | None = None,
    platform_task_id: str | None = None,
) -> dict[str, Any]:
    """把引擎 mu 制统计映射为 report.py 期望的 ha / min_f / mean_f 等。"""
    src = dict(stats or {})
    out = dict(src)

    area_mu = src.get("total_area_mu")
    if area_mu is not None and src.get("total_area_ha") is None:
        try:
            out["total_area_ha"] = round(float(area_mu) / KG_MU_TO_KG_HA, 4)
        except (TypeError, ValueError):
            pass

    avg_mu = src.get("avg_fertilizer_per_mu")
    if avg_mu is not None and src.get("mean_f") is None:
        try:
            out["mean_f"] = round(float(avg_mu) * KG_MU_TO_KG_HA, 2)
        except (TypeError, ValueError):
            pass

    if fertilizer_array is not None:
        try:
            import numpy as np

            arr = np.asarray(fertilizer_array, dtype=np.float32)
            valid = _valid_fertilizer_mu_mask(arr)
            if valid.any():
                vals = arr[valid]
                # 引擎处方栅格为 kg/mu，报告展示 kg/ha；有栅格时覆盖可能含 nodata 的旧 min/max
                out["min_f"] = round(float(np.min(vals)) * KG_MU_TO_KG_HA, 2)
                out["max_f"] = round(float(np.max(vals)) * KG_MU_TO_KG_HA, 2)
                if out.get("mean_f") is None:
                    out["mean_f"] = round(float(np.mean(vals)) * KG_MU_TO_KG_HA, 2)
                out.pop("fert_img_min", None)
                out.pop("fert_img_max", None)
        except Exception as exc:
            logger.debug("normalize stats from array skipped: %s", exc)

    for key in ("min_f", "max_f", "fert_img_min", "fert_img_max", "mean_f"):
        if key not in out:
            continue
        cleaned = _sanitize_rate_ha(out.get(key))
        if cleaned is None:
            out.pop(key, None)
        else:
            out[key] = cleaned

    tid = str(platform_task_id or "").strip()
    if tid:
        out["task_id"] = tid

    return out


def ensure_satellite_display_artifacts(
    *,
    output_dir: str,
    response_data: dict[str, Any] | None = None,
    fertilizer_array: Any | None = None,
    zone_array: Any | None = None,
    mask: Any | None = None,
    fertilizer_abs: str | None = None,
) -> dict[str, Any]:
    """写入专题图/PDF；返回 {thematic_files, pdf_file}。异常吞掉。"""
    data = dict(response_data or {})
    out_dir = str(output_dir or "").strip()
    thematic_files: list[str] = []
    pdf_file: str | None = None

    if not out_dir:
        return {"thematic_files": thematic_files, "pdf_file": pdf_file}

    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError as exc:
        logger.warning("satellite artifacts mkdir failed: %s", exc)
        return {"thematic_files": thematic_files, "pdf_file": pdf_file}

    fert = fertilizer_array
    if fert is None:
        tif_path = _resolve_fertilizer_tif_path(
            output_dir=out_dir,
            response_data=data,
            fertilizer_abs=fertilizer_abs,
        )
        if tif_path:
            fert = _try_read_tif(tif_path)

    try:
        if fert is not None:
            fert_path = os.path.join(out_dir, FERTILIZER_THEMATIC)
            display_ha, fert_valid = prepare_fertilizer_thematic_display(fert)
            render_thematic_figure(
                data=display_ha,
                mask=fert_valid,
                pix_area_m2=None,
                title="卫星处方施肥专题图",
                unit="kg/ha",
                cmap="RdYlGn_r",
                output_path=fert_path,
                is_discrete=False,
            )
            if os.path.isfile(fert_path):
                thematic_files.append(FERTILIZER_THEMATIC)
    except Exception as exc:
        logger.exception("satellite fertilizer thematic failed: %s", exc)

    try:
        if zone_array is not None:
            cluster_path = os.path.join(out_dir, CLUSTER_THEMATIC)
            render_thematic_figure(
                data=zone_array,
                mask=mask,
                pix_area_m2=None,
                title="卫星处方分区专题图",
                unit="",
                cmap="tab10",
                output_path=cluster_path,
                is_discrete=True,
            )
            if os.path.isfile(cluster_path):
                thematic_files.append(CLUSTER_THEMATIC)
    except Exception as exc:
        logger.exception("satellite cluster thematic failed: %s", exc)

    try:
        raw_stats = data.get("statistics") if isinstance(data.get("statistics"), dict) else {}
        ptid = str(
            data.get("platform_task_id")
            or data.get("prescription_task_id")
            or data.get("task_id")
            or ""
        ).strip()
        stats = normalize_satellite_report_stats(
            raw_stats,
            fertilizer_array=fert,
            platform_task_id=ptid or None,
        )
        result_for_pdf = dict(data)
        if ptid:
            result_for_pdf["platform_task_id"] = ptid
            result_for_pdf["task_id"] = ptid
        rep = generate_analysis_report_from_stats(
            result=result_for_pdf,
            stats=stats,
            output_dir=out_dir,
        )
        src = str((rep or {}).get("report_path") or "").strip()
        dst = os.path.join(out_dir, BUSI_PDF)
        if src and os.path.isfile(src):
            if os.path.abspath(src) != os.path.abspath(dst):
                if os.path.isfile(dst):
                    os.remove(dst)
                shutil.move(src, dst)
            if os.path.isfile(dst):
                pdf_file = BUSI_PDF
    except Exception as exc:
        logger.exception("satellite pdf report failed (non-blocking): %s", exc)

    # 对外只留 analysis_report_rgb.pdf + 稍后的 project_all_bundle.zip
    cleanup_busi_sidecar_outputs(out_dir)

    return {
        "thematic_files": thematic_files,
        "pdf_file": pdf_file,
        "display_artifacts": {
            "thematic": list(thematic_files),
            "pdf": pdf_file,
        },
    }
