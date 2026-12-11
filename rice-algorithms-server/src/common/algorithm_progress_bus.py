"""算法进度事件总线：Python → Redis Pub/Sub → Java → SSE。

频道与 envelope 与 Java ``AlgorithmProgressBus`` 对齐，供 RGB/卫星/UAV 等复用。
"""
from __future__ import annotations

import json
import time
from typing import Any

from common.logging_utils import get_logger

logger = get_logger("algorithm_progress_bus")

# 与 Java RedisKeys.ALGORITHM_PROGRESS_CHANNEL 一致（方案 A：pubsub）
CHANNEL = "smart-rice:algorithm:events:pubsub"

ALGORITHM_COMMANDS_STREAM = "smart-rice:algorithm:commands"
ALGORITHM_EVENTS_STREAM = "smart-rice:algorithm:events"
ALGORITHM_COMMANDS_GROUP = "cg:algorithm-python"

TYPE_RGB_PRESCRIPTION = "rgb_prescription"
TYPE_SATELLITE_PRESCRIPTION = "satellite_prescription"
TYPE_UAV_PRESCRIPTION = "uav_prescription"


def publish_algorithm_event(
    *,
    type: str,
    event: str,
    platform_task_id: str | None,
    algorithm_task_id: str | None = None,
    progress: int | None = None,
    message: str | None = None,
    stage: int | None = None,
    payload: dict[str, Any] | None = None,
) -> bool:
    """向 Redis 发布一条算法进度/终态事件。失败只打日志，不打断主流程。"""
    if not platform_task_id:
        return False
    import uuid

    payload = payload or {}
    run_id = payload.get("runId") or payload.get("run_id")
    body = {
        "messageId": uuid.uuid4().hex,
        "type": str(type),
        # action：Router/Strategy；event：SSE 兼容字段（同值）
        "action": str(event),
        "event": str(event),
        "platformTaskId": str(platform_task_id),
        "algorithmTaskId": str(algorithm_task_id) if algorithm_task_id else None,
        "runId": str(run_id) if run_id is not None else None,
        "progress": int(progress) if progress is not None else None,
        "message": message or "",
        "stage": stage,
        "ts": int(time.time()),
        "payload": payload,
    }
    try:
        from config.deps import get_redis_db

        client = get_redis_db().client
        raw = json.dumps(body, ensure_ascii=False)
        client.publish(CHANNEL, raw)
        # 方案 A：旁路 pubsub + Stream 双写，便于新栈 events 消费组回放
        try:
            client.xadd(ALGORITHM_EVENTS_STREAM, {"payload": raw})
        except Exception:
            pass
        return True
    except Exception as exc:
        logger.debug("algorithm progress publish skipped: %s", exc)
        return False
