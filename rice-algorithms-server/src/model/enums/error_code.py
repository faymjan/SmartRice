"""
统一 JSON 业务错误码（兼容旧路径）。

权威定义见 ``exception.error_code.ErrorCode``。
"""
from __future__ import annotations

from exception.error_code import ErrorCode, error_code_for_http

__all__ = ["ErrorCode", "error_code_for_http"]
