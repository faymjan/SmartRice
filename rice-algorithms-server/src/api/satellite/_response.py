"""卫星 http_routes 统一响应：HttpResponse 体 + 可选 HTTP 状态码。"""
from __future__ import annotations

from typing import Any

from fastapi.responses import JSONResponse

from common.http_response import HttpResponse
from exception import BusinessException


def ok(data: Any = None, msg: str = "success") -> dict[str, Any]:
    return HttpResponse.success(data=data if data is not None else {}, msg=msg)


def accept(data: Any = None, msg: str = "accepted") -> JSONResponse:
    return JSONResponse(
        status_code=202,
        content=HttpResponse.success(data=data if data is not None else {}, code=202, msg=msg),
    )


def fail(
    http_status: int,
    biz_code: str,
    message: str,
    detail: Any = None,
) -> JSONResponse:
    payload: dict[str, Any] = {"biz_code": str(biz_code).upper()}
    if detail is not None:
        payload["detail"] = detail
    return JSONResponse(
        status_code=int(http_status),
        content=HttpResponse.fail(code=int(http_status), msg=message, data=payload),
    )


def fail_business(exc: BusinessException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.http_status,
        content=HttpResponse.fail(
            code=exc.http_status,
            msg=exc.msg,
            data=exc.to_response_data(),
        ),
    )
