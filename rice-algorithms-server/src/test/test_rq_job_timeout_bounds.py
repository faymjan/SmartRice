import sys
from unittest.mock import MagicMock, patch


def _fake_rq_modules():
    fake_q = MagicMock()
    fake_conn = MagicMock()
    fake_conn.ping.return_value = True
    redis_module = MagicMock()
    rq_module = MagicMock()
    redis_module.Redis.from_url.return_value = fake_conn
    rq_module.Queue.return_value = fake_q
    return fake_q, redis_module, rq_module


def test_uav_rq_timeout_is_clamped_and_results_expire(monkeypatch):
    from service import uav_algorithm_service as service

    monkeypatch.setenv("USE_UAV_RQ", "1")
    monkeypatch.setenv("RQ_JOB_TIMEOUT", str(99 * 24 * 60 * 60))
    fake_q, redis_module, rq_module = _fake_rq_modules()
    with (
        patch.object(service, "_get_redis_url", return_value="redis://example/10"),
        patch.dict(sys.modules, {"redis": redis_module, "rq": rq_module}),
    ):
        service._dispatch_background_job(
            task_id="uav-bound",
            runner=lambda: None,
            inprocess_runner=lambda: None,
            args=(),
        )

    kwargs = fake_q.enqueue.call_args.kwargs
    assert kwargs["job_timeout"] == 24 * 60 * 60
    assert kwargs["result_ttl"] == 86400
    assert kwargs["failure_ttl"] == 86400


def test_rgb_zip_rq_timeout_is_clamped(monkeypatch):
    with patch.dict(
        sys.modules,
        {"psycopg2": MagicMock(), "psycopg2.extras": MagicMock()},
    ):
        from service import rgb_zip_package_service as service

    monkeypatch.setenv("USE_RGB_ZIP_RQ", "1")
    monkeypatch.setenv("RQ_JOB_TIMEOUT", "1")
    fake_q, redis_module, rq_module = _fake_rq_modules()
    with (
        patch.object(service, "_redis_url", return_value="redis://example/10"),
        patch.dict(sys.modules, {"redis": redis_module, "rq": rq_module}),
    ):
        result = service._dispatch_zip_job(
            prescription_task_id=1,
            run_id=2,
            job_id="rgb-zip-bound",
            trigger="test",
        )

    assert result == "rq"
    kwargs = fake_q.enqueue.call_args.kwargs
    assert kwargs["job_timeout"] == 60
    assert kwargs["result_ttl"] == 86400
    assert kwargs["failure_ttl"] == 86400
