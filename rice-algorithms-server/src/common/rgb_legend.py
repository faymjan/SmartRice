"""RGB 图例适配：metadata / result_snapshot → LegendStyleSpec（主处方 + 专题多层）。"""
from __future__ import annotations

from typing import Any

from model.geoserver_params import LegendStyleSpec, LegendZone

# 设计稿 agri_vibrant 三档色（见 design-docs/rgb/rgb_legend_adapter字段映射表.md §4.1）
DEFAULT_ZONE_COLORS = ("#38A800", "#FFFF00", "#FF0000")
DEFAULT_ZONE_COLORS_5 = ("#38A800", "#8BD100", "#FFFF00", "#FF8000", "#FF0000")
DEFAULT_ZONE_NAMES = ("low", "normal", "high", "very_high", "extreme")
DEFAULT_ZONE_LABELS = ("等级1", "等级2", "等级3", "等级4", "等级5")
DEFAULT_DOSE_UNIT = "kg/ha"

# 对齐 thematic.py 中 matplotlib cmap 的采样色（连续 WMS ramp）
CMAP_STOPS: dict[str, tuple[str, ...]] = {
    "YlGn": (
        "#ffffe5",
        "#f7fcb9",
        "#d9f0a3",
        "#addd8e",
        "#78c679",
        "#41ab5d",
        "#238443",
        "#005a32",
    ),
    "YlOrBr": (
        "#ffffe5",
        "#fff7bc",
        "#fee391",
        "#fec44f",
        "#fe9929",
        "#ec7014",
        "#cc4c02",
        "#8c2d04",
    ),
    "PuBuGn": (
        "#fff7fb",
        "#ece2f0",
        "#d0d1e6",
        "#a6bddb",
        "#67a9cf",
        "#3690c0",
        "#02818a",
        "#016450",
    ),
    "RdYlGn_r": (
        "#1a9850",
        "#91cf60",
        "#d9ef8b",
        "#ffffbf",
        "#fee08b",
        "#fc8d59",
        "#d73027",
    ),
    "tab10": (
        "#1f77b4",
        "#ff7f0e",
        "#2ca02c",
        "#d62728",
        "#9467bd",
        "#8c564b",
        "#e377c2",
        "#7f7f7f",
        "#bcbd22",
        "#17becf",
    ),
}


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _format_zone_label(idx: int, rate: float | None = None, unit: str = DEFAULT_DOSE_UNIT) -> str:
    base = DEFAULT_ZONE_LABELS[idx] if idx < len(DEFAULT_ZONE_LABELS) else f"等级{idx + 1}"
    if rate is None:
        return base
    return f"{base} · {rate:.1f} {unit or DEFAULT_DOSE_UNIT}"


def _palette_for_levels(n: int) -> tuple[str, ...]:
    if n >= 5:
        return DEFAULT_ZONE_COLORS_5
    if n >= 4:
        return ("#38A800", "#8BD100", "#FF8000", "#FF0000")
    return DEFAULT_ZONE_COLORS


def _zones_from_config(cfg: dict[str, Any]) -> list[LegendZone]:
    zones_raw = cfg.get("zones") if isinstance(cfg.get("zones"), list) else []
    unit = str(cfg.get("unit") or DEFAULT_DOSE_UNIT)
    zones: list[LegendZone] = []
    for idx, item in enumerate(zones_raw):
        if not isinstance(item, dict):
            continue
        rate = item.get("rate")
        rate_f = _as_float(rate) if rate is not None else None
        raw_label = item.get("label") or item.get("name")
        if rate_f is not None and (not raw_label or str(raw_label).startswith("等级")):
            label = _format_zone_label(idx, rate_f, unit)
        else:
            label = str(raw_label or _format_zone_label(idx, rate_f, unit))
        zones.append(
            LegendZone(
                id=int(item.get("id") or (idx + 1)),
                name=str(
                    item.get("name")
                    or (DEFAULT_ZONE_NAMES[idx] if idx < len(DEFAULT_ZONE_NAMES) else f"zone_{idx + 1}")
                ),
                label=label,
                color=str(item.get("color") or DEFAULT_ZONE_COLORS[idx % len(DEFAULT_ZONE_COLORS)]),
            )
        )
    if zones:
        return zones

    levels = int(cfg.get("levels") or 3)
    rates = cfg.get("level_rates") if isinstance(cfg.get("level_rates"), list) else []
    palette = _palette_for_levels(levels)
    for idx in range(max(1, levels)):
        rate_f = _as_float(rates[idx]) if idx < len(rates) else None
        zones.append(
            LegendZone(
                id=idx + 1,
                name=DEFAULT_ZONE_NAMES[idx] if idx < len(DEFAULT_ZONE_NAMES) else f"zone_{idx + 1}",
                label=_format_zone_label(idx, rate_f, unit),
                color=palette[idx % len(palette)],
            )
        )
    return zones


def _stats_from_run(run_row: dict[str, Any]) -> dict[str, Any]:
    snap = run_row.get("result_snapshot") or {}
    if not isinstance(snap, dict):
        return {}
    if isinstance(snap.get("stats"), dict):
        return snap["stats"]
    return snap


def _index_stat_block(stats: dict[str, Any], key: str) -> dict[str, Any]:
    index_stats = stats.get("index_stats") if isinstance(stats.get("index_stats"), dict) else {}
    block = index_stats.get(key) if isinstance(index_stats, dict) else None
    return block if isinstance(block, dict) else {}


def _ramp_palette(cmap_name: str, *, stops: int = 8) -> list[str]:
    palette = CMAP_STOPS.get(cmap_name) or CMAP_STOPS["YlGn"]
    n = max(2, min(stops, len(palette)))
    step = max(1, (len(palette) - 1) // (n - 1))
    picked = [palette[min(i * step, len(palette) - 1)] for i in range(n)]
    if picked[-1] != palette[-1]:
        picked[-1] = palette[-1]
    return picked


def _adaptive_decimals(vmin: float, vmax: float, *, stops: int = 8) -> int:
    """按量程选择小数位，避免窄范围被固定 .2f 挤成相同文案。"""
    span = abs(float(vmax) - float(vmin))
    if span <= 0:
        return 2
    # 相邻色带间隔约 span/(stops-1)；至少保证间隔在展示精度上可区分
    step = span / max(1, stops - 1)
    if step >= 10:
        return 0
    if step >= 1:
        return 1
    if step >= 0.1:
        return 2
    if step >= 0.01:
        return 3
    if step >= 0.001:
        return 4
    return 5


def _format_quantity(value: float, decimals: int, unit: str = "") -> str:
    q = f"{value:.{decimals}f}"
    u = str(unit or "").strip()
    return f"{q} {u}".strip() if u else q


def _legend_style_continuous(
    *,
    publish_id: str | int,
    style_prefix: str,
    cmap_name: str,
    vmin: float,
    vmax: float,
    unit: str = "",
) -> LegendStyleSpec:
    """连续色带：始终标注数值（禁止「档N」）；窄量程用自适应精度 + 区间文案。"""
    if not (vmax > vmin):
        vmax = vmin + 1.0
    colors = _ramp_palette(cmap_name)
    n = len(colors)
    decimals = _adaptive_decimals(vmin, vmax, stops=n)
    span = vmax - vmin
    labeled: list[LegendZone] = []
    for i, color in enumerate(colors):
        lo = vmin + span * (i / (n - 1) if n > 1 else 0.0)
        if i + 1 < n:
            hi = vmin + span * ((i + 1) / (n - 1))
            # 窄量程用区间，避免相邻色块显示成相同单点
            if decimals >= 3 or abs(hi - lo) < 10 ** (-(decimals - 1)):
                label = (
                    f"{_format_quantity(lo, decimals)}-{_format_quantity(hi, decimals, unit)}"
                )
            else:
                label = _format_quantity(lo, decimals, unit)
        else:
            label = _format_quantity(vmax, decimals, unit)
        labeled.append(
            LegendZone(id=i + 1, name=f"stop_{i + 1}", color=color, label=label)
        )
    return LegendStyleSpec(
        kind="continuous_ramp",
        style_name=f"{style_prefix}_{publish_id}",
        zones=tuple(labeled),
        thresholds={"vmin": float(vmin), "vmax": float(vmax)},
        nodata=-9999.0,
        base_product_kg_mu=None,
    )


def build_legend_config_from_stats(stats: dict[str, Any]) -> dict[str, Any]:
    """从算法 result.stats / metadata.stats 组装可持久化的 legend_config。"""
    if not isinstance(stats, dict):
        return {}

    rates = stats.get("level_rates")
    legend = stats.get("legend") if isinstance(stats.get("legend"), dict) else {}
    plan = stats.get("fertilizer_plan") if isinstance(stats.get("fertilizer_plan"), dict) else {}

    unit = str(legend.get("unit") or DEFAULT_DOSE_UNIT)
    zones_cfg: list[dict[str, Any]] = []
    if plan:
        palette = _palette_for_levels(len(plan))
        for idx, (_key, zone) in enumerate(sorted(plan.items())):
            if not isinstance(zone, dict):
                continue
            rate_f = _as_float(zone.get("amount"))
            zones_cfg.append(
                {
                    "id": idx + 1,
                    "name": DEFAULT_ZONE_NAMES[idx] if idx < len(DEFAULT_ZONE_NAMES) else f"zone_{idx + 1}",
                    "label": _format_zone_label(idx, rate_f, unit),
                    "color": palette[idx % len(palette)],
                    "rate": rate_f,
                    "unit": unit,
                    "percent": zone.get("percent"),
                }
            )

    if not zones_cfg and isinstance(rates, list) and rates:
        palette = _palette_for_levels(len(rates))
        for idx, rate in enumerate(rates):
            rate_f = _as_float(rate)
            zones_cfg.append(
                {
                    "id": idx + 1,
                    "name": DEFAULT_ZONE_NAMES[idx] if idx < len(DEFAULT_ZONE_NAMES) else f"zone_{idx + 1}",
                    "label": _format_zone_label(idx, rate_f, unit),
                    "color": palette[idx % len(palette)],
                    "rate": rate_f,
                    "unit": unit,
                }
            )

    if not isinstance(rates, list) or len(rates) < 2:
        pmin = _as_float(stats.get("prescription_min"))
        pmax = _as_float(stats.get("prescription_max"), pmin)
        if pmax <= pmin:
            return {}
        span = pmax - pmin
        low_max = pmin + span / 3.0
        normal_max = pmin + 2.0 * span / 3.0
        return {
            "kind": "dose_threshold",
            "unit": "kg/ha",
            "fertilizer_type": stats.get("fertilizer_type"),
            "thresholds": {"low_max": low_max, "normal_max": normal_max},
            "zones": zones_cfg
            or [
                {"id": 1, "name": "low", "label": "等级1", "color": DEFAULT_ZONE_COLORS[0]},
                {"id": 2, "name": "normal", "label": "等级2", "color": DEFAULT_ZONE_COLORS[1]},
                {"id": 3, "name": "high", "label": "等级3", "color": DEFAULT_ZONE_COLORS[2]},
            ],
            "source": "prescription_min_max",
            "cmap_name": legend.get("cmap_name") or "agri_vibrant",
            "nodata": -9999.0,
        }

    low_max = _as_float(rates[1])
    normal_max = _as_float(rates[2] if len(rates) > 2 else stats.get("prescription_max"), low_max)
    return {
        "kind": "dose_threshold",
        "unit": "kg/ha",
        "fertilizer_type": stats.get("fertilizer_type"),
        "level_rates": [_as_float(r) for r in rates],
        "levels": int(stats.get("levels") or len(rates)),
        "thresholds": {"low_max": low_max, "normal_max": normal_max},
        "zones": zones_cfg,
        "source": "metadata.stats.legend",
        "cmap_name": legend.get("cmap_name") or "agri_vibrant",
        "nodata": -9999.0,
    }


def resolve_legend_config_from_run(run_row: dict[str, Any]) -> dict[str, Any]:
    snap = run_row.get("result_snapshot") or {}
    if not isinstance(snap, dict):
        snap = {}
    cfg = snap.get("legend_config")
    if isinstance(cfg, dict) and cfg.get("kind"):
        return cfg
    stats = snap.get("stats") if isinstance(snap.get("stats"), dict) else snap
    return build_legend_config_from_stats(stats if isinstance(stats, dict) else {})


def legend_style_spec_for_prescription_map(
    run_row: dict[str, Any],
    *,
    publish_id: str | int,
) -> LegendStyleSpec:
    cfg = resolve_legend_config_from_run(run_row)
    rates = cfg.get("level_rates") if isinstance(cfg.get("level_rates"), list) else []
    thresholds = cfg.get("thresholds") if isinstance(cfg.get("thresholds"), dict) else {}
    low_max = _as_float(rates[1] if len(rates) > 1 else thresholds.get("low_max"), 0.0)
    normal_max = _as_float(
        rates[2] if len(rates) > 2 else thresholds.get("normal_max"),
        low_max,
    )
    return LegendStyleSpec(
        kind="dose_threshold",
        style_name=f"rgb_rx_style_{publish_id}",
        zones=tuple(_zones_from_config(cfg)),
        thresholds={"low_max": low_max, "normal_max": normal_max},
        nodata=-9999.0,
        base_product_kg_mu=None,
    )


def legend_style_spec_for_nitrogen_requirement(
    run_row: dict[str, Any],
    *,
    publish_id: str | int,
) -> LegendStyleSpec:
    stats = _stats_from_run(run_row)
    vmin = _as_float(stats.get("min_n"), _as_float(stats.get("nr_min")))
    vmax = _as_float(stats.get("max_n"), _as_float(stats.get("nr_max"), vmin + 1.0))
    if vmax <= vmin:
        mean_n = _as_float(stats.get("mean_n"), 100.0)
        vmin, vmax = mean_n * 0.7, mean_n * 1.3
    return _legend_style_continuous(
        publish_id=publish_id,
        style_prefix="rgb_nr_style",
        cmap_name="RdYlGn_r",
        vmin=vmin,
        vmax=vmax,
        unit="kg N/ha",
    )


def legend_style_spec_for_thematic_agb(
    run_row: dict[str, Any],
    *,
    publish_id: str | int,
) -> LegendStyleSpec:
    block = _index_stat_block(_stats_from_run(run_row), "agb")
    vmin = _as_float(block.get("min"), 0.0)
    vmax = _as_float(block.get("max"), vmin + 1.0)
    return _legend_style_continuous(
        publish_id=publish_id,
        style_prefix="rgb_agb_style",
        cmap_name="YlGn",
        vmin=vmin,
        vmax=vmax,
        unit="kg/ha",
    )


def legend_style_spec_for_thematic_pnc(
    run_row: dict[str, Any],
    *,
    publish_id: str | int,
) -> LegendStyleSpec:
    block = _index_stat_block(_stats_from_run(run_row), "pnc")
    vmin = _as_float(block.get("min"), 0.0)
    vmax = _as_float(block.get("max"), vmin + 1.0)
    return _legend_style_continuous(
        publish_id=publish_id,
        style_prefix="rgb_pnc_style",
        cmap_name="YlOrBr",
        vmin=vmin,
        vmax=vmax,
        unit="%",
    )


def legend_style_spec_for_thematic_nni(
    run_row: dict[str, Any],
    *,
    publish_id: str | int,
) -> LegendStyleSpec:
    block = _index_stat_block(_stats_from_run(run_row), "nni")
    vmin = _as_float(block.get("min"), 0.0)
    vmax = _as_float(block.get("max"), vmin + 1.0)
    return _legend_style_continuous(
        publish_id=publish_id,
        style_prefix="rgb_nni_style",
        cmap_name="PuBuGn",
        vmin=vmin,
        vmax=vmax,
        unit="NNI",
    )


def _cluster_zone_entries(stats: dict[str, Any]) -> list[dict[str, Any]]:
    """从 fertilizer_plan / level_rates 组装聚类分区业务文案（与处方分级对齐）。"""
    unit = DEFAULT_DOSE_UNIT
    plan = stats.get("fertilizer_plan") if isinstance(stats.get("fertilizer_plan"), dict) else {}
    rates = stats.get("level_rates") if isinstance(stats.get("level_rates"), list) else []
    percents = stats.get("level_percent") if isinstance(stats.get("level_percent"), dict) else {}
    entries: list[dict[str, Any]] = []

    if plan:
        for idx, (_key, zone) in enumerate(sorted(plan.items())):
            if not isinstance(zone, dict):
                continue
            rate_f = _as_float(zone.get("amount"))
            pct = zone.get("percent")
            if pct is None and percents:
                pct = percents.get(str(idx)) or percents.get(idx)
            label = f"分区{idx + 1} · {rate_f:.1f} {unit}"
            if pct is not None:
                try:
                    label = f"{label}（{float(pct):.1f}%）"
                except (TypeError, ValueError):
                    pass
            entries.append(
                {
                    "id": idx,
                    "name": f"cluster_{idx}",
                    "label": label,
                    "rate": rate_f,
                    "unit": unit,
                    "percent": _as_float(pct) if pct is not None else None,
                }
            )
        if entries:
            return entries

    levels = int(stats.get("levels") or (len(rates) if rates else 3))
    levels = max(2, min(levels, 10))
    for idx in range(levels):
        rate_f = _as_float(rates[idx]) if idx < len(rates) else None
        pct = percents.get(str(idx)) if percents else None
        if pct is None and percents:
            pct = percents.get(idx)
        if rate_f is not None:
            label = f"分区{idx + 1} · {rate_f:.1f} {unit}"
        else:
            label = f"分区{idx + 1}"
        if pct is not None:
            try:
                label = f"{label}（{float(pct):.1f}%）"
            except (TypeError, ValueError):
                pass
        entries.append(
            {
                "id": idx,
                "name": f"cluster_{idx}",
                "label": label,
                "rate": rate_f,
                "unit": unit if rate_f is not None else None,
                "percent": _as_float(pct) if pct is not None else None,
            }
        )
    return entries


def legend_style_spec_for_thematic_cluster(
    run_row: dict[str, Any],
    *,
    publish_id: str | int,
) -> LegendStyleSpec:
    stats = _stats_from_run(run_row)
    entries = _cluster_zone_entries(stats)
    if not entries:
        levels = max(2, min(int(stats.get("levels") or 3), 10))
        entries = [
            {"id": i, "name": f"cluster_{i}", "label": f"分区{i + 1}"} for i in range(levels)
        ]
    palette = CMAP_STOPS["tab10"]
    zones = [
        LegendZone(
            id=int(item["id"]),
            name=str(item["name"]),
            label=str(item["label"]),
            color=palette[int(item["id"]) % len(palette)],
        )
        for item in entries
    ]
    return LegendStyleSpec(
        kind="zone_id",
        style_name=f"rgb_cluster_style_{publish_id}",
        zones=tuple(zones),
        thresholds=None,
        nodata=-9999.0,
        base_product_kg_mu=None,
    )


def legend_style_spec_for_layer_kind(
    layer_kind: str,
    run_row: dict[str, Any],
    *,
    publish_id: str | int,
) -> LegendStyleSpec:
    kind = str(layer_kind or "").strip()
    if kind == "nitrogen_requirement":
        return legend_style_spec_for_nitrogen_requirement(run_row, publish_id=publish_id)
    if kind == "thematic_agb":
        return legend_style_spec_for_thematic_agb(run_row, publish_id=publish_id)
    if kind == "thematic_pnc":
        return legend_style_spec_for_thematic_pnc(run_row, publish_id=publish_id)
    if kind == "thematic_nni":
        return legend_style_spec_for_thematic_nni(run_row, publish_id=publish_id)
    if kind == "thematic_cluster":
        return legend_style_spec_for_thematic_cluster(run_row, publish_id=publish_id)
    return legend_style_spec_for_prescription_map(run_row, publish_id=publish_id)
