"""栽培方案纯计算：施肥/矿化/农艺原语/生育期（单文件）。"""
from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Any, Dict

from algorithm.cultivation.fertilizer_splitting import (
    DEFAULT_FERTILIZER_DECIMALS,
    DEFAULT_N_STAGE_RATIOS,
    build_default_stage_splits,
    split_amount_exact,
)

# small constant inlined to reduce extra module count
# 说明：本层统一按 kg/ha 真值工作；若外部/历史数据为 15 倍口径，需在 external_data.py 中换算。
FERT_SCALE = 1.0

# Default ratios (kept here to reduce extra small modules)
DEFAULT_NPK_RATIO: dict[str, float] = {"N": 1.0, "P2O5": 0.45, "K2O": 0.8}
DEFAULT_PHASE_RATIO: dict[str, float] = dict(DEFAULT_N_STAGE_RATIOS)

# ---------------------------------------------------------------------------
# 江苏/上海区域农艺安全约束
# ---------------------------------------------------------------------------
# 目标：防止因目标产量、养分利用率、土壤默认参数等组合导致施肥量异常放大。
# 单位统一为 kg/ha；kg/亩 = kg/ha / 15。
# 默认开启，可通过 options.enable_regional_guardrails=false 关闭。
# 可通过 options.regional_fertilizer_caps_kg_ha 覆盖。
REGIONAL_FERTILIZER_CAPS_KG_HA: dict[str, float] = {
    "N": 330.0,      # 22.0 kg/亩
    "P2O5": 150.0,  # 10.0 kg/亩
    "K2O": 270.0,   # 18.0 kg/亩
}

def safe_float(v: Any, default: float | None = None) -> float | None:
    """尽力把值转换为 float。

    - 当值缺失/非法/NaN/inf 时返回 default（或 None）。
    """
    try:
        if v is None:
            return default
        f = float(v)
        if not math.isfinite(f):
            return default
        return f
    except Exception:
        return default


def kg_ha_to_kg_mu(v: Any, decimals: int = 3) -> float | None:
    """统一 kg/ha -> kg/亩 的换算与舍入规则，避免各处浮点漂移。"""
    f = safe_float(v)
    if f is None:
        return None
    return round(float(f) / 15.0, decimals)


def deep_get(obj: Any, path: list[Any], default: Any = None) -> Any:
    """安全获取嵌套 dict/list 路径。"""
    cur = obj
    try:
        for k in path:
            if isinstance(cur, dict):
                cur = cur.get(k)
            elif isinstance(cur, list) and isinstance(k, int):
                cur = cur[k]
            else:
                return default
        return default if cur is None else cur
    except Exception:
        return default


def default_soil_section() -> Dict[str, Any]:
    return {
        "soil_type": "壤土",  # placeholder
        "soil_moisture_g_per_kg": 20.0,  # simulated
        "total_n_g_per_kg": 1.4,  # simulated
        "total_p_mg_per_kg": 25.0,
        "total_k_mg_per_kg": 90.0,
        "organic_matter_g_per_kg": 30.0,
    }

def compute_mineralization(om_g_per_kg: float, mean_temp: float) -> float:
    """简易土壤氮素矿化量估算 (kg/ha): 用有机质 * (0.1 + T/300) * 10 作为启发式.
    om_g_per_kg: 有机质 g/kg
    mean_temp: 平均气温 (°C)
    返回值保留两位小数.
    """
    if om_g_per_kg is None:
        return 0.0
    return round(om_g_per_kg * (0.1 + (mean_temp or 20) / 300.0) * 10.0, 2)

def _normalize_positive_ratio(mapping: dict, *, keys: list[str], default: dict[str, float]) -> dict[str, float]:
    """归一化用户提供的比例/权重。

    语义约定：
    - 对 NPK 比例输入：tests/前端把它当作“以 N 为基准的倍数”（N=1 基线），不是必须 sum=1 的份额。
      例如 {N:1,P2O5:0.45,K2O:0.8}。
      因此这里不做 sum=1 归一化，只校验正数后，把 N 缩放为 1.0。
    - 对阶段比例输入：tests/前端把它当作权重/份额，需要归一化到 sum=1。

    回退规则：任何 <=0/NaN/inf/缺字段 都回退到 default。
    """
    try:
        out: dict[str, float] = {}
        for k in keys:
            v = mapping.get(k, default.get(k))
            if v is None:
                raise ValueError("ratio value is None")
            fv = float(v)
            if (not math.isfinite(fv)) or fv <= 0:
                raise ValueError("ratio must be finite and > 0")
            out[k] = fv

        # NPK ratio: normalize by N baseline, not by sum.
        if "N" in keys:
            n = float(out.get("N") or 0.0)
            if (not math.isfinite(n)) or n <= 0:
                raise ValueError("N must be finite and > 0")
            return {k: out[k] / n for k in keys}

        # Phase ratio: normalize to sum=1
        s = sum(out.values())
        if s <= 0 or (not math.isfinite(s)):
            raise ValueError("ratio sum must be finite and > 0")
        return {k: out[k] / s for k in keys}
    except Exception:
        # default already expected sane
        if "N" in keys:
            n0 = float(default.get("N") or 1.0)
            if not math.isfinite(n0) or n0 <= 0:
                n0 = 1.0
            return {k: float(default[k]) / n0 for k in keys}
        s = sum(default.values()) or 1.0
        return {k: float(default[k]) / s for k in keys}


def _split_amount_exact(total: float, ratios: dict[str, float], *, decimals: int = 1) -> dict[str, float]:
    """兼容旧调用位点：委托给共享的精确拆分实现。"""
    return split_amount_exact(total, ratios, decimals=decimals)


def compute_fertilizer_plan(
    recommended_N: float | None,
    *,
    base_N_for_ratio: float | None = None,
    npk_ratio: dict[str, float] | None = None,
    phase_ratio: dict[str, float | None] | None,
    decimals: int = DEFAULT_FERTILIZER_DECIMALS,
    n_utilization: float | None = None,
    p_utilization: float | None = None,
    k_utilization: float | None = None,
    options: dict[str, Any] | None = None,
) -> dict:
    """生成 N/P2O5/K2O 施肥总量及阶段拆分。

    约定（和 tests 一致）：
    - npk_ratio 是“以 N 为基准的比例”（N=1），不是必须和为 1 的 share。
      例如：N:P2O5:K2O = 1:0.45:0.8
    - phase_ratio 是阶段权重，会被归一化到和=1。

    四舍五入策略：
    - N 总量先四舍五入到 `decimals`。
    - P/K 基于“ratio 基准 N（已四舍五入）”进行换算，并保证拆分求和精确等于总量（同精度）。
    """
    # ---- recommended_N 兜底：None/异常/负数都视为 0 ----
    try:
        n_total = float(recommended_N) if recommended_N is not None else 0.0
    except Exception:
        n_total = 0.0
    if n_total < 0:
        n_total = 0.0

    try:
        base_n = float(base_N_for_ratio) if base_N_for_ratio is not None else n_total
    except Exception:
        base_n = n_total
    if base_n < 0:
        base_n = 0.0

    # ---- 比例（允许 options 覆盖）----
    # npk_ratio：按 N=1 基准归一化（不按 sum=1）
    r_npk = _normalize_positive_ratio(
        npk_ratio or {},
        keys=["N", "P2O5", "K2O"],
        default=DEFAULT_NPK_RATIO,
    )

    n_total_r = round(n_total, decimals)
    base_n_r = round(base_n, decimals)

    # ---- 江苏/上海区域施肥安全约束：先约束 N，再按比例推 P/K ----
    options = options or {}
    regional_cap_notes: list[str] = []
    regional_guardrails_enabled = bool(options.get("enable_regional_guardrails", True))

    regional_caps = dict(REGIONAL_FERTILIZER_CAPS_KG_HA)
    custom_caps = options.get("regional_fertilizer_caps_kg_ha")
    if isinstance(custom_caps, dict):
        for _k in ("N", "P2O5", "K2O"):
            try:
                _v = custom_caps.get(_k)
                if _v is not None and float(_v) > 0:
                    regional_caps[_k] = float(_v)
            except Exception:
                pass

    if regional_guardrails_enabled:
        _n_cap = float(regional_caps.get("N", REGIONAL_FERTILIZER_CAPS_KG_HA["N"]))
        if n_total_r > _n_cap:
            regional_cap_notes.append(
                f"江苏/上海区域施肥上限已启用：N 从 {n_total_r} kg/ha 下调至 {_n_cap} kg/ha"
            )
            n_total_r = round(_n_cap, decimals)
        if base_n_r > _n_cap:
            base_n_r = round(_n_cap, decimals)

    def _norm_util(v: float | None) -> float | None:
        try:
            if v is None:
                return None
            fv = float(v)
            if fv > 1.0:
                fv = fv / 100.0
            if fv <= 0:
                return None
            return fv
        except Exception:
            return None

    n_util = _norm_util(n_utilization)
    p_util = _norm_util(p_utilization)
    k_util = _norm_util(k_utilization)
    apply_util = (n_util is not None) or (p_util is not None) or (k_util is not None)
    if apply_util:
        if n_util is None:
            n_util = 1.0
        if p_util is None:
            p_util = 0.3
        if k_util is None:
            k_util = 0.5

    p_ratio = float(r_npk.get("P2O5", DEFAULT_NPK_RATIO["P2O5"]))
    k_ratio = float(r_npk.get("K2O", DEFAULT_NPK_RATIO["K2O"]))

    # 对外输出契约：P/K 总量应与最终展示的 N 总量保持同一比例基准，避免 summary/table 口径分裂。
    ratio_base_n_r = n_total_r if n_total_r > 0 else base_n_r
    p_total_r = round(ratio_base_n_r * p_ratio, decimals)
    k_total_r = round(ratio_base_n_r * k_ratio, decimals)

    # ---- 江苏/上海区域施肥安全约束：P/K 二次兜底 ----
    if regional_guardrails_enabled:
        _p_cap = float(regional_caps.get("P2O5", REGIONAL_FERTILIZER_CAPS_KG_HA["P2O5"]))
        _k_cap = float(regional_caps.get("K2O", REGIONAL_FERTILIZER_CAPS_KG_HA["K2O"]))

        if p_total_r > _p_cap:
            regional_cap_notes.append(
                f"江苏/上海区域施肥上限已启用：P2O5 从 {p_total_r} kg/ha 下调至 {_p_cap} kg/ha"
            )
            p_total_r = round(_p_cap, decimals)

        if k_total_r > _k_cap:
            regional_cap_notes.append(
                f"江苏/上海区域施肥上限已启用：K2O 从 {k_total_r} kg/ha 下调至 {_k_cap} kg/ha"
            )
            k_total_r = round(_k_cap, decimals)

    # phase_ratio：权重归一化
    r_phase = _normalize_positive_ratio(
        phase_ratio or {},
        keys=["基施", "分蘖肥", "穗肥"],
        default=DEFAULT_PHASE_RATIO,
    )
    phase_ratio_out = {k: round(v, 4) for k, v in r_phase.items()}

    use_stage_efficiency = False
    try:
        options = options or {}
        use_stage_efficiency = bool(options.get('use_stage_efficiency_correction', False))
    except Exception:
        use_stage_efficiency = False

    def split(total_r: float, nutrient: str) -> dict[str, float]:
        if nutrient == "N":
            return _split_amount_exact(total_r, r_phase, decimals=decimals)
        return build_default_stage_splits({nutrient: total_r}, decimals=decimals).get(nutrient, {})

    n_stage_split = split(n_total_r, "N")
    if use_stage_efficiency:
        n_basal_raw = n_total_r * float(r_phase.get("基施", DEFAULT_PHASE_RATIO["基施"]))
        n_tillering_raw = n_total_r * float(r_phase.get("分蘖肥", DEFAULT_PHASE_RATIO["分蘖肥"]))
        n_panicle_raw = n_total_r * float(r_phase.get("穗肥", DEFAULT_PHASE_RATIO["穗肥"]))

        basal_compensation = n_basal_raw * 0.15
        n_basal_raw += basal_compensation
        n_panicle_raw = max(0.0, n_panicle_raw - basal_compensation)

        n_basal = round(n_basal_raw, decimals)
        n_tillering = round(n_tillering_raw, decimals)
        n_panicle = round(max(0.0, n_total_r - n_basal - n_tillering), decimals)

        n_stage_split = {"基施": n_basal, "分蘖肥": n_tillering, "穗肥": n_panicle}

    ratio_str = f"1:{round(float(r_npk.get('P2O5', 0.0)), 4)}:{round(float(r_npk.get('K2O', 0.0)), 4)}"

    return {
        "总量": {"N": n_total_r, "P2O5": p_total_r, "K2O": k_total_r},
        "阶段拆分": {"N": n_stage_split, "P2O5": split(p_total_r, "P2O5"), "K2O": split(k_total_r, "K2O")},
        "比例": phase_ratio_out,
        "N_P_K_比": ratio_str,
        "区域施肥约束": {
            "enabled": bool(regional_guardrails_enabled),
            "region": "江苏/上海",
            "caps_kg_ha": regional_caps,
            "caps_kg_mu": {k: round(v / 15.0, 3) for k, v in regional_caps.items()},
            "notes": regional_cap_notes,
        },
        "warnings": regional_cap_notes,
    }

def _is_empty_agronomic_value(val: Any) -> bool:
    try:
        if val in (None, "", "-"):
            return True
        if isinstance(val, str) and not val.strip():
            return True
        fv = float(val)
        return fv == 0.0
    except Exception:
        return False


def _compute_agronomic_primitives(plan_original_input: Dict[str, Any]) -> Dict[str, float]:
    """内部权威农学原语计算：只做现实约束 + 结构闭环，不关心对外键名。"""
    try:
        input_target = safe_float(plan_original_input.get("targetYield"), 0.0) or 0.0
        input_avg = safe_float(plan_original_input.get("avgYield3Years"), 0.0) or 0.0
        input_max = safe_float(plan_original_input.get("localMaxYield"), 0.0) or 0.0

        variety_params = plan_original_input.get("varietyParams") or {}
        if not isinstance(variety_params, dict):
            variety_params = {}

        cultivar = plan_original_input.get("cultivar") or {}
        if not isinstance(cultivar, dict):
            cultivar = {}

        gw = safe_float(variety_params.get("GW"), None)
        if gw is None:
            gw = safe_float(cultivar.get("gw"), 0.0)
        gw = gw or 0.0
        opd_wan_mu = safe_float(variety_params.get("OPD"), 0.0) or 0.0

        setting_rate = safe_float(plan_original_input.get("settingRate"), None)
        if setting_rate is None:
            setting_rate = safe_float(variety_params.get("ER"), 85.0)
            if setting_rate is not None and setting_rate > 1.0:
                setting_rate = setting_rate / 100.0
        if setting_rate is None or setting_rate <= 0:
            setting_rate = 0.85
        if setting_rate > 1.0:
            setting_rate = setting_rate / 100.0 if setting_rate <= 100.0 else 0.85
        setting_rate = max(0.01, min(0.99, float(setting_rate)))

        if input_target <= 0 or gw <= 0:
            return {}

        realistic_yield = float(input_target)
        if input_avg > 0:
            realistic_yield = min(realistic_yield, float(input_avg) * 1.20)
        if input_max > 0:
            realistic_yield = min(realistic_yield, float(input_max))

        if opd_wan_mu > 0:
            panicles_wan_mu = float(opd_wan_mu) * 1.8
        else:
            panicles_wan_mu = realistic_yield / 45.0
        panicles_wan_mu = max(0.1, panicles_wan_mu)

        panicles_m2 = panicles_wan_mu * 10000.0 / 666.67
        if panicles_m2 <= 0:
            return {}

        spikelets = (realistic_yield * 100.0) / (panicles_wan_mu * setting_rate * gw)
        if spikelets <= 0:
            return {}

        lai_override = safe_float(plan_original_input.get("maxLAI"), None)
        if lai_override is not None and lai_override > 0:
            lai_max = float(lai_override)
        else:
            lai_max = realistic_yield / 120.0
            lai_max = max(6.0, min(8.5, lai_max))

        basic_seedlings_m2 = (float(opd_wan_mu) * 10000.0 / 666.67) if opd_wan_mu > 0 else 0.0

        return {
            "realistic_yield_mu": round(realistic_yield, 1),
            "panicles_m2": round(panicles_m2, 1),
            "panicles_wan_mu": round(panicles_wan_mu, 2),
            "spikelets_per_panicle": round(spikelets, 1),
            "setting_rate": round(float(setting_rate), 4),
            "gw_g": round(float(gw), 2),
            "lai_max": round(float(lai_max), 2),
            "basic_seedlings_m2": round(basic_seedlings_m2, 2),
            "opd_wan_per_mu": round(float(opd_wan_mu), 3),
            "calculation_basis": "closed_form_agronomic_equation",
        }
    except Exception as e:
        logger.warning("Agronomic primitive computation skipped: %s", e)
        return {}


def derive_agronomic_forward_metrics(plan_original_input: Dict[str, Any]) -> Dict[str, Any]:
    """基于现实约束做产能校准，并正向推演群体与产量结构。"""
    primitives = _compute_agronomic_primitives(plan_original_input)
    if not primitives:
        return {}
    return {
        "realistic_yield_mu": primitives["realistic_yield_mu"],
        "panicles_m2": primitives["panicles_m2"],
        "spikelets_per_panicle": primitives["spikelets_per_panicle"],
        "setting_rate": primitives["setting_rate"],
        "max_lai": round(float(primitives["lai_max"]), 1),
        "gw_g": round(float(primitives["gw_g"]), 1),
        "opd_wan_per_mu": primitives["opd_wan_per_mu"],
        "calculation_basis": "reality_constrained_forward",
    }


def build_population_and_yield_tables(*,
    plan_original_input: Dict[str, Any],
    **_: Any,
) -> dict[str, dict[str, Any]]:
    """兼容薄壳：保留旧调用位点，只以原始输入为单一真实依赖。"""
    return derive_agronomic_indicators(plan_original_input)


def derive_agronomic_indicators(plan_original_input: dict) -> dict:
    """纯函数：基于现实输入，严密推演群体结构与产量构成。"""
    output = {
        "群体指标": {},
        "产量与构成": {},
        "产量推导详情": {},
        "meta": {},
    }

    primitives = _compute_agronomic_primitives(plan_original_input)
    if not primitives:
        return output

    realistic_yield = float(primitives["realistic_yield_mu"])
    panicles_m2 = float(primitives["panicles_m2"])
    panicles_wan_mu = float(primitives["panicles_wan_mu"])
    spikelets = float(primitives["spikelets_per_panicle"])
    lai_max = float(primitives["lai_max"])
    gw = float(primitives["gw_g"])
    setting_rate = float(primitives["setting_rate"])
    basic_seedlings_m2 = float(primitives["basic_seedlings_m2"])

    output["群体指标"] = {
        "目标有效穗数(穗/㎡)": panicles_m2,
        "目标有效穗数_穗每平方米": panicles_m2,
        "LAI最大值": lai_max,
        "估算LAI最大值": lai_max,
        "基本苗数_株每平方米": basic_seedlings_m2,
    }

    output["产量与构成"] = {
        "组成法预测产量 (kg/亩)": realistic_yield,
        "组成法预测产量_kg每亩": realistic_yield,
        "预测产量_kg每亩": realistic_yield,
        "应激调整后预测产量_kg每亩": realistic_yield,
        "亩穗数_万每亩": panicles_wan_mu,
        "有效穗数_穗每平方米": panicles_m2,
        "有效穗数_株每平方米": panicles_m2,
        "基本苗数_株每平方米": basic_seedlings_m2,
        "每穗粒数_粒每穗": spikelets,
        "每穗粒数 (粒/穗)": spikelets,
        "千粒重_g每1000粒": gw,
        "千粒重_g每千粒": gw,
        "千粒重 (g)": gw,
        "结实率": setting_rate,
        "估算结实率_组成法": setting_rate,
    }

    output["产量推导详情"] = {
        "有效穗数_株每平方米": panicles_m2,
        "每穗粒数_粒每穗": spikelets,
        "估算结实率_组成法": setting_rate,
        "千粒重_g": gw,
        "千粒重_g每千粒": gw,
        "组成法预测产量_kg每亩": realistic_yield,
        "应激调整后预测产量_kg每亩": realistic_yield,
        "亩穗数_万每亩": panicles_wan_mu,
        "产能校准预测产量_kg每亩": realistic_yield,
        "群体推演依据": "closed_form_agronomic_equation",
    }

    output["meta"] = {**primitives}

    return output
# ---------------------------------------------------------------------------

def estimate_growth_stages(
    sowing_date: datetime,
    transplant_date: datetime | None,
    total_days: int,
    *,
    daily: list[dict] | None = None,
    emergence_window_days: int = 5,
) -> Dict[str, Dict[str, Any]]:
    """Distribute total growth days into typical rice phenological phases.

    说明（按报告展示口径补齐物候节点）：
    - seedling_emergence（出苗）：用积温近似，缺日序列时用平均温度估算天数。
    - booting（孕穗）：位于 panicle_initiation 与 heading_flowering 之间，用固定比例切点。
    - transplant（移栽）：若提供实际移栽期，作为硬锚点。
    - greenup（缓苗/返青）：移栽后 bn 天进入返青；为最小改动，直接把 tillering.start_date 对齐到 greenup_date。
    """
    # Ensure minimum sensible duration
    td = max(80, total_days)
    ratios = {
        "seedling": 0.20,
        "tillering": 0.25,
        "panicle_initiation": 0.20,
        "heading_flowering": 0.10,
        "grain_filling": 0.20,
        "maturity": 0.05,
    }
    # Adjust ratios to sum to 1.0 exactly (avoid float drift)
    total_ratio = sum(ratios.values())
    for k in ratios:
        ratios[k] = ratios[k] / total_ratio

    current = sowing_date
    stages: Dict[str, Dict[str, Any]] = {}

    def add_stage(key: str, days: int):
        nonlocal current
        start = current
        end = start + timedelta(days=days)
        stages[key] = {
            "start_date": start.date().isoformat(),
            "end_date": end.date().isoformat(),
            "duration_days": days,
        }
        current = end

    for name, ratio in ratios.items():
        dur = int(round(td * ratio))
        add_stage(name, dur)

    # Adjust last stage end to align with sowing + total_days
    final_target_end = sowing_date + timedelta(days=td)
    stages["maturity"]["end_date"] = final_target_end.date().isoformat()
    stages["maturity"]["duration_days"] = (
        final_target_end.date() - datetime.fromisoformat(stages["maturity"]["start_date"]).date()
    ).days

    # ---- 补齐报告所需节点：出苗（seedling_emergence）----
    # 积温法（无逐日数据时用平均温度近似）
    tb = 10.0
    gdd_emerge = 50.0
    # 出苗均温：优先使用播种后前 N 天的真实逐日气温（tmean_c/temp_C）。
    t_mean = 24.0
    try:
        temps: list[float] = []
        if isinstance(daily, list) and daily:
            # 前 N 天均温；若 daily 不是从播种日开始（含 buffer），也能作为近似。
            n = max(1, int(emergence_window_days or 5))
            for d in daily[:n]:
                if not isinstance(d, dict):
                    continue
                v = d.get('tmean_c')
                if v is None:
                    v = d.get('temp_C')
                if v is None:
                    continue
                temps.append(float(v))
        if temps:
            t_mean = sum(temps) / len(temps)
        t_mean = float(t_mean)
    except Exception:
        t_mean = 24.0
    gdd_day = max(0.0, t_mean - tb)
    if gdd_day <= 0:
        emerge_days = 7
    else:
        emerge_days = int((gdd_emerge + gdd_day - 1e-9) // gdd_day)
        if (gdd_emerge % gdd_day) > 1e-9:
            emerge_days += 1
    emerge_days = max(3, min(12, emerge_days))
    emergence_date = sowing_date + timedelta(days=emerge_days)
    stages["seedling_emergence"] = {"date": emergence_date.date().isoformat(), "duration_days": 0}

    # ---- 插入移栽节点（transplant）并做缓苗/返青对齐 ----
    if transplant_date:
        stages["transplant"] = {
            "date": transplant_date.date().isoformat(),
            "leaf_age": 0.0,
        }

        # 让苗期明确结束于移栽日（时间轴不打架）
        if "seedling" in stages:
            stages["seedling"]["end_date"] = transplant_date.date().isoformat()
            try:
                s0 = datetime.fromisoformat(stages["seedling"]["start_date"]).date()
                stages["seedling"]["duration_days"] = max(0, (transplant_date.date() - s0).days)
            except Exception:
                pass

        # bn（缓苗期天数）做成规则表：最小改动实现
        # 可从 raw_input/breedingMethod 进一步细分，但在此函数内只看 transplant_date 是否存在
        bn = 3  # 机插最常见
        greenup_date = transplant_date + timedelta(days=bn)

        # 不单独新增 greenup 阶段，直接把 tillering.start_date 对齐到 greenup_date
        if "tillering" in stages:
            try:
                till_end = datetime.fromisoformat(stages["tillering"]["end_date"])  # datetime
            except Exception:
                till_end = greenup_date + timedelta(days=max(1, int(stages["tillering"].get("duration_days", 1))))

            stages["tillering"]["start_date"] = greenup_date.date().isoformat()
            stages["tillering"]["end_date"] = till_end.date().isoformat()
            stages["tillering"]["duration_days"] = max(0, (till_end.date() - greenup_date.date()).days)

    # ---- 补齐孕穗（booting）：位于拔节与抽穗之间 ----
    if "panicle_initiation" in stages and "heading_flowering" in stages:
        try:
            pi_start = datetime.fromisoformat(stages["panicle_initiation"]["start_date"]).date()
            hf_start = datetime.fromisoformat(stages["heading_flowering"]["start_date"]).date()
            d_pi = max(1, (hf_start - pi_start).days)
            p = 0.6
            booting_date = pi_start + timedelta(days=int(round(p * d_pi)))
            stages["booting"] = {"date": booting_date.isoformat(), "duration_days": 0}
        except Exception:
            # 保底：给个可展示的日期，不让 PDF 空
            stages["booting"] = {"date": stages["panicle_initiation"].get("start_date"), "duration_days": 0}

    return stages


