"""TDD：UAV busi WMS 须对齐 WmsPublishRequest + uav_legend + busi_map_publish DAO。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import rasterio
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_uav_wms_source_uses_wms_publish_request_contract():
    src = (ROOT / "service" / "uav_busi_wms_service.py").read_text(encoding="utf-8")
    assert "tif_path=" not in src
    assert "lat_lon_bbox=" not in src or "WmsPublishRequest(" not in src.split("lat_lon_bbox=")[0]
    assert "file_path=" in src
    assert "legend=" in src
    assert 'gs_publish_id = f"uav_{platform_task_id}"' in src


def test_publish_busi_uav_wms_builds_valid_request_and_dao_flow(tmp_path):
    from model.geoserver_params import WmsPublishRequest
    from service import uav_busi_wms_service as svc

    tif = tmp_path / "fertilizer_rgb.tif"
    tif.write_bytes(b"fake")

    gs_payload = {
        "workspace": "rice_algorithm_server",
        "layer_name": "uav_rx_uav_2091089894536232961",
        "wms_url": "http://gs/geoserver/wms",
        "wms_getmap_layers": "rice_algorithm_server:uav_rx_uav_2091089894536232961",
        "lat_lon_bbox": [116.0, 39.0, 116.1, 39.1],
    }
    publish_result = MagicMock()
    publish_result.geoserver = gs_payload
    publish_result.publish_state = {"status": "succeeded"}

    publisher = MagicMock()
    publisher.publish.return_value = publish_result

    response_data = {
        "stats": {
            "level_rates": [130.0, 173.0, 217.0, 260.0, 304.0],
            "levels": 5,
            "bounds": [116.0, 39.0, 116.1, 39.1],
        }
    }

    with (
        patch.object(svc, "is_auto_publish_wms_enabled", return_value=True),
        patch.object(svc, "get_pg_db", return_value=MagicMock()),
        patch.object(svc, "next_snowflake_id", return_value=9001),
        patch.object(svc, "GeoserverWmsPublisher", return_value=publisher),
        patch.object(svc, "busi_map_publish_dao") as dao,
    ):
        out = svc.publish_busi_uav_wms(
            run_id=2091096930804436992,
            platform_task_id="2091089894536232961",
            tif_abs=str(tif),
            response_data=response_data,
        )

    assert out is not None
    assert out["wmsUrl"] == "http://gs/geoserver/wms"
    assert out["wmsGetmapLayers"] == "rice_algorithm_server:uav_rx_uav_2091089894536232961"
    assert out["layerKind"] == "prescription_map"
    assert out.get("latLonBbox") == [116.0, 39.0, 116.1, 39.1]

    dao.insert_pending.assert_called_once()
    dao.mark_succeeded.assert_called_once()
    assert not getattr(dao, "insert_one", MagicMock()).called

    publisher.publish.assert_called_once()
    req = publisher.publish.call_args[0][0]
    assert isinstance(req, WmsPublishRequest)
    assert req.file_path == str(tif)
    assert req.publish_id == "uav_2091089894536232961"
    assert req.legend is not None
    assert req.legend.zones


def test_publish_busi_uav_wms_skips_missing_file(tmp_path):
    from service import uav_busi_wms_service as svc

    with patch.object(svc, "is_auto_publish_wms_enabled", return_value=True):
        out = svc.publish_busi_uav_wms(
            run_id=1,
            platform_task_id="1",
            tif_abs=str(tmp_path / "missing.tif"),
            response_data={},
        )
    assert out is None


def test_m3m_published_palette_matches_authoritative_five_rates():
    from service.uav_busi_wms_service import _legend_for_publish

    rates = [173.94, 175.13, 211.58, 258.19, 268.10]
    style, snapshot = _legend_for_publish(
        style_name='uav_rx_style_test',
        response_data={'stats': {'level_rates': rates, 'levels': 5}},
    )
    assert [zone.color for zone in style.zones] == [
        '#2d2a7f', '#3a6bbf', '#36c2c4', '#f3c64e', '#de6a29'
    ]
    assert [zone['rate'] for zone in snapshot['zones']] == rates
    assert snapshot['unit'] == 'kg/ha'
    assert style.thresholds['low_max'] == rates[1]
    assert style.thresholds['normal_max'] == rates[2]


def test_m3m_explicit_non_demo_business_palette_is_preserved():
    from service.uav_busi_wms_service import _legend_for_publish

    configured = {'kind': 'dose_threshold', 'palette': 'BUSINESS_APPROVED',
                  'unit': 'kg/ha', 'level_rates': [10.0, 20.0],
                  'zones': [{'id': 1, 'name': 'low', 'color': '#123456', 'rate': 10.0},
                            {'id': 2, 'name': 'high', 'color': '#abcdef', 'rate': 20.0}],
                  'thresholds': {'low_max': 15.0, 'normal_max': 20.0}}
    style, snapshot = _legend_for_publish(
        style_name='business_style', response_data={'legend_config': configured})
    assert [zone.color for zone in style.zones] == ['#123456', '#abcdef']
    assert [zone['color'] for zone in snapshot['zones']] == ['#123456', '#abcdef']


def test_valid_prescription_extent_uses_raster_mask_not_field_or_full_bbox(tmp_path):
    from service.uav_busi_wms_service import valid_prescription_lat_lon_bbox

    path = tmp_path / 'prescription.tif'
    values = np.full((4, 5), -9999.0, dtype='float32')
    values[1:3, 2:4] = [[175.0, 211.0], [258.0, 268.0]]
    with rasterio.open(path, 'w', driver='GTiff', width=5, height=4, count=1,
                       dtype='float32', crs='EPSG:4326', nodata=-9999.0,
                       transform=from_origin(121.0, 32.0, 0.01, 0.01)) as dataset:
        dataset.write(values, 1)
    result = valid_prescription_lat_lon_bbox(str(path))
    assert result is not None
    assert result['validLatLonBbox'] == [121.02, 31.97, 121.04, 31.99]
    assert result['validExtentSource'] == 'PRIMARY_PRESCRIPTION_RASTER_MASK'
    assert result['prescriptionCrs'] == 'EPSG:4326'
