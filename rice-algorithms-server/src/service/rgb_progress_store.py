"""RGB 任务进度：按 spring.cache.type 走 memory / redis。

键前缀 ``rgb:progress:{task_id}``。其它模块只允许::

    from service.rgb_progress_store import require_rgb_progress_store
"""
from __future__ import annotations

import time
from typing import Any, MutableMapping

from common.task_progress_store import TaskProgressStore, get_progress_store
from model.enums.common import StageStatus
from model.enums.rgb import RgbStageName

KEY_PREFIX = "rgb:progress:"
MAX_LOGS_PER_TASK = 200


def progress_key(task_id: str) -> str:
    return f"{KEY_PREFIX}{task_id}"


def _now_str() -> str:
    return time.strftime("%H:%M:%S")


def _rgb_on_create(task: MutableMapping[str, Any]) -> None:
    task["message"] = "任务已创建"
    task["logs"] = [{"time": _now_str(), "msg": "任务已创建，准备解析影像数据..."}]
    task["stages"] = RgbStageName.default_pipeline()
    task["current_stage"] = 0


def _rgb_on_update(task: MutableMapping[str, Any], stage: int | None) -> None:
    if stage is None:
        return
    stages = task.get("stages")
    if not isinstance(stages, list) or len(stages) != 4:
        stages = RgbStageName.default_pipeline()
        task["stages"] = stages
    try:
        sidx = max(0, min(3, int(stage)))
    except Exception:
        return
    for idx in range(4):
        if idx < sidx:
            stages[idx]["status"] = StageStatus.FINISH.code
        elif idx == sidx:
            stages[idx]["status"] = StageStatus.PROCESS.code
        elif stages[idx].get("status") not in {StageStatus.ERROR.code}:
            stages[idx]["status"] = StageStatus.WAIT.code
    task["current_stage"] = sidx


def _rgb_on_finish(task: MutableMapping[str, Any], _result: Any) -> None:
    stages = task.get("stages")
    if isinstance(stages, list):
        for s in stages:
            if isinstance(s, dict):
                s["status"] = StageStatus.FINISH.code
    task["message"] = "✅ 诊断任务圆满完成"


def _rgb_on_fail(task: MutableMapping[str, Any], error_msg: str) -> None:
    task["message"] = f"❌ 任务异常终止: {error_msg}"
    stages = task.get("stages")
    cur = task.get("current_stage")
    if isinstance(stages, list) and isinstance(cur, int) and 0 <= cur < len(stages):
        stages[cur]["status"] = StageStatus.ERROR.code


def require_rgb_progress_store() -> TaskProgressStore:
    """按 application.yml ``spring.cache.type`` 返回 TaskProgressStore（底层 AppCache）。"""
    from config.application_config import get_application_config

    ttl = int(get_application_config().progress_ttl_seconds)
    return get_progress_store(
        key_prefix=KEY_PREFIX,
        ttl_seconds=ttl,
        max_logs_per_task=MAX_LOGS_PER_TASK,
        on_create=_rgb_on_create,
        on_update=_rgb_on_update,
        on_finish=_rgb_on_finish,
        on_fail=_rgb_on_fail,
        logger_name="rgb_progress_store",
    )