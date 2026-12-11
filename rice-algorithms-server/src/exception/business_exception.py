"""
全局业务异常。

用法::
    raise BusinessException(ErrorCode.SERVER_ERROR)
    raise BusinessException(ErrorCode.PARAM_INVALID, "字段缺失")
    raise BusinessException.of(ErrorCode.NOT_FOUND, "任务不存在")
    raise BusinessException("Redis 不可用", error_code=ErrorCode.STORAGE_UNAVAILABLE)
"""
from __future__ import annotations

from typing import Any, Optional

from exception.error_code import ErrorCode


class BusinessException(Exception):
    """
    业务可预期失败。

    Attributes
    ----------
    msg:
        对人可读的错误说明（写入 HTTP msg）
    error_code:
        业务错误码枚举（写入 data.biz_code）
    code / http_status:
        HTTP 语义状态码（写入 HTTP code）
    data:
        可选附加载荷
    """

    def __init__(
        self,
        msg: str | ErrorCode | None = None,
        code: int | str | None = None,
        *,
        error_code: ErrorCode | None = None,
        http_status: int | None = None,
        data: Any = None,
    ):
        # 参考风格：BusinessException(ErrorCode.SERVER_ERROR) / (ErrorCode, "自定义消息")
        if isinstance(msg, ErrorCode):
            resolved_error = msg
            resolved_msg = str(code).strip() if isinstance(code, str) and str(code).strip() else resolved_error.msg()
            resolved_http = http_status if http_status is not None else resolved_error.default_http_status()
        else:
            # 兼容旧调用：BusinessException(msg, code=500)
            resolved_error = error_code or ErrorCode.INTERNAL_ERROR
            resolved_http = (
                http_status
                if http_status is not None
                else (int(code) if isinstance(code, int) else resolved_error.default_http_status())
            )
            resolved_msg = str(msg or resolved_error.msg())

        self.msg = resolved_msg
        self.error_code = resolved_error
        self.http_status = int(resolved_http)
        self.code = self.http_status  # 兼容旧字段名 / 对齐 HttpResponse.code
        self.data = data
        # 算法层历史字段
        self.message = self.msg
        self.status_code = self.http_status
        super().__init__(f"[{self.error_code.code}] {self.msg}")

    @classmethod
    def of(
        cls,
        error_code: ErrorCode,
        msg: str | None = None,
        *,
        http_status: int | None = None,
        data: Any = None,
    ) -> "BusinessException":
        return cls(
            error_code,
            msg,
            http_status=http_status,
            data=data,
        )

    @property
    def biz_code(self) -> str:
        return self.error_code.code

    def to_response_data(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"biz_code": self.biz_code}
        if isinstance(self.data, dict):
            payload.update(self.data)
        elif self.data is not None:
            payload["detail"] = self.data
        return payload

    def to_dict(self) -> dict[str, Any]:
        """统一失败体：{ code, msg, data }。"""
        return {"code": self.code, "msg": self.msg, "data": self.to_response_data()}
