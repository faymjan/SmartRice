"""算法消息路由中心（Python）：命令入站按 type 分发，事件出站写 Stream + pubsub。"""
from __future__ import annotations

import json
import time
import uuid
from typing import Any, Callable

from common.logging_utils import get_logger

logger = get_logger("algorithm_message_router")

COMMANDS_STREAM = "smart-rice:algorithm:commands"
EVENTS_STREAM = "smart-rice:algorithm:events"
EVENTS_PUBSUB = "smart-rice:algorithm:events:pubsub"
COMMANDS_GROUP = "cg:algorithm-python"

Handler = Callable[[dict[str, Any]], None]
_HANDLERS: dict[str, Handler] = {}


def register_handler(message_type: str, handler: Handler) -> None:
    _HANDLERS[str(message_type)] = handler


def build_envelope(
    *,
    type: str,
    action: str,
    platform_task_id: str,
    algorithm_task_id: str | None = None,
    run_id: str | None = None,
    progress: int | None = None,
    message: str | None = None,
    stage: int | None = None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "messageId": uuid.uuid4().hex,
        "type": type,
        "action": action,
        "platformTaskId": str(platform_task_id),
        "algorithmTaskId": algorithm_task_id,
        "runId": run_id,
        "progress": progress,
        "message": message or "",
        "stage": stage,
        "payload": payload or {},
        "ts": int(time.time()),
    }


def validate_envelope(env: dict[str, Any]) -> None:
    for key in ("messageId", "type", "action", "platformTaskId", "ts"):
        if env.get(key) in (None, ""):
            raise ValueError(f"{key} required")


def dispatch_command(envelope: dict[str, Any]) -> None:
    validate_envelope(envelope)
    handler = _HANDLERS.get(str(envelope.get("type")))
    if handler is None:
        logger.warning("no python handler for type=%s", envelope.get("type"))
        return
    handler(envelope)


def emit_event(envelope: dict[str, Any]) -> bool:
    validate_envelope(envelope)
    body = json.dumps(envelope, ensure_ascii=False)
    try:
        from config.deps import get_redis_db

        client = get_redis_db().client
        client.xadd(EVENTS_STREAM, {"payload": body})
        try:
            client.publish(EVENTS_PUBSUB, body)
        except Exception:
            pass
        return True
    except Exception as exc:
        logger.debug("emit_event skipped: %s", exc)
        return False


def ensure_commands_group() -> None:
    try:
        from config.deps import get_redis_db

        client = get_redis_db().client
        try:
            client.xgroup_create(COMMANDS_STREAM, COMMANDS_GROUP, id="0", mkstream=True)
        except Exception:
            pass
    except Exception as exc:
        logger.debug("ensure_commands_group skipped: %s", exc)
