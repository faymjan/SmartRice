"""卫星 busi 带量图例：从 response_data 拼 legend_config（单位展示 kg/ha）。"""
from __future__ import annotations

from typing import Any

from model.geoserver_params import LegendStyleSpec, LegendZone

KG_MU_TO_KG_HA = 15.0

_FALLBACK_ZONES: list[dict[str, Any]] = [
    {"id": 1, "name": "low", "label": "低", "color": "#2b83ba"},
    {"id": 2, "name": "normal", "label": "中", "color": "#abdda4"},
    {"id": 3, "name": "high", "label": "高", "color": "#d7191c"},
]


def _fmt(v: float, digits: int = 1) -> str:
    return f"{v:.{digits}f}"


def _has_dose_label(label: str) -> bool:
    low = label.lower()
    return "kg/ha" in low or "kg/mu" in low or "kg/亩" in label


def _mu_to_ha(v: float) -> float:
    return float(v) * KG_MU_TO_KG_HA


def _zone_rates_kg_mu(response_data: dict[str, Any]) -> dict[str, float]:
    out: dict[str, float] = {}
    layer = response_data.get("execution_layer")
    if not isinstance(layer, dict):
        return out
    rates = layer.get("zone_rates")
    if isinstance(rates, dict):
        for k, v in rates.items():
            try:
                if v is not None:
                    out[str(k)] = float(v)
            except (TypeError, ValueError):
                continue
    if out:
        return out
    summary = layer.get("summary") if isinstance(layer.get("summary"), dict) else {}
    zstats = summary.get("zone_stats") if isinstance(summary.get("zone_stats"), dict) else {}
    if not zstats and isinstance(response_data.get("statistics"), dict):
        zstats = response_data["statistics"].get("zone_stats") or {}
    if isinstance(zstats, dict):
        for k, node in zstats.items():
            if not isinstance(node, dict):
                continue
            raw = node.get("mean_rate_kg_mu")
            try:
                if raw is not None:
                    out[str(k)] = float(raw)
            except (TypeError, ValueError):
                continue
    return out


def build_satellite_dose_legend_config(response_data: dict[str, Any] | None) -> dict[str, Any]:
    """返回可转 LegendStyleSpec 的 legend_config。"""
    data = response_data if isinstance(response_data, dict) else {}
    base = data.get("legend_config") if isinstance(data.get("legend_config"), dict) else {}
    kind = str(
        base.get("kind")
        or ("zone_id" if str(data.get("mode") or "").lower() == "qualitative" else "dose_threshold")
    )
    zones_in = (
        base.get("zones")
        if isinstance(base.get("zones"), list) and base.get("zones")
        else list(_FALLBACK_ZONES)
    )
    thresholds = base.get("thresholds") if isinstance(base.get("thresholds"), dict) else {}
    rates_mu = _zone_rates_kg_mu(data)

    low_max_mu = thresholds.get("low_max")
    normal_max_mu = thresholds.get("normal_max")
    try:
        low_ha = _mu_to_ha(float(low_max_mu)) if low_max_mu is not None else None
    except (TypeError, ValueError):
        low_ha = None
    try:
        normal_ha = _mu_to_ha(float(normal_max_mu)) if normal_max_mu is not None else None
    except (TypeError, ValueError):
        normal_ha = None

    zones_out: list[dict[str, Any]] = []
    for idx, item in enumerate(zones_in):
        if not isinstance(item, dict):
            continue
        zid = int(item.get("id") or (idx + 1))
        name = str(item.get("name") or f"zone_{zid}")
        color = str(item.get("color") or "#95a5a6")
        base_label = str(item.get("label") or item.get("name") or f"等级{zid}")
        rate_ha: float | None = None
        key = str(zid)
        if key in rates_mu:
            rate_ha = _mu_to_ha(rates_mu[key])
        elif str(idx + 1) in rates_mu:
            rate_ha = _mu_to_ha(rates_mu[str(idx + 1)])

        label = base_label
        if rate_ha is not None and not _has_dose_label(label):
            label = f"{base_label} · {_fmt(rate_ha)} kg/ha"
        elif rate_ha is None and not _has_dose_label(label):
            if zid == 1 and low_ha is not None:
                label = f"{base_label} · ≤{_fmt(low_ha)} kg/ha"
            elif zid == 2 and low_ha is not None and normal_ha is not None:
                label = f"{base_label} · {_fmt(low_ha)}–{_fmt(normal_ha)} kg/ha"
            elif zid >= 3 and normal_ha is not None:
                label = f"{base_label} · ≥{_fmt(normal_ha)} kg/ha"

        node: dict[str, Any] = {
            "id": zid,
            "name": name,
            "label": label,
            "color": color,
            "unit": "kg/ha",
        }
        if rate_ha is not None:
            node["rate"] = round(rate_ha, 2)
        zones_out.append(node)

    if not zones_out:
        zones_out = [dict(z) for z in _FALLBACK_ZONES]

    try:
        low_max_out = float(low_max_mu) if low_max_mu is not None else 9.5
    except (TypeError, ValueError):
        low_max_out = 9.5
    try:
        normal_max_out = float(normal_max_mu) if normal_max_mu is not None else 14.5
    except (TypeError, ValueError):
        normal_max_out = 14.5

    out: dict[str, Any] = {
        "kind": kind,
        "zones": zones_out,
        "thresholds": {"low_max": low_max_out, "normal_max": normal_max_out},
    }
    base_mu = base.get("base_product_kg_mu")
    if base_mu is not None:
        try:
            out["base_product_kg_mu"] = float(base_mu)
        except (TypeError, ValueError):
            pass
    return out


def legend_style_spec_from_dose_config(
    legend_config: dict[str, Any],
    *,
    style_name: str,
) -> LegendStyleSpec:
    """轻量：不依赖 satellite_runs_service（避免单测拉起 geopandas）。"""
    cfg = legend_config if isinstance(legend_config, dict) else {}
    kind = str(cfg.get("kind") or "dose_threshold").strip().lower()
    thresholds_raw = cfg.get("thresholds") if isinstance(cfg.get("thresholds"), dict) else {}
    zones_raw = cfg.get("zones") if isinstance(cfg.get("zones"), list) else _FALLBACK_ZONES

    zones: list[LegendZone] = []
    for idx, item in enumerate(zones_raw):
        if not isinstance(item, dict):
            continue
        zones.append(
            LegendZone(
                id=int(item.get("id") or (idx + 1)),
                name=str(item.get("name") or ""),
                label=str(item.get("label") or item.get("name") or f"zone_{idx + 1}"),
                color=str(item.get("color") or "#95a5a6"),
            )
        )
    if not zones:
        zones = [
            LegendZone(
                id=int(z["id"]),
                name=str(z["name"]),
                label=str(z["label"]),
                color=str(z["color"]),
            )
            for z in _FALLBACK_ZONES
        ]

    thresholds = {
        "low_max": float(thresholds_raw.get("low_max", 9.5)),
        "normal_max": float(thresholds_raw.get("normal_max", 14.5)),
    }
    base = cfg.get("base_product_kg_mu")
    base_product = float(base) if base is not None else 15.0

    return LegendStyleSpec(
        kind="zone_id" if kind == "zone_id" else "dose_threshold",
        style_name=style_name,
        zones=tuple(zones),
        thresholds=thresholds,
        base_product_kg_mu=base_product,
    )


def legend_snapshot_with_rates(legend_config: dict[str, Any], *, style_name: str) -> dict[str, Any]:
    """供 busi_map_publish / FE：含 label 与可选 rate。"""
    spec = legend_style_spec_from_dose_config(legend_config, style_name=style_name)
    snap = spec.legend_snapshot()
    rate_by_id = {
        int(z["id"]): z.get("rate")
        for z in (legend_config.get("zones") or [])
        if isinstance(z, dict) and z.get("id") is not None
    }
    for z in snap.get("zones") or []:
        if not isinstance(z, dict):
            continue
        rid = z.get("id")
        try:
            rate = rate_by_id.get(int(rid)) if rid is not None else None
        except (TypeError, ValueError):
            rate = None
        if rate is not None:
            z["rate"] = rate
            z["unit"] = "kg/ha"
    return snap
