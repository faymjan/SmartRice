import json
import math
from datetime import datetime, timedelta, timezone
from typing import Dict, Any
from common.logging_utils import get_logger
from service.cultivation_external_data import integrate_external_payload  # fetch_external_soil not used here
from algorithm.cultivation.fertilizer_splitting import (
    DEFAULT_FERTILIZER_DECIMALS,
    build_default_stage_splits,
)
from algorithm.cultivation.plan_calc import (
    DEFAULT_NPK_RATIO,
    DEFAULT_PHASE_RATIO,
    FERT_SCALE,
    REGIONAL_FERTILIZER_CAPS_KG_HA,
    _compute_agronomic_primitives,
    _is_empty_agronomic_value,
    build_population_and_yield_tables,
    compute_fertilizer_plan,
    compute_mineralization,
    deep_get,
    default_soil_section,
    derive_agronomic_forward_metrics,
    derive_agronomic_indicators,
    estimate_growth_stages,
    kg_ha_to_kg_mu,
    safe_float,
)

# We reuse existing calculation core without modifying model constraints.
from model.cultivation.models import InputModel
from algorithm.cultivation.calculations import calculate_all, compute_water_management_from_daily

logger = get_logger(__name__)

# Helper: normalize front-end (Chinese) payload so it can pass into InputModel.
# ---------------------------------------------------------------------------

def normalize_payload(raw: Dict[str, Any]) -> Dict[str, Any]:
    data = dict(raw)  # shallow copy

    # weatherStartYear: allow '常年' -> omit so Pydantic accepts None
    wsy = data.get("weatherStartYear")
    if isinstance(wsy, str) and not wsy.isdigit():
        data.pop("weatherStartYear", None)

    # plantingSystem: map Chinese -> allowed enum values (direct/transplant)
    ps = data.get("plantingSystem")
    if isinstance(ps, str):
        if "插" in data.get("plantingMethod", ""):  # machine transplant implies transplant
            data["plantingSystem"] = "transplant"
        elif ps in ("直播", "直播稻"):
            data["plantingSystem"] = "direct"
        else:
            # default to transplant for single-season rice context
            data["plantingSystem"] = "transplant"

    # If actualTransplantDate is provided but plantingMethod/plantingSystem is missing, infer transplant
    if data.get("actualTransplantDate") and not data.get("plantingMethod"):
        data["plantingMethod"] = "机插"
    if data.get("actualTransplantDate") and not data.get("plantingSystem"):
        data["plantingSystem"] = "transplant"

    # Provide cultivar defaults if missing gw / panicle_grain_number.
    # Red-line: do NOT fabricate non-weather inputs. If cultivar parameters are required,
    # the caller must supply them (e.g., filled from DB).
    cultivar = data.get("cultivar") or {}
    data["cultivar"] = cultivar

    # targetYield already accepted (kg/mu). Keep as is; root_validator converts.

    # ---- varietyParams -> cultivar (for SR formula inputs) ----
    # Frontend may send a compact varietyParams block with:
    # SP (seed purity), GR (germination), ER (emergence), GW (thousand grain weight, g/1000), OPD (plants/m2)
    vp = data.get("varietyParams")
    if isinstance(vp, dict):
        cultivar = data.get("cultivar") or {}
        if not isinstance(cultivar, dict):
            cultivar = {}
        # Map GW into cultivar.gw
        if "GW" in vp and "gw" not in cultivar:
            cultivar["gw"] = vp.get("GW")
        # Store SR formula inputs in standard locations
        for k_src, k_dst in [("SP", "SP"), ("GR", "GR"), ("ER", "ER"), ("OPD", "OPD")]:
            if k_src in vp and k_dst not in cultivar:
                cultivar[k_dst] = vp.get(k_src)
        data["cultivar"] = cultivar

    # ---- Seed purity / germination / emergence (for core density design) ----
    # 规则：只做“来源打通”，不做默认造数。
    # 优先级：payload 顶层字段 > varietyParams > cultivar(兼容写法)
    # 若三者都没有，则保持缺失，让上层明确报缺失。
    try:
        # NOTE: calculations.InputModel 通过 alias 接收 seedPurity/germinationRate/emergenceRate
        if data.get('seedPurity') is None:
            if isinstance(vp, dict) and vp.get('SP') is not None:
                data['seedPurity'] = vp.get('SP')
            else:
                cult0 = data.get('cultivar') if isinstance(data.get('cultivar'), dict) else {}
                if isinstance(cult0, dict) and cult0.get('SP') is not None:
                    data['seedPurity'] = cult0.get('SP')

        if data.get('germinationRate') is None:
            if isinstance(vp, dict) and vp.get('GR') is not None:
                data['germinationRate'] = vp.get('GR')
            else:
                cult0 = data.get('cultivar') if isinstance(data.get('cultivar'), dict) else {}
                if isinstance(cult0, dict) and cult0.get('GR') is not None:
                    data['germinationRate'] = cult0.get('GR')

        # emergenceRate：InputModel 有默认 0.8，但这里也允许外部显式给出
        if data.get('emergenceRate') is None:
            if isinstance(vp, dict) and vp.get('ER') is not None:
                data['emergenceRate'] = vp.get('ER')
            else:
                cult0 = data.get('cultivar') if isinstance(data.get('cultivar'), dict) else {}
                if isinstance(cult0, dict) and cult0.get('ER') is not None:
                    data['emergenceRate'] = cult0.get('ER')
    except Exception:
        pass


    # Non-weather defaults are forbidden by red-line in production.
    # For backwards compatibility in demo/tests, allow explicit opt-in via options.allow_non_weather_defaults=true.
    options = data.get('options') or {}
    allow_non_weather_defaults = bool(options.get('allow_non_weather_defaults')) if isinstance(options, dict) else False

    cultivar = data.get("cultivar") or {}
    if allow_non_weather_defaults:
        # Minimal cultivar defaults needed by core validators
        if "gw" not in cultivar:
            cultivar["gw"] = 25.0
        if "panicle_grain_number" not in cultivar:
            cultivar["panicle_grain_number"] = 120

        # Minimal density-design inputs: allow seed purity / germination / emergence defaults
        # (These are required by core density formula in tests/CLI, but forbidden as implicit production defaults.)
        data.setdefault('seedPurity', 98.0)
        data.setdefault('germinationRate', 90.0)
        data.setdefault('emergenceRate', 85.0)

    data["cultivar"] = cultivar

    # ---- 顶层 Na/Ns/k_na/n_ns/t_days 同步到 cultivar（避免静默丢弃） ----
    cultivar = data.get("cultivar") or {}
    if not isinstance(cultivar, dict):
        cultivar = {}
    for _k in ("Na", "Ns", "k_na", "n_ns", "t_days"):
        if data.get(_k) is not None and cultivar.get(_k) is None:
            cultivar[_k] = data.get(_k)
    data["cultivar"] = cultivar

    # ---- 显式校验必需参数（生产环境不允许自动默认） ----
    _allow_defaults = bool((data.get('options') or {}).get('allow_non_weather_defaults'))
    if not _allow_defaults:
        _missing_params: list[str] = []
        if safe_float(data.get('seedPurity')) is None:
            _missing_params.append('seedPurity/SP（种子纯净度）')
        if safe_float(data.get('germinationRate')) is None:
            _missing_params.append('germinationRate/GR（发芽率）')
        if safe_float(data.get('emergenceRate')) is None:
            _missing_params.append('emergenceRate/ER（出苗率）')
        _cult_check = data.get('cultivar') if isinstance(data.get('cultivar'), dict) else {}
        _vp_check = data.get('varietyParams') if isinstance(data.get('varietyParams'), dict) else {}
        if safe_float(_cult_check.get('gw')) is None and safe_float(_vp_check.get('GW')) is None:
            _missing_params.append('cultivar.gw/varietyParams.GW（千粒重）')
        if _missing_params:
            raise ValueError(
                f"缺少播种量计算必需参数：{', '.join(_missing_params)}。"
                "请由前端或品种库提供，不允许生产环境自动默认。"
            )

    return data

# ---------------------------------------------------------------------------
# Growth stage timeline estimation
# ---------------------------------------------------------------------------



def _collect_output_base_fields(raw_input: Dict[str, Any], soil_info: Dict[str, Any], soil_test: Dict[str, Any]) -> Dict[str, Any]:
    def _pick(*vals: Any) -> Any:
        for v in vals:
            if v not in (None, '', '-', '—'):
                return v
        return None
    lat = safe_float(_pick(raw_input.get('latitude'), raw_input.get('lat')))
    lon = safe_float(_pick(raw_input.get('longitude'), raw_input.get('lon')))
    loc = _pick(raw_input.get('location'), raw_input.get('city'), raw_input.get('region'), raw_input.get('siteName'))
    if not loc and lat is not None and lon is not None:
        loc = f"{lat},{lon}"
    return {
        'lat': lat,
        'lon': lon,
        'loc': loc,
        'prev_harvest_period': _pick(raw_input.get('previousCropHarvestDate'), raw_input.get('previousHarvestDate'), raw_input.get('prevCropHarvestDate'), raw_input.get('前茬收获期')),
        'prev_crop': _pick(raw_input.get('previousCrop'), raw_input.get('prevCrop'), raw_input.get('前茬作物')),
        'soil_type_val': _pick(raw_input.get('soilType'), raw_input.get('土壤类型'), soil_info.get('soil_type'), soil_info.get('soilType')),
        'organic_matter_val': safe_float(_pick(raw_input.get('organicMatter'), raw_input.get('organicMatter_g_per_kg'), raw_input.get('organic_matter_g_per_kg'), soil_info.get('organic_matter_g_per_kg'))),
        'total_n_val': safe_float(_pick(raw_input.get('totalNitrogen'), raw_input.get('total_n_g_per_kg'), soil_info.get('total_n_g_per_kg'))),
        'soil_test_out': {
            '碱解氮含量_mg_per_kg': safe_float(_pick(soil_test.get('alkali_hydrolyzable_n_mg_per_kg'), soil_test.get('alkaliHydrolyzableN'))),
            '速效氮含量_mg_per_kg': safe_float(_pick(soil_test.get('available_n_mg_per_kg'), soil_test.get('availableN'))),
            '有效磷含量_mg_per_kg': safe_float(_pick(soil_test.get('available_p_mg_per_kg'), soil_test.get('availableP'))),
            '有效钾含量_mg_per_kg': safe_float(_pick(soil_test.get('available_k_mg_per_kg'), soil_test.get('availableK'))),
        },
    }


def _build_summary_block(*, raw_input: Dict[str, Any], ty_val: Any, predicted_yield_components_kg_per_mu: Any, predicted_yield_used_kg_per_mu: Any, mu_panicles_wan: Any, opd: Any, agronomic_population: Dict[str, Any], authoritative_agronomic: Dict[str, Any], fert_total: Dict[str, Any], N_applied_final_kg_ha: Any, soil_n_supply_estimate: Any, soil_n_supply_source: Any, N_soil_adjusted_kg_ha: Any, stress_adjusted_recommended_N: Any, mean_temp_assumed: Any, weather_info: Dict[str, Any], humidity_assumed: Any, mineralization_val: Any, stage_summary_list: Any, cumulative_gdd_all: Any, fert_npk_ratio_str: Any, fert_ratio: Dict[str, Any], _water_mm: Any, total_rain: Any, options: Dict[str, Any]) -> Dict[str, Any]:
    realistic_yield = safe_float(
        authoritative_agronomic.get('realistic_yield_mu') if isinstance(authoritative_agronomic, dict) else None,
        safe_float(
            predicted_yield_used_kg_per_mu,
            safe_float(
                predicted_yield_components_kg_per_mu,
                safe_float(ty_val, 0.0) or 0.0,
            ) or 0.0,
        ) or 0.0
    ) or 0.0
    effective_panicles_m2 = safe_float(
        (agronomic_population or {}).get('目标有效穗数(穗/㎡)'),
        safe_float((authoritative_agronomic or {}).get('panicles_m2'), 0.0) or 0.0,
    ) or 0.0
    basic_seedlings_m2 = safe_float(
        (agronomic_population or {}).get('基本苗数_株每平方米'),
        safe_float(
            (authoritative_agronomic or {}).get('basic_seedlings_m2'),
            safe_float(opd, 0.0) or 0.0,
        ) or 0.0,
    ) or 0.0

    target_t_ha = (safe_float(ty_val, 0.0) or 0.0) * 0.015
    predicted_t_ha = (safe_float(realistic_yield, 0.0) or 0.0) * 0.015
    basic_seedlings_ha = round(float(basic_seedlings_m2) * 10000.0, 1)

    solar_ref = safe_float(weather_info.get('solar_MJ_m2')) if isinstance(weather_info, dict) else None
    if solar_ref is None and isinstance(weather_info, dict) and isinstance(weather_info.get('daily'), list):
        try:
            vals = [safe_float(d.get('solar_MJ_m2')) for d in weather_info.get('daily') if isinstance(d, dict)]
            vals = [v for v in vals if v is not None]
            if vals:
                solar_ref = sum(vals) / len(vals)
        except Exception:
            solar_ref = None
    if solar_ref is None:
        solar_ref = 0.0

    cultivar_name = raw_input.get('plantingVariety') or raw_input.get('varietyName') or raw_input.get('variety') or ""
    breeding_method = raw_input.get('breedingMethod') or ""

    return {
        '决策地点': raw_input.get('location') or raw_input.get('city') or raw_input.get('region'),
        '播种期': raw_input.get('actualSowingDate') or raw_input.get('sowingDate'),
        '移栽期': raw_input.get('actualTransplantDate') or raw_input.get('transplantDate'),
        '育秧方式': breeding_method,
        '栽培品种': cultivar_name,
        '目标产量_kg每亩': safe_float(ty_val, 0.0) or 0.0,
        '目标产量_t每公顷': round(float(target_t_ha), 3),
        '适宜播种量_株每公顷': basic_seedlings_ha,
        '预测产量_kg每亩': realistic_yield,
        '预测产量_t每公顷': round(float(predicted_t_ha), 3),
        'recommended_N_final_kg_ha': safe_float(N_applied_final_kg_ha, 0.0) or 0.0,
        '总氮施用量_kg每公顷': safe_float((fert_total or {}).get('N'), 0.0) or 0.0,
        'soil_n_supply_estimate_kg_ha': safe_float(soil_n_supply_estimate, 0.0) or 0.0,
        'soil_n_supply_source': soil_n_supply_source,
        'N_soil_adjusted_kg_ha': safe_float(N_soil_adjusted_kg_ha, 0.0) or 0.0,
        '土壤供氮估算_kg每公顷': safe_float(soil_n_supply_estimate, 0.0) or 0.0,
        '调整后推荐N_kg每公顷': safe_float(N_soil_adjusted_kg_ha, 0.0) or 0.0,
        'N_stress_adjusted_kg_ha': safe_float(stress_adjusted_recommended_N, safe_float(N_applied_final_kg_ha, 0.0) or 0.0) or 0.0,
        '亩穗数_万每亩': safe_float(mu_panicles_wan, 0.0) or 0.0,
        '适宜基本苗数_株每平方米': basic_seedlings_m2,
        '目标有效穗数_穗每平方米': effective_panicles_m2,
        '群体LAI最大值': safe_float((agronomic_population or {}).get('LAI最大值'), safe_float((authoritative_agronomic or {}).get('lai_max'))),
        '气候_平均气温_C': safe_float(mean_temp_assumed, 0.0) or 0.0,
        '气候_平均相对湿度_%': safe_float(humidity_assumed, 0.0) or 0.0,
        '气候_参考光照_MJm2': round(float(solar_ref), 3),
        '土壤氮素矿化量_TTMN_kg每公顷': safe_float(mineralization_val, 0.0) or 0.0,
        'mean_temp_C': safe_float(mean_temp_assumed),
        'humidity_assumed_percent': safe_float(humidity_assumed),
        'mineralization_estimate_kg_ha': safe_float(mineralization_val),
        'growth_stage_summary': stage_summary_list if isinstance(stage_summary_list, list) else [],
        '阶段汇总': stage_summary_list if isinstance(stage_summary_list, list) else [],
        'cumulative_gdd_all': safe_float(cumulative_gdd_all),
        'fertilizer_ratio_total': fert_npk_ratio_str,
        'fertilizer_ratio_phase': fert_ratio if isinstance(fert_ratio, dict) else {},
        '肥料比例_N_P2O5_K2O': fert_npk_ratio_str,
        '肥料阶段分配比例': fert_ratio if isinstance(fert_ratio, dict) else {},
        'weather_digest': {
            'rain_total_mm': safe_float(total_rain, 0.0) or 0.0,
            'avg_temp_C': safe_float(mean_temp_assumed),
            'provider': deep_get(weather_info, ['digest', 'provider'], default=weather_info.get('provider') if isinstance(weather_info, dict) else None),
            'requested_range': deep_get(weather_info, ['digest', 'requested_range'], default={}) or {},
        },
        'water_management_digest': {
            'irrigation_mm': safe_float(_water_mm),
            'rain_total_mm': safe_float(total_rain),
            'total_water_mm': (safe_float(_water_mm, 0.0) or 0.0) + (safe_float(total_rain, 0.0) or 0.0),
        },
        'yield_derivation_detail': {
            '有效穗数_株每平方米': effective_panicles_m2,
            '每穗粒数_粒每穗': safe_float((authoritative_agronomic or {}).get('spikelets_per_panicle')),
            '估算结实率_组成法': safe_float((authoritative_agronomic or {}).get('setting_rate')),
            '千粒重_g': safe_float((authoritative_agronomic or {}).get('gw_g')),
            '千粒重_g每千粒': safe_float((authoritative_agronomic or {}).get('gw_g')),
            '组成法预测产量_kg每亩': realistic_yield,
            '亩穗数_万每亩': safe_float(mu_panicles_wan, 0.0) or 0.0,
            '环境应激因子': None,
        },
        'applied_fertilizer_totals_kg_ha': {
            'N': safe_float((fert_total or {}).get('N'), 0.0) or 0.0,
            'P2O5': safe_float((fert_total or {}).get('P2O5'), 0.0) or 0.0,
            'K2O': safe_float((fert_total or {}).get('K2O'), 0.0) or 0.0,
        },
        'options_digest': options if isinstance(options, dict) else {},
    }


def _build_recommendations_and_diagnostics(*, fertilizer_plan: Dict[str, Any], fert_ratio: Dict[str, Any], fert_total: Dict[str, Any], stress_breakdown_final: Dict[str, Any], N_base_kg_ha: Any, soil_n_supply_estimate: Any, N_soil_adjusted_kg_ha: Any, stress_adjusted_recommended_N: Any, N_applied_final_kg_ha: Any, fert_adjust_msg: Any, total_rain: Any, _water_mm: Any, predicted_yield_used_kg_per_mu: Any, predicted_yield_components_kg_per_mu: Any, ty_val: Any, diagnostics: Any, weather_info: Dict[str, Any], soil_n_supply_source: Any, adjusted_yield_components_kg_per_mu: Any, y_components_kg_per_mu: Any, authoritative_agronomic: Dict[str, Any], optimization_block: Any) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    irrigation_mm = safe_float(_water_mm, 0.0) or 0.0
    rain_mm = safe_float(total_rain, 0.0) or 0.0
    total_water_mm = irrigation_mm + rain_mm
    predicted_yield = safe_float(
        (authoritative_agronomic or {}).get('realistic_yield_mu'),
        safe_float(
            predicted_yield_used_kg_per_mu,
            safe_float(
                predicted_yield_components_kg_per_mu,
                safe_float(ty_val, 0.0) or 0.0,
            ) or 0.0,
        ) or 0.0
    ) or 0.0
    n_final = safe_float(N_applied_final_kg_ha, 0.0) or 0.0
    env = {
        'rain_total_mm': rain_mm,
        'irrigation_mm': irrigation_mm,
        'total_water_mm': total_water_mm,
        'water_use_efficiency_kg_grain_per_mm_ha': (float(predicted_yield) * 15.0 / float(total_water_mm)) if total_water_mm > 0 else None,
        'N2O_emission_kg_N2O-N_per_ha': round(n_final * 0.01, 4),
        'N2O_emission_kg_N2O_per_ha': round(n_final * 0.01 * (44.0 / 28.0), 4),
        'assumptions': {
            'direct_emission_factor': 0.01,
            'provider': deep_get(weather_info, ['digest', 'provider'], default=weather_info.get('provider') if isinstance(weather_info, dict) else None),
        },
    }
    effective_ratio = {
        'npk_ratio_str': (fertilizer_plan or {}).get('N_P_K_比'),
        'phase_ratio': fert_ratio if isinstance(fert_ratio, dict) else {},
        'summary_text': f"总量比 {(fertilizer_plan or {}).get('N_P_K_比') or '1:0.45:0.8'}；阶段分配 {fert_ratio if isinstance(fert_ratio, dict) else {}}",
    }

    def _build_stage_n_schedule() -> dict[str, dict[str, Any]]:
        schedule: dict[str, dict[str, Any]] = {}
        stage_split = deep_get(fertilizer_plan, ['阶段拆分', 'N'], default=None)
        total_n = safe_float(deep_get(fertilizer_plan, ['总量', 'N'], default=None), 0.0) or 0.0
        if isinstance(stage_split, dict) and stage_split:
            denom = total_n
            if denom <= 0:
                denom = sum(float(v) for v in stage_split.values() if safe_float(v) is not None)
            denom = denom if denom > 0 else 1.0
            for stage, amt in stage_split.items():
                amt_f = safe_float(amt, 0.0) or 0.0
                schedule[stage] = {
                    'amount_kg_ha': amt_f,
                    'fraction': round(float(amt_f) / float(denom), 4) if denom else 0.0,
                }
            return schedule
        if isinstance(fert_ratio, dict) and fert_ratio:
            denom = sum(float(v) for v in fert_ratio.values() if safe_float(v) is not None)
            denom = denom if denom > 0 else 1.0
            for stage, ratio in fert_ratio.items():
                r = safe_float(ratio, 0.0) or 0.0
                schedule[stage] = {
                    'amount_kg_ha': None,
                    'fraction': round(float(r) / float(denom), 4) if denom else 0.0,
                }
            return schedule
        denom = sum(DEFAULT_PHASE_RATIO.values()) or 1.0
        for stage, ratio in DEFAULT_PHASE_RATIO.items():
            schedule[stage] = {
                'amount_kg_ha': None,
                'fraction': round(float(ratio) / float(denom), 4),
            }
        return schedule

    recommendations = {
        'fertilizer_plan': fertilizer_plan if isinstance(fertilizer_plan, dict) else {},
        'fertilizer_strategy': {
            'N_base_kg_ha': safe_float(N_base_kg_ha, 0.0) or 0.0,
            'N_soil_adjusted_kg_ha': safe_float(N_soil_adjusted_kg_ha, 0.0) or 0.0,
            'N_stress_adjusted_kg_ha': safe_float(stress_adjusted_recommended_N, n_final) or n_final,
            'N_applied_final_kg_ha': n_final,
            'soil_n_supply_estimate_kg_ha': safe_float(soil_n_supply_estimate, 0.0) or 0.0,
            'soil_n_supply_source': soil_n_supply_source,
            'message': fert_adjust_msg,
            'ratio': fert_ratio if isinstance(fert_ratio, dict) else {},
            'fertilizer_ratios_config': {
                'effective': effective_ratio,
            },
            'totals_kg_ha': {
                'N': safe_float((fert_total or {}).get('N'), 0.0) or 0.0,
                'P2O5': safe_float((fert_total or {}).get('P2O5'), 0.0) or 0.0,
                'K2O': safe_float((fert_total or {}).get('K2O'), 0.0) or 0.0,
            },
            'original_recommended_N': safe_float(N_base_kg_ha, 0.0) or 0.0,
            'soil_n_supply_estimate': safe_float(soil_n_supply_estimate, 0.0) or 0.0,
            'adjusted_recommended_N': safe_float(N_soil_adjusted_kg_ha, 0.0) or 0.0,
            'stage_n_schedule': _build_stage_n_schedule(),
        },
        'environment': env,
    }
    if optimization_block is not None:
        recommendations['optimization'] = optimization_block
    diagnostics_out = diagnostics if isinstance(diagnostics, dict) else {}
    diagnostics_out.setdefault('stress', stress_breakdown_final if isinstance(stress_breakdown_final, dict) else {})
    diagnostics_out.setdefault('stress_breakdown', stress_breakdown_final if isinstance(stress_breakdown_final, dict) else {})
    diagnostics_out.setdefault('yield', {
        'target_kg_mu': safe_float(ty_val, 0.0) or 0.0,
        'predicted_kg_mu': predicted_yield,
        'predicted_closed_form_kg_mu': safe_float(y_components_kg_per_mu),
        'adjusted_kg_mu': safe_float(adjusted_yield_components_kg_per_mu, predicted_yield) or predicted_yield,
    })
    return recommendations, diagnostics_out, env


def _populate_frontend_report_v2(*, computed_out: Dict[str, Any], summary: Dict[str, Any], tables: Dict[str, Any], fertilizer_plan: Dict[str, Any], fert_strategy: Dict[str, Any], weather_info: Dict[str, Any], raw_input: Dict[str, Any], loc: Any, lat: Any, lon: Any, ty_val: Any, total_days: Any) -> None:
    computed_out.setdefault('frontend_report_v2', {})
    v2 = computed_out['frontend_report_v2']
    fert_tbl = tables.get('肥料施用') if isinstance(tables.get('肥料施用'), dict) else {}
    weather_digest = deep_get(weather_info, ['digest'], default={}) if isinstance(weather_info, dict) else {}
    if not isinstance(weather_digest, dict):
        weather_digest = {}
    phase_split_kg_ha = (fertilizer_plan or {}).get('阶段拆分') or {}

    v2['location'] = loc
    v2['latitude'] = lat
    v2['longitude'] = lon

    v2['meta'] = {'location': loc, 'latitude': lat, 'longitude': lon, 'target_yield_kg_mu': safe_float(ty_val, 0.0) or 0.0, 'growth_days': safe_float(total_days), 'sowing_date': raw_input.get('actualSowingDate') or raw_input.get('sowingDate'), 'transplant_date': raw_input.get('actualTransplantDate') or raw_input.get('transplantDate')}
    v2['basic'] = {
        'target_yield_kg_mu': safe_float(ty_val, 0.0) or 0.0,
        'variety': raw_input.get('varietyName') or raw_input.get('variety') or raw_input.get('cultivarName') or raw_input.get('riceVariety') or raw_input.get('品种名称'),
    }
    v2['dates'] = {
        'sowing': raw_input.get('actualSowingDate') or raw_input.get('sowingDate'),
        'transplant': raw_input.get('actualTransplantDate') or raw_input.get('transplantDate'),
    }
    v2['yield'] = {'predicted_kg_mu': safe_float(summary.get('预测产量_kg每亩'), 0.0) or 0.0, 'target_kg_mu': safe_float(ty_val, 0.0) or 0.0}
    stress = computed_out.get('stress') if isinstance(computed_out.get('stress'), dict) else {}
    if isinstance(stress, dict) and stress.get('stress_loss_percent') is not None:
        v2['yield']['stress_loss_percent'] = stress.get('stress_loss_percent')
    v2['population'] = {'basic_seedlings_per_m2': deep_get(tables, ['群体指标', '基本苗数_株每平方米'], default=None), 'panicles_per_m2': deep_get(tables, ['群体指标', '目标有效穗数(穗/㎡)'], default=None), 'lai_max': deep_get(tables, ['群体指标', 'LAI最大值'], default=None)}
    v2['fertilizer'] = {'totals_kg_ha': (fertilizer_plan or {}).get('总量') or {}, 'phase_split_kg_ha': phase_split_kg_ha, 'ratio': (fertilizer_plan or {}).get('比例') or {}, 'strategy': fert_strategy if isinstance(fert_strategy, dict) else {}}
    v2['fertilizer_extras'] = {
        'totals_kg_mu': fert_tbl.get('totals_kg_mu') or {},
        'phase_split_kg_mu': {
            nutr: {stage: (kg_ha_to_kg_mu(val) if kg_ha_to_kg_mu(val) is not None else 0.0) for stage, val in by_stage.items()}
            for nutr, by_stage in phase_split_kg_ha.items()
            if isinstance(by_stage, dict)
        },
        'N_applied_final_kg_ha': deep_get(fert_strategy, ['N_applied_final_kg_ha'], default=None) if isinstance(fert_strategy, dict) else None,
    }
    v2['weather'] = {
        'digest': weather_digest,
        'requested_range': weather_digest.get('requested_range') or {},
        'rain_total_mm': weather_digest.get('rain_total_mm'),
        'avg_temp_C': weather_digest.get('avg_temp_C'),
        'daily_count': len((weather_info.get('daily') or [])) if isinstance(weather_info, dict) else 0,
    }
    v2['weather_extras'] = {
        'cover_range': weather_digest.get('requested_range') or {},
        'source': weather_digest.get('provider') or weather_info.get('provider') if isinstance(weather_info, dict) else None,
        'station': weather_digest.get('station') or weather_info.get('station') if isinstance(weather_info, dict) else None,
    }
    v2['water'] = {
        'total_irrigation_mm': deep_get(tables, ['水分管理', 'growth_stage_water', 'total_irrigation_mm'], default=None),
    }
    v2['warnings'] = list((computed_out.get('warnings') or [])) if isinstance(computed_out, dict) else []
    v2['stages'] = tables.get('生育进程') if isinstance(tables.get('生育进程'), dict) else {}


def _apply_final_agronomic_output_rules(plan_out: Dict[str, Any]) -> None:
    if not isinstance(plan_out, dict):
        return
    # =====================================================================
    # 农学法则强制修正与 PDF 契约对齐层 (终极映射版)
    # =====================================================================
    try:
        # 1. 统一基本苗为 Single Source of Truth
        real_seedlings = deep_get(plan_out, ["tables", "产量与构成", "基本苗数_株每平方米"])
        if real_seedlings:
            plan_out.setdefault("tables", {}).setdefault("群体特征", {})["基本苗数_株每平方米"] = real_seedlings
            plan_out.setdefault("summary", {})["适宜基本苗数_株每平方米"] = real_seedlings

        # 2. 同步肥料阶段拆分，并修复 kg/ha 和 kg/亩 两个维度的一致性
        # 权威来源：recommendations["fertilizer_plan"]["阶段拆分"]（已含用户自定义 phase_ratio）
        # 不再用 build_default_stage_splits 重算 N，避免覆盖用户配置的比例。
        fert_tbl = deep_get(plan_out, ["tables", "肥料施用"])
        if fert_tbl and "阶段拆分" in fert_tbl:
            splits = fert_tbl["阶段拆分"]
            total_p = fert_tbl.get("施用量_P2O5_kg每公顷", 0.0)
            total_k = fert_tbl.get("施用量_K2O_kg每公顷", 0.0)
            # 从 recommendations 读取权威 N 阶段拆分（已按实际 phase_ratio 计算）
            authoritative_n_split = deep_get(
                plan_out, ["recommendations", "fertilizer_plan", "阶段拆分", "N"], default=None
            )
            # P2O5 / K2O 无用户自定义比例，仍用默认拆分
            default_pk_splits = build_default_stage_splits({"P2O5": total_p, "K2O": total_k}, decimals=1)

            # 建立 phase_split_kg_mu 缓存字典
            splits_mu = fert_tbl.setdefault("phase_split_kg_mu", {"N": {}, "P2O5": {}, "K2O": {}})

            if isinstance(authoritative_n_split, dict) and authoritative_n_split:
                splits["N"] = authoritative_n_split
                splits_mu["N"] = {k: round(v / 15.0, 3) for k, v in authoritative_n_split.items()}
            for nutrient in ("P2O5", "K2O"):
                if nutrient in splits:
                    splits[nutrient] = default_pk_splits.get(nutrient, {})
                    splits_mu[nutrient] = {k: round(v / 15.0, 3) for k, v in splits[nutrient].items()}

        # 3. 🎯 PDF 专属“迷路字段”强制翻译桥梁
        summary_node = plan_out.get("summary", {})
        pdf_ext_node = plan_out.setdefault("tables", {}).setdefault("扩展计算", {})
        pop_node = plan_out.setdefault("tables", {}).setdefault("群体特征", {})
        sow_node = plan_out.setdefault("tables", {}).setdefault("播种信息", {})
        population_table_node = plan_out.setdefault("tables", {}).setdefault("群体指标", {})
        sow_scheme_node = plan_out.setdefault("tables", {}).setdefault("播栽方案", {})
        stage_table = plan_out.setdefault("tables", {}).setdefault("生育进程", {})

        lai_by_stage = pop_node.get("阶段LAI列表") or population_table_node.get("阶段LAI列表") or {
            k: v.get("估算LAI")
            for k, v in stage_table.items()
            if isinstance(v, dict) and v.get("估算LAI") not in (None, "", "-", "—")
        }
        seeding_rate_mu = (
            sow_node.get("播田播种量_公斤每亩")
            or sow_scheme_node.get("播田播种量 (公斤/亩)")
            or summary_node.get("适宜播种量_公斤每亩")
            or summary_node.get("播田播种量_公斤每亩")
        )
        if seeding_rate_mu in (None, "", "-", "—"):
            seeding_rate_per_ha = summary_node.get("适宜播种量_公斤每公顷") or summary_node.get("播田播种量_公斤每公顷")
            try:
                seeding_rate_mu = round(float(seeding_rate_per_ha) / 15.0, 2) if seeding_rate_per_ha not in (None, "", "-", "—") else None
            except Exception:
                seeding_rate_mu = None

        # 只在拿到了真实 SR 时才桥接到 PDF/前端稳定路径，禁止写入 0.0 占位值
        if seeding_rate_mu not in (None, "", "-", "—"):
            if "播田播种量_公斤每亩" not in sow_node or sow_node.get("播田播种量_公斤每亩") in (None, "", "-", "—", 0, 0.0):
                sow_node["播田播种量_公斤每亩"] = seeding_rate_mu
            if "播田播种量 (公斤/亩)" not in sow_scheme_node or sow_scheme_node.get("播田播种量 (公斤/亩)") in (None, "", "-", "—", 0, 0.0):
                sow_scheme_node["播田播种量 (公斤/亩)"] = seeding_rate_mu

        if lai_by_stage:
            pop_node["阶段LAI列表"] = lai_by_stage
            population_table_node["阶段LAI列表"] = lai_by_stage
            pop_node["阶段LAI"] = lai_by_stage
            population_table_node["阶段LAI"] = lai_by_stage
        if "各阶段LAI" not in pop_node or pop_node.get("各阶段LAI") in (None, "", "-", "—", {}):
            pop_node["各阶段LAI"] = lai_by_stage
        if "各阶段LAI" not in population_table_node or population_table_node.get("各阶段LAI") in (None, "", "-", "—", {}):
            population_table_node["各阶段LAI"] = lai_by_stage

        density_basic = deep_get(plan_out, ["computed_core", "other", "density_design", "basic_seedlings_per_m2"])
        if density_basic not in (None, "", "-", "—", 0, 0.0):
            plan_out.setdefault("summary", {})["适宜基本苗数_株每平方米"] = density_basic
            plan_out.setdefault("tables", {}).setdefault("群体指标", {})["基本苗数_株每平方米"] = density_basic
            plan_out.setdefault("tables", {}).setdefault("产量与构成", {})["基本苗数_株每平方米"] = density_basic

        if "原始推荐N (kg/ha)" not in pdf_ext_node:
            pdf_ext_node["原始推荐N (kg/ha)"] = deep_get(plan_out, ["recommendations", "fertilizer_strategy", "original_recommended_N"], 0.0)
    except Exception:
        pass


def _finalize_plan_postprocessing(*, plan_out: Dict[str, Any], computed_out: Dict[str, Any], agronomic_yield: Dict[str, Any], predicted_yield_components_kg_per_mu: Any, predicted_yield_used_kg_per_mu: Any, ty_val: Any, adjusted_yield_components_kg_per_mu: Any, stress_breakdown_final: Dict[str, Any], plan_original_input: Dict[str, Any]) -> None:
    if not isinstance(plan_out, dict):
        return
    try:
        plan_out["computed"] = computed_out if isinstance(computed_out, dict) else {}
        if isinstance(agronomic_yield, dict) and agronomic_yield:
            plan_out.setdefault("tables", {}).setdefault("产量与构成", {}).update(agronomic_yield)

        summary = plan_out.setdefault("summary", {})
        yield_detail = summary.setdefault("yield_derivation_detail", {})
        if isinstance(stress_breakdown_final, dict) and stress_breakdown_final:
            stress_factor = stress_breakdown_final.get("total_stress_factor")
            stress_loss = stress_breakdown_final.get("stress_loss_percent")
            if yield_detail.get("环境应激因子") in (None, "", "-", "—") and stress_factor is not None:
                yield_detail["环境应激因子"] = stress_factor
            if stress_loss is not None:
                plan_out.setdefault("computed", {}).setdefault("frontend_report_v2", {}).setdefault("yield", {})["stress_loss_percent"] = stress_loss
                plan_out.setdefault("diagnostics", {}).setdefault("stress_breakdown", stress_breakdown_final)
    except Exception:
        pass


# Early helper bridges: keep build_full_plan callable even if compatibility helpers also exist later in file.
def _prepare_plan_input_context(raw_input: Dict[str, Any]) -> dict[str, Any]:
    plan_original_input = raw_input.copy() if isinstance(raw_input, dict) else {}
    try:
        nur0 = plan_original_input.get('nutrient_utilization_rates')
        nur: dict[str, Any] = nur0 if isinstance(nur0, dict) else {}

        def _norm01(v):
            if v is None:
                return None
            fv = float(v)
            return fv / 100.0 if fv > 1.0 else fv

        # 优先级：nitrogenUtilization > nutrientUseEfficiencyN > chlorineUtilization（历史兼容）
        n = plan_original_input.get('nitrogenUtilization')
        if n is None:
            n = plan_original_input.get('nutrientUseEfficiencyN')
        if n is None:
            n = plan_original_input.get('chlorineUtilization')
        p = plan_original_input.get('nutrientUseEfficiencyP')
        k = plan_original_input.get('nutrientUseEfficiencyK')
        if p is None:
            p = plan_original_input.get('phosphorusUtilization')
        if k is None:
            k = plan_original_input.get('potassiumUtilization')

        nn, pp, kk = _norm01(n), _norm01(p), _norm01(k)
        if nn is not None:
            nur['N'] = nn
        if pp is not None:
            nur['P'] = pp
        if kk is not None:
            nur['K'] = kk
        if nur:
            plan_original_input['nutrient_utilization_rates'] = nur
    except Exception:
        pass

    options = raw_input.get('options') or {}
    water_mm = safe_float(raw_input.get('total_irrigation_mm'))
    if water_mm is None:
        water_mm = safe_float(deep_get(raw_input, ['water', 'total_irrigation_mm'], default=None))
    if water_mm is None:
        water_mm = safe_float(deep_get(raw_input, ['water_management', 'growth_stage_water', 'total_irrigation_mm'], default=None))
    if water_mm is None:
        water_mm = safe_float(deep_get(raw_input, ['waterManagement', 'growthStageWater', 'totalIrrigationMm'], default=None))
    try:
        if water_mm is None and isinstance(options, dict) and options.get('allow_non_weather_defaults'):
            water_mm = 0.0
    except Exception:
        pass
    allow_non_weather_defaults = bool(options.get('allow_non_weather_defaults')) if isinstance(options, dict) else False
    return {
        'plan_original_input': plan_original_input,
        'options': options,
        'water_mm': water_mm,
        'allow_non_weather_defaults': allow_non_weather_defaults,
    }


def _parse_fertilizer_ratio_overrides(options: Dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    fertilizer_ratio_overrides = options.get('fertilizer_ratios') or {}
    npk_ratio_override = fertilizer_ratio_overrides.get('npk_ratio') if isinstance(fertilizer_ratio_overrides, dict) else None
    phase_ratio_override = fertilizer_ratio_overrides.get('phase_ratio') if isinstance(fertilizer_ratio_overrides, dict) else None
    if isinstance(fertilizer_ratio_overrides, dict) and fertilizer_ratio_overrides.get('strict'):
        def _require_pos_map(m: Any, keys: list[str], label: str) -> dict[str, float]:
            if not isinstance(m, dict):
                raise ValueError(f"{label} 必须是对象")
            missing = [k for k in keys if k not in m]
            if missing:
                raise ValueError(f"{label} 缺少字段: {missing}")
            out: dict[str, float] = {}
            for k in keys:
                v = float(m.get(k))
                if (not math.isfinite(v)) or v <= 0:
                    raise ValueError(f"{label}.{k} 必须 > 0")
                out[k] = v
            return out
        npk_ratio_override = _require_pos_map(npk_ratio_override, ['N', 'P2O5', 'K2O'], 'options.fertilizer_ratios.npk_ratio')
        phase_ratio_override = _require_pos_map(phase_ratio_override, ['基施', '分蘖肥', '穗肥'], 'options.fertilizer_ratios.phase_ratio')
    else:
        npk_ratio_override = {k: v for k, v in npk_ratio_override.items()} if isinstance(npk_ratio_override, dict) else None
        phase_ratio_override = {k: v for k, v in phase_ratio_override.items()} if isinstance(phase_ratio_override, dict) else None
    return npk_ratio_override, phase_ratio_override


def _initialize_stage_context(raw_input: Dict[str, Any]) -> dict[str, Any]:
    sowing_str = raw_input.get('actualSowingDate')
    transplant_str = raw_input.get('actualTransplantDate')

    def parse_date(s: str | None):
        if not s:
            return None
        try:
            return datetime.fromisoformat(s)
        except Exception:
            return None

    sowing_dt = parse_date(sowing_str) or datetime.now(timezone.utc)
    transplant_dt = parse_date(transplant_str)
    total_days = raw_input.get('growthDays') or 160
    try:
        total_days = int(total_days)
    except Exception:
        total_days = 160
    stages = estimate_growth_stages(sowing_dt, transplant_dt, total_days)
    return {'sowing_dt': sowing_dt, 'transplant_dt': transplant_dt, 'total_days': total_days, 'stages': stages}

# ---------------------------------------------------------------------------
# Core plan building
# ---------------------------------------------------------------------------

def build_full_plan(raw_input: Dict[str, Any]) -> Dict[str, Any]:
    plan_ctx = _prepare_plan_input_context(raw_input)
    plan_original_input = plan_ctx['plan_original_input']
    options = plan_ctx['options']
    _water_mm = plan_ctx['water_mm']
    _allow_non_weather_defaults = plan_ctx['allow_non_weather_defaults']

    ty_val = safe_float(plan_original_input.get('targetYield'), 0.0) or 0.0
    variety_params = plan_original_input.get('varietyParams') or {}
    if not isinstance(variety_params, dict):
        variety_params = {}
    enable_variety_parameters = bool(options.get('enable_variety_parameters', True)) if isinstance(options, dict) else True
    enable_dynamic_fertilizer = bool(options.get('enable_dynamic_fertilizer', True)) if isinstance(options, dict) else True
    enable_diagnostics = bool(options.get('enable_diagnostics', True)) if isinstance(options, dict) else True

    predicted_yield_components_kg_per_mu = None
    predicted_yield_components_t_per_ha = None
    predicted_yield_used_kg_per_mu = None
    predicted_yield_used_t_ha = None
    adjusted_yield_components_kg_per_mu = None
    yield_derivation_detail: Dict[str, Any] = {}
    optimization_block = None
    tables: Dict[str, Any] = {}
    computed_out: dict[str, Any] = {'frontend_report_v2': {}}

    npk_ratio_override, phase_ratio_override = _parse_fertilizer_ratio_overrides(options)
    normalized = normalize_payload(raw_input)
    if not _allow_non_weather_defaults:
        missing_sr_inputs: list[str] = []
        if safe_float(normalized.get('seedPurity')) is None:
            missing_sr_inputs.append('SP(种子纯净度/seedPurity)')
        if safe_float(normalized.get('germinationRate')) is None:
            missing_sr_inputs.append('GR(发芽率/germinationRate)')
        if safe_float(normalized.get('emergenceRate')) is None:
            missing_sr_inputs.append('ER(出苗率/emergenceRate)')
        if missing_sr_inputs:
            raise ValueError(
                f"缺少 SR 计算必需输入: {', '.join(missing_sr_inputs)}。"
                "请在请求体填写 seedPurity/germinationRate/emergenceRate，"
                "或在 varietyParams 中提供 SP/GR/ER。"
            )
    diagnostics: dict[str, Any] = {'enable': enable_diagnostics}

    validation_error = None
    try:
        inp = InputModel.model_validate(normalized)
    except Exception as e:
        inp = None
        validation_error = str(e)
        diagnostics['input_validation'] = {'ok': False, 'error': validation_error}
    else:
        diagnostics['input_validation'] = {'ok': True, 'error': None}

    computed_core = None
    density_design = None
    if inp:
        try:
            out_model = calculate_all(inp)
            computed_core = out_model.model_dump()
            if isinstance(computed_core, dict):
                computed_core.pop('error', None)
            other_block = computed_core.get('other') or {}
            if isinstance(other_block, dict):
                density_design = other_block.get('density_design') or None

            yc = computed_core.get('yield_components') or {}
            predicted_yield_components_kg_per_mu = safe_float(yc.get('predicted_yield_kg_per_mu'))
            if predicted_yield_components_kg_per_mu is None:
                predicted_yield_components_kg_per_mu = safe_float(yc.get('predicted_yield_kg_mu'))

            predicted_yield_components_t_per_ha = safe_float(yc.get('predicted_yield_t_per_ha'))
            if predicted_yield_components_t_per_ha is None and predicted_yield_components_kg_per_mu is not None:
                predicted_yield_components_t_per_ha = float(predicted_yield_components_kg_per_mu) * (3.0 / 200.0)

            adjusted_yield_components_kg_per_mu = safe_float(yc.get('adjusted_yield_kg_per_mu'))
            if adjusted_yield_components_kg_per_mu is None:
                adjusted_yield_components_kg_per_mu = safe_float(yc.get('adjusted_predicted_yield_kg_per_mu'))

            if predicted_yield_components_kg_per_mu is None:
                avg3 = safe_float(normalized.get('avgYield3Years'))
                local_max = safe_float(normalized.get('localMaxYield'))
                base = avg3 if (avg3 is not None and avg3 > 0) else float(ty_val or 0.0)
                if local_max is not None and local_max > 0:
                    base = min(base, local_max * 0.9)
                predicted_yield_components_kg_per_mu = round(float(base), 2) if base else 0.0
            if predicted_yield_components_t_per_ha is None and predicted_yield_components_kg_per_mu is not None:
                predicted_yield_components_t_per_ha = float(predicted_yield_components_kg_per_mu) * (3.0 / 200.0)
        except Exception as e:
            computed_core = {'error': f'core calculation failed: {e}'}
            diagnostics['core_error'] = str(e)

    if predicted_yield_used_kg_per_mu is None:
        predicted_yield_used_kg_per_mu = predicted_yield_components_kg_per_mu if predicted_yield_components_kg_per_mu is not None else ty_val
        predicted_yield_used_t_ha = round(float(predicted_yield_used_kg_per_mu or 0.0) * (3.0 / 200.0), 3) if predicted_yield_used_kg_per_mu is not None else None

    stage_ctx = _initialize_stage_context(raw_input)
    sowing_dt = stage_ctx['sowing_dt']
    transplant_dt = stage_ctx['transplant_dt']
    total_days = stage_ctx['total_days']
    stages = stage_ctx['stages']

    if enable_variety_parameters and isinstance(variety_params, dict):
        try:
            ratio_override = variety_params.get('stage_ratios')
            day_adjust = variety_params.get('stage_day_adjust')
            if ratio_override and isinstance(ratio_override, dict):
                total_ratio = sum(float(v) for v in ratio_override.values() if isinstance(v, (int, float)))
                if total_ratio > 0:
                    ordered = [k for k in ['seedling', 'tillering', 'panicle_initiation', 'heading_flowering', 'grain_filling', 'maturity'] if k in stages]
                    cursor = sowing_dt
                    for k in ordered:
                        r = float(ratio_override.get(k, 0)) / total_ratio
                        dur = max(1, int(round(total_days * r)))
                        stages[k]['duration_days'] = dur
                        stages[k]['start_date'] = cursor.date().isoformat()
                        end_dt = cursor + timedelta(days=dur)
                        stages[k]['end_date'] = end_dt.date().isoformat()
                        cursor = end_dt
            if day_adjust and isinstance(day_adjust, dict):
                for k, delta in day_adjust.items():
                    if k in stages and k != 'transplant':
                        try:
                            dd = int(stages[k]['duration_days']) + int(delta)
                            stages[k]['duration_days'] = max(1, dd)
                        except Exception:
                            pass
                ordered = [k for k in ['seedling', 'tillering', 'panicle_initiation', 'heading_flowering', 'grain_filling', 'maturity'] if k in stages]
                cursor = sowing_dt
                for k in ordered:
                    dur = stages[k]['duration_days']
                    stages[k]['start_date'] = cursor.date().isoformat()
                    end_dt = cursor + timedelta(days=dur)
                    stages[k]['end_date'] = end_dt.date().isoformat()
                    cursor = end_dt
        except Exception:
            pass

    logs: list[str] = []
    def _log(level, msg):
        logs.append(f"[{datetime.now(timezone.utc).isoformat(timespec='seconds')}][{level}] {msg}")
    log_info = lambda m: _log('INFO', m)
    log_warn = lambda m: _log('WARN', m)

    log_info('开始构建全量方案')

    external = integrate_external_payload(raw_input)
    weather_info = external['weather']
    soil_info = external['soil']
    soil_test = external.get('soil_test') or {}
    for w in external.get('warnings', []):
        log_warn(w)

    try:
        stages = estimate_growth_stages(
            sowing_dt,
            transplant_dt,
            total_days,
            daily=weather_info.get('daily') if isinstance(weather_info, dict) else None,
            emergence_window_days=int((options.get('emergence_window_days') or 5)),
        )
    except Exception:
        pass

    mean_temp_assumed = float(weather_info.get('avg_temp_C') or weather_info.get('tmean_c') or 24.0)
    humidity_assumed = float(weather_info.get('avg_rh_percent') or 78.0)
    mean_wind = float(weather_info.get('wind_m_s') or weather_info.get('avg_wind_m_s') or 1.5)
    total_rain = float(weather_info.get('rain_total_mm') or weather_info.get('total_rain_mm') or 160.0)
    log_info(f"外部气象: T={mean_temp_assumed}C RH={humidity_assumed}% Wind={mean_wind}m/s Rain={total_rain}mm")

    daily_series = weather_info.get('daily') or []
    stage_spans = []
    cum = 0
    for k, info in stages.items():
        if k == 'transplant':
            continue
        dur = int(info.get('duration_days', 0))
        stage_spans.append((k, cum, cum + dur))
        cum += dur

    water_management_calc = None
    water_daily_rows = daily_series if isinstance(daily_series, list) else []
    water_growth_stage = {'total_irrigation_mm': (float(_water_mm) if _water_mm is not None else None)}
    try:
        if isinstance(daily_series, list) and daily_series:
            stage_of_day: list[str] = []
            for stage_name, a, b in stage_spans:
                if b <= a:
                    continue
                stage_of_day.extend([stage_name] * max(0, b - a))

            if len(stage_of_day) < len(daily_series):
                tail_stage = stage_of_day[-1] if stage_of_day else 'maturity'
                stage_of_day.extend([tail_stage] * (len(daily_series) - len(stage_of_day)))
            elif len(stage_of_day) > len(daily_series):
                stage_of_day = stage_of_day[:len(daily_series)]

            lat_for_water = safe_float(raw_input.get('latitude'))
            if lat_for_water is None:
                lat_for_water = safe_float(raw_input.get('lat'))

            water_management_calc = compute_water_management_from_daily(
                daily_series,
                lat_deg=lat_for_water,
                soil_type=(soil_info.get('soil_type') if isinstance(soil_info, dict) else None),
                stage_of_day=stage_of_day,
                strict=False,
            )
            calc_irr = safe_float(deep_get(water_management_calc, ['growth_stage_water', 'total_irrigation_mm'], default=None))

            if (_water_mm is None or float(_water_mm) <= 0.0) and calc_irr is not None and calc_irr > 0.0:
                _water_mm = round(float(calc_irr), 1)

            calc_daily = deep_get(water_management_calc, ['daily'], default=None)
            if isinstance(calc_daily, list) and calc_daily:
                water_daily_rows = calc_daily

            calc_stage = deep_get(water_management_calc, ['growth_stage_water'], default=None)
            if isinstance(calc_stage, dict):
                water_growth_stage = dict(calc_stage)
                if _water_mm is not None:
                    water_growth_stage['total_irrigation_mm'] = float(_water_mm)
    except Exception as e:
        log_warn(f"水分逐日计算失败，回退到输入/汇总口径: {e}")

    def daily_stress(d):
        t = float(d.get('temp_C', mean_temp_assumed) or mean_temp_assumed)
        rh = float(d.get('rh_percent', humidity_assumed) or humidity_assumed)
        wind = float(d.get('wind_m_s', mean_wind) or mean_wind)
        tp = abs(t - 25.0) * 0.01
        rp = abs(rh - 75.0) * 0.005
        wp = max(0.0, (wind - 5.0) * 0.03)
        total = tp + rp + wp
        sf = 1.0 if total < 0.02 else max(0.0, 1.0 - total)
        return {'th': round(tp + rp, 4), 'wind': round(wp, 4), 'water': 0.0, 'lin': round(total, 4), 'sf': round(sf, 4)}

    stage_stress = {}
    for name, a, b in stage_spans:
        slice_days = daily_series[a:b] or ([{}] * max(1, b - a))
        agg = {'th': 0.0, 'wind': 0.0, 'water': 0.0, 'lin': 0.0, 'prod': 1.0, 'count': 0}
        for d in slice_days:
            s = daily_stress(d)
            agg['th'] += s['th']
            agg['wind'] += s['wind']
            agg['water'] += s['water']
            agg['lin'] += s['lin']
            agg['prod'] *= s['sf']
            agg['count'] += 1
        c = max(1, agg['count'])
        stage_stress[name] = {
            'avg_temp_humidity_component': round(agg['th'] / c, 4),
            'avg_wind_component': round(agg['wind'] / c, 4),
            'avg_water_component': round(agg['water'] / c, 4),
            'avg_linear_total': round(agg['lin'] / c, 4),
            'combined_stage_stress_factor': round(agg['prod'] ** (1.0 / c), 4),
        }
    stress_breakdown_placeholder = {
        'temperature_humidity_component': round(sum(v['avg_temp_humidity_component'] for v in stage_stress.values()) / max(1, len(stage_stress)), 4) if stage_stress else 0.0,
        'wind_component': round(sum(v['avg_wind_component'] for v in stage_stress.values()) / max(1, len(stage_stress)), 4) if stage_stress else 0.0,
        'water_component': 0.0,
        'total_linear': round(sum(v['avg_linear_total'] for v in stage_stress.values()) / max(1, len(stage_stress)), 4) if stage_stress else 0.0,
    }
    _sf_from_linear = max(0.0, min(1.0, 1.0 - float(stress_breakdown_placeholder.get('total_linear', 0.0) or 0.0)))
    stress_breakdown_final = {
        'temperature_humidity_component': float(stress_breakdown_placeholder.get('temperature_humidity_component', 0.0) or 0.0),
        'wind_component': float(stress_breakdown_placeholder.get('wind_component', 0.0) or 0.0),
        'water_component': 0.0,
        'total_linear': float(stress_breakdown_placeholder.get('total_linear', 0.0) or 0.0),
        'total_stress_factor': float(_sf_from_linear),
        'stress_loss_percent': round(max(0.0, min(100.0, (1.0 - float(_sf_from_linear)) * 100.0)), 2),
    }

    lai_peak = 4.5
    cumulative_gdd_stage = 0.0
    daily_len = len(daily_series) or 1
    stage_details = {}
    for k, info in stages.items():
        if k == 'transplant':
            stage_details[k] = info
            continue
        dur = info['duration_days']
        gdd = 0.0
        for i in range(dur):
            t = float(daily_series[i % daily_len].get('temp_C', mean_temp_assumed) if daily_series else mean_temp_assumed)
            gdd += max(0.0, t - 10.0)
        cumulative_gdd_stage += gdd
        progress = cumulative_gdd_stage / (cumulative_gdd_stage + 800.0)
        lai = round(lai_peak * progress, 2)
        mg = {'seedling': '保温与水层管理, 防病促壮', 'tillering': '控氮促蘖, 水层浅灌', 'panicle_initiation': '穗肥追施, 病虫监测', 'heading_flowering': '防高温与倒伏, 合理水层', 'grain_filling': '后期水肥调控, 防早衰', 'maturity': '排水露田, 适时收获'}.get(k, '阶段管理')
        d = dict(info)
        d.update({'平均温度_C': mean_temp_assumed, '阶段GDD': round(gdd, 1), '累计GDD': round(cumulative_gdd_stage, 1), '估算LAI': lai, '管理要点': mg, '应激_阶段平均因子': stage_stress.get(k, {}).get('combined_stage_stress_factor')})
        stage_details[k] = d

    stage_summary_list = []
    for name, info in stage_details.items():
        if name == 'transplant' or ('date' in (info or {})):
            stage_summary_list.append({'阶段': name, '日期': info.get('date'), '持续天数': info.get('duration_days', 0), '阶段GDD': info.get('阶段GDD', 0), '累计GDD': info.get('累计GDD', 0), '估算LAI': info.get('估算LAI'), '管理要点': info.get('管理要点')})
        else:
            stage_summary_list.append({'阶段': name, '开始': info.get('start_date'), '结束': info.get('end_date'), '持续天数': info.get('duration_days', 0), '阶段GDD': info.get('阶段GDD', 0), '累计GDD': info.get('累计GDD', 0), '估算LAI': info.get('估算LAI'), '管理要点': info.get('管理要点')})
    cumulative_gdd_all = sum(float(v.get('阶段GDD', 0) or 0) for k, v in stage_details.items() if k != 'transplant')

    sr_kg_per_ha = safe_float(deep_get(computed_core, ['SR_kg_per_ha'], default=None), None)
    # 报告口径统一使用公式法 SR_kg_per_ha 换算到 kg/亩，避免与业务展示口径混淆。
    sr_kg_per_mu = kg_ha_to_kg_mu(sr_kg_per_ha, decimals=3) if sr_kg_per_ha is not None else None

    if density_design and isinstance(density_design, dict):
        opd_val = density_design.get('basic_seedlings_per_m2')
        try:
            opd = float(opd_val) if opd_val is not None else 25.0
        except Exception:
            opd = 25.0
    else:
        opd = safe_float(deep_get(computed_core, ['other', 'OPD_plants_per_m2']), 25.0) or 25.0

    N_base_kg_ha = 0.0
    try:
        nu = computed_core.get('nitrogen_usage') if isinstance(computed_core, dict) else {}
        if isinstance(nu, dict) and nu.get('recommended_N_kg_ha') is not None:
            N_base_kg_ha = float(nu.get('recommended_N_kg_ha'))
    except Exception:
        pass
    if N_base_kg_ha <= 0:
        try:
            from algorithm.cultivation.calculations import CHONGMING_CONFIG
            n_req_per_ton = float(CHONGMING_CONFIG.get('N_REQ_PER_TON', 20.5))
        except Exception:
            n_req_per_ton = 20.5
        ty_t_ha = float(ty_val or 0.0) * (3.0 / 200.0)
        N_base_kg_ha = max(0.0, round(ty_t_ha * n_req_per_ton, 1))

    bulk_density = 1.3
    depth_cm = 20
    soil_mass_kg_per_ha = float(bulk_density) * (float(depth_cm) / 100.0) * 10_000.0 * 1_000.0
    try:
        om = float(soil_info.get('organic_matter_g_per_kg')) if soil_info.get('organic_matter_g_per_kg') is not None else None
    except Exception:
        om = None
    mineralization_val = compute_mineralization(om or 0.0, mean_temp_assumed)
    total_n = safe_float(soil_info.get('total_n_g_per_kg'), 0.0) or 0.0
    soil_total_n_kg_ha = float(total_n) * (soil_mass_kg_per_ha / 1000.0)
    soil_n_supply_estimate = round(max(0.0, min(80.0, soil_total_n_kg_ha * 0.005 + float(mineralization_val or 0.0))), 1)
    soil_n_supply_source = 'total_n_background'
    total_demand_n = float(N_base_kg_ha)
    adjusted_recommended_N = 0.0 if float(ty_val or 0) <= 0 else max(0.0, round(float(total_demand_n) - float(soil_n_supply_estimate or 0.0), 1))
    N_soil_adjusted_kg_ha = float(adjusted_recommended_N or 0.0)

    _loss_pct = float(stress_breakdown_final.get('stress_loss_percent') or 0.0)
    if _loss_pct < 5:
        stress_adjusted_recommended_N = float(adjusted_recommended_N)
        fert_adjust_msg = '无显著减产（<5%），保持原氮肥策略。'
    else:
        micro = min(0.35, max(0.05, 0.006 * _loss_pct))
        stress_adjusted_recommended_N = round(float(adjusted_recommended_N) * (1.0 - float(micro)), 1)
        fert_adjust_msg = f"检测到应激风险（预计减产{round(_loss_pct, 1)}%），建议减少氮肥施用量，下调总施氮约{round(micro * 100, 1)}%。"
    log_info(f"氮肥微调: {fert_adjust_msg}" if _loss_pct < 5 else f"氮肥微调（{ adjusted_recommended_N} -> {stress_adjusted_recommended_N} kg/ha）：{fert_adjust_msg}")

    N_applied_final_kg_ha = float(stress_adjusted_recommended_N if enable_dynamic_fertilizer else N_soil_adjusted_kg_ha)
    if float(ty_val or 0) <= 0:
        N_applied_final_kg_ha = 0.0
    N_applied_final_kg_ha = round(float(N_applied_final_kg_ha), 1)

    planting_method = plan_original_input.get('planting_method') or plan_original_input.get('plantingMethod') or plan_original_input.get('planting_method_code') or 'transplanting'
    planting_method_norm = str(planting_method).strip().lower()
    is_direct_seeding = ('direct' in planting_method_norm) or ('直播' in str(planting_method))
    if not phase_ratio_override:
        phase_ratio_override = {'基施': 0.15, '分蘖肥': 0.55, '穗肥': 0.30} if is_direct_seeding else dict(DEFAULT_PHASE_RATIO)

    nur = plan_original_input.get('nutrient_utilization_rates') if isinstance(plan_original_input.get('nutrient_utilization_rates'), dict) else {}
    n_nue = nur.get('N')
    p_nue = nur.get('P')
    k_nue = nur.get('K')
    if n_nue is None and isinstance(computed_core, dict):
        n_nue = deep_get(computed_core, ['nitrogen_usage_detail', 'NUE_used'], default=None)
    base_N_for_ratio = 0.0 if float(ty_val or 0) <= 0 else float(N_soil_adjusted_kg_ha or 0.0)

    fertilizer_plan = compute_fertilizer_plan(
        N_applied_final_kg_ha,
        base_N_for_ratio=base_N_for_ratio,
        npk_ratio=npk_ratio_override if isinstance(npk_ratio_override, dict) else None,
        phase_ratio=phase_ratio_override if isinstance(phase_ratio_override, dict) else None,
        decimals=DEFAULT_FERTILIZER_DECIMALS,
        n_utilization=n_nue,
        p_utilization=p_nue,
        k_utilization=k_nue,
        options=(
            {
                **options,
                "use_stage_efficiency_correction": bool(options.get("use_stage_efficiency_correction")),
            }
            if isinstance(options, dict)
            else None
        ),
    )
    try:
        log_info(f"肥料比例生效: N:P2O5:K2O={fertilizer_plan.get('N_P_K_比')}; phase={fertilizer_plan.get('比例')}")
    except Exception:
        pass

    if enable_diagnostics:
        diagnostics.setdefault('density_design', {'基本苗数_OPD': opd, '参考施氮量': N_base_kg_ha})

    P = float(yield_derivation_detail.get('有效穗数_株每平方米') or 60.0)
    G = float((normalized.get('cultivar') or {}).get('panicle_grain_number') or 120.0)
    F = max(0.0, min(1.0, float(yield_derivation_detail.get('估算结实率_组成法') or 0.9)))
    W = float((normalized.get('cultivar') or {}).get('gw') or 25.0)
    mu_panicles_wan = P * (2.0 / 30.0)

    agronomic_bundle = derive_agronomic_indicators(plan_original_input)
    agronomic_population = agronomic_bundle.get('群体指标') if isinstance(agronomic_bundle, dict) else {}
    agronomic_yield = agronomic_bundle.get('产量与构成') if isinstance(agronomic_bundle, dict) else {}
    agronomic_detail = agronomic_bundle.get('产量推导详情') if isinstance(agronomic_bundle, dict) else {}
    agronomic_meta = agronomic_bundle.get('meta') if isinstance(agronomic_bundle, dict) else {}
    agronomic_forward = derive_agronomic_forward_metrics(plan_original_input)
    authoritative_agronomic = agronomic_meta if isinstance(agronomic_meta, dict) and agronomic_meta else agronomic_forward
    if authoritative_agronomic:
        P = float(authoritative_agronomic.get('panicles_m2') or P)
        G = float(authoritative_agronomic.get('spikelets_per_panicle') or G)
        F = float(authoritative_agronomic.get('setting_rate') or F)
        W = float(authoritative_agronomic.get('gw_g') or W)
        y_components_kg_per_mu = float(authoritative_agronomic.get('realistic_yield_mu') or 0.0)
        predicted_yield_components_kg_per_mu = y_components_kg_per_mu
        predicted_yield_used_kg_per_mu = y_components_kg_per_mu
        mu_panicles_wan = float(authoritative_agronomic.get('panicles_wan_mu') or mu_panicles_wan)
        if adjusted_yield_components_kg_per_mu is None:
            adjusted_yield_components_kg_per_mu = y_components_kg_per_mu
    else:
        y_components_kg_per_mu = P * G * F * W * 0.0006666667

    if agronomic_detail:
        for k, v in agronomic_detail.items():
            yield_derivation_detail.setdefault(k, v)
    yield_derivation_detail.setdefault('有效穗数_株每平方米', float(P))
    yield_derivation_detail.setdefault('每穗粒数_粒每穗', float(G))
    yield_derivation_detail.setdefault('估算结实率_组成法', float(F))
    yield_derivation_detail.setdefault('千粒重_g', float(W))
    yield_derivation_detail.setdefault('千粒重_g每千粒', float(W))
    yield_derivation_detail.setdefault('环境应激因子', float(stress_breakdown_final.get('total_stress_factor') or 1.0))
    yield_derivation_detail.setdefault('应激调整后预测产量_kg每亩', float(adjusted_yield_components_kg_per_mu or predicted_yield_used_kg_per_mu or 0.0))
    yield_derivation_detail.setdefault('亩穗数_万每亩', float(mu_panicles_wan))

    fert_total = (fertilizer_plan or {}).get('总量') or {}
    fert_split = (fertilizer_plan or {}).get('阶段拆分') or {}
    fert_ratio = (fertilizer_plan or {}).get('比例') or {}

    # 区域上限约束后的最终施氮量：后续 summary / PDF / 环境排放都必须用这个值
    final_n_for_output_kg_ha = safe_float(
        (fert_total or {}).get("N"),
        safe_float(N_applied_final_kg_ha, 0.0) or 0.0,
    ) or 0.0
    final_n_for_output_kg_ha = round(float(final_n_for_output_kg_ha), 1)

    # 如果触发了江苏/上海区域上限，把说明补进施肥调整建议
    regional_notes = deep_get(fertilizer_plan, ["区域施肥约束", "notes"], default=[])
    if isinstance(regional_notes, list) and regional_notes:
        note_text = "；".join(str(x) for x in regional_notes if x)
        if note_text:
            fert_adjust_msg = (
                f"{fert_adjust_msg}\n{note_text}\n"
                f"区域约束后最终施N：{final_n_for_output_kg_ha} kg/ha"
            ).strip()

    fert_npk_ratio_str = (fertilizer_plan or {}).get('N_P_K_比')
    fertilizer_table = {
        '施用量_N_kg每公顷': float(fert_total.get('N') or 0.0),
        '施用量_P2O5_kg每公顷': float(fert_total.get('P2O5') or 0.0),
        '施用量_K2O_kg每公顷': float(fert_total.get('K2O') or 0.0),
        '施用量_P205_kg每公顷': float(fert_total.get('P2O5') or 0.0),
        '施用量_K20_kg每公顷': float(fert_total.get('K2O') or 0.0),
        '阶段拆分': fert_split,
        '施肥比例': fert_ratio,
        'N_P_K_总量比': fert_npk_ratio_str,
        'totals_kg_mu': {
            'N': (kg_ha_to_kg_mu(fert_total.get('N')) if kg_ha_to_kg_mu(fert_total.get('N')) is not None else 0.0),
            'P2O5': (kg_ha_to_kg_mu(fert_total.get('P2O5')) if kg_ha_to_kg_mu(fert_total.get('P2O5')) is not None else 0.0),
            'K2O': (kg_ha_to_kg_mu(fert_total.get('K2O')) if kg_ha_to_kg_mu(fert_total.get('K2O')) is not None else 0.0),
        },
        'phase_split_kg_mu': {
            nutr: {
                stage: (kg_ha_to_kg_mu(val) if kg_ha_to_kg_mu(val) is not None else 0.0)
                for stage, val in by_stage.items()
            }
            for nutr, by_stage in (fert_split or {}).items()
            if isinstance(by_stage, dict)
        },
    }

    output_base = _collect_output_base_fields(raw_input, soil_info if isinstance(soil_info, dict) else {}, soil_test if isinstance(soil_test, dict) else {})
    lat = output_base['lat']
    lon = output_base['lon']
    loc = output_base['loc']
    soil_test_out = output_base['soil_test_out']

    summary = _build_summary_block(
        raw_input=raw_input,
        ty_val=ty_val,
        predicted_yield_components_kg_per_mu=predicted_yield_components_kg_per_mu,
        predicted_yield_used_kg_per_mu=predicted_yield_used_kg_per_mu,
        mu_panicles_wan=mu_panicles_wan,
        opd=opd,
        agronomic_population=agronomic_population,
        authoritative_agronomic=authoritative_agronomic if isinstance(authoritative_agronomic, dict) else {},
        fert_total=fert_total if isinstance(fert_total, dict) else {},
        N_applied_final_kg_ha=final_n_for_output_kg_ha,
        soil_n_supply_estimate=soil_n_supply_estimate,
        soil_n_supply_source=soil_n_supply_source,
        N_soil_adjusted_kg_ha=N_soil_adjusted_kg_ha,
        stress_adjusted_recommended_N=stress_adjusted_recommended_N,
        mean_temp_assumed=mean_temp_assumed,
        weather_info=weather_info if isinstance(weather_info, dict) else {},
        humidity_assumed=humidity_assumed,
        mineralization_val=mineralization_val,
        stage_summary_list=stage_summary_list,
        cumulative_gdd_all=cumulative_gdd_all,
        fert_npk_ratio_str=fert_npk_ratio_str,
        fert_ratio=fert_ratio if isinstance(fert_ratio, dict) else {},
        _water_mm=_water_mm,
        total_rain=total_rain,
        options=options if isinstance(options, dict) else {},
    )

    if sr_kg_per_mu is not None:
        summary['适宜播种量_公斤每亩'] = round(float(sr_kg_per_mu), 3)
        summary['播田播种量_公斤每亩'] = round(float(sr_kg_per_mu), 3)
    if sr_kg_per_ha is not None:
        summary['适宜播种量_公斤每公顷'] = round(float(sr_kg_per_ha), 3)
        summary['播田播种量_公斤每公顷'] = round(float(sr_kg_per_ha), 3)
    sp_val = safe_float(normalized.get('seedPurity'))
    gr_val = safe_float(normalized.get('germinationRate'))
    er_val = safe_float(normalized.get('emergenceRate'))
    if sp_val is not None:
        summary['种子纯净度_SP'] = round(float(sp_val), 4)
    if gr_val is not None:
        summary['发芽率_GR'] = round(float(gr_val), 4)
    if er_val is not None:
        summary['出苗率_ER'] = round(float(er_val), 4)

    recommendations, diagnostics_out, environment_metrics_out = _build_recommendations_and_diagnostics(
        fertilizer_plan=fertilizer_plan,
        fert_ratio=fert_ratio if isinstance(fert_ratio, dict) else {},
        fert_total=fert_total if isinstance(fert_total, dict) else {},
        stress_breakdown_final=stress_breakdown_final,
        N_base_kg_ha=N_base_kg_ha,
        soil_n_supply_estimate=soil_n_supply_estimate,
        N_soil_adjusted_kg_ha=N_soil_adjusted_kg_ha,
        stress_adjusted_recommended_N=stress_adjusted_recommended_N,
        N_applied_final_kg_ha=final_n_for_output_kg_ha,
        fert_adjust_msg=fert_adjust_msg,
        total_rain=total_rain,
        _water_mm=_water_mm,
        predicted_yield_used_kg_per_mu=predicted_yield_used_kg_per_mu,
        predicted_yield_components_kg_per_mu=predicted_yield_components_kg_per_mu,
        ty_val=ty_val,
        diagnostics=diagnostics,
        weather_info=weather_info if isinstance(weather_info, dict) else {},
        soil_n_supply_source=soil_n_supply_source,
        adjusted_yield_components_kg_per_mu=adjusted_yield_components_kg_per_mu,
        y_components_kg_per_mu=y_components_kg_per_mu,
        authoritative_agronomic=authoritative_agronomic if isinstance(authoritative_agronomic, dict) else {},
        optimization_block=optimization_block,
    )

    def _placeholder_info(blob: Any) -> dict[str, Any]:
        src = ''
        try:
            if isinstance(blob, dict):
                src = str(blob.get('source') or '')
        except Exception:
            src = ''
        src_l = src.lower()
        return {
            'used_placeholder': ('placeholder' in src_l) or ('dev-generated' in src_l),
            'source': src or None,
        }

    recommendations.setdefault('external_data_placeholders', {}).update({
        'weather': _placeholder_info(weather_info if isinstance(weather_info, dict) else {}),
        'soil': _placeholder_info(soil_info if isinstance(soil_info, dict) else {}),
    })

    tables['肥料施用'] = fertilizer_table
    tables['产量与构成'] = dict(agronomic_yield) if isinstance(agronomic_yield, dict) else {}
    tables['群体指标'] = dict(agronomic_population) if isinstance(agronomic_population, dict) else {}
    tables['群体特征'] = dict(agronomic_population) if isinstance(agronomic_population, dict) else {}
    tables.setdefault('产量推导详情', {}).update(yield_derivation_detail if isinstance(yield_derivation_detail, dict) else {})
    tables['生育进程'] = stage_details if isinstance(stage_details, dict) else {}
    tables['基准信息'] = {
        'location': loc,
        'latitude': lat,
        'longitude': lon,
        '前茬收获期': output_base.get('prev_harvest_period'),
        '前茬作物': output_base.get('prev_crop'),
        '土壤类型': output_base.get('soil_type_val'),
        '有机质含量_g_per_kg': output_base.get('organic_matter_val'),
        '全氮含量_g_per_kg': output_base.get('total_n_val'),
    }
    tables['土壤检测'] = soil_test_out if isinstance(soil_test_out, dict) else {}
    tables['播种信息'] = {
        '品种名称': raw_input.get('plantingVariety') or raw_input.get('varietyName') or raw_input.get('variety'),
        '播种期': raw_input.get('actualSowingDate') or raw_input.get('sowingDate'),
        '种植方式': raw_input.get('plantingMethod') or raw_input.get('plantingSystem'),
        '育秧方式': raw_input.get('breedingMethod'),
        '移栽叶龄': raw_input.get('transplantLeafAge'),
        '播种深度(cm)': raw_input.get('sowingDepth'),
        '播田播种量_公斤每亩': round(float(sr_kg_per_mu), 3) if sr_kg_per_mu is not None else None,
        '播田播种量_公斤每公顷': round(float(sr_kg_per_ha), 3) if sr_kg_per_ha is not None else None,
    }
    tables['气象数据'] = {
        'digest': {
            'rain_total_mm': float(total_rain) if total_rain is not None else None,
            'avg_temp_C': float(mean_temp_assumed) if mean_temp_assumed is not None else None,
            'provider': deep_get(weather_info, ['digest', 'provider'], default=weather_info.get('provider') if isinstance(weather_info, dict) else None),
        },
        'daily_count': len(weather_info.get('daily') or []) if isinstance(weather_info, dict) else 0,
    }
    tables['水分管理'] = {
        'growth_stage_water': water_growth_stage if isinstance(water_growth_stage, dict) else {'total_irrigation_mm': (float(_water_mm) if _water_mm is not None else None)},
        'daily': water_daily_rows if isinstance(water_daily_rows, list) else [],
        'mode': 'daily_computed' if isinstance(water_management_calc, dict) and water_management_calc.get('daily') else 'stage_summary',
    }
    tables.setdefault('扩展计算', {}).update({
        '土壤氮素矿化量_TTMN_kg每公顷': safe_float(mineralization_val, 0.0) or 0.0,
        '土壤氮素矿化速率_占位': 0.0,
    })

    plan_out = {
        'summary': summary,
        'tables': tables,
        'recommendations': recommendations,
        'diagnostics': diagnostics_out,
        'logs': logs,
        'original_input': plan_original_input,
        'computed_core': computed_core if isinstance(computed_core, dict) else (computed_core or {}),
        'computed': {**computed_out},
        'environment_metrics': environment_metrics_out,
    }
    plan_out['weather'] = {}
    if isinstance(weather_info, dict):
        plan_out['weather']['daily'] = weather_info.get('daily')
        if isinstance(weather_info.get('digest'), dict):
            plan_out['weather']['digest'] = weather_info['digest']

    _populate_frontend_report_v2(
        computed_out=computed_out,
        summary=summary,
        tables=tables,
        fertilizer_plan=fertilizer_plan,
        fert_strategy=recommendations.get('fertilizer_strategy') or {},
        weather_info=weather_info if isinstance(weather_info, dict) else {},
        raw_input=raw_input,
        loc=loc,
        lat=lat,
        lon=lon,
        ty_val=ty_val,
        total_days=total_days,
    )
    _apply_final_agronomic_output_rules(plan_out)
    _finalize_plan_postprocessing(
        plan_out=plan_out,
        computed_out=computed_out,
        agronomic_yield=agronomic_yield if isinstance(agronomic_yield, dict) else {},
        predicted_yield_components_kg_per_mu=predicted_yield_components_kg_per_mu,
        predicted_yield_used_kg_per_mu=predicted_yield_used_kg_per_mu,
        ty_val=ty_val,
        adjusted_yield_components_kg_per_mu=adjusted_yield_components_kg_per_mu,
        stress_breakdown_final=stress_breakdown_final,
        plan_original_input=plan_original_input,
    )

    return plan_out

