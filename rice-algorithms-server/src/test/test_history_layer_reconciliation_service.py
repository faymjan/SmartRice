from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


def test_unavailable_manifest_keeps_result_but_removes_bad_wms() -> None:
    from service.history_layer_reconciliation_service import _lifecycle_manifest

    manifest = {
        "prescriptionTifUrl": "/api/local-result.tif",
        "mapService": {"wmsUrl": "http://old/wms", "layerName": "gone"},
        "mapServices": [{"wmsUrl": "http://old/wms", "layerName": "gone"}],
        "wmsUrl": "http://old/wms",
    }
    actual = _lifecycle_manifest(
        manifest,
        state="SOURCE_MISSING",
        available=False,
        republishable=False,
        reason="LOCAL_SOURCE_ARTIFACT_MISSING",
        old_refs=["gone"],
    )
    assert actual["prescriptionTifUrl"] == "/api/local-result.tif"
    assert "mapService" not in actual and "mapServices" not in actual and "wmsUrl" not in actual
    assert actual["mapLifecycle"]["layerAvailable"] is False
    assert actual["mapLifecycle"]["reasonCode"] == "LOCAL_SOURCE_ARTIFACT_MISSING"


def test_lifecycle_manifest_is_idempotent() -> None:
    from service.history_layer_reconciliation_service import _lifecycle_manifest

    first = _lifecycle_manifest(
        {}, state="LAYER_MISSING", available=False, republishable=False,
        reason="NO_LAYER_REFERENCE", old_refs=[],
    )
    second = _lifecycle_manifest(
        first, state="LAYER_MISSING", available=False, republishable=False,
        reason="NO_LAYER_REFERENCE", old_refs=[],
    )
    assert second == first


def test_admin_gate_rejects_missing_and_common_token() -> None:
    from service import history_layer_reconciliation_service as svc

    with patch.object(svc, "assert_local_only"):
        with pytest.raises(PermissionError, match="ADMIN_TOKEN_REQUIRED"):
            svc.validate_admin_token("")
        denied = MagicMock(status_code=403)
        denied.json.return_value = {"code": 403}
        with patch.object(svc.requests, "get", return_value=denied):
            with pytest.raises(PermissionError, match="ADMIN_ONLY_DENIED"):
                svc.validate_admin_token("common-token")


def test_admin_gate_accepts_backend_admin_authority() -> None:
    from service import history_layer_reconciliation_service as svc

    allowed = MagicMock(status_code=200)
    allowed.json.return_value = {"code": 200, "rows": []}
    with patch.object(svc, "assert_local_only"), patch.object(svc.requests, "get", return_value=allowed):
        assert svc.validate_admin_token("admin-token") == {"http": 200, "business_code": 200}


def test_remotetiff_is_never_a_republish_source(tmp_path: Path) -> None:
    from service.history_layer_reconciliation_service import _safe_local_tifs

    fake = tmp_path / "RemoteTIFF" / "forbidden.tif"
    fake.parent.mkdir()
    fake.write_bytes(b"not-a-real-tiff")
    task = {"task_dir": str(fake.parent), "outputs_index": [{"file_path_abs": str(fake)}]}
    assert _safe_local_tifs(task) == []


def test_satellite_authoritative_ref_failure_rolls_back_layer(tmp_path: Path) -> None:
    from service import satellite_busi_wms_service as svc

    tif = tmp_path / "rx.tif"
    tif.write_bytes(b"tiny")
    publish_result = MagicMock(
        geoserver={
            "workspace": "rice_algorithm_server", "layer_name": "rx_1",
            "wms_url": "http://127.0.0.1/geoserver/wms",
            "wms_getmap_layers": "rice_algorithm_server:rx_1",
        },
        publish_state={"status": "succeeded"},
    )
    publisher = MagicMock()
    publisher.publish.return_value = publish_result
    with (
        patch.object(svc, "is_auto_publish_wms_enabled", return_value=True),
        patch.object(svc, "get_pg_db", return_value=MagicMock()),
        patch.object(svc, "next_snowflake_id", return_value=11),
        patch.object(svc.busi_map_publish_dao, "insert_pending"),
        patch.object(svc.busi_map_publish_dao, "mark_succeeded", side_effect=RuntimeError("db down")),
        patch.object(svc.busi_map_publish_dao, "mark_failed"),
        patch.object(svc, "GeoserverWmsPublisher", return_value=publisher),
    ):
        assert svc.publish_busi_satellite_wms(run_id=1, tif_abs=str(tif), response_data={}) is None
    publisher.unpublish_run.assert_called_once()


def _republishable_plan(tmp_path: Path) -> dict:
    tif = tmp_path / "fertilizer_rgb.tif"
    tif.write_bytes(b"tiny")
    task = {
        "task_id": 1, "task_name": "TEST_ONLY", "task_status": "success",
        "algorithm_mode": "satellite", "run_id": 2, "artifact_manifest": {},
        "result_snapshot": {}, "outputs_index": [], "task_dir": str(tmp_path),
    }
    row = {
        "publish_id": 3, "run_id": 2, "layer_kind": "prescription_map",
        "geoserver": {"layer_name": "rx_2"}, "is_published": True,
    }
    return {"items": [{
        "task_id": "1", "classification": "STALE_LAYER_REF_REPUBLISHABLE",
        "source_artifacts": [str(tif)], "_task": task, "_map_rows": [row],
    }]}


def test_geoserver_unavailable_is_layer_missing() -> None:
    from service import history_layer_reconciliation_service as svc

    svc._CAPABILITY_BBOX = None
    with patch.object(svc, "load_geoserver_config") as load, patch.object(
        svc.requests, "get", side_effect=svc.requests.RequestException("offline")
    ):
        load.return_value = MagicMock(
            workspace="rice_algorithm_server", rest_base="http://127.0.0.1/rest",
            wms_base_url="http://127.0.0.1/wms", user="admin", password="x", timeout_sec=1,
        )
        assert svc._layer_available({"layerName": "rx_2"}) is False


def test_republish_failure_is_structured_not_fake_success(tmp_path: Path) -> None:
    from service import history_layer_reconciliation_service as svc

    saved = []
    with (
        patch.object(svc, "validate_admin_token", return_value={"http": 200, "business_code": 200}),
        patch.object(svc, "build_plan", return_value=_republishable_plan(tmp_path)),
        patch.object(svc.busi_map_publish_dao, "mark_lifecycle"),
        patch.object(svc, "_republish", return_value=[]),
        patch.object(svc, "_save_manifest", side_effect=lambda _pg, _id, m: saved.append(m) or 1),
    ):
        actual = svc.apply_plan(admin_token="admin", pg=MagicMock())
    assert actual["republish_failures"] == 1
    assert actual["republished_history_rows"] == 0
    assert saved[0]["mapLifecycle"]["state"] == "PUBLISH_FAILED"
    assert saved[0]["mapLifecycle"]["layerAvailable"] is False


def test_db_failure_is_not_swallowed(tmp_path: Path) -> None:
    from service import history_layer_reconciliation_service as svc

    with (
        patch.object(svc, "validate_admin_token", return_value={"http": 200, "business_code": 200}),
        patch.object(svc, "build_plan", return_value=_republishable_plan(tmp_path)),
        patch.object(svc.busi_map_publish_dao, "mark_lifecycle"),
        patch.object(svc, "_republish", return_value=[]),
        patch.object(svc, "_save_manifest", side_effect=RuntimeError("transaction failed")),
    ):
        with pytest.raises(RuntimeError, match="transaction failed"):
            svc.apply_plan(admin_token="admin", pg=MagicMock())


def test_local_reconciliation_has_no_minio_or_remote_source_dependency(tmp_path: Path) -> None:
    from service import history_layer_reconciliation_service as svc

    source = Path(svc.__file__).read_text(encoding="utf-8")
    assert "boto3" not in source and "RemoteTIFF" in source
    tif = tmp_path / "fertilizer_rgb.tif"
    tif.write_bytes(b"tiny")
    task = {"task_dir": str(tmp_path), "outputs_index": []}
    with patch.dict(os.environ, {"SMART_RICE_MINIO_ENDPOINT": "http://127.0.0.1:1"}):
        assert str(tif.resolve()) in svc._safe_local_tifs(task)
