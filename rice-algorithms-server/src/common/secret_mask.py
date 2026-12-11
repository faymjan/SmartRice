"""敏感连接串脱敏（日志 / Worker 输出）。"""
from __future__ import annotations

from urllib.parse import urlparse


def mask_redis_url(url: str) -> str:
    """redis://:pass@host:port/db → redis://host:port/db（去掉账号密码）。"""
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        parsed = urlparse(raw)
        host = parsed.hostname or "?"
        port = parsed.port or 6379
        db = (parsed.path or "/0").lstrip("/") or "0"
        scheme = parsed.scheme or "redis"
        return f"{scheme}://{host}:{port}/{db}"
    except Exception:
        return "redis://***"
