"""TDD：取消后 worker 收尾须写 cancelled 并 emit，禁止 succeeded。"""
from __future__ import annotations

import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for p in (str(ROOT), str(SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)


def test_finish_cancelled_publishes_cancelled_and_clears_registry():
    from common.algorithm_cancel_registry import (
        clear,
        finish_cancelled,
        is_cancelled,
        register,
        request_cancel,
    )

    clear("pt-fin")
    register("pt-fin", algorithm_task_id="alg-1", run_id="99")
    request_cancel("pt-fin")

    with (
        patch("common.algorithm_cancel_registry.publish_cancelled_event") as pub,
        patch("common.algorithm_cancel_registry.persist_busi_cancelled") as pers,
    ):
        finish_cancelled(
            platform_task_id="pt-fin",
            algorithm_type="satellite_prescription",
            algorithm_task_id="alg-1",
            run_id=99,
        )
        pub.assert_called_once()
        kwargs = pub.call_args.kwargs
        assert kwargs["platform_task_id"] == "pt-fin"
        assert kwargs["algorithm_type"] == "satellite_prescription"
        pers.assert_called_once()
        assert not is_cancelled("pt-fin")


def test_run_task_auto_rx_cb_aborts_on_cancel():
    from common.algorithm_cancel_registry import (
        AlgorithmCancelled,
        clear,
        raise_if_cancelled,
        register,
        request_cancel,
    )

    clear("pt-cb")
    register("pt-cb")

    def cb(_pct, _msg, _stage=None):
        raise_if_cancelled("pt-cb")

    cb(1, "ok")
    request_cancel("pt-cb")
    try:
        cb(2, "should abort")
        assert False, "expected AlgorithmCancelled"
    except AlgorithmCancelled:
        pass
    finally:
        clear("pt-cb")


def test_start_satellite_registers_cancel_entry():
    """用假 module 注入，避免 import satellite_rx_service → geopandas。"""
    from common.algorithm_cancel_registry import clear, get_entry
    from service import satellite_busi_message_service as svc

    clear("pt-reg-1")

    fake_rx = types.ModuleType("service.satellite_rx_service")
    fake_rx.try_acquire_auto_rx_slot = lambda _tid: (True, None)
    fake_rx.release_auto_rx_slot = lambda _tid: None
    fake_rx.enqueue_auto_rx = MagicMock(return_value="alg-tid")

    fake_paths = types.ModuleType("service.satellite_busi_paths")
    fake_paths.ensure_absolute_output_dir = lambda p: Path(str(p))

    fake_pm_mod = types.ModuleType("service.satellite_progress_store")
    pm = MagicMock()
    pm.create_task.return_value = "alg-tid"
    fake_pm_mod.progress_manager = pm

    fake_dto_mod = types.ModuleType("model.dto.satellite")
    fake_dto = MagicMock()
    fake_dto.model_dump.return_value = {
        "aoi_geojson": {},
        "date_start": "2024-01-01",
        "date_end": "2024-01-31",
    }
    fake_dto_mod.GenRxFromAutoDTO = MagicMock(return_value=fake_dto)

    with (
        patch.dict(
            sys.modules,
            {
                "service.satellite_rx_service": fake_rx,
                "service.satellite_busi_paths": fake_paths,
                "service.satellite_progress_store": fake_pm_mod,
                "model.dto.satellite": fake_dto_mod,
            },
        ),
        patch.object(svc, "_persist_busi_begin"),
        patch("common.snowflake_id.next_snowflake_id", return_value=12345),
    ):
        result = svc.start_satellite_from_busi(
            aoi_geojson={"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
            prescription_task_id="pt-reg-1",
            output_dir=r"F:\out\pt-reg-1\output",
            input_params={"dateStart": "2024-01-01", "dateEnd": "2024-01-31"},
        )

    entry = get_entry("pt-reg-1")
    assert entry is not None
    assert entry["algorithm_task_id"] == "alg-tid"
    assert result["task_id"] == "alg-tid"
    clear("pt-reg-1")
