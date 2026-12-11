"""全局业务异常包 — **唯一推荐入口**。

业务代码请::

    from exception import BusinessException
    from exception.error_code import ErrorCode  # 或 from model.enums.error_code

``common.exception`` 仅为兼容重导出，勿再扩散新引用。
"""

from exception.business_exception import BusinessException
from exception.error_code import ErrorCode, error_code_for_http

__all__ = ["BusinessException", "ErrorCode", "error_code_for_http"]
