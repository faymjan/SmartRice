"""卫星消息化入口 TDD：start_satellite_from_busi 写账本并入队（无真实 PG/STAC）。"""
from __future__ import annotations

import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _aoi() -> dict:
    return {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}


def _stub_rx_module(**overrides):
    """避免 import satellite_rx_service 拉起 geopandas/pyarrow（本机可能 DLL 崩溃）。"""
    mod = types.ModuleType("service.satellite_rx_service")
    mod.try_acquire_auto_rx_slot = MagicMock(return_value=(True, None))
    mod.release_auto_rx_slot = MagicMock()
    mod.enqueue_auto_rx = MagicMock()
    for k, v in overrides.items():
        setattr(mod, k, v)
    return mod


def test_start_satellite_from_busi_persists_and_enqueues(tmp_path):
    from service import satellite_busi_message_service as svc

    progress = MagicMock()
    progress.create_task.return_value = "task-uuid-1"
    out_dir = str((tmp_path / "2090400000000000001" / "output").resolve())
    rx = _stub_rx_module()

    with (
        patch.dict(sys.modules, {"service.satellite_rx_service": rx}),
        patch.object(svc, "_persist_busi_begin") as begin,
        patch.object(svc, "_persist_busi_finish") as finish,
        patch("service.satellite_progress_store.progress_manager", progress),
        patch.object(svc, "next_snowflake_id", return_value=88001),
    ):
        out = svc.start_satellite_from_busi(
            aoi_geojson=_aoi(),
            prescription_task_id="2090400000000000001",
            output_dir=out_dir,
            input_params={
                "dateStart": "2024-06-01",
                "dateEnd": "2024-06-30",
                "Ns": 100,
                "DAT": 30,
            },
        )

    assert out["task_id"] == "task-uuid-1"
    assert out["run_id"] == "88001"
    begin.assert_called_once()
    assert begin.call_args.kwargs["run_id"] == 88001
    assert begin.call_args.kwargs["platform_task_id"] == "2090400000000000001"
    assert begin.call_args.kwargs["progress_external_task_id"] == "task-uuid-1"
    rx.enqueue_auto_rx.assert_called_once()
    assert rx.enqueue_auto_rx.call_args.kwargs["task_id"] == "task-uuid-1"
    assert rx.enqueue_auto_rx.call_args.kwargs["run_id"] == 88001
    assert rx.enqueue_auto_rx.call_args.kwargs["payload"]["prescription_task_id"] == "2090400000000000001"
    assert rx.enqueue_auto_rx.call_args.kwargs["payload"]["date_start"] == "2024-06-01"
    assert rx.enqueue_auto_rx.call_args.kwargs["payload"]["output_dir"] == out_dir
    finish.assert_not_called()
    rx.release_auto_rx_slot.assert_not_called()


def test_start_satellite_from_busi_slot_conflict_raises(tmp_path):
    from service import satellite_busi_message_service as svc

    progress = MagicMock()
    progress.create_task.return_value = "task-new"
    out_dir = str((tmp_path / "1" / "output").resolve())
    rx = _stub_rx_module(
        try_acquire_auto_rx_slot=MagicMock(return_value=(False, "task-old")),
    )

    with (
        patch.dict(sys.modules, {"service.satellite_rx_service": rx}),
        patch.object(svc, "_persist_busi_begin") as begin,
        patch("service.satellite_progress_store.progress_manager", progress),
    ):
        try:
            svc.start_satellite_from_busi(
                aoi_geojson=_aoi(),
                prescription_task_id="1",
                output_dir=out_dir,
                input_params={"dateStart": "2024-06-01", "dateEnd": "2024-06-30"},
            )
            raised = None
        except RuntimeError as exc:
            raised = exc

    assert raised is not None
    assert "冲突" in str(raised) or "进行中" in str(raised)
    begin.assert_not_called()
    rx.enqueue_auto_rx.assert_not_called()
    progress.fail.assert_called()


def test_start_satellite_from_busi_enqueue_failure_marks_failed(tmp_path):
    from service import satellite_busi_message_service as svc

    progress = MagicMock()
    progress.create_task.return_value = "task-uuid-2"
    out_dir = str((tmp_path / "2" / "output").resolve())
    rx = _stub_rx_module(
        enqueue_auto_rx=MagicMock(side_effect=RuntimeError("rq down")),
    )

    with (
        patch.dict(sys.modules, {"service.satellite_rx_service": rx}),
        patch.object(svc, "_persist_busi_begin"),
        patch.object(svc, "_persist_busi_finish") as finish,
        patch("service.satellite_progress_store.progress_manager", progress),
        patch.object(svc, "next_snowflake_id", return_value=99002),
    ):
        try:
            svc.start_satellite_from_busi(
                aoi_geojson=_aoi(),
                prescription_task_id="2",
                output_dir=out_dir,
                input_params={"dateStart": "2024-06-01", "dateEnd": "2024-06-30"},
            )
            raised = None
        except RuntimeError as exc:
            raised = exc

    assert raised is not None
    rx.release_auto_rx_slot.assert_called_once_with("task-uuid-2")
    finish.assert_called_once()
    assert finish.call_args.kwargs["run_id"] == 99002
    assert finish.call_args.kwargs["status"] == "failed"
    assert "入队" in str(finish.call_args.kwargs["error_summary"]["message"])


def test_persist_busi_begin_writes_algorithm_type_satellite():
    from service import satellite_busi_message_service as svc

    pg = MagicMock()
    with (
        patch("config.deps.get_pg_db", return_value=pg),
        patch("dao.busi_analysis_run_dao.insert_one") as insert,
    ):
        svc._persist_busi_begin(
            run_id=1001,
            platform_task_id="2090400000000000009",
            progress_external_task_id="ext-1",
            input_snapshot={"date_start": "2024-06-01"},
        )

    insert.assert_called_once()
    kwargs = insert.call_args.kwargs
    assert kwargs["algorithm_type"] == "satellite"
    assert kwargs["run_type"] == "async_auto"
    assert kwargs["status"] == "running"
    assert kwargs["platform_task_id"] == 2090400000000000009
    assert kwargs["progress_external_task_id"] == "ext-1"


def test_satellite_http_module_still_exports_build_deps():
    """回归：消息化入口不得覆盖 HTTP 编排模块（静态检查，避免拉起 geopandas）。"""
    algo = (ROOT / "service" / "satellite_algorithm_service.py").read_text(encoding="utf-8")
    busi = (ROOT / "service" / "satellite_busi_message_service.py").read_text(encoding="utf-8")
    assert "def build_deps" in algo
    assert "class SatelliteDeps" in algo
    assert "ALGO_MANIFEST" in algo
    assert "def start_satellite_from_busi" not in algo
    assert "def start_satellite_from_busi" in busi
    assert "def _persist_busi_finish" in busi
