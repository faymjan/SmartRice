"""算法协作取消注册表：platform_task_id → Event（供 Handler / Worker 共用）。"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

from common.logging_utils import get_logger

logger = get_logger("algorithm_cancel_registry")


class AlgorithmCancelled(Exception):
    """Worker 在检查点发现已请求取消时抛出。"""


@dataclass
class _CancelEntry:
    event: threading.Event = field(default_factory=threading.Event)
    algorithm_task_id: str | None = None
    run_id: str | None = None


_lock = threading.RLock()
_entries: dict[str, _CancelEntry] = {}


def _key(platform_task_id: str | None) -> str:
    return str(platform_task_id or "").strip()


def register(
    platform_task_id: str,
    *,
    algorithm_task_id: str | None = None,
    run_id: str | None = None,
) -> threading.Event:
    """注册运行中任务；返回可被 Worker 轮询的 Event。"""
    kid = _key(platform_task_id)
    if not kid:
        raise ValueError("platform_task_id required for cancel register")
    with _lock:
        entry = _entries.get(kid)
        if entry is None:
            entry = _CancelEntry()
            _entries[kid] = entry
        if algorithm_task_id is not None:
            entry.algorithm_task_id = str(algorithm_task_id)
        if run_id is not None:
            entry.run_id = str(run_id)
        return entry.event


def get_entry(platform_task_id: str) -> dict[str, Any] | None:
    kid = _key(platform_task_id)
    if not kid:
        return None
    with _lock:
        entry = _entries.get(kid)
        if entry is None:
            return None
        return {
            "algorithm_task_id": entry.algorithm_task_id,
            "run_id": entry.run_id,
            "cancelled": entry.event.is_set(),
        }


def request_cancel(platform_task_id: str) -> bool:
    """置取消标志；若曾注册返回 True。"""
    kid = _key(platform_task_id)
    if not kid:
        return False
    with _lock:
        entry = _entries.get(kid)
        if entry is None:
            return False
        entry.event.set()
        return True


def is_cancelled(platform_task_id: str | None) -> bool:
    kid = _key(platform_task_id)
    if not kid:
        return False
    with _lock:
        entry = _entries.get(kid)
        return bool(entry and entry.event.is_set())


def raise_if_cancelled(platform_task_id: str | None) -> None:
    if is_cancelled(platform_task_id):
        raise AlgorithmCancelled(f"cancelled platformTaskId={platform_task_id}")


def clear(platform_task_id: str | None) -> None:
    kid = _key(platform_task_id)
    if not kid:
        return
    with _lock:
        _entries.pop(kid, None)


def publish_cancelled_event(
    *,
    platform_task_id: str,
    algorithm_type: str,
    algorithm_task_id: str | None = None,
    run_id: int | str | None = None,
    message: str = "cancelled",
) -> None:
    from common.algorithm_progress_bus import publish_algorithm_event

    publish_algorithm_event(
        type=algorithm_type,
        event="cancelled",
        platform_task_id=platform_task_id,
        algorithm_task_id=algorithm_task_id,
        message=message,
        payload={"runId": str(run_id)} if run_id is not None else None,
    )


def persist_busi_cancelled(*, run_id: int | str | None) -> None:
    if run_id is None:
        return
    try:
        rid = int(run_id)
    except (TypeError, ValueError):
        logger.warning("persist_busi_cancelled invalid run_id=%s", run_id)
        return
    try:
        from config.deps import get_pg_db
        from dao import busi_analysis_run_dao

        busi_analysis_run_dao.update_status(
            get_pg_db(),
            run_id=rid,
            status="cancelled",
            error_summary={"message": "cancelled", "stage": "cancel"},
        )
    except Exception as exc:
        logger.warning("persist_busi_cancelled failed run_id=%s: %s", run_id, exc)


def finish_cancelled(
    *,
    platform_task_id: str,
    algorithm_type: str,
    algorithm_task_id: str | None = None,
    run_id: int | str | None = None,
    message: str = "cancelled",
) -> None:
    """Worker 取消收尾：账本 cancelled → 发事件 → 清 registry。"""
    persist_busi_cancelled(run_id=run_id)
    try:
        publish_cancelled_event(
            platform_task_id=platform_task_id,
            algorithm_type=algorithm_type,
            algorithm_task_id=algorithm_task_id,
            run_id=run_id,
            message=message,
        )
    finally:
        clear(platform_task_id)
