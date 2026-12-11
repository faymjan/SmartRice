"""UAV busi inputParams → generate_prescription 关键字参数（纯函数，便于单测）。"""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

# 与 algorithm.uav.prescription.generate_prescription 签名对齐（避免顶层 import rasterio）
_GENERATE_PRESCRIPTION_KEYS = frozenset(
    {
        "output_root",
        "fertilizer_type",
        "nitrogen_percent",
        "levels",
        "level_rates",
        "classification_mode",
        "Ns",
        "DAT",
        "band_order",
        "global_min",
        "global_max",
        "generate_level_raster",
        "level_ranges",
        "default_rate",
        "skip_classification",
        "busi_flat_output",
    }
)

# Java/前端 busi inputParams 字段 → 算法内核参数名
_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "Ns": ("Ns", "ns"),
    "DAT": ("DAT", "dat"),
    "fertilizer_type": ("fertilizer_type", "fertilizerType"),
    "nitrogen_percent": ("nitrogen_percent", "nitrogenPercent"),
    "classification_mode": ("classification_mode", "classificationMode"),
    "band_order": ("band_order", "bandOrder"),
    "levels": ("levels",),
    "level_rates": ("level_rates", "levelRates"),
    "level_ranges": ("level_ranges", "levelRanges"),
    "global_min": ("global_min", "globalMin"),
    "global_max": ("global_max", "globalMax"),
    "generate_level_raster": ("generate_level_raster", "generateLevelRaster"),
    "skip_classification": ("skip_classification", "skipClassification"),
    "default_rate": ("default_rate", "defaultRate", "rProduct"),
}

# 消息化 / busi 专用，不得传入 generate_prescription
_BUSI_ONLY_KEYS = frozenset(
    {
        "prescription_task_id",
        "upload_mode",
        "uploadMode",
        "band_paths",
        "busi_output_dir",
        "output_root",
        "cropType",
        "crop_type",
        "dateStart",
        "dateEnd",
        "maxCloudCover",
        "targetFertilizationDate",
        "maxSceneAgeDays",
        "qualitativeCloudThreshold",
        "vegIndexMode",
        "regionCode",
        "rProduct",
        "source",
    }
)


def _pick_first(source: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in source and source[key] is not None:
            return source[key]
    return None


def _allowed_generate_keys() -> frozenset[str]:
    return _GENERATE_PRESCRIPTION_KEYS


def build_generate_prescription_kwargs(
    raw: dict[str, Any] | None,
    *,
    output_root: str,
) -> dict[str, Any]:
    """将 busi inputParams 规范为 generate_prescription 可接受的关键字。"""
    src = dict(raw or {})
    allowed = _allowed_generate_keys()
    out: dict[str, Any] = {"output_root": str(output_root)}

    for canon, aliases in _FIELD_ALIASES.items():
        if canon not in allowed:
            continue
        val = _pick_first(src, *aliases)
        if val is not None:
            out[canon] = val

    for key, val in src.items():
        if key in _BUSI_ONLY_KEYS or val is None:
            continue
        if key in allowed and key not in out:
            out[key] = val

    # 二次过滤，确保无越界键
    return {k: v for k, v in out.items() if k in allowed}


@contextmanager
def scoped_uav_busi_output_base(task_home: str | Path) -> Iterator[None]:
    """消息化真算：将 OUTPUT_BASE 临时设为 upload-temp-dir/{taskId}，避免产物越界校验失败。"""
    base = str(Path(task_home).expanduser().resolve())
    prev = os.environ.get("OUTPUT_BASE")
    os.environ["OUTPUT_BASE"] = base
    try:
        yield
    finally:
        if prev is None:
            os.environ.pop("OUTPUT_BASE", None)
        else:
            os.environ["OUTPUT_BASE"] = prev
