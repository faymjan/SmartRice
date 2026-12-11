"""TDD：消息化卫星 WMS 不依赖旧 alg_analysis_run，直接按 tif 发布。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_publish_busi_satellite_wms_from_tif_without_legacy_run(tmp_path):
    from service import satellite_busi_wms_service as svc

    tif = tmp_path / "fertilizer_rgb.tif"
    tmp_path.mkdir(parents=True, exist_ok=True)
    tif.write_bytes(b"fake")

    gs_payload = {
        "workspace": "rice_algorithm_server",
        "layer_name": "rx_1",
        "wms_url": "http://gs/geoserver/wms",
        "wms_getmap_layers": "rice_algorithm_server:rx_1",
        "lat_lon_bbox": [116.0, 39.0, 116.1, 39.1],
    }
    publish_result = MagicMock()
    publish_result.geoserver = gs_payload
    publish_result.publish_state = {"status": "succeeded"}

    publisher = MagicMock()
    publisher.publish.return_value = publish_result

    with (
        patch.object(svc, "is_auto_publish_wms_enabled", return_value=True),
        patch.object(svc, "get_pg_db", return_value=MagicMock()),
        patch.object(svc, "next_snowflake_id", return_value=9001),
        patch.object(svc, "GeoserverWmsPublisher", return_value=publisher),
        patch.object(svc, "busi_map_publish_dao") as dao,
    ):
        dao.query_published_by_run_id.return_value = None
        out = svc.publish_busi_satellite_wms(
            run_id=88001,
            tif_abs=str(tif),
            response_data={"execution_layer": {}, "statistics": {"bounds": [116, 39, 116.1, 39.1]}},
        )

    assert out is not None
    assert out["wmsUrl"] == "http://gs/geoserver/wms"
    assert out["wmsGetmapLayers"] == "rice_algorithm_server:rx_1"
    assert out["layerKind"] == "prescription_map"
    assert out.get("latLonBbox") == [116.0, 39.0, 116.1, 39.1]
    dao.insert_pending.assert_called_once()
    dao.mark_succeeded.assert_called_once()
    publisher.publish.assert_called_once()


def test_publish_busi_satellite_wms_skips_missing_file(tmp_path):
    from service import satellite_busi_wms_service as svc

    with patch.object(svc, "is_auto_publish_wms_enabled", return_value=True):
        out = svc.publish_busi_satellite_wms(
            run_id=1,
            tif_abs=str(tmp_path / "missing.tif"),
            response_data={},
        )
    assert out is None


if __name__ == "__main__":
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as d:
        p = Path(d)
        test_publish_busi_satellite_wms_from_tif_without_legacy_run(p / "a")
        test_publish_busi_satellite_wms_skips_missing_file(p / "b")
    print("ALL PASS")
