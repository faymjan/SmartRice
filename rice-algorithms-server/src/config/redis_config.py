"""
Redis 客户端配置。

连接参数来自 ApplicationConfig（application.yml → spring.data.redis），禁止硬编码密钥。
"""
from __future__ import annotations

from typing import Any, Optional
from urllib.parse import urlparse


def load_redis_settings() -> dict[str, Any] | None:
    """从 ApplicationConfig 组装 Redis 连接参数；不足则返回 None。"""
    from config.application_config import get_application_config

    redis = get_application_config().redis
    url = (redis.url or "").strip() or redis.resolved_url()
    password = (redis.password or "") or None
    if url:
        return {"url": url, "password": password}

    host = (redis.host or "").strip()
    if not host:
        return None
    return {
        "host": host,
        "port": int(redis.port),
        "db": int(redis.database),
        "password": password,
        "socket_timeout": redis.socket_timeout_sec(),
    }


def _url_has_password(url: str) -> bool:
    try:
        parsed = urlparse(url)
        # redis://:pass@host 或 redis://user:pass@host
        return bool(parsed.password)
    except Exception:
        return False


def _decode_settings_summary(settings: dict[str, Any]) -> str:
    if "url" in settings:
        parsed = urlparse(settings["url"])
        return f"{parsed.hostname}:{parsed.port or 6379}/{parsed.path.lstrip('/') or '0'}"
    return f"{settings.get('host')}:{settings.get('port')}/{settings.get('db')}"


class RedisDBConfig:
    """
    Redis 连接封装（redis-py）。

    - `client`：底层 Redis 实例（decode_responses=True）
    - 提供常用 get/set/delete/ping，复杂操作可直接用 `.client`
    """

    def __init__(self, *, url: str | None = None, host: str | None = None,
                 port: int = 6379, db: int = 0, password: str | None = None,
                 socket_timeout: float = 5.0, socket_connect_timeout: float = 5.0):
        try:
            import redis
        except ImportError as exc:
            raise RuntimeError("使用 RedisDBConfig 需要安装 redis 包") from exc

        self._settings_label = ""
        if url:
            # URL 无鉴权段时，允许用 REDIS_PASSWORD / 显式 password 补齐
            kwargs: dict[str, Any] = {
                "decode_responses": True,
                "socket_timeout": socket_timeout,
                "socket_connect_timeout": socket_connect_timeout,
                # Keep compatibility with the local Redis-compatible runtime,
                # which implements RESP2 but does not support HELLO/RESP3.
                "protocol": 2,
            }
            if password and not _url_has_password(url):
                kwargs["password"] = password
            self._client = redis.Redis.from_url(url, **kwargs)
            self._settings_label = _decode_settings_summary({"url": url})
        else:
            if not host:
                raise ValueError("Redis 需要 url 或 host")
            self._client = redis.Redis(
                host=host,
                port=port,
                db=db,
                password=password,
                decode_responses=True,
                socket_timeout=socket_timeout,
                socket_connect_timeout=socket_connect_timeout,
                protocol=2,
            )
            self._settings_label = _decode_settings_summary(
                {"host": host, "port": port, "db": db}
            )

    @classmethod
    def from_config(cls) -> "RedisDBConfig":
        settings = load_redis_settings()
        if settings is None:
            raise RuntimeError(
                "Redis 配置缺失：请在 application.yml 配置 spring.data.redis"
            )
        timeout = float(settings.get("socket_timeout") or 5.0)
        if "url" in settings:
            return cls(
                url=settings["url"],
                password=settings.get("password"),
                socket_timeout=timeout,
                socket_connect_timeout=timeout,
            )
        return cls(
            host=settings["host"],
            port=settings["port"],
            db=settings["db"],
            password=settings.get("password"),
            socket_timeout=timeout,
            socket_connect_timeout=timeout,
        )

    @property
    def client(self) -> Any:
        """底层 redis.Redis 客户端。"""
        return self._client

    def ping(self) -> bool:
        return bool(self._client.ping())

    def get(self, key: str) -> Optional[str]:
        return self._client.get(key)

    def set(self, key: str, value: str, ex: int | None = None) -> bool:
        return bool(self._client.set(key, value, ex=ex))

    def delete(self, *keys: str) -> int:
        if not keys:
            return 0
        return int(self._client.delete(*keys))

    def exists(self, *keys: str) -> int:
        if not keys:
            return 0
        return int(self._client.exists(*keys))

    def close(self) -> None:
        try:
            self._client.close()
        except Exception:
            pass

    def __repr__(self) -> str:
        return f"RedisDBConfig({self._settings_label})"
