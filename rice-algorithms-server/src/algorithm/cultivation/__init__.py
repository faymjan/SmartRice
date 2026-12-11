"""Cultivation 纯计算算法包。

布局（保持精简，避免再拆碎）：
- ``calculations.py`` — 核心农艺公式 / InputModel 计算
- ``fertilizer_splitting.py`` — 肥料阶段精确拆分
- ``plan_calc.py`` — 方案生成用纯计算（施肥、矿化、农艺原语、生育期）
"""
from algorithm.cultivation.calculations import calculate_all, compute_water_management_from_daily
from algorithm.cultivation.fertilizer_splitting import build_default_stage_splits, split_amount_exact
from algorithm.cultivation.plan_calc import (
    compute_fertilizer_plan,
    compute_mineralization,
    derive_agronomic_forward_metrics,
    derive_agronomic_indicators,
    estimate_growth_stages,
    kg_ha_to_kg_mu,
    safe_float,
)

__all__ = [
    "calculate_all",
    "compute_water_management_from_daily",
    "build_default_stage_splits",
    "split_amount_exact",
    "compute_fertilizer_plan",
    "compute_mineralization",
    "kg_ha_to_kg_mu",
    "safe_float",
    "estimate_growth_stages",
    "derive_agronomic_indicators",
    "derive_agronomic_forward_metrics",
]
