"""UAV 图例配置纯函数（common；dao/service 可共用，无分层逆向依赖）。"""
from __future__ import annotations

from typing import Any

from model.geoserver_params import LegendStyleSpec, LegendZone

# Presentation-only ordered blue → cyan → amber ramp. Rate thresholds and
# Canonical prescription values are unchanged; the WMS style and UI snapshot
# must use these same colors so the legend never misrepresents the raster.
DEFAULT_ZONE_COLORS = ('#2d2a7f', '#36c2c4', '#de6a29')
DEFAULT_ZONE_COLORS_4 = ('#2d2a7f', '#3a6bbf', '#f3c64e', '#de6a29')
DEFAULT_ZONE_COLORS_5 = ('#2d2a7f', '#3a6bbf', '#36c2c4', '#f3c64e', '#de6a29')
PRESENTATION_PALETTE = 'BlueCyanAmber_v1'
DEFAULT_ZONE_NAMES = ('low', 'normal', 'high')
DEFAULT_ZONE_LABELS = ('等级1', '等级2', '等级3')


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _zones_from_config(cfg: dict[str, Any]) -> list[LegendZone]:
    zones_raw = cfg.get('zones') if isinstance(cfg.get('zones'), list) else []
    zones: list[LegendZone] = []
    fallback_palette = DEFAULT_ZONE_COLORS_5 if len(zones_raw) >= 5 else DEFAULT_ZONE_COLORS_4 if len(zones_raw) == 4 else DEFAULT_ZONE_COLORS
    for idx, item in enumerate(zones_raw):
        if not isinstance(item, dict):
            continue
        zones.append(
            LegendZone(
                id=int(item.get('id') or (idx + 1)),
                name=str(
                    item.get('name')
                    or (DEFAULT_ZONE_NAMES[idx] if idx < len(DEFAULT_ZONE_NAMES) else f'zone_{idx + 1}')
                ),
                label=str(item.get('label') or item.get('name') or f'等级{idx + 1}'),
                color=str(item.get('color') or fallback_palette[idx % len(fallback_palette)]),
            )
        )
    if zones:
        return zones

    levels = int(cfg.get('levels') or 3)
    palette = DEFAULT_ZONE_COLORS_5 if levels >= 5 else DEFAULT_ZONE_COLORS_4 if levels == 4 else DEFAULT_ZONE_COLORS
    for idx in range(max(1, levels)):
        zones.append(
            LegendZone(
                id=idx + 1,
                name=DEFAULT_ZONE_NAMES[idx] if idx < len(DEFAULT_ZONE_NAMES) else f'zone_{idx + 1}',
                label=DEFAULT_ZONE_LABELS[idx] if idx < len(DEFAULT_ZONE_LABELS) else f'等级{idx + 1}',
                color=palette[idx % len(palette)],
            )
        )
    return zones


def build_legend_config_from_result_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    # Canonical's UI/machine level_rates are kg/mu; the published primary
    # raster is kg product/ha. Prefer its explicit authoritative rate array.
    dose = snapshot.get('dose_control') or {}
    actual = dose.get('actual_execution') or {}
    internal_rates = actual.get('level_rates_kg_ha')
    if isinstance(internal_rates, list) and internal_rates:
        snapshot = {**snapshot, 'level_rates': internal_rates,
                    'prescription_min': actual.get('min_kg_ha'),
                    'prescription_max': actual.get('max_kg_ha')}
    if bool(snapshot.get('skip_classification')):
        pmin = _as_float(snapshot.get('prescription_min'))
        pmax = _as_float(snapshot.get('prescription_max'), pmin)
        if pmax <= pmin:
            return {}
        span = pmax - pmin
        low_max = pmin + span / 3.0
        normal_max = pmin + 2.0 * span / 3.0
        zones_cfg = [
            {'id': 1, 'name': 'low', 'label': '低', 'color': DEFAULT_ZONE_COLORS[0]},
            {'id': 2, 'name': 'normal', 'label': '中', 'color': DEFAULT_ZONE_COLORS[1]},
            {'id': 3, 'name': 'high', 'label': '高', 'color': DEFAULT_ZONE_COLORS[2]},
        ]
        return {
            'kind': 'dose_threshold',
            'unit': 'kg/ha',
            'thresholds': {'low_max': low_max, 'normal_max': normal_max},
            'zones': zones_cfg,
            'source': 'prescription_min_max',
            'palette': PRESENTATION_PALETTE,
            'nodata': -9999.0,
        }

    rates = snapshot.get('level_rates')
    if not isinstance(rates, list) or len(rates) < 2:
        return {}

    low_max = _as_float(rates[1])
    normal_max = _as_float(rates[2] if len(rates) > 2 else snapshot.get('prescription_max'), low_max)
    zones_cfg = []
    palette = DEFAULT_ZONE_COLORS_5 if len(rates) >= 5 else DEFAULT_ZONE_COLORS_4 if len(rates) == 4 else DEFAULT_ZONE_COLORS
    for idx, rate in enumerate(rates):
        zones_cfg.append(
            {
                'id': idx + 1,
                'name': DEFAULT_ZONE_NAMES[idx] if idx < len(DEFAULT_ZONE_NAMES) else f'zone_{idx + 1}',
                'label': DEFAULT_ZONE_LABELS[idx] if idx < len(DEFAULT_ZONE_LABELS) else f'等级{idx + 1}',
                'color': palette[idx % len(palette)],
                'rate': _as_float(rate),
            }
        )

    return {
        'kind': 'dose_threshold',
        'unit': 'kg/ha',
        'fertilizer_type': snapshot.get('fertilizer_type'),
        'levels': snapshot.get('levels') or len(rates),
        'level_rates': [_as_float(v) for v in rates],
        'thresholds': {'low_max': low_max, 'normal_max': normal_max},
        'zones': zones_cfg,
        'source': 'metadata.level_rates',
        'palette': PRESENTATION_PALETTE,
        'nodata': -9999.0,
    }


def enrich_result_snapshot_legend_config(snapshot: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(snapshot)
    cfg = enriched.get('legend_config')
    if isinstance(cfg, dict) and cfg.get('kind'):
        return enriched
    built = build_legend_config_from_result_snapshot(enriched)
    if built:
        enriched['legend_config'] = built
    return enriched


def resolve_legend_config_from_run(run_row: dict[str, Any]) -> dict[str, Any]:
    snapshot = run_row.get('result_snapshot') or {}
    if not isinstance(snapshot, dict):
        snapshot = {}
    cfg = snapshot.get('legend_config')
    if isinstance(cfg, dict) and cfg.get('kind'):
        return cfg
    built = build_legend_config_from_result_snapshot(snapshot)
    if built:
        return built
    return {
        'kind': 'dose_threshold',
        'thresholds': {'low_max': 0.0, 'normal_max': 0.0},
        'zones': [
            {'id': 1, 'name': 'low', 'label': '等级1', 'color': DEFAULT_ZONE_COLORS[0]},
            {'id': 2, 'name': 'normal', 'label': '等级2', 'color': DEFAULT_ZONE_COLORS[1]},
            {'id': 3, 'name': 'high', 'label': '等级3', 'color': DEFAULT_ZONE_COLORS[2]},
        ],
        'palette': PRESENTATION_PALETTE,
        'nodata': -9999.0,
    }


def legend_style_spec_from_uav_legend(
    legend_config: dict[str, Any],
    *,
    style_name: str,
) -> LegendStyleSpec:
    cfg = legend_config if isinstance(legend_config, dict) else {}
    kind = str(cfg.get('kind') or 'dose_threshold').strip().lower()
    thresholds_raw = cfg.get('thresholds') if isinstance(cfg.get('thresholds'), dict) else {}
    rates = cfg.get('level_rates') if isinstance(cfg.get('level_rates'), list) else []

    low_max = _as_float(thresholds_raw.get('low_max'))
    normal_max = _as_float(thresholds_raw.get('normal_max'))
    if len(rates) > 1 and low_max == 0.0:
        low_max = _as_float(rates[1])
    if len(rates) > 2 and normal_max == 0.0:
        normal_max = _as_float(rates[2])
    if normal_max <= low_max and len(rates) > 2:
        normal_max = _as_float(rates[2])

    zones = tuple(_zones_from_config(cfg))
    thresholds = {'low_max': low_max, 'normal_max': normal_max}
    if len(rates) == len(zones) and len(rates) >= 2:
        # Presentation boundaries between existing Canonical rate levels;
        # this never changes the prescription raster or classification.
        thresholds.update({f'zone_{i}_max': (_as_float(rates[i]) + _as_float(rates[i + 1])) / 2
                           for i in range(len(rates) - 1)})
    return LegendStyleSpec(
        kind='zone_id' if kind == 'zone_id' else 'dose_threshold',
        style_name=style_name,
        zones=zones,
        thresholds=thresholds,
        nodata=-9999.0,
        base_product_kg_mu=None,
    )


def legend_style_spec_for_prescription_map(run_row: dict[str, Any], *, publish_id: str | int) -> LegendStyleSpec:
    cfg = resolve_legend_config_from_run(run_row)
    return legend_style_spec_from_uav_legend(
        cfg,
        style_name=f'uav_rx_style_{publish_id}',
    )
