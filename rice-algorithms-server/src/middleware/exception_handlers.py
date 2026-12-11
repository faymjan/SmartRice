"""全局 FastAPI 异常处理（BusinessException / HTTP / 校验 / 未捕获）。"""
from __future__ import annotations

import logging
import traceback
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from common.http_response import HttpResponse
from common.http_status_enum import HttpStatusEnum
from exception.business_exception import BusinessException
from exception.error_code import ErrorCode, error_code_for_http

_LOGGER = logging.getLogger("rice.algorithms.exceptions")


def _json_fail(
    *,
    http_status: int,
    msg: str,
    biz: ErrorCode,
    detail: Any = None,
) -> JSONResponse:
    data: dict[str, Any] = {"biz_code": biz.code}
    if detail is not None:
        data["detail"] = detail
    return JSONResponse(
        status_code=int(http_status),
        content=HttpResponse.fail(code=int(http_status), msg=msg, data=data),
    )


def register_exception_handlers(app: FastAPI, logger: logging.Logger | None = None) -> None:
    """注册全局异常处理器；可重复调用（后注册覆盖同类型）。"""
    log = logger or _LOGGER

    @app.exception_handler(BusinessException)
    async def _business_exception_handler(_request: Request, exc: BusinessException):
        # 含 CultivationServiceError 子类：统一 {code,msg,data.biz_code}
        return JSONResponse(status_code=exc.http_status, content=exc.to_dict())

    @app.exception_handler(HTTPException)
    async def _http_exception_handler(_request: Request, exc: HTTPException):
        status = int(getattr(exc, "status_code", 500) or 500)
        biz = error_code_for_http(status)
        detail = getattr(exc, "detail", None)
        if isinstance(detail, str) and detail.strip():
            message = detail.strip()
        elif isinstance(detail, dict) and detail.get("msg"):
            message = str(detail.get("msg"))
        else:
            message = biz.msg()
        return _json_fail(http_status=status, msg=message, biz=biz, detail=detail)

    @app.exception_handler(RequestValidationError)
    async def _validation_exception_handler(_request: Request, exc: RequestValidationError):
        errors = list(exc.errors() or [])
        detail_msg = ErrorCode.PARAM_INVALID.msg()
        if errors:
            first = errors[0]
            loc = ".".join(str(x) for x in (first.get("loc") or ()) if x != "body")
            err_type = str(first.get("msg") or first.get("type") or "").strip()
            if loc and err_type:
                detail_msg = f"参数错误: {loc} — {err_type}"
            elif err_type:
                detail_msg = f"参数错误: {err_type}"
            log.warning("RequestValidationError path=%s detail=%s", _request.url.path, errors)
        return _json_fail(
            http_status=HttpStatusEnum.BAD_REQUEST.code,
            msg=detail_msg,
            biz=ErrorCode.PARAM_INVALID,
            detail=errors,
        )

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(_request: Request, exc: Exception):
        log.error("Unhandled error: %s\n%s", exc, traceback.format_exc())
        return _json_fail(
            http_status=HttpStatusEnum.INTERNAL_SERVER_ERROR.code,
            msg=ErrorCode.SERVER_ERROR.msg(),
            biz=ErrorCode.INTERNAL_ERROR,
            detail=str(exc),
        )
