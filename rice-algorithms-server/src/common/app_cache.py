"""通用应用缓存 CRUD（spring.cache.type → memory | redis）。

全站唯一入口::

    from common.app_cache import get_app_cache

禁止业务域再各自实现一套 memory/redis 切换。
连接参数：``spring.data.redis``（经 ``config.deps.get_redis_db``）。
默认 TTL：``spring.cache.progress-ttl-seconds``。
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Protocol, runtime_checkable

logger = logging.getLogger("app_cache")

_lock = threading.Lock()
_instance: "AppCache | None" = None


@runtime_checkable
class AppCache(Protocol):
    @property
    def backend_type(self) -> str: ...

    def get(self, key: str) -> str | None: ...

    def set(self, key: str, value: str, *, ttl_seconds: int | None = None) -> None: ...

    def delete(self, key: str) -> None: ...

    def exists(self, key: str) -> bool: ...


class MemoryAppCache:
    """进程内 KV；带过期时间。"""

    def __init__(self, *, default_ttl_seconds: int) -> None:
        self._default_ttl = max(60, int(default_ttl_seconds))
        self._lock = threading.RLock()
        # key -> (value, expire_at_or_None)
        self._data: dict[str, tuple[str, float | None]] = {}

    @property
    def backend_type(self) -> str:
        return "memory"

    def _purge_unlocked(self, key: str) -> None:
        item = self._data.get(key)
        if item is None:
            return
        _val, exp = item
        if exp is not None and time.time() >= exp:
            self._data.pop(key, None)

    def get(self, key: str) -> str | None:
        with self._lock:
            self._purge_unlocked(key)
            item = self._data.get(key)
            return None if item is None else item[0]

    def set(self, key: str, value: str, *, ttl_seconds: int | None = None) -> None:
        ttl = self._default_ttl if ttl_seconds is None else max(1, int(ttl_seconds))
        expire_at = time.time() + ttl
        with self._lock:
            self._data[key] = (value, expire_at)

    def delete(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)

    def exists(self, key: str) -> bool:
        return self.get(key) is not None


class RedisAppCache:
    """Redis KV；委托 config.deps.get_redis_db。"""

    def __init__(self, *, default_ttl_seconds: int) -> None:
        from config.deps import get_redis_db

        self._default_ttl = max(60, int(default_ttl_seconds))
        self._redis = get_redis_db()
        if not self._redis.ping():
            raise RuntimeError("Redis ping failed")

    @property
    def backend_type(self) -> str:
        return "redis"

    def get(self, key: str) -> str | None:
        return self._redis.get(key)

    def set(self, key: str, value: str, *, ttl_seconds: int | None = None) -> None:
        ttl = self._default_ttl if ttl_seconds is None else max(1, int(ttl_seconds))
        ok = self._redis.set(key, value, ex=ttl)
        if not ok:
            raise RuntimeError(f"Redis SET failed key={key}")

    def delete(self, key: str) -> None:
        self._redis.delete(key)

    def exists(self, key: str) -> bool:
        return bool(self._redis.exists(key))


def resolve_cache_backend_type() -> str:
    """返回规范化后的 ``memory`` 或 ``redis``（读 spring.cache.type）。"""
    from config.application_config import get_application_config

    return get_application_config().progress_cache_type


def reset_app_cache_for_tests() -> None:
    """仅测试用：清空单例。"""
    global _instance
    with _lock:
        _instance = None


def get_app_cache() -> AppCache:
    """按 spring.cache.type 懒加载进程内单例。"""
    global _instance
    with _lock:
        if _instance is not None:
            return _instance

        from config.application_config import get_application_config

        cfg = get_application_config()
        backend = resolve_cache_backend_type()
        ttl = int(cfg.progress_ttl_seconds)
        if backend == "redis":
            _instance = RedisAppCache(default_ttl_seconds=ttl)
            logger.info("AppCache backend=redis default_ttl=%s", ttl)
        else:
            _instance = MemoryAppCache(default_ttl_seconds=ttl)
            logger.info("AppCache backend=memory default_ttl=%s", ttl)
        return _instance
