"""
全局业务错误码枚举（与 BusinessException 配套）。

约定：
- `.code` / `.msg()`：业务码与默认提示（写入 data.biz_code / 缺省 msg）
- HTTP 响应顶层 `code` 仍用 HttpStatusEnum / BusinessException.http_status
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, Optional


class ErrorCode(Enum):
    """跨域常见业务错误码：(biz_code, 默认提示)。"""

    SUCCESS = ("SUCCESS", "成功")
    PARAM_INVALID = ("PARAM_INVALID", "参数错误")
    PARAM_ERROR = ("PARAM_INVALID", "参数错误")  # 别名，对齐常见命名
    AUTH_FAILED = ("UNAUTHORIZED", "身份认证失败")
    UNAUTHORIZED = ("UNAUTHORIZED", "未授权")
    FORBIDDEN = ("FORBIDDEN", "禁止访问")
    NOT_FOUND = ("NOT_FOUND", "资源不存在")
    CONFLICT = ("CONFLICT", "资源冲突")
    RATE_LIMIT = ("RATE_LIMIT", "请求过于频繁")
    PAYLOAD_TOO_LARGE = ("PAYLOAD_TOO_LARGE", "请求体过大")
    UNSUPPORTED_MEDIA_TYPE = ("UNSUPPORTED_MEDIA_TYPE", "不支持的媒体类型")
    IMAGE_DATA_INVALID = ("IMAGE_DATA_INVALID", "影像数据无效")
    CROP_MASK_FAILED = ("CROP_MASK_FAILED", "裁剪失败")
    CALCULATION_FAILED = ("CALCULATION_FAILED", "计算失败")
    EXTERNAL_DATA = ("EXTERNAL_DATA", "外部数据错误")
    WEATHER_ERROR = ("WEATHER_ERROR", "气象数据错误")
    STORAGE_UNAVAILABLE = ("STORAGE_UNAVAILABLE", "存储不可用（PG/Redis）")
    SERVER_ERROR = ("INTERNAL_ERROR", "服务器内部异常")
    INTERNAL_ERROR = ("INTERNAL_ERROR", "内部错误")

    def __init__(self, code: str, desc: str):
        self._code = code
        self._desc = desc

    @property
    def code(self) -> str:
        return self._code

    @property
    def desc(self) -> str:
        return self._desc

    def msg(self) -> str:
        """默认提示文案（兼容参考实现命名）。"""
        return self._desc

    def to_dict(self, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        ret: Dict[str, Any] = {"code": self.code, "msg": self.msg()}
        if extra:
            ret.update(extra)
        return ret

    @classmethod
    def get_by_code(cls, code: str | int | None) -> Optional["ErrorCode"]:
        if code is None:
            return None
        key = str(code).strip().upper()
        for item in cls:
            if item.code.upper() == key or item.name == key:
                return item
        return None

    @classmethod
    def from_code(cls, code: str | None) -> Optional["ErrorCode"]:
        return cls.get_by_code(code)

    @classmethod
    def codes(cls) -> set[str]:
        return {m.code for m in cls}

    @classmethod
    def parse_or_default(cls, code: str | None, default: "ErrorCode") -> "ErrorCode":
        found = cls.from_code(code)
        return found if found is not None else default

    def default_http_status(self) -> int:
        mapping = {
            ErrorCode.SUCCESS: 200,
            ErrorCode.PARAM_INVALID: 400,
            ErrorCode.PARAM_ERROR: 400,
            ErrorCode.AUTH_FAILED: 401,
            ErrorCode.UNAUTHORIZED: 401,
            ErrorCode.FORBIDDEN: 403,
            ErrorCode.NOT_FOUND: 404,
            ErrorCode.CONFLICT: 409,
            ErrorCode.RATE_LIMIT: 429,
            ErrorCode.PAYLOAD_TOO_LARGE: 413,
            ErrorCode.UNSUPPORTED_MEDIA_TYPE: 415,
            ErrorCode.IMAGE_DATA_INVALID: 422,
            ErrorCode.CROP_MASK_FAILED: 422,
            ErrorCode.CALCULATION_FAILED: 422,
            ErrorCode.EXTERNAL_DATA: 400,
            ErrorCode.WEATHER_ERROR: 422,
            ErrorCode.STORAGE_UNAVAILABLE: 503,
            ErrorCode.SERVER_ERROR: 500,
            ErrorCode.INTERNAL_ERROR: 500,
        }
        return mapping.get(self, 500)


def error_code_for_http(status: int) -> ErrorCode:
    """HTTP 状态码 → 业务 ErrorCode（异常兜底映射）。"""
    mapping = {
        400: ErrorCode.PARAM_INVALID,
        401: ErrorCode.UNAUTHORIZED,
        403: ErrorCode.FORBIDDEN,
        404: ErrorCode.NOT_FOUND,
        409: ErrorCode.CONFLICT,
        413: ErrorCode.PAYLOAD_TOO_LARGE,
        415: ErrorCode.UNSUPPORTED_MEDIA_TYPE,
        422: ErrorCode.PARAM_INVALID,
        429: ErrorCode.RATE_LIMIT,
        500: ErrorCode.INTERNAL_ERROR,
        503: ErrorCode.STORAGE_UNAVAILABLE,
    }
    return mapping.get(int(status), ErrorCode.INTERNAL_ERROR)
