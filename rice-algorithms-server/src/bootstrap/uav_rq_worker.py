"""UAV RQ SimpleWorker entry.

Windows 须使用 ``SimpleWorker``（默认 RQ Worker 依赖 fork，Windows 不可用）。
队列名默认 ``uav_rx``。
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path


def _server_root() -> Path:
    return Path(__file__).resolve().parents[2]


def bootstrap_worker_runtime() -> str:
    root = _server_root()
    src_root = root / "src"
    if str(src_root) not in sys.path:
        sys.path.insert(0, str(src_root))

    from bootstrap.application_config import load_application_config
    from bootstrap.gdal_proj_env import ensure_gdal_proj_env
    from bootstrap.uav_runtime import bootstrap_uav_runtime

    ensure_gdal_proj_env()
    load_application_config(root)
    bootstrap_uav_runtime()

    import service.uav_algorithm_service  # noqa: F401
    from config.uav_config import TASK_QUEUE_NAME
    from service.uav_algorithm_service import (  # noqa: F401
        run_task_generate_prescription,
    )

    return TASK_QUEUE_NAME


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    queue_name = bootstrap_worker_runtime()

    from common.secret_mask import mask_redis_url
    from config.application_config import get_application_config

    redis_url = get_application_config().redis_url()
    if not redis_url:
        raise RuntimeError("Redis 未配置：请在 application.yml 设置 spring.data.redis")

    import redis
    from rq import Queue
    from rq.worker import SimpleWorker

    conn = redis.Redis.from_url(redis_url, decode_responses=False)
    conn.ping()
    queue = Queue(name=queue_name, connection=conn)
    print(
        f"[UAV-RQ] listening on {queue_name!r}, queue_len={queue.count}, "
        f"redis={mask_redis_url(redis_url)}"
    )
    worker = SimpleWorker([queue], connection=conn)
    worker.work(logging_level="INFO")


if __name__ == "__main__":
    main()
