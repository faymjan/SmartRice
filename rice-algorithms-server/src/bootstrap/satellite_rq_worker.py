"""Satellite RQ SimpleWorker entry.

Windows 须使用 ``SimpleWorker``（默认 RQ Worker 依赖 fork，Windows 不可用）。
队列名默认 ``smart_crop``。

主进程 ``scripts/run.ps1`` 只启动 Redis commands Stream 消费，**不会**消费本队列。
默认主进程走同进程线程（``USE_SATELLITE_RQ`` 未开）。
仅当生产显式 ``USE_SATELLITE_RQ=1`` 时才需要本进程消费 ``smart_crop``。
"""
from __future__ import annotations

import logging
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
    from bootstrap.satellite_runtime import init_satellite_env

    ensure_gdal_proj_env()
    load_application_config(root)
    init_satellite_env()

    # 确保 job 反序列化能找到入口函数
    import service.satellite_rx_service  # noqa: F401
    from config.satellite_config import TASK_QUEUE_NAME
    from service.satellite_rx_service import run_task_auto_rx  # noqa: F401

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
        f"[SAT-RQ] listening on {queue_name!r}, queue_len={queue.count}, "
        f"redis={mask_redis_url(redis_url)}"
    )
    worker = SimpleWorker([queue], connection=conn)
    worker.work(logging_level="INFO")


if __name__ == "__main__":
    main()
