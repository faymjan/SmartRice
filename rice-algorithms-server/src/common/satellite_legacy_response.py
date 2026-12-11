"""Legacy satellite JSON helpers (api_ok/api_err). Prefer common.HttpResponse for new routes."""
from __future__ import annotations

from typing import Any

from fastapi.responses import JSONResponse


def api_ok(data: dict | None = None, msg: str = 'success') -> JSONResponse:
    return JSONResponse(status_code=200, content={'code': 200, 'data': data or {}, 'msg': msg})


def api_accept(data: dict | None = None, msg: str = 'accepted') -> JSONResponse:
    return JSONResponse(status_code=202, content={'code': 202, 'data': data or {}, 'msg': msg})


def normalize_error_message(code: str, message: str | None) -> str:
    default_map = {
        'PARAM_INVALID': '参数错误，请检查输入后重试。',
        'BAND_COUNT_INSUFFICIENT': '波段文件数量不足，请补齐必要波段后重试。',
        'FORBIDDEN': '没有权限访问该路径或资源。',
        'NOT_FOUND': '资源不存在，请确认路径或任务编号。',
        'CONFLICT': '资源状态冲突，请稍后重试。',
        'RATE_LIMIT': '请求过于频繁，请稍后再试。',
        'UNAUTHORIZED': '未授权，请先登录或联系管理员。',
        'INTERNAL_ERROR': '内部错误，请稍后再试。',
        'ERROR': '请求失败，请稍后再试。',
    }
    msg = (message or '').strip()
    default_msg = default_map.get(str(code).upper(), default_map['ERROR'])
    if not msg:
        return default_msg
    if all(ord(c) < 128 for c in msg):
        lowered = msg.lower()
        rewrite = {
            'empty path': '请求路径为空。',
            'invalid path': '请求路径非法。',
            'path traversal': '请求路径越界。',
            'file not found': '文件不存在。',
            'task not found': '任务不存在，请确认任务编号。',
            'unknown group': '未知的打包分组。',
            'no files to pack': '没有可打包的文件。',
            'no hd files to pack': '没有可打包的高清文件。',
        }.get(lowered)
        return rewrite or default_msg
    return msg


def api_err(
    http_status: int,
    code: str,
    message: str,
    detail: list[Any] | dict[str, Any] | str | None = None,
) -> JSONResponse:
    payload: dict[str, Any] = {
        'code': str(code).upper(),
        'message': normalize_error_message(code, message),
    }
    if detail is not None:
        payload['detail'] = detail
    return JSONResponse(status_code=int(http_status), content=payload)


def biz_code_for_http(status: int) -> str:
    mapping = {
        400: 'PARAM_INVALID',
        401: 'UNAUTHORIZED',
        403: 'FORBIDDEN',
        404: 'NOT_FOUND',
        409: 'CONFLICT',
        422: 'PARAM_INVALID',
        429: 'RATE_LIMIT',
        500: 'INTERNAL_ERROR',
    }
    return mapping.get(int(status), 'ERROR')


def parse_tagged_error(message: Any) -> tuple[str, str]:
    if hasattr(message, 'code') and hasattr(message, 'user_msg'):
        code = str(getattr(message, 'code') or 'PARAM_INVALID').strip().upper() or 'PARAM_INVALID'
        msg = str(getattr(message, 'user_msg') or '参数错误，请检查输入后重试。').strip()
        return code, msg

    text = str(message or '').strip()
    if text.startswith('['):
        end = text.find(']')
        if end > 1:
            code = text[1:end].strip().upper() or 'PARAM_INVALID'
            msg = text[end + 1 :].strip() or '参数错误，请检查输入后重试。'
            return code, msg
    return 'PARAM_INVALID', text or '参数错误，请检查输入后重试。'
