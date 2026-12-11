"""卫星调度对齐 RGB：默认同进程；USE_SATELLITE_RQ=1 才走 RQ。"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_main_lifespan_starts_commands_worker_not_rq():
    main_src = (ROOT / "main.py").read_text(encoding="utf-8")
    assert "start_commands_worker" in main_src
    assert "satellite_rq_worker" not in main_src
    assert "SimpleWorker" not in main_src


def test_dispatch_default_is_inprocess_even_when_redis_configured():
    from service import satellite_rx_service as rx

    os.environ.pop("USE_SATELLITE_RQ", None)
    os.environ.pop("USE_INPROCESS_TASK_QUEUE", None)
    with (
        patch.object(rx, "_start_inprocess_thread") as thr,
        patch.object(rx, "_get_redis_url", return_value="redis://example/0"),
    ):
        out = rx._dispatch_background_job(
            task_id="t-default",
            runner=lambda *a, **k: None,
            args=("t-default", {}, 1),
            queue_label="auto_rx",
        )
    assert out == "t-default"
    thr.assert_called_once()


def test_dispatch_enqueues_rq_only_when_use_satellite_rq():
    from service import satellite_rx_service as rx

    os.environ["USE_SATELLITE_RQ"] = "1"
    try:
        fake_q = MagicMock()
        fake_conn = MagicMock()
        fake_conn.ping.return_value = True
        with (
            patch.object(rx, "_get_redis_url", return_value="redis://example/0"),
            patch.object(rx, "_start_inprocess_thread") as thr,
            patch.dict(sys.modules, {"redis": MagicMock(), "rq": MagicMock()}),
        ):
            import redis as redis_mod
            import rq as rq_mod

            redis_mod.Redis.from_url.return_value = fake_conn
            rq_mod.Queue.return_value = fake_q

            out = rx._dispatch_background_job(
                task_id="t-rq",
                runner=lambda *a, **k: None,
                args=("t-rq", {}, 1),
                queue_label="auto_rx",
            )
        assert out == "t-rq"
        fake_q.enqueue.assert_called_once()
        enqueue_kwargs = fake_q.enqueue.call_args.kwargs
        assert 60 <= enqueue_kwargs["job_timeout"] <= 24 * 60 * 60
        assert enqueue_kwargs["result_ttl"] == 86400
        assert enqueue_kwargs["failure_ttl"] == 86400
        thr.assert_not_called()
    finally:
        os.environ.pop("USE_SATELLITE_RQ", None)


def test_use_inprocess_default_true_aligns_rgb():
    from service.satellite_algorithm_service import use_inprocess_task_queue
    from service.satellite_rx_service import _use_satellite_rq, _use_inprocess_task_queue

    os.environ.pop("USE_SATELLITE_RQ", None)
    os.environ.pop("USE_INPROCESS_TASK_QUEUE", None)
    assert _use_satellite_rq() is False
    assert _use_inprocess_task_queue() is True
    assert use_inprocess_task_queue() is True


if __name__ == "__main__":
    test_main_lifespan_starts_commands_worker_not_rq()
    test_dispatch_default_is_inprocess_even_when_redis_configured()
    test_dispatch_enqueues_rq_only_when_use_satellite_rq()
    test_use_inprocess_default_true_aligns_rgb()
    print("ALL PASS")
