"""业务异常（兼容入口：推荐 from exception import BusinessException, ErrorCode）。"""

from exception.business_exception import BusinessException
from exception.error_code import ErrorCode

__all__ = ["BusinessException", "ErrorCode"]
