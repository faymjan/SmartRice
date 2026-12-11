"""产物路径相对化与下载 URL 拼装（无业务依赖，可供 dao / service 共用）。"""
from __future__ import annotations

import os


def output_abs(path: str | None) -> str:
    """归一化绝对路径。"""
    if not path:
        return ""
    return os.path.realpath(os.path.abspath(path))


def output_rel(path: str | None, output_base_str: str) -> str:
    """相对 OUTPUT_BASE 的路径；越界返回空串。"""
    if not path:
        return ""
    abs_p = output_abs(path)
    base = os.path.realpath(output_base_str)
    try:
        rel = os.path.relpath(abs_p, base).replace("\\", "/")
    except Exception:
        return ""
    if rel.startswith("..") or rel.startswith("/") or rel.startswith("\\"):
        return ""
    return rel


def download_url(rel: str | None, output_url_prefix: str) -> str:
    """由相对产物路径拼公开 URL。"""
    if not rel:
        return ""
    rel_clean = str(rel).lstrip("/").replace("\\", "/")
    prefix = (output_url_prefix or "/").rstrip("/") + "/"
    return prefix + rel_clean
