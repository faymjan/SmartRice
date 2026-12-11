from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
UAV_SERVICE = ROOT / "service" / "uav_algorithm_service.py"
SATELLITE_SERVICE = ROOT / "service" / "satellite_rx_service.py"


def test_uav_persistence_is_required_by_default() -> None:
    source = UAV_SERVICE.read_text(encoding="utf-8")
    assert 'os.getenv("UAV_PERSIST_REQUIRED", "1")' in source


def test_uav_success_workers_turn_required_persistence_failure_into_task_failure() -> None:
    source = UAV_SERVICE.read_text(encoding="utf-8")
    assert source.count("progress_manager.fail(task_id, '结果持久化失败，任务未完成。')") == 2
    assert source.count('raise RuntimeError("PERSISTENCE_UNAVAILABLE")') >= 3
    assert 'raise RuntimeError("PERSISTENCE_RUN_MISSING")' in source
    assert 'raise RuntimeError("PERSISTENCE_OUTPUT_MISSING")' in source


def test_satellite_success_worker_fails_closed_when_required_persistence_fails() -> None:
    source = SATELLITE_SERVICE.read_text(encoding="utf-8")
    assert "progress_manager.fail(task_id, '结果持久化失败，任务未完成。')" in source
    assert "if _sat_persist_required():" in source


def test_satellite_completion_is_idempotent_after_success() -> None:
    source = SATELLITE_SERVICE.read_text(encoding="utf-8")
    assert 'if str(row.get("status") or "").lower() == "succeeded":' in source
    assert "def _ledger_safe_size(" in source
    assert "_ledger_ledger_safe_size" not in source
