"""Satellite runtime bootstrap: env, logging, RQ queue, static mounts."""
from __future__ import annotations

import logging
import os
import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Any

from fastapi.staticfiles import StaticFiles
from sklearn.exceptions import InconsistentVersionWarning

from config.satellite_config import APP_LOGGER_NAMESPACE, TASK_QUEUE_NAME, load_satellite_runtime_settings

if TYPE_CHECKING:
    from service.satellite_algorithm_service import SatelliteDeps


def init_satellite_env() -> None:
    from bootstrap.application_config import ensure_application_config_loaded

    server_root = Path(__file__).resolve().parents[2]
    ensure_application_config_loaded(server_root)


def enforce_fast_mode_policy() -> None:
    from config.application_config import get_application_config

    cfg = get_application_config()
    if not cfg.fast_mode:
        return
    app_env = cfg.env
    is_test_env = app_env in {"test", "testing"} or os.environ.get("PYTEST_CURRENT_TEST") is not None
    allow_mock = os.environ.get("ALLOW_FAST_MODE_MOCK", "0") == "1"
    if not (is_test_env and allow_mock):
        raise RuntimeError(
            "[FAST_MODE_FORBIDDEN] fast-mode=true 仅允许测试环境使用，且必须显式设置 ALLOW_FAST_MODE_MOCK=1。"
        )


def bootstrap_satellite_runtime() -> None:
    init_satellite_env()
    enforce_fast_mode_policy()
    warnings.filterwarnings("ignore", category=InconsistentVersionWarning)
    logging.basicConfig(level=logging.INFO)
    if os.environ.get("DEBUG_RASTERIO_SESSION_LOGS", "0") != "1":
        logging.getLogger("rasterio.session").setLevel(logging.WARNING)


def setup_task_queue():
    try:
        from redis import Redis  # type: ignore
        from rq import Queue  # type: ignore

        from config.application_config import get_application_config

        redis_cfg = get_application_config().redis
        redis_url = get_application_config().redis_url()
        if redis_url:
            redis_conn = Redis.from_url(redis_url)
        else:
            redis_conn = Redis(
                host=redis_cfg.host or "127.0.0.1",
                port=int(redis_cfg.port),
                db=int(redis_cfg.database),
                password=redis_cfg.password or None,
            )
        return Queue(
            TASK_QUEUE_NAME,
            connection=redis_conn,
            default_timeout=load_satellite_runtime_settings().rq_default_timeout,
        )
    except Exception as exc:
        logging.getLogger(APP_LOGGER_NAMESPACE).warning(
            "RQ not available, falling back to in-process execution: %s", exc
        )
        return None


def mount_satellite_static(app: Any, deps: SatelliteDeps) -> None:
    os.makedirs(os.path.join(deps.base_dir, "static"), exist_ok=True)
    os.makedirs(os.path.join(deps.base_dir, "web"), exist_ok=True)
    app.mount("/static", StaticFiles(directory=os.path.join(deps.base_dir, "static")), name="static")
    app.mount(
        deps.output_url_prefix.rstrip("/"),
        StaticFiles(directory=deps.output_base_str),
        name="out",
    )
