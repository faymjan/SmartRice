"""全站 HTTP 限流中间件。

配置：``application.yml`` → ``spring.application.rate-limit``。
"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from common.rate_limit import enforce_rate_limits
from exception.business_exception import BusinessException


def _client_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _request_id(request: Request) -> str | None:
    try:
        return getattr(getattr(request, "state", None), "request_id", None)
    except Exception:
        return None


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp):
        super().__init__(app)

    async def dispatch(self, request: Request, call_next):
        path = request.url.path or ""
        try:
            enforce_rate_limits(client_ip=_client_ip(request), path=path)
        except BusinessException as e:
            rid = _request_id(request)
            payload = e.to_dict()
            if rid and isinstance(payload.get("data"), dict):
                payload["data"] = {**payload["data"], "request_id": rid}
            return JSONResponse(status_code=e.http_status, content=payload)
        return await call_next(request)


def register_rate_limit_middleware(app: FastAPI) -> None:
    """注册全站限流；须在 access_log 之前注册，以便外层已写入 request_id。"""
    app.add_middleware(RateLimitMiddleware)
