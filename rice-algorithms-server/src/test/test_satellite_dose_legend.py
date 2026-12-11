"""TDD：卫星带量图例（kg/ha）— 轻量模块，不 import satellite_rx_service。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_build_legend_from_zone_rates_includes_kg_ha():
    from service.satellite_busi_legend import build_satellite_dose_legend_config

    cfg = build_satellite_dose_legend_config(
        {
            "mode": "quantitative",
            "execution_layer": {
                "zone_rates": {"1": 10.0, "2": 12.0, "3": 15.0},  # kg/mu
                "zone_labels": {"1": "低", "2": "中", "3": "高"},
            },
            "legend_config": {
                "kind": "dose_threshold",
                "zones": [
                    {"id": 1, "name": "low", "label": "低", "color": "#2b83ba"},
                    {"id": 2, "name": "normal", "label": "中", "color": "#abdda4"},
                    {"id": 3, "name": "high", "label": "高", "color": "#d7191c"},
                ],
            },
        }
    )
    zones = cfg["zones"]
    assert len(zones) == 3
    assert zones[0]["rate"] == 150.0  # 10 * 15
    assert "150" in str(zones[0]["label"])
    assert "kg/ha" in str(zones[0]["label"])
    assert zones[2]["rate"] == 225.0


def test_build_legend_from_thresholds_interval_labels():
    from service.satellite_busi_legend import build_satellite_dose_legend_config

    cfg = build_satellite_dose_legend_config(
        {
            "mode": "quantitative",
            "legend_config": {
                "kind": "dose_threshold",
                "base_product_kg_mu": 15.0,
                "thresholds": {"low_max": 10.0, "normal_max": 14.0},  # kg/mu
                "zones": [
                    {"id": 1, "name": "low", "label": "低", "color": "#2b83ba"},
                    {"id": 2, "name": "normal", "label": "中", "color": "#abdda4"},
                    {"id": 3, "name": "high", "label": "高", "color": "#d7191c"},
                ],
            },
        }
    )
    labels = [z["label"] for z in cfg["zones"]]
    assert any("≤" in str(x) or "<=" in str(x) for x in labels)
    assert all("kg/ha" in str(x) for x in labels)


def test_build_legend_empty_input_safe_fallback():
    from service.satellite_busi_legend import build_satellite_dose_legend_config

    cfg = build_satellite_dose_legend_config({})
    assert isinstance(cfg.get("zones"), list)
    assert len(cfg["zones"]) >= 3


def test_publish_uses_dose_legend_not_bare_default(tmp_path):
    from unittest.mock import MagicMock, patch

    from service import satellite_busi_wms_service as wms

    tif = tmp_path / "fertilizer_rgb.tif"
    tif.write_bytes(b"fake")

    response = {
        "execution_layer": {"zone_rates": {"1": 10.0, "2": 12.0, "3": 15.0}},
        "legend_config": {
            "zones": [
                {"id": 1, "name": "low", "label": "低", "color": "#2b83ba"},
                {"id": 2, "name": "normal", "label": "中", "color": "#abdda4"},
                {"id": 3, "name": "high", "label": "高", "color": "#d7191c"},
            ]
        },
        "statistics": {"bounds": [100.0, 20.0, 101.0, 21.0]},
    }

    publish_result = MagicMock()
    publish_result.geoserver = {
        "lat_lon_bbox": [100.0, 20.0, 101.0, 21.0],
        "workspace": "rice_algorithm_server",
        "layer_name": "rx_99",
        "wms_url": "http://gs/wms",
        "wms_getmap_layers": "rice_algorithm_server:rx_99",
    }
    publish_result.publish_state = {"status": "succeeded"}

    with (
        patch.object(wms, "is_auto_publish_wms_enabled", return_value=True),
        patch.object(wms, "get_pg_db", return_value=MagicMock()),
        patch.object(wms, "next_snowflake_id", return_value=1),
        patch.object(wms.busi_map_publish_dao, "insert_pending"),
        patch.object(wms.busi_map_publish_dao, "mark_succeeded"),
        patch.object(wms, "GeoserverWmsPublisher") as Pub,
    ):
        Pub.return_value.publish.return_value = publish_result
        out = wms.publish_busi_satellite_wms(
            run_id=99,
            tif_abs=str(tif),
            response_data=response,
        )
    assert out is not None
    req = Pub.return_value.publish.call_args.args[0]
    labels = [z.label for z in req.legend.zones]
    assert any("kg/ha" in (lab or "") for lab in labels)
