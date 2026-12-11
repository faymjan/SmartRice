"""TDD：satellite_rx_service 自动 RX 并发槽（try_acquire / release）。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _reset_slots(rx) -> None:
    with rx._lock:
        rx._active_task_ids.clear()


def test_try_acquire_auto_rx_slot_does_not_raise_name_error():
    from service import satellite_rx_service as rx

    _reset_slots(rx)
    acquired, conflict = rx.try_acquire_auto_rx_slot("task-a")
    assert acquired is True
    assert conflict is None
    rx.release_auto_rx_slot("task-a")


def test_empty_task_id_returns_false():
    from service import satellite_rx_service as rx

    acquired, conflict = rx.try_acquire_auto_rx_slot("")
    assert acquired is False
    assert conflict is None


def test_max_concurrent_one_blocks_second_task(monkeypatch):
    from service import satellite_rx_service as rx
    from service.satellite_progress_store import progress_manager

    monkeypatch.setenv("AUTO_RX_MAX_CONCURRENT", "1")
    _reset_slots(rx)

    def _running(task_id: str):
        if task_id in ("task-1", "task-2"):
            return {"status": "running"}
        return None

    monkeypatch.setattr(progress_manager, "get", _running)

    ok1, _ = rx.try_acquire_auto_rx_slot("task-1")
    assert ok1 is True

    ok2, conflict = rx.try_acquire_auto_rx_slot("task-2")
    assert ok2 is False
    assert conflict == "task-1"

    rx.release_auto_rx_slot("task-1")
    ok3, _ = rx.try_acquire_auto_rx_slot("task-2")
    assert ok3 is True
    rx.release_auto_rx_slot("task-2")


def test_reacquire_same_task_id_is_idempotent():
    from service import satellite_rx_service as rx

    _reset_slots(rx)
    assert rx.try_acquire_auto_rx_slot("task-same")[0] is True
    assert rx.try_acquire_auto_rx_slot("task-same")[0] is True
    rx.release_auto_rx_slot("task-same")
    assert "task-same" not in rx._active_task_ids
