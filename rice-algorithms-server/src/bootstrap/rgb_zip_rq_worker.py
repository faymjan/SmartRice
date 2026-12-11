"""RGB ZIP RQ SimpleWorker（可选，默认不需要）。

默认 ZIP 在算法主进程内 daemon 线程执行。仅当环境变量 ``USE_RGB_ZIP_RQ=1``
时才会入队 ``rgb_zip``，此时才需要启动本 worker。

Windows 须使用 ``SimpleWorker``（默认 RQ Worker 依赖 fork，Windows 不可用）。

启动示例（在 rice-algorithms-server 目录）::

    $env:USE_RGB_ZIP_RQ="1"
    python -m bootstrap.rgb_zip_rq_worker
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

    ensure_gdal_proj_env()
    load_application_config(root)

    # 确保 job 函数可被 RQ 反序列化导入
    import service.rgb_zip_package_service  # noqa: F401
    from service.rgb_zip_package_service import QUEUE_NAME, run_zip_package_job  # noqa: F401

    return QUEUE_NAME


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    queue_name = bootstrap_worker_runtime()

    from config.application_config import get_application_config
    from redis import Redis
    from rq import Queue
    from rq.worker import SimpleWorker

    url = get_application_config().redis_url()
    if not url:
        raise SystemExit("Redis URL 未配置，无法启动 rgb_zip worker")

    conn = Redis.from_url(url, decode_responses=False)
    queue = Queue(name=queue_name, connection=conn)
    worker = SimpleWorker([queue], connection=conn)
    logging.getLogger(__name__).info("rgb_zip SimpleWorker listening on queue=%s", queue_name)
    worker.work(with_scheduler=False)


if __name__ == "__main__":
    main()
