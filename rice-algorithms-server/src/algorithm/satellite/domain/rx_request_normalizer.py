from __future__ import annotations

import os
from typing import Any

from model.enums.satellite import (
    SatelliteClassificationMode,
    SatelliteFertilizerType,
    SatelliteOutputMode,
)
from config.agronomy_config import normalize_crop_type


def is_empty_like(v: Any) -> bool:
    if v is None:
        return True
    if isinstance(v, str):
        return not v.strip()
    if isinstance(v, (list, tuple, dict, set)):
        return len(v) == 0
    return False


def validate_unsupported_legacy_params(params: dict[str, Any]) -> None:
    unsupported: list[str] = []
    if params.get("global_min") is not None:
        unsupported.append("global_min")
    if params.get("global_max") is not None:
        unsupported.append("global_max")
    if int(params.get("levels") or 3) != 3:
        unsupported.append("levels")
    if not is_empty_like(params.get("level_rates")):
        unsupported.append("level_rates")
    cm = str(
        params.get("classification_mode") or SatelliteClassificationMode.KMEANS.code
    ).strip().lower()
    if cm not in ("", SatelliteClassificationMode.KMEANS.code):
        unsupported.append("classification_mode")
    if bool(params.get("generate_level_raster")):
        unsupported.append("generate_level_raster")
    if not is_empty_like(params.get("level_ranges")):
        unsupported.append("level_ranges")
    if bool(params.get("skip_classification")):
        unsupported.append("skip_classification")
    if unsupported:
        raise ValueError(
            "[LEGACY_PARAM_UNSUPPORTED] 统一处方内核不支持以下旧参数改写："
            + ", ".join(sorted(set(unsupported)))
        )


def normalize_unified_rx_params(params: dict[str, Any], *, default_output_root: str) -> dict[str, Any]:
    src = dict(params or {})
    validate_unsupported_legacy_params(src)
    ft = SatelliteFertilizerType.parse_or_default(
        str(src.get("fertilizer_type") or SatelliteFertilizerType.UREA.code),
        SatelliteFertilizerType.UREA,
    )
    om = SatelliteOutputMode.parse_or_default(
        str(src.get("output_mode") or SatelliteOutputMode.QUANTITATIVE.code),
        SatelliteOutputMode.QUANTITATIVE,
    )
    normalized: dict[str, Any] = {
        "output_root": os.path.realpath(
            os.path.abspath(str(src.get("output_root") or default_output_root))
        ),
        "fertilizer_type": ft.code,
        "nitrogen_percent": src.get("nitrogen_percent"),
        "Ns": float(src.get("Ns") or 100.0),
        "DAT": int(src.get("DAT") or src.get("dat") or 30),
        "crop_type": normalize_crop_type(src.get("crop_type")),
        "R_product": None,
        "output_mode": om.code,
        "crop_geojson": src.get("crop_geojson"),
        "band_mapping": src.get("band_mapping"),
        "region_code": str(src.get("region_code") or src.get("province") or "").strip() or None,
    }
    r_product = (
        src.get("R_product") if src.get("R_product") is not None else src.get("product_dose_kg_mu")
    )
    if r_product is not None:
        normalized["R_product"] = float(r_product)
    return normalized
