"""UAV 调度对齐卫星：默认同进程；USE_UAV_RQ=1 才走 RQ。"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_dispatch_default_is_inprocess_even_when_redis_configured():
    from service import uav_algorithm_service as uav

    os.environ.pop("USE_UAV_RQ", None)
    os.environ.pop("USE_INPROCESS_TASK_QUEUE", None)
    with (
        patch.object(uav, "_start_inprocess_thread") as thr,
        patch.object(uav, "_get_redis_url", return_value="redis://example/0"),
    ):
        out = uav._dispatch_background_job(
            task_id="t-default",
            runner=lambda *a, **k: None,
            inprocess_runner=lambda *a, **k: None,
            args=("t-default", {}, "img.tif"),
            queue_label="prescription",
        )
    assert out == "t-default"
    thr.assert_called_once()


def test_dispatch_enqueues_rq_only_when_use_uav_rq():
    from service import uav_algorithm_service as uav

    os.environ["USE_UAV_RQ"] = "1"
    try:
        fake_q = MagicMock()
        fake_conn = MagicMock()
        fake_conn.ping.return_value = True
        with (
            patch.object(uav, "_get_redis_url", return_value="redis://example/0"),
            patch.object(uav, "_start_inprocess_thread") as thr,
            patch.dict(sys.modules, {"redis": MagicMock(), "rq": MagicMock()}),
        ):
            import redis as redis_mod
            import rq as rq_mod

            redis_mod.Redis.from_url.return_value = fake_conn
            rq_mod.Queue.return_value = fake_q

            out = uav._dispatch_background_job(
                task_id="t-rq",
                runner=lambda *a, **k: None,
                inprocess_runner=lambda *a, **k: None,
                args=("t-rq", {}, "img.tif"),
                queue_label="prescription",
            )
        assert out == "t-rq"
        fake_q.enqueue.assert_called_once()
        thr.assert_not_called()
    finally:
        os.environ.pop("USE_UAV_RQ", None)


def test_use_inprocess_default_true():
    from service.uav_algorithm_service import _use_inprocess_task_queue, _use_uav_rq

    os.environ.pop("USE_UAV_RQ", None)
    os.environ.pop("USE_INPROCESS_TASK_QUEUE", None)
    assert _use_uav_rq() is False
    assert _use_inprocess_task_queue() is True
