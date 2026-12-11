"""卫星任务进度：存储门面 + progress_manager（本模块唯一出口）。

按 spring.cache.type 走 memory / redis；键前缀 satellite:progress:{task_id}。
其它模块只允许：
  from service.satellite_progress_store import progress_manager, require_satellite_progress_store
"""
from __future__ import annotations

import time
from typing import Any, MutableMapping

from common.app_cache import resolve_cache_backend_type
from common.task_progress_store import TaskProgressStore, get_progress_store
from model.enums.satellite import SatellitePipeline

KEY_PREFIX = "satellite:progress:"
MAX_LOGS_PER_TASK = 50


def progress_key(task_id: str) -> str:
    return f"{KEY_PREFIX}{task_id}"


def _now_str() -> str:
    return time.strftime("%H:%M:%S")


def _sat_on_create(task: MutableMapping[str, Any]) -> None:
    kwargs = dict(task.pop("_create_kwargs", None) or {})
    pipe = str(kwargs.get("pipeline") or "").strip().lower()
    initial_msg = (
        "任务已创建，准备 Sentinel-2 检索..."
        if pipe == SatellitePipeline.AUTO_RX.code
        else "任务已创建，准备解析影像数据..."
    )
    task["message"] = initial_msg
    task["logs"] = [{"time": _now_str(), "msg": initial_msg}]
    task["current_stage_idx"] = 0
    if pipe:
        task["pipeline"] = pipe


def _sat_on_update(task: MutableMapping[str, Any], stage: int | None) -> None:
    if stage is not None:
        task["current_stage_idx"] = int(stage)


def _sat_on_finish(task: MutableMapping[str, Any], _result: Any) -> None:
    task["message"] = "✅ 处方生成已完成！"
    task["current_stage_idx"] = 3


def _sat_on_fail(task: MutableMapping[str, Any], error_msg: str) -> None:
    task["message"] = f"❌ [异常中断] {error_msg}"


def require_satellite_progress_store() -> TaskProgressStore:
    """按 application 配置返回 TaskProgressStore（底层 AppCache）。"""
    from config.application_config import get_application_config

    ttl = int(get_application_config().progress_ttl_seconds)
    return get_progress_store(
        key_prefix=KEY_PREFIX,
        ttl_seconds=ttl,
        max_logs_per_task=MAX_LOGS_PER_TASK,
        on_create=_sat_on_create,
        on_update=_sat_on_update,
        on_finish=_sat_on_finish,
        on_fail=_sat_on_fail,
        logger_name="satellite_progress_store",
    )


def satellite_progress_cache_type() -> str:
    return resolve_cache_backend_type()


class ProgressManager:
    """编排侧统一进度 API；内部委托 require_satellite_progress_store()。"""

    def _store(self) -> TaskProgressStore:
        return require_satellite_progress_store()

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
