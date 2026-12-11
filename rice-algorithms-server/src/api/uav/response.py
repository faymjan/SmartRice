"""UAV http_routes 统一响应：HttpResponse 体 + 可选 HTTP 状态码。"""
from __future__ import annotations

import math
from typing import Any

from fastapi.responses import JSONResponse

from common.http_response import HttpResponse
from exception import BusinessException


def safe_jsonable(obj: Any) -> Any:
    if obj is None:
        return None
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return obj
    if isinstance(obj, (str, int, bool)):
        return obj
    if isinstance(obj, dict):
        return {str(k): safe_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [safe_jsonable(v) for v in obj]
    return obj


def ok(data: Any = None, msg: str = "success") -> dict[str, Any]:
    return HttpResponse.success(data=safe_jsonable(data if data is not None else {}), msg=msg)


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
