"""全站内存滑动窗口限流（配置：spring.application.rate-limit）。"""
from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, Tuple

from exception.business_exception import BusinessException
from exception.error_code import ErrorCode


@dataclass
class _SlidingWindow:
    window_seconds: int
    limit: int
    hits: Deque[float]

    def allow(self, now: float) -> bool:
        cutoff = now - self.window_seconds
        while self.hits and self.hits[0] <= cutoff:
            self.hits.popleft()
        if len(self.hits) >= self.limit:
            return False
        self.hits.append(now)
        return True


class _InMemoryRateLimiter:
    def __init__(self) -> None:
        self._buckets: Dict[Tuple[str, str], _SlidingWindow] = {}

    def check(self, *, key: str, scope: str, limit: int, window_seconds: int) -> None:
        now = time.time()
        bucket_key = (scope, key)
        b = self._buckets.get(bucket_key)
        if b is None or b.window_seconds != window_seconds or b.limit != limit:
            b = _SlidingWindow(window_seconds=window_seconds, limit=limit, hits=deque())
            self._buckets[bucket_key] = b
        if not b.allow(now):
            raise BusinessException.of(ErrorCode.RATE_LIMIT, "Rate limit exceeded", http_status=429)


_LIMITER = _InMemoryRateLimiter()


def _should_exempt(path: str, exempt: tuple[str, ...]) -> bool:
    if path in exempt:
        return True
    return any(
        path.startswith(p.rstrip("/") + "/")
        for p in exempt
        if p not in ("/", "")
    )


def _is_heavy_path(path: str, markers: tuple[str, ...]) -> bool:
    for marker in markers:
        m = (marker or "").strip()
        if not m:
            continue
        if path.endswith(m) or (m.rstrip("/") + "/") in path:
            return True
    return False


def enforce_rate_limits(*, client_ip: str, path: str) -> None:
    """按 application.yml ``spring.application.rate-limit`` 执行限流。"""
    from config.application_config import get_application_config

    rl = get_application_config().application.rate_limit
    if not rl.enabled:
        return
    if _should_exempt(path, rl.exempt_paths):
        return

    ip = (client_ip or "unknown").strip() or "unknown"
    limit_for_ip = (
        rl.heavy_ip_per_min if _is_heavy_path(path, rl.heavy_path_markers) else rl.ip_per_min
    )
    _LIMITER.check(key=ip, scope="ip", limit=limit_for_ip, window_seconds=60)
    _LIMITER.check(key="_global", scope="global", limit=rl.global_per_min, window_seconds=60)
