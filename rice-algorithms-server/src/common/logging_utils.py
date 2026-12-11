"""全站唯一日志工具（request_id / Timer / 任务目录文件日志 / 访问中间件）。

业务与算法一律::

    from common.logging_utils import get_logger, setup_logging, setup_logger

禁止再维护 ``algorithm/*/log_utils`` 或域内重复 setup。
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Optional

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

# 算法侧统一命名空间（替代历史硬编码 nyygfx）
ALGORITHM_LOGGER_NAME = "rice.algorithms"


def _log_level() -> str:
    try:
        from config.application_config import get_application_config

        return str(get_application_config().logging.root_level).upper()
    except Exception:
        return "INFO"


LOG_LEVEL = _log_level()

_TASK_FILE_FORMAT = logging.Formatter(
    "[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


class _SafeFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        if not hasattr(record, "request_id"):
            record.__dict__["request_id"] = "-"
        return super().format(record)


def setup_logging() -> None:
    """配置 root logging（幂等，避免 reload 重复 handler）。"""
    root = logging.getLogger()
    if root.handlers:
        return

    root.setLevel(LOG_LEVEL)
    handler = logging.StreamHandler()
    handler.setFormatter(
        _SafeFormatter(
            fmt="%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    root.addHandler(handler)


class JsonLogAdapter(logging.LoggerAdapter):
    """注入 request_id 的 LoggerAdapter。"""

    def process(self, msg, kwargs):
        extra = kwargs.get("extra") or {}
        base = self.extra.copy() if isinstance(self.extra, dict) else {}
        base.update(extra)
        kwargs["extra"] = base
        return msg, kwargs


def new_request_id() -> str:
    return uuid.uuid4().hex


def scrub_payload(payload: Any, *, max_len: int = 2000) -> str:
    """日志用 payload 摘要：紧凑 JSON + 截断。"""
    try:
        s = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str)
    except Exception:
        s = str(payload)
    if len(s) > max_len:
        return s[:max_len] + "...<truncated>"
    return s


class Timer:
    """简单耗时计时器（毫秒）。"""

    def __init__(self) -> None:
        self._t0 = time.perf_counter()

    def ms(self) -> float:
        return (time.perf_counter() - self._t0) * 1000.0


def get_logger(name: str, request_id: Optional[str] = None) -> JsonLogAdapter:
    """取带 request_id 的模块 logger（HTTP / service 默认入口）。"""
    base = logging.getLogger(name)
    return JsonLogAdapter(base, {"request_id": request_id or "-"})


def setup_logger(
    output_dir: Optional[str] = None,
    level: int = logging.INFO,
    *,
    name: str = ALGORITHM_LOGGER_NAME,
    propagate: bool = False,
) -> logging.Logger:
    """算法/任务 logger：可选写入 ``{output_dir}/analysis.log``（幂等加 handler）。

    取代域内 ``log_utils.setup_logger`` 与卫星 prescription 内联 setup。
    """
    setup_logging()
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = propagate

    has_console = any(
        isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler)
        for h in logger.handlers
    )
    if not has_console:
        console = logging.StreamHandler()
        console.setFormatter(
            _SafeFormatter(
                fmt="%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )
        logger.addHandler(console)

    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        log_path = os.path.abspath(os.path.join(output_dir, "analysis.log"))
        exists = any(
            isinstance(h, logging.FileHandler)
            and os.path.abspath(getattr(h, "baseFilename", "")) == log_path
            for h in logger.handlers
        )
        if not exists:
            file_handler = logging.FileHandler(log_path, encoding="utf-8")
            file_handler.setFormatter(_TASK_FILE_FORMAT)
            logger.addHandler(file_handler)

    return logger


def safe_int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except Exception:
        return default


@dataclass
class PathStats:
    count: int = 0
    errors: int = 0
    total_ms: float = 0.0
    max_ms: float = 0.0

    def observe(self, duration_ms: float, is_error: bool) -> None:
        self.count += 1
        if is_error:
            self.errors += 1
        self.total_ms += duration_ms
        if duration_ms > self.max_ms:
            self.max_ms = duration_ms

    @property
    def avg_ms(self) -> float:
        return (self.total_ms / self.count) if self.count else 0.0


class InMemoryMetrics:
    """进程内路径耗时指标（无外部依赖）。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started_at = time.time()
        self._paths: dict[str, PathStats] = {}

    def observe(self, path: str, duration_ms: float, status_code: int | None = None) -> None:
        is_error = bool(status_code and status_code >= 400)
        with self._lock:
            st = self._paths.get(path)
            if st is None:
                st = PathStats()
                self._paths[path] = st
            st.observe(duration_ms, is_error=is_error)

    def snapshot(self) -> dict:
        with self._lock:
            paths = {
                p: {
                    "count": st.count,
                    "errors": st.errors,
                    "avg_ms": round(st.avg_ms, 2),
                    "max_ms": round(st.max_ms, 2),
                }
                for p, st in self._paths.items()
            }
        return {
            "uptime_s": int(time.time() - self._started_at),
            "paths": paths,
        }


METRICS = InMemoryMetrics()


class RequestContextLoggingMiddleware(BaseHTTPMiddleware):
    """request_id + 访问摘要（含 UA/Referer）+ 轻量 METRICS + X-Request-Id。"""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = request.headers.get("X-Request-Id") or new_request_id()
        request.state.request_id = request_id

        logger = get_logger("api", request_id=request_id)
        t = Timer()

        try:
            logger.info(
                "request_start method=%s path=%s query=%s",
                request.method,
                request.url.path,
                request.url.query,
            )
        except Exception:
            pass

        try:
            response = await call_next(request)
        except Exception as e:
            logger.exception("request_error path=%s err=%s", request.url.path, e)
            raise

        try:
            response.headers["X-Request-Id"] = request_id
        except Exception:
            pass

        duration_ms = t.ms()
        status = getattr(response, "status_code", None)
        try:
            METRICS.observe(request.url.path, duration_ms, status_code=status)
        except Exception:
            pass

        extra_kv = ""
        try:
            variety = getattr(request.state, "planting_variety", None)
            target = getattr(request.state, "target_yield", None)
            if variety is not None:
                extra_kv += f" variety={variety}"
            if target is not None:
                extra_kv += f" targetYield={target}"
        except Exception:
            extra_kv = ""

        ua = request.headers.get("user-agent", "")
        ref = request.headers.get("referer", "")
        logger.info(
            "request_end method=%s path=%s status=%s duration_ms=%.2f ua=%r referer=%r%s",
            request.method,
            request.url.path,
            status if status is not None else "-",
            duration_ms,
            ua,
            ref,
            extra_kv,
        )
        return response


async def extract_payload_for_logging(request: Request):
    """可选：读 JSON 一次并写入 state.payload_summary。"""
    try:
        data = await request.json()
        request.state.payload_summary = scrub_payload(data)
        return data
    except Exception:
        return None
