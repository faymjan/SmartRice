"""消费 smart-rice:algorithm:commands，按 type 路由到 handlers。

默认随 FastAPI 主进程后台线程启动（见 ``main.py`` lifespan）。
也可单独进程运行（运维拆分时）：

  python -m common.algorithm_commands_worker
"""
from __future__ import annotations

import json
import logging
import socket
import threading
import time
import uuid
from typing import Optional

from common.algorithm_message_router import (
    COMMANDS_GROUP,
    COMMANDS_STREAM,
    dispatch_command,
    ensure_commands_group,
)
from common.logging_utils import get_logger

# 注册 handlers（import 副作用）
import common.handlers.rgb_command_handler  # noqa: F401
import common.handlers.satellite_command_handler  # noqa: F401
import common.handlers.uav_command_handler  # noqa: F401

logger = get_logger("algorithm_commands_worker")

_stop_event = threading.Event()
_worker_thread: Optional[threading.Thread] = None
_lock = threading.Lock()


def _consumer_name() -> str:
    return f"py:{socket.gethostname()}:{uuid.uuid4().hex[:8]}"


def run_forever(poll_seconds: float = 1.0, *, stop_event: threading.Event | None = None) -> None:
    """阻塞消费循环。``stop_event`` 置位后尽快退出。"""
    stop = stop_event or _stop_event
    ensure_commands_group()
    name = _consumer_name()
    logger.info("commands worker started consumer=%s stream=%s", name, COMMANDS_STREAM)
    from config.deps import get_redis_db

    client = get_redis_db().client
    while not stop.is_set():
        try:
            rows = client.xreadgroup(
                COMMANDS_GROUP,
                name,
                {COMMANDS_STREAM: ">"},
                count=10,
                block=int(poll_seconds * 1000),
            )
            if not rows:
                continue
            for _stream, messages in rows:
                for msg_id, fields in messages:
                    if stop.is_set():
                        return
                    raw = fields.get("payload") or fields.get(b"payload")
                    if isinstance(raw, bytes):
                        raw = raw.decode("utf-8")
                    if not raw:
                        client.xack(COMMANDS_STREAM, COMMANDS_GROUP, msg_id)
                        continue
                    try:
                        envelope = json.loads(raw)
                        dispatch_command(envelope)
                    except Exception:
                        logger.exception("dispatch command failed id=%s", msg_id)
                    finally:
                        client.xack(COMMANDS_STREAM, COMMANDS_GROUP, msg_id)
        except Exception:
            if stop.is_set():
                break
            logger.exception("commands worker loop error")
            time.sleep(poll_seconds)
    logger.info("commands worker stopped consumer=%s", name)


def start_commands_worker(*, poll_seconds: float = 1.0) -> None:
    """在后台守护线程中启动消费（幂等；已运行则忽略）。"""
    global _worker_thread
    with _lock:
        if _worker_thread is not None and _worker_thread.is_alive():
            logger.info("commands worker already running, skip start")
            return
        _stop_event.clear()
        thread = threading.Thread(
            target=run_forever,
            kwargs={"poll_seconds": poll_seconds, "stop_event": _stop_event},
            name="algorithm-commands-worker",
            daemon=True,
        )
        _worker_thread = thread
        thread.start()
        logger.info("commands worker thread started")


def stop_commands_worker(*, join_timeout: float = 3.0) -> None:
    """请求停止后台消费线程。"""
    global _worker_thread
    with _lock:
        _stop_event.set()
        thread = _worker_thread
        _worker_thread = None
    if thread is None:
        return
    thread.join(timeout=join_timeout)
    if thread.is_alive():
        logger.warning("commands worker thread did not exit within %.1fs", join_timeout)
    else:
        logger.info("commands worker thread joined")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_forever()
