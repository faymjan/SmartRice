"""栽培域业务异常：统一继承 BusinessException。"""
from __future__ import annotations

from typing import Any

from exception.business_exception import BusinessException
from exception.error_code import ErrorCode

_CODE_MAP: dict[str, ErrorCode] = {
    "PARAM_INVALID": ErrorCode.PARAM_INVALID,
    "RATE_LIMITED": ErrorCode.RATE_LIMIT,
    "REDIS_UNAVAILABLE": ErrorCode.STORAGE_UNAVAILABLE,
    "CALC_FAILED": ErrorCode.CALCULATION_FAILED,
    "EXTERNAL_DATA": ErrorCode.EXTERNAL_DATA,
    "WEATHER_ERROR": ErrorCode.WEATHER_ERROR,
    "PDF_NORMALIZE_FAILED": ErrorCode.CALCULATION_FAILED,
    "INTERNAL_ERROR": ErrorCode.INTERNAL_ERROR,
}


class CultivationServiceError(BusinessException):
    """历史构造：CultivationServiceError(http_status, code, message, detail=)。

    现为 BusinessException 子类，便于全局统一处理；保留 cult_biz_code / detail 供栽培响应镜像。
    """

    def __init__(
        self,
        http_status: int,
        code: str,
        message: str,
        detail: list[Any] | None = None,
    ):
        biz = str(code or "").strip().upper() or "INTERNAL_ERROR"
        error_code = _CODE_MAP.get(biz) or ErrorCode.get_by_code(biz) or ErrorCode.INTERNAL_ERROR
        payload: dict[str, Any] = {}
        if detail:
            payload["detail"] = list(detail)
        super().__init__(
            str(message),
            error_code=error_code,
            http_status=int(http_status),
            data=payload or None,
        )
        self.cult_biz_code = biz
        self.detail = list(detail or [])
