"""算法层异常：收敛为全局 BusinessException + ErrorCode。"""

from __future__ import annotations

from exception.business_exception import BusinessException
from exception.error_code import ErrorCode

RgbErrorCode = ErrorCode


class AppError(BusinessException):
    """
    RGB 算法历史异常名；等价于 BusinessException。

    旧用法::
        raise AppError(ErrorCode.PARAM_INVALID, "消息", 400)
    """

    def __init__(self, code: ErrorCode, message: str, status_code: int = 400):
        super().__init__(
            message,
            error_code=code,
            http_status=int(status_code),
        )


__all__ = ["AppError", "BusinessException", "ErrorCode", "RgbErrorCode"]
