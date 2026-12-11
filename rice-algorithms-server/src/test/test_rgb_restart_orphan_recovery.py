from unittest.mock import MagicMock, patch

from model.enums.rgb import RgbRunStatus
from service import rgb_algorithm_service as service


def test_redis_running_task_without_local_executor_is_failed_closed():
    progress = MagicMock()
    progress.get.side_effect = [
        {"status": RgbRunStatus.RUNNING.code, "progress": 42, "run_id": "91"},
        {
            "status": RgbRunStatus.FAILED.code,
            "progress": 42,
            "run_id": "91",
            "error": service.RGB_ORPHAN_FAIL_MSG,
        },
    ]
    service._active_task_ids.clear()

    with (
        patch.object(service, "_progress_store", return_value=progress),
        patch("common.app_cache.resolve_cache_backend_type", return_value="redis"),
        patch.object(service, "_persist_finish") as persist_finish,
        patch.object(service, "_require_pg", side_effect=RuntimeError("not needed")),
    ):
        payload = service.get_progress("orphan-task")

    progress.fail.assert_called_once_with("orphan-task", service.RGB_ORPHAN_FAIL_MSG)
    persist_finish.assert_called_once_with(
        "orphan-task",
        status=RgbRunStatus.FAILED.code,
        error=service.RGB_ORPHAN_FAIL_MSG,
    )
    assert payload["normalized_status"] == "error"


def test_active_running_task_is_not_reconciled_as_orphan():
    service._active_task_ids.clear()
    service._register_active_task("active-task")
    try:
        with patch("common.app_cache.resolve_cache_backend_type", return_value="redis"):
            assert not service._should_fail_orphan_progress("active-task", RgbRunStatus.RUNNING.code)
    finally:
        service._unregister_active_task("active-task")
