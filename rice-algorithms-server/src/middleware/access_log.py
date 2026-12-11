"""HTTP access diagnostics middleware（委托 common.logging_utils）。"""
from __future__ import annotations

import logging
from fastapi import FastAPI

from common.logging_utils import RequestContextLoggingMiddleware, setup_logging


def register_access_log_middleware(app: FastAPI, logger: logging.Logger | None = None) -> None:
    """注册全站统一访问日志中间件（request_id / 耗时 / UA / Referer / METRICS）。

    ``logger`` 参数保留以兼容旧调用方，实际日志由 common 中间件写入。
    """
    setup_logging()
    app.add_middleware(RequestContextLoggingMiddleware)
    if logger is not None:
        try:
            logger.debug("access log middleware registered (common.RequestContextLoggingMiddleware)")
        except Exception:
            pass
