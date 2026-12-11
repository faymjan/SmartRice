"""busi platform-task 删除清理单测（mock DAO / GeoServer）。"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
for p in (str(ROOT), str(SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)


def test_delete_platform_task_unpublish_and_delete_rows():
    from service.busi_platform_task_cleanup_service import delete_platform_task

    runs = [
        {"run_id": 9001, "algorithm_type": "satellite", "status": "succeeded"},
    ]
    publisher = MagicMock()
    publisher.unpublish_run.return_value = {"ok": True}
    pg = object()

    with (
        patch("service.busi_platform_task_cleanup_service.get_pg_db", return_value=pg),
        patch(
            "service.busi_platform_task_cleanup_service.busi_analysis_run_dao.list_by_platform_task_id",
            return_value=runs,
        ),
        patch(
            "service.busi_platform_task_cleanup_service.busi_map_publish_dao.delete_by_run_id",
            return_value=2,
        ) as del_map,
        patch(
            "service.busi_platform_task_cleanup_service.busi_analysis_run_dao.delete_by_id",
            return_value=1,
        ) as del_run,
    ):
        result = delete_platform_task("2090400000000000001", publisher=publisher)

    assert result["platformTaskId"] == "2090400000000000001"
    assert result["deletedRunIds"] == ["9001"]
    assert result["mapPublishRowsDeleted"] == 2
    publisher.unpublish_run.assert_called_once_with(9001, name_prefix="rx")
    del_map.assert_called_once_with(pg, 9001)
    del_run.assert_called_once_with(pg, 9001)


def test_delete_platform_task_no_runs_idempotent():
    from service.busi_platform_task_cleanup_service import delete_platform_task

    with (
        patch("service.busi_platform_task_cleanup_service.get_pg_db", return_value=object()),
        patch(
            "service.busi_platform_task_cleanup_service.busi_analysis_run_dao.list_by_platform_task_id",
            return_value=[],
        ),
    ):
        result = delete_platform_task(42, publisher=MagicMock())
    assert result["runCount"] == 0
    assert result["deletedRunIds"] == []


def test_delete_platform_task_running_conflict():
    from service.busi_platform_task_cleanup_service import (
        BusiPlatformTaskCleanupError,
        delete_platform_task,
    )

    with (
        patch("service.busi_platform_task_cleanup_service.get_pg_db", return_value=object()),
        patch(
            "service.busi_platform_task_cleanup_service.busi_analysis_run_dao.list_by_platform_task_id",
            return_value=[{"run_id": 1, "status": "running"}],
        ),
    ):
        with pytest.raises(BusiPlatformTaskCleanupError) as ei:
            delete_platform_task(7)
    assert ei.value.code == "CONFLICT"


def test_delete_platform_task_force_true_cleans_running_runs():
    from service.busi_platform_task_cleanup_service import delete_platform_task

    runs = [{"run_id": 55, "algorithm_type": "satellite", "status": "running"}]
    publisher = MagicMock()
    publisher.unpublish_run.return_value = {"ok": True}
    pg = object()

    with (
        patch("service.busi_platform_task_cleanup_service.get_pg_db", return_value=pg),
        patch(
            "service.busi_platform_task_cleanup_service.busi_analysis_run_dao.list_by_platform_task_id",
            return_value=runs,
        ),
        patch(
            "service.busi_platform_task_cleanup_service.busi_map_publish_dao.delete_by_run_id",
            return_value=1,
        ),
        patch(
            "service.busi_platform_task_cleanup_service.busi_analysis_run_dao.delete_by_id",
            return_value=1,
        ) as del_run,
    ):
        result = delete_platform_task(7, force=True, publisher=publisher)

    assert result["deletedRunIds"] == ["55"]
    publisher.unpublish_run.assert_called_once()
    del_run.assert_called_once_with(pg, 55)


def test_route_force_query_passed_to_service():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.satellite.busi_cleanup_api import register_busi_cleanup_routes

    app = FastAPI()
    register_busi_cleanup_routes(app, {"mvp_tag": "mvp"})

    with patch(
        "api.satellite.busi_cleanup_api.delete_platform_task",
        return_value={"platformTaskId": "1", "deletedRunIds": [], "runCount": 0},
    ) as mocked:
        client = TestClient(app)
        resp = client.delete("/api/busi/platform-tasks/1?force=true")
    assert resp.status_code == 200
    mocked.assert_called_once()
    assert mocked.call_args.kwargs.get("force") is True or (
        len(mocked.call_args.args) >= 2 and mocked.call_args.args[1] is True
    ) or mocked.call_args[1].get("force") is True


def test_route_registered_returns_ok():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.satellite.busi_cleanup_api import register_busi_cleanup_routes

    app = FastAPI()
    register_busi_cleanup_routes(app, {"mvp_tag": "mvp"})

    with patch(
        "api.satellite.busi_cleanup_api.delete_platform_task",
        return_value={"platformTaskId": "1", "deletedRunIds": [], "runCount": 0},
    ):
        client = TestClient(app)
        resp = client.delete("/api/busi/platform-tasks/1")
    assert resp.status_code == 200
    body = resp.json()
    assert body.get("code") in (0, 200) or body.get("success") is True or "data" in body
