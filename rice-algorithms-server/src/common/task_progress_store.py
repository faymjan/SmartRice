"""任务进度存储：业务语义一层，底层只调 AppCache CRUD。

域模块通过 ``get_progress_store`` / 各域 ``require_*_progress_store`` 获取实例；
禁止再按 memory/redis 分叉两套 ProgressStore。
"""
from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from typing import Any, Callable, Mapping, MutableMapping, Optional

from common.app_cache import AppCache, get_app_cache
from exception import BusinessException
from model.enums.common import RunStatus
from model.enums.error_code import ErrorCode

logger = logging.getLogger("task_progress_store")

OnCreateFn = Callable[[MutableMapping[str, Any]], None]
OnUpdateFn = Callable[[MutableMapping[str, Any], Optional[int]], None]
OnFinishFn = Callable[[MutableMapping[str, Any], Any], None]
OnFailFn = Callable[[MutableMapping[str, Any], str], None]


def _default_on_create(task: MutableMapping[str, Any]) -> None:
    if not task.get("message"):
        task["message"] = "任务已创建"
    if "logs" not in task:
        task["logs"] = [{"time": time.strftime("%H:%M:%S"), "msg": "任务已创建"}]


def _default_on_update(_task: MutableMapping[str, Any], _stage: int | None) -> None:
    return


def _default_on_finish(task: MutableMapping[str, Any], _result: Any) -> None:
    task["message"] = task.get("message") or "生成完成"


def _default_on_fail(task: MutableMapping[str, Any], error_msg: str) -> None:
    task["message"] = error_msg


class TaskProgressStore:
    """进度状态机；持久化全部经 AppCache.get/set/delete。"""

    def __init__(
        self,
        cache: AppCache,
        *,
        key_prefix: str,
        ttl_seconds: int = 3600,
        max_logs_per_task: int = 200,
        on_create: OnCreateFn | None = None,
        on_update: OnUpdateFn | None = None,
        on_finish: OnFinishFn | None = None,
        on_fail: OnFailFn | None = None,
        logger_name: str | None = None,
    ):
        if not key_prefix:
            raise ValueError("key_prefix 不能为空")
        self._cache = cache
        self._key_prefix = key_prefix
        self._ttl_seconds = max(60, int(ttl_seconds))
        self._max_logs_per_task = max(20, int(max_logs_per_task))
        self._on_create = on_create or _default_on_create
        self._on_update = on_update or _default_on_update
        self._on_finish = on_finish or _default_on_finish
        self._on_fail = on_fail or _default_on_fail
        self._log = logging.getLogger(logger_name or "task_progress_store")

    @property
    def cache_type(self) -> str:
        return self._cache.backend_type

    @property
    def backend(self) -> AppCache:
        return self._cache

    def progress_key(self, task_id: str) -> str:
        return f"{self._key_prefix}{task_id}"

    def _now_str(self) -> str:
        return time.strftime("%H:%M:%S")

    def _trim_logs(self, task: MutableMapping[str, Any]) -> None:
        logs = task.get("logs") or []
        if len(logs) > self._max_logs_per_task:
            task["logs"] = logs[-self._max_logs_per_task :]

    def _append_log(self, task: MutableMapping[str, Any], msg: str) -> None:
        logs = list(task.get("logs") or [])
        if not logs or logs[-1].get("msg") != msg:
            logs.append({"time": self._now_str(), "msg": msg})
            task["logs"] = logs
            self._trim_logs(task)

    def _save(self, task_id: str, task: Mapping[str, Any]) -> None:
        payload = json.dumps(dict(task), ensure_ascii=False, default=str)
        try:
            self._cache.set(self.progress_key(task_id), payload, ttl_seconds=self._ttl_seconds)
        except Exception as exc:
            self._log.error("写入进度失败 task_id=%s: %s", task_id, exc)
            raise BusinessException.of(
                ErrorCode.STORAGE_UNAVAILABLE,
                "写入任务进度失败。",
            ) from exc

    def _load(self, task_id: str) -> dict | None:
        try:
            raw = self._cache.get(self.progress_key(task_id))
        except Exception as exc:
            self._log.error("读取进度失败 task_id=%s: %s", task_id, exc)
            return None
        if raw is None:
            return None
        try:
            obj = json.loads(raw)
            return obj if isinstance(obj, dict) else None
        except Exception as exc:
            self._log.error("progress JSON 损坏 task_id=%s: %s", task_id, exc)
            return None

    def create_task(self, pipeline: str | None = None, **create_kwargs: Any) -> str:
        if pipeline is not None:
            create_kwargs = {**create_kwargs, "pipeline": pipeline}
        tid = uuid.uuid4().hex
        task: dict[str, Any] = {
            "progress": 0,
            "status": RunStatus.RUNNING.code,
            "message": "任务已创建",
            "logs": [],
            "result": None,
            "error": None,
            "start_time": time.time(),
            "finished_at": None,
            "run_id": None,
        }
        if create_kwargs:
            task["_create_kwargs"] = dict(create_kwargs)
        self._on_create(task)
        task.pop("_create_kwargs", None)
        if not task.get("logs"):
            self._append_log(task, str(task.get("message") or "任务已创建"))
        self._save(tid, task)
        return tid

    def update(
        self,
        tid: str,
        progress: int | None = None,
        message: str | None = None,
        stage: int | None = None,
        stage_idx: int | None = None,
        **_extra: Any,
    ) -> None:
        if stage is None and stage_idx is not None:
            stage = stage_idx
        if stage is None and "stage_idx" in _extra:
            try:
                stage = int(_extra["stage_idx"]) if _extra["stage_idx"] is not None else None
            except Exception:
                stage = None

        task = self._load(tid)
        if task is None:
            return
        if progress is not None:
            task["progress"] = max(0, min(100, int(progress)))
        if message:
            task["message"] = message
            self._append_log(task, message)
        self._on_update(task, stage)
        self._save(tid, task)

    def set_run_id(self, tid: str, run_id: int | str) -> None:
        task = self._load(tid)
        if task is None:
            raise BusinessException.of(ErrorCode.NOT_FOUND, "任务进度不存在，无法绑定 run_id。")
        task["run_id"] = str(run_id)
        self._save(tid, task)

    def finish(self, tid: str, result: Any) -> None:
        task = self._load(tid)
        if task is None:
            return
        task["progress"] = 100
        task["status"] = RunStatus.SUCCEEDED.code
        task["result"] = result
        task["finished_at"] = time.time()
        self._on_finish(task, result)
        self._append_log(task, str(task.get("message") or "生成完成"))
        self._save(tid, task)

    def fail(self, tid: str, error_msg: str) -> None:
        task = self._load(tid)
        if task is None:
            return
        task["status"] = RunStatus.FAILED.code
        task["error"] = error_msg
        task["finished_at"] = time.time()
        self._on_fail(task, error_msg)
        self._append_log(task, str(task.get("message") or error_msg))
        self._save(tid, task)

    def get(self, tid: str) -> dict | None:
        return self._load(tid)

    def attach_result_meta(self, tid: str, meta: dict) -> None:
        if not isinstance(meta, dict):
            return
        task = self._load(tid)
        if task is None:
            return
        cur = task.get("result")
        if not isinstance(cur, dict):
            cur = {}
        cur.update(meta)
        task["result"] = cur
        self._save(tid, task)

    def delete(self, tid: str) -> None:
        try:
            self._cache.delete(self.progress_key(tid))
        except Exception as exc:
            self._log.warning("删除进度失败 task_id=%s: %s", tid, exc)

    def cleanup(self, max_age_seconds: int | None = None) -> None:
        if max_age_seconds is not None:
            self._ttl_seconds = max(60, int(max_age_seconds))


_store_lock = threading.Lock()
_store_by_prefix: dict[str, TaskProgressStore] = {}


def reset_task_progress_stores_for_tests() -> None:
    with _store_lock:
        _store_by_prefix.clear()


def get_progress_store(
    *,
    key_prefix: str,
    ttl_seconds: int,
    max_logs_per_task: int,
    on_create,
    on_update,
    on_finish,
    on_fail,
    logger_name: str,
) -> TaskProgressStore:
    """按 key_prefix 懒加载；底层共用 get_app_cache()。"""
    with _store_lock:
        existing = _store_by_prefix.get(key_prefix)
        if existing is not None:
            return existing
        store = TaskProgressStore(
            get_app_cache(),
            key_prefix=key_prefix,
            ttl_seconds=ttl_seconds,
            max_logs_per_task=max_logs_per_task,
            on_create=on_create,
            on_update=on_update,
            on_finish=on_finish,
            on_fail=on_fail,
            logger_name=logger_name,
        )
        _store_by_prefix[key_prefix] = store
        logger.info(
            "TaskProgressStore ready prefix=%s cache=%s",
            key_prefix,
            store.cache_type,
        )
        return store
