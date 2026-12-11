"""UAV 任务进度：存储门面 + progress_manager（本模块唯一出口）。

UAV 使用独立命名空间，禁止与 Satellite/RGB 共享回调或状态。
其它模块只允许：
  from service.uav_progress_store import progress_manager, require_uav_progress_store
"""
from __future__ import annotations

import time
from typing import Any, MutableMapping

from common.task_progress_store import TaskProgressStore, get_progress_store

KEY_PREFIX = "uav:progress:"
MAX_LOGS_PER_TASK = 50


def _now_str() -> str:
    return time.strftime("%H:%M:%S")


def _uav_on_create(task: MutableMapping[str, Any]) -> None:
    task.pop("_create_kwargs", None)
    initial_msg = "任务已创建，准备解析影像数据..."
    task["message"] = initial_msg
    task["logs"] = [{"time": _now_str(), "msg": initial_msg}]
    task["current_stage_idx"] = 0


def _uav_on_update(task: MutableMapping[str, Any], stage: int | None) -> None:
    if stage is not None:
        task["current_stage_idx"] = int(stage)


def _uav_on_finish(task: MutableMapping[str, Any], _result: Any) -> None:
    task["message"] = "✅ 处方生成已完成！"
    task["current_stage_idx"] = 3


def _uav_on_fail(task: MutableMapping[str, Any], error_msg: str) -> None:
    task["message"] = f"❌ [异常中断] {error_msg}"


def require_uav_progress_store() -> TaskProgressStore:
    """按 application 配置返回 TaskProgressStore（底层 AppCache）。"""
    from config.application_config import get_application_config

    ttl = int(get_application_config().progress_ttl_seconds)
    return get_progress_store(
        key_prefix=KEY_PREFIX,
        ttl_seconds=ttl,
        max_logs_per_task=MAX_LOGS_PER_TASK,
        on_create=_uav_on_create,
        on_update=_uav_on_update,
        on_finish=_uav_on_finish,
        on_fail=_uav_on_fail,
        logger_name="uav_progress_store",
    )


class ProgressManager:
    """编排侧统一进度 API；内部委托 require_uav_progress_store()。"""

    def _store(self) -> TaskProgressStore:
        return require_uav_progress_store()

    @property
    def cache_type(self) -> str:
        return self._store().cache_type

    def create_task(self, pipeline: str | None = None) -> str:
        return self._store().create_task(pipeline=pipeline)

    def update(
        self,
        tid: str,
        progress: int | None = None,
        message: str | None = None,
        stage_idx: int | None = None,
    ) -> None:
        self._store().update(tid, progress=progress, message=message, stage_idx=stage_idx)

    def finish(self, tid: str, result: dict) -> None:
        self._store().finish(tid, result)

    def fail(self, tid: str, error_msg: str) -> None:
        self._store().fail(tid, error_msg)

    def get(self, tid: str) -> dict | None:
        return self._store().get(tid)

    def set_run_id(self, tid: str, run_id: int | str) -> None:
        self._store().set_run_id(tid, run_id)

    def cleanup(self, max_age_seconds: int = 3600) -> None:
        self._store().cleanup(max_age_seconds=max_age_seconds)


progress_manager = ProgressManager()
